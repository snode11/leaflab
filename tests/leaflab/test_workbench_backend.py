"""Generated source fixtures and fake workers only; no model or source assets."""
import copy
import hashlib
import json
from types import SimpleNamespace

import pytest

from leaflab.evidence.robustness_store import RobustnessStore, RESERVATION
from leaflab.app.workbench import WorkbenchService, _run_robustness
from leaflab.app.evidence import EvidenceController
from leaflab.storage import Store, StorageError
from leaflab.evidence.collection import EvidenceCollection
from leaflab.inference.contracts import LABELS, PredictionResult, canonical
from test_evidence_collection import fixture
from test_robustness_adapter import runtime

TRANSFORM = {'kind': 'brightness', 'factor': .75}


@pytest.fixture
def workspace(tmp_path):
    path, digest, _ = fixture(tmp_path)
    store = Store(tmp_path/'workspace', min_free_bytes=0)
    collection = EvidenceCollection(tmp_path, store, manifest_path=path,
        manifest_sha256=digest, image_root=tmp_path, prediction_sources=())
    item = next(r for r in collection.list_items()['items'] if r['split']=='train')
    records = RobustnessStore(store, collection)
    controller = EvidenceController(store, tmp_path)
    service = WorkbenchService(store, tmp_path, controller, collection=collection, persistence=records)
    return SimpleNamespace(store=store, collection=collection, item=item, records=records,
                           controller=controller, service=service, root=tmp_path)


def request(w, command='one', **changes):
    return dict(command_id=command, item_id=w.item['id'], model_id='compact',
                transform=copy.deepcopy(TRANSFORM), **changes)


def result(run):
    def pair(kind, digest):
        pred = PredictionResult(run['model_id'], digest, 'success', (.8,.1,.1), LABELS[0],
            canonical({'model':run['model_id'], 'backend':{'checkpoint_sha256':'a'*64},
                       'legacy_origin':'/private/fixture'})).to_dict()
        return dict(view=dict(kind=kind, transform=None if kind=='original' else run['transform'],
            width=48,height=48,pixel_sha256='b'*64,encoded_sha256=digest), prediction=pred)
    return dict(schema_version=1, model=run['model_id'], input_sha256=run['input_sha256'],
        transform=run['transform'], original=pair('original',run['input_sha256']),
        transformed=pair(run['transform']['kind'],'c'*64), changed=False,
        limitations=['Stability is not accuracy.'])


def test_durable_idempotent_terminal_and_reserved_recovery(workspace):
    w=workspace; run=w.records.create_run(**request(w))
    assert w.store.health()['reserved_bytes']==RESERVATION
    assert w.records.create_run(**request(w))==run
    bad=request(w);bad['transform']['factor']=1.25
    with pytest.raises(StorageError):w.records.create_run(**bad)
    w.records.start_run(run['id'])
    completed=w.records.finish_run(run['id'],result(run))
    assert completed['status']=='completed' and w.store.health()['reserved_bytes']==0
    with pytest.raises(StorageError):w.records.fail_run(run['id'],'runtime_failure')
    second=w.records.create_run(**request(w,'two'))
    assert w.records.recover_runs()==1
    assert w.records.get_run(second['id'])['status']=='interrupted'
    assert w.records.create_run(**request(w,'two'))['status']=='interrupted'
    assert len(w.records.list_runs(w.item['id']))==2


@pytest.mark.parametrize('change',['input','transform','model','changed','labels','identity','extra'])
def test_result_must_match_both_views_and_recipe(workspace,change):
    w=workspace;run=w.records.create_run(**request(w));w.records.start_run(run['id'])
    bad=result(run)
    if change=='input':bad['input_sha256']='f'*64
    if change=='transform':bad['transform']={'kind':'blur','radius':1}
    if change=='model':bad['transformed']['prediction']['model']='dino'
    if change=='changed':bad['changed']=True
    if change=='labels':bad['original']['prediction']['labels']=list(reversed(LABELS))
    if change=='identity':bad['transformed']['prediction']['identity']['backend']['checkpoint_sha256']='d'*64
    if change=='extra':bad['surprise']='untrusted'
    with pytest.raises(StorageError):w.records.finish_run(run['id'],bad)
    assert w.records.get_run(run['id'])['status']=='running'


