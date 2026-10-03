"""Curation controller fixtures: no admitted models, images or native execution."""
import hashlib

import pytest

from leaflab.app.curation import query_pool, ranked_collection, validate_build
from leaflab.curation.selection import select_collection


def index_fixture(count=130):
    members = [dict(id=f'{i:032x}', image_sha256=hashlib.sha256(str(i).encode()).hexdigest(),
                    group_id=None, collection_id='source') for i in range(count)]
    encoders = {}
    features = {}
    for n, role in enumerate(('vlm', 'specialist', 'initialization')):
        identity = dict(encoder_id='clip' if role == 'vlm' else 'dino',
                        checkpoint_sha256=str(n+1)*64, preprocessing_id='original', dimensions=2)
        encoders[role] = identity
        vectors = {m['id']: [1., 0.] for m in members}
        features[role] = dict(identity=identity, original=vectors, reflected=dict(vectors))
    return dict(id='index', membership=members, encoders=encoders, features=features,
                source_identity={'manifest_sha256': 'a'*64})


def test_entire_gallery_ranked_before_duplicate_component_cap():
    index = index_fixture()
    # First 110 ranked members collapse to one group. A display limit of 100
    # would irretrievably lose the 20 additional representatives.
    for row in index['membership'][:110]:
        row['group_id'] = 'shared'
    pool = query_pool(index, [1., 0.], query_id='query')
    assert pool['ranked_ids'] == [index['membership'][0]['id']] + [
        r['id'] for r in index['membership'][110:]]
    assert len(pool['members']) == 21
    assert select_collection(pool, method_id='C5')['returned_count'] == 12


def test_image_query_excludes_exact_content_and_group_before_cap():
    index = index_fixture(8)
    first, second = index['membership'][:2]
    second['group_id'] = first['group_id'] = 'query-group'
    pool = query_pool(index, [1., 0.], query_id=first['id'], exclude_ids=(first['id'],))
    assert set(pool['ranked_ids']) == {r['id'] for r in index['membership'][2:]}
    assert all(set(f['original']) == set(pool['ranked_ids']) for f in pool['features'].values())


def test_existing_library_query_outside_gallery_can_exclude_its_content():
    index = index_fixture(8)
    query_sha = index['membership'][0]['image_sha256']
    pool = query_pool(index, [1., 0.], query_id='outside', exclude_hashes=(query_sha,))
    assert index['membership'][0]['id'] not in pool['ranked_ids']
    assert len(pool['ranked_ids']) == 7


@pytest.mark.parametrize('changes', [dict(count=True), dict(count=7), dict(method_id='default'),
                                    dict(query_text=''), dict(image_id='x'), dict(path='/private')])
def test_build_body_is_explicit_closed_and_bounded(changes):
    body = dict(command_id='one', collection_id='source', count=12, method_id='C5', query_text='leaf')
    body.update(changes)
    with pytest.raises(ValueError):
        validate_build(body)


@pytest.mark.parametrize('count', [6, 12, 24])
def test_valid_build_keeps_exact_text_and_explicit_method(count):
    body = dict(command_id='one', collection_id='source', count=count, method_id='C0', query_text=' leaf ')
    assert validate_build(body) == {k: v for k, v in body.items() if k != 'command_id'}


def test_search_order_is_a_separate_model_light_product_baseline():
    index = index_fixture(130)
    for row in index['membership'][:110]:
        row['group_id'] = 'shared'
    index['features'] = {'vlm': index['features']['vlm']}
    index['encoders'] = {'vlm': index['encoders']['vlm']}
    selection, baseline = ranked_collection(index, [1., 0.], query_id='query', count=24)
    assert selection['method_id'] == 'search_order'
    assert selection['returned_count'] == 21 and selection['shortage'] == 3
    assert selection['eligible_for_automatic_metrics'] is False
    assert selection['selected_ids'] == baseline['ranked_ids']
    assert 'features' not in baseline and selection['diagnostics'] == {}
    assert selection['config'] == dict(recipe_id='search_order', maximum_pool=60)
    assert all(r['reason'] == 'search_order' for r in selection['items'])
    assert selection['automatic_selected_ids'] == selection['selected_ids']


