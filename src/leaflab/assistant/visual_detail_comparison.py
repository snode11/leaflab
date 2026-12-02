"""Fixed four-slot development operator. Main alone admits native execution.

Help/check never loads a model or touches the app. The baseline, defaults and
previous comparator are untouched. Only their proven lifecycle primitives are
composed here; their exhausted operator and record writer are never invoked.
"""
import copy
import hashlib
import json
import math
import multiprocessing
from pathlib import Path
import shutil
import socket
import time
from contextlib import contextmanager
from unittest.mock import patch

from leaflab.app import launcher
from leaflab.app.assistant import execute_assistant_job
from leaflab.assistant.collections import AssistantCollections
from leaflab.assistant.records import AssistantRecords
from leaflab.evidence.collection import SOURCE_PATH, SOURCE_SHA, IMAGE_ROOT, SMOKE_ROOT, SMOKE_PINS
from leaflab.storage import Store
from leaflab.storage.files import directory, read_bytes, used_bytes, write_blob, sync_directory
from . import understand, visual_detail as candidate, visual_detail_contract as contract
from . import description_comparison as prior

RUN_ID = contract.RUN_ID
SPEC = 'docs/superpowers/specs/2026-10-02-visual-detail-contract-design.md'
ADMISSION_SHA = SOURCE_SHA
TRAINING_COUNT = 580
MIN_FREE = 15*1024**3
EVIDENCE_LIMIT = 8*1024**2
RECORD_LIMIT = 65536
PARITY = dict(status='unverified', sha256=None, reason='not_instrumented')
CASES = (
    dict(case_id='c01', item_id='3d107e7f636bcad6d06ea4e21b2d5957',
         input_sha256='19b4612394db43d9a0862de724f99cabeda49743688447a75ad1ad870f90425b',
         filename='5f14b46a718416d2dfd9e1a641664e154068219c0587d12665354a1bf7ea549f.jpg',
         source='plantseg', split='train'),
    dict(case_id='control', item_id='00087487f7c3912d0c43a098c5575444',
         input_sha256='3ed8ea90fa4af2f7b651beb30eefe84b789bac9684c77503b672de759f70bca7',
         filename='0bd69fc2ee04008f0cdad9f6cd87637c686717618388771cdba6e6f4e67aa0f0.jpg',
         source='plantseg', split='train'),
)
SLOTS = (
    (1, 'c01', 'baseline', RUN_ID+'_baseline_c01', 128),
    (2, 'c01', candidate.POLICY_ID, RUN_ID+'_candidate_c01', 384),
    (3, 'control', candidate.POLICY_ID, RUN_ID+'_candidate_control', 384),
    (4, 'control', 'baseline', RUN_ID+'_baseline_control', 128),
)
# Closed small-code snapshot includes restoration and storage dependencies.
SOURCE_FILES = tuple('src/leaflab/'+name+'.py' for name in (
    '__init__', 'app/__init__', 'app/__main__', 'app/assistant', 'app/backup_import',
    'app/evidence', 'app/jobs', 'app/launcher', 'app/schema', 'app/server', 'app/workbench',
    'app/worker', 'artifacts/__init__', 'artifacts/catalog', 'artifacts/paths', 'artifacts/summary',
    'assistant/__init__', 'assistant/collections', 'assistant/description_comparison',
    'assistant/diagnostics', 'assistant/exports', 'assistant/observation_first', 'assistant/records',
    'assistant/retrieval', 'assistant/retrieval_assets', 'assistant/understand', 'assistant/visual_detail',
    'assistant/visual_detail_contract', 'assistant/visual_detail_comparison', 'evidence/__init__',
    'evidence/collection', 'evidence/decision', 'evidence/lens', 'evidence/persistence',
    'evidence/robustness', 'evidence/robustness_store', 'inference/__init__', 'inference/contracts',
    'inference/session', 'models/__init__', 'models/legacy', 'quality/__init__', 'quality/judging',
    'quality/pool', 'quality/runner', 'quality/scoring', 'storage/__init__', 'storage/backup',
    'storage/errors', 'storage/exports', 'storage/files', 'storage/images', 'storage/schema',
    'storage/store', 'storage/validation'))
TEST_FILES = tuple('tests/leaflab/'+name+'.py' for name in (
    'assistant/test_visual_detail_contract', 'assistant/test_visual_detail', 'assistant/test_visual_detail_comparison',
    'assistant/test_observation_first', 'assistant/test_description_comparison', 'assistant/test_assistant_understand',
    'assistant/test_assistant_records', 'assistant/test_assistant_backend', 'assistant/test_assistant_diagnostics',
    'app/test_app_server_launcher', 'assistant/test_assistant_collections', 'evidence/test_evidence_collection',
    'conftest'))
OPERATOR_RECORDS = ('manifest.json', 'planned.json', 'intervention.json', 'lifecycle.json',
                    'execution.json', 'sidecar-2.json', 'sidecar-3.json') + tuple(
    f'{kind}-{n}.json' for kind in ('dispatch', 'slot', 'network', 'failure') for n in range(1, 5))
