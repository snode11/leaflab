"""Fixed source-development queue. No provider operations or external test inputs."""
import argparse
import fcntl
import hashlib
import json
import math
from pathlib import Path
import shutil
import time

from .cross_source_data import admit_source, balanced_batches, image_views
from .data import LABELS

ARMS = ('frozen', 'finetune', 'supcon', 'cross_source')
SEED = 20260926
HEADROOM = 15 * 1024**3


def _jobs():
    return [dict(arm=arm, fold=fold, directory=f'{arm}/' + (
        'final' if fold is None else f'fold-{fold}'))
        for arm in ARMS for fold in (0, 1, 2, None)]


def _fresh(path):
    path = Path(path).absolute()
    if path.exists() or path.is_symlink() or path.resolve() != path:
        raise ValueError('fresh nonsymlink output required; preserve existing runs')
    return path


def _write(path, value):
    from .train import _atomic, _json_bytes
    _atomic(path, lambda stream: stream.write(_json_bytes(value)))


def _sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _seconds(value):
    if type(value) not in (int, float) or not math.isfinite(value) or value <= 0:
        raise ValueError('positive finite max_seconds deadline required')
    return float(value)


def check_study(source_manifest, encoder_weights, *, image_root=None, synthetic=False):
    """Admission and queue preview only. No output files or models created."""
    from .challenger_train import make_folds
    from .investigator import ENCODER_SHA256, _initializer_bytes
    doc, source_sha, records = admit_source(source_manifest, image_root=image_root, synthetic=synthetic)
    if encoder_weights is None and not synthetic:
        raise ValueError('real study requires pinned local encoder weights')
    if encoder_weights is not None:
        _initializer_bytes(encoder_weights)
    folds = make_folds(doc['items'], seed=SEED)
    rows = [r['item'] for r in records if r['item']['split'] == 'train']
    for fold in (0, 1, 2, None):
        fit = [r for r in rows if fold is None or folds[r['image_id']] != fold]
        balanced_batches(fit, seed=SEED, steps=1)
    return dict(schema_version=1, synthetic=synthetic, source_manifest_sha256=source_sha,
                initializer_sha256=ENCODER_SHA256 if encoder_weights else None,
                source_train_images=len(rows), source_validation_images=len(records)-len(rows),
                fit_count=16, jobs=_jobs(), external_images_queued=0,
                actual_cuda_tested=False, full_study_executed=False)


def run_study(source_manifest, encoder_weights, output_dir, *, image_root=None,
              device='cpu', synthetic=False, epochs=20, image_size=224, max_seconds=21600):
    """Execute each fixed job once under one lock and cumulative deadline.

    A failure preserves its partial outputs and does not publish completion.
    No automatic changed-recipe resume or overwriting of accepted results.
    """
    started = time.monotonic(); deadline = started + _seconds(max_seconds)
    if type(synthetic) is not bool or (not synthetic and (epochs != 20 or image_size != 224)):
        raise ValueError('real study uses fixed recipe20epochs/224pixels')
    if (type(epochs) is not int or epochs < 1 or type(image_size) is not int
            or not 64 <= image_size <= 512 or device not in ('cpu', 'cuda')):
        raise ValueError('invalid study runtime configuration')
    out = _fresh(output_dir)
    ancestor = out.parent
    while not ancestor.exists(): ancestor = ancestor.parent
    if shutil.disk_usage(ancestor).free < HEADROOM + 250 * 1024**2:
        raise ValueError('study requires15GiB headroom plus250MiB output allowance')
    out.parent.mkdir(parents=True, exist_ok=True)
    lock_path = out.parent / '.cross-source.lock'
    if lock_path.is_symlink(): raise ValueError('nonsymlink lock required')
    with lock_path.open('a') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise ValueError('another cross-source queue is active') from exc
        _fresh(out)
        admission = check_study(source_manifest, encoder_weights, image_root=image_root, synthetic=synthetic)
        if time.monotonic() >= deadline: raise TimeoutError('study deadline during admission')
        out.mkdir()
        from .cross_source_train import fit_cross_source
        from .cross_source_evaluate import evaluate_cross_source
        state = dict(status='running', completed=[], active=None, synthetic=synthetic)
        _write(out/'queue.json', dict(admission, epochs=epochs, image_size=image_size,
            device=device, max_seconds=max_seconds, source_manifest=str(Path(source_manifest).absolute()),
            encoder_weights=str(Path(encoder_weights).absolute()) if encoder_weights else None,
            image_root=str(image_root) if image_root else None))
        try:
            for job in admission['jobs']:
                remaining = deadline - time.monotonic()
                if remaining <= 0: raise TimeoutError('cumulative study deadline')
                state['active'] = job['directory']; _write(out/'queue-state.json', state)
                fit_cross_source(source_manifest, encoder_weights, out/job['directory'],
                    arm=job['arm'], fold=job['fold'], image_root=image_root, device=device,
                    synthetic=synthetic, epochs=epochs, image_size=image_size, max_seconds=min(3600, remaining))
                if time.monotonic() >= deadline: raise TimeoutError('study deadline after fit')
                state['completed'].append(job['directory']); _write(out/'queue-state.json', state)
            state['active'] = 'evaluation'; _write(out/'queue-state.json', state)
            evaluate_cross_source(source_manifest, out, out/'evaluation', synthetic=synthetic)
            if time.monotonic() >= deadline: raise TimeoutError('study deadline before completion')
            state.update(status='complete', active=None); _write(out/'queue-state.json', state)
            files = {p.relative_to(out).as_posix(): _sha(p) for p in sorted(out.rglob('*')) if p.is_file()}
            complete = dict(schema_version=1, complete=True, synthetic=synthetic, completed_fits=16,
                external_images_queued=0, outputs=files, elapsed_seconds=time.monotonic()-started,
                new_artifact_bytes=sum(p.stat().st_size for p in out.rglob('*') if p.is_file()))
            _write(out/'completion.json', complete)
            return complete
        except Exception as exc:
            state.update(status='failed', error=f'{type(exc).__name__}: {exc}'[:1000])
            _write(out/'queue-state.json', state)
            raise


