"""Missing-only six-fit runner. Native imports/asset access require Linux admission."""
from dataclasses import asdict
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import stat
import tempfile
import time

from .core import (Config, INITIAL_SHA256, TASK, canonical_bytes, digest,
                   epoch_order, queue, run_id, validate_population)

SOURCE_INVENTORY_SHA256 = '41db88a2cda0b853f8f2aa64002b868241fd95fa60a75ee3ce440040682a19ec'
INPUT_PINS_SHA256 = 'd9e8d25f3d23808c341a67314647f4ef5bd6278fae8cfa68481551c6bf951337'
POPULATION_SHA256 = 'f9492cb8ce353947572b8052e2fcf2ad22aeddee1a03207ca4d929ad2ba241f2'
CODE_FILES = ('__init__.py', 'core.py', 'native.py', 'targets.py', 'analysis.py')


def admit_request(value, *, now, system=None):
    """Closed metadata admission; it does not create a runtime or authorize spend."""
    require_native(system)
    keys = {'schema', 'source_root', 'inputs', 'out', 'targets', 'protocol_sha256',
            'code_sha256s', 'deadline', 'host', 'max_output_bytes', 'allocated_memory_bytes'}
    if type(value) is not dict or set(value) != keys or value['schema'] != 'flowers_bridge_request_v1':
        raise ValueError('closed bridge request required')
    for name in ('source_root', 'inputs', 'out'):
        v = value[name]
        if type(v) is not str or not Path(v).is_absolute() or Path(v).resolve() != Path(v):
            raise ValueError('real absolute request paths required')
    def sha(v):
        return type(v) is str and len(v) == 64 and all(c in '0123456789abcdef' for c in v)
    if (type(value['deadline']) not in (int, float) or not math.isfinite(value['deadline'])
            or value['deadline'] <= now or not sha(value['protocol_sha256'])
            or type(value['targets']) is not dict
            or type(value['max_output_bytes']) is not int or value['max_output_bytes'] != 6 * 1024**3
            or type(value['allocated_memory_bytes']) is not int
            or not 76 * 1024**3 <= value['allocated_memory_bytes'] <= 128900000000
            or type(value['code_sha256s']) is not dict or set(value['code_sha256s']) != set(CODE_FILES)
            or not all(sha(v) for v in value['code_sha256s'].values())
            or type(value['host']) is not dict or set(value['host']) != {'hostname', 'boot_id', 'gpu_uuid'}
            or any(type(v) is not str or not v for v in value['host'].values())):
        raise ValueError('finite deadline/complete pinned identity/resource bounds required')
    if len({value['source_root'], value['inputs'], value['out']}) != 3:
        raise ValueError('distinct input/source/output roots required')
    return value


def resource_snapshot(allocated_memory_bytes, *, proc=Path('/proc'), cgroup=Path('/sys/fs/cgroup')):
    """Measure remaining RAM, capped by host, cgroup and explicit allocation."""
    available = next(int(line.split()[1]) * 1024 for line in (proc / 'meminfo').read_text().splitlines()
                     if line.startswith('MemAvailable:'))
    if (cgroup / 'memory.max').exists():
        version = 2
        limit = (cgroup / 'memory.max').read_text().strip()
        usage = int((cgroup / 'memory.current').read_text())
        quota, period = (cgroup / 'cpu.max').read_text().split()
        quota = None if quota == 'max' else int(quota)
        period = int(period)
        limit = allocated_memory_bytes if limit == 'max' else int(limit)
    elif (cgroup / 'memory/memory.limit_in_bytes').exists():
        version = 1
        limit = int((cgroup / 'memory/memory.limit_in_bytes').read_text())
        usage = int((cgroup / 'memory/memory.usage_in_bytes').read_text())
        quota = int((cgroup / 'cpu/cpu.cfs_quota_us').read_text())
        quota = None if quota < 0 else quota
        period = int((cgroup / 'cpu/cpu.cfs_period_us').read_text())
    else:
        raise ValueError('supported explicit cgroup memory/CPU authority required')
    headroom = min(available, min(limit, allocated_memory_bytes) - usage)
    if usage < 0 or available < 0 or limit < 0 or period <= 0:
        raise ValueError('invalid effective resource measurement')
    return dict(cgroup_version=version, host_available_bytes=available,
                allocation_bytes=allocated_memory_bytes, cgroup_limit_bytes=limit,
                cgroup_usage_bytes=usage, effective_headroom_bytes=headroom,
                outside_reserve_bytes=8 * 1024**3,
                cpu_equivalents=None if quota is None else quota / period)


