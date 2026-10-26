"""Closed model-free routes for saved supported-leaf checks."""
from pathlib import Path
from urllib.parse import unquote
from leaflab.storage import StorageError
from leaflab.selective.records import SelectiveRecords
from leaflab.selective.runtime import selective_readiness
from .evidence import EvidenceError,_fields,_integer


class SelectiveService:
    def __init__(self,store,legacy_root,controller):
        self.root=Path(legacy_root);self.controller=controller
        self.records=SelectiveRecords(store)
        controller.attach_selective(self.records)

    def handle(self,method,path,query,body):
        try:return self._handle(method,path,query,body)
        except StorageError as exc:
            status=409 if exc.code in ('conflict','active_job') else 404 if exc.code=='not_found' else 400
        raise EvidenceError('Saved check refused; check input identity, capacity and state.',status)

    def _handle(self,method,path,query,body):
        prefix='/api/testbench/selective/'
        if not path.startswith(prefix):raise EvidenceError('Not found.',404)
        parts=[unquote(p) for p in path[len(prefix):].split('/')];r=self.records
        if method=='GET' and parts==['readiness']:
            _fields(query,set())
            with self.controller._lock:
                busy=self.controller._process is not None or self.controller._lens_process is not None
            return 200,dict(readiness=dict(selective_readiness(self.root),worker_busy=busy)),'application/json'
        if parts==['jobs']:
            if method=='GET':
                _fields(query,{'offset','limit'})
                return 200,r.list_jobs(_integer(query.get('offset','0'),0,100000),
                    _integer(query.get('limit','20'),1,100)),'application/json'
            if method=='POST':
                _fields(query,set());_fields(body,{'command_id','image_id'},{'command_id','image_id'})
                prior=r.get_by_command(body['command_id'])
                return (200 if prior else 201),dict(job=self.controller.submit_selective(
                    body['command_id'],body['image_id'])),'application/json'
        if method=='GET' and len(parts)==3 and parts[:2]==['jobs','by-command']:
            _fields(query,set());job=r.get_by_command(parts[2])
            if job is None:raise EvidenceError('Check not found.',404)
            return 200,dict(job=job),'application/json'
        if len(parts)>=2 and parts[0]=='jobs':
            if method=='GET' and len(parts)==2:
                _fields(query,set());return 200,dict(job=r.get(parts[1])),'application/json'
            if method=='POST' and len(parts)==3 and parts[2]=='cancel':
                _fields(query,set());_fields(body,set())
                return 200,dict(job=self.controller.cancel_selective(parts[1])),'application/json'
            if method=='GET' and len(parts)==3 and parts[2]=='export':
                _fields(query,{'format'});fmt=query.get('format','json')
                return 200,r.export(parts[1],fmt),'text/html; charset=utf-8' if fmt=='html' else 'application/json'
        raise EvidenceError('Not found.',404)
