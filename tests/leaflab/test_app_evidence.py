"""Evidence Lens API and orchestration, generated fixtures only."""
import pytest
from types import SimpleNamespace


@pytest.mark.parametrize('name',['evidence.mjs','evidence-view.mjs','evidence.css'])
def test_evidence_static_allowlist_is_explicit(name):
    from leaflab.app.server import STATIC
    assert STATIC['/'+name]==name
    assert '/evidence/../server.py' not in STATIC


def test_evidence_routes_share_existing_auth_and_origin(tmp_path):
    from test_app_server import running,request,login
    calls=[]
    class FakeEvidence:
        def handle(self,method,path,query,body):
            calls.append((method,path,query,body))
            return 200,{'items':[],'availability':{}},'application/json'
    with running(tmp_path) as (server,store):
        server.evidence_service=FakeEvidence()
        assert request(server,'/api/evidence/collection')[0]==401
        assert not calls
        cookie=login(server)
        assert request(server,'/api/evidence/collection?offset=0',cookie=cookie)[0]==200
        assert calls==[('GET','/api/evidence/collection',{'offset':'0'},None)]
        assert request(server,'/api/evidence/notes','POST',{'item_id':'x','text':'note'},cookie=cookie,origin=False)[0]==403
        assert len(calls)==1


def test_real_server_uses_the_shared_evidence_scheduler(tmp_path):
    from test_app_server import running
    from leaflab.app.evidence import EvidenceController
    with running(tmp_path) as (server,store):
        assert isinstance(server.controller,EvidenceController)


@pytest.mark.parametrize('bound',['quota','headroom'])
def test_library_reservation_counts_active_lens_capacity(tmp_path,monkeypatch,bound):
    from test_app_jobs import FakeStore
    from leaflab.app.jobs import JobStore,JobError,RESERVATION
    store=FakeStore(tmp_path,min_free_bytes=0)
    health=store.health()
    health.update(reserved_bytes=RESERVATION,writable=True)
    if bound=='quota':health['quota_bytes']=3*RESERVATION//2
    else:health['free_bytes']=3*RESERVATION//2
    monkeypatch.setattr(store,'health',lambda:health)
    jobs=JobStore(store)
    with pytest.raises(JobError,match='capacity'):jobs.enqueue('competing','case',['0'],['compact'])
    assert jobs.list()==[]


class GeneratedCollection:
    def list_items(self,**query):return dict(items=[{'id':'sample'}],total=1,offset=query['offset'],limit=query['limit'],summary={},availability={})
    def get_item(self,item_id):
        if item_id!='sample':raise ValueError('unknown item')
        return dict(id=item_id,dataset_label='early_blight',predictions=[])
    def preview(self,item_id):self.get_item(item_id);return b'generated JPEG'


class GeneratedPersistence:
    def __init__(self):self.runs={};self.recovered=0;self.events=[]
    def recover_runs(self):self.recovered+=1
    def list_runs(self,item_id=None):return list(self.runs.values())
    def create_run(self,**value):
        for run in self.runs.values():
            if run['command_id']==value['command_id']:return run
        run=dict(value,id=str(len(self.runs)+1),investigation_id='investigation',status='queued',result=None,error=None)
        self.runs[run['id']]=run;return run
    def get_run(self,run_id):return self.runs[run_id]
    def fail_run(self,run_id,error):self.runs[run_id].update(status='interrupted',error=error)
    def history(self,item_id):return dict(notes=[],reviews=[])
    def review_statuses(self):return {}
    def add_note(self,item_id,note):self.events.append((item_id,note));return {'note':note}
    def add_review(self,item_id,status):return {'status':status}
    def create_practice(self,item_id=None):return {'id':'attempt','item_id':'sample','answered':False}
    def answer_practice(self,attempt_id,guess=None,unsure=False):
        self.events.append(('answer',guess,unsure));return {'reveal':{'label_id':'early_blight','id':'sample','predictions':[]}}
    def practice_history(self):return []


def service(tmp_path):
    from leaflab.app.evidence import EvidenceService,EvidenceController
    from test_app_jobs import FakeStore
    controller=EvidenceController(FakeStore(tmp_path),tmp_path)
    persistence=GeneratedPersistence()
    value=EvidenceService(controller.store,tmp_path,controller,
        collection=GeneratedCollection(),persistence=persistence)
    return value,controller,persistence


