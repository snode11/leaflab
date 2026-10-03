"""Real SQLite with generated identities/vectors; no image or model access."""
import copy
import hashlib
from contextlib import contextmanager
from unittest.mock import patch

import pytest

from leaflab.storage import Store, StorageError
from leaflab.inference.contracts import canonical
from leaflab.curation.selection import select_collection


class Collections:
    def __init__(self):
        self.rows = [dict(id=f'{i:032x}', image_sha256=hashlib.sha256(str(i).encode()).hexdigest(),
                          group_id=f'group-{i}', collection_id='source') for i in range(1, 9)]

    def items(self, collection_id):
        assert collection_id == 'source'
        return copy.deepcopy(self.rows)

    def get_item(self, item_id):
        return dict(next(r for r in self.rows if r['id'] == item_id),
                    provenance={'path': '/Users/private/original'}, case_id=None)


def identity(checkpoint='a'):
    return dict(encoder_id='generated', checkpoint_sha256=checkpoint * 64,
                preprocessing_id='original-reflection-v1', dimensions=2)


def bundle(collections, full=False):
    encoders = {'vlm': identity()}
    if full:
        encoders.update(specialist=identity('b'), initialization=identity('c'))
    features = {role: dict(identity=value, original={r['id']: [1., 0.] for r in collections.rows},
                          reflected={r['id']: [1., 0.] for r in collections.rows} if full else None)
                for role, value in encoders.items()}
    return encoders, features


def provenance(encoders):
    """Generated admission snapshots only; no claim these came from native loads."""
    return {role: dict(schema_version=1, role=role, encoder_identity=copy.deepcopy(value),
                       preprocessing={'recipe': 'generated'}, views=dict(original='generated original', reflected='generated reflection'),
                       native_identity={'checkpoint_sha256': value['checkpoint_sha256'], 'admission_sha256': 'd'*64},
                       producer=dict(adapter_version='collection-features-v1', adapter_sha256='e'*64,
                                     native={'generated_source.py': 'f'*64}),
                       runtime=dict(python='3.11.15', torch='generated-only', device='cpu', dtype='float32', threads=2, batch_size=1))
            for role, value in encoders.items()}


@pytest.fixture
def env(tmp_path):
    from leaflab.curation.records import CurationRecords
    store = Store(tmp_path / 'workspace', min_free_bytes=0)
    collections = Collections()
    return store, collections, CurationRecords(store, collections)


def completed(env, method='search_order', command='build'):
    store, collections, records = env
    encoders, features = bundle(collections, method != 'search_order')
    index = records.publish_index('source', collections.items('source'), encoders, features, provenance=provenance(encoders))
    query = dict(collection_id='source', count=6, method_id=method, query_text='green leaves')
    ids = [r['id'] for r in collections.rows]
    index_identity = dict(index_id=index['id'], source_manifest_sha256=index['source_identity']['manifest_sha256'],
                          encoders=index['encoders'])
    if method == 'search_order':
        selection = dict(schema_version=1, method_id=method, query_id='query-generated', pool_ids=ids,
                         selected_ids=ids[:6], automatic_selected_ids=ids[:6],
                         items=[dict(item_id=x, original_rank=i+1, reason='search_order', selection_score=None)
                                for i, x in enumerate(ids[:6])], requested_count=6, returned_count=6, shortage=0,
                         user_modified=False, eligible_for_automatic_metrics=False,
                         manual_edits=dict(locked_ids=[], excluded_ids=[]),
                         config=dict(recipe_id='search_order', maximum_pool=60), diagnostics={},
                         source_identity=index['source_identity'], index_identity=index_identity)
        pool = None
    else:
        pool = dict(schema_version=1, recipe_id='stable_disagreement_coverage_v1', query_id='query-generated',
                    members=[dict(item_id=r['id'], image_sha256=r['image_sha256'], group_id=r['group_id'])
                             for r in collections.rows], ranked_ids=ids, source_identity=index['source_identity'],
                    index_identity=index_identity, features=features, mmr_lambda=.7)
        selection = select_collection(pool, method_id=method, count=6)
    items = [dict(item_id=x, image_sha256=collections.get_item(x)['image_sha256'],
                  group_id=collections.get_item(x)['group_id'], collection_id='source',
                  preview_url='/api/assistant/items/' + x + '/preview') for x in selection['selected_ids']]
    result = dict(schema_version=1, kind='curation', query=query, pool=pool, selection=selection,
                  items=items, experimental=method != 'search_order', limitations=['Not a quality finding.'])
    job = records.enqueue(command, query)
    records.start_job(job['id'])
    records.finish_job(job['id'], result)
    return job['id'], result, index


