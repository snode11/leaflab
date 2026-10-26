"""Small metadata authority. A digest checks a decision; it cannot create one."""
from datetime import datetime, timezone
import hashlib
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
import platform
import re
import time
import uuid

from . import records as r, store
from .controls import select_panel, schedule
from experiments.leaf_second_opinion.admission import admit_metadata
from experiments.leaf_second_opinion.contracts import historical_profile

PURPOSE = 'qwen_input_control_v1'
LIMITS = dict(loads=1, attempts=24, warmups=0, retries=0, fits=0,
              total_seconds=2400, load_seconds=600, attempt_seconds=60,
              cleanup_seconds=30, finalization_seconds=60,
              journal_bytes=92*2**20, outer_bytes=4*2**20, log_bytes=2**20,
              output_bytes=96*2**20, headroom_bytes=15*2**30,
              host_bytes=32*2**30, device_bytes=24*2**30)
SOFTWARE = ('torch', 'transformers', 'tokenizers', 'Pillow', 'huggingface-hub')
SOFTWARE_V2 = SOFTWARE + ('accelerate',)
DEPENDENCY_CATEGORIES = ('dependency_missing', 'dependency_version_mismatch',
                         'dependency_probe_failed')
PACKAGE_FILES = tuple('experiments/leaf_qwen_diagnostic/'+name for name in (
    '__init__.py', 'records.py', 'store.py', 'observer.py', 'controls.py',
    'control_authority.py', 'native_control.py')) + (
    'experiments/leaf_reference/qwen_runtime.py',
    'experiments/leaf_second_opinion/admission.py',
    'experiments/leaf_second_opinion/contracts.py',
    'experiments/leaf_second_opinion/native_preflight.py',
    'experiments/leaf_second_opinion/cuda_monitor.py',
    'experiments/leaf_second_opinion/__init__.py',
    'experiments/leaf_reference/data.py',
    'src/leaflab/assistant/understand.py', 'src/leaflab/storage/files.py',
    'src/leaflab/storage/errors.py', 'src/leaflab/__init__.py',
    'src/leaflab/assistant/__init__.py', 'src/leaflab/storage/__init__.py')
REQUEST_FIELDS = ('schema_version purpose repository_root source_root qwen_root '
                  'package_sha256s profile limits').split()
RUN_FIELDS = ('schema_version purpose run_id request_sha256 panel_sha256 journal_manifest_sha256 '
              'admission_sha256 package_sha256s model_id model_revision runtime_sha256 '
              'snapshot_receipt_sha256 software host_id gpu_uuid pci_bus_id output_root '
              'repository_root source_root qwen_root limits').split()
APPROVAL_FIELDS = ('schema_version purpose run_id manifest_sha256 operator host_id gpu_uuid '
                   'not_before_utc expires_at_utc allowance').split()
PANEL_FIELDS = ('schema_version purpose request_sha256 admission_sha256 source_bindings '
                'panel source_lookup schedule journal_manifest').split()
SOURCE_BINDINGS = ('source','compact_0','compact_1','compact_2','dino_0','dino_1','dino_2',
                   'prepared','authority')


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def _record(path):
    raw = store.read_file(Path(path), 65536)
    value = r.parse_json(raw)
    r.require(r.canonical(value) == raw, 'canonical control record required')
    return value, sha(raw)


def _path(value):
    r.text(value, 4096)
    path = Path(value)
    r.require(path.is_absolute() and '..' not in path.parts, 'absolute path required')
    with store.directory(path):
        pass
    return path


class DependencyRefusal(ValueError):
    """Closed metadata outcome, never a third-party exception message."""
    def __init__(self, category):
        r.require(type(category) is str and category in DEPENDENCY_CATEGORIES)
        self.category = category
        super().__init__(category)


def _check_accelerate(expected):
    r.require(type(expected) is str and expected == '1.12.0')
    category = None
    observed = None
    try:
        observed = version('accelerate')
    except PackageNotFoundError:
        category = 'dependency_missing'
    except Exception:
        category = 'dependency_probe_failed'
    if category is None and (type(observed) is not str or observed != expected):
        category = 'dependency_version_mismatch'
    if category is not None:
        raise DependencyRefusal(category) from None
    return observed