def test_browsing_review_and_practice_do_not_start_worker(tmp_path,monkeypatch):
    value,controller,persistence=service(tmp_path)
    monkeypatch.setattr('leaflab.app.evidence.multiprocessing.get_context',lambda *a:pytest.fail('browsing started ML'))
    status,page,_=value.handle('GET','/api/evidence/collection',{'offset':'0','limit':'20'},None)
    assert status==200 and page['total']==1 and page['limit']==20
    detail=value.handle('GET','/api/evidence/items/sample',{},None)[1]
    assert detail['notes']==[] and detail['runs']==[]
    assert value.handle('GET','/api/evidence/items/sample/references',{},None)[1]['status']=='unavailable'
    assert value.handle('POST','/api/evidence/notes',{},dict(item_id='sample',note='Human note'))[0]==201
    challenge=value.handle('POST','/api/evidence/practice',{},{} )[1]
    assert 'dataset_label' not in challenge and 'predictions' not in challenge
    revealed=value.handle('POST','/api/evidence/practice/attempt/answer',{}, {'answer':'unsure'})[1]
    assert persistence.events[-1]==('answer',None,True) and revealed['reveal']['label_id']=='early_blight'
    assert persistence.recovered==1


def test_collection_overlays_human_status_without_changing_source(tmp_path,monkeypatch):
    value,controller,persistence=service(tmp_path)
    monkeypatch.setattr(persistence,'review_statuses',lambda:{'sample':'reviewed'})
    page=value.handle('GET','/api/evidence/collection',{},None)[1]
    assert page['items'][0]['review_status']=='reviewed'
    assert 'review_status' not in value.collection.list_items(offset=0,limit=30)['items'][0]


def test_practice_wire_and_private_free_export(tmp_path,monkeypatch):
    value,controller,persistence=service(tmp_path)
    challenge=value.handle('POST','/api/evidence/practice',{},{} )[1]
    assert challenge['item']=={'id':'sample'}
    revealed=value.handle('POST','/api/evidence/practice/attempt/answer',{}, {'answer':'unsure'})[1]
    assert revealed['answer']=='unsure' and revealed['item']['dataset_label']=='early_blight'
    monkeypatch.setattr(persistence,'history',lambda item_id:dict(notes=[{'note':'Human text'}],reviews=[],
        runs=[{'result':{'identity':{'legacy_origin':'/private/source'},'model':'compact'}}]))
    status,export,mime=value.handle('GET','/api/evidence/items/sample/export',{},None)
    import json
    assert status==200 and mime=='application/json'
    assert 'Human text' in json.dumps(export) and '/private' not in json.dumps(export)


def test_review_and_missing_filters_apply_before_pagination(tmp_path,monkeypatch):
    value,controller,persistence=service(tmp_path)
    rows=[dict(id=str(i),predictions=[] if i%2 else [dict(model_id=m,predicted_label='early_blight') for m in ('compact','dino')],
               disagreement=None if i%2 else False) for i in range(8)]
    def page(**query):return dict(items=rows[query['offset']:query['offset']+query['limit']],total=8,
                                 summary=dict(total=8,disagreements=0),availability={})
    monkeypatch.setattr(value.collection,'list_items',page)
    monkeypatch.setattr(persistence,'review_statuses',lambda:{'1':'reviewed','5':'reviewed'})
    result=value.handle('GET','/api/evidence/collection',dict(missing_predictions='1',review_status='reviewed',offset='1',limit='1'),None)[1]
    assert result['total']==2 and [r['id'] for r in result['items']]==['5']
    assert result['summary']['reviewed']==2 and result['summary']['model_disagreement']==0


def test_joined_predictions_and_crop_flags_require_retained_matching_success(tmp_path,monkeypatch):
    from leaflab.models.legacy import CHECKPOINTS
    value,controller,persistence=service(tmp_path)
    item=dict(id='sample',image_sha256='a'*64,predictions=[],reasons=['missing_model_evidence'])
    monkeypatch.setattr(value.collection,'get_item',lambda item_id:dict(item))
    monkeypatch.setattr(value.collection,'list_items',lambda **kwargs:dict(items=[dict(item)],total=1,summary={},availability={}))
    def run(run_id,model,label,box=None,investigation='inv',status='completed'):
        labels=['early_blight','late_blight','leaf_mold'];probabilities=[.1,.1,.1];probabilities[labels.index(label)]=.8
        encoded='a'*64 if box is None else 'b'*64
        return dict(id=run_id,item_id='sample',input_sha256='a'*64,model_id=model,box=box,investigation_id=investigation,
            status=status,created_at=run_id,result=dict(input_sha256='a'*64,model=model,
                view=dict(kind='original' if box is None else 'crop',encoded_sha256=encoded),
                prediction=dict(model=model,image_sha256=encoded,status='success',labels=labels,predicted_label=label,probabilities=probabilities,
                    identity={'model':model,'backend':{'checkpoint_sha256':CHECKPOINTS[model]}})))
    compact=run('1','compact','early_blight');dino=run('2','dino','late_blight',investigation='dino')
    crop=run('3','compact','late_blight',[0,0,.5,.5])
    persistence.runs={r['id']:r for r in (compact,dino,crop)}
    joined=value.handle('GET','/api/evidence/collection',{'crop_sensitive':'1'},None)[1]
    assert joined['total']==1 and joined['summary']['missing_model_evidence']==0
    assert joined['items'][0]['disagreement'] is True
    assert 'crop_sensitive' in joined['items'][0]['reasons']
    assert joined['items'][0]['predictions'][0]['provenance']['run_id']=='1'
    assert item['predictions']==[]
    crop['status']='failed'
    dino['result']['prediction']['identity']['backend']['checkpoint_sha256']='f'*64
    after=value.handle('GET','/api/evidence/items/sample',{},None)[1]
    assert after['disagreement'] is None and not after['crop_sensitive']
    assert [p['model_id'] for p in after['predictions']]==['compact']


