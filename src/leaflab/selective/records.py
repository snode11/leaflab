"""Immutable single-image checks; parent publication follows worker reaping."""
from contextlib import closing
import hashlib
import html
import json
import sqlite3
import uuid
from leaflab.storage.errors import require,sanitized
from leaflab.storage.store import identifier,now,DB_MARGIN
from leaflab.testbench.records import TestBenchRecords,checked_image,command
from .contracts import canonical,validate_policy,validate_result,ERRORS

RESERVATION=1024**2
TERMINAL=('completed','failed','cancelled','interrupted')
TABLES={
    'selective_runs': '''CREATE TABLE selective_runs (
 id TEXT PRIMARY KEY,command_id TEXT NOT NULL UNIQUE,image_id TEXT NOT NULL REFERENCES bench_images(image_id),
 case_id TEXT NOT NULL,request_json TEXT NOT NULL,request_sha256 TEXT NOT NULL,
 status TEXT NOT NULL,phase TEXT NOT NULL,token TEXT,cancel_requested INTEGER NOT NULL,
 stop_reason TEXT,reserved_bytes INTEGER NOT NULL,result_json TEXT,error TEXT,
 created_at TEXT NOT NULL,started_at TEXT,finished_at TEXT)''',
    'selective_events': '''CREATE TABLE selective_events (
 id TEXT PRIMARY KEY,run_id TEXT NOT NULL REFERENCES selective_runs(id),kind TEXT NOT NULL,created_at TEXT NOT NULL)''',
}


def _parse(raw):
    require(type(raw) is str and len(raw.encode())<=65536,'Bounded selective JSON required.','integrity')
    value=json.loads(raw)
    require(canonical(value)==raw,'Canonical selective JSON required.','integrity')
    return value


def _event(db,job_id,kind):
    db.execute('INSERT INTO selective_events VALUES(?,?,?,?)',(uuid.uuid4().hex,job_id,kind,now()))


def _row(db,job_id):
    identifier(job_id)
    row=db.execute('SELECT * FROM selective_runs WHERE id=?',(job_id,)).fetchone()
    require(row is not None,'Selective check not found.','not_found')
    return row


def _checked(db,row):
    identifier(row['id']);command(row['command_id']);identifier(row['case_id'])
    request=_parse(row['request_json'])
    require(type(request) is dict and set(request)=={'schema_version','kind','image','policy'}
        and type(request['schema_version']) is int and request['schema_version']==1
        and request['kind']=='selective_check'
        and hashlib.sha256(row['request_json'].encode()).hexdigest()==row['request_sha256'],
        'Selective request binding differs.','integrity')
    image=checked_image(request['image']);identifier(row['image_id'])
    saved=db.execute('SELECT * FROM bench_images WHERE image_id=?',(row['image_id'],)).fetchone()
    require(saved is not None and _parse(saved['image_json'])==image
        and image['image_id']==row['image_id'] and saved['case_id']==row['case_id'],
        'Selective image differs.','integrity')
    if request['policy'] is not None:validate_policy(request['policy'])
    status=row['status'];stopped=row['stop_reason']
    require(status in ('queued','running',*TERMINAL) and stopped in (None,'cancelled','timeout','process_interrupted')
        and row['error'] in (None,*ERRORS) and type(row['cancel_requested']) is int
        and row['cancel_requested']==int(stopped=='cancelled')
        and row['reserved_bytes']==(0 if status in TERMINAL else RESERVATION),
        'Selective lifecycle differs.','integrity')
    if status in TERMINAL:
        require(row['phase']=='terminal' and row['token'] is None and row['finished_at'] is not None,
            'Invalid selective terminal state.','integrity')
    elif stopped:
        require(row['phase']=='stopping' and row['token'] is None,'Selective stop fence differs.','integrity')
    elif status=='queued':
        require(row['phase']=='queued' and row['token'] is None and row['started_at'] is None
            and row['result_json'] is None and row['error'] is None,'Invalid selective queue.','integrity')
    else:
        identifier(row['token'])
        require(row['started_at'] is not None and row['phase'] in ('loading','processing','finalizing'),
            'Invalid selective worker.','integrity')
    result=validate_result(_parse(row['result_json'])) if row['result_json'] is not None else None
    if result is not None:
        require(result['input_sha256']==image['original_sha256'] and result['policy']==request['policy'],
            'Selective result binding differs.','integrity')
    if status=='completed':require(result is not None and row['error'] is None and stopped is None,'Missing selective outcome.','integrity')
    if status in ('failed','cancelled','interrupted'):require(row['error'] is not None,'Missing failure reason.','integrity')
    events=db.execute('SELECT * FROM selective_events WHERE run_id=? ORDER BY created_at,id',(row['id'],)).fetchall()
    require(events and events[0]['kind']=='created','Selective events absent.','integrity')
    for event in events:
        identifier(event['id'])
        require(event['kind'] in ('created','claimed','staged','error','stopping',*TERMINAL)
            and event['created_at'].endswith('Z'),'Invalid selective event.','integrity')
    if status in TERMINAL:require(events[-1]['kind']==status,'Terminal selective event absent.','integrity')
    public=result if status=='completed' else None
    if result is not None and status in ('failed','cancelled','interrupted'):
        public=dict(result,status=status,error=row['error'])
        public.pop('predicted_label',None)
        public=validate_result(public)
    return dict(id=row['id'],command_id=row['command_id'],kind='selective_check',image=image,
        policy=request['policy'],request_sha256=row['request_sha256'],status=status,phase=row['phase'],
        cancel_requested=bool(row['cancel_requested']),created_at=row['created_at'],
        started_at=row['started_at'],finished_at=row['finished_at'],result=public,
        error=row['error'] if status in TERMINAL else None)


