"""Finite preparation/worker. Real execution is a separately authorized Linux job.

Imports are deliberately lazy: `plan` and refused entry never load scientific
arrays, models, images or CUDA. Generated unit tests are not native admission.
"""
import argparse
import hashlib
import io
import json
import math
import os
from pathlib import Path
import platform
import sys
import time
import traceback

from .protocol import (TASK, SEEDS, CONDITIONS, DIAGNOSTICS, authenticate_source,
                       feature_permutation, fit_queue, load_original_source, preparation_plan, sha)


def atomic_json(path, value):
    path = Path(path)
    temporary = path.with_suffix(path.suffix + '.tmp')
    with temporary.open('w') as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write('\n'); stream.flush(); os.fsync(stream.fileno())
    os.replace(temporary, path)


def check_deadline(deadline):
    if time.time() >= deadline:
        raise TimeoutError('declared research deadline reached; no automatic retry')


def run_queue(out, fit, prepare=lambda: None, *, final_check=lambda records: None, native=False):
    """Controller only; `execute` is the sole native entry and supplies its gates."""
    out = Path(out); out.mkdir(parents=True, exist_ok=False)
    records = []
    atomic_json(out / 'protocol.json', preparation_plan())
    try:
        prepare()
        for seed, condition in fit_queue():
            result = fit(seed, condition, out / f'{condition}-{seed}')
            if result.get('seed') != seed or result.get('condition') != condition:
                raise ValueError('fit receipt identity differs from frozen queue')
            records.append(result)
            atomic_json(out / 'completed.json', records)
        final_check(records)
        atomic_json(out / 'exit.json', dict(status='complete', completed_fits=12,
                    native_verified=native, evidence_status='native_execution' if native else 'generated_test_only'))
        return records
    except BaseException as error:
        atomic_json(out / 'exit.json', dict(status='failed', completed_fits=len(records),
                    native_verified=False, error_type=type(error).__name__, error=str(error),
                    traceback=traceback.format_exc()))
        raise


class TargetTables:
    """Train-only CPU target inventory; only features accept a cross-image index."""
    def __init__(self, ids, labels, global_logits, view_logits, features):
        import torch
        n = len(ids)
        if (not n or len(set(ids)) != n or set(ids) != set(labels)
                or global_logits.shape != (n, 102) or view_logits.shape != (n, 10, 102)
                or features.shape != (n, 10, 768)
                or any(not torch.isfinite(t).all() for t in (global_logits, view_logits, features))):
            raise ValueError('finite train-only target identity/dimensions required')
        self.index = {i: j for j, i in enumerate(ids)}
        self.labels = dict(labels)
        self.global_logits, self.view_logits, self.features = [t.detach().float().cpu() for t in (global_logits, view_logits, features)]

    def get(self, ids, device, *, feature_ids=None, with_features=True):
        ids = ids.tolist() if hasattr(ids, 'tolist') else list(ids)
        chosen = ids if feature_ids is None else list(feature_ids)
        if (len(set(ids)) != len(ids) or len(chosen) != len(ids)
                or len(set(chosen)) != len(chosen) or any(i not in self.index for i in ids + chosen)
                or any(self.labels[i] != self.labels[j] for i, j in zip(ids, chosen))):
            raise ValueError('unique training IDs and same-class feature mapping required')
        positions = [self.index[i] for i in ids]
        return (self.global_logits[positions].to(device), self.view_logits[positions].to(device),
                self.features[[self.index[i] for i in chosen]].to(device) if with_features else None)


def component_gradients(base_loss, feature_loss, encoder, projector):
    import torch
    encoder, projector = list(encoder), list(projector)
    a = torch.autograd.grad(base_loss, encoder, retain_graph=True, allow_unused=True)
    b = torch.autograd.grad(feature_loss, encoder, retain_graph=True, allow_unused=True)
    c = torch.autograd.grad(feature_loss, projector, retain_graph=True, allow_unused=True)
    if not any(g is not None for g in b) or not any(g is not None for g in c):
        raise ValueError('feature objective disconnected from trainable encoder/projector')
    def vector(grads, parameters):
        return torch.cat([(g if g is not None else torch.zeros_like(p)).detach().flatten()
                          for g, p in zip(grads, parameters)])
    av, bv, cv = vector(a, encoder), vector(b, encoder), vector(c, projector)
    if not all(torch.isfinite(v).all() for v in (av, bv, cv)):
        raise ValueError('nonfinite diagnostic gradient')
    an, bn, cn = [float(v.norm()) for v in (av, bv, cv)]
    return dict(encoder_base_norm=an, encoder_feature_norm=bn, projector_feature_norm=cn,
                encoder_cosine=float((av @ bv) / (an * bn)) if an and bn else None)


