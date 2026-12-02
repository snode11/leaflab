"""Generated loopback HTTP tests; no provider, model, or browser execution."""
from contextlib import contextmanager
import http.client
import json
import threading

import pytest

from leaflab.storage import Store


@contextmanager
def running(tmp_path):
    from leaflab.app.server import make_server
    store=Store(tmp_path/'workspace',min_free_bytes=0)
    server=make_server(store,tmp_path,port=0)
    thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
    try:yield server,store
    finally:server.shutdown();thread.join();server.server_close()


def request(server,path,method='GET',body=None,*,cookie=None,origin=True,host=None):
    connection=http.client.HTTPConnection('127.0.0.1',server.server_port,timeout=5)
    headers={}
    if origin:headers['Origin']=f'http://127.0.0.1:{server.server_port}'
    if host:headers['Host']=host
    if cookie:headers['Cookie']=cookie
    if body is not None:
        body=json.dumps(body);headers['Content-Type']='application/json'
    connection.request(method,path,body=body,headers=headers)
    response=connection.getresponse();data=response.read()
    result=(response.status,dict(response.getheaders()),data)
    connection.close();return result


def login(server):
    status,headers,_=request(server,'/api/session','POST',{'token':server.session_token})
    assert status==200
    assert 'HttpOnly' in headers['Set-Cookie'] and 'SameSite=Strict' in headers['Set-Cookie']
    return headers['Set-Cookie'].split(';')[0]


def test_loopback_startup_uses_literal_identity_without_dns(tmp_path, monkeypatch):
    import socket
    from leaflab.app.server import make_server

    def forbidden(*args, **kwargs):
        raise AssertionError('A literal local-only server must not wait for reverse DNS')

    monkeypatch.setattr(socket, 'getfqdn', forbidden)
    store = Store(tmp_path / 'literal-local-workspace', min_free_bytes=0)
    server = make_server(store, tmp_path, port=0)
    try:
        assert server.server_address[0] == server.server_name == '127.0.0.1'
        assert 0 < server.server_port == server.server_address[1] < 65536
    finally:
        server.server_close()


def test_auth_origin_host_static_and_closed_routes(tmp_path):
    with running(tmp_path) as (server,store):
        assert request(server,'/api/health')[0]==401
        assert request(server,'/api/session','POST',{'token':'wrong'})[0]==401
        cookie=login(server)
        assert login(server)==cookie  # An authenticated second launcher can reopen the UI.
        assert request(server,'/api/health',cookie=cookie)[0]==200
        assert request(server,'/api/health',cookie=cookie,host='evil.example')[0]==403
        assert request(server,'/api/cases','POST',{'title':'x'},cookie=cookie,origin=False)[0]==403
        assert request(server,'/api/cases','POST',{'title':'x','path':'/private'},cookie=cookie)[0]==400
        assert request(server,'/../storage/store.py')[0]==404
        assert request(server,'/')[0]==200
        assert request(server,'/api.mjs')[0]==200


def test_library_health_crud_and_persistent_backups(tmp_path,monkeypatch):
    with running(tmp_path) as (server,store):
        cookie=login(server)
        health=json.loads(request(server,'/api/health',cookie=cookie)[2])
        assert set(health['models'])=={'compact','dino'}
        assert all(not value['ready'] for value in health['models'].values())
        status,_,data=request(server,'/api/cases','POST',{'title':'Generated case'},cookie=cookie)
        assert status==201
        case=json.loads(data)
        assert request(server,'/api/cases/'+case['id'],'PATCH',{'plot':'A'},cookie=cookie)[0]==200
        assert json.loads(request(server,'/api/cases',cookie=cookie)[2])['cases'][0]['plot']=='A'
        assert request(server,'/api/cases/'+case['id']+'/export?format=json',cookie=cookie)[0]==200
        status,_,data=request(server,'/api/backup','POST',{},cookie=cookie)
        assert status==201
        backup=json.loads(data)
        listed=json.loads(request(server,'/api/backups',cookie=cookie)[2])['backups']
        assert listed[0]['id']==backup['id']
        monkeypatch.setattr('leaflab.app.server.read_bytes',lambda *a,**k:pytest.fail('archive download must stream'),raising=False)
        assert request(server,'/api/backups/'+backup['id'],cookie=cookie)[0]==200
        status,_,data=request(server,'/api/restore','POST',{'backup_id':backup['id']},cookie=cookie)
        assert status==201 and json.loads(data)['workspace']!=str(store.root)


