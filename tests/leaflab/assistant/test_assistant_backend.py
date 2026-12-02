from unittest.mock import patch
import pytest
from test_assistant_collections import setup_collections
from leaflab.storage import Store
from leaflab.assistant.records import AssistantRecords
from leaflab.app.assistant import AssistantService, execute_assistant_job
from leaflab.app.evidence import EvidenceController,EvidenceError


@pytest.fixture
def context(tmp_path):
    store=Store(tmp_path/'workspace',min_free_bytes=0)
    collections=setup_collections(tmp_path,store)
    records=AssistantRecords(store,collections)
    return store,collections,records


class Encoder:
    constructions=0;encoded=0
    def __init__(self,root):type(self).constructions+=1
    def __enter__(self):return self
    def __exit__(self,*args):pass
    def identity(self):return {'model':'test','revision':'fixed'}
    def encode_text(self,text):return [1.]+[0.]*511
    def encode_image(self,data):type(self).encoded+=1;return [1.]+[0.]*511


def test_missing_index_built_once_and_complete_index_reused(context,tmp_path):
    _,collections,records=context;Encoder.constructions=Encoder.encoded=0
    for command in ('first','second'):
        job=records.enqueue(command,'find',{'collection_id':'source','query_text':'leaf'})
        execute_assistant_job(records,collections,tmp_path,job['id'],retrieval_factory=Encoder)
        result=records.get_job(job['id'])
        assert result['status']=='completed' and result['result']['matches'][0]['rank']==1
        assert result['result']['query']==job['request']
    assert Encoder.constructions==2 and Encoder.encoded==1


def test_multi_member_loading_preserves_started_job_total(context,tmp_path):
    _,collections,records=context
    original=collections.items('source')[0]
    members=sorted([original,dict(original,id='f'*32 if original['id']!='f'*32 else 'e'*32)],key=lambda x:x['id'])
    data=collections.read_image(original['id'])
    with patch.object(collections,'items',return_value=members),patch.object(collections,'read_image',return_value=data):
        job=records.enqueue('multi','find',{'collection_id':'source','query_text':'leaf'})
        assert job['total']==2
        execute_assistant_job(records,collections,tmp_path,job['id'],retrieval_factory=Encoder)
        completed=records.get_job(job['id'])
        assert completed['status']=='completed',completed
        assert len(completed['result']['matches'])==2


def test_image_query_excludes_same_content_and_group(context,tmp_path):
    _,collections,records=context;item=collections.items('source')[0]
    job=records.enqueue('image','find',{'collection_id':'source','image_id':item['id']})
    execute_assistant_job(records,collections,tmp_path,job['id'],retrieval_factory=Encoder)
    assert records.get_job(job['id'])['result']['matches']==[]


def test_failed_partial_index_not_published_and_sanitized(context,tmp_path):
    _,collections,records=context
    class Broken(Encoder):
        def encode_image(self,data):raise RuntimeError('/private/path SECRET')
    job=records.enqueue('broken','find',{'collection_id':'source','query_text':'leaf'})
    execute_assistant_job(records,collections,tmp_path,job['id'],retrieval_factory=Broken)
    assert records.get_job(job['id'])['error']=='runtime_failure'
    assert records.latest_index('source',Broken(tmp_path).identity()) is None
    assert 'SECRET' not in str(records.list_jobs())


def test_service_no_question_duplicate_command_and_model_free_reads(context,tmp_path):
    store,collections,records=context
    class Controller:
        def attach_assistant(self,r):assert r is records
        def submit_assistant(self,command,kind,request):return records.enqueue(command,kind,request)
        def cancel_assistant(self,j):return records.cancel_job(j)
    service=AssistantService(store,tmp_path,Controller(),collections=collections,records=records)
    item=collections.items('source')[0]['id']
    body={'command_id':'describe','item_id':item}
    status,job,_=service.handle('POST','/api/assistant/describe',{},body)
    assert status==201 and job['request']=={'item_id':item}
    assert service.handle('POST','/api/assistant/describe',{},body)[1]['id']==job['id']
    with pytest.raises(ValueError):service.handle('POST','/api/assistant/describe',{},dict(body,question='what?'))
    with patch('socket.socket',side_effect=AssertionError('network')),patch('leaflab.app.assistant.execute_assistant_job',side_effect=AssertionError('model')):
        assert service.handle('GET','/api/assistant/jobs',{},None)[0]==200
        assert service.handle('GET','/api/assistant/readiness',{},None)[0]==200
        assert service.handle('GET','/api/assistant/saved',{},None)[0]==200