def finalize_run(out, records, *, validation_labels, duplicate_groups, analyzer=None, native=False):
    """One terminal boundary for source pairing, all endpoints and C's analysis."""
    from .analysis import PredictionRow, analyze_predictions
    out = Path(out)
    for seed in SEEDS:
        matched = [r for r in records if r['seed'] == seed]
        if (len(matched) != 4 or {r['condition'] for r in matched} != set(CONDITIONS)
                or len({r['initial_shared_sha256'] for r in matched}) != 1
                or any(len(r['history']) != 20 for r in matched)
                or len({tuple(e['train_order_sha256'] for e in r['history']) for r in matched}) != 1):
            raise ValueError('matched initial weights or all twenty epoch orders differ')
        if len({r['projector_initial_sha256'] for r in matched if r['condition'] in ('F', 'F_shuffle')}) != 1:
            raise ValueError('feature arms used different projectors')
    rows, parity = [], True
    for record in records:
        for endpoint in ('selected', 'last'):
            parity = parity and record.get('exports', {}).get(endpoint, {}).get('native_export_parity') is True
            doc = json.loads((out / f"{record['condition']}-{record['seed']}" / (endpoint + '-predictions.json')).read_text())
            if (doc['condition'], doc['seed']) != (record['condition'], record['seed']):
                raise ValueError('endpoint metadata differs from fitted identity')
            rows.extend(PredictionRow(record['condition'], record['seed'], endpoint,
                        row['image_id'], row['label'], tuple(row['probabilities'])) for row in doc['rows'])
    if native and not parity:
        raise ValueError('every native selected/last export must have exact parity')
    report = (analyzer or analyze_predictions)(rows, validation_labels=validation_labels,
               duplicate_groups=duplicate_groups, native_export_parity=native and parity)
    report['measured_costs'] = [{k: r[k] for k in ('seed', 'condition', 'training_seconds', 'peak_gpu_bytes', 'exports') if k in r}
                              for r in records]
    atomic_json(out / 'analysis.json', report)
    return report


def require_authority(authority, config_sha256, *, now, identity=None):
    numeric = ('start_epoch', 'research_deadline', 'stop_deadline', 'hourly_rate_usd', 'max_usage_usd')
    if (type(authority) is not dict or authority.get('task_id') != TASK
            or authority.get('human_training_authorized') is not True
            or authority.get('human_gpu_authorized') is not True
            or authority.get('config_sha256') != config_sha256
            or any(type(authority.get(k)) not in (int, float) or not math.isfinite(authority[k]) for k in numeric)):
        raise ValueError('explicit future training/resource authority bound to inputs is required')
    start, end, stop = [authority[k] for k in numeric[:3]]
    if (not start <= now < end or not 0 < end - start <= 3 * 3600
            or not 1200 <= stop - end <= 3600 or stop - start > 4 * 3600
            or authority['hourly_rate_usd'] <= 0
            or (stop - start) / 3600 * authority['hourly_rate_usd'] > authority['max_usage_usd']
            or not authority.get('preservation_destination')):
        raise ValueError('stale authority, budget cap or preservation reserve')
    if identity is not None and tuple(authority.get(k) for k in ('hostname', 'boot_id', 'gpu_uuid')) != tuple(identity):
        raise ValueError('authority host/GPU identity mismatch')


def worker_identity(deadline):
    """One local admission query, capped at five seconds and remaining authority."""
    import re
    import socket
    import subprocess
    check_deadline(deadline)
    try:
        hostname = socket.gethostname()
        boot_id = Path('/proc/sys/kernel/random/boot_id').read_text().strip()
    except (OSError, UnicodeError) as error:
        raise RuntimeError('local host/boot identity unavailable; no retry') from error
    uuid = r'[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}'
    if (type(hostname) is not str or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]{0,252}', hostname)
            or not re.fullmatch(uuid, boot_id)):
        raise RuntimeError('malformed host/boot identity; no retry')
    remaining = deadline - time.time()
    if remaining <= 0:
        raise TimeoutError('identity admission deadline reached; no query or retry')
    try:
        response = subprocess.check_output(
            ['nvidia-smi', '--query-gpu=uuid', '--format=csv,noheader'],
            text=True, stderr=subprocess.PIPE, timeout=min(5., remaining))
    except subprocess.TimeoutExpired as error:
        raise RuntimeError('GPU identity query timed out; no retry') from error
    except (OSError, UnicodeError, subprocess.CalledProcessError) as error:
        raise RuntimeError('GPU identity query failed; no retry') from error
    check_deadline(deadline)
    if type(response) is not str or not re.fullmatch('GPU-' + uuid, response.strip()):
        raise RuntimeError('malformed single-GPU identity response; no retry')
    return hostname, boot_id, response.strip()


