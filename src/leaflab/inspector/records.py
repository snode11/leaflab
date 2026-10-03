"""Immutable, canonical report snapshots; current source files are not required."""
import json
import re
import uuid
from datetime import datetime

from leaflab.storage.errors import require, sanitized
from leaflab.storage.store import identifier, now, DB_MARGIN

MAX_SNAPSHOT = 8*1024**2
DEFAULT_TITLE = 'Qwen 4B · before and after fine-tuning'
TABLES = {'inspector_reports': 'CREATE TABLE inspector_reports (id TEXT PRIMARY KEY,command_id TEXT NOT NULL UNIQUE,title TEXT NOT NULL,created_at TEXT NOT NULL,view_json TEXT NOT NULL,snapshot_json TEXT NOT NULL)'}


def validate_snapshot(value):
    from .contracts import validate_snapshot as validate
    validate(value)


def canonical(value, maximum=MAX_SNAPSHOT):
    raw = json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False, allow_nan=False)
    require(len(raw.encode('utf-8')) <= maximum, 'Inspector snapshot exceeds its size bound.', 'size_limit')
    return raw


def parse(raw, maximum=MAX_SNAPSHOT):
    require(type(raw) is str and len(raw.encode('utf-8')) <= maximum, 'Invalid report payload.', 'integrity')
    value = json.loads(raw)
    require(canonical(value, maximum) == raw, 'Report payload is not canonical.', 'integrity')
    return value


def command(value):
    require(type(value) is str and re.fullmatch('[A-Za-z0-9_-]{1,128}', value), 'Invalid save command.')
    return value


def case_identifier(value):
    from .contracts import identity_text
    identity_text(value)
    return value


def bounded_text(value, limit):
    require(type(value) is str and len(value) <= limit and not any(ord(c) < 32 for c in value),
            'Report text is invalid or too long.')
    value.encode('utf-8')
    return value


def validate_view(view, snapshot=None):
    require(type(view) is dict and set(view) == {'source_id', 'outcome', 'label_id', 'query', 'selected_ids'},
            'Closed report view fields required.')
    for key in ('source_id', 'outcome', 'label_id'):
        bounded_text(view[key], 128)
    bounded_text(view['query'], 128)
    require(view['outcome'] in ('', 'improved', 'regressed', 'still_correct', 'still_incorrect', 'unresolved'),
            'Unknown outcome filter.')
    ids = view['selected_ids']
    require(type(ids) is list and len(ids) <= 24 and all(type(x) is str for x in ids)
            and len(set(ids)) == len(ids), 'Select at most 24 distinct examples.')
    for value in ids:
        case_identifier(value)
    if snapshot is not None:
        require(view['source_id'] in ('', *[s['source_id'] for s in snapshot['sources']])
                and view['label_id'] in ('', *snapshot['labels'])
                and set(ids) <= {r['image_id'] for r in snapshot['rows']},
                'Report view differs from the admitted population.')
    return view


def default_view():
    return dict(source_id='plantcity', outcome='', label_id='', query='', selected_ids=[])


def validate_report(report):
    require(type(report) is dict and set(report) == {'id', 'command_id', 'title', 'created_at', 'view', 'snapshot'},
            'Invalid saved report.', 'integrity')
    identifier(report['id']); command(report['command_id']); bounded_text(report['title'], 120)
    require(bool(report['title'].strip()), 'Saved report title is empty.', 'integrity')
    stamp = report['created_at']
    require(type(stamp) is str and stamp.endswith('Z') and datetime.fromisoformat(stamp[:-1]+'+00:00').tzinfo is not None,
            'Invalid report timestamp.', 'integrity')
    canonical(report['snapshot']); validate_snapshot(report['snapshot'])
    validate_view(report['view'], report['snapshot'])


def row_report(row):
    report = {k: row[k] for k in ('id', 'command_id', 'title', 'created_at')}
    report.update(view=parse(row['view_json'], 16384), snapshot=parse(row['snapshot_json']))
    validate_report(report)
    return report


def validate_inspector(connection):
    for row in connection.execute('SELECT * FROM inspector_reports'):
        row_report(row)


class InspectorRecords:
    def __init__(self, store):
        self.store = store
        db = store.connect()
        try:
            present = db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='inspector_reports'").fetchone()
        finally:
            db.close()
        if present:
            return  # Existing reports remain readable even when writes are refused.
        with store._mutation() as db:
            for sql in TABLES.values():
                db.execute(sql.replace('CREATE TABLE ', 'CREATE TABLE IF NOT EXISTS ', 1))

    @sanitized
    def _read(self, where='', values=(), many=False):
        db = self.store.connect()
        try:
            db.execute('PRAGMA query_only=ON'); db.execute('BEGIN')
            rows = db.execute('SELECT * FROM inspector_reports '+where+' ORDER BY created_at DESC,id', values).fetchall()
            if many:
                return [row_report(row) for row in rows]
            require(bool(rows), 'Report was not found.', 'not_found')
            return row_report(rows[0])
        finally:
            db.close()

    def get(self, report_id):
        identifier(report_id)
        return self._read('WHERE id=?', (report_id,))

    def get_by_command(self, command_id):
        command(command_id)
        return self._read('WHERE command_id=?', (command_id,))

    def list(self):
        return [{k: r[k] for k in ('id', 'title', 'created_at')} | {'pair_id': r['snapshot']['pair_id']}
                for r in self._read(many=True)]

    @sanitized
    def save(self, command_id, snapshot, *, title='', view=None):
        command(command_id); bounded_text(title, 120)
        title = title if title.strip() else DEFAULT_TITLE
        view = default_view() if view is None else view
        validate_view(view)
        view_json = canonical(view, 16384)
        # Do not need current evidence/capacity to recover a completed save.
        with self.store._mutation(None) as db:
            prior = db.execute('SELECT * FROM inspector_reports WHERE command_id=?', (command_id,)).fetchone()
            if prior:
                require(prior['title'] == title and prior['view_json'] == view_json,
                        'Save command conflicts with its original request.', 'integrity')
                return row_report(prior)
            snapshot_json = canonical(snapshot)
            validate_snapshot(snapshot); validate_view(view, snapshot)
            self.store._capacity(db, len(snapshot_json.encode()) + len(view_json.encode()) + DB_MARGIN)
            report_id, stamp = uuid.uuid4().hex, now()
            db.execute('INSERT INTO inspector_reports VALUES(?,?,?,?,?,?)',
                       (report_id, command_id, title, stamp, view_json, snapshot_json))
        return self.get(report_id)
