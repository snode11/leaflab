"""Tomato once-only custody; Workshop owns all admission, locking and workers."""
import base64
import copy
import hashlib
import json
import math
import os
import re
import stat
import time

from leaflab.app.demo import _strict_json
from leaflab.app.server import RequestError
from workshop_sources import MAX_IMAGE_BYTES, private_read, private_write

SCHEMA = 'leaflab.workshop-tomato.v1'
ACTIVE = ('queued', 'running', 'admission_uncertain')
INTENT_FIELDS = {'schema', 'id', 'task_id', 'request', 'status', 'input_sha256', 'input_bytes', 'created'}


def region_valid(region):
    return region is None or (type(region) is list and len(region) == 4
        and all(type(value) is int for value in region) and min(region) >= 0
        and max(region) <= 20_000_000 and region[2] - region[0] >= 32
        and region[3] - region[1] >= 32)


def validate_request(body):
    """Mirror the native closed request without decoding an image or importing ML."""
    if (type(body) is not dict or set(body) != {'command_id', 'data_base64', 'region'}
            or type(body['command_id']) is not str
            or not re.fullmatch('[a-f0-9]{32}', body['command_id'])
            or type(body['data_base64']) is not str
            or not 0 < len(body['data_base64']) <= 4 * ((MAX_IMAGE_BYTES + 2) // 3)
            or not region_valid(body['region'])):
        raise RequestError('Closed Tomato command, exact image bytes and integer region required')
    try:
        raw = base64.b64decode(body['data_base64'], validate=True)
    except (ValueError, TypeError):
        raise RequestError('Invalid Tomato image encoding') from None
    if not 0 < len(raw) <= MAX_IMAGE_BYTES or base64.b64encode(raw).decode() != body['data_base64']:
        raise RequestError('Choose canonical image bytes up to8MiB')
    return raw


def encoded(value):
    return json.dumps(value, allow_nan=False, ensure_ascii=False, separators=(',', ':')).encode()


class TomatoJournal:
    def __init__(self, workspace):
        self.directory = workspace / 'tomato'
        self.rows = {}
        self.restored_ids = set()

    def _private_directory(self):
        info = self.directory.lstat()
        if (not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid()
                or info.st_mode & 0o077):
            raise ValueError('Private current-owned Tomato custody directory required')

    def restore(self):
        """Verify terminal receipts and exact inputs before any native owner exists."""
        if not self.directory.exists() and not self.directory.is_symlink():
            return
        self._private_directory()
        paths = list(self.directory.iterdir())
        if any(not re.fullmatch(r'[a-f0-9]{32}(?:\.intent\.json|\.input|\.json)', p.name)
               for p in paths):
            raise ValueError('Unexpected Tomato custody entry')
        identifiers = {p.name[:32] for p in paths}
        if len(identifiers) > 128 or len(paths) != 3 * len(identifiers):
            raise ValueError('Complete terminal Tomato custody required')
        restored = []
        for identifier in sorted(identifiers):
            try:
                intent = _strict_json(private_read(self.directory / (identifier + '.intent.json'), 16384))
                row = _strict_json(private_read(self.directory / (identifier + '.json'), 24 * 1024**2))
                raw = private_read(self.directory / (identifier + '.input'), MAX_IMAGE_BYTES)
            except (OSError, ValueError) as error:
                raise ValueError('Missing or unsafe Tomato terminal custody') from error
            if (type(intent) is not dict or set(intent) != INTENT_FIELDS
                    or intent['schema'] != SCHEMA or intent['id'] != identifier
                    or intent['task_id'] != 'tomato' or intent['status'] != 'queued'
                    or type(intent['request']) is not dict or set(intent['request']) != {'region'}
                    or not region_valid(intent['request']['region'])
                    or type(intent['input_bytes']) is not int or not 0 < intent['input_bytes'] <= MAX_IMAGE_BYTES
                    or len(raw) != intent['input_bytes']
                    or hashlib.sha256(raw).hexdigest() != intent['input_sha256']
                    or type(intent['created']) not in (int, float)
                    or not math.isfinite(intent['created']) or intent['created'] <= 0
                    or type(row) is not dict or row.get('status') not in ('completed', 'failed')
                    or any(row.get(key) != value for key, value in intent.items() if key != 'status')
                    or row['status'] == 'completed' and type(row.get('result')) is not dict):
                raise ValueError('Tomato terminal receipt, input and intent custody conflict')
            restored.append(row)
        self.rows = {row['id']: row for row in sorted(restored, key=lambda row: row['created'])}
        self.restored_ids = set(self.rows)

    def claim(self, body, raw):
        identifier = body['command_id']
        row = dict(schema=SCHEMA, id=identifier, task_id='tomato',
                   request={'region': copy.deepcopy(body['region'])}, status='queued',
                   input_sha256=hashlib.sha256(raw).hexdigest(), input_bytes=len(raw), created=time.time())
        # Count before either exclusive write; even partial custody is not a refund.
        self.rows[identifier] = row
        try:
            self.directory.mkdir(mode=0o700, exist_ok=True)
            self._private_directory()
            private_write(self.directory / (identifier + '.intent.json'), encoded(row))
            private_write(self.directory / (identifier + '.input'), raw)
        except (OSError, ValueError):
            row.update(status='custody_failed', admission='not_admitted_native',
                       error='Tomato input custody failed. No native model started; attempt stays counted. '
                             'Export the journal and repair storage before new work.')
        return row

    def save_terminal(self, identifier):
        row = self.rows[identifier]
        try:
            private_write(self.directory / (identifier + '.json'), encoded(row))
        except (OSError, ValueError, TypeError):
            row.update(status='custody_failed',
                       error='Tomato result exists in memory but its receipt could not be saved. '
                             'Export it; no new work.')

    def collect(self, engine):
        for identifier, row in self.rows.items():
            if row['status'] not in ACTIVE:
                continue
            try:
                _, job, _, _ = engine.handle('GET', '/api/demo/tomato-experiments/' + identifier, {}, None)
            except Exception:
                continue
            if (type(job) is not dict or job.get('id') != identifier or job.get('task_id') != 'tomato'
                    or job.get('status') not in ('queued', 'running', 'completed', 'failed')
                    or job['status'] == 'completed' and type(job.get('result')) is not dict):
                row.update(status='custody_failed', error='Native Tomato identity conflicts; no new work.')
                continue
            row['status'] = job['status']
            if job['status'] in ('completed', 'failed'):
                row.update({key: copy.deepcopy(job[key]) for key in ('result', 'error') if key in job})
                self.save_terminal(identifier)

    def get(self, identifier):
        if identifier not in self.rows:
            raise RequestError('No accepted Tomato command with this ID. Do not automatically resubmit.', 404)
        return copy.deepcopy(self.rows[identifier])
