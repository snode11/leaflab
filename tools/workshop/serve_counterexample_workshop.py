"""Bounded local image interventions; unchanged frozen paired native runtime."""
import argparse
import base64
import copy
import hashlib
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import importlib.util
import io
import json
import math
from pathlib import Path
import re
import secrets
import sys
import threading
import time

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'src'))
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT / 'tools/workshop'))
from leaflab.app.demo import DemoRecognitionService, _strict_json
from leaflab.app.server import RequestError
from workshop_sources import SourceRegistry, MAX_SOURCE_BODY, SOURCE_ID, admit_workspace, metadata_digest, private_read
from workshop_paint import PAINT_KINDS, MAX_PAINT_BODY, paint_input, mask_metadata
from workshop_tiles import tile_input, tile_metadata
from workshop_tomato import TomatoJournal, validate_request as validate_tomato_request
from workshop_startup import resume_owner_lock, graceful_termination

spec = importlib.util.spec_from_file_location('workshop_retained', ROOT / 'tools/workshop/serve_decision_playground.py')
retained = importlib.util.module_from_spec(spec)
spec.loader.exec_module(retained)
SOURCE = ROOT / 'apps/decision-playground'
FILES = {'workshop.html': 'text/html', 'workshop.mjs': 'text/javascript',
         'workshop-model.mjs': 'text/javascript', 'workshop-transport.mjs': 'text/javascript',
         'workshop-capacity.mjs': 'text/javascript',
         'workshop-picker.mjs': 'text/javascript',
         'workshop-protocols.mjs': 'text/javascript', 'workshop-execution.mjs': 'text/javascript',
         'workshop-experiments.mjs': 'text/javascript', 'workshop-experiment-view.mjs': 'text/javascript',
         'workshop-experiments.css': 'text/css',
         'workshop-paint-model.mjs': 'text/javascript', 'workshop-paint.mjs': 'text/javascript',
         'workshop-paint.css': 'text/css',
         'workshop-navigation.mjs': 'text/javascript', 'workshop-reel-model.mjs': 'text/javascript',
         'workshop-reel.mjs': 'text/javascript', 'workshop-reel.css': 'text/css',
         'workshop-tiles-model.mjs': 'text/javascript', 'workshop-tiles.mjs': 'text/javascript',
         'workshop-tiles.css': 'text/css',
         'demo.html': 'text/html', 'demo.css': 'text/css', 'demo-embedded.css': 'text/css',
         'demo-model.mjs': 'text/javascript', 'demo.mjs': 'text/javascript',
         'demo-lab-bridge.mjs': 'text/javascript', 'demo-mixer.html': 'text/html',
         'demo-mixer.mjs': 'text/javascript',
         'flower-lab.html': 'text/html', 'flower-lab.css': 'text/css',
         'flower-lab.mjs': 'text/javascript', 'flower-lab-model.mjs': 'text/javascript',
         'flower-lab-service.mjs': 'text/javascript', 'flower-lab-editor.mjs': 'text/javascript',
         'flower-lab-view.mjs': 'text/javascript',
         'workshop.css': 'text/css'}
MAX_PAIRS = 16
FIRST_EXTENDED_PAIRS = 64
MAINTENANCE_EXTENDED_PAIRS = 128
UPLOAD_PRACTICE_PAIRS = 160
UPLOAD_GRANT = 'limit-extension-160.json'
UNRESOLVED = ('queued', 'running', 'admission_uncertain', 'custody_failed')


class NotAdmitted(RequestError):
    admission = 'not_admitted'

    def __init__(self, error, identifier):
        super().__init__(str(error), error.status)
        self.command_id = identifier


def make_input(raw, kind, bounds, *, mask=None, order=None):
    from PIL import Image, ImageOps, ImageFilter
    if kind == 'tiles':
        if bounds is not None or mask is not None:
            raise ValueError('Tile layout accepts only its source-bound permutation')
        return tile_input(raw, order)
    if order is not None:
        raise ValueError('Only tile layouts accept an order')
    if kind in PAINT_KINDS:
        if bounds is not None:
            raise ValueError('A painted selection uses the complete source canvas')
        return paint_input(raw, kind, mask)
    if mask is not None:
        raise ValueError('Only painted interventions accept a manual mask')
    if kind not in ('original', 'control', 'crop', 'cover', 'keep', 'blur', 'grayscale'):
        raise ValueError('Unknown image intervention')
    with Image.open(io.BytesIO(raw)) as opened:
        image = ImageOps.exif_transpose(opened).convert('RGB')
    if kind in ('original', 'control', 'blur', 'grayscale'):
        if bounds is not None:
            raise ValueError('Full frame has no crop bounds')
        if kind == 'original':
            return raw
        if kind == 'blur':
            image = image.filter(ImageFilter.GaussianBlur(radius=4))
        elif kind == 'grayscale':
            image = ImageOps.grayscale(image).convert('RGB')
    else:
        w, h = image.size
        if (type(bounds) is not list or len(bounds) != 4 or any(type(v) is not int for v in bounds)
                or not (0 <= bounds[0] < bounds[2] <= w and 0 <= bounds[1] < bounds[3] <= h)
                or min(bounds[2] - bounds[0], bounds[3] - bounds[1]) < 32):
            raise ValueError('Use integer image bounds at least32 by32')
        if kind == 'crop':
            image = image.crop(tuple(bounds))
        elif kind == 'keep':
            window = image.crop(tuple(bounds))
            image.paste((128, 128, 128), (0, 0, w, h))
            image.paste(window, tuple(bounds))
        else:
            image.paste((128, 128, 128), tuple(bounds))
    out = io.BytesIO()
    image.save(out, format='PNG')
    return out.getvalue()


def write_once(path, value):
    raw = json.dumps(value, allow_nan=False, ensure_ascii=False, separators=(',', ':')).encode()
    with path.open('xb') as stream:
        stream.write(raw)
        stream.flush()
        import os
        os.fsync(stream.fileno())


