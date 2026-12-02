"""Generated HTTP wiring tests; no real image/model inference."""
import http.client
import json
import threading

from test_app_server import running,request,login


class GeneratedDemo:
    def __init__(self):self.calls=[];self.closed=threading.Event()
    def handle(self,method,path,query,body):
        self.calls.append((method,path,query,body))
        return 200,{'generated_test_only':True},'application/json',{}
    def shutdown(self):self.closed.set();return True


def test_demo_routes_authenticated_and_same_origin(tmp_path):
    with running(tmp_path) as (server,_):
        fixture=GeneratedDemo();server.demo_service=fixture
        assert request(server,'/api/demo/readiness')[0]==401
        cookie=login(server)
        assert request(server,'/api/demo/readiness',cookie=cookie)[0]==200
        assert fixture.calls[-1]==('GET','/api/demo/readiness',{},None)
        assert request(server,'/api/demo/jobs','POST',{'generated':True},cookie=cookie)[0]==200
        assert fixture.calls[-1]==('POST','/api/demo/jobs',{}, {'generated':True})
        assert request(server,'/api/demo/jobs','POST',{},cookie=cookie,origin=False)[0]==403
        connection=http.client.HTTPConnection('127.0.0.1',server.server_port,timeout=5)
        connection.request('GET','/api/demo/readiness',headers={'Cookie':cookie,'Origin':'https://foreign.invalid'})
        response=connection.getresponse();response.read();connection.close()
        assert response.status==403


def test_demo_get_body_is_refused_before_service(tmp_path):
    with running(tmp_path) as (server,_):
        fixture=GeneratedDemo();server.demo_service=fixture;cookie=login(server)
        assert request(server,'/api/demo/readiness',body={},cookie=cookie)[0]==400
        assert fixture.calls==[]


def test_demo_cases_dispatched_separately_from_live(tmp_path):
    with running(tmp_path) as (server,_):
        live=GeneratedDemo();cases=GeneratedDemo()
        server.demo_service=live;server.demo_cases_service=cases;cookie=login(server)
        status,_,raw=request(server,'/api/demo/cases',cookie=cookie)
        assert status==200 and json.loads(raw)['generated_test_only'] is True
        assert cases.calls[-1][1]=='/api/demo/cases' and live.calls==[]


def test_saved_case_transport_preserves_typed_refusal_status(tmp_path):
    from leaflab.studies.completed import CompletedStudiesError
    class RefusedCases:
        def handle(self,*args):raise CompletedStudiesError('Saved case not found.',404)
    with running(tmp_path) as (server,_):
        server.demo_cases_service=RefusedCases();cookie=login(server)
        status,_,raw=request(server,'/api/demo/cases/missing',cookie=cookie)
        assert status==404 and json.loads(raw)['status']=='error'


def test_shutdown_closes_owned_demo_before_server(tmp_path):
    with running(tmp_path) as (server,_):
        fixture=GeneratedDemo();server.demo_service=fixture;cookie=login(server)
        status,_,raw=request(server,'/api/shutdown','POST',{'mode':'cancel'},cookie=cookie)
        assert status==200 and json.loads(raw)['closing'] is True
        assert fixture.closed.wait(2), 'HTTP shutdown omitted owned demo cleanup'


def test_unbound_demo_metadata_readiness_imports_no_ml(tmp_path):
    with running(tmp_path) as (server,_):
        cookie=login(server)
        status,_,raw=request(server,'/api/demo/readiness',cookie=cookie)
        assert status==200
        value=json.loads(raw)
        assert value['schema']=='leaflab_demo_readiness_v1'
        assert value['default_task_id']=='tomato'
        assert [row['task_id'] for row in value['tasks']]==['tomato','flowers']


def test_current_app_composes_compact_demo_and_its_assets(tmp_path):
    with running(tmp_path) as (server,_):
        status,_,raw=request(server,'/app.mjs')
        assert status==200 and b'import {createDemoRecognition}' in raw
        assert b'const recognition=createDemoRecognition(' in raw
        current=request(server,'/')[2]
        assert b'id="root"' in current  # Current Contact entry; legacy is separate.
        html=request(server,'/legacy')[2]
        for stem in ('demo-recognition','demo-cases'):
            assert request(server,'/'+stem+'.mjs')[0]==200
        for stem in ('demo-recognition','completed-studies'):
            assert ('/'+stem+'.css').encode() in html
            assert request(server,'/'+stem+'.css')[0]==200


def test_recognition_navigation_invalidates_late_results_and_keeps_neutral_copy(tmp_path):
    with running(tmp_path) as (server,_):
        raw=request(server,'/app.mjs')[2]
        assert b"if(page!=='recognize')recognition.leave();" in raw
        assert b'Automatic regions' not in raw


def test_launcher_cleans_other_resources_when_demo_cleanup_fails(tmp_path,monkeypatch):
    import pytest
    from types import SimpleNamespace
    from leaflab.app import launcher
    events=[]
    fake=SimpleNamespace(server_port=8770,session_token='a'*40,cookie_token='b'*40,
        demo_service=SimpleNamespace(shutdown=lambda:False),
        controller=SimpleNamespace(start=lambda:events.append('start'),
            shutdown=lambda mode:events.append('controller_closed')),
        serve_forever=lambda:None,server_close=lambda:events.append('server_closed'))
    monkeypatch.setattr('leaflab.storage.Store',lambda workspace:SimpleNamespace(root=tmp_path))
    monkeypatch.setattr('leaflab.app.server.make_server',lambda *a,**k:fake)
    monkeypatch.setattr(launcher.signal,'signal',lambda *a:None)
    with pytest.raises(launcher.LaunchError):launcher.serve(tmp_path,tmp_path,0)
    assert events==['start','controller_closed','server_closed']