def smoke_study(source_manifest, encoder_weights, *, image_root=None, synthetic=False,
                image_size=224, max_seconds=120, device='cpu'):
    """One admitted training photo, forward/CE backward only; discard all models."""
    import torch
    from .cross_source_model import build_cross_source_model
    from .investigator_gpu_train import _precision_policy
    started = time.monotonic(); deadline = started + _seconds(max_seconds)
    if device not in ('cpu', 'cuda'): raise ValueError('device must be cpu or cuda')
    if device == 'cuda' and not torch.cuda.is_available(): raise ValueError('requested CUDA unavailable; no fallback')
    target = torch.device(device)
    if not synthetic and image_size != 224: raise ValueError('real smoke uses224pixels')
    _, source_sha, records = admit_source(source_manifest, image_root=image_root, synthetic=synthetic)
    record = min((r for r in records if r['item']['split'] == 'train'), key=lambda r: r['item']['image_id'])
    views = image_views(record['path'], image_size=image_size)[None].to(target)
    y = torch.tensor([LABELS.index(record['item']['label_id'])], device=target)
    old_threads = torch.get_num_threads(); results = {}
    try:
        torch.set_num_threads(2)
        cuda_ids = [torch.cuda.current_device()] if device == 'cuda' else []
        with torch.random.fork_rng(devices=cuda_ids), _precision_policy(target):
            for arm in ARMS:
                if time.monotonic() >= deadline: raise TimeoutError('source smoke deadline')
                if device == 'cuda': torch.cuda.reset_peak_memory_stats(target)
                arm_started = time.monotonic()
                model = build_cross_source_model(encoder_weights, arm=arm, synthetic=synthetic, seed=SEED).to(target)
                model.train(); output = model(views)
                loss = .5 * (torch.nn.functional.cross_entropy(output['preview_logits'], y)
                             + torch.nn.functional.cross_entropy(output['detail_logits'], y))
                loss.backward()
                gradients = [p.grad for p in model.parameters() if p.grad is not None]
                if not gradients or not all(torch.isfinite(g).all() for g in gradients):
                    raise ValueError('smoke gradients missing/nonfinite')
                if device == 'cuda': torch.cuda.synchronize(target)
                results[arm] = dict(parameters=sum(p.numel() for p in model.parameters()),
                    trainable_parameters=sum(p.numel() for p in model.parameters() if p.requires_grad),
                    encoder_gradients=sum(p.grad is not None for p in model.encoder_parameters()),
                    elapsed_seconds=time.monotonic()-arm_started,
                    cuda_peak_allocated_bytes=torch.cuda.max_memory_allocated(target) if device == 'cuda' else None,
                    finite_backward=True)
                del model, output, loss, gradients
        if time.monotonic() >= deadline: raise TimeoutError('source smoke deadline')
        return dict(complete=True, synthetic=synthetic, source_manifest_sha256=source_sha,
            source_training_images_used=1, image_id=record['item']['image_id'], image_size=image_size,
            accuracy_measured=False, weights_retained=False, device=device, arms=results,
            elapsed_seconds=time.monotonic()-started)
    finally:
        torch.set_num_threads(old_threads)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('operation', choices=('check', 'smoke', 'run'))
    parser.add_argument('--source-manifest', required=True)
    parser.add_argument('--encoder-weights', required=True)
    parser.add_argument('--image-root')
    parser.add_argument('--output')
    parser.add_argument('--device', choices=('cpu', 'cuda'), default='cpu')
    parser.add_argument('--max-seconds', type=float)
    args = parser.parse_args(argv)
    common = dict(image_root=args.image_root)
    if args.operation == 'check':
        result = check_study(args.source_manifest, args.encoder_weights, **common)
    elif args.operation == 'smoke':
        result = smoke_study(args.source_manifest, args.encoder_weights,
            max_seconds=120 if args.max_seconds is None else args.max_seconds, device=args.device, **common)
    else:
        if not args.output: parser.error('run requires --output')
        result = run_study(args.source_manifest, args.encoder_weights, args.output,
            device=args.device, max_seconds=21600 if args.max_seconds is None else args.max_seconds, **common)
    print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False))


if __name__ == '__main__':
    main()
