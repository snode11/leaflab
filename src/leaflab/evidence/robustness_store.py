"""Additive, durable robustness attempts. Never changes labels or crop histories."""
import hashlib
import json
import re
import uuid

from leaflab.inference.contracts import LABELS, PredictionResult, canonical
from leaflab.storage.errors import StorageError, require, sanitized
from leaflab.storage.store import identifier, now

RESERVATION = 1024**2
STATES = ('queued', 'running', 'completed', 'failed', 'interrupted')
ERRORS = ('runtime_failure', 'worker_failure', 'identity_changed', 'invalid_image', 'process_interrupted')
TABLES = {
    'robust_runs': 'CREATE TABLE robust_runs (id TEXT PRIMARY KEY,command_id TEXT NOT NULL UNIQUE,item_id TEXT NOT NULL,model_id TEXT NOT NULL,transform_json TEXT NOT NULL,input_sha256 TEXT NOT NULL,snapshot_json TEXT NOT NULL,status TEXT NOT NULL,result_json TEXT,error TEXT,reserved_bytes INTEGER NOT NULL,created_at TEXT NOT NULL,updated_at TEXT NOT NULL)',
    'robust_events': 'CREATE TABLE robust_events (id TEXT PRIMARY KEY,run_id TEXT NOT NULL REFERENCES robust_runs(id),status TEXT NOT NULL,error TEXT,created_at TEXT NOT NULL)',
}


def transform_value(value):
    from .robustness import validate_transform
    return validate_transform(value)


def admit_source(collection, item_id):
    """Metadata membership plus exact retained source bytes, before preview/queue."""
    identifier(item_id)
    item = collection.get_item(item_id)
    require(item.get('split') == 'train' and item.get('source') != 'saved_case'
            and item.get('provenance', {}).get('kind') == 'admitted_source',
            'Robustness runs use admitted source-training images only.')
    data = collection.read_image(item_id)
    require(hashlib.sha256(data).hexdigest() == item['image_sha256'],
            'Source image identity changed.', 'integrity')
    return item, data


def unpack(row):
    result = dict(row)
    result['transform'] = json.loads(result.pop('transform_json'))
    result['result'] = json.loads(result.pop('result_json')) if row['result_json'] is not None else None
    result.pop('snapshot_json'); result.pop('reserved_bytes')
    return result


