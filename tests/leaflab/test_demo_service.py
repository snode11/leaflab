"""Generated service/process contracts only; no real model or image execution."""
import base64
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import time

import pytest


def generated_readiness(root):
    return dict(schema='leaflab_demo_readiness_v1', default_task_id='tomato',
        tasks=[dict(task_id=t,display_name=t,ready=True,status='available_unverified',
                    reason='Generated test fixture',model_id=t,class_count=n)
               for t,n in (('tomato',3),('flowers',102))])


def generated_predict(root, task, raw, request_id):
    n=3 if task=='tomato' else 102
    probabilities=[.6]+[.4/(n-1)]*(n-1)
    return dict(schema='leaflab_demo_prediction_v1',origin='live_inference',
        request_id=request_id,task_id=task,
        input=dict(sha256=hashlib.sha256(raw).hexdigest(),width=20,height=20),
        prediction=dict(class_id=0,label='class0',display_name=None,probabilities=probabilities),
        branches=dict(overview_probabilities=None,detail_probabilities=None,
                      unavailable_reason='Generated process fixture'),views=[],
        model=dict(id=task,checkpoint_sha256='a'*64),
        runtime=dict(python='generated',torch='generated',device='cpu',dtype='float32',
                     threads=2,worker_pid=os.getpid()),
        timing=dict(total_seconds=0.001,scope='Generated fixture, not measured inference'),
        execution=dict(student_forward_calls=1,teacher_forward_calls=0,controller_calls=0),
        uncertainty=dict(status='not_calibrated',score_semantics='uncalibrated_closed_set'),
        limitations=['Generated fixture; no scientific or native result'])


def generated_validate(value, task, request_id, digest):
    assert value['schema']=='leaflab_demo_prediction_v1'
    assert value['task_id']==task and value['request_id']==request_id
    assert value['input']['sha256']==digest and value['origin']=='live_inference'
    assert len(value['prediction']['probabilities'])==(3 if task=='tomato' else 102)


def generated_wrong_request(root, task, raw, request_id):
    value=generated_predict(root,task,raw,request_id)
    value['request_id']='wrong'
    return value


def generated_fail(root,task,raw,request_id):
    raise RuntimeError('/private/secret-checkpoint/credentials')


def generated_slow(root,task,raw,request_id):
    time.sleep(20)
    return generated_predict(root,task,raw,request_id)


def service(root, predictor=generated_predict, **kwargs):
    assert importlib.util.find_spec('leaflab.app.demo'), 'Bounded Compact demo service missing'
    from leaflab.app.demo import DemoRecognitionService
    return DemoRecognitionService(root,predictor=predictor,
        readiness_provider=generated_readiness,validator=generated_validate,**kwargs)


def request_body(command='a'*32,task='tomato',raw=b'generated-image-bytes'):
    return dict(command_id=command,task_id=task,data_base64=base64.b64encode(raw).decode())


def terminal(s,identifier,timeout=8):
    until=time.monotonic()+timeout
    while time.monotonic()<until:
        value=s.handle('GET','/api/demo/jobs/'+identifier,{},None)[1]
        if value['status'] in ('completed','failed'):return value
        time.sleep(.01)
    pytest.fail('Generated owned worker did not close in its bounded test window')


def test_readiness_is_not_a_live_execution_receipt(tmp_path):
    s=service(tmp_path)
    try:
        status,value,mime,headers=s.handle('GET','/api/demo/readiness',{},None)
        assert status==200 and value['default_task_id']=='tomato'
        assert value['tasks'][1]['status']=='available_unverified'
        assert s._process is None and s.jobs=={}
    finally:s.shutdown()


@pytest.mark.parametrize('extra', [{'truth':0},{'model':'/tmp/model.pt'},{'seed':43},{'mask':[]}])
def test_closed_photo_only_request_rejects_labels_and_paths(tmp_path,extra):
    from leaflab.app.server import RequestError
    s=service(tmp_path)
    try:
        with pytest.raises(RequestError) as error:
            s.handle('POST','/api/demo/jobs',{},dict(request_body(),**extra))
        assert error.value.status==400 and s.jobs=={}
    finally:s.shutdown()


@pytest.mark.parametrize('change',[{'task_id':'dino'},{'command_id':'not-hex'},
    {'data_base64':'eA==\n'},{'data_base64':''},{'data_base64':'not!base64'}])
def test_invalid_request_never_spawns(tmp_path,change):
    from leaflab.app.server import RequestError
    s=service(tmp_path)
    try:
        with pytest.raises(RequestError):
            s.handle('POST','/api/demo/jobs',{},dict(request_body(),**change))
        assert s._process is None and s.jobs=={}
    finally:s.shutdown()


