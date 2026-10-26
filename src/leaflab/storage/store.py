"""Durable saved cases and original-byte addressing, independent of model loading."""
from contextlib import contextmanager
from datetime import date, datetime, timezone
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import sqlite3
import uuid

from .errors import StorageError, require, sanitized
from .files import directory, regular, read_bytes, used_bytes, write_blob, sync_directory
from .images import inspect_image, MAX_IMAGE, MAX_PREVIEW
from .schema import SCHEMA

LABELS = ('early_blight', 'late_blight', 'leaf_mold')
DB_MARGIN = 256 * 1024


def now():
    return datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z')


def identifier(value):
    require(type(value) is str and re.fullmatch('[0-9a-f]{32}', value), 'Invalid record identity.')
    return value


def text(value, limit, empty=True):
    require(type(value) is str and (empty or bool(value.strip()))
            and len(value.encode('utf-8')) <= limit and '\x00' not in value,
            'Text is empty, invalid or too long.')
    return value


def case_fields(fields):
    require(set(fields) <= {'title', 'plant', 'plot', 'observed_on'}, 'Unknown case field.')
    for key, value in fields.items():
        text(value, 512, empty=key != 'title')
        if key == 'observed_on' and value:
            require(date.fromisoformat(value).isoformat() == value, 'Use a YYYY-MM-DD observation date.')
    return fields


