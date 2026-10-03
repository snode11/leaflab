"""Transactional test attempts and independently retained original references."""
import hashlib
import json
import math
import re
import uuid
from datetime import datetime

from leaflab.storage.errors import require, sanitized
from leaflab.storage.images import inspect_image, MAX_IMAGE
from leaflab.storage.files import read_bytes
from leaflab.storage.store import identifier, text, now, DB_MARGIN
from .schema import TABLES

TERMINAL = ('completed','completed_with_errors','failed','cancelled','interrupted')
RESERVATIONS = {'specialist':8*1024**2, 'qwen':1024**2}
TIMINGS = ('preparation','compact_setup','dino_setup')


def checked_timing(phase, seconds):
    require(phase in TIMINGS and type(seconds) in (int,float) and math.isfinite(seconds)
            and 0 <= seconds <= 300, 'Invalid phase timing.', 'integrity')


def event(db, run_id, kind):
    db.execute('INSERT INTO bench_events VALUES(?,?,?,?)', (uuid.uuid4().hex,run_id,kind,now()))


def step_key(step):
    return tuple(step[k] for k in ('image_id','model_id','view_id'))


def workload(request, images):
    from .contracts import VIEW_IDS
    views = VIEW_IDS if request['kind'] == 'specialist' else ('original',)
    return [(i['image_id'],m['model_id'],v) for m in request['models'] for i in images for v in views]


def blank_step(key, status='pending'):
    return dict(zip(('image_id','model_id','view_id'),key), status=status,prediction=None,
                view=None,error=None,elapsed_seconds=0.)


def consistent_steps(steps):
    identities, views, pixels = {}, {}, {}
    for step in steps:
        view, prediction = step['view'], step['prediction']
        if view:
            key = (step['image_id'],step['view_id'])
            require(key not in views or views[key] == view, 'View identity changed between models.', 'integrity')
            views[key] = view
            if step['view_id'] == 'original':
                require(view['encoded_sha256'] == view['original_sha256'], 'Original bytes differ.', 'integrity')
            if step['view_id'] in ('original','encoding_control'):
                rgb = (view['rgb_sha256'],view['width'],view['height'])
                require(step['image_id'] not in pixels or pixels[step['image_id']] == rgb,
                        'Original and encoding-control pixels differ.', 'integrity')
                pixels[step['image_id']] = rgb
        if prediction and prediction.get('identity'):
            model = step['model_id']
            require(model not in identities or identities[model] == prediction['identity'],
                    'Model identity changed during this run.', 'integrity')
            identities[model] = prediction['identity']


def run_row(db, run_id):
    identifier(run_id)
    row = db.execute('SELECT * FROM bench_runs WHERE id=?', (run_id,)).fetchone()
    require(row is not None, 'Test run not found.', 'not_found')
    return row


