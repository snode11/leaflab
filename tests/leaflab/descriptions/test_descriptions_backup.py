import pytest
from leaflab.storage import Store, StorageError
from leaflab.descriptions.records import DescriptionRecords
from test_descriptions_records import setup_records, fake_result


def test_completed_purge_backup_preserves_old_and_new(tmp_path):
    records, image, job = setup_records(tmp_path)
    old = records.store.create_case('Older record')
    records.store.add_observation(old['id'], 'human note')
    token = records.claim(job['id'])
    records.stage_result(job['id'], token, fake_result(records.snapshot(job['id'])))
    done = records.finish_after_reap(job['id'], 'completed')
    with records.store.connect() as db:
        case = db.execute('SELECT case_id FROM description_images WHERE image_id=?',
                          (image['image_id'],)).fetchone()[0]
    records.store.trash_case(case); records.store.purge_case(case, 'DELETE')
    before = records.read_original(image['image_id'])
    archive = records.store.backup()
    assert records.store.verify_backup(archive)['verified']
    records.store.restore_backup(archive, tmp_path/'restored', min_free_bytes=0)
    other = DescriptionRecords(Store(tmp_path/'restored', min_free_bytes=0))
    assert other.get(job['id']) == done
    assert other.read_original(image['image_id']) == before
    assert other.read_preview(image['image_id']) == records.read_preview(image['image_id'])
    assert other.store.get_case(old['id'])['observations'][0]['note'] == 'human note'


def test_staged_backup_restores_interrupted_not_completed(tmp_path):
    records, _, job = setup_records(tmp_path)
    token = records.claim(job['id'])
    records.stage_result(job['id'], token, fake_result(records.snapshot(job['id'])))
    archive = records.store.backup()
    assert records.store.health()['reserved_bytes'] == 1024**2
    records.store.restore_backup(archive, tmp_path/'restored', min_free_bytes=0)
    other = DescriptionRecords(Store(tmp_path/'restored', min_free_bytes=0))
    assert other.get(job['id'])['status'] == 'interrupted'
    assert other.get(job['id'])['result'] is None
    assert other.store.health()['reserved_bytes'] == 0


def test_old_backup_adds_empty_namespace(tmp_path):
    store = Store(tmp_path/'old', min_free_bytes=0)
    case = store.create_case('old')
    archive = store.backup()
    store.restore_backup(archive, tmp_path/'new', min_free_bytes=0)
    records = DescriptionRecords(Store(tmp_path/'new', min_free_bytes=0))
    assert records.list_jobs()['total'] == 0
    assert records.store.get_case(case['id'])['title'] == 'old'


@pytest.mark.parametrize('change', ['partial','trigger','digest','result','blob'])
def test_backup_refuses_tamper(tmp_path, change):
    records, image, job = setup_records(tmp_path)
    token = records.claim(job['id'])
    records.stage_result(job['id'], token, fake_result(records.snapshot(job['id'])))
    with records.store._mutation(None) as db:
        if change == 'partial': db.execute('DROP TABLE description_imports')
        if change == 'trigger': db.execute('CREATE TRIGGER unexpected AFTER INSERT ON cases BEGIN SELECT 1; END')
        if change == 'digest': db.execute("UPDATE description_jobs SET request_sha256=?", ('0'*64,))
        if change == 'result': db.execute("UPDATE description_jobs SET result_json='{}'")
    if change == 'blob': (records.store.root/'blobs'/(image['input_sha256']+'.bin')).write_bytes(b'bad')
    with pytest.raises(StorageError): records.store.backup()


def test_addition_preserves_every_older_namespace_through_restore(tmp_path):
    """Existing generated producers create the old rows; no model/evidence files."""
    from leaflab.app.jobs import JobStore
    from leaflab.assistant.records import AssistantRecords
    from leaflab.evidence.persistence import EvidencePersistence
    from leaflab.evidence.robustness_store import RobustnessStore
    from leaflab.curation.records import CurationRecords
    from leaflab.inspector.records import InspectorRecords
    from leaflab.testbench.records import TestBenchRecords
    from test_assistant_collections import setup_collections
    from test_curation_records import Collections, completed
    from test_inspector_evidence import snapshot as inspector_snapshot
    from test_testbench_records import request
    from test_app_storage import image_bytes
    store = Store(tmp_path/'mixed', min_free_bytes=0)
    old = store.create_case('Old library'); store.add_observation(old['id'], 'Human note')
    image = store.import_image(old['id'], image_bytes())
    jobs = JobStore(store)
    job = jobs.enqueue('legacy', old['id'], [image['id']], ['compact'])
    jobs.stop(job['id'])
    collections = setup_collections(tmp_path, store)
    source_id = collections.items('source')[0]['id']
    assistant = AssistantRecords(store, collections)
    assistant_job = assistant.enqueue('assistant', 'describe', {'item_id':source_id})
    assistant.cancel_job(assistant_job['id'])
    evidence = EvidencePersistence(store, collections.evidence)
    evidence.add_note(source_id, 'Preserved evidence note')
    robust = RobustnessStore(store, collections.evidence)
    run = robust.create_run(command_id='robust', item_id=source_id, model_id='compact',
                            transform={'kind':'brightness','factor':1})
    robust.fail_run(run['id'], 'runtime_failure')
    curated = Collections(); curation = CurationRecords(store, curated)
    completed((store, curated, curation))
    inspector = InspectorRecords(store)
    inspector.save('report', inspector_snapshot(), title='Generated historical report')
    bench = TestBenchRecords(store)
    run = bench.create('bench', request(bench))
    bench.finish_after_reap(run['id'], 'cancelled')
    def snapshot(db):
        tables = [r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")
                  if not r[0].startswith('description_')]
        return {name:[tuple(r) for r in db.execute('SELECT * FROM '+name+' ORDER BY rowid')] for name in tables}
    with store.connect() as db: before = snapshot(db)
    records = DescriptionRecords(store)
    records.admit_upload('new-photo', image_bytes())
    # New import intentionally adds a library case/image, not old-row edits.
    with store.connect() as db: after = snapshot(db)
    for table, rows in before.items():
        assert all(row in after[table] for row in rows)
        if table not in ('cases','images'): assert after[table] == rows
    archive = store.backup()
    store.restore_backup(archive, tmp_path/'mixed-restored', min_free_bytes=0)
    restored = Store(tmp_path/'mixed-restored', min_free_bytes=0)
    with restored.connect() as db: assert snapshot(db) == after
