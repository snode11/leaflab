"""Generated authenticated loopback only; no model admission."""
import base64
import json
import pytest
from leaflab.app.selective import SelectiveService
from test_app_server import running,request,login
from test_app_storage import image_bytes


def test_unavailable_receipt_recovery_export_and_closed_inputs(tmp_path,monkeypatch):
    monkeypatch.setattr('leaflab.app.evidence.multiprocessing.get_context',
        lambda *a:pytest.fail('no worker without admission'))
    with running(tmp_path) as (server,store):
        path='/api/testbench/selective/'
        assert request(server,path+'readiness')[0]==401
        cookie=login(server)
        assert request(server,path+'jobs','POST',{},cookie=cookie,origin=False)[0]==403
        ready=json.loads(request(server,path+'readiness',cookie=cookie)[2])
        assert ready['readiness']['can_check'] is False
        uploaded=json.loads(request(server,'/api/testbench/import','POST',dict(command_id='u',
            batch_id='b',filename='generated.png',data_base64=base64.b64encode(image_bytes()).decode()),cookie=cookie)[2])
        body=dict(command_id='check',image_id=uploaded['image']['image_id'])
        for extra in ('policy','threshold','model','path','factory','truth','source'):
            assert request(server,path+'jobs','POST',dict(body,**{extra:'x'}),cookie=cookie)[0]==400
        status,_,raw=request(server,path+'jobs','POST',body,cookie=cookie)
        assert status==201
        job=json.loads(raw)['job']
        assert job['status']=='completed' and job['result']['status']=='unavailable'
        assert 'predicted_label' not in job['result']
        assert request(server,path+'jobs','POST',body,cookie=cookie)[0]==200
        assert json.loads(request(server,path+'jobs/by-command/check',cookie=cookie)[2])['job']==job
        assert json.loads(request(server,path+'jobs/'+job['id'],cookie=cookie)[2])['job']==job
        assert json.loads(request(server,path+'jobs',cookie=cookie)[2])['total']==1
        assert request(server,path+'jobs/'+job['id']+'/export?format=json',cookie=cookie)[0]==200
        assert b'not a diagnosis' in request(server,path+'jobs/'+job['id']+'/export?format=html',cookie=cookie)[2]
        assert store.health()['reserved_bytes']==0 and server.controller._lens_process is None
        second=json.loads(request(server,'/api/testbench/import','POST',dict(command_id='u2',
            batch_id='b',filename='generated-2.png',data_base64=base64.b64encode(image_bytes()).decode()),cookie=cookie)[2])
        assert request(server,path+'jobs','POST',dict(body,image_id=second['image']['image_id']),cookie=cookie)[0]==409
        assert request(server,path+'readiness?threshold=0.1',cookie=cookie)[0]==400
        assert request(server,path+'jobs/'+job['id']+'/cancel','POST',{'policy':{}},cookie=cookie)[0]==400