def resource_limits(allocated_memory_bytes, *, proc=Path('/proc'), cgroup=Path('/sys/fs/cgroup')):
    """Startup construction admission only; live work uses the8GiB reserve."""
    info = resource_snapshot(allocated_memory_bytes, proc=proc, cgroup=cgroup)
    if info['effective_headroom_bytes'] < 76 * 1024**3:
        raise ValueError('insufficient startup effective allocation headroom')
    return dict(info, minimum_headroom_bytes=76 * 1024**3)


class MemoryReserveError(RuntimeError):
    """Actual remaining effective RAM crossed the fixed outside-owned reserve."""


def make_check(request, out, *, clock=None, resource_reader=None, disk_reader=None):
    """One small deadline/resource callback shared by targets, updates and readouts."""
    import shutil
    clock = time.time if clock is None else clock
    resource_reader = resource_snapshot if resource_reader is None else resource_reader
    disk_reader = shutil.disk_usage if disk_reader is None else disk_reader
    last_check = [None]
    def check():
        now = clock()
        if now >= request['deadline']:
            raise TimeoutError('original finite bridge deadline reached')
        if last_check[0] is None or now - last_check[0] >= 5:
            last_check[0] = now
            current = resource_reader(request['allocated_memory_bytes'])
            if current['effective_headroom_bytes'] < 8 * 1024**3:
                raise MemoryReserveError('8GiB actual remaining RAM reserve reached')
            if disk_reader(out.parent).free < 6 * 1024**3 + 64 * 1024**2:
                raise RuntimeError('preservation reserve reached; no automatic extension')
            if out.exists() and sum(p.stat().st_size for p in out.rglob('*') if p.is_file()) > request['max_output_bytes']:
                raise RuntimeError('new raw-output bound reached')
    return check


def _target_commitment(targets):
    """Keep original supply immutable; authenticate this call's separate work."""
    receipt, operation = targets.receipt, targets.operation
    def sha(value):
        return type(value) is str and len(value) == 64 and all(c in '0123456789abcdef' for c in value)
    if type(receipt) is not dict or type(operation) is not dict or not sha(receipt.get('identity_sha256')):
        raise ValueError('authenticated supply and operation records required')
    if (operation.get('schema') != 'teaching-bridge-target-operation-v1'
            or operation.get('kind') not in ('initial_supply', 'completed_bank_load')
            or type(operation.get('operation_id')) is not str or not operation['operation_id']
            or operation.get('supply_identity_sha256') != receipt['identity_sha256']
            or not sha(operation.get('identity_sha256'))
            or operation['identity_sha256'] != digest({k: v for k, v in operation.items() if k != 'identity_sha256'})):
        raise ValueError('target operation/supply identity mismatch')
    for record, fields in ((receipt, ('physical_teacher_seconds', 'standalone_teacher_seconds')),
                           (operation, ('physical_operation_seconds', 'additional_physical_seconds'))):
        if any(type(record.get(k)) not in (int, float) or not math.isfinite(record[k]) or record[k] < 0 for k in fields):
            raise ValueError('finite nonnegative supply/operation cost required')
    reuse = operation['kind'] == 'completed_bank_load'
    for field, bound in (('new_teacher_observations', 20400), ('teacher_forward_calls', 4080)):
        if (type(receipt.get(field)) is not int or not 0 <= receipt[field] <= bound
                or type(operation.get(field)) is not int
                or operation[field] != (0 if reuse else receipt[field])):
            raise ValueError('target operation work does not match supply/reuse')
    if operation['additional_physical_seconds'] != (operation['physical_operation_seconds'] if reuse else 0.):
        raise ValueError('target reload overhead attribution differs')
    return _json(canonical_bytes(receipt)), _json(canonical_bytes(operation))