def test_http_import_loads_no_heavy_runtime():
    import subprocess,sys,os
    code="import sys; import leaflab.app.server; assert not {'torch','PIL','transformers','experiments'} & set(sys.modules)"
    subprocess.run([sys.executable,'-B','-c',code],check=True,env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1'))


def test_decorative_hero_is_served_as_jpeg(tmp_path):
    with running(tmp_path) as (server,store):
        status,headers,data=request(server,'/hero-leaf.jpg')
        assert status==200
        assert headers['Content-Type']=='image/jpeg'
        assert data.startswith(b'\xff\xd8\xff') and len(data)<512*1024
        assert headers['X-Content-Type-Options']=='nosniff'


def test_saved_image_jobs_and_raw_backup_import(tmp_path):
    from io import BytesIO
    import base64
    from PIL import Image
    with running(tmp_path) as (server,store):
        cookie=login(server)
        case=store.create_case('Generated')
        stream=BytesIO();Image.new('RGB',(12,12),(12,40,80)).save(stream,format='JPEG')
        status,_,data=request(server,f"/api/cases/{case['id']}/images",'POST',
            {'data_base64':base64.b64encode(stream.getvalue()).decode(),'retain_original':True},cookie=cookie)
        assert status==201
        image=json.loads(data)
        assert request(server,f"/api/images/{image['id']}/preview",cookie=cookie)[0]==200
        server.controller._factory=object()  # No tick/model invocation; trusted Python injection only.
        status,_,data=request(server,'/api/jobs','POST',dict(command_id='generated',
            case_id=case['id'],image_ids=[image['id']],models=['compact']),cookie=cookie)
        assert status==201
        job=json.loads(data)
        assert request(server,f"/api/jobs/{job['id']}/cancel",'POST',{},cookie=cookie)[0]==200
        archive=store.backup().read_bytes()
        connection=http.client.HTTPConnection('127.0.0.1',server.server_port,timeout=5)
        connection.request('POST','/api/backups/import',body=archive,headers={
            'Content-Type':'application/octet-stream','Cookie':cookie,
            'Origin':f'http://127.0.0.1:{server.server_port}'})
        response=connection.getresponse();result=json.loads(response.read());connection.close()
        assert response.status==201 and result['verification']['verified']
        assert json.loads(request(server,'/api/backups',cookie=cookie)[2])['backups'][0]['id']==result['id']


def test_duplicate_framing_and_cross_origin_are_rejected(tmp_path):
    with running(tmp_path) as (server,store):
        cookie=login(server)
        connection=http.client.HTTPConnection('127.0.0.1',server.server_port,timeout=5)
        connection.putrequest('POST','/api/cases')
        connection.putheader('Origin',f'http://127.0.0.1:{server.server_port}')
        connection.putheader('Cookie',cookie);connection.putheader('Content-Type','application/json')
        connection.putheader('Content-Length','2');connection.putheader('Content-Length','2')
        connection.endheaders(b'{}')
        response=connection.getresponse();response.read();connection.close()
        assert response.status==400 and not store.list_cases()


def test_backup_history_without_archive_is_not_offered(tmp_path):
    with running(tmp_path) as (server,store):
        cookie=login(server)
        # Fresh restore deliberately preserves audit rows, not old export ZIPs.
        with server.controller.jobs.db() as c:
            c.execute('INSERT INTO app_backups VALUES (?,?,?,?)',('a'*32,'backup-old.zip','b'*64,'2026-09-29'))
        assert json.loads(request(server,'/api/backups',cookie=cookie)[2])['backups']==[]
        with store.connect() as c:assert c.execute('SELECT COUNT(*) FROM app_backups').fetchone()[0]==1