class Feature:
    events = []
    active = None
    on_encode = None

    @staticmethod
    def identity_for(root, role):
        n = ('vlm', 'specialist', 'initialization').index(role)
        return dict(encoder_id='clip' if role == 'vlm' else 'dino',
                    checkpoint_sha256=str(n+1)*64, preprocessing_id='original', dimensions=2)

    def __init__(self, root, role, *, cancellation=None):
        self.role = role
        self.cancellation = cancellation

    def __enter__(self):
        assert type(self).active is None
        type(self).active = self.role
        self.events.append(('enter', self.role))
        return self

    def __exit__(self, *args):
        self.events.append(('exit', self.role))
        type(self).active = None

    def identity(self):
        return self.identity_for(None, self.role)

    def provenance(self):
        assert type(self).active == self.role
        return dict(schema_version=1, role=self.role, encoder_identity=self.identity(),
                    preprocessing={'recipe': 'synthetic-native'},
                    views={'original': 'original', 'reflected': 'horizontal'},
                    native_identity={'checkpoint_sha256': self.identity()['checkpoint_sha256']},
                    producer={'adapter_version': 'synthetic-feature', 'adapter_sha256': 'e'*64,
                              'native': {'source_sha256': 'f'*64}},
                    runtime={'python': 'fixture', 'torch': 'fixture', 'device': 'cpu',
                             'dtype': 'float32', 'threads': 2, 'batch_size': 1})

    def encode_image(self, data, *, reflected=False):
        self.events.append(('image', self.role, reflected))
        if type(self).on_encode:
            type(self).on_encode()
        return [1., 0.]

    def encode_text(self, text):
        assert self.role == 'vlm'
        self.events.append(('text', text))
        return [1., 0.]


@pytest.fixture
def runtime_context(tmp_path):
    from leaflab.storage import Store
    from leaflab.curation.records import CurationRecords
    from test_assistant_collections import setup_collections
    store = Store(tmp_path/'workspace', min_free_bytes=0)
    collections = setup_collections(tmp_path, store)
    records = CurationRecords(store, collections)
    Feature.events = []
    Feature.active = None
    Feature.on_encode = None
    return store, collections, records


def execute(context, root, job):
    from leaflab.app.curation import execute_curation_job
    _, collections, records = context
    execute_curation_job(records, collections, root, job['id'], feature_factory=Feature,
                         identity_factory=Feature.identity_for)
    return records.get_job(job['id'])


def test_worker_entry_exists_without_optional_imports():
    import sys
    from leaflab.app import curation
    assert callable(getattr(curation, 'execute_curation_job', None))
    assert not ({'torch', 'open_clip', 'transformers'} & set(sys.modules))


def test_routes_and_shared_scheduler_have_explicit_curation_seams():
    from leaflab.app import curation
    from leaflab.app.evidence import EvidenceController
    from leaflab.app.server import STATIC
    assert callable(getattr(curation, 'CurationService', None))
    for name in ('attach_curation', 'submit_curation', 'cancel_curation'):
        assert callable(getattr(EvidenceController, name, None))
    assert {f'/curation{x}' for x in ('.mjs', '-view.mjs', '.css')} <= set(STATIC)


@pytest.mark.parametrize('terminal', ['cancel', 'deadline', 'exit'])
def test_curation_uses_existing_slot_and_terminal_command_never_resends(runtime_context, tmp_path, terminal, monkeypatch):
    from leaflab.app.evidence import EvidenceController, EvidenceError
    from test_assistant_backend import Process
    store, _, records = runtime_context
    controller = EvidenceController(store, tmp_path)
    controller.attach_curation(records)
    made = []
    def process(**kw):
        value = Process(**kw)
        made.append(value)
        return value
    from unittest.mock import patch
    with patch('leaflab.app.evidence.multiprocessing.get_context') as spawn:
        spawn.return_value.Process.side_effect = process
        request = dict(collection_id='source', count=6, method_id='search_order', query_text='leaf')
        job = controller.submit_curation('one', request)
        assert len(made) == 1 and made[0].target.__name__ == '_run_curation'
        assert controller.submit_curation('one', request)['id'] == job['id']
        with pytest.raises(EvidenceError):
            controller.submit_curation('other', request)
        assert len(records.list_jobs()) == 1
        controller.tick()
        assert len(made) == 1
        if terminal == 'cancel':
            controller.cancel_curation(job['id'])
        elif terminal == 'deadline':
            monkeypatch.setattr('leaflab.app.evidence.time.monotonic', lambda: controller._assistant_started + 7201)
            controller.tick()
        else:
            made[0].alive = False
            controller.tick()
        assert records.get_job(job['id'])['status'] == {
            'cancel': 'cancelled', 'deadline': 'failed', 'exit': 'interrupted'}[terminal]
        assert made[0].closed and controller._lens_process is None
        assert controller.submit_curation('one', request)['status'] != 'queued'
        assert len(made) == 1 and store.health()['reserved_bytes'] == 0