def test_source_admission_before_preview_or_reservation(workspace,monkeypatch):
    from leaflab.evidence import robustness
    w=workspace;calls=[]
    monkeypatch.setattr(robustness,'preview_transform',lambda *a,**k:calls.append('preview'))
    other=next(r for r in w.collection.list_items()['items'] if r['split']!='train')
    for operation in ('preview','runs'):
        body=dict(item_id=other['id'],transform=TRANSFORM)
        if operation=='runs':body.update(command_id='bad',model_id='compact')
        with pytest.raises(StorageError):w.service.handle('POST','/api/workbench/'+operation,{},body)
    monkeypatch.setattr(w.collection,'read_image',lambda *a:(_ for _ in ()).throw(StorageError('Changed source.')))
    with pytest.raises(StorageError):w.service.handle('POST','/api/workbench/preview',{},dict(item_id=w.item['id'],transform=TRANSFORM))
    with pytest.raises(StorageError):w.records.create_run(**request(w))
    assert calls==[] and w.records.list_runs()==[]


def test_restore_preserves_old_records_and_interrupts_robustness(workspace):
    from leaflab.evidence.persistence import EvidencePersistence
    w=workspace;old=EvidencePersistence(w.store,w.collection)
    old.add_note(w.item['id'],'Keep existing user note')
    run=w.records.create_run(**request(w))
    archive=w.store.backup();destination=w.root/'restored'
    w.store.restore_backup(archive,destination,min_free_bytes=0)
    restored=Store(destination,min_free_bytes=0)
    assert RobustnessStore(restored,w.collection).get_run(run['id'])['status']=='interrupted'
    assert restored.health()['reserved_bytes']==0
    assert EvidencePersistence(restored,w.collection).history(w.item['id'])['notes'][0]['note']=='Keep existing user note'


def test_old_workspace_backup_still_restores(tmp_path):
    old=Store(tmp_path/'old',min_free_bytes=0);old.create_case('Retained case')
    archive=old.backup();old.restore_backup(archive,tmp_path/'restored',min_free_bytes=0)
    assert Store(tmp_path/'restored',min_free_bytes=0).list_cases()[0]['title']=='Retained case'


@pytest.mark.parametrize('tamper',['extra_table','run_identity','reservation','event'])
def test_backup_rejects_corrupt_robust_schema_or_rows(workspace,tamper):
    w=workspace;run=w.records.create_run(**request(w))
    with w.store._mutation(None) as c:
        if tamper=='extra_table':c.execute('CREATE TABLE robust_surprise (raw TEXT)')
        if tamper=='run_identity':c.execute('UPDATE robust_runs SET input_sha256=?',('f'*64,))
        if tamper=='reservation':c.execute('UPDATE robust_runs SET reserved_bytes=0')
        if tamper=='event':c.execute("UPDATE robust_events SET status='completed'")
    with pytest.raises(StorageError):w.store.backup()


def fake_processes(monkeypatch,fail=False):
    made=[]
    class Process:
        def __init__(self,**kwargs):self.alive=True;self.kwargs=kwargs;made.append(self)
        def start(self):
            if fail:raise OSError('/private/worker failure')
        def is_alive(self):return self.alive
        def join(self,*a,**k):pass
        def close(self):pass
        def terminate(self):self.alive=False
        def kill(self):self.alive=False
    monkeypatch.setattr('leaflab.app.evidence.multiprocessing.get_context',lambda *a:SimpleNamespace(Process=Process))
    return made


def test_shared_worker_serializes_cases_lens_and_robustness(workspace,monkeypatch):
    from leaflab.evidence.persistence import EvidencePersistence
    from test_app_storage import image_bytes
    w=workspace;made=fake_processes(monkeypatch)
    w.controller.attach_evidence(EvidencePersistence(w.store,w.collection))
    run=w.controller.submit_robustness(request(w))
    assert len(made)==1
    assert w.controller.submit_robustness(request(w))==run
    with pytest.raises(ValueError):w.controller.submit_lens(dict(command_id='lens',item_id=w.item['id'],model_id='compact',box=None))
    case=w.store.create_case('Saved');image=w.store.import_image(case['id'],image_bytes())
    job=w.controller.jobs.enqueue('queued',case['id'],[image['id']],['compact'])
    w.controller.tick();assert len(made)==1 and w.controller.jobs.get(job['id'])['status']=='queued'
    w.controller.jobs.cancel(job['id'])
    made[0].alive=False;w.controller.tick();w.controller.tick()
    assert w.records.get_run(run['id'])['status']=='interrupted' and len(made)==1
    assert w.controller.submit_robustness(request(w))['status']=='interrupted'


