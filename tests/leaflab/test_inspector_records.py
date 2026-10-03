"""Generated report records; no historical assets or model runtime."""
import copy
import json
import sqlite3

import pytest

from leaflab.inspector.records import InspectorRecords
from leaflab.storage import Store, StorageError


def snapshot():
    labels = ['early_blight', 'late_blight', 'leaf_mold']
    pair = {name: dict(condition='qwen_'+condition, title=condition,
                      model='Qwen/Qwen3-VL-4B-Instruct', revision='e'*40,
                      adapter_sha256=None if name == 'before' else 'a'*64)
            for name, condition in [('before', 'pretrained'), ('after', 'lora')]}
    prediction = dict(status='valid', predicted_label='early_blight', raw_text='<script>=leaf', reason=None)
    rows = [dict(image_id=f'{i:032x}', image_sha256='a'*64, group_id='group',
                 source_id='plantcity', split='comparison', label_id='early_blight',
                 before=copy.deepcopy(prediction), after=copy.deepcopy(prediction), outcome='still_correct')
            for i in range(30)]
    metric = dict(accuracy=1., macro_f1=1/3, correct=30, invalid=0)
    source = dict(source_id='plantcity', name='PlantCity', count=30, before=metric, after=metric,
                  outcomes=dict(improved=0, regressed=0, still_correct=30, still_incorrect=0, unresolved=0))
    return dict(schema_version=1, pair_id='qwen4b_leaf_pretrained_to_lora_v1', status='complete',
                labels=labels, pair=pair, provenance={'test_identity': 'generated'}, sources=[source], rows=rows)


@pytest.fixture
def records(tmp_path, monkeypatch):
    # C owns scientific admission; this small exact fixture exercises persistence
    # independently while C's full-population fixtures are developed concurrently.
    import leaflab.inspector.records as module
    monkeypatch.setattr(module, 'validate_snapshot', lambda value: None)
    return InspectorRecords(Store(tmp_path/'store', min_free_bytes=0))


def view():
    return dict(source_id='plantcity', outcome='', label_id='', query='', selected_ids=[])


def test_save_replay_is_identity_based_and_reopen_detached(records):
    report = records.save('save-one', snapshot(), title='Report', view=view())
    assert records.save('save-one', None, title='Report', view=view()) == report
    assert records.get_by_command('save-one') == report
    with pytest.raises(StorageError):
        records.save('save-one', snapshot(), title='Changed', view=view())
    report['snapshot']['rows'].clear()
    assert len(records.get(report['id'])['snapshot']['rows']) == 30
    assert records.list()[0]['pair_id'] == snapshot()['pair_id']


@pytest.mark.parametrize('field,value', [('title', 'x'*121), ('selected_ids', ['x']*25),
                                         ('query', 'x'*129), ('source_id', 'unknown')])
def test_closed_bounded_save_refuses(records, field, value):
    kwargs = dict(title='Report', view=view())
    if field == 'title':
        kwargs[field] = value
    else:
        kwargs['view'][field] = value
    with pytest.raises(StorageError):
        records.save('bad', snapshot(), **kwargs)
    assert records.list() == []


def test_snapshot_size_and_capacity_fail_before_publication(records):
    data = snapshot()
    data['rows'][0]['before']['raw_text'] = 'x'*(8*1024**2)
    with pytest.raises(StorageError):
        records.save('large', data, view=view())
    records.store.quota_bytes = 1
    with pytest.raises(StorageError):
        records.save('quota', snapshot(), view=view())
    assert records.list() == []


def test_reads_do_not_reserve_writer(records):
    report = records.save('read', snapshot(), view=view())
    writer = records.store.connect()
    try:
        writer.execute('BEGIN IMMEDIATE')
        assert records.get(report['id'])['id'] == report['id']
        assert records.list()
    finally:
        writer.rollback(); writer.close()


def test_stored_canonical_payload_tamper_refuses(records):
    report = records.save('tamper', snapshot(), view=view())
    with records.store._mutation() as db:
        db.execute('UPDATE inspector_reports SET snapshot_json=? WHERE id=?',
                   (json.dumps(snapshot()), report['id']))
    with pytest.raises(StorageError):
        records.get(report['id'])


def test_backup_restore_preserves_report_and_old_cases(records, tmp_path):
    case = records.store.create_case('Old case')
    report = records.save('backup', snapshot(), view=view())
    path = records.store.backup()
    assert records.store.verify_backup(path)['verified']
    records.store.restore_backup(path, tmp_path/'restored', min_free_bytes=0)
    other = InspectorRecords(Store(tmp_path/'restored', min_free_bytes=0))
    assert other.get(report['id']) == report
    assert other.store.get_case(case['id'])['title'] == 'Old case'


