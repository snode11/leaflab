import copy
import json
from pathlib import Path

import pytest

from leaflab.quality.runner import PilotError,run_pilot,QUERIES,CAPS


class Clock:
    def __init__(self):self.value=0.
    def __call__(self):return self.value
    def sleep(self,seconds):self.value+=seconds


def manifest():
    members=[dict(id=f'{i:032x}',image_sha256=f'{i:064x}',group_id=f'g{i%452}',collection_id='source') for i in range(580)]
    identity=dict(model_id='Qwen/Qwen3-VL-4B-Instruct',model_revision='ebb281ec70b05090aa6165b016eac8ec08e71b17',
        device='mps',precision='float16',attention='eager',max_pixels=200704,max_input_tokens=1536,max_new_tokens=128,
        prompt_sha256='b810e1d6220222820db0ccfece4711ade6d700361a5a51c227d57be0bee300d7',do_sample=False,num_beams=1,
        torch_version='2.11.0',transformers_version='4.57.6',weights_sha256={'one':'a'*64})
    return dict(schema_version=1,run_id='generated_quality',source_members=members,
        queries=[dict(query_id=f'Q{i+1:02}',query_text=q) for i,q in enumerate(QUERIES)],
        caption_cases=[dict(case_id=f'C{i+1:02}',item_id=m['id'],image_sha256=m['image_sha256'],group_id=m['group_id']) for i,m in enumerate(members[:6])],
        index_id='a'*32,encoder_identity={'model_id':'ViT-B-32','dimensions':512},description_identity=identity,
        caps=dict(CAPS),provenance={'synthetic':True})


class API:
    def __init__(self,m,clock,*,uncertain=False,mode=None):
        self.m=m;self.clock=clock;self.posts=[];self.jobs={};self.uncertain=uncertain;self.mode=mode;self.cancelled=[]
    def request(self,method,path,body=None,**kwargs):
        if path=='/api/health':return 200,dict(storage=dict(writable=True,used_bytes=1,reserved_bytes=0,quota_bytes=2*1024**3,free_bytes=20*1024**3),controller_error=None,running_jobs=[],model_worker_busy=False)
        if path=='/api/assistant/readiness':return 200,dict(find={'available':True},describe={'available':True,'runtime_verified':True})
        if path=='/api/jobs':return 200,{'jobs':[]}
        if path=='/api/assistant/jobs':return 200,{'jobs':list(self.jobs.values())}
        if path.endswith('/cancel'):
            jid=path.split('/')[-2];self.cancelled.append(jid);self.jobs[jid]['status']='cancelled';return 200,self.jobs[jid]
        if method=='POST':
            assert not any(j['status'] in ('running','queued') for j in self.jobs.values())
            self.posts.append(copy.deepcopy(body));kind=path.rsplit('/',1)[-1];jid=f'{len(self.posts):032x}'
            request={k:v for k,v in body.items() if k!='command_id'}
            if kind=='find':result=dict(schema_version=1,kind='find',query=request,index_id=self.m['index_id'],encoder_identity=self.m['encoder_identity'],matches=[])
            else:
                case=next(c for c in self.m['caption_cases'] if c['item_id']==request['item_id'])
                result=dict(schema_version=1,kind='describe',input_sha256=case['image_sha256'],text=' Exact text.\n',
                    identity=dict(self.m['description_identity'],input_tokens=258,output_tokens=86),completion_reason='eos',elapsed_seconds=1.,limitations=['Unverified'])
            job=dict(id=jid,command_id=body['command_id'],kind=kind,status='running',request=request,done=0,total=1,
                phase='loading',result=result,error=None,created_at='fixed',updated_at='fixed')
            self.jobs[jid]=job
            if self.uncertain:
                from leaflab.quality.runner import TransportError
                self.uncertain=False;raise TransportError('SECRET_COOKIE')
            return 201,copy.deepcopy(job)
        jid=path.rsplit('/',1)[-1];job=self.jobs[jid]
        if self.mode=='deadline':self.clock.value+=301
        elif self.mode=='indexing':job['phase']='indexing'
        else:
            job['status']='completed';job['phase']='finished'
            if self.mode=='wrong_index':job['result']['index_id']='b'*32
            if self.mode=='wrong_prompt' and job['kind']=='describe':job['result']['identity']['prompt_sha256']='c'*64
            if self.mode=='wrong_input' and job['kind']=='describe':job['result']['input_sha256']='c'*64
            if self.mode=='failure':job.update(status='failed',error='runtime_failure',result=None)
        return 200,copy.deepcopy(job)