def _inputs(config):
    """Reuse C's opaque-byte and JSON admission; do not duplicate its verifier."""
    from . import assets
    root = Path(config['root'])
    pins = assets.read_inventory(Path(config['inventory']), expected_sha256=config['inventory_sha256'])
    by = {pin.path: pin for pin in pins}
    def read(key):
        return assets.read_json_asset(root, by[config[key]])
    manifest, journal, view_receipt, global_receipt = [read(key) for key in
        ('manifest', 'view_journal', 'view_receipt', 'global_receipt')]
    metadata = assets.validate_target_metadata(manifest, journal, view_receipt, global_receipt)
    required = {config[k] for k in ('manifest', 'view_journal', 'view_receipt', 'global_receipt',
                                    'global_targets', 'teacher_head', 'initializer')}
    if config.get('duplicate_groups'):
        required.add(config['duplicate_groups'])
    required.update(config['view_root'] + '/' + path for path, _ in metadata.shard_hashes)
    required.update(config['images'] + '/' + row['path'] for row in manifest['rows'])
    selected = [by[path] for path in sorted(required)]
    receipt = assets.authenticate_assets(root, selected)
    # Metadata's immutable scientific pins, not a caller-relabelled inventory.
    expected = {'manifest': assets.MANIFEST_SHA256, 'view_journal': assets.VIEW_JOURNAL_SHA256,
                'global_targets': assets.GLOBAL_TARGETS_SHA256,
                'teacher_head': assets.HEAD_SHA256, 'initializer': assets.INITIALIZER_SHA256}
    if any(by[config[key]].sha256 != pin for key, pin in expected.items()):
        raise ValueError('declared scientific input differs from retained source')
    for path, pin in metadata.shard_hashes:
        if by[config['view_root'] + '/' + path].sha256 != pin:
            raise ValueError('feature shard differs from authenticated journal')
    return assets, root, by, manifest, journal, metadata, receipt


def _load_targets(config, inputs):
    if platform.system() != 'Linux':
        raise RuntimeError('real array reads require authorized Linux')
    import numpy as np
    import torch
    assets, root, by, manifest, journal, metadata, _ = inputs
    def archive(relative):
        # C's descriptor/hash-bound byte reader closes the check/read gap.
        return np.load(io.BytesIO(assets._read_bound(root, by[relative], collect=True)), allow_pickle=False)
    with archive(config['teacher_head']) as doc:
        if doc.files != ['theta'] or doc['theta'].dtype != np.float64 or doc['theta'].shape != (102 * 769,):
            raise ValueError('retained teacher-head dimensions/dtype')
        theta = doc['theta'].copy()
    if not np.isfinite(theta).all():
        raise ValueError('nonfinite retained teacher head')
    w, bias = theta[:102 * 768].reshape(102, 768), theta[102 * 768:]
    with archive(config['global_targets']) as doc:
        if (doc.files != ['image_ids', 'logits'] or doc['image_ids'].tolist() != list(metadata.train_ids)
                or doc['logits'].shape != (1020, 102) or doc['logits'].dtype != np.float64):
            raise ValueError('train-only global target dimensions/IDs')
        global_logits = doc['logits'].copy()
    views, features = [], []
    for entry in journal['rows']:
        with archive(config['view_root'] + '/' + entry['path']) as doc:
            if (doc.files != ['features', 'logits'] or doc['features'].dtype != np.float32
                    or doc['features'].shape != (10, 768) or doc['logits'].dtype != np.float64
                    or doc['logits'].shape != (10, 102)
                    or not np.isfinite(doc['features']).all() or not np.isfinite(doc['logits']).all()):
                raise ValueError('per-photo feature/logit shard dimensions/dtype/finiteness')
            np.testing.assert_allclose(doc['logits'], doc['features'].astype(np.float64) @ w.T + bias,
                                       rtol=1e-10, atol=1e-10)
            features.append(doc['features'].copy()); views.append(doc['logits'].copy())
    labels = {r['image_id']: r['label'] for r in manifest['rows'] if r['split'] == 'train'}
    return TargetTables(list(metadata.train_ids), labels, torch.from_numpy(global_logits),
                        torch.from_numpy(np.stack(views)), torch.from_numpy(np.stack(features)))


