import base64

import pytest

from leaflab.storage import Store
from test_app_storage import image_bytes


class Controller:
    _process = _lens_process = None
    def attach_testbench(self, records): self.records = records
    def submit_testbench(self, command, request): return self.records.create(command, request)
    def cancel_testbench(self, run): return self.records.request_cancel(run)


def test_upload_run_recovery_and_closed_fields(tmp_path, monkeypatch):
    from leaflab.app.testbench import TestBenchService
    from leaflab.app import server
    monkeypatch.setattr(server, 'readiness', lambda root: {'compact': {'ready': True}, 'dino': {'ready': True}})
    service = TestBenchService(Store(tmp_path/'workspace', min_free_bytes=0), tmp_path, Controller())
    upload = dict(command_id='upload', batch_id='batch', filename='private.jpg',
                  data_base64=base64.b64encode(image_bytes()).decode())
    status, result, _ = service.handle('POST', '/api/testbench/import', {}, upload)
    assert status == 201
    assert service.handle('GET', '/api/testbench/imports/by-command/upload', {}, None)[1] == result
    request = dict(command_id='run', case_id=result['case_id'],
                   image_ids=[result['image']['image_id']], models=['compact','dino'])
    status, result, _ = service.handle('POST', '/api/testbench/runs', {}, request)
    assert status == 201 and result['run']['counts']['requested'] == 10
    assert service.handle('POST', '/api/testbench/runs', {}, request)[1] == result
    assert service.handle('GET', '/api/testbench/runs/by-command/run', {}, None)[1] == result
    with pytest.raises(ValueError):
        service.handle('POST', '/api/testbench/runs', {}, dict(request, unsafe=True))


def test_qwen_unaccepted_is_not_submitted(tmp_path):
    from leaflab.app.testbench import TestBenchService
    service = TestBenchService(Store(tmp_path/'workspace', min_free_bytes=0), tmp_path, Controller())
    with pytest.raises(ValueError):
        service.handle('POST', '/api/testbench/runs/'+'a'*32+'/qwen', {},
                       dict(command_id='q', image_id='b'*32))


def test_server_static_and_lazy_service_registration():
    from leaflab.app.server import STATIC
    assert all('/'+name in STATIC for name in ['testbench.mjs','testbench-view.mjs','testbench.css'])


def test_sample_page_keeps_later_source_items(tmp_path):
    from leaflab.app.testbench import TestBenchService
    class Collection:
        def list_items(self,**kwargs):
            items=[dict(id=str(i),provenance={'kind':'admitted_source'}) for i in range(140)]
            start=kwargs.get('offset',0);limit=kwargs.get('limit',30)
            return dict(items=items[start:start+limit],total=140)
    service=TestBenchService(Store(tmp_path/'workspace',min_free_bytes=0),tmp_path,Controller(),collection=Collection())
    page=service.handle('GET','/api/testbench/samples',{'offset':'100','limit':'20'},None)[1]
    assert page['total']==140 and len(page['items'])==20 and page['items'][0]['id']=='100'


def test_command_conflict_has_conflict_status(tmp_path):
    from leaflab.app.testbench import TestBenchService
    from leaflab.app.evidence import EvidenceError
    service=TestBenchService(Store(tmp_path/'workspace',min_free_bytes=0),tmp_path,Controller())
    body=dict(command_id='u',batch_id='b',filename='one.jpg',data_base64=base64.b64encode(image_bytes()).decode())
    service.handle('POST','/api/testbench/import',{},body)
    with pytest.raises(EvidenceError) as exc:
        service.handle('POST','/api/testbench/import',{},dict(body,filename='two.jpg'))
    assert exc.value.status==409


def test_authenticated_http_import_and_model_free_reads(tmp_path,monkeypatch):
    import json
    from test_app_server import running,request,login
    with running(tmp_path) as (server,store):
        assert request(server,'/api/testbench/capabilities')[0]==401
        cookie=login(server)
        body=dict(command_id='u',batch_id='b',filename='private.jpg',data_base64=base64.b64encode(image_bytes()).decode())
        status,_,raw=request(server,'/api/testbench/import','POST',body,cookie=cookie)
        assert status==201
        image=json.loads(raw)['image']
        assert request(server,'/api/testbench/images/'+image['image_id']+'/preview',cookie=cookie)[0]==200
        assert request(server,'/api/testbench/runs',cookie=cookie)[0]==200
        assert request(server,'/api/testbench/capabilities',cookie=cookie)[0]==200
        assert server.controller._lens_process is None


def test_worker_does_not_emit_raw_internal_failure(tmp_path,monkeypatch):
    from leaflab.app.testbench import _run_testbench
    from leaflab.testbench.records import TestBenchRecords
    from leaflab.testbench import runtime
    from test_testbench_records import request
    records=TestBenchRecords(Store(tmp_path/'workspace',min_free_bytes=0))
    saved=records.create('run',request(records))
    def failure(*args,**kwargs):raise RuntimeError('/private/raw-internal-failure')
    monkeypatch.setattr(runtime,'run_specialists',failure)
    with pytest.raises(SystemExit) as exc:
        _run_testbench(str(records.store.root),records.store.quota_bytes,0,str(tmp_path),saved['id'])
    assert exc.value.code==1