POSTRUN_RECORDS = ('main_verification.json', 'assessment_member_c.json') + tuple(
    f'assessment-slot-{n}.json' for n in range(1, 5))
STORE_FILES = ('store/leaflab.sqlite3', 'store/.storage.lock', 'store/leaflab.sqlite3-wal',
               'store/leaflab.sqlite3-shm', 'store/leaflab.sqlite3-journal')
STORE_DIRS = ('store', 'store/blobs', 'store/previews', 'store/exports', 'store/tmp')
LIMITS = dict(attempts=4, call_seconds=300, model_seconds=1200, orchestration_seconds=120,
    total_seconds=1320, preparation_bytes=262144, record_bytes=65536, evidence_bytes=8388608,
    quota_bytes=2147483648, min_free_bytes=16106127360, raw_retention_bytes=32768,
    contract_raw_bytes=4096, value_bytes=512, value_code_points=256, value_words=32,
    total_words=96, matches=128, cues=256)
ANCHORS = dict(c01=['close-up green leaf', 'broad irregular brown/gray altered-looking patch',
    'crack-like/dry-looking surface appearance', 'visible veins',
    'surrounding green relatively continuous tissue'],
    control=['multiple green leaves', 'irregular brown/yellow varying/scattered marks',
             'curled/folded margins', 'partly occluded green fruit-like form behind leaves',
             'background foliage'])


class ComparisonError(ValueError):
    def __init__(self, code):
        allowed = {'identity_changed', 'unknown_owner', 'lifecycle_failed', 'child_exit_unproven',
                   'publication_failed', 'record_limit', 'size_limit', 'low_disk', 'quota_exceeded',
                   'deadline_exceeded', 'budget_exhausted', 'existing_run', 'network_denied',
                   'runtime_failure', 'worker_failure', 'process_interrupted', 'invalid_image',
                   'unavailable', 'cancelled', 'sidecar_failed', 'raw_retention_failed'}
        self.code = code if type(code) is str and code in allowed else 'runtime_failure'
        super().__init__('Visual-detail comparison unavailable: '+self.code+'.')


def _require(ok, code='identity_changed'):
    if not ok:
        raise ComparisonError(code)


def _source_root():
    return Path(__file__).absolute().parents[3]


def _canonical(value):
    _require(contract._primitive(value), 'publication_failed')
    return contract._canonical(value)


def _decode(raw):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            _require(key not in result, 'publication_failed')
            result[key] = value
        return result
    code = None
    value = None
    try:
        value = json.loads(raw, object_pairs_hook=unique,
            parse_constant=lambda _: (_ for _ in ()).throw(ValueError()))
        _canonical(value)
    except Exception:
        code = 'publication_failed'
    if code:
        raise ComparisonError(code) from None
    return value


def _collections(legacy_root, store):
    return AssistantCollections(legacy_root, store)


def _store(root):
    return Store(root, quota_bytes=2*1024**3, min_free_bytes=MIN_FREE)


def _slots():
    return [dict(slot=n, case_id=case, condition_id=condition,
                 planned_command_id=command, max_new_tokens=cap)
            for n, case, condition, command, cap in SLOTS]


def planned_rows():
    rows = []
    for slot in _slots():
        row = {k: slot[k] for k in ('slot', 'case_id', 'condition_id', 'planned_command_id')}
        row.update(attempted=False, command_id=None, job_id=None, execution_status='unattempted',
            stop_reason=None, error_code=None, dispatch_status=None, native_completion_status=None,
            child_exitcode=None, child_drained=None, intervention_required=False, cleanup_errors=[],
            result_record=None, result_record_sha256=None, raw_text_sha256=None,
            durable_publication=False, sidecar_record=None, sidecar_sha256=None,
            sidecar_publication=False, contract_status=None, wording_status=None, completion_reason=None,
            truncated=None, cold_seconds=None, adapter_seconds=None, input_tokens=None, output_tokens=None,
            resource_admission=None, parity=copy.deepcopy(PARITY))
        rows.append(row)
    return rows


def _profile(condition, sources, prompt_sha):
    value = dict(model_id=understand.MODEL, model_revision=understand.REVISION, device='mps',
        precision='float16', attention='eager', torch_version='2.11.0', transformers_version='4.57.6',
        max_pixels=200704, max_input_tokens=1536, max_new_tokens=384 if condition == candidate.POLICY_ID else 128,
        do_sample=False, num_beams=1, weights_sha256=copy.deepcopy(contract.WEIGHTS), prompt_sha256=prompt_sha)
    if condition == candidate.POLICY_ID:
        value.update(description_policy_id=candidate.POLICY_ID,
                     producer_sha256=sources['src/leaflab/assistant/visual_detail.py'],
                     base_producer_sha256=candidate.BASELINE_SHA256)
    return value