def state_digest(state):
    h = hashlib.sha256()
    for key, value in sorted(state.items()):
        h.update(key.encode()); h.update(str(value.dtype).encode()); h.update(str(tuple(value.shape)).encode())
        h.update(value.detach().cpu().contiguous().numpy().tobytes())
    return h.hexdigest()


def _loaders(source, manifest, image_root, seed):
    import torch
    return {split: torch.utils.data.DataLoader(source.base.Images(
        [r for r in manifest['rows'] if r['split'] == split], image_root, 'compact'),
        batch_size=12, shuffle=split == 'train', generator=torch.Generator().manual_seed(seed),
        num_workers=4, pin_memory=True, persistent_workers=True) for split in ('train', 'val')}


def _shutdown(loaders):
    for loader in loaders.values():
        iterator = getattr(loader, '_iterator', None)
        if iterator is not None:
            iterator._shutdown_workers()


def measure_deployment(source, model, manifest, image_root, deadline):
    """Same-host source-equivalent batch-one timing, selected base only."""
    if platform.system() != 'Linux':
        raise RuntimeError('real deployment timing requires authorized Linux/CUDA')
    import torch
    import numpy as np
    rows = sorted([r for r in manifest['rows'] if r['split'] == 'train'], key=lambda r: r['image_id'])[:100]
    if len(rows) != 100:
        raise ValueError('declared hundred training photographs required for timing')
    images = source.base.Images(rows, image_root, 'compact')
    observations = []
    model.eval()
    with torch.inference_mode():
        for index in list(range(10)) + list(range(100)):
            check_deadline(deadline); torch.cuda.synchronize(); started = time.perf_counter()
            x, _, _ = images[index]; x = x[None].to('cuda')
            torch.cuda.synchronize(); forward = time.perf_counter()
            model(x); torch.cuda.synchronize(); ended = time.perf_counter()
            observations.append([(ended - forward) * 1000, (ended - started) * 1000])
    measured = np.asarray(observations[10:])
    return dict(count=100, warmup=10, batch_size=1, native_measured=True, projector_at_deployment=False,
                image_ids=[r['image_id'] for r in rows], observations_ms=measured.tolist(),
                forward_ms=dict(p50=float(np.percentile(measured[:, 0], 50)), p95=float(np.percentile(measured[:, 0], 95))),
                decode_hash_preprocess_transfer_forward_ms=dict(p50=float(np.percentile(measured[:, 1], 50)),
                                                               p95=float(np.percentile(measured[:, 1], 95))),
                note='Same-host batch-one selected deployment; no teacher timing/extraction or final-test access.')