def verify_files(root, inventory, check=lambda: None):
    """Authenticate named bytes without deserialization; native callers own admission."""
    root = Path(root)
    entries = inventory.get('files') if type(inventory) is dict else None
    if type(entries) is not list or not entries:
        raise ValueError('explicit nonempty file inventory required')
    names = set()
    for row in entries:
        check()
        if type(row) is not dict or type(row.get('path')) is not str or row['path'] in names:
            raise ValueError('unique pinned file entries required')
        path = _safe_path(root, row['path']); names.add(row['path'])
        info = _file_info(path)
        if info['bytes'] != row.get('bytes') or info['sha256'] != row.get('sha256'):
            raise ValueError('pinned file bytes differ')
    return inventory


def require_native(system=None):
    if (system or platform.system()) != 'Linux':
        raise RuntimeError('real bridge execution requires Linux/CUDA; no Mac fallback')


def _safe_path(root, name):
    if type(name) is not str or not name or Path(name).is_absolute() or '..' in Path(name).parts:
        raise ValueError('safe relative evidence path required')
    p = root / name
    if p.resolve() != p.absolute() or not p.resolve().is_relative_to(root.resolve()):
        raise ValueError('unsafe/symlink bridge output path')
    return p


def _read(path):
    flags = os.O_RDONLY | getattr(os, 'O_NOFOLLOW', 0) | getattr(os, 'O_CLOEXEC', 0)
    fd = os.open(path, flags)
    with os.fdopen(fd, 'rb') as handle:
        before = os.fstat(handle.fileno())
        if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1:
            raise ValueError('regular one-link evidence file required')
        raw = handle.read()
        after = os.fstat(handle.fileno())
        if (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns) != (
                after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns):
            raise ValueError('evidence changed during read')
        return raw


def _file_info(path):
    fd = os.open(path, os.O_RDONLY | getattr(os, 'O_NOFOLLOW', 0) | getattr(os, 'O_CLOEXEC', 0))
    with os.fdopen(fd, 'rb') as handle:
        before = os.fstat(handle.fileno())
        if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1:
            raise ValueError('regular one-link pinned file required')
        h = hashlib.sha256()
        for part in iter(lambda: handle.read(1024 * 1024), b''):
            h.update(part)
        after = os.fstat(handle.fileno())
        if (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns) != (
                after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns):
            raise ValueError('pinned bytes changed while hashing')
        return dict(bytes=after.st_size, sha256=h.hexdigest())


def _json(raw):
    def pairs(items):
        result = {}
        for k, v in items:
            if k in result:
                raise ValueError('duplicate JSON key')
            result[k] = v
        return result
    return json.loads(raw, object_pairs_hook=pairs,
                      parse_constant=lambda _: (_ for _ in ()).throw(ValueError('nonfinite JSON')))


def _fsync_dir(path):
    fd = os.open(path, os.O_RDONLY | getattr(os, 'O_DIRECTORY', 0))
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def _write(root, name, raw, *, replace=False):
    path = _safe_path(root, name)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix='.bridge-', dir=path.parent)
    temp = Path(temporary)
    try:
        with os.fdopen(fd, 'wb') as handle:
            handle.write(raw); handle.flush(); os.fsync(handle.fileno())
        if replace:
            if path.exists() and (path.is_symlink() or path.stat().st_nlink != 1):
                raise ValueError('unsafe replace destination')
            os.replace(temp, path)
        else:
            os.link(temp, path)
            temp.unlink()
        _fsync_dir(path.parent)
        if _read(path) != raw:
            raise ValueError('published bytes differ')
        return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())
    finally:
        if temp.exists():
            temp.unlink()


def _outputs(root, *, exclude=()):
    result = {}
    for p in sorted(root.rglob('*')):
        if p.is_symlink():
            raise ValueError('symlink in output inventory')
        if p.is_file() and p.relative_to(root).as_posix() not in exclude:
            raw = _read(p)
            result[p.relative_to(root).as_posix()] = dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())
    return result


def _verify_publication(root, document, binding, marker):
    if document.get('binding') != binding or document.get('outputs') != _outputs(root, exclude=(marker,)):
        raise ValueError('changed identity or corrupt/incomplete output publication')


def _validate_predictions(predictions, validation):
    if type(predictions) is not list or len(predictions) != len(validation):
        raise ValueError('complete ordered validation predictions required')
    for p, r in zip(predictions, validation):
        if (type(p) is not dict or p.get('image_id') != r['image_id']
                or type(p.get('label')) is not int or p['label'] != r['label']
                or ('group_id' in p and p['group_id'] != r['group_id'])
                or type(p.get('prediction')) is not int or not 0 <= p['prediction'] < 102
                or type(p.get('loss')) not in (int, float) or not math.isfinite(p['loss']) or p['loss'] < 0):
            raise ValueError('prediction authority/nonfinite outcome mismatch')