def _admission(collections):
    evidence = collections.evidence
    _require(evidence.manifest_sha256 == ADMISSION_SHA)
    _require(len(collections.items('source')) == TRAINING_COUNT)
    models = evidence.availability['models']
    _require(type(models) is dict and set(models) == set(SMOKE_PINS))
    dependencies = {}
    for model, pins in SMOKE_PINS.items():
        availability = models[model]
        _require(type(availability) is str and availability in ('available', 'missing'))
        dependencies[model] = dict(predictions_path=f'{SMOKE_ROOT}/smoke_{model}/predictions.jsonl',
            predictions_sha256=pins[0], summary_path=f'{SMOKE_ROOT}/smoke_{model}/summary.json',
            summary_sha256=pins[1], checkpoint_sha256=pins[2], availability=availability)
    return dict(manifest_path=SOURCE_PATH, manifest_sha256=ADMISSION_SHA, image_root=IMAGE_ROOT,
                scope='source_training_only', training_count=TRAINING_COUNT,
                prediction_dependencies=dependencies)


def _admit_cases(collections):
    code = None
    try:
        for case in CASES:
            item = collections.get_item(case['item_id'])
            raw = collections.evidence._record(case['item_id'])
            _require(item['source'] == case['source'] == 'plantseg' and item['split'] == case['split'] == 'train')
            _require(item['image_sha256'] == case['input_sha256'])
            _require(Path(raw['image_path']).name == case['filename'])
            _require(hashlib.sha256(collections.read_image(case['item_id'])).hexdigest() == case['input_sha256'])
    except Exception:
        code = 'identity_changed'
    if code:
        raise ComparisonError(code) from None


def verify_sources(source_sha256s):
    code = None
    try:
        _require(type(source_sha256s) is dict and set(source_sha256s) == set(SOURCE_FILES))
        _require(source_sha256s['src/leaflab/assistant/understand.py'] == candidate.BASELINE_SHA256)
        for name, digest in source_sha256s.items():
            _require(contract._hash(digest))
            read_bytes(_source_root()/name, 1024**2, digest)
        candidate.verify_baseline()
    except Exception:
        code = 'identity_changed'
    if code:
        raise ComparisonError(code) from None


def _verify_manifest_inputs(manifest, legacy_root):
    """Freeze covers source, tests, spec and the exact prompt, not source alone."""
    code = None
    try:
        verify_sources(manifest['source_sha256s'])
        _require(type(manifest['test_sha256s']) is dict and set(manifest['test_sha256s']) == set(TEST_FILES))
        for name, digest in manifest['test_sha256s'].items():
            _require(contract._hash(digest))
            read_bytes(_source_root()/name, 1024**2, digest)
        _require(manifest['spec']['path'] == SPEC and contract._hash(manifest['spec']['sha256']))
        read_bytes(Path(legacy_root)/SPEC, 262144, manifest['spec']['sha256'])
        for key, system, prompt in [('baseline', understand.SYSTEM, understand.PROMPT),
                                    ('candidate', candidate.SYSTEM, candidate.PROMPT)]:
            _require(manifest[key] == dict(system=system, prompt=prompt,
                prompt_sha256=hashlib.sha256((system+'\n'+prompt).encode()).hexdigest()))
    except Exception:
        code = 'identity_changed'
    if code:
        raise ComparisonError(code) from None


def freeze_manifest(legacy_root):
    code = None
    value = None
    try:
        candidate.verify_baseline()
        sources = {name: hashlib.sha256(read_bytes(_source_root()/name, 1024**2)).hexdigest()
                   for name in SOURCE_FILES}
        prompts = {name: dict(system=system, prompt=prompt,
            prompt_sha256=hashlib.sha256((system+'\n'+prompt).encode()).hexdigest())
            for name, system, prompt in [('baseline', understand.SYSTEM, understand.PROMPT),
                                        ('candidate', candidate.SYSTEM, candidate.PROMPT)]}
        collections = _collections(legacy_root, None)
        value = dict(schema_version=1, kind='visual_detail_comparison_manifest', run_id=RUN_ID,
            policy_id=candidate.POLICY_ID, parser_id=contract.PARSER, wording_rules_id=contract.RULES_ID,
            spec=dict(path=SPEC, sha256=hashlib.sha256(read_bytes(Path(legacy_root)/SPEC, 262144)).hexdigest()),
            source_sha256s=sources,
            test_sha256s={name: hashlib.sha256(read_bytes(_source_root()/name, 1024**2)).hexdigest()
                          for name in TEST_FILES},
            **prompts, native_profiles={condition: _profile(condition, sources, prompts[prompt]['prompt_sha256'])
                for condition, prompt in [('baseline', 'baseline'), (candidate.POLICY_ID, 'candidate')]},
            source_admission=_admission(collections), cases=copy.deepcopy(list(CASES)), slots=_slots(),
            anchors=copy.deepcopy(ANCHORS), preparation=dict(exif_transpose=True, mode='RGB',
                thumbnail=[448,448], upscale=False, metadata_removed=True,
                max_encoded_bytes=8388608, max_source_pixels=20000000),
            limits=copy.deepcopy(LIMITS), parity=copy.deepcopy(PARITY),
            file_policy=dict(operator_records=list(OPERATOR_RECORDS), store_files=list(STORE_FILES),
                             store_directories=list(STORE_DIRS), postrun_records=list(POSTRUN_RECORDS)))
        _require(len(_canonical(value)) <= RECORD_LIMIT, 'record_limit')
        verify_sources(sources)
    except ComparisonError as exc:
        code = exc.code
    except Exception:
        code = 'identity_changed'
    if code:
        raise ComparisonError(code) from None
    return value