def test_failed_spawn_retained_sanitized_and_no_relaunch(workspace,monkeypatch):
    w=workspace;made=fake_processes(monkeypatch,fail=True)
    run=w.controller.submit_robustness(request(w))
    assert run['status']=='failed' and run['error']=='worker_failure'
    assert '/private' not in json.dumps(run)
    assert w.controller.submit_robustness(request(w))==run and len(made)==1


def test_worker_success_and_sanitized_runtime_failure(workspace,monkeypatch):
    from leaflab.evidence import robustness,collection
    w=workspace
    monkeypatch.setattr(collection,'EvidenceCollection',lambda *a,**k:w.collection)
    for n,failed in enumerate((False,True)):
        run=w.records.create_run(**request(w,str(n)))
        def analyze(data,**kwargs):
            if failed:raise RuntimeError('/private/secret raw trace')
            assert hashlib.sha256(data).hexdigest()==run['input_sha256']
            return result(run)
        monkeypatch.setattr(robustness,'analyze_pair',analyze)
        _run_robustness(str(w.store.root),w.store.quota_bytes,0,str(w.root),run['id'])
        saved=w.records.get_run(run['id'])
        assert saved['status']==('failed' if failed else 'completed')
        exported=w.service.handle('GET',f"/api/workbench/runs/{run['id']}/export",{'format':'json'},None)[1]
        assert b'/private' not in exported and b'dataset_label' in exported
        assert b'original' in exported if not failed else b'runtime_failure' in exported


def test_routes_share_auth_origin_and_closed_queries(tmp_path):
    from test_app_server import running,request as http,login
    calls=[]
    class FakeWorkbench:
        def handle(self,*args):calls.append(args);return 200,{'runs':[]},'application/json'
    with running(tmp_path) as (server,store):
        server.workbench_service=FakeWorkbench()
        assert http(server,'/api/workbench/decision')[0]==401 and not calls
        cookie=login(server)
        assert http(server,'/api/workbench/decision',cookie=cookie)[0]==200
        assert http(server,'/api/workbench/runs','POST',{},cookie=cookie,origin=False)[0]==403
        assert len(calls)==1


@pytest.mark.parametrize('name',['workbench.mjs','workbench-view.mjs','workbench.css'])
def test_workbench_static_allowlist(name):
    from leaflab.app.server import STATIC
    assert STATIC['/'+name]==name


def test_startup_recovers_pending_before_any_source_access(workspace,monkeypatch):
    w=workspace;run=w.records.create_run(**request(w))
    monkeypatch.setattr('leaflab.evidence.collection.EvidenceCollection',
                        lambda *a,**k:pytest.fail('startup touched source'))
    new=EvidenceController(w.store,w.root)
    assert w.records.get_run(run['id'])['status']=='interrupted'
    assert w.store.health()['reserved_bytes']==0
    service=WorkbenchService(w.store,w.root,new)
    assert service.handle('GET','/api/workbench/runs',{},None)[1]['runs'][0]['id']==run['id']
    assert b'process_interrupted' in service.handle('GET',f"/api/workbench/runs/{run['id']}/export",{},None)[1]


def test_retained_command_recovers_without_source_or_worker(workspace,monkeypatch):
    w=workspace;run=w.records.create_run(**request(w));w.records.fail_run(run['id'],'runtime_failure')
    monkeypatch.setattr('leaflab.evidence.collection.EvidenceCollection',lambda *a,**k:pytest.fail('retained command touched source'))
    monkeypatch.setattr('leaflab.app.evidence.multiprocessing.get_context',lambda *a:pytest.fail('retained command launched'))
    new=WorkbenchService(w.store,w.root,w.controller,persistence=w.records)
    assert new.handle('POST','/api/workbench/runs',{},request(w))[1]['id']==run['id']