def test_actual_service_save_reopen_export_model_free(runtime_context, tmp_path, monkeypatch):
    from leaflab.app.curation import CurationService
    from leaflab.app.evidence import EvidenceController
    store, collections, records = runtime_context
    controller = EvidenceController(store, tmp_path)
    service = CurationService(store, tmp_path, controller, collections=collections, records=records)
    request = dict(collection_id='source', count=6, method_id='search_order', query_text='leaf')
    job = records.enqueue('one', request)
    assert execute(runtime_context, tmp_path, job)['status'] == 'completed'
    saved = service.handle('POST', '/api/curation/collections', {}, dict(command_id='save', job_id=job['id']))[1]
    assert 'result' in saved and 'snapshot' not in saved
    def forbidden(*args, **kw):
        raise AssertionError('No model or source admission on saved GET/export')
    monkeypatch.setattr('leaflab.app.curation.execute_curation_job', forbidden)
    monkeypatch.setattr('leaflab.assistant.collections.AssistantCollections', forbidden)
    lazy = CurationService(store, tmp_path, controller, records=records)
    assert lazy.handle('GET', '/api/curation/jobs', {}, None)[0] == 200
    assert lazy.handle('GET', '/api/curation/collections', {}, None)[1]['collections'][0]['id'] == saved['id']
    assert lazy.handle('GET', '/api/curation/collections/'+saved['id'], {}, None)[1] == saved
    for fmt in ('html', 'json', 'csv'):
        code, data, _ = lazy.handle('GET', '/api/curation/collections/'+saved['id']+'/export', {'format': fmt}, None)
        assert code == 200 and data and str(tmp_path).encode() not in data


def test_cached_image_query_reuses_gallery_vector_without_encoder(runtime_context, tmp_path):
    _, collections, records = runtime_context
    request = dict(collection_id='source', count=6, method_id='search_order', query_text='leaf')
    assert execute(runtime_context, tmp_path, records.enqueue('index', request))['status'] == 'completed'
    Feature.events = []
    query = dict(collection_id='source', count=6, method_id='search_order', image_id=collections.items('source')[0]['id'])
    completed = execute(runtime_context, tmp_path, records.enqueue('image', query))
    assert completed['status'] == 'completed', completed
    assert completed['result']['selection']['selected_ids'] == []
    assert Feature.events == []


def test_contact_sheet_uses_only_selected_sanitized_previews(runtime_context, tmp_path):
    from leaflab.app.curation import CurationService
    from leaflab.app.evidence import EvidenceController
    store, collections, records = runtime_context
    service = CurationService(store, tmp_path, EvidenceController(store, tmp_path),
                              collections=collections, records=records)
    job = records.enqueue('one', dict(collection_id='source', count=6, method_id='search_order', query_text='leaf'))
    assert execute(runtime_context, tmp_path, job)['status'] == 'completed'
    saved = records.save('save', job['id'])
    path = '/api/curation/collections/'+saved['id']+'/export'
    code, data, mime = service.handle('GET', path, {'format': 'html', 'include_thumbnails': '1'}, None)
    assert code == 200 and b'data:image/jpeg;base64,' in data and mime.startswith('text/html')
    with pytest.raises(ValueError):
        service.handle('GET', path, {'include_thumbnails': 'yes'}, None)