def test_lens_worker_excludes_existing_jobs_and_never_auto_retries(tmp_path,monkeypatch):
    value,controller,persistence=service(tmp_path)
    made=[]
    class Process:
        def __init__(self,**kwargs):self.alive=True;made.append(self)
        def start(self):pass
        def is_alive(self):return self.alive
        def join(self,*args,**kwargs):pass
        def close(self):pass
    monkeypatch.setattr('leaflab.app.evidence.multiprocessing.get_context',lambda mode:SimpleNamespace(Process=Process))
    payload=dict(command_id='command',item_id='sample',model_id='compact',box=None)
    result=value.handle('POST','/api/evidence/runs',{},payload)
    assert result[0]==202 and len(made)==1
    controller.jobs.enqueue('job','case',['0'],['compact'])
    controller.tick()
    assert len(made)==1 and controller.jobs.list()[0]['status']=='queued'
    assert value.handle('POST','/api/evidence/runs',{},payload)[1]['id']==result[1]['id']
    with pytest.raises(ValueError):value.handle('POST','/api/evidence/runs',{},dict(payload,command_id='second'))
    controller.jobs.cancel(controller.jobs.list()[0]['id'])
    made[0].alive=False;controller.tick();controller.tick()
    assert persistence.get_run(result[1]['id'])['status']=='interrupted' and len(made)==1
    assert value.handle('POST','/api/evidence/runs',{},payload)[1]['status']=='interrupted'
    assert len(made)==1


@pytest.mark.parametrize('body',[
    {'command_id':'x','item_id':'sample','model_id':'compact','box':[0,0,1,1],'path':'/private'},
    {'command_id':'x','item_id':'sample','model_id':'other','box':None},
    {'command_id':'x','item_id':'sample','model_id':'compact','box':[0,0,1,1]},
])
def test_closed_explicit_view_request_refuses_before_attempt(tmp_path,body):
    value,controller,persistence=service(tmp_path)
    with pytest.raises(ValueError):value.handle('POST','/api/evidence/runs',{},body)
    assert not persistence.runs