def run_bridge(root, identity, rows, runtime, *, generated=False, check=lambda: None,
               clock=time.perf_counter, first_fit_only=False):
    """Execute only the six bridges; complete output reuse never touches runtime.

    Only continuous execution or complete reuse is supported. Partial/prefix
    roots fail closed; no checkpoint migration or partial optimizer resume.
    """
    validate_population(rows, generated)
    if type(identity) is not dict or not identity or type(first_fit_only) is not bool:
        raise ValueError('explicit bridge identity/queue mode required')
    if first_fit_only:
        raise ValueError('optional first-fit pause/prefix continuation is disabled')
    cfg = Config(); train = [r for r in rows if r['split'] == 'train']
    validation = [r for r in rows if r['split'] == 'validation']
    if len(train) % cfg.batch:
        raise ValueError('full twelve-photo batches required')
    root = Path(root).absolute()
    if root.resolve() != root or not root.parent.is_dir():
        raise ValueError('real output root/existing parent required')
    binding = dict(task=TASK, identity=identity, population_sha256=digest(rows),
                   config=asdict(cfg), generated=generated)
    canonical_bytes(binding)
    check()
    results = []
    if root.exists():
        if not root.is_dir() or root.is_symlink():
            raise ValueError('unsafe output root')
        if (root / 'complete.json').exists():
            doc = _json(_read(root / 'complete.json'))
            _verify_publication(root, doc, binding, 'complete.json')
            return doc
        raise ValueError('incomplete/prefix bridge root; continuation disabled; owner intervention required')
    else:
        root.mkdir(mode=0o700); _fsync_dir(root.parent)
        _write(root, 'binding.json', canonical_bytes(binding))
        receipt = getattr(runtime, 'targets_receipt', None)
        if receipt is not None:
            _write(root, 'target-receipt.json', canonical_bytes(receipt))
        operation = getattr(runtime, 'target_operation', None)
        if operation is not None:
            _write(root, 'target-operation.json', canonical_bytes(operation))
        resources = getattr(runtime, 'resources', None)
        if resources is not None:
            _write(root, 'resource-admission.json', canonical_bytes(resources))
    initial = {r['seed']: r['initial_parameter_sha256'] for r in results}
    current = None; active = False; step = 0
    try:
        for method, seed in queue():
            check(); current = run_id(method, seed); step = 0
            started = clock(); active = True
            info = runtime.begin(method, seed)
            anchor = info['initial_parameter_sha256']
            if not generated and anchor != INITIAL_SHA256[seed]:
                raise ValueError('retained S2 initial parameter identity mismatch')
            if seed in initial and initial[seed] != anchor:
                raise ValueError('within-seed bridge initialization mismatch')
            initial[seed] = anchor; curves = []; costs = {}; counts = {'examples': 0, 'student_views': 0}
            costs['initialization'] = clock() - started
            def measured(name, function):
                runtime.synchronize(); start = clock()
                try:
                    return function()
                finally:
                    runtime.synchronize(); costs[name] = costs.get(name, 0.) + clock() - start
            def curve(epoch):
                predictions = measured('evaluation', runtime.evaluate)
                _validate_predictions(predictions, validation)
                _write(root, f'{current}/predictions-{epoch}.json', canonical_bytes(predictions))
                curves.append(epoch)
            curve(0)
            for epoch in range(1, cfg.epochs + 1):
                order = epoch_order(train, seed, epoch)
                for offset in range(0, len(order), cfg.batch):
                    check(); part = order[offset:offset + cfg.batch]
                    record = measured('training', lambda: runtime.train_batch(part, epoch, step + 1))
                    if (record.get('examples') != len(part) or record.get('student_views') != 10 * len(part)
                            or not math.isfinite(record['loss'])):
                        raise ValueError('uncounted/nonfinite bridge training work')
                    counts['examples'] += len(part); counts['student_views'] += 10 * len(part); step += 1
                meta = dict(run_id=current, method=method, seed=seed, epoch=epoch, step=step, binding_sha256=digest(binding))
                def save_checkpoint():
                    raw = runtime.checkpoint(meta)
                    proof = runtime.verify_checkpoint(raw, meta)
                    if proof.get('verified') is not True:
                        raise ValueError('full-state checkpoint not verified')
                    return raw, proof
                raw, proof = measured('checkpoint', save_checkpoint)
                _write(root, f'{current}/last.pt', raw, replace=epoch > 1)
                _write(root, 'progress.json', canonical_bytes(dict(completed_fits=len(results),
                       active_run_id=current, epoch=epoch, step=step,
                       binding_sha256=digest(binding))), replace=(root / 'progress.json').exists())
                if epoch in cfg.curve_epochs:
                    curve(epoch)
            if not generated and step != cfg.steps:
                raise ValueError('fixed 5100-update endpoint required')
            _write(root, f'{current}/endpoint.pt', raw)
            runtime.close(); active = False
            runtime.synchronize(); elapsed = clock() - started
            shared = float(getattr(runtime, 'standalone_teacher_seconds', 0.))
            if not math.isfinite(shared) or shared < 0:
                raise ValueError('invalid standalone teacher cost')
            result = dict(method=method, seed=seed, run_id=current, epoch=60, step=step,
                          initial_parameter_sha256=anchor, curves=curves, checkpoint=proof,
                          cost=dict(physical_seconds=elapsed, standalone_seconds=elapsed + shared,
                                    diagnostic_seconds=0., shared_teacher_and_preparation_seconds=shared,
                                    buckets=costs, counts=counts),
                          telemetry=getattr(runtime, 'telemetry', {}))
            result['cost']['unattributed_seconds'] = max(0., elapsed - sum(costs.values()))
            operation = getattr(runtime, 'target_operation', None)
            physical_shared = (operation['physical_operation_seconds'] if operation is not None
                               else getattr(runtime, 'physical_teacher_seconds', None))
            if physical_shared is not None:
                if type(physical_shared) not in (int, float) or not math.isfinite(physical_shared) or physical_shared < 0:
                    raise ValueError('invalid actual shared teacher cost')
                result['cost']['physical_shared_teacher_and_preparation_seconds'] = physical_shared
            receipt = getattr(runtime, 'targets_receipt', None)
            result['provenance'] = {} if receipt is None else dict(target_identity_sha256=receipt['identity_sha256'])
            if operation is not None:
                result['provenance']['target_operation_identity_sha256'] = operation['identity_sha256']
            result['telemetry']['training_examples_per_second'] = counts['examples'] / costs['training'] if costs.get('training', 0) > 0 else None
            _write(root, f'{current}/result.json', canonical_bytes(result)); results.append(result)
            _write(root, 'progress.json', canonical_bytes(dict(completed_fits=len(results),
                   last_run_id=current, binding_sha256=digest(binding))), replace=True)
            if len(results) == 1:
                _write(root, 'performance-checkpoint.json', canonical_bytes(dict(
                    run_id=current, cost=result['cost'], telemetry=result['telemetry'],
                    purpose='first actual fit only; no extra benchmark or saturation target')))
        doc = dict(status='complete', binding=binding, runs=results, outputs=_outputs(root))
        _write(root, 'complete.json', canonical_bytes(doc))
        return doc
    except BaseException as error:
        failure = dict(task=TASK, binding_sha256=digest(binding), run_id=current, step=step,
                       error_type=type(error).__name__, automatic_retry=False)
        if active:
            try:
                failure_meta = dict(failure=failure)
                raw = runtime.checkpoint(failure_meta)
                if runtime.verify_checkpoint(raw, failure_meta).get('verified') is not True:
                    raise ValueError('failure-state checkpoint readback differs')
                _write(root, f'{current}/failure.pt', raw)
            except Exception as capture_error:
                failure['capture_error_type'] = type(capture_error).__name__
        try:
            _write(root, 'failure.json', canonical_bytes(failure))
        except Exception:
            pass  # Preserve the true operation error; existing root stays unusable.
        raise
    finally:
        if active:
            import sys
            if sys.exc_info()[0] is None:
                runtime.close()
            else:
                try:
                    runtime.close()
                except Exception:
                    pass  # Never replace the primary training/checkpoint failure.