def check_capacity(root, additional):
    _require(type(additional) is int and additional >= 0, 'record_limit')
    root = Path(root)
    parent = root
    while not parent.exists():
        _require(not parent.is_symlink(), 'identity_changed')
        parent = parent.parent
    free = shutil.disk_usage(parent).free
    used = used_bytes(root) if root.exists() else 0
    _require(free >= MIN_FREE+additional, 'low_disk')
    _require(used+additional <= EVIDENCE_LIMIT, 'size_limit')
    _require(used+additional <= 2*1024**3, 'quota_exceeded')
    return dict(free_bytes=free, record_bytes=used, reserved_bytes=additional,
                min_free_bytes=MIN_FREE, max_records_bytes=EVIDENCE_LIMIT)


def write_record(root, name, value):
    _require(type(name) is str and name in OPERATOR_RECORDS, 'publication_failed')
    code = None
    digest = None
    try:
        raw = _canonical(value)
        _require(len(raw) <= RECORD_LIMIT, 'record_limit')
        check_capacity(root, len(raw))
        write_blob(Path(root)/name, raw)
        # Existing readable bytes still require confirmed directory durability.
        sync_directory(Path(root))
        digest = hashlib.sha256(raw).hexdigest()
        read_bytes(Path(root)/name, RECORD_LIMIT, digest)
    except ComparisonError as exc:
        code = exc.code
    except Exception:
        code = 'publication_failed'
    if code:
        raise ComparisonError(code) from None
    return digest


def validate_published_job(job, slot, manifest):
    code = None
    try:
        declaration = next(v for v in manifest['slots'] if v['slot'] == slot['slot'])
        contract.validate_job(job, declaration, manifest)
        _require(job['phase'] == 'finished' and all(type(job[k]) is str and bool(job[k])
                  for k in ('created_at', 'updated_at')))
        _require(len(_canonical(job)) <= RECORD_LIMIT, 'record_limit')
    except Exception:
        code = 'publication_failed'
    if code:
        raise ComparisonError(code) from None


def _inventory(root):
    allowed = set(OPERATOR_RECORDS) | set(POSTRUN_RECORDS) | set(STORE_FILES)
    values = {}
    for path in sorted(Path(root).rglob('*')):
        name = str(path.relative_to(root))
        _require(not path.is_symlink(), 'publication_failed')
        if path.is_dir():
            _require(name in STORE_DIRS, 'publication_failed')
            directory(path)
        else:
            _require(name in allowed, 'publication_failed')
            raw = read_bytes(path, EVIDENCE_LIMIT if name in STORE_FILES else RECORD_LIMIT)
            if name != 'execution.json' and name not in POSTRUN_RECORDS:
                values[name] = hashlib.sha256(raw).hexdigest()
    _require(used_bytes(root) <= EVIDENCE_LIMIT, 'size_limit')
    return values


