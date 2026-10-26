"""Generated HTTP contract, no model execution or real image decoding."""
import base64
import importlib.util
import json
import time
from test_app_server import running,request,login


def service():
    assert importlib.util.find_spec('leaflab.app.recognition'), 'Photo-only API missing'
    from leaflab.app.recognition import RecognitionService
    return RecognitionService


def test_not_trained_never_starts_model_and_api_is_photo_only(tmp_path):
    with running(tmp_path) as (server,_):
        cookie=login(server)
        status,_,raw=request(server,'/api/recognition/readiness',cookie=cookie)
        assert status==200 and json.loads(raw)['ready'] is False
        body=dict(command_id='a'*32,data_base64=base64.b64encode(b'generated').decode())
        assert request(server,'/api/recognition/jobs','POST',dict(body,mask=[]),cookie=cookie)[0]==400
        assert request(server,'/api/recognition/jobs','POST',body,cookie=cookie)[0]==503
        assert request(server,'/api/recognition/readiness')[0]==401
        assert request(server,'/recognition.mjs')[0]==200


def test_async_result_single_call_and_idempotency(tmp_path):
    calls=[]
    def predict(raw):
        calls.append(raw)
        return dict(label='early_blight',raw='early_blight',width=80,height=60,
            regions=[[0,0,20,20],[40,30,60,50]],grid=[[.5]*12 for _ in range(12)],
            method='leaflab_spatial_value_lora_v1',condition='region_lora',
            uncertainty=None,uncertainty_status='not_calibrated')
    with running(tmp_path) as (server,_):
        server.recognition_service=service()(predict)
        cookie=login(server);body=dict(command_id='b'*32,data_base64=base64.b64encode(b'generated').decode())
        status,_,raw=request(server,'/api/recognition/jobs','POST',body,cookie=cookie)
        assert status==202;job=json.loads(raw)
        for _ in range(50):
            state=json.loads(request(server,'/api/recognition/jobs/'+job['id'],cookie=cookie)[2])
            if state['status']=='completed':break
            time.sleep(.01)
        assert state['result']['label']=='early_blight' and state['result']['uncertainty'] is None
        assert request(server,'/api/recognition/jobs','POST',body,cookie=cookie)[0]==202
        assert len(calls)==1
        assert request(server,'/api/recognition/jobs','POST',dict(body,data_base64='YmFk'),cookie=cookie)[0]==409


def test_failed_backend_does_not_fallback_or_expose_error(tmp_path):
    def fail(raw):raise RuntimeError('/private/checkpoint/secret')
    with running(tmp_path) as (server,_):
        server.recognition_service=service()(fail);cookie=login(server)
        _,_,raw=request(server,'/api/recognition/jobs','POST',dict(command_id='c'*32,data_base64='eA=='),cookie=cookie)
        job=json.loads(raw)
        for _ in range(50):
            state=json.loads(request(server,'/api/recognition/jobs/'+job['id'],cookie=cookie)[2])
            if state['status']=='failed':break
            time.sleep(.01)
        assert state['status']=='failed' and 'result' not in state and 'private' not in str(state)


def test_demo_document_opens_without_a_manual_session_step(tmp_path):
    with running(tmp_path) as (server,_):
        status,headers,html=request(server,'/')
        assert status==200 and 'Set-Cookie' in headers
        assert 'HttpOnly' in headers['Set-Cookie'] and 'SameSite=Strict' in headers['Set-Cookie']
        cookie=headers['Set-Cookie'].split(';')[0]
        assert request(server,'/api/recognition/readiness',cookie=cookie)[0]==200
        assert request(server,'/api/recognition/readiness')[0]==401
        assert request(server,'/api/cases','POST',{'title':'x'},cookie=cookie,origin=False)[0]==403
        assert b'Quit app' not in html and b'id="quit"' not in html


def test_independent_backend_artifact_and_saved_study_states(tmp_path):
    with running(tmp_path) as (server,_):
        cookie=login(server)
        value=json.loads(request(server,'/api/recognition/readiness',cookie=cookie)[2])
        assert value['backend']['status']=='offline'
        assert value['model_artifact']['status']=='missing'
        assert value['study']['status']=='awaiting'
        assert value['evidence']['status']=='unverified'
        assert 'not trained' not in str(value)
        status,_,raw=request(server,'/api/studies',cookie=cookie)
        assert status==200 and len(json.loads(raw)['records'])==3
        assert request(server,'/api/studies','POST',{},cookie=cookie)[0]==405
        assert request(server,'/studies.mjs')[0]==200


def test_backend_state_tracks_loading_and_inference_failure():
    from leaflab.app.recognition import RecognitionService
    s=RecognitionService(backend_status='loading')
    assert s.route('GET','/api/recognition/readiness',{},None)[1]['backend']['status']=='loading'
    def fail(raw):raise RuntimeError('generated')
    s=RecognitionService(fail);s.jobs['x']={};s.run('x',b'generated')
    v=s.route('GET','/api/recognition/readiness',{},None)[1]
    assert v['backend']['status']=='inference_failed' and not v['ready']