def _public_run(db, row, children=True):
    from .contracts import validate_request, validate_binding
    request = validate_request(parse(row['request_json']))
    require(hashlib.sha256(row['request_json'].encode()).hexdigest() == row['request_sha256'],
            'Saved request identity differs.', 'integrity')
    images = parse(row['images_json'])
    require(type(images) is list and [i['image_id'] for i in images] == request['image_ids'],
            'Saved input order differs.', 'integrity')
    for position,image in enumerate(images):
        checked_image(image)
        require(image['position'] == position, 'Saved input position differs.', 'integrity')
    rows = db.execute('SELECT * FROM bench_steps WHERE run_id=? ORDER BY position', (row['id'],)).fetchall()
    expected = workload(request, images)
    require(len(rows) == len(expected) and [r['position'] for r in rows] == list(range(len(expected))),
            'Saved workload differs.', 'integrity')
    steps = []
    for item,key in zip(rows,expected):
        step = parse(item['step_json'],64*1024)
        require(step_key(step) == key and type(item['attempted']) is int and item['attempted'] in (0,1),
                'Saved step identity differs.', 'integrity')
        if step['status'] in ('valid','failed'):
            validate_binding(step,request,images)
            require(item['attempted'] == 1, 'Completed step was not attempted.', 'integrity')
        else:
            require(step['status'] in ('pending','running','cancelled','unattempted')
                    and step == blank_step(key,step['status']), 'Invalid unfinished step.', 'integrity')
        steps.append(step)
    consistent_steps(steps)
    counts = {name:sum(s['status'] == name for s in steps) for name in ('valid','failed','cancelled','unattempted')}
    counts.update(requested=len(steps),attempted=sum(r['attempted'] for r in rows))
    status = row['status']
    require(status in ('queued','running',*TERMINAL) and row['cancel_requested'] in (0,1)
            and row['reserved_bytes'] == (0 if status in TERMINAL else RESERVATIONS[request['kind']]),
            'Invalid run lifecycle or reservation.', 'integrity')
    if status in TERMINAL:
        require(sum(counts[k] for k in ('valid','failed','cancelled','unattempted')) == len(steps),
                'Terminal workload is incomplete.', 'integrity')
    elapsed = 0.
    if row['started_at'] and row['finished_at']:
        elapsed = max(0.,(datetime.fromisoformat(row['finished_at'].replace('Z','+00:00'))-
                         datetime.fromisoformat(row['started_at'].replace('Z','+00:00'))).total_seconds())
    result = dict(id=row['id'],command_id=row['command_id'],kind=request['kind'],
                  parent_run_id=request['parent_run_id'],status=status,phase=row['phase'],title=row['title'],
                  suite_id=request['suite_id'],images=images,models=[m['model_id'] for m in request['models']],
                  steps=steps,counts=counts,children=[],cancel_requested=bool(row['cancel_requested']),
                  created_at=row['created_at'],started_at=row['started_at'],finished_at=row['finished_at'],
                  elapsed_seconds=elapsed,error=row['error'])
    timings = {}
    for timing in db.execute('SELECT phase,seconds FROM bench_timings WHERE run_id=? ORDER BY phase', (row['id'],)):
        checked_timing(timing['phase'],timing['seconds'])
        timings[timing['phase']] = timing['seconds']
    result.update(timings=timings,timing_note='first_call_includes_model_load')
    if children:
        for child in db.execute('SELECT * FROM bench_runs ORDER BY created_at,id'):
            if parse(child['request_json'])['parent_run_id'] == row['id']:
                result['children'].append(_public_run(db,child,False))
    return result


def _finish(db, row, status, error):
    for item in db.execute('SELECT * FROM bench_steps WHERE run_id=?', (row['id'],)).fetchall():
        step = parse(item['step_json'])
        if step['status'] in ('pending','running'):
            state = 'cancelled' if item['attempted'] and status == 'cancelled' else 'unattempted'
            if item['attempted'] and status != 'cancelled':
                step.update(status='failed',error=error or 'process_interrupted')
            else:
                step = blank_step(step_key(step),state)
            db.execute('UPDATE bench_steps SET step_json=? WHERE run_id=? AND position=?',
                       (canonical(step),row['id'],item['position']))
    db.execute("UPDATE bench_runs SET status=?,phase='terminal',token=NULL,reserved_bytes=0,finished_at=?,error=? WHERE id=?",
               (status,now(),error,row['id']))
    event(db,row['id'],status)


def interrupt_testbench(db):
    for row in db.execute("SELECT * FROM bench_runs WHERE status IN ('queued','running')").fetchall():
        _finish(db,row,'interrupted','process_interrupted')


