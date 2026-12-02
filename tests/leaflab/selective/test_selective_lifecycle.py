import time
from types import SimpleNamespace
import pytest
from leaflab.app.evidence import EvidenceController
from leaflab.storage import Store,StorageError
from leaflab.selective.records import SelectiveRecords
from leaflab.testbench.records import TestBenchRecords
from test_descriptions_lifecycle import Process
from test_selective_records import result
from selective_generated import policy_document,generated_policy
from test_app_storage import image_bytes


def setup(tmp_path):
    store=Store(tmp_path/'w',min_free_bytes=0)
    controller=EvidenceController(store,tmp_path)
    bench=TestBenchRecords(store)
    image=bench.admit_upload('u','b',image_bytes(),'generated.png')['image']
    records=SelectiveRecords(store);controller.attach_selective(records)
    return controller,records,image


def active(tmp_path,stubborn=False):
    c,r,image=setup(tmp_path)
    job=r.create('job',image['image_id'],policy=policy_document());token=r.claim(job['id'])
    p=Process(stubborn=stubborn);p.pid=1
    c._lens_kind='selective';c._lens_run_id=job['id'];c._lens_process=p
    c._assistant_started=time.monotonic()
    return c,r,job,token,p


@pytest.mark.parametrize('outcome',['success','failure','crash','empty','timeout'])
def test_parent_truth_and_reap(tmp_path,outcome):
    c,r,j,t,p=active(tmp_path)
    if outcome in ('success','crash'):r.stage_result(j['id'],t,result(r,j))
    if outcome=='failure':r.stage_error(j['id'],t,'runtime_failure')
    if outcome=='timeout':c._assistant_started-=301
    else:p.alive=False;p.exitcode=1 if outcome=='crash' else 0
    c.tick();done=r.get(j['id'])
    assert done['status']==dict(success='completed',failure='failed',crash='interrupted',empty='interrupted',timeout='failed')[outcome]
    if outcome!='success':assert done['result'] is None or 'predicted_label' not in done['result']
    assert r.store.health()['reserved_bytes']==0 and p.closed and c._lens_process is None


def test_dead_success_wins_over_cancel_and_timeout(tmp_path):
    c,r,j,t,p=active(tmp_path);r.stage_result(j['id'],t,result(r,j))
    p.alive=False;p.exitcode=0;c._assistant_started-=301
    assert c.cancel_selective(j['id'])['status']=='completed'


@pytest.mark.parametrize('mode',['cancel','finish_current'])
def test_stubborn_shutdown_keeps_reservation_and_fences_worker(tmp_path,mode):
    c,r,j,t,p=active(tmp_path,True);r.stage_result(j['id'],t,result(r,j))
    c.shutdown(mode,timeout=0)
    assert c._lens_process is p and r.store.health()['reserved_bytes']==1024**2
    assert r.get(j['id'])['phase']=='stopping'
    with pytest.raises(StorageError):r.stage_result(j['id'],t,result(r,j))
    p.alive=False;p.exitcode=-9;c.tick()
    assert r.get(j['id'])['status']=='interrupted' and r.store.health()['reserved_bytes']==0


def test_submit_recovery_no_readmission_and_mixed_busy(tmp_path,monkeypatch):
    c,r,image=setup(tmp_path)
    monkeypatch.setattr('leaflab.selective.runtime.load_admitted_policy',lambda root:generated_policy())
    starts=[]
    def factory(**kwargs):starts.append(kwargs);return Process()
    monkeypatch.setattr('leaflab.app.evidence.multiprocessing.get_context',lambda _:SimpleNamespace(Process=factory))
    j=c.submit_selective('once',image['image_id']);assert len(starts)==1
    monkeypatch.setattr('leaflab.selective.runtime.load_admitted_policy',lambda root:pytest.fail('readmission'))
    assert c.submit_selective('once',image['image_id'])==j
    with pytest.raises(ValueError):c.submit_selective('other',image['image_id'])
    c.cancel_selective(j['id']);assert c._lens_process is None
    assert len(starts)==1


def test_start_failure_and_startup_interrupt(tmp_path,monkeypatch):
    c,r,image=setup(tmp_path)
    monkeypatch.setattr('leaflab.selective.runtime.load_admitted_policy',lambda root:generated_policy())
    monkeypatch.setattr('leaflab.app.evidence.multiprocessing.get_context',lambda _:SimpleNamespace(Process=lambda **k:Process(fail_start=True)))
    j=c.submit_selective('start',image['image_id']);assert j['status']=='failed' and j['error']=='worker_failure'
    pending=r.create('queued',image['image_id'],policy=policy_document())
    EvidenceController(r.store,tmp_path)
    assert r.get(pending['id'])['status']=='interrupted' and r.store.health()['reserved_bytes']==0


def test_finish_current_preserves_completed_truth(tmp_path):
    c,r,j,t,p=active(tmp_path);r.stage_result(j['id'],t,result(r,j))
    def join(timeout=None):p.alive=False;p.exitcode=0
    p.join=join
    c.shutdown('finish_current',timeout=1)
    assert r.get(j['id'])['status']=='completed' and p.closed
    assert r.store.health()['reserved_bytes']==0


def test_cancel_stubborn_then_reap(tmp_path):
    c,r,j,t,p=active(tmp_path,True)
    assert c.cancel_selective(j['id'])['phase']=='stopping'
    assert c._lens_process is p and r.store.health()['reserved_bytes']==1024**2
    p.alive=False;p.exitcode=-9;c.tick()
    assert r.get(j['id'])['status']=='cancelled' and p.closed


@pytest.mark.parametrize('kind',['descriptions','testbench','assistant','curation','evidence'])
def test_other_auxiliary_kind_blocks_selective(tmp_path,kind):
    c,r,image=setup(tmp_path);c._lens_kind=kind;c._lens_process=Process()
    with pytest.raises(ValueError):c.submit_selective('blocked',image['image_id'])
    assert r.get_by_command('blocked') is None


def test_existing_library_worker_blocks_selective(tmp_path):
    c,r,image=setup(tmp_path);c._process=Process()
    with pytest.raises(ValueError):c.submit_selective('blocked',image['image_id'])
    assert r.get_by_command('blocked') is None


@pytest.mark.parametrize('admitted',[False,True])
def test_worker_stages_only_with_python_fake_sessions(tmp_path,monkeypatch,admitted):
    from leaflab.selective.runtime import run_selective_worker
    from selective_generated import Scope,Specialist
    from leaflab.assistant import retrieval
    from leaflab.inference import session
    c,r,image=setup(tmp_path);j=r.create('worker',image['image_id'],policy=policy_document())
    monkeypatch.setattr('leaflab.selective.runtime.load_admitted_policy',lambda _:generated_policy() if admitted else None)
    monkeypatch.setattr(retrieval,'RetrievalSession',Scope)
    monkeypatch.setattr(session,'PredictionSession',Specialist)
    run_selective_worker(str(r.store.root),r.store.quota_bytes,r.store.min_free_bytes,str(tmp_path),j['id'])
    assert r.get(j['id'])['result'] is None and r.store.health()['reserved_bytes']==1024**2
    if admitted:
        r.finish_after_reap(j['id'],'completed');assert r.get(j['id'])['result']['predicted_label']=='late_blight'
    else:
        r.finish_after_reap(j['id'],'failed','policy_unavailable');assert r.get(j['id'])['result'] is None