def test_complete_index_idempotent_and_profiles_distinct(env):
    _, c, records = env
    encoders, features = bundle(c)
    index = records.publish_index('source', c.items('source'), encoders, features, provenance=provenance(encoders))
    assert records.publish_index('source', c.items('source'), encoders, features, provenance=provenance(encoders)) == index
    assert records.latest_index('source', encoders) == index
    assert records.latest_index('source', bundle(c, True)[0]) is None
    features['vlm']['original'][c.rows[0]['id']] = [0., 1.]
    assert records.latest_index('source', encoders) == index  # detached caller data


@pytest.mark.parametrize('defect', ['missing', 'nan', 'dimension', 'role', 'reflected', 'encoder'])
def test_incomplete_or_invalid_index_never_publishes(env, defect):
    _, c, records = env
    encoders, features = bundle(c, True)
    if defect == 'missing': features['vlm']['original'].pop(c.rows[0]['id'])
    if defect == 'nan': features['vlm']['original'][c.rows[0]['id']] = [float('nan'), 0.]
    if defect == 'dimension': features['vlm']['original'][c.rows[0]['id']] = [1.]
    if defect == 'role': features.pop('initialization')
    if defect == 'reflected': features['specialist']['reflected'] = None
    if defect == 'encoder': features['vlm']['identity'] = identity('d')
    with pytest.raises(StorageError): records.publish_index('source', c.items('source'), encoders, features, provenance=provenance(encoders))
    assert records.latest_index('source', encoders) is None


def test_index_rollback_and_stale_source(env):
    store, c, records = env
    encoders, features = bundle(c)
    @contextmanager
    def failure(*args):
        conn = store.connect()
        try:
            conn.execute('BEGIN IMMEDIATE'); yield conn
            raise StorageError('Injected commit failure.')
        finally: conn.rollback(); conn.close()
    with patch.object(store, '_mutation', failure), pytest.raises(StorageError):
        records.publish_index('source', c.items('source'), encoders, features, provenance=provenance(encoders))
    assert records.latest_index('source', encoders) is None
    old = c.items('source'); c.rows[0]['image_sha256'] = 'f' * 64
    with pytest.raises(StorageError): records.publish_index('source', old, encoders, features, provenance=provenance(encoders))


def test_jobs_idempotent_conflict_terminal_and_restart(env):
    store, _, records = env
    query = dict(collection_id='source', count=6, method_id='search_order', query_text='green')
    job = records.enqueue('request', query)
    assert store.health()['reserved_bytes'] > 0
    assert records.enqueue('request', query) == job
    with pytest.raises(StorageError): records.enqueue('request', dict(query, count=12))
    records.start_job(job['id']); records.progress(job['id'], 2, 8, 'indexing')
    with pytest.raises(StorageError): records.progress(job['id'], 1, 8, 'indexing')
    assert records.recover_jobs() == 1
    assert records.get_job(job['id'])['status'] == 'interrupted'
    assert records.recover_jobs() == 0
    assert store.health()['reserved_bytes'] == 0
    assert records.enqueue('request', query)['status'] == 'interrupted'
    with pytest.raises(StorageError): records.start_job(job['id'])