class NativeRuntime:
    """One CUDA learner at a time; fixed inputs/losses and cold per-fit CPU views."""

    def __init__(self, inputs, rows, targets, check):
        require_native()
        import torch
        import numpy as np
        from experiments.teaching_pilot.images import NormalizedViewCache
        from experiments.teaching_pilot.storage import capture, equal
        from experiments.teaching_policy.episode import state_digest
        self.torch, self.np = torch, np
        self.inputs, self.rows, self.targets, self.check = Path(inputs), rows, targets, check
        self.by_id = {r['image_id']: r for r in rows}
        self.validation = [r for r in rows if r['split'] == 'validation']
        self.views = NormalizedViewCache(36 * 1024**3)
        self.capture, self.equal, self.state_digest = capture, equal, state_digest
        self.standalone_teacher_seconds = targets.receipt['standalone_teacher_seconds']
        self.live = None; self.telemetry = {}
        if not torch.cuda.is_available() or torch.cuda.device_count() != 1:
            raise RuntimeError('exactly one admitted CUDA GPU required')
        torch.set_num_threads(2)
        torch.backends.cuda.matmul.allow_tf32 = False
        torch.backends.cudnn.allow_tf32 = False
        torch.backends.cudnn.benchmark = False
        torch.use_deterministic_algorithms(True)

    def synchronize(self):
        self.torch.cuda.synchronize()

    def _phase(self, name, function):
        self.synchronize(); started = time.perf_counter()
        try:
            return function()
        finally:
            self.synchronize()
            value = self.telemetry.setdefault(name, dict(seconds=0., calls=0))
            value['seconds'] += time.perf_counter() - started; value['calls'] += 1

    def begin(self, method, seed):
        import gc
        import random
        from experiments.flowers102.model import build_model
        from experiments.teaching_policy.episode import LearnerState
        from experiments.teaching_pilot.runner import parameter_sha
        run_id(method, seed); self.check()
        random.seed(seed); self.np.random.seed(seed); self.torch.manual_seed(seed)
        gc.collect(); self.torch.cuda.empty_cache(); self.torch.cuda.reset_peak_memory_stats()
        self.views.clear(); self.telemetry = {}; self.method, self.seed = method, seed
        model = build_model(self.inputs / 'assets/mobilenet_v3_small-047dcff4.pth',
                            condition='compact', seed=seed).cuda()
        model.requires_grad_(True); model.train()
        if (sum(p.numel() for p in model.parameters() if p.requires_grad) != 1114194
                or any(p.dtype != self.torch.float32 or p.device.type != 'cuda' for p in model.parameters())
                or any(m.training for m in model.modules()
                       if isinstance(m, self.torch.nn.modules.batchnorm._BatchNorm))):
            raise ValueError('all-parameter float32 CUDA/frozen-BN model required')
        optimizer = self.torch.optim.AdamW(model.optimizer_groups(), weight_decay=.0001,
                                           betas=(.9, .999), eps=1e-8)
        scheduler = self.torch.optim.lr_scheduler.LambdaLR(optimizer, Config().lr_factor)
        self.live = LearnerState(run_id(method, seed), 'initial', model, optimizer, scheduler)
        return dict(initial_parameter_sha256=parameter_sha(model))

    def _bank(self, row, flip):
        from experiments.teaching_pilot.images import decode, recognition_views, normalize_uint8, resize_uint8
        from PIL import ImageOps
        if self.by_id.get(row['image_id']) != row or type(flip) is not bool:
            raise ValueError('changed source record/flip')
        def load():
            def pixels():
                raw = _read(_safe_path(self.inputs, row['path']))
                return decode(raw, row)
            image = self._phase('load_decode', pixels)
            if flip:
                image = ImageOps.mirror(image)
            return normalize_uint8(resize_uint8(recognition_views(image), 224))
        key = ('pil-bilinear-224-original-float32-v1', canonical_bytes(row), flip)
        return self.views.get(key, load)

    def _prepare_batch(self, rows, epoch):
        from .core import flipped
        if any(r['split'] != 'train' for r in rows):
            raise ValueError('train-only teaching required')
        banks, targets = [], []
        for row in rows:
            flip = flipped(self.seed, epoch, row['image_id'])
            banks.append(self._bank(row, flip)); targets.append(self.targets.get(row, flip))
        def transfer():
            device = next(self.live.model.parameters()).device
            return (self.torch.stack(banks).to(device),
                    self.torch.tensor([r['label'] for r in rows], device=device),
                    self.torch.stack([t['global_logits'] for t in targets]).to(device),
                    self.torch.stack([t['view_logits'] for t in targets]).to(device))
        return self._phase('h2d', transfer)

    def train_batch(self, rows, epoch, step):
        from .core import objective
        self.check()
        x, labels, global_logits, view_logits = self._phase('prepare', lambda: self._prepare_batch(rows, epoch))
        model, optimizer = self.live.model, self.live.optimizer
        model.train(); optimizer.zero_grad(set_to_none=True)
        def forward():
            return objective(model(x), labels, global_logits, view_logits, self.method)['total']
        loss = self._phase('forward_loss', forward)
        if not self.torch.isfinite(loss).item():
            raise ValueError('nonfinite actual loss; no update')
        self._phase('backward', loss.backward)
        flags = {}
        for parameter in model.parameters():
            if parameter.grad is not None:
                flags.setdefault(parameter.grad.device, []).append(self.torch.isfinite(parameter.grad).all())
        if not all(self.torch.stack(group).all().item() for group in flags.values()):
            raise ValueError('nonfinite gradients; no skipped step')
        def update():
            optimizer.step(); self.live.scheduler.step()
        self._phase('optimizer', update)
        return dict(loss=float(loss.detach()), examples=len(rows), student_views=10 * len(rows))

    def recognition(self, rows):
        if any(r['split'] != 'validation' for r in rows):
            raise ValueError('validation-only recognition readout required')
        return self.torch.stack([self._bank(r, False) for r in rows])

    def evaluate(self):
        from experiments.teaching_pilot.runner import recognition
        class Counts:
            def __init__(self): self.counts = {}
            def add(self, event, amount=1): self.counts[event] = self.counts.get(event, 0) + amount
        rows = self._phase('evaluation', lambda: recognition(self.live, self, Counts(), self.check))
        for row in rows:
            row['group_id'] = self.by_id[row['image_id']]['group_id']
        return rows

    def checkpoint(self, meta):
        import io
        self._pending_snapshot = self.capture(self.live, meta)
        output = io.BytesIO(); self.torch.save(self._pending_snapshot, output)
        return output.getvalue()

    def verify_checkpoint(self, raw, meta):
        import io
        value = self.torch.load(io.BytesIO(raw), map_location='cpu', weights_only=True)
        fields = {'model', 'optimizer', 'optimizer_defaults', 'scheduler', 'flags', 'grads', 'modes',
                  'python_rng', 'numpy_rng', 'torch_rng', 'cuda_rng', 'generators', 'meta', 'state_sha256'}
        if (not fields <= value.keys() or value['meta'] != meta
                or not self.equal(value, self._pending_snapshot)
                or value['state_sha256'] != self.state_digest(self.live)):
            raise ValueError('full learner/RNG checkpoint readback differs')
        return dict(verified=True, state_sha256=value['state_sha256'])

    def close(self):
        import gc
        if self.live is not None:
            self.telemetry['cache'] = self.views.stats()
            self.telemetry['peak_allocated_bytes'] = self.torch.cuda.max_memory_allocated()
            self.telemetry['peak_reserved_bytes'] = self.torch.cuda.max_memory_reserved()
        self.live = None
        self._pending_snapshot = None
        self.views.clear(); gc.collect(); self.torch.cuda.empty_cache()


