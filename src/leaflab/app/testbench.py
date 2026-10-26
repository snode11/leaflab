"""Authenticated service for uploads and saved checks; reads never load models."""
import base64
from pathlib import Path
from urllib.parse import unquote

from .evidence import EvidenceError, _fields, _integer
from leaflab.testbench.contracts import SUITE_ID
from leaflab.testbench.records import TestBenchRecords


class TestBenchService:
    def __init__(self, store, legacy_root, controller, *, collection=None):
        self.store, self.root, self.controller = store, Path(legacy_root), controller
        self.records = TestBenchRecords(store)
        self.collection = collection
        controller.attach_testbench(self.records)
        self.selective = None

    def _collection(self):
        if self.collection is None:
            from leaflab.evidence.collection import EvidenceCollection
            self.collection = EvidenceCollection(self.root, self.store)
        return self.collection

    def handle(self, method, path, query, body):
        from leaflab.storage import StorageError
        try:
            return self._handle(method,path,query,body)
        except StorageError as exc:
            status=409 if exc.code=='conflict' else 404 if exc.code=='not_found' else 400
            raise EvidenceError('Saved test operation refused; check input identity, capacity and state.',status) from None

    def _handle(self, method, path, query, body):
        if path.startswith('/api/testbench/selective/'):
            if self.selective is None:
                from .selective import SelectiveService
                self.selective = SelectiveService(self.store,self.root,self.controller)
            return self.selective.handle(method,path,query,body)
        prefix = '/api/testbench/'
        if not path.startswith(prefix): raise EvidenceError('Not found.', 404)
        parts = [unquote(p) for p in path[len(prefix):].split('/')]
        records = self.records
        if method == 'GET' and parts == ['capabilities']:
            _fields(query, set())
            from .server import readiness
            from leaflab.testbench.qwen import classifier_readiness
            from leaflab.selective.runtime import selective_readiness
            return 200, dict(models=readiness(self.root), qwen=classifier_readiness(self.root),
                selective=selective_readiness(self.root),
                worker_busy=self.controller._process is not None or self.controller._lens_process is not None), 'application/json'
        if method == 'POST' and parts == ['import']:
            _fields(query, set()); _fields(body, {'command_id','batch_id','filename','data_base64'},
                                         {'command_id','batch_id','filename','data_base64'})
            encoded = body['data_base64']
            if type(encoded) is not str or len(encoded) > 4*((8*2**20+2)//3):
                raise ValueError('Image exceeds import limit.')
            data = base64.b64decode(encoded, validate=True)
            existing = records.get_import_by_command(body['command_id'])
            result = records.admit_upload(body['command_id'], body['batch_id'], data, body['filename'])
            return (200 if existing else 201), result, 'application/json'
        if method == 'GET' and len(parts) == 3 and parts[:2] == ['imports','by-command']:
            _fields(query, set())
            result = records.get_import_by_command(parts[2])
            if result is None: raise EvidenceError('Import not found.',404)
            return 200, result, 'application/json'
        if parts == ['samples']:
            if method == 'GET':
                _fields(query, {'offset','limit'})
                offset, limit = _integer(query.get('offset','0'),0,100000), _integer(query.get('limit','20'),1,100)
                items=[]; position=0
                while True:
                    values=self._collection().list_items(split='train',offset=position,limit=100)
                    items.extend(v for v in values['items'] if v['provenance']['kind']=='admitted_source')
                    position+=len(values['items'])
                    if not values['items'] or position>=values['total']:break
                return 200, dict(items=items[offset:offset+limit],total=len(items),offset=offset,limit=limit), 'application/json'
            if method == 'POST':
                _fields(query,set()); _fields(body,{'command_id','batch_id','item_ids'}, {'command_id','batch_id','item_ids'})
                ids=body['item_ids']
                if type(ids) is not list or not 1 <= len(ids) <= 8 or len(set(ids)) != len(ids):
                    raise ValueError('Select one to eight samples.')
                from leaflab.evidence.robustness_store import admit_source
                samples=[]
                for item_id in ids:
                    item,data=admit_source(self._collection(),item_id)
                    samples.append(dict(source_item_id=item_id,data=data,source_sha256=item['image_sha256']))
                existing=records.get_import_by_command(body['command_id'])
                result=records.admit_samples(body['command_id'],body['batch_id'],samples)
                return (200 if existing else 201),result,'application/json'
        if len(parts)==3 and parts[0]=='images' and parts[2]=='preview' and method=='GET':
            _fields(query,set())
            from leaflab.storage.images import inspect_image
            return 200,inspect_image(records.read_original(parts[1]))[3],'image/jpeg'
        if parts==['runs']:
            if method=='GET':
                _fields(query,{'offset','limit'})
                return 200,records.list_runs(_integer(query.get('offset','0'),0,100000),
                                            _integer(query.get('limit','20'),1,100)),'application/json'
            if method=='POST':
                _fields(query,set()); _fields(body,{'command_id','case_id','image_ids','models'},
                                             {'command_id','case_id','image_ids','models'})
                from leaflab.models.legacy import CHECKPOINTS
                from .server import readiness
                models=body['models']
                if models not in [['compact'],['dino'],['compact','dino']]:
                    raise ValueError('Explicit admitted model selection required.')
                existing=records.get_by_command(body['command_id'])
                if not existing and any(not readiness(self.root)[m]['ready'] for m in models):
                    raise EvidenceError('Selected local models unavailable.',503)
                title=(records.snapshot(existing['id'])['request']['title'] if existing
                       else self.store.get_case(body['case_id'])['title'])
                request=dict(schema_version=1,suite_id=SUITE_ID,kind='specialist',parent_run_id=None,
                    title=title,case_id=body['case_id'],image_ids=body['image_ids'],
                    models=[dict(model_id=m,identity={'checkpoint_sha256':CHECKPOINTS[m]}) for m in models])
                run=self.controller.submit_testbench(body['command_id'],request)
                return (200 if existing else 201),{'run':run},'application/json'
        if len(parts)==3 and parts[:2]==['runs','by-command'] and method=='GET':
            _fields(query,set()); run=records.get_by_command(parts[2])
            if run is None: raise EvidenceError('Test not found.',404)
            return 200,{'run':run},'application/json'
        if len(parts)>=2 and parts[0]=='runs':
            run_id=parts[1]
            if len(parts)==2 and method=='GET':
                _fields(query,set()); return 200,{'run':records.get(run_id)},'application/json'
            if len(parts)==2 and method=='PATCH':
                _fields(query,set()); _fields(body,{'title'},{'title'})
                return 200,{'run':records.update_title(run_id,body['title'])},'application/json'
            if len(parts)==3 and parts[2]=='cancel' and method=='POST':
                _fields(query,set()); _fields(body,set())
                return 200,{'run':self.controller.cancel_testbench(run_id)},'application/json'
            if len(parts)==3 and parts[2]=='qwen' and method=='POST':
                _fields(query,set()); _fields(body,{'command_id','image_id'},{'command_id','image_id'})
                from leaflab.testbench.qwen import classifier_readiness, MODEL_ID, MODEL_REVISION, PROFILE_ID, PROMPT_SHA256
                existing=records.get_by_command(body['command_id'])
                if not existing and not classifier_readiness(self.root)['available']:
                    raise EvidenceError('Live classifier awaits its own local acceptance.',503)
                parent=records.snapshot(run_id)['request']
                request=dict(parent,kind='qwen',parent_run_id=run_id,image_ids=[body['image_id']],models=[dict(
                    model_id='qwen',identity=dict(model_id=MODEL_ID,revision=MODEL_REVISION,
                                                profile_id=PROFILE_ID,prompt_sha256=PROMPT_SHA256))])
                run=self.controller.submit_testbench(body['command_id'],request)
                return (200 if existing else 201),{'run':run},'application/json'
            if len(parts)==3 and parts[2]=='preview' and method=='GET':
                _fields(query,{'image_id','view_id'},{'image_id','view_id'})
                run=records.get(run_id)
                step=next((s for s in run['steps'] if s['image_id']==query['image_id']
                           and s['view_id']==query['view_id'] and s['view'] is not None),None)
                if step is None: raise EvidenceError('Recorded view unavailable.',404)
                from leaflab.testbench.transforms import preview_view
                return 200,preview_view(records.read_original(query['image_id']),step['view']),'image/jpeg'
            if len(parts)==3 and parts[2]=='export' and method=='GET':
                _fields(query,{'format','include_images'})
                if query.get('include_images','0') not in ('0','1'): raise ValueError('Explicit image choice required.')
                from leaflab.testbench.exports import export_run
                from leaflab.testbench.runtime import reconstruct_view
                raw,mime=export_run(records,run_id,format=query.get('format','json'),
                    include_images=query.get('include_images','0')=='1',
                    reconstruct_view=lambda image,view:reconstruct_view(records,image,view))
                return 200,raw,mime
        raise EvidenceError('Not found.',404)


def _run_testbench(workspace, quota, min_free, legacy_root, run_id):
    from leaflab.storage import Store
    from leaflab.testbench.runtime import run_specialists, run_qwen
    failed=False
    try:
        records=TestBenchRecords(Store(Path(workspace),quota_bytes=quota,min_free_bytes=min_free))
        if records.get(run_id)['kind']=='specialist':
            run_specialists(records,run_id,read_image=records.read_original,legacy_root=Path(legacy_root))
        else:
            run_qwen(records,run_id,read_image=records.read_original,legacy_root=Path(legacy_root))
    except Exception:
        failed=True
    if failed:
        # Parent persists closed interruption only after reaping; no third-party traceback.
        raise SystemExit(1)
