"""Transactional uploaded-image authority and parent-finalized descriptions."""
from contextlib import closing
from datetime import datetime
import hashlib
import sqlite3
import uuid

from leaflab.storage.errors import require, sanitized
from leaflab.storage.files import read_bytes
from leaflab.storage.images import inspect_image, MAX_IMAGE, MAX_PREVIEW
from leaflab.storage.store import identifier, now, DB_MARGIN
from .contracts import (canonical, parse, command, digest, current_profile,
                        validate_profile, validate_image, validate_result, ERRORS, TERMINAL, RESERVATION)

TABLES = {
    'description_images': '''CREATE TABLE description_images (
 image_id TEXT PRIMARY KEY, case_id TEXT NOT NULL,
 image_json TEXT NOT NULL, created_at TEXT NOT NULL
)''',
    'description_imports': '''CREATE TABLE description_imports (
 command_id TEXT PRIMARY KEY, request_json TEXT NOT NULL, response_json TEXT NOT NULL
)''',
    'description_jobs': '''CREATE TABLE description_jobs (
 id TEXT PRIMARY KEY, command_id TEXT UNIQUE NOT NULL,
 image_id TEXT NOT NULL REFERENCES description_images(image_id),
 request_json TEXT NOT NULL, request_sha256 TEXT NOT NULL,
 status TEXT NOT NULL, phase TEXT NOT NULL, token TEXT,
 cancel_requested INTEGER NOT NULL, stop_reason TEXT,
 reserved_bytes INTEGER NOT NULL, result_json TEXT, error TEXT,
 created_at TEXT NOT NULL, started_at TEXT, finished_at TEXT
)''',
}


def timestamp(value):
    require(type(value) is str and value.endswith('Z'), 'Invalid description timestamp.', 'integrity')
    datetime.fromisoformat(value[:-1]+'+00:00')


def image_row(db, image_id):
    identifier(image_id)
    row = db.execute('SELECT * FROM description_images WHERE image_id=?', (image_id,)).fetchone()
    require(row is not None, 'Description image not found.', 'not_found')
    value = validate_image(parse(row['image_json']))
    require(value['image_id'] == image_id, 'Description image identity differs.', 'integrity')
    identifier(row['case_id']); timestamp(row['created_at'])
    return row, value


def job_row(db, job_id):
    identifier(job_id)
    row = db.execute('SELECT * FROM description_jobs WHERE id=?', (job_id,)).fetchone()
    require(row is not None, 'Description job not found.', 'not_found')
    return row


def checked_job(db, row):
    identifier(row['id']); command(row['command_id']); digest(row['request_sha256'])
    request = parse(row['request_json'])
    require(type(request) is dict and set(request) == {'schema_version','kind','image','profile'}
            and type(request['schema_version']) is int and request['schema_version'] == 1
            and request['kind'] == 'describe_upload'
            and hashlib.sha256(row['request_json'].encode()).hexdigest() == row['request_sha256'],
            'Description request identity differs.', 'integrity')
    image = image_row(db, row['image_id'])[1]
    require(request['image'] == image, 'Description image binding differs.', 'integrity')
    validate_profile(request['profile'])
    status, phase = row['status'], row['phase']
    require(status in ('queued','running',*TERMINAL)
            and type(row['cancel_requested']) is int and row['cancel_requested'] in (0,1)
            and row['stop_reason'] in (None,'cancelled','timeout','process_interrupted')
            and row['error'] in (None,*ERRORS)
            and type(row['reserved_bytes']) is int
            and row['reserved_bytes'] == (0 if status in TERMINAL else RESERVATION),
            'Invalid description lifecycle.', 'integrity')
    require(bool(row['cancel_requested']) == (row['stop_reason'] == 'cancelled'),
            'Invalid description cancellation.', 'integrity')
    timestamp(row['created_at'])
    for key in ('started_at','finished_at'):
        if row[key] is not None: timestamp(row[key])
    if status in TERMINAL:
        require(phase == 'terminal' and row['token'] is None and row['finished_at'] is not None,
                'Invalid terminal description.', 'integrity')
    elif row['stop_reason'] is not None:
        require(phase == 'stopping' and row['token'] is None and row['finished_at'] is None,
                'Invalid description stop fence.', 'integrity')
    elif status == 'queued':
        require(phase == 'queued' and row['token'] is None and row['started_at'] is None
                and row['finished_at'] is None and row['result_json'] is None and row['error'] is None,
                'Invalid queued description.', 'integrity')
    else:
        identifier(row['token'])
        require(phase in ('loading','processing','finalizing') and row['started_at'] is not None
                and row['finished_at'] is None, 'Invalid running description.', 'integrity')
    result = None
    if row['result_json'] is not None:
        result = validate_result(parse(row['result_json']), image=image, profile=request['profile'])
        require(row['started_at'] is not None, 'Unattempted description has output.', 'integrity')
    if status == 'completed':
        require(result is not None and row['error'] is None and row['stop_reason'] is None,
                'Completed description lacks valid output.', 'integrity')
    if status in ('failed','cancelled','interrupted'):
        require(row['error'] is not None, 'Terminal description lacks reason.', 'integrity')
    return dict(id=row['id'], command_id=row['command_id'], kind='describe_upload', status=status,
                phase=phase, cancel_requested=bool(row['cancel_requested']),
                request={'image_id':row['image_id']}, request_sha256=row['request_sha256'],
                image=image, profile=request['profile'], created_at=row['created_at'],
                started_at=row['started_at'], finished_at=row['finished_at'],
                result=result if status == 'completed' else None,
                error=row['error'] if status in TERMINAL else None)