def validate_testbench(db):
    """Validate all saved associations and return exact backup blob membership."""
    from .contracts import ERRORS
    required, images, batches = {}, {}, {}
    for row in db.execute('SELECT * FROM bench_batches'):
        command(row['batch_id']); identifier(row['case_id'])
        batches[row['batch_id']] = row['case_id']
    for row in db.execute('SELECT * FROM bench_images'):
        image = checked_image(parse(row['image_json']))
        require(image['image_id'] == row['image_id'] and batches.get(row['batch_id']) == row['case_id'],
                'Saved image ownership differs.', 'integrity')
        digest(row['preview_sha256'])
        required['blobs/'+image['original_sha256']+'.bin'] = image['original_sha256']
        required['previews/'+row['preview_sha256']+'.jpg'] = row['preview_sha256']
        images[row['image_id']] = (row,image)
    for batch in batches:
        positions = sorted(i['position'] for row,i in images.values() if row['batch_id'] == batch)
        require(1 <= len(positions) <= 8 and positions == list(range(len(positions))),
                'Invalid saved batch membership.', 'integrity')
    imported = set()
    for row in db.execute('SELECT * FROM bench_imports'):
        command(row['command_id'])
        request,response = parse(row['request_json']),parse(row['response_json'])
        require(type(request) is dict and set(request) == {'batch_id','samples','items'}
                and type(request['samples']) is bool and request['batch_id'] in batches,
                'Invalid saved import request.', 'integrity')
        fields = {'case_id','images'} if request['samples'] else {'case_id','image'}
        require(type(response) is dict and set(response) == fields
                and response['case_id'] == batches[request['batch_id']], 'Invalid import association.', 'integrity')
        admitted = response['images'] if request['samples'] else [response['image']]
        require(type(admitted) is list and type(request['items']) is list
                and 1 <= len(admitted) <= 8 and len(admitted) == len(request['items']), 'Invalid import count.', 'integrity')
        for item,image in zip(request['items'],admitted):
            checked_image(image)
            require(type(item) is dict and set(item) == {'original_sha256','filename','source_item_id'},
                    'Invalid saved import item.', 'integrity')
            text(item['filename'],1024)
            require(image['image_id'] in images and images[image['image_id']][1] == image
                    and images[image['image_id']][0]['batch_id'] == request['batch_id']
                    and item['original_sha256'] == image['original_sha256']
                    and item['source_item_id'] == image['source_item_id']
                    and request['samples'] == (image['origin'] == 'source_sample')
                    and image['image_id'] not in imported, 'Import provenance differs.', 'integrity')
            imported.add(image['image_id'])
    require(imported == set(images), 'Orphan bench original.', 'integrity')
    runs = {}
    for row in db.execute('SELECT * FROM bench_runs'):
        identifier(row['id']); command(row['command_id']); text(row['title'],256,False)
        result = _public_run(db,row,False); request = parse(row['request_json'])
        require(row['error'] is None or row['error'] in ERRORS, 'Invalid run error.', 'integrity')
        require(row['phase'] in ('queued','preparing','loading','predicting','finalizing','terminal'),
                'Invalid run phase.', 'integrity')
        terminal = row['status'] in TERMINAL
        require((row['phase'] == 'terminal') == terminal
                and (row['finished_at'] is not None) == terminal
                and (row['token'] is not None) == (row['status'] == 'running'), 'Invalid lifecycle identity.', 'integrity')
        for key in ('created_at','started_at','finished_at'):
            if row[key] is not None:
                require(type(row[key]) is str and row[key].endswith('Z') and
                        datetime.fromisoformat(row[key].replace('Z','+00:00')).tzinfo is not None,
                        'Invalid timestamp.', 'integrity')
        for image in result['images']:
            require(image['image_id'] in images, 'Run original is absent.', 'integrity')
            source,original = images[image['image_id']]
            require(source['case_id'] == request['case_id'] and
                    dict(image,position=original['position']) == original, 'Run original differs.', 'integrity')
        if row['status'] == 'completed':
            require(result['counts']['valid'] == result['counts']['requested'], 'False completion.', 'integrity')
        if row['status'] == 'completed_with_errors':
            require(result['counts']['failed'] > 0 and result['counts']['valid']+result['counts']['failed']
                    == result['counts']['requested'], 'False partial completion.', 'integrity')
        runs[row['id']] = result
    for run in runs.values():
        if run['parent_run_id'] is not None:
            parent = runs.get(run['parent_run_id'])
            require(parent is not None and parent['kind'] == 'specialist' and run['kind'] == 'qwen'
                    and any(dict(i,position=0) == run['images'][0] for i in parent['images']),
                    'Invalid child linkage.', 'integrity')
    for row in db.execute('SELECT * FROM bench_events'):
        identifier(row['id'])
        require(row['run_id'] in runs and row['kind'] in ('queued','running','step_committed','cancel_requested',*TERMINAL),
                'Invalid lifecycle event.', 'integrity')
    return required


def canonical(value, maximum=1024**2):
    raw = json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False, allow_nan=False)
    require(len(raw.encode('utf8')) <= maximum, 'Test record exceeds its bound.', 'size_limit')
    return raw


