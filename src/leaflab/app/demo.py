"""Bounded serial Compact requests. Only an owned child may import/load ML.

Python-callable overrides are operator composition seams, never HTTP/environment
configuration. They let generated process tests run without real scientific data.
"""
import base64
import copy
import hashlib
import json
import math
import multiprocessing
from pathlib import Path
import re
import threading
import time

TASKS=('tomato','flowers')
MAX_IMAGE_BYTES=8*1024**2
MAX_RESULT_BYTES=8*1024**2
MAX_JOBS=16
ERROR='Analysis failed or was cancelled. No saved result or fallback was substituted.'


def _child_predict(connection,root,task,raw,identifier,predictor,experiment=False,region=None,flower_guide=False):
    try:
        if flower_guide:
            if predictor is None:
                from leaflab.demo.flower_guide import predict_flower_guide
                predictor=predict_flower_guide
            result=predictor(Path(root),raw,identifier)
        elif experiment:
            from leaflab.demo.runtime import predict_tomato_experiment
            result=predict_tomato_experiment(Path(root),raw,identifier,region,predictor=predictor)
        else:
            if predictor is None:
                from leaflab.demo.runtime import predict_demo
                predictor=predict_demo
            result=predictor(Path(root),task,raw,identifier)
        encoded=json.dumps(result,allow_nan=False,separators=(',',':')).encode()
        if len(encoded)>MAX_RESULT_BYTES:
            raise ValueError('Bounded result required')
        connection.send_bytes(encoded)
    except BaseException:
        try:connection.send_bytes(b'{"worker_failed":true}')
        except (OSError,EOFError):pass
    finally:
        connection.close()


def _strict_json(raw):
    def pairs(items):
        value={}
        for key,item in items:
            if key in value:raise ValueError('Duplicate result field')
            value[key]=item
        return value
    def invalid(token):raise ValueError('Nonfinite result')
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=invalid)


