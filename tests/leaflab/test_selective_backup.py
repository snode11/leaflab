import pytest
from leaflab.storage import Store,StorageError
from leaflab.selective.records import SelectiveRecords
from test_selective_records import setup,result


def test_generated_restore_preserves_and_interrupts_without_replay(tmp_path):
    records,u,j=setup(tmp_path);t=records.claim(j['id']);records.stage_result(j['id'],t,result(records,j))
    records.store.add_observation(u['case_id'],'original human note')
    archive=records.store.backup();assert records.store.verify_backup(archive)['verified']
    records.store.restore_backup(archive,tmp_path/'restored',min_free_bytes=0)
    other=SelectiveRecords(Store(tmp_path/'restored',min_free_bytes=0));saved=other.get(j['id'])
    assert saved['status']=='interrupted' and 'predicted_label' not in saved['result']
    assert other.store.health()['reserved_bytes']==0
    assert other.store.get_case(u['case_id'])['observations'][0]['note']=='original human note'
    assert records.get(j['id'])['status']=='running'


@pytest.mark.parametrize('corruption',['digest','result','table','events'])
def test_tampered_backup_refuses(tmp_path,corruption):
    records,u,j=setup(tmp_path,False)
    with records.store._mutation(None) as db:
        if corruption=='digest':db.execute("UPDATE selective_runs SET request_sha256=?",('0'*64,))
        if corruption=='result':db.execute("UPDATE selective_runs SET result_json='{}'")
        if corruption=='table':db.execute('CREATE INDEX unexpected ON selective_runs(status)')
        if corruption=='events':db.execute('DELETE FROM selective_events')
    with pytest.raises(StorageError):records.store.backup()


def test_old_backup_remains_valid(tmp_path):
    store=Store(tmp_path/'old',min_free_bytes=0);old=store.create_case('Old')
    archive=store.backup();store.restore_backup(archive,tmp_path/'restored',min_free_bytes=0)
    other=SelectiveRecords(Store(tmp_path/'restored',min_free_bytes=0))
    assert other.store.get_case(old['id'])['title']=='Old' and other.list_jobs()['total']==0


@pytest.mark.parametrize('outcome',['unavailable','withheld_scope','predicted'])
def test_terminal_restore_is_exact_with_old_bench_prediction(tmp_path,outcome):
    from test_testbench_records import request,valid_step,publish
    records,u,j=setup(tmp_path,outcome!='unavailable')
    if outcome!='unavailable':
        token=records.claim(j['id']);records.stage_result(j['id'],token,result(records,j,-.9 if outcome=='withheld_scope' else .6))
        records.finish_after_reap(j['id'],'completed')
    before=records.get(j['id']);bench=records.bench
    old=bench.create('old-run',request(bench));token=bench.claim(old['id'])
    publish(bench,old,token,valid_step(old));old_step=bench.get(old['id'])['steps'][0]
    archive=records.store.backup();records.store.restore_backup(archive,tmp_path/'restored',min_free_bytes=0)
    other=SelectiveRecords(Store(tmp_path/'restored',min_free_bytes=0))
    assert other.get(j['id'])==before
    if outcome=='unavailable':
        assert before['result']['timings']['total'] is None
        assert other.get(j['id'])['result']['timings']['total'] is None
        assert not any(other.get(j['id'])['result']['counts'].values())
    assert other.bench.get(old['id'])['steps'][0]==old_step