def run(tmp_path,api,m,clock):
    return run_pilot(m,tmp_path/'baseline',api,clock=clock,sleep=clock.sleep,
        index_preflight=lambda:None,disk_free=lambda:20*1024**3)


def test_serial18_requests_exact_outputs_and_existing_output_refusal(tmp_path):
    m=manifest();clock=Clock();api=API(m,clock)
    summary=run(tmp_path,api,m,clock)
    assert summary['status']=='completed' and len(api.posts)==18
    assert [b.get('query_text') for b in api.posts[:12]]==list(QUERIES)
    assert [b['item_id'] for b in api.posts[12:]]==[c['item_id'] for c in m['caption_cases']]
    raw=json.loads((tmp_path/'baseline/raw/describe_C01.json').read_text())
    assert raw['job']['result']['text']==' Exact text.\n'
    assert raw['accepted'] is True
    assert raw['unavailable_instrumentation']['prepared_pixel_sha256'] is None
    assert 'SECRET_COOKIE' not in ''.join(p.read_text() for p in (tmp_path/'baseline').rglob('*.json'))
    with pytest.raises(PilotError):run(tmp_path,api,m,clock)
    assert len(api.posts)==18


def test_uncertain_submit_get_reconciliation_never_second_post(tmp_path):
    m=manifest();clock=Clock();api=API(m,clock,uncertain=True)
    assert run(tmp_path,api,m,clock)['status']=='completed'
    assert len(api.posts)==18 and len({b['command_id'] for b in api.posts})==18


@pytest.mark.parametrize('mode',['deadline','indexing','wrong_index','wrong_prompt','wrong_input','failure'])
def test_stop_and_preserve_partial_raw_without_second_generation(tmp_path,mode):
    m=manifest();clock=Clock();api=API(m,clock,mode=mode)
    result=run(tmp_path,api,m,clock)
    assert result['status']=='stopped'
    assert len(api.posts)==(13 if mode in ('wrong_prompt','wrong_input') else 1)
    assert (tmp_path/'baseline/summary.json').exists()
    if mode in ('deadline','indexing'):assert api.cancelled


def test_preflight_before_fresh_output_and_all_posts(tmp_path):
    m=manifest();clock=Clock();api=API(m,clock)
    with pytest.raises(PilotError):run_pilot(m,tmp_path/'baseline',api,clock=clock,sleep=clock.sleep,
        index_preflight=lambda:(_ for _ in ()).throw(PilotError('stale_index')),disk_free=lambda:20*1024**3)
    assert not (tmp_path/'baseline').exists() and api.posts==[]


def test_aggregate_find_cap_not_reset_per_query(tmp_path):
    m=manifest();clock=Clock()
    class Slow(API):
        def request(self,method,path,body=None,**kwargs):
            if method=='GET' and path.startswith('/api/assistant/jobs/') and not path.endswith('/cancel'):clock.value+=70
            return super().request(method,path,body,**kwargs)
    api=Slow(m,clock)
    result=run(tmp_path,api,m,clock)
    assert result['status']=='stopped' and result['reason']=='deadline_exceeded'
    assert len(api.posts)==9 and all('query_text' in b for b in api.posts)


def test_uncertain_submission_absent_never_resends(tmp_path):
    from leaflab.quality.runner import TransportError
    m=manifest();clock=Clock()
    class Absent(API):
        def request(self,method,path,body=None,**kwargs):
            if method=='POST':self.posts.append(body);raise TransportError('PRIVATE_RAW')
            return super().request(method,path,body,**kwargs)
    api=Absent(m,clock)
    result=run(tmp_path,api,m,clock)
    assert result['reason']=='submission_unresolved' and len(api.posts)==1
    assert 'PRIVATE_RAW' not in (tmp_path/'baseline/summary.json').read_text()


def test_bad_response_identity_never_cancels_another_command(tmp_path):
    m=manifest();clock=Clock()
    class Wrong(API):
        def request(self,method,path,body=None,**kwargs):
            status,value=super().request(method,path,body,**kwargs)
            if method=='POST' and not path.endswith('/cancel'):value['command_id']='someone_else'
            return status,value
    api=Wrong(m,clock)
    assert run(tmp_path,api,m,clock)['reason']=='job_identity'
    assert api.cancelled==[]