class DemoRecognitionService:
    def __init__(self,root,*,predictor=None,readiness_provider=None,validator=None,
                 worker_timeout=120,flower_guide_predictor=None,flower_guide_readiness_provider=None,max_jobs=16):
        if type(worker_timeout) not in (int,float) or not math.isfinite(worker_timeout) or not 0<worker_timeout<=120:
            raise ValueError('Bounded inference timeout required')
        if max_jobs is not None and (type(max_jobs) is not int or not 1<=max_jobs<=64):
            raise ValueError('Operator max_jobs must be None or an integer from1 to64')
        self._max_jobs=max_jobs
        self.root=Path(root).resolve()
        self._predictor=predictor
        self._readiness_provider=readiness_provider
        self._validator=validator
        self._flower_guide_predictor=flower_guide_predictor
        self._flower_guide_readiness_provider=flower_guide_readiness_provider
        self._worker_timeout=worker_timeout
        self.jobs={}
        self._lock=threading.RLock()
        self._cancel=threading.Event()
        self._process=None
        self._thread=None
        self._active=False
        self._closing=False

    def readiness(self):
        provider=self._readiness_provider
        if provider is None:
            try:
                from leaflab.demo.runtime import demo_readiness
                provider=demo_readiness
            except ImportError:
                return dict(schema='leaflab_demo_readiness_v1',default_task_id='tomato',
                    tasks=[dict(task_id=t,display_name=t,ready=False,status='unavailable',
                                reason='Demo runtime is unavailable. Saved studies remain usable.',
                                model_id=t,class_count=n) for t,n in (('tomato',3),('flowers',102))])
        value=provider(self.root)
        if (type(value) is not dict or value.get('schema')!='leaflab_demo_readiness_v1'
                or value.get('default_task_id')!='tomato' or type(value.get('tasks')) is not list
                or [t.get('task_id') for t in value['tasks']]!=list(TASKS)
                or any(type(t.get('ready')) is not bool for t in value['tasks'])):
            raise ValueError('Invalid operator runtime metadata')
        return copy.deepcopy(value)

    def flower_guide_readiness(self):
        from leaflab.demo import assets
        provider=self._flower_guide_readiness_provider
        if provider is None:
            from leaflab.demo.flower_guide import flower_guide_readiness
            provider=flower_guide_readiness
        value=provider(self.root)
        if (type(value) is not dict or set(value)!={'schema','ready','reason','models'}
                or value['schema']!='leaflab_flower_guide_readiness_v1' or type(value['ready']) is not bool
                or type(value['reason']) is not str or not 0<len(value['reason'])<=300
                or value['models']!={arm:assets.model_identity('flowers',flower_arm=arm) for arm in ('A','B')}):
            raise ValueError('Invalid operator Flowers metadata')
        return copy.deepcopy(value)

    @staticmethod
    def _public(job):
        private={'input_sha256','_experiment','_region','_flower_guide'}
        return copy.deepcopy({key:value for key,value in job.items() if key not in private})

    def handle(self,method,path,query,body):
        from .server import RequestError,fields
        if type(query) is not dict or query:
            raise RequestError('No demo query fields accepted.')
        if method=='GET':
            if body is not None:raise RequestError('Demo GET has no body.')
            if path=='/api/demo/readiness':return 200,self.readiness(),'application/json',{}
            if path=='/api/demo/flower-guides/readiness':return 200,self.flower_guide_readiness(),'application/json',{}
            for prefix,experiment,flower_guide in (('/api/demo/jobs/',False,False),
                    ('/api/demo/tomato-experiments/',True,False),('/api/demo/flower-guides/',False,True)):
                if path.startswith(prefix) and re.fullmatch('[a-f0-9]{32}',path[len(prefix):]):
                    with self._lock:
                        job=self.jobs.get(path[len(prefix):])
                        if (job is not None and job.get('_experiment',False)==experiment
                                and job.get('_flower_guide',False)==flower_guide):
                            return 200,self._public(job),'application/json',{}
            raise RequestError('Demo analysis not found.',404)
        if method!='POST' or path not in ('/api/demo/jobs','/api/demo/tomato-experiments','/api/demo/flower-guides'):
            raise RequestError('Demo route not found.',404 if method=='POST' else 405)
        experiment=path=='/api/demo/tomato-experiments'
        flower_guide=path=='/api/demo/flower-guides'
        keys=({'command_id','data_base64'} if flower_guide else
              {'command_id','data_base64','region'} if experiment else {'command_id','task_id','data_base64'})
        fields(body,keys,keys)
        task='flowers' if flower_guide else 'tomato' if experiment else body['task_id']
        identifier,encoded=body['command_id'],body['data_base64']
        region=body['region'] if experiment else None
        if region is not None:
            if (type(region) is not list or len(region)!=4 or any(type(x) is not int for x in region)
                    or min(region)<0 or max(region)>20_000_000
                    or region[2]-region[0]<32 or region[3]-region[1]<32):
                raise RequestError('Use integer oriented pixel bounds with width and height at least32.')
            region=list(region)
        if (type(identifier) is not str or re.fullmatch('[a-f0-9]{32}',identifier) is None
                or type(task) is not str or task not in TASKS or type(encoded) is not str
                or not 0<len(encoded)<=4*((MAX_IMAGE_BYTES+2)//3)):
            raise RequestError('Choose a supported task and an image up to8MiB.')
        try:raw=base64.b64decode(encoded,validate=True)
        except (ValueError,TypeError):raise RequestError('Invalid image encoding.') from None
        if not 0<len(raw)<=MAX_IMAGE_BYTES or base64.b64encode(raw).decode()!=encoded:
            raise RequestError('Choose a supported image up to8MiB.')
        digest=hashlib.sha256(raw).hexdigest()
        with self._lock:
            if self._closing:raise RequestError('Demo service is closing.',503)
            if identifier in self.jobs:
                job=self.jobs[identifier]
                if (job['task_id']!=task or job['input_sha256']!=digest
                        or job.get('_experiment',False)!=experiment or job.get('_region')!=region
                        or job.get('_flower_guide',False)!=flower_guide):
                    raise RequestError('Analysis identifier is already bound to another task/photo.',409)
                return 202,self._public(job),'application/json',{}
            if self._active:raise RequestError('One Compact request is already running.',409)
            if self._max_jobs is not None and len(self.jobs)>=self._max_jobs:
                raise RequestError('Demo session limit reached. Export results before reopening.',409)
            task_status=(self.flower_guide_readiness() if flower_guide else
                         next(t for t in self.readiness()['tasks'] if t['task_id']==task))
            if task_status['ready'] is not True:
                raise RequestError('This inference task is unavailable. No saved prediction will be substituted.',503)
            job=dict(id=identifier,task_id=task,status='queued',input_sha256=digest)
            if experiment:job.update(_experiment=True,_region=region)
            if flower_guide:job['_flower_guide']=True
            self.jobs[identifier]=job
            self._active=True
            self._thread=threading.Thread(target=self._run,args=(identifier,task,raw,experiment,region,flower_guide),
                                          name='leaflab-demo-request',daemon=True)
            self._thread.start()
            return 202,self._public(job),'application/json',{}

    def _run(self,identifier,task,raw,experiment=False,region=None,flower_guide=False):
        process=None
        receiver=sender=None
        started=False
        result=None
        success=False
        begun=time.monotonic()
        try:
            context=multiprocessing.get_context('spawn')
            receiver,sender=context.Pipe(duplex=False)
            predictor=self._flower_guide_predictor if flower_guide else self._predictor
            process=context.Process(target=_child_predict,
                args=(sender,str(self.root),task,raw,identifier,predictor,experiment,region,flower_guide),daemon=True)
            with self._lock:
                self.jobs[identifier]['status']='running'
                self._process=process
                if self._cancel.is_set():raise RuntimeError('Cancelled before launch')
                process.start();started=True
            sender.close();sender=None
            while not self._cancel.is_set() and time.monotonic()-begun<self._worker_timeout:
                if receiver.poll(.05):
                    result=_strict_json(receiver.recv_bytes(MAX_RESULT_BYTES))
                    break
                if not process.is_alive():break
            if self._cancel.is_set() or result is None or type(result) is not dict:
                raise ValueError('Worker unavailable or cancelled')
            process.join(timeout=2)
            if process.is_alive() or process.exitcode!=0:
                raise ValueError('Worker did not close cleanly')
            if flower_guide:
                from leaflab.demo.flower_guide import validate_flower_guide
                validate_flower_guide(result,identifier,hashlib.sha256(raw).hexdigest())
            elif experiment:
                from leaflab.demo.runtime import validate_tomato_experiment
                validate_tomato_experiment(result,identifier,hashlib.sha256(raw).hexdigest(),region)
            else:
                validator=self._validator
                if validator is None:
                    from leaflab.demo.runtime import validate_demo_result
                    validator=validate_demo_result
                validator(result,task,identifier,hashlib.sha256(raw).hexdigest())
            # Serialize the same returned values without accepting NaN/custom objects.
            result=_strict_json(json.dumps(result,allow_nan=False,separators=(',',':')))
            success=True
        except BaseException:
            success=False
        finally:
            if sender is not None:sender.close()
            if receiver is not None:receiver.close()
            closed=process is None
            if process is not None:
                try:
                    if started:
                        process.join(timeout=.1)
                        if process.is_alive():process.terminate();process.join(timeout=1)
                        if process.is_alive():process.kill();process.join(timeout=1)
                        closed=not process.is_alive()
                    else:closed=True
                    if closed:process.close()
                    else:success=False
                except (OSError,ValueError,AssertionError):success=False
            with self._lock:
                job=self.jobs[identifier]
                if success and not self._cancel.is_set():
                    job.update(status='completed',result=result,wall_seconds=time.monotonic()-begun)
                else:
                    job.pop('result',None)
                    job.update(status='failed',error=ERROR,wall_seconds=time.monotonic()-begun)
                # Never discard an unreaped owned handle or admit another job.
                self._process=None if closed else process
                self._active=not closed
                if not closed:self._closing=True

    def shutdown(self):
        with self._lock:
            self._closing=True
            self._cancel.set()
            thread=self._thread
        if thread is not None:thread.join(timeout=6)
        with self._lock:
            return (thread is None or not thread.is_alive()) and self._process is None