def test_saved_library_image_can_query_a_different_existing_gallery(runtime_context, tmp_path):
    from test_app_storage import image_bytes
    store, collections, records = runtime_context
    case = store.create_case('generated query')
    store.import_image(case['id'], image_bytes('white'))
    item = collections.items('case_'+case['id'])[0]
    job = records.enqueue('outside', dict(collection_id='source', count=6, method_id='search_order', image_id=item['id']))
    result = execute(runtime_context, tmp_path, job)
    assert result['status'] == 'completed', result
    assert len(result['result']['selection']['selected_ids']) == 1
    assert [e for e in Feature.events if e[0] == 'image'] == [('image', 'vlm', False), ('image', 'vlm', False)]


def test_curation_and_existing_assistant_library_share_one_worker(runtime_context, tmp_path):
    from unittest.mock import patch
    from leaflab.assistant.records import AssistantRecords
    from leaflab.app.evidence import EvidenceController, EvidenceError
    from test_assistant_backend import Process
    store, collections, records = runtime_context
    controller = EvidenceController(store, tmp_path)
    controller.attach_curation(records)
    assistant = AssistantRecords(store, collections)
    controller.attach_assistant(assistant)
    request = dict(collection_id='source', count=6, method_id='search_order', query_text='leaf')
    with patch('leaflab.app.evidence.multiprocessing.get_context') as spawn:
        spawn.return_value.Process.side_effect = lambda **kw: Process(**kw)
        first = controller.submit_curation('curation', request)
        with pytest.raises(EvidenceError):
            controller.submit_assistant('find', 'find', dict(collection_id='source', query_text='leaf'))
        assert assistant.list_jobs() == []
        controller.cancel_curation(first['id'])
        second = controller.submit_assistant('find', 'find', dict(collection_id='source', query_text='leaf'))
        with pytest.raises(EvidenceError):
            controller.submit_curation('other', request)
        controller.cancel_assistant(second['id'])
        with patch.object(controller.jobs, 'list', return_value=[dict(status='running')]):
            with pytest.raises(EvidenceError):
                controller.submit_curation('library-busy', request)


def test_restart_and_spawn_failure_are_durable_without_resend(runtime_context, tmp_path):
    from unittest.mock import patch
    from leaflab.app.evidence import EvidenceController
    store, _, records = runtime_context
    controller = EvidenceController(store, tmp_path)
    controller.attach_curation(records)
    request = dict(collection_id='source', count=6, method_id='search_order', query_text='leaf')
    with patch('leaflab.app.evidence.multiprocessing.get_context', side_effect=RuntimeError('SECRET /private')):
        failed = controller.submit_curation('failed', request)
    assert failed['status'] == 'failed' and failed['error'] == 'worker_failure'
    pending = records.enqueue('queued', request)
    with patch('leaflab.assistant.collections.AssistantCollections', side_effect=AssertionError('source')):
        EvidenceController(store, tmp_path)
    assert records.get_job(pending['id'])['status'] == 'interrupted'
    assert 'SECRET' not in str(records.list_jobs()) and store.health()['reserved_bytes'] == 0


def test_http_curation_routes_authentication_and_origin(runtime_context, tmp_path):
    import json
    import threading
    from unittest.mock import patch
    from leaflab.app.curation import CurationService
    from leaflab.app.evidence import EvidenceController
    from leaflab.app.server import make_server
    from test_app_server import request, login
    from test_assistant_backend import Process
    store, collections, records = runtime_context
    controller = EvidenceController(store, tmp_path)
    server = make_server(store, tmp_path, controller=controller)
    server.curation_service = CurationService(store, tmp_path, controller, collections=collections, records=records)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        assert request(server, '/api/curation/jobs')[0] == 401
        cookie = login(server)
        assert request(server, '/api/curation/collections', cookie=cookie)[0] == 200
        body = dict(command_id='http', collection_id='source', count=6, method_id='search_order', query_text='leaf')
        assert request(server, '/api/curation/build', method='POST', body=body, cookie=cookie, origin=False)[0] == 403
        with patch('leaflab.app.evidence.multiprocessing.get_context') as spawn:
            spawn.return_value.Process.side_effect = lambda **kw: Process(**kw)
            status, _, raw = request(server, '/api/curation/build', method='POST', body=body, cookie=cookie)
            assert status == 201
            job = json.loads(raw)
            status, _, raw = request(server, '/api/curation/build', method='POST', body=body, cookie=cookie)
            assert status == 201 and json.loads(raw)['id'] == job['id']
        assert request(server, '/api/curation/jobs/'+job['id'], cookie=cookie)[0] == 200
        assert request(server, '/api/curation/jobs/'+job['id']+'/cancel', method='POST', body={}, cookie=cookie)[0] == 200
    finally:
        controller.shutdown()
        server.shutdown(); server.server_close(); thread.join()