def test_reservations_block_other_writes_and_release_on_cancel(env):
    from leaflab.curation.records import RESERVATION
    store, _, records = env
    query = dict(collection_id='source', count=6, method_id='search_order', query_text='green')
    job = records.enqueue('reserve', query)
    assert store.health()['reserved_bytes'] == RESERVATION
    store.quota_bytes = store.health()['used_bytes'] + RESERVATION
    with pytest.raises(StorageError): store.create_case('Cannot consume reserved space')
    records.cancel_job(job['id'])
    assert store.health()['reserved_bytes'] == 0
    store.create_case('Space released')


def test_active_case_inputs_cannot_be_trashed(env):
    store, collections, records = env
    case = store.create_case('Active inputs')
    cid = 'case_' + case['id']
    members = [dict(collections.rows[0], collection_id=cid, group_id=None)]
    with patch.object(collections, 'items', return_value=members):
        job = records.enqueue('case', dict(collection_id=cid, count=6, method_id='search_order', query_text='leaf'))
    with pytest.raises(StorageError): store.trash_case(case['id'])
    records.cancel_job(job['id'])
    store.trash_case(case['id'])


@pytest.mark.parametrize('method', ['search_order', 'C5'])
def test_save_revision_immutable_model_free_reopen_and_undo(env, method):
    _, c, records = env
    job, result, _ = completed(env, method)
    saved = records.save('save', job, title='My collection')
    ids = result['selection']['pool_ids']
    edited = records.save('edit', job, parent_revision_id=saved['id'], locked_ids=[ids[-1]], excluded_ids=[ids[0]])
    assert edited['result']['selection']['automatic_selected_ids'] == result['selection']['automatic_selected_ids']
    assert edited['result']['selection']['user_modified'] is True
    assert edited['result']['selection']['eligible_for_automatic_metrics'] is False
    assert ids[0] not in edited['result']['selection']['selected_ids']
    assert ids[-1] in edited['result']['selection']['selected_ids']
    with patch.object(c, 'items', side_effect=AssertionError('No assets on reopen')):
        assert records.get_saved(saved['id']) == saved
        assert len(records.list_saved()) == 2
        assert records.get_saved(edited['parent_revision_id']) == saved
    assert records.save('edit', job, parent_revision_id=saved['id'], locked_ids=[ids[-1]], excluded_ids=[ids[0]]) == edited
    with pytest.raises(StorageError): records.save('edit', job, title='conflict')
    reset = records.save('reset', job, parent_revision_id=edited['id'])
    assert reset['result'] == result
    assert records.get_job(job)['result'] == result


def test_finish_and_revision_refuse_forged_authority(env):
    _, c, records = env
    job, result, _ = completed(env)
    forged = copy.deepcopy(result); forged['selection']['eligible_for_automatic_metrics'] = True
    with pytest.raises(StorageError): records.finish_job(job, forged)
    with pytest.raises(StorageError): records.save('bad', job, excluded_ids=[c.rows[0]['id']], locked_ids=[c.rows[0]['id']])
    other, _, _ = completed(env, command='other')
    parent = records.save('parent', other)
    with pytest.raises(StorageError): records.save('wrong-parent', job, parent_revision_id=parent['id'])


def test_backup_roundtrip_and_restore_interrupt_without_models(env, tmp_path):
    store, collections, records = env
    job, _, index = completed(env, 'C5')
    saved = records.save('saved', job)
    pending = records.enqueue('pending', dict(collection_id='source', count=6, method_id='search_order', query_text='green'))
    records.start_job(pending['id'])
    archive = store.backup()
    store.restore_backup(archive, tmp_path / 'restored', min_free_bytes=0)
    from leaflab.curation.records import CurationRecords
    restored = CurationRecords(Store(tmp_path / 'restored', min_free_bytes=0), collections)
    assert restored.get_saved(saved['id']) == saved
    assert restored.latest_index('source', index['encoders']) == index
    assert restored.get_job(pending['id'])['status'] == 'interrupted'