def _activate_source(source):
    """Append only the already byte-verified frozen import closure."""
    import sys
    import experiments
    package = (source / 'code/experiments').resolve()
    prefixes = ('experiments.flowers102', 'experiments.teaching_pilot',
                'experiments.teaching_policy', 'experiments.teaching_profile')
    for name, module in list(sys.modules.items()):
        origin = getattr(module, '__file__', None)
        if name.startswith(prefixes) and origin and not Path(origin).resolve().is_relative_to(package):
            raise ValueError('unadmitted frozen scientific module already imported')
    if str(package) not in experiments.__path__:
        experiments.__path__.append(str(package))


def execute(request_path, request_sha256, *, first_fit_only=False):
    """Explicit Linux-only entry; no installation, provider action or acquisition."""
    require_native()
    if first_fit_only:
        raise ValueError('optional first-fit pause/prefix continuation is disabled')
    import importlib.metadata
    import shutil
    import socket
    import subprocess
    raw = _read(Path(request_path))
    if hashlib.sha256(raw).hexdigest() != request_sha256:
        raise ValueError('external request SHA differs')
    request = admit_request(_json(raw), now=time.time())
    out, source, inputs = (Path(request[k]) for k in ('out', 'source_root', 'inputs'))
    if not out.parent.is_dir():
        raise ValueError('existing output parent required')
    # No ML import/model construction or output mutation before these checks.
    for name, version in {'torch': '2.11.0+cu126', 'torchvision': '0.26.0+cu126',
                          'numpy': '1.26.4', 'Pillow': '12.2.0', 'scipy': '1.17.1'}.items():
        if importlib.metadata.version(name) != version:
            raise ValueError('pinned scientific runtime differs: ' + name)
    if platform.python_version() != '3.11.16':
        raise ValueError('pinned Python 3.11.16 required')
    gpu = subprocess.run(['nvidia-smi', '--query-gpu=uuid', '--format=csv,noheader'],
                         capture_output=True, text=True, check=True, timeout=10).stdout.strip().splitlines()
    host = dict(hostname=socket.gethostname(), boot_id=Path('/proc/sys/kernel/random/boot_id').read_text().strip(),
                gpu_uuid=gpu[0] if len(gpu) == 1 else '')
    if host != request['host']:
        raise ValueError('exact single-GPU/boot/host identity differs')
    resources = resource_limits(request['allocated_memory_bytes'])
    if shutil.disk_usage(out.parent).free < 12 * 1024**3 + 64 * 1024**2:
        raise ValueError('raw outputs plus equal archive and safety space required')
    check = make_check(request, out)
    for name, expected in (('INVENTORY.json', SOURCE_INVENTORY_SHA256),
                           ('input-pins.json', INPUT_PINS_SHA256), ('population.json', POPULATION_SHA256)):
        if _file_info(source / name)['sha256'] != expected:
            raise ValueError('frozen source/input/population pin differs: ' + name)
    verify_files(source, _json(_read(source / 'INVENTORY.json')), check)
    verify_files(inputs, _json(_read(source / 'input-pins.json')), check)
    verify_files(Path(__file__).parent, {'files': [dict(path=n, bytes=(Path(__file__).parent / n).stat().st_size,
                   sha256=request['code_sha256s'][n]) for n in CODE_FILES]}, check)
    rows = validate_population(_json(_read(source / 'population.json')))
    identity = dict(request_sha256=request_sha256, protocol_sha256=request['protocol_sha256'],
                    source_inventory_sha256=SOURCE_INVENTORY_SHA256, input_sha256=INPUT_PINS_SHA256,
                    targets_request_sha256=digest(request['targets']), code_sha256s=request['code_sha256s'],
                    host=host, runtime='python3.11.16-torch2.11.0+cu126')
    # Volatile free RAM and extraction/load timing are admission/cost evidence,
    # never request identity. Completed reuse precedes all target/model access.
    if out.exists():
        return run_bridge(out, identity, rows, None, check=check)
    _activate_source(source)
    from .targets import prepare_targets
    targets = prepare_targets(rows, request['targets'], check)
    receipt, operation = _target_commitment(targets)
    # Do not construct even a runtime on exact completed reuse.
    class LazyRuntime:
        def __init__(self):
            self.actual = None
            self.targets_receipt = receipt
            self.target_operation = operation
            self.resources = resources
            self.standalone_teacher_seconds = receipt['standalone_teacher_seconds']
            self.physical_teacher_seconds = operation['physical_operation_seconds']
        def __getattr__(self, name):
            if self.actual is None:
                self.actual = NativeRuntime(inputs, rows, targets, check)
            return getattr(self.actual, name)
    return run_bridge(out, identity, rows, LazyRuntime(), check=check)


def main(argv=None):
    import argparse
    parser = argparse.ArgumentParser(description='Six missing bridge fits; no provider/install/download action.')
    parser.add_argument('--request', required=True)
    parser.add_argument('--sha256', required=True)
    args = parser.parse_args(argv)
    result = execute(args.request, args.sha256)
    print(json.dumps(dict(status=result['status'], completed_fits=len(result['runs'])), sort_keys=True))


if __name__ == '__main__':
    main()