def parse(raw, maximum=1024**2):
    require(type(raw) is str, 'Invalid saved test record.', 'integrity')
    value = json.loads(raw)
    require(canonical(value, maximum) == raw, 'Noncanonical saved test record.', 'integrity')
    return value


def command(value):
    require(type(value) is str and re.fullmatch(r'[A-Za-z0-9_-]{1,128}', value), 'Invalid command identity.')
    return value


def digest(value):
    require(type(value) is str and re.fullmatch('[0-9a-f]{64}', value), 'Invalid digest.', 'integrity')
    return value


def checked_image(value):
    require(type(value) is dict and set(value) == {'image_id','position','origin','source_item_id',
            'original_sha256','media_type','width','height'}, 'Invalid bench image.', 'integrity')
    identifier(value['image_id']); digest(value['original_sha256'])
    require(type(value['position']) is int and 0 <= value['position'] < 8
            and value['origin'] in ('user_upload','source_sample')
            and value['media_type'] in ('image/jpeg','image/png','image/webp')
            and all(type(value[k]) is int and value[k] > 0 for k in ('width','height'))
            and value['width']*value['height'] <= 20_000_000, 'Invalid bench image fields.', 'integrity')
    source = value['source_item_id']
    require(source is None if value['origin'] == 'user_upload' else
            type(source) is str and 0 < len(source) <= 256 and not any(ord(c) < 32 for c in source),
            'Invalid source/upload provenance.', 'integrity')
    return value


def referenced_blob(connection, column, sha256):
    if not connection.execute("SELECT 1 FROM sqlite_master WHERE name='bench_images'").fetchone():
        return False
    for row in connection.execute('SELECT image_json,preview_sha256 FROM bench_images'):
        image = checked_image(parse(row['image_json']))
        retained = image['original_sha256'] if column == 'sha256' else row['preview_sha256']
        if retained == sha256:
            return True
    return False


