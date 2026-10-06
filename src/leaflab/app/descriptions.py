"""Closed authenticated upload-description API; reads never load native models."""
import base64
import importlib.util
import sys
from pathlib import Path
from urllib.parse import unquote

from leaflab.storage import StorageError
from leaflab.descriptions.contracts import PROFILE_ID
from leaflab.descriptions.records import DescriptionRecords
from .evidence import EvidenceError, _fields, _integer


def upload_description_readiness(legacy_root, *, worker_busy=False):
    from leaflab.assistant import understand
    backend = understand.description_readiness(legacy_root)
    path = understand._snapshot(legacy_root)
    assets = path.is_dir() and not path.is_symlink() and all(
        (path/name).is_file() and not (path/name).is_symlink()
        for name in (*understand.SMALL,*understand.SHARDS))
    deps = all(importlib.util.find_spec(name) is not None for name in ('torch','transformers','PIL'))
    platform = sys.platform == 'darwin'
    accepted = backend['acceptance']
    if not platform: status = 'unsupported_platform'
    elif not deps: status = 'missing_dependencies'
    elif not assets: status = 'missing_assets'
    elif accepted in ('failed','invalid'): status = 'backend_refused'
    elif accepted == 'passed': status = 'backend_accepted'
    else: status = 'available_unverified'
    return dict(can_describe=bool(platform and backend['available']), status=status,
                dependencies_present=deps, assets_present=assets, platform_supported=platform,
                backend_acceptance=accepted, device_verified=False, worker_busy=bool(worker_busy),
                profile_id=PROFILE_ID, model_id=understand.MODEL, model_revision=understand.REVISION,
                integration_verification='not_verified', limitations=[
                    'Historical backend acceptance is not verification of this upload integration or this device.',
                    'MPS float16 is required; presence does not prove device availability.',
                    'AI-generated description; may contain mistakes. Not diagnosis or treatment advice.'])


class DescriptionsService:
    def __init__(self, store, legacy_root, controller):
        self.store, self.root, self.controller = store, Path(legacy_root), controller
        self.records = DescriptionRecords(store)
        controller.attach_descriptions(self.records)

    def handle(self, method, path, query, body):
        try:
            return self._handle(method, path, query, body)
        except StorageError as exc:
            status = 409 if exc.code in ('conflict','active_job') else 404 if exc.code == 'not_found' else 400
        # Raise after discarding storage/third-party exception context.
        raise EvidenceError('Description operation refused; check input identity, capacity and state.', status)

    def _handle(self, method, path, query, body):
        prefix = '/api/descriptions/'
        if not path.startswith(prefix): raise EvidenceError('Not found.', 404)
        parts = [unquote(p) for p in path[len(prefix):].split('/')]
        records = self.records
        if method == 'GET' and parts == ['readiness']:
            _fields(query, set())
            with self.controller._lock:
                busy = self.controller._process is not None or self.controller._lens_process is not None
            return 200, {'readiness':upload_description_readiness(self.root, worker_busy=busy)}, 'application/json'
        if method == 'POST' and parts == ['import']:
            _fields(query, set()); _fields(body, {'command_id','data_base64'}, {'command_id','data_base64'})
            encoded = body['data_base64']
            if type(encoded) is not str or len(encoded) > 4*((8*2**20+2)//3):
                raise ValueError('Image exceeds import limit.')
            data = base64.b64decode(encoded, validate=True)
            if base64.b64encode(data).decode('ascii') != encoded: raise ValueError('Noncanonical image encoding.')
            prior = records.get_import_by_command(body['command_id'])
            result = records.admit_upload(body['command_id'], data)
            return (200 if prior else 201), result, 'application/json'
        if method == 'GET' and len(parts) == 3 and parts[:2] == ['imports','by-command']:
            _fields(query, set())
            result = records.get_import_by_command(parts[2])
            if result is None: raise EvidenceError('Import not found.',404)
            return 200, result, 'application/json'
        if method == 'GET' and len(parts) == 3 and parts[0] == 'images' and parts[2] == 'preview':
            _fields(query, set())
            return 200, records.read_preview(parts[1]), 'image/jpeg'
        if parts == ['jobs']:
            if method == 'GET':
                _fields(query, {'offset','limit'})
                return 200, records.list_jobs(_integer(query.get('offset','0'),0,100000),
                    _integer(query.get('limit','20'),1,100)), 'application/json'
            if method == 'POST':
                _fields(query, set()); _fields(body, {'command_id','image_id'}, {'command_id','image_id'})
                prior = records.get_by_command(body['command_id'])
                job = self.controller.submit_description(body['command_id'], body['image_id'])
                return (200 if prior else 201), {'job':job}, 'application/json'
        if method == 'GET' and len(parts) == 3 and parts[:2] == ['jobs','by-command']:
            _fields(query, set())
            job = records.get_by_command(parts[2])
            if job is None: raise EvidenceError('Description not found.',404)
            return 200, {'job':job}, 'application/json'
        if method == 'GET' and len(parts) == 2 and parts[0] == 'jobs':
            _fields(query, set())
            return 200, {'job':records.get(parts[1])}, 'application/json'
        if method == 'POST' and len(parts) == 3 and parts[0] == 'jobs' and parts[2] == 'cancel':
            _fields(query, set()); _fields(body, set())
            return 200, {'job':self.controller.cancel_description(parts[1])}, 'application/json'
        raise EvidenceError('Not found.',404)