def test_backup_rejects_forged_saved_or_feature_json(env):
    store, _, records = env
    job, _, _ = completed(env)
    saved = records.save('saved', job)
    conn = store.connect()
    try:
        value = copy.deepcopy(saved['result']); value['selection']['selected_ids'].reverse()
        conn.execute('UPDATE curation_saved SET result_json=?', (canonical(value),)); conn.commit()
    finally: conn.close()
    with pytest.raises(StorageError): store.backup()


@pytest.mark.parametrize('field,value', [('schema_version', True), ('user_modified', 0)])
def test_completion_rejects_boolean_integer_type_confusion(env, field, value):
    _, _, records = env
    _, result, _ = completed(env)
    query = result['query']
    job = records.enqueue('types', query); records.start_job(job['id'])
    result['selection'][field] = value
    with pytest.raises(StorageError): records.finish_job(job['id'], result)
    assert records.get_job(job['id'])['result'] is None


def test_saved_reopen_refuses_canonical_but_changed_selection(env):
    store, _, records = env
    job, _, _ = completed(env)
    saved = records.save('saved', job)
    changed = copy.deepcopy(saved['result']); changed['selection']['selected_ids'].reverse()
    conn = store.connect()
    try:
        conn.execute('UPDATE curation_saved SET result_json=?', (canonical(changed),)); conn.commit()
    finally: conn.close()
    with pytest.raises(StorageError): records.get_saved(saved['id'])
    with pytest.raises(StorageError): records.list_saved()


def test_saved_backup_refuses_new_index_rebinding(env):
    store, c, records = env
    job, _, _ = completed(env)
    saved = records.save('saved', job)
    encoders, features = bundle(c)
    features['vlm']['original'][c.rows[0]['id']] = [0., 1.]
    index = records.publish_index('source', c.items('source'), encoders, features, provenance=provenance(encoders))
    forged = copy.deepcopy(saved['result']); forged['selection']['index_identity']['index_id'] = index['id']
    conn = store.connect()
    try:
        conn.execute('UPDATE curation_saved SET result_json=?', (canonical(forged),)); conn.commit()
    finally: conn.close()
    with pytest.raises(StorageError): store.backup()


@pytest.mark.parametrize('edits', [dict(locked_ids=False), dict(excluded_ids=''), dict(locked_ids={})])
def test_manual_edits_require_containers_before_truthiness(env, edits):
    _, _, records = env
    job, _, _ = completed(env)
    with pytest.raises(StorageError): records.save('bad', job, **edits)


def test_external_image_query_excludes_content_without_forging_gallery_id(env):
    _, c, records = env
    _, result, _ = completed(env)
    outside = dict(id='f'*32, image_sha256=c.rows[0]['image_sha256'], group_id=None, collection_id='case_'+'e'*32)
    query = dict(collection_id='source', count=6, method_id='search_order', image_id=outside['id'])
    result['query'] = query
    selection = result['selection']; ids = [r['id'] for r in c.rows[1:]]
    selection.update(query_id=outside['id'], pool_ids=ids, selected_ids=ids[:6], automatic_selected_ids=ids[:6],
                     items=[dict(item_id=x, original_rank=i+1, reason='search_order', selection_score=None)
                            for i, x in enumerate(ids[:6])])
    result['items'] = [dict(item_id=x, image_sha256=c.get_item(x)['image_sha256'], group_id=c.get_item(x)['group_id'],
                            collection_id='source', preview_url='/api/assistant/items/'+x+'/preview') for x in ids[:6]]
    with patch.object(c, 'get_item', return_value=outside):
        job = records.enqueue('outside', query); records.start_job(job['id'])
        records.finish_job(job['id'], result)
    assert records.get_job(job['id'])['result']['selection']['pool_ids'] == ids