def test_durable_command_saved_before_post_and_no_secret_result(tmp_path):
    m=manifest();clock=Clock()
    class Secret(API):
        secrets=('SECRET_COOKIE',)
        def request(self,method,path,body=None,**kwargs):
            if method=='POST' and not path.endswith('/cancel'):
                assert (tmp_path/'baseline/commands/find_Q01.json').exists()
            status,value=super().request(method,path,body,**kwargs)
            if method=='GET' and path.startswith('/api/assistant/jobs/'):value['result']['query']['query_text']='SECRET_COOKIE'
            return status,value
    api=Secret(m,clock);result=run(tmp_path,api,m,clock)
    assert result['status']=='stopped'
    assert 'SECRET_COOKIE' not in ''.join(p.read_text() for p in (tmp_path/'baseline').rglob('*.json'))


def test_real_read_only_index_authentication_and_no_mutation(tmp_path):
    from leaflab.quality.runner import index_preflight,_canonical
    import hashlib,sqlite3
    m=manifest();entries=[dict(item_id=r['id'],image_sha256=r['image_sha256'],group_id=r['group_id'],vector=[1.]+[0.]*511) for r in m['source_members']]
    m['index_id']=hashlib.sha256(_canonical(dict(collection_id='source',membership=m['source_members'],encoder_identity=m['encoder_identity'],entries=entries)).encode()).hexdigest()[:32]
    path=tmp_path/'leaflab.sqlite3';connection=sqlite3.connect(path)
    connection.execute('CREATE TABLE assistant_indexes(id,collection_id,membership_json,membership_sha256,encoder_json,entries_json)')
    connection.execute('INSERT INTO assistant_indexes VALUES(?,?,?,?,?,?)',(m['index_id'],'source',_canonical(m['source_members']),
        hashlib.sha256(_canonical(m['source_members']).encode()).hexdigest(),_canonical(m['encoder_identity']),_canonical(entries)))
    connection.commit();connection.close();before=path.read_bytes()
    index_preflight(tmp_path,m);assert path.read_bytes()==before
    m['encoder_identity']={'different':True}
    with pytest.raises(PilotError):index_preflight(tmp_path,m)
    assert path.read_bytes()==before


@pytest.mark.parametrize('case',['caps','queries','case_hash','encoder'])
def test_frozen_manifest_refusal_before_output(tmp_path,case):
    m=manifest();clock=Clock();api=API(m,clock)
    if case=='caps':m['caps']['caption_seconds']=301
    elif case=='queries':m['queries'][0]['query_text']='new prompt'
    elif case=='case_hash':m['caption_cases'][0]['image_sha256']='f'*64
    else:m['encoder_identity']={}
    with pytest.raises(PilotError):run(tmp_path,api,m,clock)
    assert api.posts==[] and not (tmp_path/'baseline').exists()


def test_orchestration_cap_before_model_dispatch(tmp_path):
    m=manifest();clock=Clock()
    class Overhead(API):
        def request(self,method,path,body=None,**kwargs):
            if path=='/api/health':clock.value+=121
            return super().request(method,path,body,**kwargs)
    api=Overhead(m,clock)
    with pytest.raises(PilotError):run(tmp_path,api,m,clock)
    assert api.posts==[] and not (tmp_path/'baseline').exists()


def test_cli_help_is_model_and_credential_free(monkeypatch,capsys):
    from leaflab.quality.runner import main
    monkeypatch.setattr('leaflab.app.launcher.read_instance',lambda *a:pytest.fail('credentials'))
    with pytest.raises(SystemExit) as exc:main(['--help'])
    assert exc.value.code==0 and '--manifest' in capsys.readouterr().out


def test_completed_caption_after_deadline_preserved_but_not_accepted(tmp_path):
    m=manifest();clock=Clock()
    class Late(API):
        def request(self,method,path,body=None,**kwargs):
            status,value=super().request(method,path,body,**kwargs)
            if method=='GET' and path.startswith('/api/assistant/jobs/') and value['kind']=='describe':clock.value+=301
            return status,value
    api=Late(m,clock);summary=run(tmp_path,api,m,clock)
    assert summary['status']=='stopped' and len(api.posts)==13
    raw=json.loads((tmp_path/'baseline/raw/describe_C01.json').read_text())
    assert raw['job']['status']=='completed' and raw['job']['result']['text']==' Exact text.\n'
    assert raw['accepted'] is False and raw['error']=='deadline_exceeded'


