"""Durable job accounting. Publication is atomic; retries are always explicit."""
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import json
import re
import sqlite3
import uuid

from .schema import TABLES
from leaflab.inference.contracts import PredictionResult, canonical

RESERVATION=2**20


class JobError(ValueError):
    pass


def now():
    return datetime.now(timezone.utc).isoformat()


def identifier(value):
    if type(value) is not str or re.fullmatch('[A-Za-z0-9_-]{1,128}',value) is None:
        raise JobError('Invalid identifier.')
    return value


class JobStore:
    def __init__(self,store):
        self.store=store
        with self.db() as c:
            names={r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            for name,sql in TABLES.items():
                if name not in names:c.execute(sql)

    @contextmanager
    def db(self,*,read_only=False):
        c=self.store.connect()
        try:
            # WAL readers need a snapshot, not SQLite's sole writer slot.
            # Keep all mutation/reservation transactions immediate as before.
            if read_only:c.execute('PRAGMA query_only=ON')
            c.execute('BEGIN' if read_only else 'BEGIN IMMEDIATE')
            yield c
            c.commit()
        except sqlite3.Error:
            c.rollback()
            raise JobError('Job storage operation failed.') from None
        except BaseException:
            c.rollback()
            raise
        finally:c.close()

    def _space(self,c,extra):
        health=self.store.health()
        reserved=c.execute('SELECT COALESCE(SUM(reserved_bytes),0) FROM jobs').fetchone()[0]
        reserved=max(reserved,health.get('reserved_bytes',0))
        if (not health['writable'] or health['used_bytes']+reserved+extra>health['quota_bytes']
                or health['free_bytes']-reserved-extra<health['min_free_bytes']):
            raise JobError('Insufficient reserved workspace capacity.')

    def enqueue(self,command_id,case_id,image_ids,models):
        identifier(command_id);identifier(case_id)
        if (type(image_ids) is not list or not 1<=len(image_ids)<=200
                or any(type(value) is not str for value in image_ids)
                or len(set(image_ids))!=len(image_ids)
                or type(models) is not list or models not in (['compact'],['dino'],['compact','dino'])):
            raise JobError('Select 1–200 unique images and allowed models.')
        for value in image_ids:identifier(value)
        request=canonical(dict(case_id=case_id,image_ids=image_ids,models=models))
        with self.db() as c:
            # The shared SQLite writer lock excludes trash/purge/import mutations.
            case=self.store.get_case(case_id)
            images={i['id']:i for i in case['images']}
            if case['trashed'] or any(i not in images or not images[i]['retained_original'] for i in image_ids):
                raise JobError('Available saved original images from this case required.')
            previous=c.execute('SELECT id,request_json FROM jobs WHERE command_id=?',(command_id,)).fetchone()
            if previous:
                if previous['request_json']!=request:raise JobError('Command identity conflict.')
                job_id=previous['id']
            else:
                if c.execute("SELECT COUNT(*) FROM jobs WHERE status IN ('queued','running')").fetchone()[0]>=20:
                    raise JobError('Queue is full.')
                reserve=len(image_ids)*len(models)*RESERVATION
                self._space(c,reserve)
                job_id=uuid.uuid4().hex;stamp=now()
                c.execute('INSERT INTO jobs VALUES (?,?,?,?,?,?,?,?,?,?,?)',
                    (job_id,command_id,request,case_id,'queued','queued',0,reserve,stamp,stamp,None))
                position=0
                for model in models:
                    for image in image_ids:
                        c.execute('INSERT INTO job_items VALUES (?,?,?,?,?,?,?,?,?)',
                            (uuid.uuid4().hex,job_id,image,model,images[image]['sha256'],position,'pending',0,None))
                        position+=1
        return self.get(job_id)

    def get(self,job_id):
        identifier(job_id)
        with self.db(read_only=True) as c:
            row=c.execute('SELECT * FROM jobs WHERE id=?',(job_id,)).fetchone()
            if row is None:raise JobError('Job not found.')
            value=dict(row);value.pop('request_json')
            value['items']=[dict(r) for r in c.execute('SELECT * FROM job_items WHERE job_id=? ORDER BY position',(job_id,))]
            for item in value['items']:
                item['attempts']=[dict(r) for r in c.execute(
                    'SELECT attempt,status,started_at,ended_at,error FROM job_attempts WHERE item_id=? ORDER BY attempt',(item['id'],))]
            return value

    def list(self):
        with self.db(read_only=True) as c:ids=[r[0] for r in c.execute('SELECT id FROM jobs ORDER BY created_at,id')]
        return [self.get(value) for value in ids]

    def pending(self,job_id):
        return [i for i in self.get(job_id)['items'] if i['result_id'] is None]

    def start(self,job_id):
        with self.db() as c:
            changed=c.execute("UPDATE jobs SET status='running',phase='loading',updated_at=? WHERE id=? AND status='queued'",
                              (now(),job_id)).rowcount
            if changed!=1:raise JobError('Job is not queued.')

    def begin(self,item_id,phase):
        if phase not in ('loading','processing'):raise JobError('Invalid phase.')
        with self.db() as c:
            item=c.execute('SELECT * FROM job_items WHERE id=?',(item_id,)).fetchone()
            if item is None or item['result_id'] is not None:raise JobError('Item already committed or absent.')
            job=c.execute('SELECT status,cancel_requested FROM jobs WHERE id=?',(item['job_id'],)).fetchone()
            if job['status']!='running' or job['cancel_requested'] or item['status']=='running':
                raise JobError('Item is not runnable.')
            attempt=item['attempt']+1
            c.execute("UPDATE job_items SET status='running',attempt=? WHERE id=?",(attempt,item_id))
            c.execute('INSERT INTO job_attempts VALUES (?,?,?,?,?,?)',(item_id,attempt,'running',now(),None,None))
            c.execute('UPDATE jobs SET phase=?,updated_at=? WHERE id=?',(phase,now(),item['job_id']))
        return attempt

    def commit(self,item_id,attempt,result):
        try:
            if (type(result) is not dict or set(result)!={'schema_version','model','image_sha256','status','labels',
                    'probabilities','predicted_label','identity','error'} or type(result['schema_version']) is not int
                    or result['schema_version']!=1 or type(result['labels']) is not list):
                raise JobError('Invalid result schema.')
            checked=PredictionResult(result['model'],result['image_sha256'],result['status'],
                tuple(result['probabilities']) if type(result['probabilities']) is list else None,
                result['predicted_label'],canonical(result['identity']) if result['identity'] is not None else None,result['error'])
            if checked.to_dict()!=result:raise JobError('Noncanonical result.')
            raw=canonical(result)
            if len(raw.encode())>RESERVATION:raise JobError('Result exceeds reserved limit.')
        except (ValueError,TypeError,RuntimeError):
            raise JobError('Invalid prediction result.') from None
        with self.db() as c:
            item=c.execute('SELECT * FROM job_items WHERE id=?',(item_id,)).fetchone()
            if item is None or result['model']!=item['model'] or result['image_sha256']!=item['image_sha256']:
                raise JobError('Prediction/input identity conflict.')
            if item['result_id'] is not None:
                prior=c.execute('SELECT result_json FROM analysis_runs WHERE id=?',(item['result_id'],)).fetchone()
                if item['attempt']!=attempt or prior[0]!=raw:raise JobError('Committed result conflict.')
                return item['result_id']
            if item['status']!='running' or item['attempt']!=attempt:raise JobError('Inactive attempt.')
            job=c.execute('SELECT * FROM jobs WHERE id=?',(item['job_id'],)).fetchone()
            if job['status']!='running':raise JobError('Inactive job.')
            if result['status']=='success':
                for row in c.execute('SELECT result_json FROM analysis_runs WHERE job_id=?',(job['id'],)):
                    prior=json.loads(row[0])
                    if prior['model']!=result['model'] or prior['status']!='success':continue
                    old=prior['identity'];new=result['identity']
                    # Loaded-module sets may differ on resume; their shared bytes may not.
                    if ({k:v for k,v in old.items() if k!='producer'}!={k:v for k,v in new.items() if k!='producer'}
                            or any(new.get('producer',{}).get(k,v)!=v for k,v in old.get('producer',{}).items())):
                        raise JobError('Model identity changed within this job.')
            run_id=uuid.uuid4().hex;stamp=now()
            c.execute('INSERT INTO analysis_runs VALUES (?,?,?,?,?,?,?)',
                      (run_id,job['case_id'],item['image_id'],job['id'],attempt,raw,stamp))
            c.execute("UPDATE job_items SET status='completed',result_id=? WHERE id=?",(run_id,item_id))
            c.execute("UPDATE job_attempts SET status='completed',ended_at=? WHERE item_id=? AND attempt=?",(stamp,item_id,attempt))
            c.execute('UPDATE jobs SET reserved_bytes=MAX(0,reserved_bytes-?),updated_at=? WHERE id=?',
                      (RESERVATION,stamp,job['id']))
        return run_id

    def cancel_requested(self,job_id):
        return bool(self.get(job_id)['cancel_requested'])

    def cancel(self,job_id):
        with self.db() as c:
            c.execute("UPDATE jobs SET cancel_requested=1,updated_at=? WHERE id=? AND status IN ('queued','running')",(now(),job_id))
            c.execute("UPDATE jobs SET status='cancelled',phase='finished',reserved_bytes=0 WHERE id=? AND status='queued'",(job_id,))
            c.execute("UPDATE job_items SET status='cancelled' WHERE job_id=? AND status='pending' AND EXISTS (SELECT 1 FROM jobs WHERE id=? AND status='cancelled')",(job_id,job_id))
        return self.get(job_id)

    def stop(self,job_id,status='interrupted',error='process_interrupted'):
        if status not in ('failed','interrupted','cancelled'):raise JobError('Invalid termination status.')
        if error not in ('runtime_failure','input_changed','process_interrupted','cancelled'):
            raise JobError('Invalid failure category.')
        with self.db() as c:
            c.execute("UPDATE job_attempts SET status=?,ended_at=?,error=? WHERE status='running' AND item_id IN (SELECT id FROM job_items WHERE job_id=?)",
                      (status,now(),error,job_id))
            c.execute("UPDATE job_items SET status=? WHERE job_id=? AND result_id IS NULL AND status IN ('pending','running')",(status,job_id))
            c.execute("UPDATE jobs SET status=?,phase='finished',error=?,reserved_bytes=0,updated_at=? WHERE id=? AND status IN ('queued','running')",
                      (status,error,now(),job_id))

    def finish(self,job_id):
        job=self.get(job_id)
        if job['cancel_requested']:
            self.stop(job_id,'cancelled','cancelled')
            return
        if self.pending(job_id):raise JobError('Incomplete job cannot finish.')
        with self.db() as c:
            errors=any(json.loads(r[0])['status']!='success' for r in c.execute(
                'SELECT result_json FROM analysis_runs WHERE job_id=?',(job_id,)))
            c.execute("UPDATE jobs SET status=?,phase='finished',reserved_bytes=0,updated_at=? WHERE id=? AND status='running'",
                      ('completed_with_errors' if errors else 'completed',now(),job_id))

    def recover(self):
        for job in self.list():
            if job['status']=='running':self.stop(job['id'])

    def resume(self,job_id):
        identifier(job_id)
        with self.db() as c:
            job=c.execute('SELECT * FROM jobs WHERE id=?',(job_id,)).fetchone()
            if job is None or job['status'] not in ('failed','interrupted'):
                raise JobError('Only interrupted or failed jobs can resume.')
            if c.execute("SELECT COUNT(*) FROM jobs WHERE status IN ('queued','running')").fetchone()[0]>=20:
                raise JobError('Queue is full.')
            case=self.store.get_case(job['case_id']);images={i['id']:i for i in case['images']}
            pending=c.execute('SELECT * FROM job_items WHERE job_id=? AND result_id IS NULL',(job_id,)).fetchall()
            if case['trashed'] or any(i['image_id'] not in images or not images[i['image_id']]['retained_original']
                or images[i['image_id']]['sha256']!=i['image_sha256'] for i in pending):
                raise JobError('Original inputs changed or unavailable.')
            reserve=len(pending)*RESERVATION;self._space(c,reserve)
            c.execute("UPDATE jobs SET status='queued',phase='queued',cancel_requested=0,reserved_bytes=?,error=NULL,updated_at=? WHERE id=?",
                      (reserve,now(),job_id))
            c.execute("UPDATE job_items SET status='pending' WHERE job_id=? AND result_id IS NULL",(job_id,))
        return self.get(job_id)