def test_quota_refuses_before_process_spawn_or_durable_job(runtime_context, tmp_path):
    from unittest.mock import patch
    from leaflab.app.evidence import EvidenceController
    from leaflab.storage import StorageError
    store, _, records = runtime_context
    controller = EvidenceController(store, tmp_path)
    controller.attach_curation(records)
    store.quota_bytes = 1
    request = dict(collection_id='source', count=6, method_id='search_order', query_text='leaf')
    with patch('leaflab.app.evidence.multiprocessing.get_context', side_effect=AssertionError('No process on quota refusal')):
        with pytest.raises(StorageError):
            controller.submit_curation('quota', request)
    assert records.list_jobs() == [] and store.health()['reserved_bytes'] == 0


def test_executing_a_completed_job_does_not_repeat_any_encoding(runtime_context, tmp_path):
    _, _, records = runtime_context
    job = records.enqueue('once', dict(collection_id='source', count=6, method_id='C5', query_text='leaf'))
    original = execute(runtime_context, tmp_path, job)
    assert original['status'] == 'completed'
    Feature.events = []
    assert execute(runtime_context, tmp_path, job) == original
    assert Feature.events == []


def test_full_profile_records_its_own_native_provenance_not_a_partial_basic_claim(runtime_context, tmp_path):
    _, _, records = runtime_context
    basic = records.enqueue('basic', dict(collection_id='source', count=6, method_id='search_order', query_text='leaf'))
    assert execute(runtime_context, tmp_path, basic)['status'] == 'completed'
    Feature.events = []
    full = records.enqueue('full', dict(collection_id='source', count=6, method_id='C5', query_text='leaf'))
    assert execute(runtime_context, tmp_path, full)['status'] == 'completed'
    images = [event for event in Feature.events if event[0] == 'image']
    assert images == [('image', 'vlm', False), ('image', 'vlm', True), ('image', 'specialist', False),
                      ('image', 'specialist', True), ('image', 'initialization', False),
                      ('image', 'initialization', True)]


def test_search_order_projects_full_authenticated_index_without_image_forwards(runtime_context, tmp_path):
    _, _, records = runtime_context
    full = records.enqueue('full', dict(collection_id='source', count=6, method_id='C5', query_text='leaf'))
    assert execute(runtime_context, tmp_path, full)['status'] == 'completed'
    Feature.events = []
    basic = records.enqueue('basic', dict(collection_id='source', count=6, method_id='search_order', query_text='leaf'))
    result = execute(runtime_context, tmp_path, basic)
    assert result['status'] == 'completed'
    assert Feature.events == [('enter', 'vlm'), ('text', 'leaf'), ('exit', 'vlm')]
    index = records.latest_index('source', {'vlm': Feature.identity_for(None, 'vlm')})
    assert index['features']['vlm']['reflected'] is None
    assert set(index['encoders']) == {'vlm'} and result['result']['pool'] is None


def test_genuine_session_provenance_is_retained_and_copied_on_projection(runtime_context, tmp_path):
    _, _, records = runtime_context
    full = records.enqueue('full', dict(collection_id='source', count=6, method_id='C5', query_text='leaf'))
    assert execute(runtime_context, tmp_path, full)['status'] == 'completed'
    identities = {role: Feature.identity_for(None, role) for role in ('vlm', 'specialist', 'initialization')}
    index = records.latest_index('source', identities)
    assert set(index['provenance']) == set(identities)
    for role, proof in index['provenance'].items():
        assert proof['role'] == role and proof['encoder_identity'] == identities[role]
        assert proof['producer']['adapter_version'] == 'synthetic-feature'
        assert proof['runtime']['device'] == 'cpu'
    basic = records.enqueue('basic', dict(collection_id='source', count=6, method_id='search_order', query_text='leaf'))
    assert execute(runtime_context, tmp_path, basic)['status'] == 'completed'
    projected = records.latest_index('source', {'vlm': identities['vlm']})
    assert projected['provenance'] == {'vlm': index['provenance']['vlm']}