def native_mechanics(source, initializer, loaders, targets, deadline):
    """Runs only under future native authority; generated tests never call it."""
    import torch
    from .model import attach_projector, deployment_model, deployment_state
    from .objective import objective
    check_deadline(deadline)
    base = source.model.build_model(initializer, condition='compact', seed=17).to('cuda')
    if sum(p.numel() for p in base.parameters()) != 1114194 or sum(p.numel() for p in base.parameters() if p.requires_grad) != 953474:
        raise ValueError('original partially trainable architecture differs')
    rng, cuda_rng = torch.get_rng_state().clone(), [v.clone() for v in torch.cuda.get_rng_state_all()]
    initial = state_digest(base.state_dict()); wrapped = attach_projector(base, seed=17).to('cuda')
    if not torch.equal(rng, torch.get_rng_state()) or not all(torch.equal(a, b) for a, b in zip(cuda_rng, torch.cuda.get_rng_state_all())):
        raise ValueError('projector changed matched RNG')
    if state_digest(base.state_dict()) != initial:
        raise ValueError('projector changed the base initialization')
    if (sum(p.numel() for p in wrapped.parameters()) != 1556562
            or sum(p.numel() for p in wrapped.parameters() if p.requires_grad) != 1395842):
        raise ValueError('declared feature-arm parameter count differs')
    groups = wrapped.optimizer_groups()
    grouped = [p for group in groups for p in group['params']]
    if ([group['lr'] for group in groups] != [.001, .0001]
            or len({id(p) for p in grouped}) != len(grouped)
            or {id(p) for p in grouped} != {id(p) for p in wrapped.parameters() if p.requires_grad}
            or not {id(p) for p in wrapped.projector.parameters()} <= {id(p) for p in groups[0]['params']}):
        raise ValueError('original optimizer groups/projector placement differ')
    wrapped.train()
    if any(module.training for module in base.modules() if isinstance(module, torch.nn.modules.batchnorm._BatchNorm)):
        raise ValueError('native BN running statistics are not frozen')
    x, y, ids = next(iter(loaders['train'])); x, y = x.to('cuda'), y.to('cuda')
    g, v, f = targets.get(ids, 'cuda')
    if any(t.requires_grad for t in (g, v, f)):
        raise ValueError('teacher targets must be detached')
    from .objective import feature_distance
    a = torch.zeros(1, 10, 768, device='cuda'); b = torch.zeros_like(a)
    a[..., 0] = 1; b[..., 1] = 1
    if (feature_distance(a, b).item() != 1 or feature_distance(a, -a).item() != 2
            or feature_distance(a, a).item() != 0
            or feature_distance(a.repeat(2, 1, 1), b.repeat(2, 1, 1)).item() != 1
            or not torch.isfinite(feature_distance(a * 1e-12, b * 0))):
        raise ValueError('native positive distance, normalization or once-only reduction differs')
    outputs = wrapped(x, feature_active=True)
    b = objective(outputs, y, g, v, None, 'B', ids, 1, source_objective=source.transfer.objective)
    z = objective(outputs, y, g, v, None, 'F', ids, 1, source_objective=source.transfer.objective, feature_weight=0.)
    encoder = [p for p in base.encoder.parameters() if p.requires_grad]
    gb = torch.autograd.grad(b['total'], encoder, retain_graph=True, allow_unused=True)
    gz = torch.autograd.grad(z['total'], encoder, retain_graph=True, allow_unused=True)
    if not torch.equal(b['total'], z['total']) or any((a is None) != (c is None) or
        (a is not None and not torch.equal(a, c)) for a, c in zip(gb, gz)):
        raise ValueError('lambda-zero loss/gradient differs from B')
    values = objective(outputs, y, g, v, f, 'F', ids, 1, source_objective=source.transfer.objective)
    diagnostic = component_gradients(values['base_total'], values['feature'], encoder, wrapped.projector.parameters())
    wrapped.eval()
    with torch.inference_mode():
        before = wrapped(x, feature_active=True)['probabilities']
        after = deployment_model(wrapped)(x)['probabilities']
    if not torch.equal(before, after) or any('projector' in key for key in deployment_state(wrapped)):
        raise ValueError('native projector-removal parity failed')
    result = dict(native_verified=True, teacher_features_require_grad=f.requires_grad,
                  lambda_zero_exact=True, base_initial_sha256=initial, projector_rng_isolated=True,
                  training_batch_parity=True, optimizer_groups=True, frozen_bn=True,
                  positive_distance_normalization_once=True, diagnostic=diagnostic, full_endpoint_export_parity=False)
    del base, wrapped, x, y, outputs, values, g, v, f
    torch.cuda.empty_cache()
    return result