def test_request_result_uses_an_owned_separate_process_and_exact_binding(tmp_path):
    s=service(tmp_path)
    try:
        code,queued,_,_=s.handle('POST','/api/demo/jobs',{},request_body())
        assert code==202 and queued['task_id']=='tomato'
        value=terminal(s,queued['id'])
        assert value['status']=='completed'
        assert value['result']['runtime']['worker_pid']!=os.getpid()
        assert value['result']['input']['sha256']==hashlib.sha256(b'generated-image-bytes').hexdigest()
        again=s.handle('POST','/api/demo/jobs',{},request_body())[1]
        assert again['status']=='completed' and again['result']==value['result']
        assert 'data_base64' not in value and 'sha256' not in value
    finally:
        assert s.shutdown() is True
    assert s._process is None


def test_same_command_cannot_change_task_or_image(tmp_path):
    from leaflab.app.server import RequestError
    s=service(tmp_path)
    try:
        s.handle('POST','/api/demo/jobs',{},request_body())
        for body in (request_body(task='flowers'),request_body(raw=b'other')):
            with pytest.raises(RequestError) as error:s.handle('POST','/api/demo/jobs',{},body)
            assert error.value.status==409
    finally:s.shutdown()


def test_only_one_active_request_and_shutdown_reaps_it(tmp_path):
    from leaflab.app.server import RequestError
    s=service(tmp_path,generated_slow)
    s.handle('POST','/api/demo/jobs',{},request_body())
    with pytest.raises(RequestError) as error:
        s.handle('POST','/api/demo/jobs',{},request_body(command='b'*32,task='flowers'))
    assert error.value.status==409
    assert s.shutdown() is True and s._process is None
    value=terminal(s,'a'*32)
    assert value['status']=='failed' and 'result' not in value
    with pytest.raises(RequestError):s.handle('POST','/api/demo/jobs',{},request_body(command='c'*32))


@pytest.mark.parametrize('predictor',[generated_fail,generated_wrong_request])
def test_failure_or_mismatched_child_never_returns_saved_fallback_or_details(tmp_path,predictor):
    s=service(tmp_path,predictor)
    try:
        s.handle('POST','/api/demo/jobs',{},request_body())
        value=terminal(s,'a'*32)
        assert value['status']=='failed' and 'result' not in value
        assert 'private' not in json.dumps(value) and 'credentials' not in json.dumps(value)
    finally:s.shutdown()


def test_worker_timeout_is_failed_not_automatically_retried(tmp_path):
    s=service(tmp_path,generated_slow,worker_timeout=.2)
    try:
        s.handle('POST','/api/demo/jobs',{},request_body())
        value=terminal(s,'a'*32)
        assert value['status']=='failed' and 'result' not in value
        assert s.handle('POST','/api/demo/jobs',{},request_body())[1]==value
    finally:s.shutdown()


def test_capped_session_does_not_discard_earlier_results(tmp_path):
    from leaflab.app.server import RequestError
    s=service(tmp_path)
    try:
        for number in range(16):
            identifier=f'{number:032x}'
            s.handle('POST','/api/demo/jobs',{},request_body(command=identifier))
            assert terminal(s,identifier)['status']=='completed'
        with pytest.raises(RequestError) as error:
            s.handle('POST','/api/demo/jobs',{},request_body(command='f'*32))
        assert error.value.status==409 and len(s.jobs)==16
        assert s.handle('GET','/api/demo/jobs/'+'0'*32,{},None)[1]['status']=='completed'
    finally:s.shutdown()


def test_explicit_uncapped_local_service_keeps_history_and_one_active_job(tmp_path):
    from leaflab.app.server import RequestError
    s = service(tmp_path, generated_slow, max_jobs=None)
    try:
        # Synthetic terminal records avoid launching 65 unnecessary processes.
        s.jobs.update({f'{i:032x}': {'id': f'{i:032x}', 'task_id': 'tomato',
                                  'input_sha256': 'a' * 64, 'status': 'completed'}
                       for i in range(65)})
        before = dict(s.jobs)
        code, row, _, _ = s.handle('POST', '/api/demo/jobs', {}, request_body())
        assert code == 202 and len(s.jobs) == 66
        assert all(s.jobs[key] == value for key, value in before.items())
        with pytest.raises(RequestError, match='already running'):
            s.handle('POST', '/api/demo/jobs', {}, request_body(command='b' * 32))
        assert len(s.jobs) == 66
    finally:
        assert s.shutdown() is True


def test_unknown_read_paths_queries_and_bodies_are_refused(tmp_path):
    from leaflab.app.server import RequestError
    s=service(tmp_path)
    try:
        for method,path,query,body in [
            ('GET','/api/demo/jobs/'+'f'*32,{},None),
            ('GET','/api/demo/readiness',{'task':'flowers'},None),
            ('GET','/api/demo/readiness',{},{}),
            ('PATCH','/api/demo/jobs',{},request_body()),
        ]:
            with pytest.raises(RequestError):s.handle(method,path,query,body)
        assert s.jobs=={}
    finally:s.shutdown()


def test_shutdown_never_claims_clean_when_owned_process_remains(tmp_path):
    s=service(tmp_path)
    # Generated ownership anomaly: no actual child is created by this test.
    retained=object();s._process=retained
    assert s.shutdown() is False
    assert s._process is retained
