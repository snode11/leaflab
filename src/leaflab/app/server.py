"""Authenticated loopback-only application API; no ML imports or user paths."""
import base64
import hashlib
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import importlib.util
import json
import os
from pathlib import Path
import secrets
import threading
from urllib.parse import parse_qs, urlsplit
import uuid

from leaflab.storage import StorageError
from leaflab.storage.files import regular, identity
from .jobs import JobError, identifier, now
from .evidence import EvidenceController, EvidenceError

MAX_JSON=12*1024**2
STATIC={'/':'index.html','/index.html':'index.html','/app.mjs':'app.mjs',
        '/research.mjs':'research.mjs','/research-view.mjs':'research-view.mjs',
        '/research.css':'research.css',
        '/descriptions.mjs':'descriptions.mjs','/descriptions-view.mjs':'descriptions-view.mjs',
        '/descriptions.css':'descriptions.css',
        '/testbench.mjs':'testbench.mjs','/testbench-view.mjs':'testbench-view.mjs','/testbench.css':'testbench.css',
        '/inspector.mjs':'inspector.mjs','/inspector-view.mjs':'inspector-view.mjs','/inspector.css':'inspector.css',
        '/curation.mjs':'curation.mjs','/curation-view.mjs':'curation-view.mjs','/curation.css':'curation.css',
        '/assistant.mjs':'assistant.mjs','/assistant-view.mjs':'assistant-view.mjs','/assistant.css':'assistant.css',
        '/api.mjs':'api.mjs','/view.mjs':'view.mjs','/styles.css':'styles.css',
        '/evidence.mjs':'evidence.mjs','/evidence-view.mjs':'evidence-view.mjs',
        '/evidence.css':'evidence.css','/workbench.mjs':'workbench.mjs',
        '/workbench-view.mjs':'workbench-view.mjs','/workbench.css':'workbench.css'}


class RequestError(ValueError):
    def __init__(self,message='Invalid application request.',status=400):
        super().__init__(message);self.status=status


def fields(value,allowed,required=()):
    if type(value) is not dict or not set(value)<=set(allowed) or not set(required)<=set(value):
        raise RequestError()
    return value


def readiness(root):
    """Presence only. A worker verifies bytes and loads models on first use."""
    dependencies=all(importlib.util.find_spec(name) is not None for name in ('torch','PIL','numpy'))
    paths={
        'compact':('outputs/leaf_reference/deployment_20260924/model/selected.pt',
                   'outputs/leaf_reference/deployment_20260924/model/receipt.json'),
        'dino':('outputs/leaf_refinement/assets/dinov2_vits14/admission.json',
                'outputs/leaf_adaptation/followup_laptop_b_20260926/final-20260926-B'),
    }
    result={}
    for model,assets in paths.items():
        ready=dependencies and (root/'experiments/leaf_inference/backends.py').is_file() and all((root/p).exists() for p in assets)
        result[model]=dict(ready=ready,status='available_unverified' if ready else 'unavailable',
                          reason='Verified when analysis starts.' if ready else 'Required local runtime or assets unavailable.')
    return result


def make_server(store,legacy_root,*,port=0,controller=None,session_token=None,cookie_token=None):
    server=ThreadingHTTPServer(('127.0.0.1',port),Handler)
    server.daemon_threads=True
    server.store=store;server.legacy_root=Path(legacy_root)
    server.controller=controller or EvidenceController(store,legacy_root)
    server.session_token=session_token or secrets.token_urlsafe(32)
    server.cookie_token=cookie_token or secrets.token_urlsafe(32)
    server.evidence_service=None
    server.workbench_service=None
    server.assistant_service=None
    server.curation_service=None
    server.inspector_service=None
    server.testbench_service=None
    server.descriptions_service=None
    server.research_service=None
    return server