def _schema(value, fields, *, versions=(1,)):
    r.closed(value, fields)
    r.require(type(value['schema_version']) is int and value['schema_version'] in versions
              and value['purpose'] == PURPOSE, 'control schema/purpose differs')


def _limits(value):
    r.closed(value, LIMITS)
    r.require(all(type(value[k]) is int and value[k] == v for k, v in LIMITS.items()),
              'fixed limits required')


def _record_path(value, *, absolute):
    """Lexical historical path check only: never resolve or touch the current host."""
    r.text(value,4096)
    path=Path(value)
    r.require(path.is_absolute() is absolute and bool(path.parts) and '..' not in path.parts
              and path.as_posix()==value and '\\' not in value and '\0' not in value,
              'recorded path refused')


def _run_identity(value):
    r.text(value['run_id'],36)
    r.require(str(uuid.UUID(value['run_id']))==value['run_id'], 'canonical run UUID required')
    r.text(value['host_id']); r.require(bool(value['host_id'].strip()), 'host identity required')
    r.text(value['gpu_uuid'],40)
    r.require(re.fullmatch(r'GPU-[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}',
                          value['gpu_uuid']) is not None, 'GPU identity required')


def validate_run_record(value):
    """Pure structure, fixed recipe and provenance checks; not execution authority."""
    _schema(value,RUN_FIELDS,versions=(1,2)); _limits(value['limits']); _run_identity(value)
    for key in ('request_sha256','panel_sha256','journal_manifest_sha256','admission_sha256',
                'runtime_sha256','snapshot_receipt_sha256'):
        r.digest_text(value[key])
    r.require(value['model_id']==r.MODEL and value['model_revision']==r.REVISION
              and value['runtime_sha256']==r.RUNTIME_SHA, 'fixed model identity required')
    r.closed(value['package_sha256s'],PACKAGE_FILES)
    for digest in value['package_sha256s'].values(): r.digest_text(digest)
    r.require(value['package_sha256s']['experiments/leaf_reference/qwen_runtime.py']==r.RUNTIME_SHA,
              'frozen runtime map differs')
    r.closed(value['software'], SOFTWARE if value['schema_version'] == 1 else SOFTWARE_V2)
    for version in value['software'].values():
        r.text(version,128); r.require(bool(version.strip()), 'software identity required')
    if value['schema_version'] == 2:
        r.require(type(value['software']['accelerate']) is str
                  and value['software']['accelerate'] == '1.12.0', 'fixed Accelerate identity required')
    r.text(value['pci_bus_id'],16)
    r.require(re.fullmatch(r'[0-9A-Fa-f]{8}:[0-9A-Fa-f]{2}:[0-9A-Fa-f]{2}\.[0-7]',
                          value['pci_bus_id']) is not None, 'PCI identity required')
    for key in ('output_root','repository_root','source_root','qwen_root'):
        _record_path(value[key],absolute=True)


def validate_panel_record(value):
    """Reconstruct the retained six-case/24-slot structure, without selecting new cases."""
    _schema(value,PANEL_FIELDS)
    r.digest_text(value['request_sha256']); r.digest_text(value['admission_sha256'])
    r.closed(value['source_bindings'],SOURCE_BINDINGS)
    for digest in value['source_bindings'].values(): r.digest_text(digest)
    journal=value['journal_manifest']; r.validate_manifest(journal)
    r.require(journal['synthetic'] is False, 'native panel required')
    r.require(r.canonical(value['panel'])==r.canonical(journal['panel'])
              and r.canonical(value['schedule'])==r.canonical(journal['schedule']), 'panel/journal differs')
    r.closed(value['source_lookup'],(row['image_id'] for row in value['panel']))
    for row in value['panel']:
        item=value['source_lookup'][row['image_id']]
        r.closed(item,('relative_path','fold','image_sha256'))
        _record_path(item['relative_path'],absolute=False)
        r.integer(item['fold'],0,2); r.digest_text(item['image_sha256'])
        r.require(item['image_sha256']==row['image_sha256'], 'lookup image differs')