def train_epoch(model, optimizer, batches, targets, source, *, condition, epoch, train_rows, deadline, diagnostics):
    import torch
    from .model import deployment_model
    from .objective import objective
    model.train(); totals = {}; examples = 0; order = hashlib.sha256(); lookup_seconds = 0.
    mapping = feature_permutation(train_rows, epoch) if condition == 'F_shuffle' else None
    for batch, (x, y, ids) in enumerate(batches, 1):
        check_deadline(deadline); actual_ids = ids.tolist()
        order.update(','.join(map(str, actual_ids)).encode() + b';')
        x, y = x.to('cuda', non_blocking=True), y.to('cuda', non_blocking=True)
        started = time.perf_counter()
        g, v, f = targets.get(ids, 'cuda', feature_ids=[mapping[i] for i in actual_ids] if mapping else None,
                              with_features=condition in ('F', 'F_shuffle'))
        lookup_seconds += time.perf_counter() - started
        optimizer.zero_grad(set_to_none=True); outputs = model(x)
        values = objective(outputs, y, g, v, f if condition in ('F', 'F_shuffle') else None,
                           condition, ids, epoch, source_objective=source.transfer.objective)
        if not torch.isfinite(values['total']):
            raise ValueError('nonfinite training objective')
        if (epoch, batch) in DIAGNOSTICS:
            record = dict(epoch=epoch, batch=batch, image_ids=actual_ids,
                          feature_target_ids=[mapping[i] for i in actual_ids] if mapping else actual_ids,
                          feature_coefficient=values['feature_coefficient'], training_only=True)
            if condition in ('F', 'F_shuffle'):
                record.update(component_gradients(values['base_total'], values['feature'],
                    [p for p in deployment_model(model).encoder.parameters() if p.requires_grad], model.projector.parameters()))
            else:
                gradients = torch.autograd.grad(values['base_total'],
                    [p for p in model.encoder.parameters() if p.requires_grad], retain_graph=True, allow_unused=True)
                record['encoder_base_norm'] = float(torch.stack([g.detach().square().sum() for g in gradients if g is not None]).sum().sqrt())
                if not math.isfinite(record['encoder_base_norm']):
                    raise ValueError('nonfinite control diagnostic')
            diagnostics.append(record)
        values['total'].backward()
        if any(p.grad is not None and not torch.isfinite(p.grad).all() for p in model.parameters()):
            raise ValueError('nonfinite optimizer gradient')
        optimizer.step(); examples += len(y)
        for key in ('total', 'supervised', 'kd', 'view', 'relative', 'feature'):
            totals[key] = totals.get(key, 0.) + float(values[key].detach()) * len(y)
        for branch in ('overview', 'detail'):
            key = branch + '_ce'
            totals[key] = totals.get(key, 0.) + float(torch.nn.functional.cross_entropy(outputs[branch + '_logits'].detach(), y)) * len(y)
    if examples != 1020 or batch != 85:
        raise ValueError('original 1020-photo/85-update epoch differs')
    return dict(losses={k: v / examples for k, v in totals.items()}, examples=examples, updates=batch,
                train_order_sha256=order.hexdigest(), target_lookup_seconds=lookup_seconds)


def _checkpoint(source, model, optimizer, loaders, common):
    import torch
    import numpy as np
    import random
    numpy_rng = np.random.get_state()
    return dict(common, training_state={k: v.detach().cpu() for k, v in model.state_dict().items()},
                optimizer_state=optimizer.state_dict(), torch_rng=torch.get_rng_state(),
                cuda_rng=torch.cuda.get_rng_state_all(), loader_rng={k: v.generator.get_state() for k, v in loaders.items()},
                python_rng=random.getstate(), numpy_rng=dict(algorithm=numpy_rng[0], keys=numpy_rng[1].tolist(),
                    position=numpy_rng[2], has_gauss=numpy_rng[3], cached_gaussian=numpy_rng[4]),
                worker_rng='deterministic nonrandom preprocessing; no automatic continuation')


def export_endpoints(source, initializer, out, loaders, *, seed, condition, deadline, manifest, image_root):
    import torch
    from .model import attach_projector, deployment_state
    receipts = {}
    for endpoint in ('selected', 'last'):
        check_deadline(deadline)
        payload = torch.load(out / (endpoint + '.pt'), map_location='cpu', weights_only=True)
        base = source.model.build_model(initializer, condition='compact', seed=seed)
        training = attach_projector(base, seed=seed) if condition in ('F', 'F_shuffle') else base
        training.load_state_dict(payload['training_state'], strict=True)
        export = dict(task_id=TASK, condition=condition, seed=seed, epoch=payload['epoch'],
                      model_state=deployment_state(training), projector_at_deployment=False, binding=payload['binding'])
        source.base.save_tensors(out / (endpoint + '-deployment.pt'), export)
        deployed = source.model.build_model(initializer, condition='compact', seed=seed)
        deployed.load_state_dict(torch.load(out / (endpoint + '-deployment.pt'), map_location='cpu', weights_only=True)['model_state'], strict=True)
        deployed = deployed.to('cuda').eval()
        replay = source.base.evaluate_model(deployed, loaders['val'], 'compact', 'cuda', deadline)
        reference = json.loads((out / (endpoint + '-predictions.json')).read_text())['rows']
        if [(r['image_id'], r['probabilities']) for r in replay] != [(r['image_id'], r['probabilities']) for r in reference]:
            raise ValueError('full native endpoint export parity failed')
        receipts[endpoint] = dict(native_export_parity=True, images=1020,
            checkpoint_sha256=sha(out / (endpoint + '.pt')), deployment_sha256=sha(out / (endpoint + '-deployment.pt')),
            deployment_bytes=(out / (endpoint + '-deployment.pt')).stat().st_size, projector_at_deployment=False)
        if endpoint == 'selected':
            receipts[endpoint]['deployment_cost'] = measure_deployment(source, deployed, manifest, image_root, deadline)
        del payload, base, training, deployed, replay
        torch.cuda.empty_cache()
    atomic_json(out / 'export-parity.json', receipts)
    return receipts