class Handler(BaseHTTPRequestHandler):
    server_version='LeafLab'
    def log_message(self,*args):pass  # Never log URL fragments, cookies or bodies.

    def setup(self):
        super().setup();self.connection.settimeout(15)

    def send(self,status,data,content_type='application/json',extra=None):
        if type(data) is not bytes:data=json.dumps(data,allow_nan=False,separators=(',',':')).encode()
        self.send_response(status)
        for name,value in {'Content-Type':content_type,'Content-Length':str(len(data)),
                           'Cache-Control':'no-store','X-Content-Type-Options':'nosniff',
                           'Content-Security-Policy':"default-src 'self'; img-src 'self' data:; object-src 'none'; frame-ancestors 'none'",
                           **(extra or {})}.items():self.send_header(name,value)
        self.end_headers();self.wfile.write(data)

    def send_archive(self,path,digest):
        before=regular(path)
        if before.st_size>self.server.store.quota_bytes:raise RequestError('Backup exceeds the local limit.')
        fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
        with os.fdopen(fd,'rb') as stream:
            if identity(before)!=identity(os.fstat(stream.fileno())):raise RequestError('Backup changed.')
            checked=hashlib.sha256()
            for block in iter(lambda:stream.read(65536),b''):checked.update(block)
            if checked.hexdigest()!=digest or identity(before)!=identity(os.fstat(stream.fileno())):
                raise RequestError('Backup identity changed.')
            stream.seek(0)
            self.send_response(200)
            self.send_header('Content-Type','application/zip')
            self.send_header('Content-Length',str(before.st_size))
            self.send_header('Content-Disposition','attachment; filename="leaflab-backup.zip"')
            self.send_header('Cache-Control','no-store')
            self.send_header('X-Content-Type-Options','nosniff')
            self.end_headers()
            remaining=before.st_size
            while remaining:
                block=stream.read(min(65536,remaining))
                if not block:break
                self.wfile.write(block);remaining-=len(block)

    def boundary(self,write):
        expected=f'127.0.0.1:{self.server.server_port}'
        if self.headers.get_all('Host')!=[expected]:raise RequestError('Local host required.',403)
        if write and self.headers.get_all('Origin')!=['http://'+expected]:
            raise RequestError('Same-origin request required.',403)
        if self.headers.get('Transfer-Encoding') is not None:raise RequestError()

    def authenticated(self):
        values=self.headers.get_all('Cookie') or []
        if len(values)!=1:raise RequestError('Open the LeafLab launcher to sign in.',401)
        cookie=SimpleCookie()
        try:cookie.load(values[0])
        except Exception:raise RequestError('Invalid session.',401) from None
        value=cookie.get(f'leaflab_session_{self.server.server_port}')
        if value is None or not secrets.compare_digest(value.value,self.server.cookie_token):
            raise RequestError('Open the LeafLab launcher to sign in.',401)

    def length(self,limit):
        values=self.headers.get_all('Content-Length') or []
        if len(values)!=1 or not values[0].isascii() or not values[0].isdigit():raise RequestError()
        size=int(values[0])
        if not 0<size<=limit:raise RequestError('Request exceeds the local size limit.',413)
        return size

    def body(self):
        if self.headers.get_all('Content-Type')!=['application/json']:raise RequestError()
        size=self.length(MAX_JSON);raw=self.rfile.read(size)
        if len(raw)!=size:raise RequestError('Incomplete request.')
        def pairs(rows):
            value={}
            for key,item in rows:
                if key in value:raise RequestError()
                value[key]=item
            return value
        return json.loads(raw,object_pairs_hook=pairs,parse_constant=lambda _:(_ for _ in ()).throw(RequestError()))

    def backup_path(self,backup_id):
        identifier(backup_id)
        with self.server.controller.jobs.db() as c:
            row=c.execute('SELECT * FROM app_backups WHERE id=?',(backup_id,)).fetchone()
        if row is None:raise RequestError('Backup not found.',404)
        if Path(row['filename']).name!=row['filename']:raise RequestError('Invalid backup identity.')
        return self.server.store.root/'exports'/row['filename'],dict(row)

    def do_GET(self):self.dispatch(False)
    def do_POST(self):self.dispatch(True)
    def do_PATCH(self):self.dispatch(True)

    def dispatch(self,write):
        try:
            self.boundary(write)
            parsed=urlsplit(self.path)
            if parsed.scheme or parsed.netloc or parsed.fragment:raise RequestError()
            path=parsed.path
            if not write and path in STATIC:
                name=STATIC[path]
                data=(Path(__file__).parent.parent/'web'/name).read_bytes()
                mime='text/html; charset=utf-8' if name.endswith('.html') else 'text/css; charset=utf-8' if name.endswith('.css') else 'text/javascript; charset=utf-8'
                self.send(200,data,mime);return
            if not path.startswith('/api/'):raise RequestError('Not found.',404)
            if path=='/api/session' and self.command=='POST':
                body=fields(self.body(),{'token'},{'token'})
                if type(body['token']) is not str or not secrets.compare_digest(body['token'],self.server.session_token):
                    raise RequestError('Invalid launcher session.',401)
                self.send(200,{'authenticated':True},extra={'Set-Cookie':
                    f'leaflab_session_{self.server.server_port}={self.server.cookie_token}; Path=/; HttpOnly; SameSite=Strict'})
                return
            self.authenticated()
            if self.command=='POST' and path=='/api/backups/import':
                if self.headers.get_all('Content-Type')!=['application/octet-stream']:raise RequestError()
                from .backup_import import import_backup
                length=self.length(self.server.store.quota_bytes)
                self.send(201,import_backup(self.server.store,self.rfile,length));return
            body=self.body() if write else None
            query=parse_qs(parsed.query,keep_blank_values=True)
            if any(len(v)!=1 for v in query.values()):raise RequestError()
            self.route(path,{k:v[0] for k,v in query.items()},body)
        except RequestError as exc:self.send(exc.status,{'error':str(exc)})
        except EvidenceError as exc:self.send(exc.status,{'error':str(exc)})
        except (JobError,StorageError):self.send(400,{'error':'Local operation refused. Check saved inputs, available capacity, and job state.'})
        except (ValueError,TypeError,KeyError,UnicodeError):self.send(400,{'error':'Invalid application request.'})
        except (OSError,RuntimeError):self.send(503,{'error':'Local operation unavailable. Saved results are retained.'})

    def route(self,path,query,body):
        store=self.server.store;jobs=self.server.controller.jobs;method=self.command
        if path.startswith('/api/research/'):
            if method=='GET' and self.headers.get_all('Content-Length') not in (None,['0']):
                self.close_connection=True
                raise EvidenceError('Research request has no body.',400)
            with self.server.controller._lock:
                if self.server.research_service is None:
                    from .research import ResearchService
                    self.server.research_service=ResearchService(self.server.legacy_root)
            status,value,mime,extra=self.server.research_service.handle(method,path,query,body)
            self.send(status,value,mime,extra);return
        if path.startswith('/api/descriptions/'):
            with self.server.controller._lock:
                if self.server.descriptions_service is None:
                    from .descriptions import DescriptionsService
                    self.server.descriptions_service=DescriptionsService(store,self.server.legacy_root,self.server.controller)
            status,value,mime=self.server.descriptions_service.handle(method,path,query,body)
            self.send(status,value,mime);return
        if path.startswith('/api/testbench/'):
            with self.server.controller._lock:
                if self.server.testbench_service is None:
                    from .testbench import TestBenchService
                    self.server.testbench_service=TestBenchService(store,self.server.legacy_root,self.server.controller)
            status,value,mime=self.server.testbench_service.handle(method,path,query,body)
            fmt=query.get('format','json')
            extra={'Content-Disposition':f'attachment; filename="leaflab-test.{fmt}"'} if path.endswith('/export') else None
            self.send(status,value,mime,extra);return
        if path.startswith('/api/inspector/'):
            with self.server.controller._lock:
                if self.server.inspector_service is None:
                    from .inspector import InspectorService
                    self.server.inspector_service=InspectorService(store,self.server.legacy_root)
            status,value,mime=self.server.inspector_service.handle(method,path,query,body)
            fmt=query.get('format','html')
            extra={'Content-Disposition':f'attachment; filename="model-change-report.{fmt}"'} if path.endswith('/export') else None
            self.send(status,value,mime,extra);return
        if path.startswith('/api/curation/'):
            with self.server.controller._lock:
                if self.server.curation_service is None:
                    from .curation import CurationService
                    self.server.curation_service=CurationService(store,self.server.legacy_root,self.server.controller)
            status,value,mime=self.server.curation_service.handle(method,path,query,body)
            fmt='html' if mime.startswith('text/html') else 'csv' if mime.startswith('text/csv') else 'json'
            extra={'Content-Disposition':f'attachment; filename="leaflab-collection.{fmt}"'} if path.endswith('/export') else None
            self.send(status,value,mime,extra);return
        if path.startswith('/api/assistant/'):
            with self.server.controller._lock:
                if self.server.assistant_service is None:
                    from .assistant import AssistantService
                    self.server.assistant_service=AssistantService(store,self.server.legacy_root,self.server.controller)
            status,value,mime=self.server.assistant_service.handle(method,path,query,body)
            fmt='html' if mime.startswith('text/html') else 'json'
            extra={'Content-Disposition':f'attachment; filename="leaflab-assistant.{fmt}"'} if path.endswith('/export') else None
            self.send(status,value,mime,extra);return
        if path.startswith('/api/workbench/'):
            with self.server.controller._lock:
                if self.server.workbench_service is None:
                    from .workbench import WorkbenchService
                    self.server.workbench_service=WorkbenchService(store,self.server.legacy_root,self.server.controller)
            status,value,mime=self.server.workbench_service.handle(method,path,query,body)
            fmt='html' if mime.startswith('text/html') else 'json'
            extra={'Content-Disposition':f'attachment; filename="leaflab-workbench.{fmt}"'} if path.endswith('/export') else None
            self.send(status,value,mime,extra);return
        if path.startswith('/api/evidence/'):
            with self.server.controller._lock:
                if self.server.evidence_service is None:
                    from .evidence import EvidenceService
                    self.server.evidence_service=EvidenceService(store,self.server.legacy_root,self.server.controller)
            status,value,mime=self.server.evidence_service.handle(method,path,query,body)
            extra={'Content-Disposition':'attachment; filename="leaflab-evidence.json"'} if path.endswith('/export') else None
            self.send(status,value,mime,extra);return
        parts=path.strip('/').split('/')
        if method=='GET' and path=='/api/health':
            # A terminal database job can precede process exit/reaping. GET only
            # snapshots occupied slots; the background controller owns cleanup.
            controller=self.server.controller
            with controller._lock:
                worker_busy=controller._process is not None or getattr(controller,'_lens_process',None) is not None
            self.send(200,dict(storage=store.health(),models=readiness(self.server.legacy_root),
                app_version='1.0.0',controller_error=self.server.controller.error,
                model_worker_busy=worker_busy,
                running_jobs=[j['id'] for j in jobs.list() if j['status']=='running']));return
        if path=='/api/cases':
            if method=='GET':
                fields(query,{'q','trash'})
                if query.get('trash','0') not in ('0','1'):raise RequestError()
                self.send(200,{'cases':store.list_cases(query.get('q',''),query.get('trash','0')=='1')});return
            if method=='POST':
                fields(body,{'title','plant','plot','observed_on'},{'title'})
                self.send(201,store.create_case(**body));return
        if len(parts)>=3 and parts[:2]==['api','cases']:
            case_id=identifier(parts[2])
            if len(parts)==3:
                if method=='GET':self.send(200,store.get_case(case_id));return
                if method=='PATCH':
                    fields(body,{'title','plant','plot','observed_on'})
                    self.send(200,store.update_case(case_id,**body));return
            if len(parts)==4:
                action=parts[3]
                if method=='GET' and action=='export':
                    fields(query,{'format','include_images'})
                    fmt=query.get('format','json')
                    if fmt not in ('json','csv','html') or query.get('include_images','0') not in ('0','1'):raise RequestError()
                    self.send(200,store.export_case(case_id,fmt,query.get('include_images','0')=='1'),
                              {'json':'application/json','csv':'text/csv','html':'text/html'}[fmt],
                              {'Content-Disposition':f'attachment; filename="case.{fmt}"'});return
                if method=='POST':
                    if action=='images':
                        fields(body,{'data_base64','filename','retain_original'},{'data_base64'})
                        data=base64.b64decode(body.pop('data_base64'),validate=True)
                        self.send(201,store.import_image(case_id,data,**body));return
                    if action=='observations':
                        fields(body,{'note','author','suggested_label','uncertain'},{'note'})
                        self.send(201,store.add_observation(case_id,**body));return
                    if action in ('trash','restore','purge'):
                        fields(body,{'confirmation'} if action=='purge' else set(),{'confirmation'} if action=='purge' else ())
                        value=getattr(store,action+'_case')(case_id,**body)
                        self.send(200,value or {'done':True});return
        if len(parts)==4 and parts[:2]==['api','images'] and parts[3]=='preview' and method=='GET':
            self.send(200,store.preview(identifier(parts[2])),'image/jpeg');return
        if path=='/api/jobs':
            if method=='GET':self.send(200,{'jobs':jobs.list()});return
            if method=='POST':
                fields(body,{'command_id','case_id','image_ids','models'},{'command_id','case_id','image_ids','models'})
                if self.server.controller.error:raise RequestError('Job controller stopped. Reopen LeafLab before queuing more work.',503)
                models=body['models']
                if type(models) is not list or any(type(m) is not str for m in models):raise RequestError()
                available=readiness(self.server.legacy_root)
                if self.server.controller._factory is None and any(not available.get(m,{}).get('ready') for m in models):
                    raise RequestError('Required local model assets or runtime are unavailable.')
                self.send(201,jobs.enqueue(**body));return
        if len(parts)>=3 and parts[:2]==['api','jobs']:
            job_id=identifier(parts[2])
            if len(parts)==3 and method=='GET':self.send(200,jobs.get(job_id));return
            if len(parts)==4 and method=='POST' and parts[3] in ('cancel','resume'):
                fields(body,set());self.send(200,getattr(jobs,parts[3])(job_id));return
        if path=='/api/backups' and method=='GET':
            with jobs.db() as c:rows=[dict(r) for r in c.execute('SELECT * FROM app_backups ORDER BY created_at DESC,id')]
            rows=[row for row in rows if Path(row['filename']).name==row['filename']
                  and (store.root/'exports'/row['filename']).is_file()
                  and not (store.root/'exports'/row['filename']).is_symlink()]
            self.send(200,{'backups':rows});return
        if len(parts)==3 and parts[:2]==['api','backups'] and method=='GET':
            path,row=self.backup_path(parts[2])
            self.send_archive(path,row['sha256']);return
        if path=='/api/backup' and method=='POST':
            fields(body,set());archive=store.backup();verification=store.verify_backup(archive)
            row=dict(id=uuid.uuid4().hex,filename=archive.name,sha256=verification['sha256'],created_at=now())
            with jobs.db() as c:c.execute('INSERT INTO app_backups VALUES (?,?,?,?)',tuple(row.values()))
            self.send(201,dict(row,verification=verification));return
        if path=='/api/restore' and method=='POST':
            fields(body,{'backup_id'},{'backup_id'});archive,row=self.backup_path(body['backup_id'])
            verification=store.verify_backup(archive)
            if verification['sha256']!=row['sha256']:raise RequestError('Backup identity changed.')
            destination=store.root.parent/(store.root.name+'-restored-'+uuid.uuid4().hex)
            result=store.restore_backup(archive,destination,min_free_bytes=store.min_free_bytes)
            self.send(201,dict(result,workspace=str(destination)));return
        if path=='/api/shutdown' and method=='POST':
            fields(body,{'mode'},{'mode'})
            if body['mode'] not in ('cancel','finish_current'):raise RequestError()
            self.send(200,{'closing':True})
            def close():
                self.server.controller.shutdown(body['mode']);self.server.shutdown()
            threading.Thread(target=close,daemon=True).start();return
        raise RequestError('Not found.',404)
