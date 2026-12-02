"""Bench and legacy preservation through real generated SQLite/ZIP backups."""
import pytest

from leaflab.storage import Store, StorageError
from leaflab.testbench.records import TestBenchRecords
from test_app_storage import image_bytes
from test_testbench_records import request, valid_step, publish


def test_restore_preserves_old_records_and_committed_steps_without_resuming(tmp_path):
    store = Store(tmp_path/'source',min_free_bytes=0)
    old = store.create_case('Legacy history'); store.add_observation(old['id'],'human note')
    records = TestBenchRecords(store)
    run = records.create('run',request(records)); token = records.claim(run['id'])
    publish(records,run,token,valid_step(run))
    archive = store.backup()
    assert store.verify_backup(archive)['verified']
    store.restore_backup(archive,tmp_path/'restored',min_free_bytes=0)
    other = TestBenchRecords(Store(tmp_path/'restored',min_free_bytes=0))
    restored = other.get(run['id'])
    assert restored['status'] == 'interrupted' and restored['steps'][0] == records.get(run['id'])['steps'][0]
    assert restored['counts']['valid'] == 1 and restored['counts']['unattempted'] == 4
    assert other.store.health()['reserved_bytes'] == 0
    assert other.store.get_case(old['id'])['observations'][0]['note'] == 'human note'
    assert other.read_original(run['images'][0]['image_id']) == image_bytes()
    assert records.get(run['id'])['status'] == 'running'


def test_purged_legacy_case_original_is_included_by_bench_reference(tmp_path):
    store = Store(tmp_path/'source',min_free_bytes=0); records = TestBenchRecords(store)
    admitted = records.admit_upload('u','batch',image_bytes(),'private.jpg')
    store.trash_case(admitted['case_id']); store.purge_case(admitted['case_id'],'DELETE')
    archive = store.backup()
    store.restore_backup(archive,tmp_path/'restored',min_free_bytes=0)
    other = TestBenchRecords(Store(tmp_path/'restored',min_free_bytes=0))
    assert other.read_original(admitted['image']['image_id']) == image_bytes()
    assert other.get_import_by_command('u') == admitted


@pytest.mark.parametrize('corruption',['schema','image','step','request_digest'])
def test_backup_refuses_corrupt_bench_authority(tmp_path,corruption):
    store = Store(tmp_path/'source',min_free_bytes=0); records = TestBenchRecords(store)
    run = records.create('run',request(records))
    with store._mutation(None) as db:
        if corruption == 'schema': db.execute('CREATE INDEX unwanted ON bench_runs(status)')
        if corruption == 'image': db.execute("UPDATE bench_images SET preview_sha256='bad'")
        if corruption == 'step': db.execute('DELETE FROM bench_steps WHERE position=0')
        if corruption == 'request_digest': db.execute("UPDATE bench_runs SET request_sha256=?",('0'*64,))
    with pytest.raises(StorageError): store.backup()


def test_old_schema_backup_remains_compatible(tmp_path):
    store = Store(tmp_path/'old',min_free_bytes=0); old = store.create_case('Old')
    archive = store.backup(); store.restore_backup(archive,tmp_path/'restored',min_free_bytes=0)
    other = TestBenchRecords(Store(tmp_path/'restored',min_free_bytes=0))
    assert other.store.get_case(old['id'])['title'] == 'Old'
    assert other.list_runs()['total'] == 0