def validate_approval_record(value):
    """Historical interval shape/order only; deliberately does not compare today's time."""
    _schema(value,APPROVAL_FIELDS); _limits(value['allowance']); _run_identity(value)
    r.digest_text(value['manifest_sha256']); r.text(value['operator'])
    r.require(bool(value['operator'].strip()), 'operator required')
    r.require(_date(value['not_before_utc']) < _date(value['expires_at_utc']), 'approval interval order')


def validate_control_records(run,panel,approval):
    """Shared recorded structure/bindings; no host, code-file, asset or current-expiry access."""
    validate_run_record(run); validate_panel_record(panel); validate_approval_record(approval)
    r.require(all(run[key]==approval[key] for key in ('run_id','host_id','gpu_uuid')),
              'recorded approval identity differs')
    r.require(run['request_sha256']==panel['request_sha256']
              and run['admission_sha256']==panel['admission_sha256']
              and run['panel_sha256']==sha(r.canonical(panel))
              and run['journal_manifest_sha256']==sha(r.canonical(panel['journal_manifest']))
              and approval['manifest_sha256']==sha(r.canonical(run)), 'recorded authority binding differs')


def _check_package(root, values):
    root = _path(str(root))
    r.require(root == Path(__file__).resolve().parents[2], 'executing package differs')
    r.closed(values, PACKAGE_FILES)
    for relative in PACKAGE_FILES:
        r.digest_text(values[relative])
        r.require(sha(store.read_file(root/relative, 1024*1024)) == values[relative],
                  'executing code differs')
    r.require(values['experiments/leaf_reference/qwen_runtime.py'] == r.RUNTIME_SHA,
              'frozen runtime differs')


def _admit(request):
    root = Path(request['repository_root'])
    inputs = root/'outputs/analysis/dino_followup_audit_20260926/members/inputs'
    return admit_metadata(
        root/'outputs/leaf_reference/one_rental_20260923/references/qwen_pretrained/source.json',
        tuple(inputs/f'retained/source/results/cross_source/fold-{i}/receipt.json' for i in range(3)),
        tuple(inputs/f'retained/history/jobs/fold-{i}-B/receipt.json' for i in range(3)),
        historical_profile(), synthetic=False, prepared=inputs/'prepared.json')


def _metadata(request_path, package_root):
    request, request_sha = _record(request_path)
    _schema(request, REQUEST_FIELDS)
    _limits(request['limits'])
    r.require(r.canonical(request['profile']) == r.canonical(historical_profile()), 'profile differs')
    for key in ('repository_root', 'source_root', 'qwen_root'):
        _path(request[key])  # Directory identity only; no image/snapshot reads.
    _check_package(package_root, request['package_sha256s'])
    admission = _admit(request)
    r.require(admission.synthetic is False and len(admission.source_items) == 580
              and len({i.group_id for i in admission.source_items}) == 452, 'native admission required')
    return request, request_sha, admission


def check_metadata(request_path: Path, *, package_root: Path) -> dict:
    _, digest, admission = _metadata(request_path, package_root)
    return dict(request_sha256=digest, admission_sha256=admission.admission_sha256,
                source_count=580, group_count=452, panel_selected=False, native_ready=False)


def _panel(request, request_sha, admission):
    rows = [dict(image_id=i.image_id, dataset_id=i.dataset_id, group_id=i.group_id,
                 image_sha256=i.image_sha256, label_id=i.label_id, split='train')
            for i in admission.source_items]
    selected = list(select_panel(rows, datasets=r.SOURCES, labels=r.LABELS))
    lookup = {}
    for row in selected:
        item = next(i for i in admission.source_items if i.image_id == row['image_id'])
        path = Path(item.relative_path)
        r.require(type(item.relative_path) is str and bool(path.parts)
                  and not path.is_absolute() and '..' not in path.parts
                  and path.as_posix() == item.relative_path, 'source path refused')
        lookup[item.image_id] = dict(relative_path=item.relative_path, fold=item.fold,
                                     image_sha256=item.image_sha256)
    order = list(schedule(selected))
    journal = dict(schema_version=1, synthetic=False, harness_version='qwen_observer_v1',
                   serialization_version=1, runtime_sha256=r.RUNTIME_SHA, model_id=r.MODEL,
                   model_revision=r.REVISION,
                   profile=dict(device='cuda:0', precision='bfloat16', attention='sdpa', seed=20260921),
                   panel=selected, schedule=order)
    r.validate_manifest(journal)
    return dict(schema_version=1, purpose=PURPOSE, request_sha256=request_sha,
                admission_sha256=admission.admission_sha256,
                source_bindings=dict(admission.bindings), panel=selected,
                source_lookup=lookup, schedule=order, journal_manifest=journal)


