"""Small generated static fixtures; no scientific assets or native runtime."""
import hashlib
import importlib
import json
import fnmatch
from pathlib import Path
import tomllib

import pytest


def contact():
    assert importlib.util.find_spec('leaflab.app.contact') is not None, 'CONTACT asset server not implemented'
    return importlib.import_module('leaflab.app.contact')


def test_packaged_static_patterns_include_original_png_artwork():
    project=tomllib.loads((Path(__file__).resolve().parents[3]/'pyproject.toml').read_text())
    patterns=project['tool']['setuptools']['package-data']['leaflab']
    assert any(fnmatch.fnmatchcase('web/contact/assets/walk-tomato-example.png',pattern)
               for pattern in patterns), 'The bounded original PNG assets must remain in installed packages'


def bundle(tmp_path):
    root=tmp_path/'contact';root.mkdir()
    files={'index.html':b'<h1>CONTACT</h1>', 'assets/main.js':b'"use strict";',
           'fonts/font.woff2':b'wOF2fixture'}
    types={'index.html':'text/html; charset=utf-8','assets/main.js':'text/javascript; charset=utf-8',
           'fonts/font.woff2':'font/woff2'}
    rows=[]
    for name,data in files.items():
        path=root/name;path.parent.mkdir(exist_ok=True);path.write_bytes(data)
        rows.append(dict(path=name,bytes=len(data),sha256=hashlib.sha256(data).hexdigest(),mime=types[name]))
    manifest=dict(schema='leaflab_contact_static_v1',total_bytes=sum(map(len,files.values())),assets=rows)
    (root/'static-manifest.json').write_text(json.dumps(manifest))
    return root,manifest


def test_manifest_routes_only_bounded_integrity_checked_assets(tmp_path):
    module=contact();root,_=bundle(tmp_path)
    assert module.read_asset(root,'/')==(b'<h1>CONTACT</h1>','text/html; charset=utf-8')
    assert module.read_asset(root,'/contact/fonts/font.woff2')[1]=='font/woff2'
    assert module.read_asset(root,'/contact/assets/main.js')[0]==b'"use strict";'
    for path in ['/contact/static-manifest.json','/contact/../index.html','/contact/%2e%2e/index.html','/contact/missing.js','/legacy']:
        assert module.read_asset(root,path) is None
    (root/'assets/main.js').write_bytes(b'tampered')
    with pytest.raises(module.ContactAssetError):module.read_asset(root,'/contact/assets/main.js')


@pytest.mark.parametrize('change', ['traversal','duplicate','mime','size','total','sha','symlink'])
def test_rejects_invalid_asset_manifest_and_files(tmp_path,change):
    module=contact();root,manifest=bundle(tmp_path)
    row=manifest['assets'][0]
    if change=='traversal':row['path']='../index.html'
    if change=='duplicate':manifest['assets'].append(dict(row))
    if change=='mime':row['mime']='text/javascript; charset=utf-8'
    if change=='size':row['bytes']=True
    if change=='total':manifest['total_bytes']+=1
    if change=='sha':row['sha256']='x'*64
    if change=='symlink':
        (root/'index.html').unlink();(root/'index.html').symlink_to(root/'assets/main.js')
    (root/'static-manifest.json').write_text(json.dumps(manifest))
    with pytest.raises(module.ContactAssetError):module.read_asset(root,'/')


def test_missing_build_is_distinct_from_invalid_build(tmp_path):
    module=contact()
    assert module.read_asset(tmp_path/'absent','/') is None
    root,_=bundle(tmp_path)
    (root/'static-manifest.json').write_text('{"schema":"x","schema":"y"}')
    with pytest.raises(module.ContactAssetError):module.read_asset(root,'/')


def test_original_png_artwork_is_served_without_base64_javascript_inflation(tmp_path):
    module=contact();root,manifest=bundle(tmp_path)
    raw=b'\x89PNG\r\n\x1a\ngenerated-static-fixture'
    (root/'assets/art.png').write_bytes(raw)
    manifest['assets'].append(dict(path='assets/art.png',bytes=len(raw),
        sha256=hashlib.sha256(raw).hexdigest(),mime='image/png'))
    manifest['total_bytes']+=len(raw)
    (root/'static-manifest.json').write_text(json.dumps(manifest))
    assert module.read_asset(root,'/contact/assets/art.png')==(raw,'image/png')


def test_contact_http_document_cookie_and_legacy_remain_available(tmp_path,monkeypatch):
    from test_app_server import running,request
    root,_=bundle(tmp_path)
    import leaflab.app.server as server_module
    monkeypatch.setattr(server_module,'CONTACT_ROOT',root,raising=False)
    with running(tmp_path) as (server,_):
        status,headers,data=request(server,'/')
        assert status==200 and b'CONTACT' in data
        assert 'HttpOnly' in headers['Set-Cookie'] and 'SameSite=Strict' in headers['Set-Cookie']
        assert "script-src 'self'" in headers['Content-Security-Policy']
        assert request(server,'/contact/assets/main.js')[0]==200
        assert request(server,'/legacy')[0]==200
        assert request(server,'/contact/static-manifest.json')[0]==404
        assert request(server,'/contact/assets/main.js',host='evil.example')[0]==403
        (root/'index.html').write_bytes(b'bad')
        assert request(server,'/')[0]==503


def test_contact_details_http_auth_read_only_and_unavailable(tmp_path):
    from test_app_server import running,request,login
    from leaflab.studies.contact_details import ContactDetailsError
    class Fixture:
        def handle(self,method,path,query,body):
            if method!='GET':raise ContactDetailsError('Read-only.',405)
            if query:raise ContactDetailsError('No selectors.',400)
            if getattr(self,'unavailable',False):raise ContactDetailsError()
            return 200,dict(schema='leaflab_contact_details_v1',status='complete'),'application/json',{}
    with running(tmp_path) as (server,_):
        fixture=Fixture();server.contact_details_service=fixture
        assert request(server,'/api/contact-details')[0]==401
        cookie=login(server)
        assert request(server,'/api/contact-details',cookie=cookie)[0]==200
        assert request(server,'/api/contact-details?source=other',cookie=cookie)[0]==400
        assert request(server,'/api/contact-details','POST',{},cookie=cookie)[0]==405
        fixture.unavailable=True
        status,_,body=request(server,'/api/contact-details',cookie=cookie)
        assert status==503 and json.loads(body)['status']=='unavailable'
