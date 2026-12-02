"""Generated GET/auth/download tests; no personal workspace or ML runtime."""
import json
import os
from pathlib import Path
import socket
import subprocess
import sys

import pytest

from leaflab.app.evidence import EvidenceError
from research_fixtures import write_research_fixture, path_for
from test_app_server import running, request, login


def test_get_only_service_finite_documents_and_no_sockets(tmp_path, monkeypatch):
    from leaflab.app.research import ResearchService
    write_research_fixture(tmp_path)
    monkeypatch.setattr(socket,'socket',lambda *a,**k:pytest.fail('Research opened socket'))
    service=ResearchService(tmp_path)
    status,value,mime,headers=service.handle('GET','/api/research/snapshot',{},None)
    assert status==200 and mime=='application/json' and headers=={}
    assert len(value['comparison']['data']['datasets'][0]['rows'])==15
    for document,extension in [('core-narrative','md'),('second-opinion-narrative','md'),('second-opinion-all-arms','csv')]:
        status,data,mime,headers=service.handle('GET','/api/research/documents/'+document,{},None)
        assert status==200 and data==path_for(tmp_path,document).read_bytes()
        assert mime==('text/csv; charset=utf-8' if extension=='csv' else 'text/plain; charset=utf-8')
        assert headers['Content-Disposition'].endswith('.'+extension+'"')
    for method in ('POST','PATCH','DELETE'):
        with pytest.raises(EvidenceError) as e: service.handle(method,'/api/research/snapshot',{}, {})
        assert e.value.status==405
    for query,body in [({'path':'/private/SECRET'},None),({},{}),({'format':'json'},None)]:
        with pytest.raises(EvidenceError) as e: service.handle('GET','/api/research/snapshot',query,body)
        assert e.value.status==400 and 'SECRET' not in str(e.value)


@pytest.mark.parametrize('document',['../core','%2e%2e','%2f','/private/a','core-narrative/raw','core',''])
def test_unknown_document_never_reads(tmp_path, monkeypatch, document):
    from leaflab.app.research import ResearchService
    monkeypatch.setattr('leaflab.app.research.read_research_document',lambda *a:pytest.fail('Unknown ID read'))
    with pytest.raises(EvidenceError) as e:
        ResearchService(tmp_path).handle('GET','/api/research/documents/'+document,{},None)
    assert e.value.status==404


def test_document_failures_sanitized_without_context(tmp_path, monkeypatch):
    from leaflab.app.research import ResearchService
    service=ResearchService(tmp_path)
    path='/api/research/documents/core-narrative'
    def fail(*args): raise OSError('/private/SECRET')
    monkeypatch.setattr('leaflab.app.research.read_research_document',fail)
    with pytest.raises(EvidenceError) as e: service.handle('GET',path,{},None)
    assert e.value.status==409 and 'SECRET' not in str(e.value)
    assert e.value.__context__ is None and e.value.__cause__ is None


def test_authenticated_research_gets_preserve_sql_and_files(tmp_path, monkeypatch):
    write_research_fixture(tmp_path)
    before={str(p.relative_to(tmp_path)):p.read_bytes() for p in tmp_path.rglob('*') if p.is_file()}
    with running(tmp_path) as (server,store):
        assert request(server,'/api/research/snapshot')[0]==401
        cookie=login(server)
        with store.connect() as conn: sql_before='\n'.join(conn.iterdump())
        for name in ('create_case','update_case','import_image','add_observation','backup'):
            monkeypatch.setattr(store,name,lambda *a,**k:pytest.fail('Research Store mutation'))
        monkeypatch.setattr(server.controller.jobs,'enqueue',lambda *a,**k:pytest.fail('Research job'))
        original_connect=socket.socket.connect
        def local_only(sock,address):
            assert address[0]=='127.0.0.1' and address[1]==server.server_port
            return original_connect(sock,address)
        monkeypatch.setattr(socket.socket,'connect',local_only)
        status,headers,raw=request(server,'/api/research/snapshot',cookie=cookie)
        assert status==200 and json.loads(raw)['comparison']['status']=='available'
        assert headers['Cache-Control']=='no-store' and headers['X-Content-Type-Options']=='nosniff'
        assert request(server,'/api/research/snapshot',cookie=cookie,host='evil.example')[0]==403
        for method in ('POST','PATCH'):
            assert request(server,'/api/research/snapshot',method,{},cookie=cookie)[0]==405
        assert request(server,'/api/research/snapshot?path=x',cookie=cookie)[0]==400
        assert request(server,'/api/research/snapshot','GET',{},cookie=cookie)[0]==400
        for document in ('core-narrative','second-opinion-narrative','second-opinion-all-arms'):
            status,headers,raw=request(server,'/api/research/documents/'+document,cookie=cookie)
            assert status==200 and headers['Content-Disposition'].startswith('attachment; filename="')
            assert raw==path_for(tmp_path,document).read_bytes()
        assert request(server,'/api/research/documents/../../private',cookie=cookie)[0]==404
        with store.connect() as conn: assert '\n'.join(conn.iterdump())==sql_before
        assert server.controller._process is None and server.controller._lens_process is None
    assert all((tmp_path/p).read_bytes()==data for p,data in before.items())


def test_missing_document_does_not_hide_snapshot(tmp_path):
    from leaflab.app.research import ResearchService
    write_research_fixture(tmp_path); path_for(tmp_path,'second-opinion-all-arms').unlink()
    service=ResearchService(tmp_path)
    with pytest.raises(EvidenceError) as e:
        service.handle('GET','/api/research/documents/second-opinion-all-arms',{},None)
    assert e.value.status==404
    assert service.handle('GET','/api/research/snapshot',{},None)[1]['comparison']['status']=='available'


def test_lazy_imports_and_fixed_static_routes():
    script="""import sys
import leaflab.research.snapshot
import leaflab.app.research
from leaflab.app.server import STATIC
assert not any(n.split('.')[0] in {'torch','transformers','PIL','experiments','httpx','openai'} for n in sys.modules)
for name in ('research.mjs','research-view.mjs','research.css'):
    assert STATIC['/'+name]==name
"""
    result=subprocess.run([sys.executable,'-B','-c',script],capture_output=True,text=True)
    assert result.returncode==0,result.stderr