def test_real_persistence_worker_views_practice_and_backup(tmp_path,monkeypatch):
    import hashlib,json
    from leaflab.storage import Store,StorageError
    from leaflab.evidence import collection as collection_module
    from leaflab.evidence.collection import EvidenceCollection
    from leaflab.evidence.persistence import EvidencePersistence
    from leaflab.evidence import lens
    from leaflab.app.evidence import EvidenceController,EvidenceService,_run_lens
    from leaflab.inference.contracts import PredictionResult,canonical,LABELS
    from leaflab.models.legacy import CHECKPOINTS
    from test_evidence_collection import fixture
    path,digest,rows=fixture(tmp_path)
    store=Store(tmp_path/'workspace',min_free_bytes=0)
    collection=EvidenceCollection(tmp_path,store,manifest_path=path,manifest_sha256=digest,
        image_root=tmp_path,prediction_sources=())
    records=EvidencePersistence(store,collection)
    controller=EvidenceController(store,tmp_path)
    value=EvidenceService(store,tmp_path,controller,collection=collection,persistence=records)
    item=collection.list_items()['items'][0];calls=[];processes=[]
    class Process:
        def __init__(self,**kwargs):self.alive=True;processes.append(self)
        def start(self):pass
        def is_alive(self):return self.alive
        def join(self,*args,**kwargs):pass
        def close(self):pass
    monkeypatch.setattr('leaflab.app.evidence.multiprocessing.get_context',lambda mode:SimpleNamespace(Process=Process))
    monkeypatch.setattr(collection_module,'EvidenceCollection',lambda *a,**k:collection)
    def analyze(data,*,model,legacy_root,crop,query_image_id,query_group,include_references):
        calls.append((crop,include_references,query_image_id,query_group))
        sha=hashlib.sha256(data).hexdigest();encoded=sha if crop is None else hashlib.sha256(b'generated-crop'+data).hexdigest()
        scores=(.8,.1,.1) if crop is None else (.1,.8,.1)
        pred=PredictionResult(model,encoded,'success',scores,LABELS[0 if crop is None else 1],
            canonical(dict(model=model,backend={'checkpoint_sha256':CHECKPOINTS[model]},legacy_origin=str(tmp_path)))).to_dict()
        return dict(schema_version=1,model=model,input_sha256=sha,prediction=pred,
            view=dict(kind='original' if crop is None else 'crop',box=[0,0,1,1] if crop is None else crop,
                width=48,height=48,pixel_box=[0,0,48,48],pixel_sha256='a'*64,encoded_sha256=encoded),
            references=dict(status='unavailable' if crop is None else 'reuse_original',identity=None,cards=[],limitations=['Generated fixture']))
    monkeypatch.setattr(lens,'analyze_image',analyze)
    def complete(body):
        run=value.handle('POST','/api/evidence/runs',{},body)[1]
        _run_lens(str(store.root),store.quota_bytes,store.min_free_bytes,str(tmp_path),run['id'])
        processes[-1].alive=False;controller.tick()
        return records.get_run(run['id'])
    original=complete(dict(command_id='original',item_id=item['id'],model_id='compact',box=None))
    assert original['status']=='completed'
    base=original['result']['references']
    for n in (1,2):
        crop=complete(dict(command_id=f'crop{n}',item_id=item['id'],model_id='compact',box=[0,0,.75,.75],
                          investigation_id=original['investigation_id']))
        assert crop['status']=='completed'
        assert crop['result']['references']==dict(base,reference_view='original',origin_run_id=original['id'],original_input_sha256=item['image_sha256'])
    with pytest.raises(StorageError):
        complete(dict(command_id='crop3',item_id=item['id'],model_id='compact',box=[0,0,.75,.75],investigation_id=original['investigation_id']))
    assert len(calls)==3 and [c[1] for c in calls]==[True,False,False]
    identity=collection.query_identity(item['id'])
    assert all(c[2:]==(identity['query_image_id'],identity['query_group']) for c in calls)
    detail=value.handle('GET',f"/api/evidence/items/{item['id']}",{},None)[1]
    assert detail['crop_sensitive'] and len(detail['predictions'])==1 and detail['disagreement'] is None
    value.handle('POST','/api/evidence/notes',{},dict(item_id=item['id'],note='Human evidence'))
    value.handle('POST','/api/evidence/reviews',{},dict(item_id=item['id'],status='reviewed'))
    challenge=value.handle('POST','/api/evidence/practice',{},dict(item_id=item['id']))[1]
    assert 'predictions' not in challenge and 'dataset_label' not in challenge
    reveal=value.handle('POST',f"/api/evidence/practice/{challenge['id']}/answer",{},dict(answer='unsure'))[1]
    assert reveal['item']['id']==item['id'] and reveal['item']['dataset_label']==item['dataset_label']
    archive=store.backup();store.restore_backup(archive,tmp_path/'restored',min_free_bytes=0)
    restored=EvidencePersistence(Store(tmp_path/'restored',min_free_bytes=0),collection)
    assert len(restored.list_runs())==3 and restored.history(item['id'])['review_status']=='reviewed'
    assert restored.practice_history()[0]['answered']
    exported=value.handle('GET',f"/api/evidence/items/{item['id']}/export",{},None)[1]
    assert str(tmp_path) not in json.dumps(exported)
    assert hashlib.sha256(collection.read_image(item['id'])).hexdigest()==item['image_sha256']
    from leaflab.app.server import make_server
    from test_app_server import request,login
    import threading
    server=make_server(store,tmp_path,controller=controller);server.evidence_service=value
    thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
    try:
        cookie=login(server)
        status,_,raw=request(server,'/api/evidence/collection?review_status=reviewed&crop_sensitive=1',cookie=cookie)
        assert status==200 and json.loads(raw)['total']==1
        status,headers,raw=request(server,f"/api/evidence/items/{item['id']}/export",cookie=cookie)
        assert status==200 and 'attachment' in headers['Content-Disposition'] and str(tmp_path).encode() not in raw
        status,_,raw=request(server,'/api/evidence/practice','POST',{'item_id':item['id']},cookie=cookie)
        challenge=json.loads(raw)
        assert status==201 and 'dataset_label' not in challenge
        status,_,raw=request(server,f"/api/evidence/practice/{challenge['id']}/answer",'POST',{'answer':'unsure'},cookie=cookie)
        assert status==200 and json.loads(raw)['item']['dataset_label']==item['dataset_label']
    finally:server.shutdown();thread.join();server.server_close()