def reconcile_existing(root, manifest):
    """Read-only authentication; no Store connection, repair, retry or inference."""
    directory(root)
    _require(_decode(read_bytes(root/'manifest.json', RECORD_LIMIT)) == manifest)
    actual = _inventory(root)
    if not (root/'execution.json').exists():
        rows = planned_rows()
        for row in rows:
            name = f"dispatch-{row['slot']}.json"
            if name in actual:
                intent = _decode(read_bytes(root/name, RECORD_LIMIT))
                _require(intent['planned_command_id'] == row['planned_command_id'])
                row.update(attempted=True, command_id=intent['command_id'], job_id=intent['job_id'],
                    execution_status='unauthenticated', dispatch_status='unknown',
                    native_completion_status='unknown', stop_reason='existing_run')
        return dict(status='incomplete', stop_reason='existing_run', rows=rows,
                    attempted_slots=sum(r['attempted'] for r in rows))
    execution = _decode(read_bytes(root/'execution.json', RECORD_LIMIT))
    _require(set(execution) == {'schema_version', 'kind', 'run_id', 'status', 'stop_reason', 'rows',
        'attempted_slots', 'model_seconds', 'orchestration_seconds', 'total_seconds',
        'resource_admission', 'resource_before_final', 'lifecycle_record', 'lifecycle', 'output_sha256s'})
    _require(execution['run_id'] == RUN_ID and execution['output_sha256s'] == actual)
    _require(execution['lifecycle'] == _decode(read_bytes(root/'lifecycle.json', RECORD_LIMIT)))
    _require(len(execution['rows']) == 4)
    for row, declaration in zip(execution['rows'], manifest['slots']):
        _require(set(row) == set(planned_rows()[0]))
        _require(all(row[k] == declaration[k] for k in ('slot', 'case_id', 'condition_id', 'planned_command_id')))
        if row['result_record'] is not None:
            name = f"slot-{row['slot']}.json"
            _require(row['result_record'] == name and row['result_record_sha256'] == actual[name])
            raw = _decode(read_bytes(root/name, RECORD_LIMIT, row['result_record_sha256']))
            _require(set(raw) == {'schema_version','kind','run_id','slot','case_id',
                'condition_id','job','source_sha256s','parity'})
            _require(raw['run_id'] == RUN_ID and raw['source_sha256s'] == manifest['source_sha256s'])
            _require(raw['job']['id'] == row['job_id'] and raw['job']['command_id'] == row['command_id'])
            if row['durable_publication']:
                validate_published_job(raw['job'], row, manifest)
                _require(hashlib.sha256(raw['job']['result']['text'].encode()).hexdigest() == row['raw_text_sha256'])
            if row['sidecar_publication']:
                side_name = f"sidecar-{row['slot']}.json"
                _require(row['sidecar_record'] == side_name and row['sidecar_sha256'] == actual[side_name])
                value = _decode(read_bytes(root/side_name, RECORD_LIMIT, row['sidecar_sha256']))
                contract.validate_sidecar(value, job=raw['job'], slot=declaration, manifest=manifest,
                    result_record_sha256=actual[name], manifest_sha256=actual['manifest.json'])
    return execution


def _lifecycle_record(receipt):
    keys = ('quiesced', 'exclusive', 'shutdown_response', 'owner_exit', 'ownership_receipt_sha256',
        'restoration', 'restoration_error', 'restored_pid', 'restored_port', 'overrun',
        'intervention_required', 'error', 'pending_control', 'lifecycle_seconds')
    return {k: receipt.get(k) for k in keys}


def _finalize(root, receipt):
    """Cache bytes once; interruption after publication reconciles identical bytes."""
    if receipt.get('_sources') is not None:
        verify_sources(receipt['_sources'])
    frozen = receipt.get('_frozen')
    if frozen is None:
        lifecycle = _lifecycle_record(receipt)
        execution = copy.deepcopy(receipt.get('_execution'))
        if execution is not None:
            elapsed = max(0., time.monotonic()-receipt['_started'])
            cold = sum(r['cold_seconds'] or 0 for r in execution['rows'])
            execution.update(model_seconds=cold, orchestration_seconds=max(0., elapsed-cold),
                total_seconds=elapsed, lifecycle_record='lifecycle.json', lifecycle=lifecycle)
            if (cold > 1200 or elapsed-cold > 120 or elapsed > 1320 or receipt.get('overrun')
                    or receipt.get('pending_control') or receipt.get('error')
                    or receipt['restoration'] == 'failed'):
                execution.update(status='incomplete', stop_reason=receipt.get('error') or 'lifecycle_failed')
        frozen = dict(lifecycle=lifecycle, execution=execution)
        receipt['_frozen'] = frozen
    write_record(root, 'lifecycle.json', frozen['lifecycle'])
    execution = frozen['execution']
    if execution is not None:
        if execution['output_sha256s'] is None:
            execution['output_sha256s'] = _inventory(root)
            execution['resource_before_final'] = check_capacity(root, 2*RECORD_LIMIT)
        write_record(root, 'execution.json', execution)
        receipt['_execution'].clear()
        receipt['_execution'].update(copy.deepcopy(execution))