def terminal_history_sha256(workspace, intents):
    history = []
    for intent_path in intents:
        identifier = intent_path.name[:32]
        result_path = workspace / (identifier + '.json')
        history.append(dict(
            intent=intent_path.name,
            intent_sha256=hashlib.sha256(private_read(intent_path, 24 * 1024**2)).hexdigest(),
            result=result_path.name,
            result_sha256=hashlib.sha256(private_read(result_path, 24 * 1024**2)).hexdigest()))
    raw = json.dumps(history, allow_nan=False, sort_keys=True, separators=(',', ':')).encode()
    return hashlib.sha256(raw).hexdigest()


def _upload_history_sha256(workspace, ids):
    histories = {}
    for task, directory in (('flowers', workspace), ('tomato', workspace / 'tomato')):
        histories[task] = terminal_history_sha256(directory, [
            directory / (identifier + '.intent.json') for identifier in ids[task]])
    return hashlib.sha256(json.dumps(histories, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def _upload_grant_binding(workspace, session_sha256, closure_name):
    prior = 'limit-extension-128.json'
    return dict(schema='leaflab.workshop-limit-extension.v3', old_limit=MAINTENANCE_EXTENDED_PAIRS,
                new_limit=UPLOAD_PRACTICE_PAIRS, commands_at_extension=MAINTENANCE_EXTENDED_PAIRS,
                scope='local-flower-lab-upload-practice', session_sha256=session_sha256,
                prior_extension_receipt=prior,
                prior_extension_sha256=hashlib.sha256(private_read(workspace / prior, 16384)).hexdigest(),
                closure_receipt=closure_name,
                closure_sha256=hashlib.sha256(private_read(workspace / closure_name, 16384)).hexdigest())


def _read_upload_grant(workspace, read, prior_extension, session_sha256):
    path = workspace / UPLOAD_GRANT
    if not path.exists() and not path.is_symlink():
        return None
    grant = read(UPLOAD_GRANT)
    invalid = 'Conflicting or invalid upload practice extension'
    if prior_extension is None or type(grant) is not dict:
        raise ValueError(invalid)
    closure_name, at, ids = (grant.get(field) for field in ('closure_receipt', 'extended_at', 'terminal_command_ids'))
    if (type(closure_name) is not str or not re.fullmatch(r'closure(?:-[1-9][0-9]*)?\.json', closure_name)
            or type(at) not in (int, float) or not math.isfinite(at) or at <= 0
            or type(ids) is not dict or set(ids) != {'flowers', 'tomato'}
            or any(type(group) is not list or not 0 < len(group) <= MAINTENANCE_EXTENDED_PAIRS
                   or any(type(identifier) is not str or not re.fullmatch(r'[a-f0-9]{32}', identifier) for identifier in group)
                   or group != sorted(set(group)) for group in ids.values())
            or len(set(ids['flowers'] + ids['tomato'])) != MAINTENANCE_EXTENDED_PAIRS
            or set(ids['flowers']).intersection(ids['tomato'])
            or type(grant.get('terminal_history_sha256')) is not str
            or not re.fullmatch(r'[a-f0-9]{64}', grant['terminal_history_sha256'])):
        raise ValueError(invalid)
    expected = _upload_grant_binding(workspace, session_sha256, closure_name)
    if (set(grant) != set(expected) | {'extended_at', 'terminal_command_ids', 'terminal_history_sha256'}
            or any(type(grant[key]) is not type(value) or grant[key] != value for key, value in expected.items())):
        raise ValueError(invalid)
    proof = read(closure_name)
    if (type(proof) is not dict or proof.get('native_closed') is not True
            or proof.get('commands') != MAINTENANCE_EXTENDED_PAIRS):
        raise ValueError('Upload extension no longer matches its closed 128-attempt journal')
    return grant


def _publish_upload_grant(workspace, grant):
    """Publish a fully written private receipt without replacing a prior grant."""
    import fcntl
    import os
    import tempfile

    destination = workspace / UPLOAD_GRANT
    raw = json.dumps(grant, allow_nan=False, separators=(',', ':')).encode()
    # Only the offline POSIX operator path writes this marker. Lock the same
    # immutable session file for all its writers; normal readers see one rename.
    with os.fdopen(os.open(workspace / 'session.json', os.O_RDONLY | os.O_NOFOLLOW), 'rb') as session:
        fcntl.flock(session.fileno(), fcntl.LOCK_EX)
        if hashlib.sha256(session.read(16385)).hexdigest() != grant['session_sha256']:
            raise ValueError('The closed session changed before the upload capacity grant')
        if destination.exists() or destination.is_symlink():
            raise FileExistsError('The upload capacity grant already exists')
        descriptor, temporary = tempfile.mkstemp(prefix='.upload-capacity-', dir=workspace)
        try:
            with os.fdopen(descriptor, 'wb') as stream:
                stream.write(raw)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, destination)
        finally:
            Path(temporary).unlink(missing_ok=True)


class Workshop:
    def __init__(self, packet, root, workspace, *, engine=None, reserve=True, resume=False, extend_limit=None,
                 grant_upload_capacity=False, unlimited_local=False):
        if type(unlimited_local) is not bool:
            raise ValueError('The local run policy must be explicit')
        if (extend_limit is not None
                and (type(extend_limit) is not int
                     or extend_limit not in (FIRST_EXTENDED_PAIRS, MAINTENANCE_EXTENDED_PAIRS)
                     or not resume)):
            raise ValueError('Only --extend-limit 64 or 128 with a closed maintenance resume is admitted')
        if type(grant_upload_capacity) is not bool or grant_upload_capacity and (not resume or extend_limit is not None):
            raise ValueError('The upload capacity grant requires a separate closed maintenance operation')
        self.workspace = Path(workspace)
        if not resume:
            self.workspace.mkdir(mode=0o700, parents=False, exist_ok=False)
        self.packet = packet
        self.reserve = reserve
        self.limit = MAX_PAIRS
        self.unlimited_local = unlimited_local
        self.lock = threading.RLock()
        self.rows = {}
        self.condition_ids = {}
        self.tomato = TomatoJournal(self.workspace)
        self._closing = False
        self._stop = threading.Event()
        self._watcher = None
        self.generation = 0
        status, _, raw = retained.resolve_playground(packet, '/presenter/data/demo-data.json')
        if status != 200:
            raise ValueError('Verified source catalog unavailable')
        self.data = json.loads(raw)
        self.cases = {c['id']: c for c in self.data['flowers']['cases'] if c['id'] in ('flowers-74', 'flowers-4')}
        if set(self.cases) != {'flowers-74', 'flowers-4'}:
            raise ValueError('Expected both reviewed sources')
        self.sources = SourceRegistry(packet, self.workspace, self.cases, retained.resolve_playground, reserve=reserve)
        self.cases = self.sources.cases
        if resume:
            self._resume_closed(root, extend_limit, grant_upload_capacity=grant_upload_capacity)
            if grant_upload_capacity:
                return
        else:
            write_once(self.workspace / 'session.json', dict(schema='leaflab.workshop-session.v1',
                       max_pairs=MAX_PAIRS, started=time.time(), training=False, teacher=False,
                       run_policy='local_unlimited' if self.unlimited_local else 'bounded',
                       source_root=str(ROOT), assets_root=str(root),
                       scope='Open-image workshop: reviewed, training-reference and unknown-upload photographs; no benchmark claim'))
        # Local practice has no lifetime quota. Native concurrency and timeout
        # guards still apply; historical attempts remain receipts, never replayed.
        native_jobs = None if self.unlimited_local else max(1, min(FIRST_EXTENDED_PAIRS, self.limit - self.command_count))
        self.engine = engine if engine is not None else DemoRecognitionService(root, max_jobs=native_jobs)

    @property
    def command_count(self):
        return len(self.rows) + len(self.tomato.rows)

    def capacity(self):
        return dict(used=self.command_count,
                    run_policy='local_unlimited' if self.unlimited_local else 'bounded',
                    limit=None if self.unlimited_local else self.limit,
                    remaining=None if self.unlimited_local else self.limit-self.command_count)

    def _pending(self):
        return any(row['status'] in UNRESOLVED for row in (*self.rows.values(), *self.tomato.rows.values()))

    def _admit_command(self):
        if self._closing:
            raise RequestError('Workshop owner is closing; recover existing commands only', 503)
        if self._pending():
            raise RequestError('Finish or recover the existing command first', 409)
        if not self.unlimited_local and self.command_count >= self.limit:
            raise RequestError(f'{self.limit}-pair/input cumulative task limit reached; export results, do not reset this owner', 409)
        try:
            admit_workspace(self.workspace, 17 * 1024**2, self.reserve)
        except ValueError as error:
            raise RequestError(str(error), 503) from error

    def _resume_closed(self, root, extend_limit=None, *, grant_upload_capacity=False):
        """Explicit maintenance resume only: require closure; never reset/replay attempts."""
        if self.workspace.is_symlink() or not self.workspace.is_dir():
            raise ValueError('Existing private workspace required')
        def read(name):
            try:
                return _strict_json(private_read(self.workspace / name, 24 * 1024**2))
            except OSError as error:
                raise ValueError('Missing or unsafe maintenance receipt') from error
        session = read('session.json')
        if (session.get('max_pairs') != MAX_PAIRS or session.get('assets_root') != str(root)
                or session.get('source_root') != str(ROOT)):
            raise ValueError('Workspace owner or attempt limit changed')
        prior = 0
        while (self.workspace / f'resume-{prior + 1}.json').exists():
            prior += 1
        closure_name = 'closure.json' if not prior else f'closure-{prior}.json'
        closure = read(closure_name)
        session_raw = private_read(self.workspace / 'session.json', 16384)
        session_sha256 = hashlib.sha256(session_raw).hexdigest()
        extension_path = self.workspace / 'limit-extension.json'
        extension = None
        if extension_path.exists() or extension_path.is_symlink():
            extension = read(extension_path.name)
            required = {'schema', 'old_limit', 'new_limit', 'commands_at_extension', 'extended_at',
                        'scope', 'session_sha256', 'closure_receipt', 'closure_sha256'}
            if (type(extension) is not dict or set(extension) != required
                    or extension['schema'] != 'leaflab.workshop-limit-extension.v1'
                    or type(extension['old_limit']) is not int or extension['old_limit'] != MAX_PAIRS
                    or type(extension['new_limit']) is not int
                    or extension['new_limit'] != FIRST_EXTENDED_PAIRS
                    or type(extension['commands_at_extension']) is not int
                    or not 0 <= extension['commands_at_extension'] <= MAX_PAIRS
                    or type(extension['extended_at']) not in (int, float)
                    or not math.isfinite(extension['extended_at']) or extension['extended_at'] <= 0
                    or extension['scope'] != '2026-10-30-open-image-workshop'
                    or extension['session_sha256'] != session_sha256
                    or type(extension['closure_receipt']) is not str
                    or not re.fullmatch(r'closure(?:-[1-9][0-9]*)?\.json', extension['closure_receipt'])):
                raise ValueError('Conflicting or invalid immutable limit extension')
            proof_raw = private_read(self.workspace / extension['closure_receipt'], 16384)
            proof = _strict_json(proof_raw)
            if (hashlib.sha256(proof_raw).hexdigest() != extension['closure_sha256']
                    or proof.get('native_closed') is not True
                    or proof.get('commands') != extension['commands_at_extension']):
                raise ValueError('Limit extension no longer matches its closed journal')
            self.limit = FIRST_EXTENDED_PAIRS
        second_extension_path = self.workspace / 'limit-extension-128.json'
        second_extension = None
        if second_extension_path.exists() or second_extension_path.is_symlink():
            second_extension = read(second_extension_path.name)
            required = {'schema', 'old_limit', 'new_limit', 'commands_at_extension', 'extended_at',
                        'scope', 'session_sha256', 'prior_extension_receipt',
                        'prior_extension_sha256', 'closure_receipt', 'closure_sha256',
                        'terminal_command_ids', 'terminal_history_sha256'}
            if (extension is None or type(second_extension) is not dict or set(second_extension) != required
                    or second_extension['schema'] != 'leaflab.workshop-limit-extension.v2'
                    or type(second_extension['old_limit']) is not int
                    or second_extension['old_limit'] != FIRST_EXTENDED_PAIRS
                    or type(second_extension['new_limit']) is not int
                    or second_extension['new_limit'] != MAINTENANCE_EXTENDED_PAIRS
                    or type(second_extension['commands_at_extension']) is not int
                    or second_extension['commands_at_extension'] != FIRST_EXTENDED_PAIRS
                    or type(second_extension['extended_at']) not in (int, float)
                    or not math.isfinite(second_extension['extended_at'])
                    or second_extension['extended_at'] <= 0
                    or second_extension['scope'] != '2026-11-01-counterexample-workshop-closed-maintenance'
                    or second_extension['session_sha256'] != session_sha256
                    or type(second_extension['terminal_command_ids']) is not list
                    or len(second_extension['terminal_command_ids']) != FIRST_EXTENDED_PAIRS
                    or any(type(identifier) is not str or not re.fullmatch('[a-f0-9]{32}', identifier)
                           for identifier in second_extension['terminal_command_ids'])
                    or len(set(second_extension['terminal_command_ids'])) != FIRST_EXTENDED_PAIRS
                    or second_extension['prior_extension_receipt'] != extension_path.name
                    or second_extension['prior_extension_sha256'] != hashlib.sha256(
                        private_read(extension_path, 16384)).hexdigest()
                    or type(second_extension['closure_receipt']) is not str
                    or not re.fullmatch(r'closure(?:-[1-9][0-9]*)?\.json',
                                        second_extension['closure_receipt'])):
                raise ValueError('Conflicting or invalid immutable 128 limit extension')
            proof_raw = private_read(self.workspace / second_extension['closure_receipt'], 16384)
            proof = _strict_json(proof_raw)
            if (hashlib.sha256(proof_raw).hexdigest() != second_extension['closure_sha256']
                    or proof.get('native_closed') is not True
                    or proof.get('commands') != FIRST_EXTENDED_PAIRS):
                raise ValueError('128 limit extension no longer matches its closed 64-result journal')
            self.limit = MAINTENANCE_EXTENDED_PAIRS
        upload_grant = _read_upload_grant(self.workspace, read, second_extension, session_sha256)
        if upload_grant is not None:
            self.limit = UPLOAD_PRACTICE_PAIRS
        intents = sorted(self.workspace.glob('*.intent.json'))
        finals = {p.stem for p in self.workspace.iterdir() if re.fullmatch('[a-f0-9]{32}\\.json', p.name)}
        self.tomato.restore()
        flower_ids = {p.name[:32] for p in intents}
        total_commands = len(intents) + len(self.tomato.rows)
        if (closure.get('native_closed') is not True or closure.get('commands') != total_commands
                or (not self.unlimited_local and total_commands > self.limit) or finals != flower_ids
                or flower_ids.intersection(self.tomato.rows)):
            raise ValueError('Native closure and complete terminal custody are required')
        if extend_limit is not None and self.tomato.rows:
            raise ValueError('Tomato bridge does not authorize a cumulative limit extension')
        if extension is not None and len(intents) < extension['commands_at_extension']:
            raise ValueError('Accepted attempts cannot be removed or refunded')
        if second_extension is not None and len(intents) < second_extension['commands_at_extension']:
            raise ValueError('Accepted attempts cannot be removed or refunded')
        if second_extension is not None:
            historical_intents = [self.workspace / (identifier + '.intent.json')
                                  for identifier in second_extension['terminal_command_ids']]
            if (not all(path in intents for path in historical_intents)
                    or second_extension['terminal_history_sha256'] != terminal_history_sha256(
                        self.workspace, historical_intents)):
                raise ValueError('The 64 terminal intent/result receipts no longer match their extension')
        if upload_grant is not None:
            ids = upload_grant['terminal_command_ids']
            if (not set(ids['flowers']).issubset(flower_ids) or not set(ids['tomato']).issubset(self.tomato.rows)
                    or upload_grant['terminal_history_sha256'] != _upload_history_sha256(self.workspace, ids)):
                raise ValueError('The 128 terminal intent/result receipts no longer match their upload extension')
        self.sources.restore()
        restored = []
        checked_sources = set()
        for path in intents:
            identifier = path.name[:32]
            intent, row = read(path.name), read(identifier + '.json')
            if (row.get('id') != identifier or row.get('status') not in ('completed', 'failed')
                    or any(row.get(k) != v for k, v in intent.items() if k != 'status')
                    or row.get('source_sha256') != self.cases.get(row.get('request', {}).get('case_id'), {}).get('image', {}).get('sha256')):
                raise ValueError('Terminal receipt does not match its original intent')
            source_id = row['request']['case_id']
            if source_id not in checked_sources:
                self.source_image(source_id)
                checked_sources.add(source_id)
            if ('source_metadata_sha256' in row
                    and row['source_metadata_sha256'] != metadata_digest(self.cases[source_id])):
                raise ValueError('Submitted source metadata no longer matches custody')
            input_path = self.workspace / (identifier + '.input')
            if (input_path.is_symlink() or not input_path.is_file() or input_path.stat().st_size > 8 * 1024**2
                    or hashlib.sha256(input_path.read_bytes()).hexdigest() != row['input_sha256']):
                raise ValueError('Submitted bytes no longer match custody')
            restored.append(row)
        for row in sorted(restored, key=lambda r: r['created']):
            condition = json.dumps(row['request'], sort_keys=True)
            if condition in self.condition_ids:
                raise ValueError('Duplicate condition custody')
            self.rows[row['id']] = row
            self.condition_ids[condition] = row['id']
        self.generation = prior + 1
        admit_workspace(self.workspace, 32768, self.reserve)
        if grant_upload_capacity:
            if upload_grant is None:
                if self.limit != MAINTENANCE_EXTENDED_PAIRS or self.command_count != MAINTENANCE_EXTENDED_PAIRS:
                    raise ValueError('Upload capacity requires the full closed 128-attempt journal')
                if not self.rows or not self.tomato.rows:
                    raise ValueError('Upload capacity requires the closed mixed Flowers and Tomato journal')
                ids = {'flowers': sorted(self.rows), 'tomato': sorted(self.tomato.rows)}
                binding = _upload_grant_binding(self.workspace, session_sha256, closure_name)
                _publish_upload_grant(self.workspace, dict(binding, extended_at=time.time(),
                    terminal_command_ids=ids, terminal_history_sha256=_upload_history_sha256(self.workspace, ids)))
                self.limit = UPLOAD_PRACTICE_PAIRS
            return
        if extend_limit == FIRST_EXTENDED_PAIRS and self.limit == MAX_PAIRS:
            write_once(extension_path, dict(schema='leaflab.workshop-limit-extension.v1',
                old_limit=MAX_PAIRS, new_limit=FIRST_EXTENDED_PAIRS,
                commands_at_extension=len(self.rows), extended_at=time.time(),
                scope='2026-10-30-open-image-workshop',
                session_sha256=session_sha256,
                closure_receipt=closure_name,
                closure_sha256=hashlib.sha256(private_read(self.workspace / closure_name, 16384)).hexdigest()))
            self.limit = FIRST_EXTENDED_PAIRS
            extension = read(extension_path.name)
        if extend_limit == MAINTENANCE_EXTENDED_PAIRS and second_extension is None:
            if (extension is None or self.limit != FIRST_EXTENDED_PAIRS
                    or len(self.rows) != FIRST_EXTENDED_PAIRS):
                raise ValueError('128 maintenance requires the immutable 64 extension and 64 terminal results')
            write_once(second_extension_path, dict(schema='leaflab.workshop-limit-extension.v2',
                old_limit=FIRST_EXTENDED_PAIRS, new_limit=MAINTENANCE_EXTENDED_PAIRS,
                commands_at_extension=FIRST_EXTENDED_PAIRS, extended_at=time.time(),
                scope='2026-11-01-counterexample-workshop-closed-maintenance',
                session_sha256=session_sha256,
                prior_extension_receipt=extension_path.name,
                prior_extension_sha256=hashlib.sha256(private_read(extension_path, 16384)).hexdigest(),
                closure_receipt=closure_name,
                closure_sha256=hashlib.sha256(private_read(self.workspace / closure_name, 16384)).hexdigest(),
                terminal_command_ids=[path.name[:32]
                                      for path in sorted(self.workspace.glob('*.intent.json'))],
                terminal_history_sha256=terminal_history_sha256(
                    self.workspace, sorted(self.workspace.glob('*.intent.json')))))
            self.limit = MAINTENANCE_EXTENDED_PAIRS
        write_once(self.workspace / f'resume-{self.generation}.json',
                   dict(schema='leaflab.workshop-maintenance.v1', resumed=time.time(),
                        commands_preserved=self.command_count,
                        run_policy=self.capacity()['run_policy'], remaining=self.capacity()['remaining'],
                        flower_commands=len(self.rows), tomato_commands=len(self.tomato.rows), native_replay=False))

    def _save_terminal(self, identifier, row):
        try:
            write_once(self.workspace / (identifier + '.json'), row)
        except OSError:
            row['status'] = 'custody_failed'
            row['error'] = 'Result exists in memory but private receipt could not be saved. Export it; no new work.'

    def _collect(self):
        for identifier, row in self.rows.items():
            if row['status'] not in ('queued', 'running', 'admission_uncertain'):
                continue
            try:
                _, job, _, _ = self.engine.handle('GET', '/api/demo/flower-guides/' + identifier, {}, None)
            except Exception:
                continue
            row['status'] = job['status']
            if job['status'] in ('completed', 'failed'):
                row.update({k: v for k, v in job.items() if k not in ('id', 'task_id')})
                self._save_terminal(identifier, row)
        self.tomato.collect(self.engine)

    def start_watcher(self):
        def watch():
            while not self._stop.wait(.2):
                with self.lock:
                    self._collect()
        self._watcher = threading.Thread(target=watch, daemon=True, name='workshop-receipts')
        self._watcher.start()

    def state(self):
        with self.lock:
            self._collect()
            rows = [{k: v for k, v in row.items() if k != 'result'} for row in self.rows.values()]
            tomato_rows = copy.deepcopy([{k: v for k, v in row.items() if k != 'result'}
                                         for row in self.tomato.rows.values()])
            return dict(schema='leaflab.workshop.v1', rows=rows, tomato_rows=tomato_rows,
                        **self.capacity(), ready=self.engine.flower_guide_readiness(),
                        cases=copy.deepcopy(list(self.cases.values())))

    def export_snapshot(self):
        """One collection and one detached receipt snapshot, never per-row polling."""
        with self.lock:
            self._collect()
            results = copy.deepcopy(list(self.rows.values()))
            tomato_results = copy.deepcopy(list(self.tomato.rows.values()))
            state = dict(schema='leaflab.workshop.v1',
                         rows=[{k: v for k, v in row.items() if k != 'result'} for row in results],
                         tomato_rows=[{k: v for k, v in row.items() if k != 'result'} for row in tomato_results],
                         **self.capacity(),
                         ready=copy.deepcopy(self.engine.flower_guide_readiness()),
                         cases=copy.deepcopy(list(self.cases.values())))
            return dict(schema='leaflab.workshop-export.v1', state=state, results=results, tomato_results=tomato_results,
                        scope='Exploratory interventions on reviewed, training-reference or unknown-upload photos; not accuracy, attention or crop truth')

    def library(self):
        with self.lock:
            return self.sources.library()

    def register_source(self, body):
        with self.lock:
            if self._closing:
                raise RequestError('Workshop owner is closing; no new source uploads', 503)
            # A new source must not consume space promised to an accepted result.
            pending = self._pending()
            return self.sources.register(body, reserved_bytes=9 * 1024**2 if pending else 0)

    def source_image(self, identifier):
        with self.lock:
            return self.sources.read(identifier)

    def get(self, identifier):
        with self.lock:
            self._collect()
            if identifier not in self.rows:
                raise RequestError('No accepted command with this ID. Do not automatically resubmit.', 404)
            return copy.deepcopy(self.rows[identifier])

    def submit(self, body):
        try:
            return self._submit(body)
        except RequestError as error:
            identifier = body.get('command_id') if type(body) is dict else None
            with self.lock:
                if (type(identifier) is str and re.fullmatch('[a-f0-9]{32}', identifier)
                        and identifier not in self.rows
                        and identifier not in self.tomato.rows
                        and not (self.workspace / (identifier + '.intent.json')).exists()):
                    raise NotAdmitted(error, identifier) from error
            raise

    def _submit(self, body):
        painted = type(body) is dict and body.get('kind') in PAINT_KINDS
        tiled = type(body) is dict and body.get('kind') == 'tiles'
        fields = {'command_id', 'case_id', 'kind', 'bounds'} | ({'mask'} if painted else {'order'} if tiled else set())
        if (type(body) is not dict or set(body) != fields
                or type(body['command_id']) is not str or not re.fullmatch('[a-f0-9]{32}', body['command_id'])
                or type(body['case_id']) is not str or type(body['kind']) is not str
                or body['case_id'] not in self.cases):
            raise RequestError('Closed source-bound command required')
        identifier = body['command_id']
        descriptor = copy.deepcopy({k: body[k] for k in ('case_id', 'kind', 'bounds')})
        if painted:
            descriptor['mask'] = body['mask']
        if tiled:
            descriptor['order'] = copy.deepcopy(body['order'])
        condition = json.dumps(descriptor, sort_keys=True)
        with self.lock:
            self._collect()
            if identifier in self.tomato.rows:
                raise RequestError('Command ID already belongs to a Tomato input', 409)
            if identifier in self.rows:
                if self.rows[identifier]['request'] != descriptor:
                    raise RequestError('Command ID belongs to different input', 409)
                return self.get(identifier)
            if condition in self.condition_ids:
                return self.get(self.condition_ids[condition])
            self._admit_command()
            case = self.cases[body['case_id']]
            try:
                mime, raw = self.source_image(body['case_id'])
            except (ValueError, OSError) as error:
                raise RequestError('Original source identity unavailable', 503) from error
            try:
                changed = make_input(raw, body['kind'], body['bounds'], mask=body.get('mask'), order=body.get('order'))
            except ValueError as error:
                raise RequestError(str(error)) from error
            if len(changed) > 8 * 1024**2:
                raise RequestError('Transformed PNG exceeds8MiB; no resizing or recompression substituted', 413)
            from PIL import Image, ImageOps
            with Image.open(io.BytesIO(changed)) as opened:
                pixels = ImageOps.exif_transpose(opened).convert('RGB')
                rgb_sha256 = hashlib.sha256(pixels.tobytes()).hexdigest()
                dimensions = list(pixels.size)
            row = dict(id=identifier, request=descriptor, status='queued',
                       source_sha256=case['image']['sha256'], input_sha256=hashlib.sha256(changed).hexdigest(),
                       source_metadata_sha256=metadata_digest(case),
                       rgb_sha256=rgb_sha256, dimensions=dimensions,
                       fill_rgb=[128,128,128] if body['kind'] in ('cover', 'keep', *PAINT_KINDS) else None,
                       input_mime=mime if body['kind']=='original' else 'image/png', created=time.time())
            if painted:
                row.update(mask_metadata(body['mask'], *dimensions, body['kind']))
            if tiled:
                with Image.open(io.BytesIO(raw)) as opened:
                    source_dimensions = ImageOps.exif_transpose(opened).size
                row.update(tile_metadata(body['order'], *source_dimensions))
            # Claim the attempt before durable writes. An I/O failure must not
            # make an existing/partial intent disappear from live accounting.
            self.rows[identifier] = row
            self.condition_ids[condition] = identifier
            try:
                write_once(self.workspace / (identifier + '.intent.json'), row)
                with (self.workspace / (identifier + '.input')).open('xb') as stream:
                    stream.write(changed)
                    stream.flush()
                    import os
                    os.fsync(stream.fileno())
            except OSError:
                row.update(status='custody_failed', admission='not_admitted_native',
                           error='Input custody failed. No native model started; this attempt stays counted. '
                                 'Export the journal and repair storage before any new work.')
                return copy.deepcopy(row)
            try:
                self.engine.handle('POST', '/api/demo/flower-guides', {},
                                   dict(command_id=identifier, data_base64=base64.b64encode(changed).decode()))
            except Exception as error:
                # A transport/thread-start exception is NOT proof of rejection.
                row.update(status='admission_uncertain', admission='uncertain')
                if isinstance(error, RequestError):
                    try:
                        self.engine.handle('GET', '/api/demo/flower-guides/' + identifier, {}, None)
                    except RequestError as lookup:
                        if lookup.status == 404:
                            row.update(status='failed', admission='not_admitted_native',
                                       error='Native runtime refused this attempt. No retry or result substituted.')
                            self._save_terminal(identifier, row)
                    except Exception:
                        pass
            return self.get(identifier)

    def native_readiness(self):
        with self.lock:
            return self.engine.readiness()

    def get_tomato(self, identifier):
        with self.lock:
            self._collect()
            return self.tomato.get(identifier)

    def submit_tomato(self, body):
        raw = validate_tomato_request(body)
        identifier = body['command_id']
        with self.lock:
            self._collect()
            if identifier in self.rows:
                raise RequestError('Command ID already belongs to a Flowers input', 409)
            if identifier in self.tomato.rows:
                row = self.tomato.rows[identifier]
                if identifier in self.tomato.restored_ids:
                    raise RequestError('Use GET to recover this closed-generation Tomato command; no replay', 409)
                if row['input_sha256'] != hashlib.sha256(raw).hexdigest() or row['request'] != {'region': body['region']}:
                    raise RequestError('Command ID belongs to different Tomato input or region', 409)
                return self.tomato.get(identifier)
            self._admit_command()
            row = self.tomato.claim(body, raw)
            if row['status'] == 'custody_failed':
                return copy.deepcopy(row)
            try:
                self.engine.handle('POST', '/api/demo/tomato-experiments', {}, copy.deepcopy(body))
            except Exception as error:
                row.update(status='admission_uncertain', admission='uncertain')
                if isinstance(error, RequestError):
                    try:
                        self.engine.handle('GET', '/api/demo/tomato-experiments/' + identifier, {}, None)
                    except RequestError as lookup:
                        if lookup.status == 404:
                            row.update(status='failed', admission='not_admitted_native',
                                       error='Native runtime refused this Tomato attempt. No retry or fallback.')
                            self.tomato.save_terminal(identifier)
                    except Exception:
                        pass
            return self.get_tomato(identifier)

    def close(self):
        with self.lock:
            self._closing = True
        closed = self.engine.shutdown()
        self._stop.set()
        if self._watcher:
            self._watcher.join(timeout=2)
        with self.lock:
            self._collect()
        return closed


def handler(workshop, token):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def serve(self):
            status, mime, body = 200, 'application/json', b''
            entry = self.path in ('/workshop', '/workshop/')
            native_entry = self.path in ('/demo', '/demo/', '/demo-presenter/', '/demo-presenter/index.html')
            host = f'127.0.0.1:{self.server.server_port}'
            try:
                if self.headers.get('Host') != host or self.headers.get('Sec-Fetch-Site') == 'cross-site':
                    raise RequestError('Loopback same-origin access only', 403)
                # Retained field-guide photos/catalogue stay read-only. Every
                # live demo API requires its separate, narrowly scoped cookie.
                native_api = self.path.startswith('/api/demo/') and not (
                    self.command in ('GET', 'HEAD') and self.path.startswith('/api/demo/field-guide/'))
                if native_api:
                    cookie = SimpleCookie(self.headers.get('Cookie', ''))
                    if 'leaflab_native' not in cookie or not secrets.compare_digest(cookie['leaflab_native'].value, token):
                        raise RequestError('Open the native demo entry first', 401)
                    if self.headers.get('Origin') not in (None, 'http://' + host):
                        raise RequestError('Same-origin native access required', 403)
                    if self.headers.get('Transfer-Encoding') is not None:
                        raise RequestError('Chunked native requests are not accepted', 400)
                    if self.command == 'POST':
                        if self.headers.get('Origin') != 'http://' + host:
                            raise RequestError('Same-origin command required', 403)
                        if self.path != '/api/demo/tomato-experiments' or self.headers.get('Content-Type') != 'application/json':
                            raise RequestError('Unsupported native command', 405)
                        lengths = self.headers.get_all('Content-Length', [])
                        if len(lengths) != 1 or not lengths[0].isascii() or not lengths[0].isdigit():
                            raise RequestError('Bounded native command required', 413)
                        n = int(lengths[0])
                        if not 0 < n <= MAX_SOURCE_BODY:
                            raise RequestError('Bounded native command required', 413)
                        raw = self.rfile.read(n)
                        if len(raw) != n:
                            raise RequestError('Incomplete native command', 400)
                        value = workshop.submit_tomato(_strict_json(raw))
                        status = 202
                    elif self.command == 'GET':
                        if self.headers.get('Content-Length') not in (None, '0'):
                            raise RequestError('Native GET has no body', 400)
                        if self.path == '/api/demo/readiness':
                            value = workshop.native_readiness()
                        elif re.fullmatch('/api/demo/tomato-experiments/[a-f0-9]{32}', self.path):
                            value = workshop.get_tomato(self.path.rsplit('/', 1)[-1])
                        else:
                            raise RequestError('Native route unavailable', 404)
                    else:
                        raise RequestError('Unsupported native method', 405)
                    body = json.dumps(value, allow_nan=False).encode()
                elif self.path.startswith('/workshop/') and not entry:
                    cookie = SimpleCookie(self.headers.get('Cookie', ''))
                    if 'leaflab_workshop' not in cookie or not secrets.compare_digest(cookie['leaflab_workshop'].value, token):
                        raise RequestError('Open the workshop entry first', 401)
                    if self.headers.get('Origin') not in (None, 'http://' + host):
                        raise RequestError('Same-origin workshop access required', 403)
                    if self.command == 'POST':
                        if self.headers.get('Origin') != 'http://' + host:
                            raise RequestError('Same-origin command required', 403)
                        if self.path not in ('/workshop/jobs', '/workshop/sources') or self.headers.get('Content-Type') != 'application/json':
                            raise RequestError('Unsupported command', 405)
                        n = int(self.headers.get('Content-Length', '0'))
                        maximum = MAX_SOURCE_BODY if self.path == '/workshop/sources' else MAX_PAINT_BODY
                        if not 0 < n <= maximum:
                            raise RequestError('Bounded command required', 413)
                        request = _strict_json(self.rfile.read(n))
                        if (self.path == '/workshop/jobs' and n > 2048
                                and (type(request) is not dict or request.get('kind') not in PAINT_KINDS)):
                            raise RequestError('Legacy commands remain bounded to2048 bytes', 413)
                        if self.path == '/workshop/sources':
                            value = workshop.register_source(request)
                            status = 201
                        else:
                            value = workshop.submit(request)
                            status = 202
                    elif self.command != 'GET':
                        raise RequestError('Unsupported method', 405)
                    elif self.path == '/workshop/state':
                        value = workshop.state()
                    elif self.path == '/workshop/library':
                        value = workshop.library()
                    elif re.fullmatch('/workshop/source-images/(' + SOURCE_ID + '|flowers-74|flowers-4)', self.path):
                        mime, body = workshop.source_image(self.path.rsplit('/', 1)[1])
                    elif self.path == '/workshop/export':
                        value = workshop.export_snapshot()
                    else:
                        match = re.fullmatch('/workshop/(jobs|inputs)/([a-f0-9]{32})', self.path)
                        if not match:
                            raise RequestError('Route unavailable', 404)
                        value = workshop.get(match[2])
                        if match[1] == 'inputs':
                            body = (workshop.workspace / (match[2] + '.input')).read_bytes()
                            mime = value['input_mime']
                    if not body:
                        body = json.dumps(value, allow_nan=False).encode()
                elif self.command in ('GET', 'HEAD'):
                    name = ('workshop.html' if entry else 'demo.html' if self.path in ('/demo', '/demo/')
                            else 'flower-lab.html' if self.path in ('/flower-lab', '/flower-lab/')
                            else self.path.lstrip('/'))
                    if self.path.startswith('/demo-presenter/'):
                        name = self.path[len('/demo-presenter/'):]
                        if name == 'presentation-mode.mjs':
                            mime, body = 'text/javascript', (ROOT/'apps/presenter/presentation-mode.mjs').read_bytes()
                        else:
                            status, mime, body = retained.resolve_playground(workshop.packet, '/presenter/'+name, self.command)
                    elif name in FILES:
                        mime, body = FILES[name], (SOURCE / name).read_bytes()
                    else:
                        status, mime, body = retained.resolve_playground(workshop.packet, self.path, self.command)
                else:
                    raise RequestError('Unsupported method', 405)
            except RequestError as error:
                value = dict(error=str(error))
                if isinstance(error, NotAdmitted):
                    value.update(admission=error.admission, command_id=error.command_id)
                status, body = error.status, json.dumps(value).encode()
            except (ValueError, TypeError, OSError, KeyError):
                status, body = 400, b'{"error":"Invalid request or unavailable source; no fallback"}'
            self.send_response(status)
            self.send_header('Content-Type', mime)
            self.send_header('Content-Length', str(len(body)))
            self.send_header('Cache-Control', 'no-store')
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.send_header('Referrer-Policy', 'no-referrer')
            frame_ancestors = "'self'" if entry or self.path.startswith('/demo-presenter/') or self.path == '/demo-mixer.html' else "'none'"
            self.send_header('Content-Security-Policy', "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; font-src 'self'; connect-src 'self'; frame-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors "+frame_ancestors)
            if entry and status == 200:
                self.send_header('Set-Cookie', f'leaflab_workshop={token}; HttpOnly; SameSite=Strict; Path=/workshop')
            if native_entry and status == 200 and self.command == 'GET':
                self.send_header('Set-Cookie', f'leaflab_native={token}; HttpOnly; SameSite=Strict; Path=/api/demo')
            self.end_headers()
            if self.command != 'HEAD':
                self.wfile.write(body)

        do_GET = serve
        do_HEAD = serve
        do_POST = serve
        do_PUT = serve
        do_DELETE = serve
        do_OPTIONS = serve

    return Handler


class WorkshopHTTPServer(ThreadingHTTPServer):
    # TCPServer defaults to a five-connection listen backlog. The workshop
    # requests several same-origin static modules at once, so preserve the
    # protocol/threading behavior while bounding that burst queue explicitly.
    request_queue_size = 64


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--archive', type=Path, required=True)
    parser.add_argument('--assets-root', type=Path, required=True)
    parser.add_argument('--workspace', type=Path, required=True)
    parser.add_argument('--port', type=int, default=0)
    parser.add_argument('--resume-closed', action='store_true', help='Preserve a fully closed journal; no replay or history reset')
    parser.add_argument('--extend-limit', type=int, choices=[64, 128],
                        help='Once-only cumulative64 or closed-terminal64-to128 extension')
    parser.add_argument('--grant-upload-capacity', action='store_true',
                        help='Record the closed 128-to-160 allowance offline; do not start the server')
    args = parser.parse_args()
    if args.extend_limit is not None and not args.resume_closed:
        parser.error('--extend-limit requires --resume-closed')
    if args.grant_upload_capacity and (not args.resume_closed or args.extend_limit is not None):
        parser.error('--grant-upload-capacity requires --resume-closed without --extend-limit')
    packet = retained.review.Packet(archive=args.archive)
    if args.grant_upload_capacity:
        try:
            workshop = Workshop(packet, args.assets_root.resolve(), args.workspace, resume=True, grant_upload_capacity=True)
            print(json.dumps(dict(commands_preserved=workshop.command_count, limit=workshop.limit,
                                  remaining=workshop.limit-workshop.command_count, server_started=False)), flush=True)
        finally:
            packet.close()
        return
    server = None
    try:
        # Reserve the port before a resume marker or native service is created.
        server = WorkshopHTTPServer(('127.0.0.1', args.port), BaseHTTPRequestHandler)
        server.daemon_threads = True
        with resume_owner_lock(args.workspace, args.resume_closed):
            # A stop during journal validation waits until the owner can close;
            # it must not leave a newly written resume marker without closure.
            with graceful_termination(defer_initial=True) as termination:
                workshop = Workshop(packet, args.assets_root.resolve(), args.workspace, resume=args.resume_closed,
                                    extend_limit=args.extend_limit, unlimited_local=True)
                server.RequestHandlerClass = handler(workshop, secrets.token_urlsafe(32))
                try:
                    if not termination.requested:
                        workshop.start_watcher()
                    termination.activate()
                    print(json.dumps(dict(url=f'http://127.0.0.1:{server.server_port}/flower-lab',
                        workspace=str(args.workspace), max_pairs=workshop.capacity()['limit'],
                        run_policy=workshop.capacity()['run_policy'], models_loaded=False)), flush=True)
                    server.serve_forever()
                except KeyboardInterrupt:
                    pass
                finally:
                    termination.defer()
                    closed = workshop.close()
                    name = 'closure.json' if not workshop.generation else f'closure-{workshop.generation}.json'
                    write_once(args.workspace / name, dict(native_closed=closed, commands=workshop.command_count))
    finally:
        if server is not None:
            server.server_close()
        packet.close()


if __name__ == '__main__':
    main()