def interrupt_selective(db):
    rows=db.execute("SELECT id FROM selective_runs WHERE status IN ('queued','running')").fetchall()
    for row in rows:
        db.execute("UPDATE selective_runs SET status='interrupted',phase='terminal',token=NULL,reserved_bytes=0,error='process_interrupted',finished_at=? WHERE id=?",(now(),row['id']))
        _event(db,row['id'],'interrupted')


def validate_selective(db):
    for row in db.execute('SELECT * FROM selective_runs'):_checked(db,row)
    require(not db.execute('SELECT 1 FROM selective_events e LEFT JOIN selective_runs r ON e.run_id=r.id WHERE r.id IS NULL').fetchone(),
        'Orphan selective event.','integrity')


class SelectiveRecords:
    @sanitized
    def __init__(self,store):
        self.store=store;self.bench=TestBenchRecords(store)
        with store._mutation(None) as db:
            present={r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            family=present.intersection(TABLES)
            require(not family or family==set(TABLES),'Partial selective schema.','schema_error')
            if not family:
                store._capacity(db,DB_MARGIN)
                for sql in TABLES.values():db.execute(sql)
            with closing(sqlite3.connect(':memory:')) as expected:
                for sql in TABLES.values():expected.execute(sql)
                query='SELECT name,type,tbl_name,sql FROM sqlite_master WHERE tbl_name IN (?,?) ORDER BY name'
                require([tuple(r) for r in db.execute(query,tuple(TABLES))]==expected.execute(query,tuple(TABLES)).fetchall(),
                    'Selective schema differs.','schema_error')

    def read_image(self,image_id):return self.bench.read_original(image_id)

    @sanitized
    def create(self,command_id,image_id,*,policy):
        command(command_id);identifier(image_id)
        if policy is not None:policy=validate_policy(policy)
        with self.store._mutation(None) as db:
            prior=db.execute('SELECT * FROM selective_runs WHERE command_id=?',(command_id,)).fetchone()
            if prior:
                job=_checked(db,prior)
                require(prior['image_id']==image_id and job['policy']==policy,'Selective command conflict.','conflict')
                return job
            saved=db.execute('SELECT * FROM bench_images WHERE image_id=?',(image_id,)).fetchone()
            require(saved is not None,'Uploaded image absent.','not_found')
            self.store._case(db,saved['case_id'],active=True)
            image=checked_image(_parse(saved['image_json']))
            data=self.read_image(image_id)
            raw=canonical(dict(schema_version=1,kind='selective_check',image=image,policy=policy))
            self.store._capacity(db,RESERVATION+DB_MARGIN)
            job_id=uuid.uuid4().hex;created=now()
            db.execute('INSERT INTO selective_runs VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
                (job_id,command_id,image_id,saved['case_id'],raw,hashlib.sha256(raw.encode()).hexdigest(),
                 'queued','queued',None,0,None,RESERVATION,None,None,created,None,None))
            _event(db,job_id,'created')
            if policy is None:
                from .runtime import blank_result
                result=blank_result(data)
                db.execute("UPDATE selective_runs SET status='completed',phase='terminal',reserved_bytes=0,result_json=?,finished_at=? WHERE id=?",
                    (canonical(validate_result(result)),now(),job_id))
                _event(db,job_id,'completed')
            return _checked(db,_row(db,job_id))

    @sanitized
    def get(self,job_id):
        with closing(self.store.connect()) as db:
            db.execute('BEGIN');return _checked(db,_row(db,job_id))

    @sanitized
    def get_by_command(self,command_id):
        command(command_id)
        with closing(self.store.connect()) as db:
            db.execute('BEGIN');row=db.execute('SELECT * FROM selective_runs WHERE command_id=?',(command_id,)).fetchone()
            return _checked(db,row) if row else None

    @sanitized
    def list_jobs(self,offset=0,limit=20):
        require(type(offset) is int and 0<=offset<=100000 and type(limit) is int and 1<=limit<=100,'Invalid selective page.')
        with closing(self.store.connect()) as db:
            db.execute('BEGIN')
            rows=db.execute('SELECT * FROM selective_runs ORDER BY created_at DESC,id DESC LIMIT ? OFFSET ?',(limit,offset)).fetchall()
            return dict(jobs=[_checked(db,r) for r in rows],total=db.execute('SELECT count(*) FROM selective_runs').fetchone()[0])

    def snapshot(self,job_id):
        job=self.get(job_id);return {k:job[k] for k in ('image','policy','request_sha256')}

    @sanitized
    def claim(self,job_id):
        with self.store._mutation(None) as db:
            row=_row(db,job_id);_checked(db,row)
            require(row['status']=='queued' and row['stop_reason'] is None,'Selective already claimed.','conflict')
            token=uuid.uuid4().hex
            db.execute("UPDATE selective_runs SET status='running',phase='loading',token=?,started_at=? WHERE id=?",(token,now(),job_id))
            _event(db,job_id,'claimed');return token

    def _owned(self,db,job_id,token):
        identifier(token);row=_row(db,job_id);_checked(db,row)
        require(row['status']=='running' and row['token']==token and row['stop_reason'] is None,'Selective worker fenced.','conflict')
        return row

    @sanitized
    def set_phase(self,job_id,token,phase):
        require(phase in ('loading','processing','finalizing'),'Invalid selective phase.')
        with self.store._mutation(None) as db:
            self._owned(db,job_id,token);db.execute('UPDATE selective_runs SET phase=? WHERE id=?',(phase,job_id))

    @sanitized
    def stage_result(self,job_id,token,result):
        with self.store._mutation(None) as db:
            row=self._owned(db,job_id,token);job=_checked(db,row)
            result=validate_result(result)
            require(result['policy']==job['policy'] and result['input_sha256']==job['image']['original_sha256'],
                'Selective result differs.','integrity')
            self.read_image(job['image']['image_id']);raw=canonical(result)
            require(row['error'] is None and row['result_json'] in (None,raw),'Selective result conflict.','conflict')
            if row['result_json'] is None:
                db.execute("UPDATE selective_runs SET result_json=?,phase='finalizing' WHERE id=?",(raw,job_id));_event(db,job_id,'staged')

    @sanitized
    def stage_error(self,job_id,token,error):
        require(error in ERRORS,'Invalid selective error.')
        with self.store._mutation(None) as db:
            row=self._owned(db,job_id,token)
            require(row['result_json'] is None and row['error'] in (None,error),'Selective error conflict.','conflict')
            db.execute("UPDATE selective_runs SET error=?,phase='finalizing' WHERE id=?",(error,job_id));_event(db,job_id,'error')

    @sanitized
    def request_stop(self,job_id,reason):
        require(reason in ('cancelled','timeout','process_interrupted'),'Invalid selective stop.')
        with self.store._mutation(None) as db:
            row=_row(db,job_id);_checked(db,row)
            if row['status'] not in TERMINAL and row['stop_reason'] is None:
                db.execute("UPDATE selective_runs SET stop_reason=?,cancel_requested=?,token=NULL,phase='stopping' WHERE id=?",(reason,int(reason=='cancelled'),job_id))
                _event(db,job_id,'stopping')
            return _checked(db,_row(db,job_id))

    @sanitized
    def finish_after_reap(self,job_id,status,error=None):
        require(status in TERMINAL and error in (None,*ERRORS),'Invalid selective terminal state.')
        with self.store._mutation(None) as db:
            row=_row(db,job_id);job=_checked(db,row)
            if row['status'] in TERMINAL:
                require(status==row['status'] and error==row['error'],'Selective terminal conflict.','conflict');return job
            if row['stop_reason'] is not None:
                wanted={'cancelled':'cancelled','timeout':'failed','process_interrupted':'interrupted'}[row['stop_reason']]
                require(status==wanted and error==row['stop_reason'],'Selective stop truth differs.','conflict')
            if status=='completed':
                require(row['result_json'] is not None and row['error'] is None and error is None,'Missing selective candidate.','integrity')
                self.read_image(job['image']['image_id'])
            else:require(error is not None,'Selective error absent.')
            db.execute("UPDATE selective_runs SET status=?,phase='terminal',token=NULL,reserved_bytes=0,error=?,finished_at=? WHERE id=?",(status,error,now(),job_id))
            _event(db,job_id,status);return _checked(db,_row(db,job_id))

    @sanitized
    def interrupt_on_startup(self):
        with self.store._mutation(None) as db:interrupt_selective(db)

    @sanitized
    def export(self,job_id,format):
        from leaflab.storage.exports import private_free,MAX_EXPORT
        require(format in ('json','html'),'Invalid selective export.')
        job=self.get(job_id);require(job['status'] in TERMINAL,'Selective check still active.')
        doc=private_free(dict(schema_version=1,notice='Experimental scope/support evidence; not a diagnosis. Percentiles are not correctness probabilities.',job=job))
        raw=json.dumps(doc,sort_keys=True,allow_nan=False,ensure_ascii=True,indent=2)
        if format=='html':raw='<html lang="en"><meta charset="utf-8"><title>Saved leaf check</title><h1>Saved leaf check</h1><pre>'+html.escape(raw)+'</pre></html>'
        data=raw.encode();require(len(data)<=MAX_EXPORT,'Selective export too large.');return data
