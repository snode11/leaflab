import base64
import importlib.util
import subprocess
import sys
from pathlib import Path
import pytest
from leaflab.app.descriptions import DescriptionsService, upload_description_readiness
from leaflab.app.evidence import EvidenceError
from test_descriptions_lifecycle import setup_controller
from test_app_storage import image_bytes


def test_closed_api_import_history_preview_and_conflicts(tmp_path):
    controller, records, image = setup_controller(tmp_path)
    # Attach the service only once; use its new instance on a fresh controller.
    from leaflab.app.evidence import EvidenceController
    service = DescriptionsService(records.store, tmp_path, EvidenceController(records.store, tmp_path))
    body = {'command_id':'api', 'data_base64':base64.b64encode(image_bytes()).decode()}
    status, value, mime = service.handle('POST','/api/descriptions/import',{},body)
    assert status == 201 and mime == 'application/json' and set(value) == {'image'}
    assert service.handle('POST','/api/descriptions/import',{},body)[0] == 200
    assert service.handle('GET','/api/descriptions/imports/by-command/api',{},None)[1] == value
    assert service.handle('GET',f"/api/descriptions/images/{value['image']['image_id']}/preview",{},None)[2] == 'image/jpeg'
    assert service.handle('GET','/api/descriptions/jobs',{},None)[1]['total'] == 0
    changed = dict(body, data_base64=base64.b64encode(image_bytes('red')).decode())
    with pytest.raises(EvidenceError) as error:
        service.handle('POST','/api/descriptions/import',{},changed)
    assert error.value.status == 409
    with pytest.raises(EvidenceError) as error:
        service.handle('GET','/api/descriptions/jobs/by-command/absent',{},None)
    assert error.value.status == 404
    for extra in ('prompt','label','model','filename','path','captioner','collection_id'):
        with pytest.raises(ValueError):
            service.handle('POST','/api/descriptions/import',{},dict(body, **{extra:'forbidden'}))
    with pytest.raises(ValueError):
        service.handle('POST','/api/descriptions/import',{},dict(body, data_base64='not base64'))
    with pytest.raises(ValueError):
        service.handle('GET','/api/descriptions/jobs',{'limit':'0'},None)


@pytest.mark.parametrize('platform,deps,assets,accept,status', [
    ('linux',True,True,'passed','unsupported_platform'),
    ('darwin',False,True,'passed','missing_dependencies'),
    ('darwin',True,False,'passed','missing_assets'),
    ('darwin',True,True,'invalid','backend_refused'),
    ('darwin',True,True,'unverified','available_unverified'),
    ('darwin',True,True,'passed','backend_accepted'),
])
def test_readiness_no_native_claim(tmp_path, monkeypatch, platform, deps, assets, accept, status):
    from leaflab.assistant import understand
    monkeypatch.setattr(sys, 'platform', platform)
    monkeypatch.setattr(importlib.util, 'find_spec', lambda name: object() if deps else None)
    snapshot = tmp_path/'snapshot'
    snapshot.mkdir()
    if assets:
        for name in (*understand.SMALL,*understand.SHARDS): (snapshot/name).touch()
    monkeypatch.setattr(understand, '_snapshot', lambda _: snapshot)
    monkeypatch.setattr(understand, '_acceptance', lambda _: accept)
    monkeypatch.setattr(understand, '_verify_snapshot', lambda *a: pytest.fail('weight hash'))
    monkeypatch.setattr(understand, '_runtime_modules', lambda: pytest.fail('native import'))
    value = upload_description_readiness(tmp_path, worker_busy=True)
    assert value['status'] == status and value['worker_busy']
    assert value['device_verified'] is False
    assert value['integration_verification'] == 'not_verified'
    assert value['can_describe'] == (status in ('available_unverified','backend_accepted'))


def test_imports_are_model_free_and_server_routes_registered():
    script = """import sys
import leaflab.app.descriptions
import leaflab.descriptions.runtime
from leaflab.app.server import STATIC, Handler
assert not {'torch','transformers'}.intersection(sys.modules)
assert all('/'+name in STATIC for name in ('descriptions.mjs','descriptions-view.mjs','descriptions.css'))
"""
    result = subprocess.run([sys.executable,'-B','-c',script], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    source = Path('src/leaflab/app/server.py').read_text()
    assert "path.startswith('/api/descriptions/')" in source


def test_authenticated_http_public_flow_with_fake_captioner(tmp_path, monkeypatch):
    import json
    from types import SimpleNamespace
    from test_app_server import running, request, login
    from test_descriptions_lifecycle import Process
    from test_descriptions_records import fake_result
    from leaflab.descriptions.runtime import execute_description_job
    monkeypatch.setattr('leaflab.app.descriptions.upload_description_readiness',
                        lambda *a, **k: {'can_describe':True})
    process = Process()
    monkeypatch.setattr('leaflab.app.evidence.multiprocessing.get_context',
                        lambda _: SimpleNamespace(Process=lambda **k: process))
    with running(tmp_path) as (server, store):
        assert request(server,'/api/descriptions/jobs')[0] == 401
        cookie = login(server)
        body = {'command_id':'u','data_base64':base64.b64encode(image_bytes()).decode()}
        assert request(server,'/api/descriptions/import','POST',body,cookie=cookie,origin=False)[0] == 403
        status, _, raw = request(server,'/api/descriptions/import','POST',body,cookie=cookie)
        assert status == 201
        image = json.loads(raw)['image']
        assert server.controller._lens_process is None
        payload = {'command_id':'j','image_id':image['image_id']}
        status, _, raw = request(server,'/api/descriptions/jobs','POST',payload,cookie=cookie)
        assert status == 201
        job = json.loads(raw)['job']; records = server.descriptions_service.records
        calls = []
        def fake(data, **kwargs):
            calls.append(data)
            return fake_result(records.snapshot(job['id']))
        execute_description_job(records, tmp_path, job['id'], captioner=fake)
        assert len(calls) == 1
        process.alive = False; process.exitcode = 0
        server.controller.tick()
        recovered = json.loads(request(server,'/api/descriptions/jobs/by-command/j',cookie=cookie)[2])
        assert recovered['job']['result']['text'] == ' A cup.\n'
        assert store.health()['reserved_bytes'] == 0
        monkeypatch.setattr('leaflab.app.descriptions.upload_description_readiness',
                            lambda *a, **k: pytest.fail('history consulted readiness'))
        assert request(server,'/api/descriptions/jobs','POST',payload,cookie=cookie)[0] == 200
        assert request(server,'/api/descriptions/jobs/'+job['id'],cookie=cookie)[0] == 200
        assert request(server,'/api/descriptions/images/'+image['image_id']+'/preview',cookie=cookie)[0] == 200
        assert len(calls) == 1
