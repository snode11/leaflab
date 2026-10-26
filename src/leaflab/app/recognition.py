"""Authenticated photo-only service; no ML imports or automatic backend loading."""
import base64
import hashlib
import json
import re
import threading


class RecognitionService:
    def __init__(self, predict=None, *, backend_status=None):
        # Operator-installed callable only. Never a browser-supplied model or path.
        self.predict=predict
        self.backend_status=backend_status or ('available' if predict is not None else 'offline')
        if self.backend_status not in ('available','offline','loading','inference_failed'):
            raise ValueError('Unknown backend state')
        if self.backend_status=='available' and predict is None:raise ValueError('Available backend requires predictor')
        self.lock=threading.Lock();self.jobs={};self.active=False

    def route(self, method, path, query, body):
        from .server import RequestError,fields
        if query:
            raise RequestError('No recognition query fields accepted.')
        if method=='GET' and path=='/api/recognition/readiness':
            ready=self.predict is not None and self.backend_status=='available'
            return 200,dict(ready=ready,status=self.backend_status,backend=dict(status=self.backend_status),
                reason='Photo-only analysis available.' if ready else 'Inference backend is unavailable. Saved results remain in Compare results.')
        prefix='/api/recognition/jobs/'
        if method=='GET' and path.startswith(prefix):
            with self.lock:
                job=self.jobs.get(path[len(prefix):])
                if job is None:
                    raise RequestError('Analysis not found in this server session.',404)
                return 200,self.public(job)
        if method!='POST' or path!='/api/recognition/jobs':
            raise RequestError('Not found.',404)
        fields(body,{'command_id','data_base64'},{'command_id','data_base64'})
        command=body['command_id'];encoded=body['data_base64']
        if type(command) is not str or re.fullmatch('[a-f0-9]{32}',command) is None or type(encoded) is not str:
            raise RequestError()
        if not self.predict or self.backend_status!='available':
            raise RequestError('Inference backend is unavailable. No saved prediction will be substituted.',503)
        try:
            raw=base64.b64decode(encoded,validate=True)
        except (ValueError,TypeError):
            raise RequestError('Invalid image encoding.') from None
        if not 0<len(raw)<=8*1024**2 or base64.b64encode(raw).decode()!=encoded:
            raise RequestError('Choose a JPEG, PNG or WebP up to 8 MiB.')
        digest=hashlib.sha256(raw).hexdigest()
        with self.lock:
            if command in self.jobs:
                if self.jobs[command]['sha256']!=digest:
                    raise RequestError('Analysis identifier already used for another photo.',409)
                return 202,self.public(self.jobs[command])
            if self.active:
                raise RequestError('An analysis is already running.',409)
            if len(self.jobs)>=32:
                raise RequestError('Session limit reached. Export results before restarting the server.',409)
            job=dict(id=command,status='queued',sha256=digest)
            self.jobs[command]=job;self.active=True
            thread=threading.Thread(target=self.run,args=(command,raw),daemon=True)
            thread.start()
            return 202,self.public(job)

    def public(self, job):
        return {k:v for k,v in job.items() if k!='sha256'}

    def run(self, command, raw):
        with self.lock:
            self.jobs[command]['status']='running'
        try:
            result=self.predict(raw)
            validate_result(result)
            # Round trip prevents later mutation and refuses non-JSON/NaN values.
            result=json.loads(json.dumps(result,allow_nan=False))
            with self.lock:
                self.jobs[command].update(status='completed',result=result)
        except Exception:
            with self.lock:
                self.backend_status='inference_failed'
                self.jobs[command].update(status='failed',error='Analysis failed. No result or fallback was substituted.')
        finally:
            with self.lock:
                self.active=False


def validate_result(value):
    from leaflab.recognition.geometry import checked_grid
    if value['label'] not in (None,'early_blight','late_blight','leaf_mold') or value['condition']!='region_lora':
        raise ValueError('unexpected output class or method')
    if value['method']!='leaflab_spatial_value_lora_v1' or value['uncertainty'] is not None or value['uncertainty_status']!='not_calibrated':
        raise ValueError('unsupported method or certainty claim')
    if type(value['raw']) is not str or len(value['raw'])>4096:
        raise ValueError('invalid raw answer')
    w,h=value['width'],value['height']
    if type(w) is not int or type(h) is not int or min(w,h)<=0 or w*h>20_000_000:
        raise ValueError('invalid output geometry')
    if len(value['regions'])!=2:
        raise ValueError('expected two automatic detail regions')
    for box in value['regions']:
        if len(box)!=4 or any(type(v) is not int for v in box) or not (0<=box[0]<box[2]<=w and 0<=box[1]<box[3]<=h):
            raise ValueError('invalid selected region')
    checked_grid(value['grid'])