def prepare_panel(request_path: Path, *, package_root: Path, output: Path) -> dict:
    request, digest, admission = _metadata(request_path, package_root)
    value = _panel(request, digest, admission)
    output = Path(output)
    r.require(output == Path(request_path).parent/'panel.json', 'fixed panel sibling required')
    store.atomic(output, r.canonical(value))
    return value


def _date(text):
    r.text(text, 64)
    value = datetime.fromisoformat(text)
    r.require(value.tzinfo is not None and value.utcoffset().total_seconds() == 0, 'UTC required')
    return value


def verify_run(run_path: Path, approval_path: Path, expected_approval_sha256: str,
               *, package_root: Path, started: float) -> dict:
    """Read exact siblings; no discovery, asset probing, output creation or native token."""
    return _verify_run(run_path, approval_path, expected_approval_sha256,
                       package_root=package_root, started=started, fresh=True)


def _verify_run(run_path, approval_path, expected_approval_sha256, *, package_root, started, fresh):
    run_path = Path(run_path)
    run, run_sha = _record(run_path)
    approval, approval_sha = _record(approval_path)
    r.digest_text(expected_approval_sha256)
    r.require(approval_sha == expected_approval_sha256, 'independent approval differs')
    validate_run_record(run)
    r.require(run['schema_version'] == 2, 'live execution requires run version 2')
    validate_approval_record(approval)
    r.require(all(run[k] == approval[k] for k in ('run_id', 'host_id', 'gpu_uuid'))
              and run['host_id'] == platform.node(), 'approved host/GPU differs')
    r.require(re.fullmatch(r'GPU-[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}', run['gpu_uuid'])
              and re.fullmatch(r'[0-9A-Fa-f]{8}:[0-9A-Fa-f]{2}:[0-9A-Fa-f]{2}\.[0-7]',
                               run['pci_bus_id']), 'GPU identity required')
    r.text(approval['operator'])
    now = datetime.now(timezone.utc)
    r.require(_date(approval['not_before_utc']) <= now < _date(approval['expires_at_utc']),
              'approval not active')
    deadline = min(started+2400, time.monotonic()+(_date(approval['expires_at_utc'])-now).total_seconds())
    r.require(time.monotonic() < deadline-90, 'admission exhausted deadline')
    r.require(approval['manifest_sha256'] == run_sha, 'approved manifest differs')
    request, request_sha, admission = _metadata(run_path.parent/'request.json', package_root)
    panel, panel_sha = _record(run_path.parent/'panel.json')
    validate_control_records(run,panel,approval)
    r.require(r.canonical(panel) == r.canonical(_panel(request, request_sha, admission)),
              'frozen panel differs')
    for key, expected in dict(request_sha256=request_sha, panel_sha256=panel_sha,
            journal_manifest_sha256=sha(r.canonical(panel['journal_manifest'])),
            admission_sha256=admission.admission_sha256, model_id=r.MODEL,
            model_revision=r.REVISION, runtime_sha256=r.RUNTIME_SHA).items():
        r.require(run[key] == expected, 'bound identity differs')
    for key in ('repository_root', 'source_root', 'qwen_root', 'package_sha256s'):
        r.require(run[key] == request[key], 'request authority differs')
    r.digest_text(run['snapshot_receipt_sha256'])
    r.closed(run['software'], SOFTWARE_V2)
    for version in run['software'].values():
        r.text(version, 128)
    output = Path(run['output_root'])
    r.require(output.is_absolute() and '..' not in output.parts, 'absolute output required')
    with store.directory(output.parent):
        if fresh:
            r.require(not output.exists() and not output.is_symlink(), 'fresh output required; no resume')
        else:
            with store.directory(output):
                r.require(_record(output/'control.json')[1] == run_sha, 'created output differs')
    _check_accelerate(run['software']['accelerate'])
    return dict(run=run, approval=approval, panel=panel, run_sha256=run_sha,
                approval_sha256=approval_sha, deadline=deadline)