def fit_native(source, config, manifest, targets, *, seed, condition, out, deadline, binding):
    import torch
    from .model import attach_projector
    if platform.system() != 'Linux':
        raise RuntimeError('real fitting requires authorized Linux/CUDA')
    out.mkdir(); started = time.monotonic(); torch.manual_seed(seed); torch.cuda.manual_seed_all(seed)
    initializer = Path(config['root']) / config['initializer']
    base = source.model.build_model(initializer, condition='compact', seed=seed)
    initial = state_digest(base.state_dict())
    model = attach_projector(base, seed=seed) if condition in ('F', 'F_shuffle') else base
    projector_initial = state_digest(model.projector.state_dict()) if hasattr(model, 'projector') else None
    model = model.to('cuda')
    optimizer = torch.optim.AdamW(model.optimizer_groups(), weight_decay=.0001)
    loaders = _loaders(source, manifest, Path(config['root']) / config['images'], seed)
    history, diagnostics, best, selected_epoch = [], [], -1., None
    train_rows = [r for r in manifest['rows'] if r['split'] == 'train']
    torch.cuda.reset_peak_memory_stats()
    try:
        for epoch in range(1, 21):
            row = train_epoch(model, optimizer, loaders['train'], targets, source, condition=condition,
                              epoch=epoch, train_rows=train_rows, deadline=deadline, diagnostics=diagnostics)
            predictions = source.base.evaluate_model(model, loaders['val'], 'compact', 'cuda', deadline)
            for p in predictions:
                p.pop('attention', None)
            score = source.base.metrics(predictions)
            from .analysis import NLL_FLOOR
            nll = math.fsum(-math.log(max(p['probabilities'][p['label']], NLL_FLOOR)) for p in predictions) / len(predictions)
            history.append(dict(row, epoch=epoch, accuracy=score['accuracy'], macro_recall=score['macro_recall'], nll=nll))
            common = dict(task_id=TASK, seed=seed, condition=condition, epoch=epoch, binding=binding,
                          initial_shared_sha256=initial, projector_initial_sha256=projector_initial, history=history)
            payload = _checkpoint(source, model, optimizer, loaders, common)
            source.base.save_tensors(out / 'last.pt', payload)
            atomic_json(out / 'last-predictions.json', dict(common, rows=predictions))
            if score['accuracy'] > best:
                best, selected_epoch = score['accuracy'], epoch
                source.base.save_tensors(out / 'selected.pt', payload)
                atomic_json(out / 'selected-predictions.json', dict(common, rows=predictions))
            atomic_json(out / 'history.json', history); atomic_json(out / 'diagnostics.json', diagnostics)
            if sum(p.stat().st_size for p in out.parent.rglob('*') if p.is_file()) > 5_000_000_000:
                raise RuntimeError('new output storage cap reached')
        if len(diagnostics) != 20:
            raise ValueError('twenty declared training diagnostics required')
        torch.cuda.synchronize()
        peak = torch.cuda.max_memory_allocated(); elapsed = time.monotonic() - started
        del model, optimizer, base, payload
        torch.cuda.empty_cache()
        exports = export_endpoints(source, initializer, out, loaders, seed=seed, condition=condition,
                                   deadline=deadline, manifest=manifest, image_root=Path(config['root']) / config['images'])
        result = dict(seed=seed, condition=condition, selected_epoch=selected_epoch, epochs=20, updates=1700,
                      training_seconds=elapsed, peak_gpu_bytes=peak, initial_shared_sha256=initial,
                      projector_initial_sha256=projector_initial, history=history, exports=exports,
                      optimizer='source_AdamW_defaults_weight_decay_0.0001', binding=binding)
        atomic_json(out / 'result.json', result)
        return result
    finally:
        _shutdown(loaders)
        torch.cuda.empty_cache()