@contextmanager
def exclusive_comparison(app_workspace, legacy_root, owned_app, receipt, *, evidence_root):
    """Launch exclusion persists through natural drain, restoration and finalization."""
    code = None
    quiesced = False
    started = time.monotonic()
    receipt.update(restoration='not_required', quiesced=False, exclusive=False, overrun=False,
                   intervention_required=False)
    try:
        workspace = directory(app_workspace)
        with launcher.locked(workspace/'.app-launch.lock', blocking=False):
            try:
                instance = launcher.read_instance(workspace)
                if instance is not None:
                    expected = prior._owned_identity(owned_app, instance, workspace, legacy_root)
                    # Restoration must originate from the exact complete frozen package.
                    sources = receipt.get('_sources')
                    if sources is not None:
                        for name, digest in sources.items():
                            read_bytes(owned_app.package_root/name, 1024**2, digest)
                    prior._assert_idle(workspace, instance)
                    _require(prior._observe_owner(owned_app.pid) == expected, 'unknown_owner')
                    _require(launcher.read_instance(workspace) == instance, 'unknown_owner')
                    shutdown_error = False
                    try:
                        prior._app_request(instance, '/api/shutdown', body={'mode':'finish_current'})
                    except Exception:
                        shutdown_error = True
                    except (KeyboardInterrupt, SystemExit) as exc:
                        prior._defer_control(receipt, type(exc))
                        shutdown_error = True
                    receipt['shutdown_response'] = 'unknown' if shutdown_error else 'accepted'
                    _require(prior._wait_app_exit(owned_app, expected, receipt, started), 'unknown_owner')
                    quiesced = True
                    receipt.update(quiesced=True, ownership_receipt_sha256=owned_app.prior_receipt_sha256)
                    _require(not receipt.get('pending_control'), 'cancelled')
                    _require(not shutdown_error and not receipt.get('intervention_required'), 'lifecycle_failed')
                    _require(not receipt['overrun'], 'budget_exhausted')
                elif owned_app is not None:
                    _require(prior._observe_owner(owned_app.pid) is None, 'unknown_owner')
                with launcher.locked(workspace/'.app-server.lock', blocking=False):
                    _require(launcher.read_instance(workspace) == instance, 'unknown_owner')
                    receipt['exclusive'] = True
                    try:
                        yield
                    except (KeyboardInterrupt, SystemExit) as exc:
                        prior._defer_control(receipt, type(exc))
            except prior.ComparisonError as exc:
                code = exc.code
                receipt['error'] = code
            except ComparisonError as exc:
                code = exc.code
                receipt['error'] = code
            except Exception:
                code = 'lifecycle_failed'
                receipt['error'] = code
            finally:
                if quiesced:
                    # Restore once, never repeat a launch after an uncertain return.
                    prior._restore_app(owned_app, workspace, legacy_root, receipt)
                receipt['lifecycle_seconds'] = max(0., time.monotonic()-started)
                if Path(evidence_root).is_dir():
                    while True:
                        try:
                            _finalize(Path(evidence_root), receipt)
                            break
                        except (KeyboardInterrupt, SystemExit) as exc:
                            prior._defer_control(receipt, type(exc))
                        except ComparisonError as exc:
                            code = code or exc.code
                            receipt['error'] = code
                            break
                        except Exception:
                            code = code or 'publication_failed'
                            receipt['error'] = code
                            break
    except Exception:
        code = code or 'lifecycle_failed'
    if receipt.get('pending_control'):
        control = KeyboardInterrupt if receipt['pending_control'] == 'KeyboardInterrupt' else SystemExit
        raise control() from None
    if code:
        raise ComparisonError(code) from None


@contextmanager
def offline_child():
    """Child-only DNS/client denial, not a general native sandbox."""
    attempted = {'network_denied': False}
    def deny(*args, **kwargs):
        attempted['network_denied'] = True
        raise understand.DescriptionError('runtime_failure')
    with patch.object(socket.socket, 'connect', deny), patch.object(socket.socket, 'connect_ex', deny), \
         patch.object(socket, 'create_connection', deny), patch.object(socket, 'getaddrinfo', deny), \
         patch.object(socket, 'gethostbyname', deny), patch.object(socket, 'gethostbyname_ex', deny):
        yield attempted


def run_slot_child(store_root, legacy_root, job_id, slot_number, manifest):
    _verify_manifest_inputs(manifest, Path(legacy_root))
    _require(type(slot_number) is int and 1 <= slot_number <= 4)
    store = _store(Path(store_root))
    collections = _collections(Path(legacy_root), store)
    _require(_admission(collections) == manifest['source_admission'])
    _admit_cases(collections)
    records = AssistantRecords(store, collections)
    slot = manifest['slots'][slot_number-1]
    case = next(c for c in manifest['cases'] if c['case_id'] == slot['case_id'])
    job = records.get_job(job_id)
    _require(job['command_id'] == slot['planned_command_id'] and job['request'] == {'item_id':case['item_id']})
    producer = understand.describe_image if slot['condition_id'] == 'baseline' else candidate.describe_visual_detail
    def captioner(data, *, legacy_root):
        code = None
        value = None
        try:
            value = producer(data, legacy_root=legacy_root)
        except understand.DescriptionError as exc:
            code = exc.code
        if code == 'raw_retention_failed':
            write_record(Path(store_root).parent, f'failure-{slot_number}.json',
                         dict(slot=slot_number, error_code=code))
        if code:
            raise understand.DescriptionError(code) from None
        _require(len(_canonical(value)) <= RECORD_LIMIT, 'record_limit')
        return value
    with offline_child() as network:
        execute_assistant_job(records, collections, Path(legacy_root), job_id, captioner=captioner)
    if network['network_denied']:
        write_record(Path(store_root).parent, f'network-{slot_number}.json',
                     dict(slot=slot_number, error_code='network_denied'))


def _process(**kwargs):
    return multiprocessing.get_context('spawn').Process(**kwargs)