@pytest.mark.parametrize('changes', [dict(count=True), dict(count=7), dict(method_id='ranked_collection_v1'),
                                    dict(query_text=''), dict(image_id='bad'), dict(path='/private')])
def test_closed_request_refuses_invalid_fields(env, changes):
    _, _, records = env
    query = dict(collection_id='source', count=6, method_id='search_order', query_text='leaf')
    query.update(changes)
    with pytest.raises(StorageError): records.enqueue('invalid', query)
    assert records.list_jobs() == []


def test_finish_source_change_refuses_without_publication(env):
    _, c, records = env
    _, result, _ = completed(env)
    job = records.enqueue('changed', result['query']); records.start_job(job['id'])
    c.rows[0]['image_sha256'] = 'f'*64
    with pytest.raises(StorageError): records.finish_job(job['id'], result)
    assert records.get_job(job['id'])['result'] is None


def test_derived_budget_is_cumulative_before_index_publication(env, monkeypatch):
    import leaflab.curation.records as module
    _, c, records = env
    encoders, features = bundle(c)
    first = records.publish_index('source', c.items('source'), encoders, features, provenance=provenance(encoders))
    monkeypatch.setattr(module, 'MAX_DERIVED', 1, raising=False)
    # Exact reuse writes nothing; a new view payload must obey the budget.
    assert records.publish_index('source', c.items('source'), encoders, features, provenance=provenance(encoders)) == first
    features['vlm']['original'][c.rows[0]['id']] = [0., 1.]
    with pytest.raises(StorageError): records.publish_index('source', c.items('source'), encoders, features, provenance=provenance(encoders))
    assert records.latest_index('source', encoders) == first


def test_import_and_reopen_have_no_optional_runtime_dependency(env):
    import os
    import subprocess
    import sys
    _, _, records = env
    job, _, _ = completed(env)
    records.save('saved', job)
    code = '''
import importlib.abc, socket, sys
class Guard(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, *args):
        if fullname.split('.')[0] in {'torch','numpy','PIL','transformers','open_clip'}:
            raise AssertionError('Optional import: '+fullname)
sys.meta_path.insert(0, Guard())
socket.socket=lambda *a,**k: (_ for _ in ()).throw(AssertionError('Network'))
from pathlib import Path
from leaflab.storage import Store
from leaflab.curation.records import CurationRecords
from leaflab.curation.exports import export_collection
class NoAssets:
    def items(self,*args): raise AssertionError('Assets')
store=Store(Path(sys.argv[1]),min_free_bytes=0)
records=CurationRecords(store,NoAssets())
saved=records.list_saved()
assert len(saved)==1
assert export_collection(saved[0],format='json')
'''
    result = subprocess.run([sys.executable, '-B', '-c', code, str(env[0].root)],
                            env=dict(os.environ, PYTHONDONTWRITEBYTECODE='1'), capture_output=True, text=True)
    assert result.returncode == 0, result.stderr


def test_index_requires_actual_bounded_role_provenance(env):
    _, c, records = env
    encoders, features = bundle(c)
    expected = provenance(encoders)
    index = records.publish_index('source', c.items('source'), encoders, features, provenance=expected)
    assert index['provenance'] == expected
    expected['vlm']['runtime']['torch'] = 'other-generated-version'
    assert records.publish_index('source', c.items('source'), encoders, features, provenance=expected)['id'] != index['id']
    assert index['provenance']['vlm']['runtime']['torch'] == 'generated-only'