@pytest.mark.parametrize('mode',['cancel','finish_current'])
def test_shutdown_interrupts_robust_worker_releases_reservation(workspace,monkeypatch,mode):
    w=workspace;made=fake_processes(monkeypatch);run=w.controller.submit_robustness(request(w))
    w.controller.shutdown(mode,timeout=0)
    assert not made[0].alive and w.records.get_run(run['id'])['status']=='interrupted'
    assert w.store.health()['reserved_bytes']==0


@pytest.mark.parametrize('bound',['quota','headroom'])
def test_reservation_refusal_is_before_worker_and_leaves_no_attempt(workspace,monkeypatch,bound):
    w=workspace;made=fake_processes(monkeypatch)
    if bound=='quota':w.store.quota_bytes=w.store.health()['used_bytes']+RESERVATION-1
    else:w.store.min_free_bytes=w.store.health()['free_bytes']
    with pytest.raises(StorageError):w.controller.submit_robustness(request(w))
    assert made==[] and w.records.list_runs()==[]


@pytest.mark.parametrize('body',[
    dict(item_id='bad',transform=TRANSFORM,extra=True),
    dict(item_id='bad',transform={'kind':'blur','radius':True}),
    dict(item_id='bad',transform={'kind':'brightness','factor':float('nan')}),
])
def test_bad_request_before_source_or_mutation(workspace,monkeypatch,body):
    w=workspace
    monkeypatch.setattr(w.collection,'read_image',lambda *a:pytest.fail('invalid request read source'))
    with pytest.raises((ValueError,StorageError)):
        w.service.handle('POST','/api/workbench/preview',{},body)
    assert w.records.list_runs()==[]


def test_actual_adapter_pair_persisted_through_worker(workspace,monkeypatch,runtime):
    w=workspace;adapter,state,_=runtime
    monkeypatch.setattr('leaflab.evidence.collection.EvidenceCollection',lambda *a,**k:w.collection)
    run=w.records.create_run(**request(w))
    _run_robustness(str(w.store.root),w.store.quota_bytes,0,str(w.root),run['id'])
    saved=w.records.get_run(run['id'])
    assert saved['status']=='completed' and saved['result']['changed'] is True
    assert len(state.calls)==2 and state.entries==state.exits==1
    assert w.store.verify_backup(w.store.backup())['verified']


def test_actual_invalid_pair_retained_not_success(workspace,monkeypatch,runtime):
    w=workspace;adapter,state,_=runtime;state.invalid=True
    monkeypatch.setattr('leaflab.evidence.collection.EvidenceCollection',lambda *a,**k:w.collection)
    run=w.records.create_run(**request(w))
    _run_robustness(str(w.store.root),w.store.quota_bytes,0,str(w.root),run['id'])
    saved=w.records.get_run(run['id'])
    assert saved['status']=='failed' and saved['error']=='invalid_image'
    assert saved['result']['changed'] is None and len(state.calls)==2
    assert saved['result']['original']['prediction']['status']=='success'
    assert w.store.verify_backup(w.store.backup())['verified']


def test_model_free_preview_matches_admitted_bytes_and_stores_nothing(workspace,monkeypatch):
    from leaflab.evidence import robustness
    w=workspace
    monkeypatch.setattr(robustness,'PredictionSession',lambda *a,**k:pytest.fail('preview loaded model'))
    before=w.store.health()['used_bytes']
    status,out,mime=w.service.handle('POST','/api/workbench/preview',{},dict(item_id=w.item['id'],transform=TRANSFORM))
    assert status==200 and mime=='application/json' and out['mime']=='image/jpeg'
    assert out['view']['transform']==TRANSFORM and out['image_base64']
    assert w.records.list_runs()==[] and w.store.health()['used_bytes']==before


def test_history_pagination_closed_query_and_private_output(workspace):
    w=workspace
    for n in range(3):
        run=w.records.create_run(**request(w,str(n)));w.records.start_run(run['id']);w.records.finish_run(run['id'],result(run))
    page=w.service.handle('GET','/api/workbench/runs',{'offset':'1','limit':'1'},None)[1]
    assert page['total']==3 and page['has_more'] and page['runs'][0]['command_id']=='1'
    assert '/private/' not in json.dumps(page)
    for query in ({'limit':'101'},{'foo':'x'}):
        with pytest.raises(ValueError):w.service.handle('GET','/api/workbench/runs',query,None)