def interrupt_descriptions(db):
    db.execute("""UPDATE description_jobs SET status='interrupted',phase='terminal',
        token=NULL,reserved_bytes=0,error='process_interrupted',finished_at=?
        WHERE status IN ('queued','running')""", (now(),))


def referenced_blob(db, column, sha):
    require(column in ('sha256','preview_sha256'), 'Invalid reference column.', 'integrity')
    if not db.execute("SELECT 1 FROM sqlite_master WHERE name='description_images'").fetchone():
        return False
    key = 'input_sha256' if column == 'sha256' else column
    return any(validate_image(parse(r[0]))[key] == sha
               for r in db.execute('SELECT image_json FROM description_images'))


def validate_descriptions(db):
    required, images, imported = {}, {}, set()
    for row in db.execute('SELECT * FROM description_images'):
        image = image_row(db, row['image_id'])[1]
        images[image['image_id']] = image
        required['blobs/'+image['input_sha256']+'.bin'] = image['input_sha256']
        required['previews/'+image['preview_sha256']+'.jpg'] = image['preview_sha256']
    for row in db.execute('SELECT * FROM description_imports'):
        command(row['command_id'])
        request, response = parse(row['request_json']), parse(row['response_json'])
        require(type(request) is dict and set(request) == {'input_sha256'}
                and type(response) is dict and set(response) == {'image'},
                'Invalid description import.', 'integrity')
        image = validate_image(response['image'])
        require(images.get(image['image_id']) == image and request['input_sha256'] == image['input_sha256']
                and image['image_id'] not in imported, 'Description import binding differs.', 'integrity')
        imported.add(image['image_id'])
    require(imported == set(images), 'Missing description import authority.', 'integrity')
    for row in db.execute('SELECT * FROM description_jobs'): checked_job(db, row)
    return required