@pytest.mark.parametrize('defect', ['missing', 'wrong_role', 'compact_mismatch', 'native_mismatch', 'private', 'oversized'])
def test_index_refuses_provenance_mismatch_or_private_values(env, defect):
    _, c, records = env
    encoders, features = bundle(c)
    evidence = provenance(encoders)
    if defect == 'missing': evidence = {}
    if defect == 'wrong_role': evidence['vlm']['role'] = 'specialist'
    if defect == 'compact_mismatch': evidence['vlm']['encoder_identity'] = identity('b')
    if defect == 'native_mismatch': evidence['vlm']['native_identity']['checkpoint_sha256'] = 'b'*64
    if defect == 'private': evidence['vlm']['producer']['native']['private_path'] = '/Users/private/weights'
    if defect == 'oversized': evidence['vlm']['native_identity']['huge'] = 'x'*(256*1024)
    with pytest.raises(StorageError):
        records.publish_index('source', c.items('source'), encoders, features, provenance=evidence)
    assert records.latest_index('source', encoders) is None


def test_unchanged_saved_read_and_exact_save_retry_reuse_validated_content(env):
    _, _, records = env
    job, _, _ = completed(env, 'C5')
    saved = records.save('saved', job)
    assert records.get_saved(saved['id']) == saved  # admit exact persisted content
    with patch('leaflab.curation.records._index', side_effect=AssertionError('Index replay')), \
         patch('leaflab.curation.records.select_collection', side_effect=AssertionError('Selector replay')):
        assert records.get_saved(saved['id']) == saved
        assert records.list_saved() == [saved]
        assert records.save('saved', job) == saved


@pytest.mark.parametrize('column', ['features_json', 'provenance_json', 'membership_json'])
def test_cached_index_same_id_raw_mutation_refuses(env, column):
    import json
    store, _, records = env
    job, _, index = completed(env, 'C5')
    saved = records.save('saved', job); records.get_saved(saved['id'])
    conn = store.connect()
    try:
        raw = conn.execute('SELECT '+column+' FROM curation_indexes WHERE id=?', (index['id'],)).fetchone()[0]
        value = json.loads(raw)
        if column == 'features_json': value['vlm']['original'][next(iter(value['vlm']['original']))] = [0., 1.]
        if column == 'provenance_json': value['vlm']['runtime']['torch'] = 'changed-runtime'
        if column == 'membership_json': value[0]['image_sha256'] = 'f'*64
        conn.execute('UPDATE curation_indexes SET '+column+'=? WHERE id=?', (canonical(value), index['id'])); conn.commit()
    finally: conn.close()
    with pytest.raises(StorageError): records.get_saved(saved['id'])


def test_cached_returns_are_detached_and_backup_audit_never_uses_cache(env):
    import json
    store, _, records = env
    job, _, index = completed(env, 'C5'); saved = records.save('saved', job)
    returned = records.get_saved(saved['id'])
    returned['result']['selection']['selected_ids'].reverse()
    returned['result']['pool']['features']['vlm']['original'][returned['result']['selection']['pool_ids'][0]][0] = 9.
    assert records.get_saved(saved['id']) == saved
    conn = store.connect()
    try:
        raw = conn.execute('SELECT provenance_json FROM curation_indexes WHERE id=?', (index['id'],)).fetchone()[0]
        value = json.loads(raw); value['vlm']['runtime']['torch'] = 'changed'
        conn.execute('UPDATE curation_indexes SET provenance_json=? WHERE id=?', (canonical(value), index['id'])); conn.commit()
    finally: conn.close()
    with pytest.raises(StorageError): store.backup()


def test_validation_cache_evicts_by_entry_and_byte_limits(env, monkeypatch):
    import leaflab.curation.records as module
    _, _, records = env
    job, _, _ = completed(env, 'C5')
    saved = records.save('saved', job); records.get_saved(saved['id'])
    monkeypatch.setattr(module, 'MAX_VALIDATION_CACHE_ENTRIES', 1, raising=False)
    monkeypatch.setattr(module, 'MAX_VALIDATION_CACHE_BYTES', 1, raising=False)
    # An oversized validated result must not remain as a shortcut.
    records.get_saved(saved['id'])
    with patch('leaflab.curation.records._index', side_effect=AssertionError('Revalidation required')):
        with pytest.raises(AssertionError): records.get_saved(saved['id'])