def _execute_slot(records, collections, row, manifest):
    started = time.monotonic()
    child = job = None
    error = control = None
    root = records.store.root.parent
    try:
        _verify_manifest_inputs(manifest, collections.evidence.legacy_root)
        _require(_admission(_collections(collections.evidence.legacy_root, None)) == manifest['source_admission'])
        _admit_cases(collections)
        row['resource_admission'] = check_capacity(root, 2*1024**2)
        _require(not any(j['command_id'] == row['planned_command_id'] for j in records.list_jobs()), 'existing_run')
        case = next(c for c in manifest['cases'] if c['case_id'] == row['case_id'])
        request = {'item_id':case['item_id']}
        _require(len(_canonical(request)) <= RECORD_LIMIT, 'record_limit')
        job = records.enqueue(row['planned_command_id'], 'describe', request)
        row.update(attempted=True, command_id=job['command_id'], job_id=job['id'], dispatch_status='intent_recorded')
        write_record(root, f"dispatch-{row['slot']}.json", dict(slot=row['slot'],
            planned_command_id=row['planned_command_id'], command_id=job['command_id'], job_id=job['id'],
            dispatch_status='intent_recorded', native_completion_status='unknown'))
        _require(time.monotonic()-started < 300, 'deadline_exceeded')
        child = _process(target=run_slot_child, args=(str(records.store.root),
            str(collections.evidence.legacy_root), job['id'], row['slot'], manifest), daemon=False)
        child.start()
        row['dispatch_status'] = 'started'
        child.join(timeout=max(0., 300-(time.monotonic()-started)))
        if child.is_alive() or time.monotonic()-started > 300:
            error = 'deadline_exceeded'
    except ComparisonError as exc:
        error = exc.code
    except Exception:
        error = 'runtime_failure'
    except (KeyboardInterrupt, SystemExit) as exc:
        control = type(exc)
        error = 'cancelled'
    finally:
        if child is not None:
            drained = {}
            prior._drain_owned(child, drained, evidence_root=None)
            for k in ('child_drained', 'child_exitcode', 'intervention_required', 'cleanup_errors'):
                if k in drained:
                    row[k] = drained[k]
            if drained.get('error'):
                error = drained['error']
            if drained.get('intervention_required'):
                try:
                    write_record(root, 'intervention.json', dict(slot=row['slot'], error_code='child_exit_unproven'))
                except Exception:
                    error = error or 'publication_failed'
        row['cold_seconds'] = max(0., time.monotonic()-started) if row['attempted'] else None
    if row['cleanup_errors']:
        error = error or 'worker_failure'
    if child is not None and (type(row['child_exitcode']) is not int or row['child_exitcode'] != 0):
        error = error or 'worker_failure'
    if job is not None:
        job = records.get_job(job['id'])
        if job['status'] in ('queued', 'running'):
            records.fail_job(job['id'], 'deadline_exceeded' if error == 'deadline_exceeded' else 'process_interrupted')
            job = records.get_job(job['id'])
        for kind, code in [('failure', 'raw_retention_failed'), ('network', 'network_denied')]:
            path = root/f"{kind}-{row['slot']}.json"
            if path.exists() or path.is_symlink():
                _require(_decode(read_bytes(path, RECORD_LIMIT)) == {'slot':row['slot'], 'error_code':code})
                error = code
        if job['status'] != 'completed':
            error = error or job['error'] or 'runtime_failure'
        name = f"slot-{row['slot']}.json"
        raw = dict(schema_version=1, kind='visual_detail_slot', run_id=RUN_ID, slot=row['slot'],
            case_id=row['case_id'], condition_id=row['condition_id'], job=job,
            source_sha256s=manifest['source_sha256s'], parity=copy.deepcopy(PARITY))
        digest = write_record(root, name, raw)
        saved = _decode(read_bytes(root/name, RECORD_LIMIT, digest))
        _require(saved['job'] == records.get_job(job['id']), 'publication_failed')
        row.update(result_record=name, result_record_sha256=digest,
                   native_completion_status='completed' if job['status'] == 'completed' else 'unknown')
        if not error:
            validate_published_job(job, row, manifest)
            _verify_manifest_inputs(manifest, collections.evidence.legacy_root)
            result = job['result']
            identity = result['identity']
            row.update(durable_publication=True, raw_text_sha256=hashlib.sha256(result['text'].encode()).hexdigest(),
                adapter_seconds=result['elapsed_seconds'], input_tokens=identity['input_tokens'],
                output_tokens=identity['output_tokens'], completion_reason=result['completion_reason'],
                truncated=result['completion_reason'] in ('length','max_new_tokens')
                or identity['output_tokens'] == identity['max_new_tokens'])
            if row['condition_id'] == candidate.POLICY_ID:
                declaration = manifest['slots'][row['slot']-1]
                kwargs = dict(job=job, slot=declaration, manifest=manifest, result_record_sha256=digest,
                    manifest_sha256=hashlib.sha256(read_bytes(root/'manifest.json', RECORD_LIMIT)).hexdigest())
                value = contract.build_sidecar(**kwargs)
                contract.validate_sidecar(value, **kwargs)
                side_name = f"sidecar-{row['slot']}.json"
                side_sha = write_record(root, side_name, value)
                contract.validate_sidecar(_decode(read_bytes(root/side_name, RECORD_LIMIT, side_sha)), **kwargs)
                row.update(sidecar_record=side_name, sidecar_sha256=side_sha, sidecar_publication=True,
                           contract_status=value['contract_status'], wording_status=value['wording_status'])
            else:
                row.update(contract_status='not_applicable', wording_status='not_applicable')
            row['execution_status'] = 'completed'
    if error:
        row.update(execution_status='failed' if row['attempted'] else 'unattempted',
                   error_code=error, stop_reason=error)
    if control:
        raise control() from None