class Process:
    def __init__(self,**kw):self.alive=True;self.closed=False;self.target=kw['target'];self.args=kw['args']
    def start(self):pass
    def is_alive(self):return self.alive
    def join(self,timeout=None):pass
    def terminate(self):self.alive=False
    def kill(self):self.alive=False
    def close(self):self.closed=True


@pytest.mark.parametrize('terminal',['cancel','deadline','exit'])
def test_shared_process_slot_cancel_deadline_child_exit_no_resend(context,tmp_path,terminal):
    store,collections,records=context
    controller=EvidenceController(store,tmp_path);controller.attach_assistant(records)
    item=collections.items('source')[0]['id']
    made=[]
    def process(**kw):p=Process(**kw);made.append(p);return p
    with patch('leaflab.app.evidence.multiprocessing.get_context') as spawn:
        spawn.return_value.Process.side_effect=process
        job=controller.submit_assistant('one','describe',{'item_id':item})
        assert len(made)==1 and made[0].target.__name__=='_run_assistant'
        assert controller.submit_assistant('one','describe',{'item_id':item})['id']==job['id']
        with pytest.raises(EvidenceError):controller.submit_assistant('other','describe',{'item_id':item})
        controller.tick();assert len(made)==1
        if terminal=='cancel':controller.cancel_assistant(job['id'])
        elif terminal=='deadline':
            with patch('leaflab.app.evidence.time.monotonic',return_value=controller._assistant_started+301):controller.tick()
        else:made[0].alive=False;controller.tick()
        expected={'cancel':'cancelled','deadline':'failed','exit':'interrupted'}[terminal]
        assert records.get_job(job['id'])['status']==expected
        assert records.get_job(job['id'])['error']=={'cancel':'cancelled','deadline':'deadline_exceeded','exit':'process_interrupted'}[terminal]
        assert made[0].closed and controller._lens_process is None
        assert store.health()['reserved_bytes']==0
        assert controller.submit_assistant('one','describe',{'item_id':item})['status']==expected
        assert len(made)==1


def test_worker_preserves_cancel_and_failed_description(context,tmp_path):
    _,collections,records=context;item=collections.items('source')[0]['id']
    def caption(data,**kw):
        records.cancel_job(job['id'])
        return {}
    job=records.enqueue('cancel','describe',{'item_id':item})
    execute_assistant_job(records,collections,tmp_path,job['id'],captioner=caption)
    assert records.get_job(job['id'])['status']=='cancelled'


def test_authenticated_server_routes_and_new_static_names(context,tmp_path):
    from test_app_server import request,login
    from leaflab.app.server import make_server,STATIC
    import threading
    store,collections,records=context;controller=EvidenceController(store,tmp_path)
    server=make_server(store,tmp_path,controller=controller)
    server.assistant_service=AssistantService(store,tmp_path,controller,collections=collections,records=records)
    thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
    try:
        assert request(server,'/api/assistant/jobs')[0]==401
        cookie=login(server)
        assert request(server,'/api/assistant/collections',cookie=cookie)[0]==200
        item=collections.items('source')[0]['id']
        with patch('leaflab.app.evidence.multiprocessing.get_context') as spawn:
            spawn.return_value.Process.side_effect=lambda **kw:Process(**kw)
            assert request(server,'/api/assistant/describe',method='POST',body={'command_id':'http','item_id':item},cookie=cookie,origin=False)[0]==403
            import json
            status,_,raw=request(server,'/api/assistant/describe',method='POST',body={'command_id':'http','item_id':item},cookie=cookie)
            job=json.loads(raw)
            assert status==201 and job['request']=={'item_id':item}
        assert '/assistant.mjs' in STATIC and '/assistant-view.mjs' in STATIC and '/assistant.css' in STATIC
    finally:
        controller.shutdown();server.shutdown();server.server_close();thread.join()


def test_saved_and_readiness_do_not_require_source_assets(context,tmp_path):
    store,collections,records=context;controller=EvidenceController(store,tmp_path)
    with patch('leaflab.assistant.collections.AssistantCollections',side_effect=AssertionError('source assets')):
        service=AssistantService(store,tmp_path,controller)
        assert service.handle('GET','/api/assistant/saved',{},None)[0]==200
        assert service.handle('GET','/api/assistant/jobs',{},None)[0]==200
        assert service.handle('GET','/api/assistant/readiness',{},None)[0]==200