def test_decisions_and_export_do_not_admit_source_or_worker(tmp_path,monkeypatch):
    from leaflab.evidence import decision
    store=Store(tmp_path/'workspace',min_free_bytes=0);controller=EvidenceController(store,tmp_path)
    service=WorkbenchService(store,tmp_path,controller);calls=[]
    monkeypatch.setattr('leaflab.evidence.collection.EvidenceCollection',lambda *a,**k:pytest.fail('decision opened image collection'))
    monkeypatch.setattr(decision,'build_decision_evidence',lambda root:dict(status='unavailable',datasets=[]))
    def report(snapshot,*,dataset_id,format):
        calls.append((snapshot,dataset_id,format));return b'<p>unavailable</p>'
    monkeypatch.setattr(decision,'render_decision_report',report)
    assert service.handle('GET','/api/workbench/decision',{},None)[1]['status']=='unavailable'
    assert service.handle('GET','/api/workbench/decision/export',{'dataset':'plantcity'},None)[1]==b'<p>unavailable</p>'
    assert calls[0][1:]==('plantcity','html') and service.records is None


@pytest.mark.parametrize('other',['lens','cases'])
def test_robustness_cannot_overlap_existing_worker(workspace,monkeypatch,other):
    from leaflab.evidence.persistence import EvidencePersistence
    from test_app_storage import image_bytes
    w=workspace;made=fake_processes(monkeypatch)
    if other=='lens':
        w.controller.attach_evidence(EvidencePersistence(w.store,w.collection))
        w.controller.submit_lens(dict(command_id='lens',item_id=w.item['id'],model_id='compact',box=None))
    else:
        case=w.store.create_case('Saved');image=w.store.import_image(case['id'],image_bytes())
        w.controller.jobs.enqueue('job',case['id'],[image['id']],['compact'])
        w.controller.tick()
    assert len(made)==1
    with pytest.raises(ValueError):w.controller.submit_robustness(request(w))
    assert len(made)==1 and w.records.list_runs()==[]


def test_full_http_preview_run_history_export_no_real_worker(workspace,monkeypatch):
    import threading
    from leaflab.app.server import make_server
    from test_app_server import request as http,login
    w=workspace;made=fake_processes(monkeypatch)
    server=make_server(w.store,w.root,controller=w.controller);server.workbench_service=w.service
    thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
    try:
        cookie=login(server)
        status,_,body=http(server,'/api/workbench/preview','POST',dict(item_id=w.item['id'],transform=TRANSFORM),cookie=cookie)
        assert status==200 and json.loads(body)['mime']=='image/jpeg' and not made
        status,_,body=http(server,'/api/workbench/runs','POST',request(w),cookie=cookie)
        run=json.loads(body)
        assert status==202 and run['command_id']=='one' and len(made)==1
        w.records.start_run(run['id']);w.records.finish_run(run['id'],result(run))
        made[0].alive=False;w.controller.tick()
        status,_,body=http(server,'/api/workbench/runs?limit=1',cookie=cookie)
        assert status==200 and json.loads(body)['runs'][0]['status']=='completed' and b'/private' not in body
        for fmt in ('json','html'):
            status,headers,body=http(server,f"/api/workbench/runs/{run['id']}/export?format={fmt}",cookie=cookie)
            assert status==200 and 'attachment' in headers['Content-Disposition']
            assert b'original' in body and b'transformed' in body and b'/private' not in body
        assert http(server,'/api/workbench/runs?limit=1&limit=2',cookie=cookie)[0]==400
        assert http(server,'/api/workbench/runs','POST',dict(request(w),path='/private'),cookie=cookie)[0]==400
        assert len(made)==1
    finally:server.shutdown();thread.join();server.server_close()


def test_import_is_model_free_in_fresh_process():
    import subprocess,sys
    code="""import sys
import leaflab.app.workbench, leaflab.evidence.robustness_store, leaflab.app.server
assert not {'torch','PIL','transformers','experiments'} & set(sys.modules)
"""
    done=subprocess.run([sys.executable,'-B','-c',code],capture_output=True,text=True)
    assert done.returncode==0,done.stderr