class DrainingAPI(API):
    def __init__(self,m,clock,drain=1):super().__init__(m,clock);self.drain=drain;self.release_at=0.;self.drain_gets=0
    def request(self,method,path,body=None,**kwargs):
        if method=='POST' and not path.endswith('/cancel'):
            assert not self.clock()<self.release_at
        status,value=super().request(method,path,body,**kwargs)
        if method=='GET' and path.startswith('/api/assistant/jobs/') and value['status']=='completed':
            self.release_at=self.clock()+self.drain
        if path=='/api/health':
            value['model_worker_busy']=self.clock()<self.release_at
            if value['model_worker_busy']:self.drain_gets+=1
        return status,value


def test_terminal_job_waits_get_only_for_actual_process_release(tmp_path):
    m=manifest();clock=Clock();api=DrainingAPI(m,clock)
    assert run(tmp_path,api,m,clock)['status']=='completed'
    assert len(api.posts)==18 and api.drain_gets>=17
    assert clock()>=17 # controlled time advances only through polling sleep


def test_worker_drain_timeout_prevents_next_model_post(tmp_path):
    m=manifest();clock=Clock();api=DrainingAPI(m,clock,drain=6)
    summary=run(tmp_path,api,m,clock)
    assert summary['status']=='stopped' and summary['reason']=='worker_drain_timeout'
    assert len(api.posts)==1 and api.cancelled==[]
    assert clock()<=6
    assert json.loads((tmp_path/'baseline/raw/find_Q01.json').read_text())['accepted'] is True


@pytest.mark.parametrize('mode',['initial_busy','missing','wrong_type'])
def test_required_health_worker_field_refuses_initial_competing_work(tmp_path,mode):
    m=manifest();clock=Clock()
    class Invalid(API):
        def request(self,method,path,body=None,**kwargs):
            status,value=super().request(method,path,body,**kwargs)
            if path=='/api/health':
                if mode=='missing':value.pop('model_worker_busy')
                else:value['model_worker_busy']=True if mode=='initial_busy' else 0
            return status,value
    api=Invalid(m,clock)
    with pytest.raises(PilotError):run(tmp_path,api,m,clock)
    assert not (tmp_path/'baseline').exists() and api.posts==[]


def test_actual_health_reports_completed_but_live_aux_slot_without_tick(tmp_path):
    import threading
    from unittest.mock import patch
    from leaflab.storage import Store
    from leaflab.assistant.records import AssistantRecords
    from leaflab.app.evidence import EvidenceController
    from leaflab.app.assistant import execute_assistant_job
    from leaflab.app.server import make_server
    from test_assistant_collections import setup_collections
    from test_assistant_backend import Process,Encoder
    from test_app_server import request
    store=Store(tmp_path/'workspace',min_free_bytes=0);collections=setup_collections(tmp_path,store)
    records=AssistantRecords(store,collections);controller=EvidenceController(store,tmp_path);controller.attach_assistant(records)
    with patch('leaflab.app.evidence.multiprocessing.get_context') as spawn:
        spawn.return_value.Process.side_effect=lambda **kw:Process(**kw)
        job=controller.submit_assistant('generated','find',{'collection_id':'source','query_text':'leaf'})
    execute_assistant_job(records,collections,tmp_path,job['id'],retrieval_factory=Encoder)
    assert records.get_job(job['id'])['status']=='completed' and store.health()['reserved_bytes']==0
    assert controller._lens_process.is_alive()
    server=make_server(store,tmp_path,controller=controller)
    thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
    cookie=f'leaflab_session_{server.server_port}={server.cookie_token}'
    try:
        with patch.object(controller,'tick',side_effect=AssertionError('GET must not tick')),patch('leaflab.app.assistant.execute_assistant_job',side_effect=AssertionError('model')):
            status,_,raw=request(server,'/api/health',cookie=cookie)
            assert status==200 and json.loads(raw)['model_worker_busy'] is True
        controller._lens_process.alive=False;controller.tick()
        assert json.loads(request(server,'/api/health',cookie=cookie)[2])['model_worker_busy'] is False
        controller._process=Process(target=None,args=())
        assert json.loads(request(server,'/api/health',cookie=cookie)[2])['model_worker_busy'] is True
        controller._process=None
    finally:
        controller.shutdown();server.shutdown();server.server_close();thread.join()