class TestBenchRecords:
    __test__ = False

    def __init__(self, store):
        self.store = store
        db = store.connect()
        try:
            present = db.execute("SELECT 1 FROM sqlite_master WHERE name='bench_images'").fetchone()
        finally:
            db.close()
        if not present:
            with store._mutation() as db:
                for sql in TABLES.values():
                    db.execute(sql.replace('CREATE TABLE ', 'CREATE TABLE IF NOT EXISTS ', 1))

    @sanitized
    def get_image(self, image_id):
        identifier(image_id)
        db = self.store.connect()
        try:
            row = db.execute('SELECT image_json FROM bench_images WHERE image_id=?', (image_id,)).fetchone()
            require(row is not None, 'Bench image not found.', 'not_found')
            return checked_image(parse(row['image_json']))
        finally:
            db.close()

    @sanitized
    def read_original(self, image_id):
        image = self.get_image(image_id)
        return read_bytes(self.store.root/'blobs'/(image['original_sha256']+'.bin'),MAX_IMAGE,image['original_sha256'])

    @sanitized
    def admit_upload(self, command_id, batch_id, data, filename):
        text(filename, 1024)
        return self._admit(command_id, batch_id, [(data, filename, None)], False)

    @sanitized
    def admit_samples(self, command_id, batch_id, samples):
        require(type(samples) is list and 1 <= len(samples) <= 8, 'Choose 1–8 samples.')
        items = []
        for sample in samples:
            require(type(sample) is dict and set(sample) == {'source_item_id','data','source_sha256'},
                    'Invalid sample admission.')
            data = sample['data']
            require(type(data) is bytes and hashlib.sha256(data).hexdigest() == digest(sample['source_sha256']),
                    'Source sample identity changed.', 'integrity')
            source = sample['source_item_id']
            require(type(source) is str and 0 < len(source) <= 256 and not any(ord(c) < 32 for c in source),
                    'Invalid source identity.')
            items.append((data, '', source))
        require(len({x[2] for x in items}) == len(items), 'Duplicate samples.')
        return self._admit(command_id, batch_id, items, True)

    def _admit(self, command_id, batch_id, items, samples):
        command(command_id); command(batch_id)
        for data, _, _ in items:
            require(type(data) is bytes and 0 < len(data) <= MAX_IMAGE, 'Invalid original size.', 'invalid_image')
        request = canonical(dict(batch_id=batch_id, samples=samples, items=[dict(
            original_sha256=hashlib.sha256(data).hexdigest(), filename=name, source_item_id=source)
            for data, name, source in items]))
        # Transaction serializes duplicate admissions and all blob references.
        with self.store._mutation(None) as db:
            prior = db.execute('SELECT * FROM bench_imports WHERE command_id=?', (command_id,)).fetchone()
            if prior:
                require(prior['request_json'] == request, 'Import command conflicts.', 'conflict')
                return parse(prior['response_json'])
            batch = db.execute('SELECT case_id FROM bench_batches WHERE batch_id=?', (batch_id,)).fetchone()
            count = db.execute('SELECT count(*) FROM bench_images WHERE batch_id=?', (batch_id,)).fetchone()[0]
            require(count + len(items) <= 8, 'A batch accepts at most eight images.', 'size_limit')
            prepared = [inspect_image(data) for data, _, _ in items]
            new_blobs = {}
            for item,prepared_image in zip(items,prepared):
                for folder,suffix,data in (('blobs','.bin',item[0]),('previews','.jpg',prepared_image[3])):
                    path = self.store.root/folder/(hashlib.sha256(data).hexdigest()+suffix)
                    if not path.exists():
                        new_blobs[path] = len(data)
            self.store._capacity(db, sum(new_blobs.values()) + DB_MARGIN)
            stamp = now()
            if batch:
                case_id = batch['case_id']; self.store._case(db, case_id, active=True)
            else:
                case_id = uuid.uuid4().hex
                filename = items[0][1].replace('\\','/').rsplit('/',1)[-1]
                display = ''.join(c for c in filename if ord(c) >= 32 and ord(c) != 127).strip()
                display = display.encode('utf8')[:160].decode('utf8',errors='ignore') or 'Image test'
                title = display+' · '+stamp[:10]
                db.execute('INSERT INTO cases VALUES(?,?,?,?,?,?,?,0)',
                           (case_id, title, '', '', '', stamp, stamp))
                db.execute('INSERT INTO bench_batches VALUES(?,?)', (batch_id, case_id))
            images = []
            for offset, ((data, _, source), prepared_image) in enumerate(zip(items, prepared)):
                row = self.store._import_prepared(db, case_id, data, prepared_image)
                image = dict(image_id=row['id'], position=count+offset,
                             origin='source_sample' if samples else 'user_upload', source_item_id=source,
                             original_sha256=row['sha256'], media_type=row['media_type'],
                             width=row['width'], height=row['height'])
                checked_image(image)
                db.execute('INSERT INTO bench_images VALUES(?,?,?,?,?)',
                           (image['image_id'],case_id,batch_id,canonical(image),row['preview_sha256']))
                images.append(image)
            response = dict(case_id=case_id, images=images) if samples else dict(case_id=case_id, image=images[0])
            db.execute('INSERT INTO bench_imports VALUES(?,?,?)', (command_id,request,canonical(response)))
        return response

    @sanitized
    def create(self, command_id, immutable_request):
        from .contracts import validate_request
        command(command_id)
        request = validate_request(immutable_request)
        raw = canonical(request)
        with self.store._mutation(None) as db:
            prior = db.execute('SELECT * FROM bench_runs WHERE command_id=?', (command_id,)).fetchone()
            if prior:
                require(prior['request_json'] == raw, 'Run command conflicts.', 'conflict')
                return _public_run(db,prior)
            self.store._case(db,request['case_id'],active=True)
            images = []
            for position,key in enumerate(request['image_ids']):
                row = db.execute('SELECT * FROM bench_images WHERE image_id=?', (key,)).fetchone()
                require(row is not None and row['case_id'] == request['case_id'], 'Image is outside the selected case.')
                image = dict(checked_image(parse(row['image_json'])),position=position)
                read_bytes(self.store.root/'blobs'/(image['original_sha256']+'.bin'),MAX_IMAGE,image['original_sha256'])
                images.append(image)
            if request['kind'] == 'qwen':
                parent = _public_run(db,run_row(db,request['parent_run_id']))
                require(parent['kind'] == 'specialist' and all(any(dict(p,position=0) == i for p in parent['images']) for i in images),
                        'Qwen must reference the same parent original.', 'integrity')
            amount = RESERVATIONS[request['kind']]
            self.store._capacity(db,amount+DB_MARGIN)
            run_id = uuid.uuid4().hex
            db.execute('INSERT INTO bench_runs VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
                       (run_id,command_id,raw,hashlib.sha256(raw.encode()).hexdigest(),canonical(images),
                        request['title'],'queued','queued',None,0,amount,now(),None,None,None))
            for position,key in enumerate(workload(request,images)):
                db.execute('INSERT INTO bench_steps VALUES(?,?,?,0)', (run_id,position,canonical(blank_step(key))))
            event(db,run_id,'queued')
            return _public_run(db,run_row(db,run_id))

    @sanitized
    def get(self, run_id):
        db = self.store.connect()
        try:
            db.execute('BEGIN')
            return _public_run(db,run_row(db,run_id))
        finally:
            db.close()

    @sanitized
    def get_by_command(self, command_id):
        command(command_id)
        db = self.store.connect()
        try:
            db.execute('BEGIN')
            row = db.execute('SELECT * FROM bench_runs WHERE command_id=?', (command_id,)).fetchone()
            return _public_run(db,row) if row else None
        finally:
            db.close()

    @sanitized
    def list_runs(self, offset=0, limit=20):
        require(type(offset) is int and offset >= 0 and type(limit) is int and 1 <= limit <= 100,
                'Invalid page bounds.')
        db = self.store.connect()
        try:
            db.execute('BEGIN')
            total = db.execute('SELECT count(*) FROM bench_runs').fetchone()[0]
            rows = db.execute('SELECT * FROM bench_runs ORDER BY created_at DESC,id DESC LIMIT ? OFFSET ?', (limit,offset))
            return dict(runs=[_public_run(db,r) for r in rows],total=total,offset=offset,limit=limit)
        finally:
            db.close()

    @sanitized
    def claim(self, run_id):
        with self.store._mutation(None) as db:
            row = run_row(db,run_id)
            require(row['status'] == 'queued' and not row['cancel_requested'], 'Run cannot be claimed.', 'conflict')
            token = uuid.uuid4().hex
            db.execute("UPDATE bench_runs SET token=?,status='running',phase='preparing',started_at=? WHERE id=?",
                       (token,now(),run_id))
            event(db,run_id,'running')
            return token

    def _owned(self, db, run_id, token, allow_cancel=False):
        identifier(token)
        row = run_row(db,run_id)
        require(row['status'] == 'running' and row['token'] == token
                and (allow_cancel or not row['cancel_requested']), 'Stale or cancelled worker.', 'conflict')
        return row

    @sanitized
    def set_phase(self, run_id, worker_token, phase):
        require(phase in ('preparing','loading','predicting','finalizing'), 'Invalid worker phase.')
        with self.store._mutation(None) as db:
            self._owned(db,run_id,worker_token)
            db.execute('UPDATE bench_runs SET phase=? WHERE id=?', (phase,run_id))

    @sanitized
    def record_timing(self, run_id, worker_token, phase, elapsed_seconds):
        checked_timing(phase,elapsed_seconds)
        with self.store._mutation(None) as db:
            self._owned(db,run_id,worker_token)
            previous = db.execute('SELECT seconds FROM bench_timings WHERE run_id=? AND phase=?', (run_id,phase)).fetchone()
            if previous:
                require(previous['seconds'] == elapsed_seconds, 'Phase timing conflicts.', 'conflict')
            else:
                db.execute('INSERT INTO bench_timings VALUES(?,?,?)', (run_id,phase,elapsed_seconds))

    def _step(self, db, run_id, key):
        require(type(key) is tuple and len(key) == 3 and all(type(k) is str for k in key), 'Invalid step key.')
        for row in db.execute('SELECT * FROM bench_steps WHERE run_id=?', (run_id,)):
            if step_key(parse(row['step_json'])) == key:
                return row
        require(False, 'Step is outside the request.', 'integrity')

    @sanitized
    def begin_step(self, run_id, worker_token, step_key):
        with self.store._mutation(None) as db:
            self._owned(db,run_id,worker_token)
            row = self._step(db,run_id,step_key)
            step = parse(row['step_json'])
            require(step['status'] == 'pending', 'Step was already attempted.', 'conflict')
            step['status'] = 'running'
            db.execute('UPDATE bench_steps SET step_json=?,attempted=1 WHERE run_id=? AND position=?',
                       (canonical(step),run_id,row['position']))

    @sanitized
    def append_step(self, run_id, worker_token, step_key, result):
        from .contracts import validate_step, validate_binding
        result = validate_step(result)
        require(tuple(result[k] for k in ('image_id','model_id','view_id')) == step_key,
                'Step result key differs.', 'integrity')
        raw = canonical(result,64*1024)
        with self.store._mutation(None) as db:
            run = self._owned(db,run_id,worker_token)
            public = _public_run(db,run)
            validate_binding(result,parse(run['request_json']),public['images'])
            image = next(i for i in public['images'] if i['image_id'] == result['image_id'])
            read_bytes(self.store.root/'blobs'/(image['original_sha256']+'.bin'),MAX_IMAGE,image['original_sha256'])
            row = self._step(db,run_id,step_key)
            previous = parse(row['step_json'])
            if previous['status'] in ('valid','failed'):
                require(row['step_json'] == raw, 'Committed step conflicts.', 'conflict')
                return
            require(previous['status'] == 'running' and row['attempted'] == 1,
                    'Step must be begun before publication.', 'conflict')
            consistent_steps([s for s in public['steps'] if tuple(s[k] for k in
                             ('image_id','model_id','view_id')) != step_key]+[result])
            db.execute('UPDATE bench_steps SET step_json=? WHERE run_id=? AND position=?',
                       (raw,run_id,row['position']))
            event(db,run_id,'step_committed')

    @sanitized
    def request_cancel(self, run_id):
        with self.store._mutation(None) as db:
            row = run_row(db,run_id)
            if row['status'] not in TERMINAL and not row['cancel_requested']:
                db.execute('UPDATE bench_runs SET cancel_requested=1 WHERE id=?', (run_id,))
                event(db,run_id,'cancel_requested')
            return _public_run(db,run_row(db,run_id))

    @sanitized
    def is_cancel_requested(self, run_id, worker_token):
        db = self.store.connect()
        try:
            return bool(self._owned(db,run_id,worker_token,True)['cancel_requested'])
        finally:
            db.close()

    @sanitized
    def finish_after_reap(self, run_id, status, error=None):
        from .contracts import ERRORS
        require(status in TERMINAL and (error is None or error in ERRORS), 'Invalid terminal state.')
        with self.store._mutation(None) as db:
            row = run_row(db,run_id)
            if row['status'] in TERMINAL:
                require(row['status'] == status and row['error'] == error, 'Terminal result conflicts.', 'conflict')
                return _public_run(db,row)
            public = _public_run(db,row)
            if status in ('completed','completed_with_errors'):
                require(public['counts']['valid']+public['counts']['failed'] == public['counts']['requested'],
                        'Incomplete workload cannot be completed.', 'integrity')
                require((status == 'completed') == (public['counts']['failed'] == 0),
                        'Terminal success disagrees with failures.', 'integrity')
            _finish(db,row,status,error)
            return _public_run(db,run_row(db,run_id))

    @sanitized
    def interrupt_on_startup(self):
        with self.store._mutation(None) as db:
            interrupt_testbench(db)

    @sanitized
    def snapshot(self, run_id):
        db = self.store.connect()
        try:
            db.execute('BEGIN')
            row = run_row(db,run_id)
            return dict(schema_version=1,run=_public_run(db,row),request=parse(row['request_json']),
                        request_sha256=row['request_sha256'])
        finally:
            db.close()

    @sanitized
    def get_import_by_command(self, command_id):
        command(command_id)
        db = self.store.connect()
        try:
            row = db.execute('SELECT response_json FROM bench_imports WHERE command_id=?', (command_id,)).fetchone()
            return parse(row['response_json']) if row else None
        finally:
            db.close()

    @sanitized
    def update_title(self, run_id, title):
        text(title,256,False)
        with self.store._mutation() as db:
            run_row(db,run_id)
            db.execute('UPDATE bench_runs SET title=? WHERE id=?', (title,run_id))
            return _public_run(db,run_row(db,run_id))