def run_comparison(*, app_workspace, legacy_root, evidence_root, owned_app=None):
    """Trusted Main entry only. Existing/partial roots cannot reset the allowance."""
    started = time.monotonic()
    rows = planned_rows()
    report = dict(schema_version=1, kind='visual_detail_comparison_execution', run_id=RUN_ID,
        status='incomplete', stop_reason=None, rows=rows, attempted_slots=0, model_seconds=None,
        orchestration_seconds=None, total_seconds=None, resource_admission=None,
        resource_before_final=None, lifecycle_record=None, lifecycle=None, output_sha256s=None)
    error = None
    root, legacy_root, app_workspace = Path(evidence_root), Path(legacy_root), Path(app_workspace)
    try:
        _require(root.is_absolute() and legacy_root.is_absolute() and app_workspace.is_absolute())
        _require(root == legacy_root/'outputs/visual_assistant'/RUN_ID)
        _require(root != app_workspace and app_workspace not in root.parents)
        manifest = freeze_manifest(legacy_root)
        if root.exists() or root.is_symlink():
            return reconcile_existing(root, manifest)
        report['resource_admission'] = check_capacity(root, 2*1024**2)
        _admit_cases(_collections(legacy_root, None))
        _require(time.monotonic()-started < 120, 'budget_exhausted')
    except ComparisonError as exc:
        error = exc.code
    except Exception:
        error = 'identity_changed'
    if error:
        report.update(stop_reason=error, model_seconds=0, orchestration_seconds=time.monotonic()-started,
                      total_seconds=time.monotonic()-started)
        for row in rows:
            row['stop_reason'] = error
        return report
    receipt = {'_sources':manifest['source_sha256s'], '_started':started}
    try:
        with exclusive_comparison(app_workspace, legacy_root, owned_app, receipt, evidence_root=root):
            directory(root, create=True)
            receipt['_execution'] = report
            try:
                store = _store(root/'store')
                collections = _collections(legacy_root, store)
                records = AssistantRecords(store, collections)
                write_record(root, 'manifest.json', manifest)
                write_record(root, 'planned.json', {'rows':copy.deepcopy(rows)})
                for row in rows:
                    cold = sum(r['cold_seconds'] or 0 for r in rows)
                    elapsed = time.monotonic()-started
                    _require(cold < 1200 and elapsed-cold < 120 and elapsed < 1320, 'budget_exhausted')
                    _execute_slot(records, collections, row, manifest)
                    if row['execution_status'] != 'completed':
                        error = row['stop_reason'] or 'runtime_failure'
                        break
            except ComparisonError as exc:
                error = exc.code
            except Exception:
                error = 'runtime_failure'
            except (KeyboardInterrupt, SystemExit) as exc:
                prior._defer_control(receipt, type(exc))
                error = 'cancelled'
            finally:
                report['attempted_slots'] = sum(r['attempted'] for r in rows)
                report['status'] = 'completed' if not error and all(
                    r['execution_status'] == 'completed' for r in rows) else 'incomplete'
                report['stop_reason'] = error
                for row in rows:
                    if not row['attempted']:
                        row['stop_reason'] = error
                    elif row['execution_status'] == 'unattempted':
                        row.update(execution_status='failed', error_code=error, stop_reason=error)
    except ComparisonError as exc:
        error = exc.code
    if error:
        report.update(status='incomplete', stop_reason=report['stop_reason'] or error)
    return report


def main(argv=None):
    import argparse
    parser = argparse.ArgumentParser(description='Fixed visual-detail comparison; no default promotion.')
    parser.add_argument('--check', action='store_true', help='Small source/prompt check only; no native calls.')
    args = parser.parse_args(argv)
    if not args.check:
        parser.print_help()
        return 0
    code = None
    try:
        candidate.verify_baseline()
    except Exception:
        code = 'identity_changed'
    print('Identity check failed.' if code else 'Source/prompt checked; no native calls or runtime acceptance.')
    return 1 if code else 0


if __name__ == '__main__':
    raise SystemExit(main())