def test_assistant_and_old_model_jobs_exclude_each_other(context,tmp_path):
    from leaflab.evidence.robustness_store import RobustnessStore
    store,collections,records=context;controller=EvidenceController(store,tmp_path)
    controller.attach_assistant(records)
    robust=RobustnessStore(store,collections.evidence);controller.attach_robustness(robust)
    item=collections.items('source')[0]['id']
    with patch('leaflab.app.evidence.multiprocessing.get_context') as spawn:
        spawn.return_value.Process.side_effect=lambda **kw:Process(**kw)
        job=controller.submit_assistant('new','describe',{'item_id':item})
        with pytest.raises(EvidenceError):controller.submit_robustness(dict(command_id='old',item_id=item,
            model_id='compact',transform={'kind':'brightness','factor':.75}))
        assert robust.list_runs()==[]
        controller.cancel_assistant(job['id'])
        run=controller.submit_robustness(dict(command_id='old',item_id=item,
            model_id='compact',transform={'kind':'brightness','factor':.75}))
        with pytest.raises(EvidenceError):controller.submit_assistant('next','describe',{'item_id':item})
        controller.shutdown(timeout=0)
    assert robust.get_run(run['id'])['status']=='interrupted'
    with patch.object(controller.jobs,'list',return_value=[{'status':'running'}]):
        controller._stopping.clear()
        with pytest.raises(EvidenceError):controller.submit_assistant('library','describe',{'item_id':item})


def test_description_retained_saved_export_and_no_models(context,tmp_path):
    import hashlib
    store,collections,records=context;controller=EvidenceController(store,tmp_path)
    service=AssistantService(store,tmp_path,controller,collections=collections,records=records)
    item=collections.items('source')[0]['id']
    job=records.enqueue('caption','describe',{'item_id':item})
    def caption(data,**kw):return dict(schema_version=1,kind='describe',input_sha256=hashlib.sha256(data).hexdigest(),
        text=' A leaf.\n',identity={'model':'fake','snapshot_path':'/Users/private/key'},completion_reason='eos',
        elapsed_seconds=.1,limitations=['Unverified.'])
    execute_assistant_job(records,collections,tmp_path,job['id'],captioner=caption)
    assert records.get_job(job['id'])['result']['text']==' A leaf.\n'
    saved=service.handle('POST','/api/assistant/saved',{},dict(command_id='save',job_id=job['id']))[1]
    with patch('leaflab.app.assistant.execute_assistant_job',side_effect=AssertionError('model')),patch('socket.socket',side_effect=AssertionError('network')):
        for fmt in ('html','json'):
            data=service.handle('GET','/api/assistant/saved/'+saved['id']+'/export',{'format':fmt},None)[1]
            assert b'/Users/private' not in data and b'A leaf.' in data


def test_spawn_failure_and_restart_are_terminal_metadata_only(context,tmp_path):
    store,collections,records=context;controller=EvidenceController(store,tmp_path);controller.attach_assistant(records)
    item=collections.items('source')[0]['id']
    with patch('leaflab.app.evidence.multiprocessing.get_context',side_effect=RuntimeError('SECRET /private')):
        job=controller.submit_assistant('broken','describe',{'item_id':item})
    assert job['status']=='failed' and job['error']=='worker_failure'
    pending=records.enqueue('pending','describe',{'item_id':item})
    with patch('leaflab.assistant.collections.AssistantCollections',side_effect=AssertionError('source')):
        new=EvidenceController(store,tmp_path)
    assert records.get_job(pending['id'])['status']=='interrupted'
    assert store.health()['reserved_bytes']==0


def test_failed_caption_acceptance_refuses_before_reservation_or_worker(context,tmp_path):
    import json
    from leaflab.assistant import understand
    from test_assistant_understand import receipt
    store,collections,records=context;controller=EvidenceController(store,tmp_path)
    service=AssistantService(store,tmp_path,controller,collections=collections,records=records)
    path=tmp_path/understand.RECEIPT;path.parent.mkdir(parents=True)
    (path.parent/'description_smoke_attempt01.json').write_bytes(b'{}')
    path.write_text(json.dumps(dict(receipt(),status='failed',error='runtime_failure')))
    with patch('leaflab.app.evidence.multiprocessing.get_context',side_effect=AssertionError('worker')):
        with pytest.raises(EvidenceError):service.handle('POST','/api/assistant/describe',{},
            dict(command_id='failed-profile',item_id=collections.items('source')[0]['id']))
    assert records.list_jobs()==[] and store.health()['reserved_bytes']==0