class Store:
    @sanitized
    def __init__(self, root: Path, quota_bytes=2*1024**3, min_free_bytes=15*1024**3):
        require(type(quota_bytes) is int and quota_bytes > 0 and type(min_free_bytes) is int
                and min_free_bytes >= 0, 'Invalid storage limits.')
        self.root = directory(Path(root), create=True)
        self.db_path = self.root / 'leaflab.sqlite3'
        self.quota_bytes, self.min_free_bytes = quota_bytes, min_free_bytes
        for name in ('blobs', 'previews', 'exports', 'tmp'):
            directory(self.root / name, create=True)
        with self._lock():
            if not self.db_path.exists():
                require(shutil.disk_usage(self.root).free >= min_free_bytes + DB_MARGIN,
                        'Insufficient free space for this workspace.', 'low_disk')
                fd = os.open(self.db_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600)
                os.close(fd)
            connection = self.connect()
            try:
                connection.execute('PRAGMA journal_mode=WAL')
                connection.executescript(SCHEMA)
                connection.commit()
            finally:
                connection.close()

    @sanitized
    def connect(self):
        directory(self.root)
        regular(self.db_path)
        for suffix in ('-wal', '-shm', '-journal'):
            sidecar = Path(str(self.db_path) + suffix)
            if sidecar.exists() or sidecar.is_symlink():
                regular(sidecar)
        connection = sqlite3.connect(self.db_path, timeout=10)
        connection.row_factory = sqlite3.Row
        connection.execute('PRAGMA foreign_keys=ON')
        connection.execute('PRAGMA busy_timeout=10000')
        connection.execute('PRAGMA trusted_schema=OFF')
        connection.execute('PRAGMA synchronous=FULL')
        return connection

    @contextmanager
    def _lock(self):
        directory(self.root)
        path = self.root / '.storage.lock'
        fd = os.open(path, os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
        try:
            regular(path)
            fcntl.flock(fd, fcntl.LOCK_EX)
            yield
        finally:
            fcntl.flock(fd, fcntl.LOCK_UN)
            os.close(fd)

    def _reserved(self, connection):
        total = 0
        for table in ('jobs', 'evidence_runs', 'robust_runs', 'assistant_jobs', 'curation_jobs', 'bench_runs', 'description_jobs', 'selective_runs'):
            if not connection.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",(table,)).fetchone():
                continue
            columns = {r['name'] for r in connection.execute('PRAGMA table_info('+table+')')}
            require('reserved_bytes' in columns, 'Reservation schema is unavailable.', 'schema_error')
            rows = connection.execute('SELECT reserved_bytes FROM '+table).fetchall()
            require(all(type(r[0]) is int and r[0] >= 0 for r in rows), 'Invalid reservation.', 'integrity')
            total += sum(r[0] for r in rows)
        return total

    def _blob_referenced(self, connection, column, digest):
        if connection.execute(f'SELECT 1 FROM images WHERE {column}=? AND retained_original=1', (digest,)).fetchone():
            return True
        from leaflab.testbench.records import referenced_blob
        if referenced_blob(connection, column, digest):
            return True
        from leaflab.descriptions.records import referenced_blob as description_reference
        return description_reference(connection, column, digest)

    def _import_prepared(self, connection, case_id, data, prepared):
        """Shared blob admission inside an already-held Store transaction.

        An aborted transaction can leave only unreferenced, quota-counted blobs;
        no caller deletes potentially shared bytes outside reference checks.
        """
        media, width, height, preview = prepared
        digest = hashlib.sha256(data).hexdigest()
        preview_sha = hashlib.sha256(preview).hexdigest()
        write_blob(self.root/'blobs'/(digest+'.bin'), data)
        write_blob(self.root/'previews'/(preview_sha+'.jpg'), preview)
        image_id, stamp = uuid.uuid4().hex, now()
        connection.execute('INSERT INTO images VALUES(?,?,?,?,?,?,?,?,?)',
                           (image_id,case_id,digest,media,width,height,1,preview_sha,stamp))
        return dict(id=image_id,sha256=digest,media_type=media,width=width,height=height,preview_sha256=preview_sha)

    def _health(self, connection):
        used = used_bytes(self.root)
        free = shutil.disk_usage(self.root).free
        reserved = self._reserved(connection)
        return dict(used_bytes=used, free_bytes=free, reserved_bytes=reserved,
                    quota_bytes=self.quota_bytes, min_free_bytes=self.min_free_bytes,
                    writable=os.access(self.root, os.W_OK) and used + reserved < self.quota_bytes
                    and free - reserved >= self.min_free_bytes)

    @sanitized
    def health(self):
        connection = self.connect()
        try:
            return self._health(connection)
        finally:
            connection.close()

    def _capacity(self, connection, amount):
        health = self._health(connection)
        require(health['used_bytes'] + health['reserved_bytes'] + amount <= self.quota_bytes,
                'Workspace quota would be exceeded; export or purge trash first.', 'quota_exceeded')
        require(health['free_bytes'] - health['reserved_bytes'] - amount >= self.min_free_bytes,
                'Not enough free disk headroom.', 'low_disk')

    @contextmanager
    def _mutation(self, amount=DB_MARGIN):
        # BEGIN IMMEDIATE is shared with B's enqueue reservation transaction.
        with self._lock():
            connection = self.connect()
            try:
                connection.execute('BEGIN IMMEDIATE')
                if amount is not None:
                    self._capacity(connection, amount)
                yield connection
                connection.commit()
            except BaseException:
                connection.rollback()
                raise
            finally:
                connection.close()

    def _case(self, connection, case_id, active=False):
        identifier(case_id)
        row = connection.execute('SELECT * FROM cases WHERE id=?', (case_id,)).fetchone()
        require(row is not None, 'Case was not found.', 'not_found')
        require(not active or not row['trashed'], 'Restore this case before editing it.', 'case_trashed')
        return dict(row)

    @sanitized
    def list_cases(self, query='', trash=False):
        text(query, 512)
        require(type(trash) is bool, 'Trash must be a boolean.')
        connection = self.connect()
        try:
            rows = connection.execute('SELECT * FROM cases WHERE trashed=? ORDER BY updated_at DESC,id', (int(trash),))
            return [dict(r, trashed=bool(r['trashed'])) for r in rows
                    if query.casefold() in ' '.join((r['title'], r['plant'], r['plot'])).casefold()]
        finally:
            connection.close()

    @sanitized
    def get_case(self, case_id):
        connection = self.connect()
        try:
            connection.execute('BEGIN')
            result = self._case(connection, case_id)
            result['trashed'] = bool(result['trashed'])
            result['images'] = [dict(r, retained_original=bool(r['retained_original'])) for r in
                                connection.execute('SELECT * FROM images WHERE case_id=? ORDER BY created_at,id', (case_id,))]
            result['observations'] = [dict(r, uncertain=bool(r['uncertain'])) for r in
                                      connection.execute('SELECT * FROM observations WHERE case_id=? ORDER BY created_at,id', (case_id,))]
            result['runs'] = []
            if connection.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='analysis_runs'").fetchone():
                for row in connection.execute('SELECT * FROM analysis_runs WHERE case_id=? ORDER BY created_at,id', (case_id,)):
                    run = dict(row)
                    run['result'] = json.loads(run.pop('result_json'))
                    require(type(run['result']) is dict, 'Stored result is invalid.', 'integrity')
                    result['runs'].append(run)
            return result
        finally:
            connection.close()

    @sanitized
    def create_case(self, title, plant='', plot='', observed_on=''):
        values = case_fields(dict(title=title, plant=plant, plot=plot, observed_on=observed_on))
        case_id, stamp = uuid.uuid4().hex, now()
        with self._mutation() as connection:
            connection.execute('INSERT INTO cases VALUES(?,?,?,?,?,?,?,0)',
                               (case_id, values['title'], plant, plot, observed_on, stamp, stamp))
        return self.get_case(case_id)

    @sanitized
    def update_case(self, case_id, **fields):
        case_fields(fields)
        with self._mutation() as connection:
            self._case(connection, case_id, active=True)
            for key, value in fields.items():
                connection.execute(f'UPDATE cases SET {key}=? WHERE id=?', (value, case_id))
            connection.execute('UPDATE cases SET updated_at=? WHERE id=?', (now(), case_id))
        return self.get_case(case_id)

    def _trash(self, case_id, value):
        with self._mutation(None if value else DB_MARGIN) as connection:
            self._case(connection, case_id)
            if value:
                self._no_active_jobs(connection, case_id)
            connection.execute('UPDATE cases SET trashed=?,updated_at=? WHERE id=?', (value, now(), case_id))
        return self.get_case(case_id)

    @sanitized
    def trash_case(self, case_id):
        return self._trash(case_id, 1)

    @sanitized
    def restore_case(self, case_id):
        return self._trash(case_id, 0)

    def _no_active_jobs(self, connection, case_id):
        if connection.execute("SELECT 1 FROM sqlite_master WHERE name='selective_runs'").fetchone():
            active=connection.execute("SELECT 1 FROM selective_runs WHERE case_id=? AND status IN ('queued','running')",(case_id,)).fetchone()
            require(not active,'Cancel and reap the selective check before removing this case.','active_job')
        if connection.execute("SELECT 1 FROM sqlite_master WHERE name='description_jobs'").fetchone():
            active = connection.execute("""SELECT 1 FROM description_jobs j JOIN description_images i
                ON j.image_id=i.image_id WHERE i.case_id=? AND j.status IN ('queued','running')""", (case_id,)).fetchone()
            require(not active, 'Cancel and reap active descriptions before removing this case.', 'active_job')
        if connection.execute("SELECT 1 FROM sqlite_master WHERE name='bench_runs'").fetchone():
            from leaflab.testbench.records import parse
            for row in connection.execute("SELECT request_json FROM bench_runs WHERE status IN ('queued','running')"):
                require(parse(row['request_json'])['case_id'] != case_id,
                        'Cancel and reap active tests before trashing this case.', 'active_job')
        if connection.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='jobs'").fetchone():
            active = connection.execute("SELECT 1 FROM jobs WHERE case_id=? AND status IN ('queued','running')", (case_id,)).fetchone()
            require(not active, 'Cancel active jobs before trashing or purging this case.', 'active_job')
        if connection.execute("SELECT 1 FROM sqlite_master WHERE name='assistant_jobs'").fetchone():
            from leaflab.assistant.records import _parse
            rows = connection.execute("SELECT authority_json FROM assistant_jobs WHERE status IN ('queued','running')")
            for row in rows:
                authority = _parse(row['authority_json'])
                affected = authority.get('membership', [])
                blocked = any(r['collection_id'] == 'case_'+case_id for r in affected)
                for key in ('item','query_item'):
                    item = authority.get(key)
                    blocked = blocked or (item is not None and item.get('case_id') == case_id)
                require(not blocked, 'Cancel assistant jobs before trashing or purging this case.', 'active_job')
        if connection.execute("SELECT 1 FROM sqlite_master WHERE name='curation_jobs'").fetchone():
            from leaflab.assistant.records import _parse
            rows = connection.execute("SELECT authority_json FROM curation_jobs WHERE status IN ('queued','running')")
            for row in rows:
                authority = _parse(row['authority_json'])
                query = authority['query_item']
                blocked = any(r['collection_id'] == 'case_'+case_id for r in authority['membership'])
                blocked = blocked or (query is not None and query['collection_id'] == 'case_'+case_id)
                require(not blocked, 'Cancel collection jobs before trashing or purging this case.', 'active_job')

    @sanitized
    def purge_case(self, case_id, confirmation):
        require(confirmation == 'DELETE', 'Type DELETE to permanently purge this case.')
        candidates = []
        with self._mutation(None) as connection:
            case = self._case(connection, case_id)
            require(case['trashed'], 'Only a trashed case may be purged.')
            tables = {r[0] for r in connection.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            if 'jobs' in tables:
                self._no_active_jobs(connection, case_id)
                connection.execute('DELETE FROM jobs WHERE case_id=?', (case_id,))
            # Assistant histories/saved snapshots survive purge; active work still guards inputs.
            self._no_active_jobs(connection, case_id)
            rows = connection.execute('SELECT * FROM images WHERE case_id=?', (case_id,)).fetchall()
            if 'analysis_runs' in tables:
                connection.execute('DELETE FROM analysis_runs WHERE case_id=?', (case_id,))
            connection.execute('DELETE FROM cases WHERE id=?', (case_id,))
            for row in rows:
                for column, folder, suffix in (('sha256', 'blobs', '.bin'), ('preview_sha256', 'previews', '.jpg')):
                    digest = row[column]
                    if digest is not None and not self._blob_referenced(connection, column, digest):
                        candidates.append(self.root/folder/(digest+suffix))
        # Recheck references while holding the same workspace lock before unlink.
        with self._lock():
            connection = self.connect()
            try:
                for path in set(candidates):
                    column = 'sha256' if path.parent.name == 'blobs' else 'preview_sha256'
                    if not self._blob_referenced(connection, column, path.stem):
                        if path.exists():
                            regular(path)
                            path.unlink()
                            sync_directory(path.parent)
            finally:
                connection.close()

    @sanitized
    def import_image(self, case_id, data: bytes, filename='', retain_original=True):
        identifier(case_id)
        text(filename, 1024)
        require(type(retain_original) is bool, 'Retention choice must be explicit.')
        media, width, height, preview = inspect_image(data, make_preview=retain_original)
        digest = hashlib.sha256(data).hexdigest()
        preview_sha = hashlib.sha256(preview).hexdigest() if preview is not None else None
        image_id, stamp = uuid.uuid4().hex, now()
        payloads = [] if not retain_original else [
            (self.root/'blobs'/(digest+'.bin'), data), (self.root/'previews'/(preview_sha+'.jpg'), preview)]
        created = []
        try:
            with self._mutation(None) as connection:
                self._case(connection, case_id, active=True)
                needed = sum(len(value) for path,value in payloads if not path.exists())
                self._capacity(connection, DB_MARGIN + needed)
                for path, value in payloads:
                    if write_blob(path, value):
                        created.append(path)
                connection.execute('INSERT INTO images VALUES(?,?,?,?,?,?,?,?,?)',
                                   (image_id, case_id, digest, media, width, height, int(retain_original), preview_sha, stamp))
                connection.execute('UPDATE cases SET updated_at=? WHERE id=?', (stamp, case_id))
        except BaseException as primary:
            try:
                with self._lock():
                    connection = self.connect()
                    try:
                        for path in created:
                            column = 'sha256' if path.parent.name == 'blobs' else 'preview_sha256'
                            referenced = self._blob_referenced(connection, column, path.stem)
                            if not referenced:
                                regular(path)
                                path.unlink()
                                sync_directory(path.parent)
                    finally:
                        connection.close()
            except (OSError, sqlite3.Error, StorageError):
                primary.add_note('Unpublished content cleanup was incomplete; it remains counted in workspace usage.')
            raise
        return next(item for item in self.get_case(case_id)['images'] if item['id'] == image_id)

    @sanitized
    def add_observation(self, case_id, note, author='Local user', suggested_label=None, uncertain=False):
        text(note, 8192, empty=False)
        text(author, 200, empty=False)
        require(suggested_label is None or type(suggested_label) is str and suggested_label in LABELS,
                'Unknown suggested label.')
        require(type(uncertain) is bool, 'Uncertainty must be a boolean.')
        observation_id, stamp = uuid.uuid4().hex, now()
        with self._mutation() as connection:
            self._case(connection, case_id, active=True)
            connection.execute('INSERT INTO observations VALUES(?,?,?,?,?,?,?)',
                               (observation_id, case_id, note, author, suggested_label, int(uncertain), stamp))
            connection.execute('UPDATE cases SET updated_at=? WHERE id=?', (stamp, case_id))
        return dict(id=observation_id, case_id=case_id, note=note, author=author,
                    suggested_label=suggested_label, uncertain=uncertain, created_at=stamp)

    def _image(self, image_id):
        identifier(image_id)
        connection = self.connect()
        try:
            row = connection.execute('SELECT * FROM images WHERE id=?', (image_id,)).fetchone()
            require(row is not None, 'Image was not found.', 'not_found')
            require(row['retained_original'], 'Original was not retained; reanalysis is unavailable.', 'original_not_retained')
            require(all(type(row[key]) is str and re.fullmatch('[0-9a-f]{64}',row[key])
                        for key in ('sha256','preview_sha256')), 'Invalid stored content identity.', 'integrity')
            return row
        finally:
            connection.close()

    @sanitized
    def read_image(self, image_id):
        row = self._image(image_id)
        return read_bytes(self.root/'blobs'/(row['sha256']+'.bin'), MAX_IMAGE, row['sha256'])

    @sanitized
    def preview(self, image_id):
        row = self._image(image_id)
        return read_bytes(self.root/'previews'/(row['preview_sha256']+'.jpg'), MAX_PREVIEW, row['preview_sha256'])

    @sanitized
    def export_case(self, case_id, format='json', include_images=False):
        from .exports import export_case
        return export_case(self, case_id, format, include_images)

    @sanitized
    def backup(self):
        from .backup import backup
        return backup(self)

    @sanitized
    def verify_backup(self, path):
        from .backup import verify_backup
        return verify_backup(self, path)

    @sanitized
    def restore_backup(self, path, destination, min_free_bytes=15*1024**3):
        from .backup import restore_backup
        return restore_backup(self, path, destination, min_free_bytes)