def test_concurrent_cached_reads_and_parent_edit_parity(env):
    from concurrent.futures import ThreadPoolExecutor
    _, _, records = env
    job, result, _ = completed(env, 'C5'); parent = records.save('parent', job)
    ids = result['selection']['pool_ids']
    edited = records.save('edited', job, parent_revision_id=parent['id'], locked_ids=[ids[-1]], excluded_ids=[ids[0]])
    records.get_saved(edited['id'])
    with ThreadPoolExecutor(max_workers=4) as pool:
        values = list(pool.map(lambda _: records.get_saved(edited['id']), range(8)))
    assert all(value == edited for value in values)
    assert records.get_saved(parent['id']) == parent
    assert records.save('edited', job, parent_revision_id=parent['id'], locked_ids=[ids[-1]], excluded_ids=[ids[0]]) == edited
    with pytest.raises(StorageError): records.save('edited', job, parent_revision_id=parent['id'], locked_ids=[])


def test_cache_entry_limit_evicts_old_verified_result(env, monkeypatch):
    import leaflab.curation.records as module
    _, _, records = env
    monkeypatch.setattr(module, 'MAX_VALIDATION_CACHE_ENTRIES', 1)
    job, _, _ = completed(env, 'C5')
    first = records.save('first', job); second = records.save('second', job, title='Second')
    records.get_saved(first['id']); records.get_saved(second['id'])
    assert len(records._validation_cache) == 1
    with patch('leaflab.curation.records.select_collection', side_effect=AssertionError('Evicted result replay')):
        with pytest.raises(AssertionError): records.get_saved(first['id'])


def test_cold_concurrent_validation_is_single_flight(env):
    from concurrent.futures import ThreadPoolExecutor
    import leaflab.curation.records as module
    store, collections, records = env
    job, _, _ = completed(env, 'C5'); saved = records.save('saved', job)
    cold = module.CurationRecords(store, collections)
    with patch('leaflab.curation.records._index', wraps=module._index) as admit, \
         patch('leaflab.curation.records.select_collection', wraps=module.select_collection) as select:
        with ThreadPoolExecutor(max_workers=4) as pool:
            values = list(pool.map(lambda _: cold.get_saved(saved['id']), range(4)))
    assert all(value == saved for value in values)
    assert admit.call_count == 1 and select.call_count == 2


@pytest.mark.parametrize('table,column', [('curation_saved', 'result_json'), ('curation_saved', 'edits_json'),
                                        ('curation_jobs', 'result_json')])
def test_cached_saved_or_job_raw_tamper_refuses(env, table, column):
    import json
    store, _, records = env
    job, _, _ = completed(env, 'C5'); saved = records.save('saved', job)
    records.get_saved(saved['id'])
    conn = store.connect()
    try:
        raw = conn.execute('SELECT '+column+' FROM '+table).fetchone()[0]; value = json.loads(raw)
        if column == 'edits_json': value['excluded_ids'] = saved['result']['selection']['selected_ids'][:1]
        else: value['selection']['selected_ids'].reverse()
        conn.execute('UPDATE '+table+' SET '+column+'=?', (canonical(value),)); conn.commit()
    finally: conn.close()
    with pytest.raises(StorageError): records.get_saved(saved['id'])


def test_old_backup_survives_additive_tables(tmp_path):
    old = Store(tmp_path / 'old', min_free_bytes=0)
    case = old.create_case('Old Saved'); old.add_observation(case['id'], 'Unchanged observation')
    archive = old.backup(); old.restore_backup(archive, tmp_path / 'restored', min_free_bytes=0)
    from leaflab.curation.records import CurationRecords
    store = Store(tmp_path / 'restored', min_free_bytes=0)
    CurationRecords(store, Collections())
    assert store.get_case(case['id'])['observations'][0]['note'] == 'Unchanged observation'