def checked_result(run, value):
    from leaflab.storage.validation import sha
    require(type(value) is dict and set(value) == {'schema_version', 'model', 'input_sha256',
            'transform', 'original', 'transformed', 'changed', 'limitations'},
            'Invalid robustness result shape.', 'integrity')
    require(type(value['schema_version']) is int and value['schema_version'] == 1
            and value['model'] == run['model_id'] and value['input_sha256'] == run['input_sha256']
            and transform_value(value['transform']) == run['transform'],
            'Robustness result identity differs.', 'integrity')
    require(type(value['limitations']) is list and len(value['limitations']) <= 32
            and all(type(v) is str and len(v) <= 4096 for v in value['limitations']),
            'Invalid robustness limitations.', 'integrity')
    predictions = []
    for key in ('original', 'transformed'):
        pair = value[key]
        require(type(pair) is dict and set(pair) == {'view', 'prediction'}, 'Invalid pair.', 'integrity')
        view, pred = pair['view'], pair['prediction']
        require(type(view) is dict and set(view) == {'kind', 'transform', 'width', 'height',
                'pixel_sha256', 'encoded_sha256'}, 'Invalid view.', 'integrity')
        require(view['kind'] == ('original' if key == 'original' else run['transform']['kind'])
                and view['transform'] == (None if key == 'original' else run['transform'])
                and all(type(view[k]) is int and view[k] > 0 for k in ('width', 'height'))
                and view['width'] * view['height'] <= 20_000_000,
                'Robustness view differs.', 'integrity')
        sha(view['pixel_sha256']); sha(view['encoded_sha256'])
        if key == 'original':
            require(view['encoded_sha256'] == run['input_sha256'], 'Original input differs.', 'integrity')
        require(type(pred) is dict and pred.get('model') == run['model_id']
                and pred.get('image_sha256') == view['encoded_sha256'], 'Pair identity differs.', 'integrity')
        try:
            checked = PredictionResult(pred['model'], pred['image_sha256'], pred['status'],
                tuple(pred['probabilities']) if type(pred.get('probabilities')) is list else None,
                pred.get('predicted_label'), canonical(pred['identity']) if pred.get('identity') is not None else None,
                pred.get('error'))
        except (KeyError, TypeError, ValueError, RuntimeError):
            raise StorageError('Invalid robustness prediction.', 'integrity') from None
        require(checked.to_dict() == pred, 'Noncanonical prediction.', 'integrity')
        predictions.append(pred)
    success = all(p['status'] == 'success' for p in predictions)
    if success:
        require(predictions[0]['identity'] == predictions[1]['identity'], 'Pair model recipe changed.', 'integrity')
        require(type(value['changed']) is bool and value['changed'] ==
                (predictions[0]['predicted_label'] != predictions[1]['predicted_label']),
                'Stability flag differs from predictions.', 'integrity')
    else:
        require(value['changed'] is None, 'Failed pair cannot imply stability.', 'integrity')
    raw = canonical(value)
    require(len(raw.encode()) <= RESERVATION//2, 'Robustness result exceeds bound.', 'size_limit')
    return raw, success


def event(connection, run_id, status, error=None):
    connection.execute('INSERT INTO robust_events VALUES(?,?,?,?,?)',
                       (uuid.uuid4().hex, run_id, status, error, now()))


def interrupt_robustness(connection):
    rows = connection.execute("SELECT id FROM robust_runs WHERE status IN ('queued','running')").fetchall()
    for row in rows:
        connection.execute("UPDATE robust_runs SET status='interrupted',error='process_interrupted',reserved_bytes=0,updated_at=? WHERE id=?", (now(), row['id']))
        event(connection, row['id'], 'interrupted', 'process_interrupted')
    return len(rows)


class RobustnessStore:
    @sanitized
    def __init__(self, store, collection):
        self.store, self.collection = store, collection
        with store._mutation() as c:
            for name, sql in TABLES.items():
                existing = c.execute('SELECT sql FROM sqlite_master WHERE name=?', (name,)).fetchone()
                if existing is None: c.execute(sql)
                else: require(existing['sql'] == sql, 'Robustness schema conflicts.', 'schema_error')

    def _read(self, sql, args=()):
        c = self.store.connect()
        try: return c.execute(sql, args).fetchall()
        finally: c.close()

    @sanitized
    def find_command(self, command_id):
        require(type(command_id) is str and re.fullmatch('[A-Za-z0-9_-]{1,128}', command_id),
                'Invalid command identity.')
        rows = self._read('SELECT * FROM robust_runs WHERE command_id=?', (command_id,))
        return unpack(rows[0]) if rows else None

    @sanitized
    def create_run(self, *, command_id, item_id, model_id, transform):
        existing = self.find_command(command_id)
        identifier(item_id)
        require(type(model_id) is str and model_id in ('compact', 'dino'), 'Invalid model.')
        transform = transform_value(transform)
        if existing:
            require(all(existing[k] == v for k, v in dict(item_id=item_id, model_id=model_id,
                    transform=transform).items()), 'Command identity conflicts.', 'conflict')
            return existing
        snapshot, _ = admit_source(self.collection, item_id)
        with self.store._mutation(RESERVATION) as c:
            # Controller serializes callers; unique command constraint also prevents duplicate publication.
            run_id, stamp = uuid.uuid4().hex, now()
            c.execute('INSERT INTO robust_runs VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)',
                (run_id, command_id, item_id, model_id, canonical(transform), snapshot['image_sha256'],
                 canonical(snapshot), 'queued', None, None, RESERVATION, stamp, stamp))
            event(c, run_id, 'queued')
        return self.get_run(run_id)

    @sanitized
    def get_run(self, run_id):
        identifier(run_id)
        rows = self._read('SELECT * FROM robust_runs WHERE id=?', (run_id,))
        require(rows, 'Robustness attempt was not found.', 'not_found')
        return unpack(rows[0])

    @sanitized
    def list_runs(self, item_id=None):
        if item_id is not None: identifier(item_id)
        return [unpack(r) for r in self._read('SELECT * FROM robust_runs' +
            (' WHERE item_id=?' if item_id is not None else '') + ' ORDER BY rowid',
            (item_id,) if item_id is not None else ())]

    @sanitized
    def page_runs(self, item_id=None, *, offset=0, limit=50):
        if item_id is not None: identifier(item_id)
        require(type(offset) is int and offset >= 0 and type(limit) is int and 1 <= limit <= 100,
                'Invalid robustness page bounds.')
        where = ' WHERE item_id=?' if item_id is not None else ''
        args = (item_id,) if item_id is not None else ()
        total = self._read('SELECT COUNT(*) FROM robust_runs'+where, args)[0][0]
        rows = self._read('SELECT * FROM robust_runs'+where+' ORDER BY rowid LIMIT ? OFFSET ?', args+(limit,offset))
        return dict(runs=[unpack(r) for r in rows], total=total, offset=offset, limit=limit,
                    has_more=offset+limit<total)

    @sanitized
    def snapshot(self, run_id):
        identifier(run_id)
        rows = self._read('SELECT snapshot_json FROM robust_runs WHERE id=?', (run_id,))
        require(rows, 'Robustness attempt was not found.', 'not_found')
        return json.loads(rows[0]['snapshot_json'])

    @sanitized
    def start_run(self, run_id):
        identifier(run_id)
        with self.store._mutation(None) as c:
            row = c.execute('SELECT status FROM robust_runs WHERE id=?', (run_id,)).fetchone()
            require(row is not None and row['status'] == 'queued', 'Attempt is not queued.', 'conflict')
            c.execute("UPDATE robust_runs SET status='running',updated_at=? WHERE id=?", (now(), run_id))
            event(c, run_id, 'running')
        return self.get_run(run_id)

    @sanitized
    def finish_run(self, run_id, result):
        identifier(run_id)
        with self.store._mutation(None) as c:
            row = c.execute('SELECT * FROM robust_runs WHERE id=?', (run_id,)).fetchone()
            require(row is not None and row['status'] == 'running', 'Attempt is not running.', 'conflict')
            raw, success = checked_result(unpack(row), result)
            status, error = ('completed', None) if success else ('failed', 'invalid_image')
            c.execute('UPDATE robust_runs SET status=?,result_json=?,error=?,reserved_bytes=0,updated_at=? WHERE id=?',
                      (status, raw, error, now(), run_id))
            event(c, run_id, status, error)
        return self.get_run(run_id)

    @sanitized
    def fail_run(self, run_id, error):
        identifier(run_id)
        require(type(error) is str and error in ERRORS, 'Use a closed robustness failure code.')
        state = 'interrupted' if error == 'process_interrupted' else 'failed'
        with self.store._mutation(None) as c:
            row = c.execute('SELECT status FROM robust_runs WHERE id=?', (run_id,)).fetchone()
            require(row is not None and row['status'] in ('queued', 'running'), 'Attempt is terminal.', 'conflict')
            c.execute('UPDATE robust_runs SET status=?,error=?,reserved_bytes=0,updated_at=? WHERE id=?',
                      (state, error, now(), run_id))
            event(c, run_id, state, error)
        return self.get_run(run_id)

    @sanitized
    def recover_runs(self):
        with self.store._mutation(None) as c: return interrupt_robustness(c)


def validate_robustness(connection):
    """Backup validation runs only after an exact code-owned schema comparison."""
    from leaflab.storage.validation import strict_json, sha
    runs = {}
    for row in connection.execute('SELECT * FROM robust_runs'):
        identifier(row['id']); identifier(row['item_id']); sha(row['input_sha256'])
        require(type(row['command_id']) is str and re.fullmatch('[A-Za-z0-9_-]{1,128}', row['command_id'])
                and row['model_id'] in ('compact', 'dino') and row['status'] in STATES,
                'Invalid saved robustness attempt.', 'invalid_backup')
        snap = strict_json(row['snapshot_json'])
        require(type(snap) is dict and snap.get('id') == row['item_id']
                and snap.get('image_sha256') == row['input_sha256'] and snap.get('split') == 'train'
                and snap.get('dataset_label') in LABELS and snap.get('source') != 'saved_case'
                and snap.get('provenance', {}).get('kind') == 'admitted_source',
                'Invalid robustness source authority.', 'invalid_backup')
        transform = transform_value(strict_json(row['transform_json']))
        require(canonical(transform) == row['transform_json'], 'Noncanonical transform.', 'invalid_backup')
        require(row['reserved_bytes'] == (RESERVATION if row['status'] in ('queued','running') else 0),
                'Invalid robustness reservation.', 'invalid_backup')
        run = unpack(row)
        if row['result_json'] is not None:
            raw, success = checked_result(run, strict_json(row['result_json']))
            require(raw == row['result_json'] and (row['status'], row['error']) ==
                    (('completed', None) if success else ('failed', 'invalid_image')),
                    'Invalid robustness outcome.', 'invalid_backup')
        else:
            require(row['status'] != 'completed' and
                    (row['error'] in ERRORS if row['status'] in ('failed','interrupted') else row['error'] is None),
                    'Invalid failed/pending robustness outcome.', 'invalid_backup')
        runs[row['id']] = run
    sequences = {key: [] for key in runs}
    for row in connection.execute('SELECT * FROM robust_events ORDER BY rowid'):
        identifier(row['id'])
        require(row['run_id'] in runs and row['status'] in STATES
                and (row['error'] is None or row['error'] in ERRORS), 'Invalid robustness event.', 'invalid_backup')
        sequences[row['run_id']].append((row['status'], row['error']))
    for key, run in runs.items():
        seq = sequences[key]
        valid = [[('queued', None)]]
        valid.append([('queued', None), ('running', None)])
        for terminal in ('failed','interrupted','completed'):
            if run['status'] == terminal:
                end = [(terminal, run['error'])]
                valid.append([('queued', None), ('running', None)] + end)
                if terminal != 'completed': valid.append([('queued', None)] + end)
        require(seq in valid and seq[-1] == (run['status'], run['error']),
                'Robustness event history differs.', 'invalid_backup')