@pytest.mark.parametrize('operation', ['get', 'list', 'tick'])
def test_model_free_job_reads_do_not_compete_with_a_curation_writer(runtime_context, tmp_path, operation):
    """Same real transaction as save; no fake DB, lowered timeout or native work."""
    from leaflab.app.evidence import EvidenceController
    from test_app_storage import image_bytes
    store, _, _ = runtime_context
    controller = EvidenceController(store, tmp_path)
    case = store.create_case('generated classification history')
    image = store.import_image(case['id'], image_bytes())
    job = controller.jobs.enqueue('classified', case['id'], [image['id']], ['compact'])
    controller.jobs.cancel(job['id'])
    with store._mutation(None) as writer:
        assert writer.execute('PRAGMA journal_mode').fetchone()[0] == 'wal'
        # BEGIN IMMEDIATE is held by curation save/publication. Readers should
        # see committed history without reserving SQLite's sole writer slot.
        if operation == 'get':
            assert controller.jobs.get(job['id'])['status'] == 'cancelled'
        elif operation == 'list':
            assert controller.jobs.list()[0]['id'] == job['id']
        else:
            controller.tick()
            assert controller.error is None and not controller._stopping.is_set()
            assert controller._process is None and controller._lens_process is None


def test_successful_child_reap_itself_preserves_completed_job_and_idle_controller(runtime_context, tmp_path):
    from unittest.mock import patch
    from leaflab.app.evidence import EvidenceController
    from test_assistant_backend import Process
    store, _, records = runtime_context
    controller = EvidenceController(store, tmp_path)
    controller.attach_curation(records)
    with patch('leaflab.app.evidence.multiprocessing.get_context') as spawn:
        spawn.return_value.Process.side_effect = lambda **kw: Process(**kw)
        job = controller.submit_curation('done', dict(collection_id='source', count=6, method_id='C5', query_text='leaf'))
        completed = execute(runtime_context, tmp_path, job)
        assert completed['status'] == 'completed'
        process = controller._lens_process
        process.alive = False
        controller.tick()
        controller.tick()
        assert process.closed and controller._lens_process is None
        assert controller.error is None and not controller._stopping.is_set()
        assert records.get_job(job['id']) == completed


def test_background_controller_survives_curation_writer_without_native_work(runtime_context, tmp_path):
    import threading
    from leaflab.app.evidence import EvidenceController
    store, _, _ = runtime_context
    controller = EvidenceController(store, tmp_path)
    attempted = threading.Event()
    caught = []
    tick = controller.tick
    def observed_tick():
        try:
            return tick()
        except Exception as exc:
            caught.append(type(exc).__name__)
            raise
        finally:
            attempted.set()
    controller.tick = observed_tick  # Observe real idle SQL; do not replace it.
    try:
        with store._mutation(None):
            controller.start()
            assert attempted.wait(12), 'Controller did not attempt its normal idle tick.'
            assert caught == [], caught
            assert controller.error is None
    finally:
        controller.shutdown()


def test_job_mutations_still_require_the_existing_immediate_writer_slot(runtime_context, tmp_path):
    from leaflab.app.evidence import EvidenceController
    from leaflab.app.jobs import JobError
    store, _, _ = runtime_context
    controller = EvidenceController(store, tmp_path)
    with store._mutation(None):
        with pytest.raises(JobError, match='Job storage operation failed'):
            # The unchanged 10-second busy timeout is intentional here. Unlike
            # get/list, a mutation must not enter while another writer owns it.
            with controller.jobs.db():
                pytest.fail('Mutation acquired a competing writer transaction.')