def test_old_backup_without_optional_table_remains_restorable(tmp_path):
    store = Store(tmp_path/'old', min_free_bytes=0)
    case = store.create_case('Original')
    path = store.backup()
    store.restore_backup(path, tmp_path/'restored-old', min_free_bytes=0)
    assert Store(tmp_path/'restored-old', min_free_bytes=0).get_case(case['id'])['title'] == 'Original'


def test_low_disk_refuses_new_save_but_replay_survives(records, monkeypatch):
    from collections import namedtuple
    saved = records.save('disk', snapshot(), view=view())
    usage = namedtuple('usage', 'total used free')
    monkeypatch.setattr('leaflab.storage.store.shutil.disk_usage', lambda _: usage(1000, 999, 1))
    records.store.min_free_bytes = 100
    with pytest.raises(StorageError): records.save('new-disk', snapshot(), view=view())
    assert records.save('disk', None, view=view()) == saved


def test_reopen_existing_records_requires_no_writable_capacity(records):
    report = records.save('readonly-open', snapshot(), view=view())
    records.store.quota_bytes = 1
    other = InspectorRecords(records.store)
    assert other.get(report['id']) == report


def test_snapshot_validator_not_bypassed_at_save_read_or_backup(records, monkeypatch):
    report = records.save('checked', snapshot(), view=view())
    def refuse(value):
        raise StorageError('Generated scientific integrity refusal.', 'integrity')
    monkeypatch.setattr('leaflab.inspector.records.validate_snapshot', refuse)
    for operation in (lambda: records.save('checked-new', snapshot(), view=view()),
                      lambda: records.get(report['id']), lambda: records.store.backup()):
        with pytest.raises(StorageError): operation()


def test_concurrent_identical_save_publishes_one_report(records):
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=2) as executor:
        reports = list(executor.map(lambda _: records.save('concurrent', snapshot(), view=view()), range(2)))
    assert reports[0] == reports[1] and len(records.list()) == 1


def test_backup_rejects_unknown_inspector_schema(records):
    records.save('schema', snapshot(), view=view())
    with records.store._mutation() as db:
        db.execute('CREATE INDEX unexpected_inspector_index ON inspector_reports(title)')
    with pytest.raises(StorageError): records.store.backup()


@pytest.mark.parametrize('context', [dict(outcome='invented'), dict(label_id='other'),
                                   dict(selected_ids=['f'*32]), dict(extra=True), dict(query='\x00')])
def test_view_does_not_change_or_escape_full_population(records, context):
    settings = view(); settings.update(context)
    with pytest.raises(StorageError): records.save('invalid-view', snapshot(), view=settings)
    assert records.list() == []


def test_admitted_case_id_is_not_a_saved_report_hex_id(records):
    data = snapshot(); data['rows'][0]['image_id'] = 'plantcity-0000'
    settings = view(); settings['selected_ids'] = ['plantcity-0000']
    assert records.save('native-case-id', data, view=settings)['view'] == settings


def test_case_identity_uses_exact_c_bound_not_independent_regex(records):
    data = snapshot(); data['rows'][0]['image_id'] = 'plantcity.'+'x'*150
    settings = view(); settings['selected_ids'] = [data['rows'][0]['image_id']]
    assert records.save('c-case-bound', data, view=settings)['view'] == settings


def test_full_c_contract_population_roundtrips_report_exports_and_backup(tmp_path):
    # Real C-owned validator/metric builder, generated 940 members, no bypass.
    from test_inspector_evidence import snapshot as full_snapshot
    from leaflab.inspector.exports import export_report
    data = full_snapshot()
    store = Store(tmp_path/'full', min_free_bytes=0)
    records = InspectorRecords(store)
    settings = view(); settings['selected_ids'] = [data['rows'][0]['image_id']]
    report = records.save('scientific-contract', data, view=settings)
    assert len(report['snapshot']['rows']) == 940
    assert {s['source_id']: s['count'] for s in report['snapshot']['sources']} == {
        'plantcity': 842, 'plantseg': 39, 'imtiaz': 59}
    assert json.loads(export_report(report, format='json')) == report
    assert b'All paired outcomes' in export_report(report, format='html')
    archive = store.backup()
    store.restore_backup(archive, tmp_path/'full-restored', min_free_bytes=0)
    reopened = InspectorRecords(Store(tmp_path/'full-restored', min_free_bytes=0))
    assert reopened.get(report['id']) == report