def execute(config_path, authority_path, out):
    if authority_path is None:
        raise ValueError('explicit future execution authority is required; preparation is not authority')
    if platform.system() != 'Linux':
        raise RuntimeError('native execution requires Linux/CUDA; no Mac/CPU fallback')
    if sys.version_info[:2] != (3, 11):
        raise RuntimeError('original Python 3.11 runtime required')
    authority = json.loads(Path(authority_path).read_text())
    require_authority(authority, sha(config_path), now=time.time())
    config = json.loads(Path(config_path).read_text())
    if config.get('schema') != 'flowers_feature_transfer_inputs_v1':
        raise ValueError('reviewed explicit input mapping required')
    output = Path(out)
    immutable_roots = [Path(config[key]).resolve() for key in ('root', 'source_root')]
    immutable_roots.append(Path(__file__).resolve().parents[2])
    if not output.is_absolute() or output.exists() or any(
        output.resolve().is_relative_to(root) for root in immutable_roots):
        raise ValueError('fresh absolute output must be outside immutable input/source roots')
    authenticate_source(config['source_root'])
    implementation = {name: sha(Path(__file__).parent / name) for name in
                      ('protocol.py', 'model.py', 'objective.py', 'run.py', 'assets.py', 'analysis.py')}
    if authority.get('implementation_sha256') != implementation:
        raise ValueError('future authority must bind the reviewed implementation bytes')
    from importlib.metadata import version
    versions = {name: version(name).split('+')[0] for name in ('torch', 'torchvision', 'numpy', 'Pillow', 'scipy')}
    if versions != dict(torch='2.11.0', torchvision='0.26.0', numpy='1.26.4', Pillow='12.2.0', scipy='1.17.1'):
        raise RuntimeError('original pinned runtime versions required')
    identity = worker_identity(authority['research_deadline'])
    require_authority(authority, sha(config_path), now=time.time(), identity=identity)
    source = load_original_source(config['source_root'])
    inputs = _inputs(config); manifest = inputs[3]; source.base.validate_manifest(manifest)
    if os.environ.get('CUBLAS_WORKSPACE_CONFIG') != ':4096:8':
        raise RuntimeError('set CUBLAS_WORKSPACE_CONFIG=:4096:8 before this fresh native interpreter')
    import torch
    if not torch.cuda.is_available() or torch.cuda.device_count() != 1:
        raise RuntimeError('one admitted CUDA GPU required; no fallback')
    torch.set_num_threads(2); torch.backends.cuda.matmul.allow_tf32 = False
    torch.backends.cudnn.allow_tf32 = False; torch.backends.cudnn.benchmark = False
    torch.use_deterministic_algorithms(True)
    binding = dict(task_id=TASK, config_sha256=sha(config_path), authority_sha256=sha(authority_path),
                   source=authenticate_source(config['source_root']), assets_sha256=inputs[-1].asset_set_sha256,
                   implementation_sha256=implementation, versions=versions, gpu_uuid=authority['gpu_uuid'],
                   gpu_name=torch.cuda.get_device_name(), cuda_version=torch.version.cuda,
                   cudnn_version=torch.backends.cudnn.version(), float32=True, tf32=False,
                   cublas_workspace_config=os.environ['CUBLAS_WORKSPACE_CONFIG'])
    targets = None
    def prepare():
        nonlocal targets
        targets = _load_targets(config, inputs)
        loaders = _loaders(source, manifest, Path(config['root']) / config['images'], 17)
        try:
            admission = native_mechanics(source, Path(config['root']) / config['initializer'], loaders, targets, authority['research_deadline'])
        finally:
            _shutdown(loaders)
        atomic_json(Path(out) / 'native-admission.json', admission)
        atomic_json(Path(out) / 'binding.json', binding)
        train = [r for r in manifest['rows'] if r['split'] == 'train']
        atomic_json(Path(out) / 'feature-permutations.json', {str(e): feature_permutation(train, e) for e in range(1, 21)})
    def final_check(records):
        check_deadline(authority['research_deadline'])
        groups = None
        if config.get('duplicate_groups'):
            from . import assets
            doc = assets.read_json_asset(inputs[1], inputs[2][config['duplicate_groups']])
            groups = {int(i): group for i, group in doc['validation_duplicate_groups'].items()}
        finalize_run(out, records, validation_labels=dict(inputs[5].validation_labels),
                     duplicate_groups=groups, native=True)
        check_deadline(authority['research_deadline'])
    return run_queue(out, lambda seed, condition, dest: fit_native(source, config, manifest, targets,
        seed=seed, condition=condition, out=dest, deadline=authority['research_deadline'], binding=binding),
        prepare, final_check=final_check, native=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    commands.add_parser('plan')
    execute_parser = commands.add_parser('execute')
    for name in ('config', 'authority', 'out'):
        execute_parser.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args()
    if args.command == 'plan':
        print(json.dumps(preparation_plan(), indent=2, sort_keys=True))
    else:
        execute(args.config, args.authority, args.out)


if __name__ == '__main__':
    main()