def test_job_read_transactions_are_query_only_and_snapshot_consistent(runtime_context, tmp_path):
    from leaflab.app.evidence import EvidenceController
    from leaflab.app.jobs import JobError
    from test_app_storage import image_bytes
    store, _, _ = runtime_context
    controller = EvidenceController(store, tmp_path)
    case = store.create_case('generated history')
    image = store.import_image(case['id'], image_bytes())
    job = controller.jobs.enqueue('snapshot', case['id'], [image['id']], ['compact'])
    with controller.jobs.db(read_only=True) as reader:
        assert reader.execute('SELECT status FROM jobs WHERE id=?', (job['id'],)).fetchone()[0] == 'queued'
        controller.jobs.cancel(job['id'])
        assert reader.execute('SELECT status FROM jobs WHERE id=?', (job['id'],)).fetchone()[0] == 'queued'
    assert controller.jobs.get(job['id'])['status'] == 'cancelled'
    with pytest.raises(JobError):
        with controller.jobs.db(read_only=True) as reader:
            reader.execute("UPDATE jobs SET phase='queued'")
    assert controller.jobs.get(job['id'])['phase'] == 'finished'


@pytest.mark.parametrize('method', ['search_order', 'C5'])
def test_actual_store_worker_profiles_and_reused_index(runtime_context, tmp_path, method):
    store, collections, records = runtime_context
    request = dict(collection_id='source', count=12, method_id=method, query_text=' leaf ')
    job = records.enqueue('first', request)
    completed = execute(runtime_context, tmp_path, job)
    assert completed['status'] == 'completed', completed
    result = completed['result']
    assert set(result) == {'schema_version', 'kind', 'query', 'pool', 'selection', 'items',
                           'experimental', 'limitations'}
    assert result['query'] == request and result['experimental'] == (method != 'search_order')
    assert result['selection']['returned_count'] == 1
    assert result['selection']['shortage'] == 11
    images = [event for event in Feature.events if event[0] == 'image']
    assert len(images) == (1 if method == 'search_order' else 6)
    roles = [event[1] for event in Feature.events if event[0] == 'enter']
    assert roles == (['vlm'] if method == 'search_order' else ['vlm', 'specialist', 'initialization'])
    assert Feature.active is None and store.health()['reserved_bytes'] == 0
    Feature.events = []
    second = records.enqueue('second', request)
    assert execute(runtime_context, tmp_path, second)['status'] == 'completed'
    assert not any(event[0] == 'image' for event in Feature.events)
    assert [event for event in Feature.events if event[0] == 'enter'] == [('enter', 'vlm')]


def test_cancel_during_features_publishes_no_index_or_result(runtime_context, tmp_path):
    _, _, records = runtime_context
    job = records.enqueue('cancel', dict(collection_id='source', count=6, method_id='C5', query_text='leaf'))
    Feature.on_encode = lambda: records.cancel_job(job['id'])
    assert execute(runtime_context, tmp_path, job)['status'] == 'cancelled'
    assert records.get_job(job['id'])['result'] is None
    assert records.latest_index('source', {r: Feature.identity_for(None, r)
        for r in ('vlm', 'specialist', 'initialization')}) is None
    assert Feature.active is None


def test_known_bad_source_bytes_fail_without_publishing(runtime_context, tmp_path):
    _, _, records = runtime_context
    job = records.enqueue('changed', dict(collection_id='source', count=6, method_id='search_order', query_text='leaf'))
    (tmp_path/'images/0.jpg').write_bytes(b'changed synthetic input')
    result = execute(runtime_context, tmp_path, job)
    assert result['status'] == 'failed' and result['result'] is None
    assert not any(event[0] == 'image' for event in Feature.events)


def test_feature_exception_is_sanitized_and_encoder_released(runtime_context, tmp_path):
    _, _, records = runtime_context
    job = records.enqueue('failed', dict(collection_id='source', count=6, method_id='C5', query_text='leaf'))
    def fail():
        raise RuntimeError('SECRET /private/path')
    Feature.on_encode = fail
    result = execute(runtime_context, tmp_path, job)
    assert result['status'] == 'failed' and result['error'] == 'runtime_failure'
    assert 'SECRET' not in str(records.list_jobs()) and Feature.active is None