class DescriptionRecords:
    @sanitized
    def __init__(self, store):
        self.store = store
        with store._mutation(None) as db:
            present = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            family = present.intersection(TABLES)
            require(not family or family == set(TABLES), 'Partial description schema.', 'schema_error')
            if not family:
                store._capacity(db, DB_MARGIN)
                for sql in TABLES.values(): db.execute(sql)
            with closing(sqlite3.connect(':memory:')) as expected:
                for sql in TABLES.values(): expected.execute(sql)
                query = "SELECT name,type,tbl_name,sql FROM sqlite_master WHERE tbl_name IN (?,?,?) ORDER BY name"
                actual = [tuple(r) for r in db.execute(query, tuple(TABLES))]
                require(actual == expected.execute(query, tuple(TABLES)).fetchall(),
                        'Incompatible description schema.', 'schema_error')

    @sanitized
    def admit_upload(self, command_id, data):
        command(command_id)
        require(type(data) is bytes and 0 < len(data) <= MAX_IMAGE, 'Invalid upload image.', 'invalid_image')
        sha = hashlib.sha256(data).hexdigest()
        request = canonical({'input_sha256':sha})
        with self.store._mutation(None) as db:
            prior = db.execute('SELECT * FROM description_imports WHERE command_id=?', (command_id,)).fetchone()
            if prior:
                require(prior['request_json'] == request, 'Import command conflict.', 'conflict')
                return parse(prior['response_json'])
            prepared = inspect_image(data)
            blobs = ((self.store.root/'blobs'/(sha+'.bin'), data),
                     (self.store.root/'previews'/(hashlib.sha256(prepared[3]).hexdigest()+'.jpg'), prepared[3]))
            self.store._capacity(db, DB_MARGIN + sum(len(value) for path,value in blobs if not path.exists()))
            case_id, stamp = uuid.uuid4().hex, now()
            db.execute('INSERT INTO cases VALUES(?,?,?,?,?,?,?,0)',
                       (case_id,'Uploaded image · '+stamp[:10],'','','',stamp,stamp))
            saved = self.store._import_prepared(db, case_id, data, prepared)
            image = validate_image(dict(image_id=saved['id'], origin='user_upload', input_sha256=sha,
                media_type=saved['media_type'], width=saved['width'], height=saved['height'],
                preview_sha256=saved['preview_sha256']))
            db.execute('INSERT INTO description_images VALUES(?,?,?,?)',
                       (image['image_id'],case_id,canonical(image),stamp))
            response = {'image':image}
            db.execute('INSERT INTO description_imports VALUES(?,?,?)', (command_id,request,canonical(response)))
            return response

    @sanitized
    def get_import_by_command(self, command_id):
        command(command_id)
        with closing(self.store.connect()) as db:
            row = db.execute('SELECT response_json FROM description_imports WHERE command_id=?', (command_id,)).fetchone()
            if row is None: return None
            value = parse(row[0])
            require(type(value) is dict and set(value) == {'image'}
                    and value['image'] == image_row(db, value['image']['image_id'])[1],
                    'Description import differs.', 'integrity')
            return value

    @sanitized
    def get_image(self, image_id):
        with closing(self.store.connect()) as db: return image_row(db, image_id)[1]

    @sanitized
    def read_original(self, image_id):
        image = self.get_image(image_id)
        return read_bytes(self.store.root/'blobs'/(image['input_sha256']+'.bin'), MAX_IMAGE, image['input_sha256'])

    @sanitized
    def read_preview(self, image_id):
        image = self.get_image(image_id)
        return read_bytes(self.store.root/'previews'/(image['preview_sha256']+'.jpg'), MAX_PREVIEW, image['preview_sha256'])

    @sanitized
    def create(self, command_id, image_id, *, profile):
        command(command_id); identifier(image_id)
        with self.store._mutation(None) as db:
            prior = db.execute('SELECT * FROM description_jobs WHERE command_id=?', (command_id,)).fetchone()
            if prior:
                require(prior['image_id'] == image_id, 'Description command conflict.', 'conflict')
                return checked_job(db, prior)
            row, image = image_row(db, image_id)
            self.store._case(db, row['case_id'], active=True)
            read_bytes(self.store.root/'blobs'/(image['input_sha256']+'.bin'), MAX_IMAGE, image['input_sha256'])
            validate_profile(profile)
            raw = canonical(dict(schema_version=1,kind='describe_upload',image=image,profile=profile))
            self.store._capacity(db, RESERVATION+DB_MARGIN)
            job_id = uuid.uuid4().hex
            db.execute('INSERT INTO description_jobs VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
                (job_id,command_id,image_id,raw,hashlib.sha256(raw.encode()).hexdigest(),
                 'queued','queued',None,0,None,RESERVATION,None,None,now(),None,None))
            return checked_job(db, job_row(db, job_id))

    @sanitized
    def get(self, job_id):
        with closing(self.store.connect()) as db:
            db.execute('BEGIN')
            return checked_job(db, job_row(db, job_id))

    @sanitized
    def get_by_command(self, command_id):
        command(command_id)
        with closing(self.store.connect()) as db:
            db.execute('BEGIN')
            row = db.execute('SELECT * FROM description_jobs WHERE command_id=?', (command_id,)).fetchone()
            return checked_job(db, row) if row else None

    @sanitized
    def list_jobs(self, offset=0, limit=20):
        require(type(offset) is int and 0 <= offset <= 100000 and type(limit) is int and 1 <= limit <= 100,
                'Invalid description page.')
        with closing(self.store.connect()) as db:
            db.execute('BEGIN')
            rows = db.execute('SELECT * FROM description_jobs ORDER BY created_at DESC,id DESC LIMIT ? OFFSET ?',
                              (limit,offset)).fetchall()
            return dict(jobs=[checked_job(db,r) for r in rows], offset=offset, limit=limit,
                        total=db.execute('SELECT count(*) FROM description_jobs').fetchone()[0])

    def snapshot(self, job_id):
        job = self.get(job_id)
        return {key:job[key] for key in ('image','profile','request_sha256')}

    @sanitized
    def claim(self, job_id):
        with self.store._mutation(None) as db:
            row = job_row(db, job_id); checked_job(db, row)
            require(row['status'] == 'queued' and row['stop_reason'] is None, 'Description already claimed or stopped.', 'conflict')
            token = uuid.uuid4().hex
            db.execute("UPDATE description_jobs SET status='running',phase='loading',token=?,started_at=? WHERE id=?",
                       (token,now(),job_id))
            return token

    def _owned(self, db, job_id, token):
        identifier(token)
        row = job_row(db, job_id); checked_job(db, row)
        require(row['status'] == 'running' and row['token'] == token and row['stop_reason'] is None,
                'Stale or cancelled description worker.', 'conflict')
        return row

    @sanitized
    def set_phase(self, job_id, token, phase):
        require(phase in ('loading','processing','finalizing'), 'Invalid description phase.')
        with self.store._mutation(None) as db:
            self._owned(db, job_id, token)
            db.execute('UPDATE description_jobs SET phase=? WHERE id=?', (phase,job_id))

    @sanitized
    def stage_result(self, job_id, token, result):
        with self.store._mutation(None) as db:
            row = self._owned(db, job_id, token)
            job = checked_job(db, row)
            validate_result(result, image=job['image'], profile=job['profile'])
            require(current_profile() == job['profile'], 'Description producer changed.', 'identity_changed')
            image = job['image']
            read_bytes(self.store.root/'blobs'/(image['input_sha256']+'.bin'), MAX_IMAGE, image['input_sha256'])
            raw = canonical(result)
            require(row['error'] is None and (row['result_json'] is None or row['result_json'] == raw),
                    'Description candidate conflict.', 'conflict')
            db.execute("UPDATE description_jobs SET result_json=?,phase='finalizing' WHERE id=?", (raw,job_id))

    @sanitized
    def stage_error(self, job_id, token, error):
        require(type(error) is str and error in ERRORS, 'Invalid description error.')
        with self.store._mutation(None) as db:
            row = self._owned(db, job_id, token)
            require(row['result_json'] is None and row['error'] in (None,error),
                    'Description outcome conflict.', 'conflict')
            db.execute("UPDATE description_jobs SET error=?,phase='finalizing' WHERE id=?", (error,job_id))

    @sanitized
    def request_stop(self, job_id, reason):
        require(reason in ('cancelled','timeout','process_interrupted'), 'Invalid description stop.')
        with self.store._mutation(None) as db:
            row = job_row(db, job_id); checked_job(db, row)
            if row['status'] not in TERMINAL and row['stop_reason'] is None:
                db.execute("UPDATE description_jobs SET stop_reason=?,cancel_requested=?,token=NULL,phase='stopping' WHERE id=?",
                           (reason,int(reason == 'cancelled'),job_id))
            return checked_job(db, job_row(db, job_id))

    @sanitized
    def finish_after_reap(self, job_id, status, error=None):
        require(status in TERMINAL and error in (None,*ERRORS), 'Invalid description terminal state.')
        with self.store._mutation(None) as db:
            row = job_row(db, job_id); job = checked_job(db, row)
            if row['status'] in TERMINAL:
                require(row['status'] == status and row['error'] == error, 'Description terminal conflict.', 'conflict')
                return job
            if row['stop_reason'] is not None:
                wanted = 'cancelled' if row['stop_reason'] == 'cancelled' else 'failed' if row['stop_reason'] == 'timeout' else 'interrupted'
                require(status == wanted and error == row['stop_reason'], 'Description stop outcome differs.', 'conflict')
            if status == 'completed':
                require(row['result_json'] is not None and row['error'] is None and error is None,
                        'Description has no successful candidate.', 'integrity')
                require(current_profile() == job['profile'], 'Description producer changed.', 'identity_changed')
                image = job['image']
                read_bytes(self.store.root/'blobs'/(image['input_sha256']+'.bin'), MAX_IMAGE, image['input_sha256'])
            else:
                require(error is not None, 'Description terminal reason required.')
            db.execute("""UPDATE description_jobs SET status=?,phase='terminal',error=?,token=NULL,
                reserved_bytes=0,finished_at=? WHERE id=?""", (status,error,now(),job_id))
            return checked_job(db, job_row(db, job_id))

    @sanitized
    def interrupt_on_startup(self):
        with self.store._mutation(None) as db: interrupt_descriptions(db)
