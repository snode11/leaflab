"""Explicit future CUDA engineering probe; never a scientific fit or autotuner."""
import argparse
import copy
import hashlib
import math
from pathlib import Path
import platform
import time

from experiments.leaf_adaptation.campaign import preflight
from experiments.leaf_adaptation import protocol
from experiments.leaf_adaptation.runner import resource_stop
from experiments.leaf_refinement.assets import (
    digest, json_bytes, local_path, read_bytes, valid_sha, write_new,
)
from experiments.leaf_refinement.train import balanced_batches


def _batch(prepared):
    mapping = protocol.validate_authority(prepared['authority'])
    fitting = [mapping[key] for key in sorted(mapping) if mapping[key]['fold'] != 0]
    ids = balanced_batches(fitting, seed=protocol.BASE_SEED, steps=1)[0]
    return [mapping[key] for key in ids]


def _identity(prepared):
    batch = _batch(prepared)
    return dict(schema_version=1, kind='leaf_dino_cuda_profile', complete=True,
        passed=True, engineering=True, scientific_fit=False,
        config_sha256=prepared['config_sha256'], authority_sha256=digest(prepared['authority']),
        producer_sha256=prepared['config']['producer_sha256'],
        profile_code_sha256=hashlib.sha256(read_bytes(Path(__file__))).hexdigest(),
        encoder_identity=prepared['encoder_identity'], preprocess_identity=prepared['preprocess_identity'],
        recipe=copy.deepcopy(protocol.RECIPE), fold=0,
        batch_image_ids=[row['image_id'] for row in batch], batch_identity_sha256=digest(batch),
        warmup_steps=1, timed_steps=3)


def _number(value, *, positive=False):
    if type(value) not in (int, float) or not math.isfinite(value) or value < 0 or (positive and value == 0):
        raise ValueError('finite nonnegative profile measurement required')
    return value


def _arm_valid(arm):
    fields = {'seed', 'initialization_sha256', 'anchor_sha256', 'frozen_prefix_sha256',
        'losses', 'step_seconds', 'initialization_seconds', 'peak_allocated_bytes',
        'peak_reserved_bytes', 'free_before_bytes', 'free_after_bytes', 'total_bytes'}
    if type(arm) is not dict or set(arm) != fields or arm['seed'] != protocol.BASE_SEED:
        raise ValueError('closed fixed-seed arm measurements required')
    for key in ('initialization_sha256', 'anchor_sha256', 'frozen_prefix_sha256'):
        if not valid_sha(arm[key]):
            raise ValueError('profile initialization identities required')
    for key, count in (('losses', 4), ('step_seconds', 3)):
        if type(arm[key]) is not list or len(arm[key]) != count:
            raise ValueError('exact warmup/timed measurement count required')
        for value in arm[key]:
            _number(value, positive=key == 'step_seconds')
    _number(arm['initialization_seconds'])
    for key in ('peak_allocated_bytes', 'peak_reserved_bytes', 'free_before_bytes', 'free_after_bytes', 'total_bytes'):
        if type(arm[key]) is not int or arm[key] < 0:
            raise ValueError('integer byte measurements required')
    if not (0 < arm['peak_allocated_bytes'] <= arm['peak_reserved_bytes']
            <= .9 * arm['free_before_bytes'] <= arm['total_bytes']
            and arm['free_after_bytes'] <= arm['total_bytes']):
        raise ValueError('profile requires at least ten percent measured memory headroom')


def _estimate(arms, prepared, decode_seconds):
    """Transparent padded heuristic, NOT a runtime guarantee or spending grant."""
    worst_step = max(max(arm['step_seconds']) for arm in arms.values())
    initialization = max(arm['initialization_seconds'] for arm in arms.values())
    records = prepared['authority']['records']
    per_fold = [2 * (worst_step * 50 * math.ceil(sum(r['fold'] != f for r in records) / 12)
        + decode_seconds / 12 * len(records) + 2 * initialization) + 120 for f in range(3)]
    resource = prepared['config']['resource']
    if any(seconds > resource['fit_seconds'] for seconds in per_fold):
        raise ValueError('estimated fold exceeds declared fit allowance; no automatic retuning')
    return dict(method='padded-step-decode-init-v1', safety_factor=2,
        fixed_fit_overhead_seconds=120, fit_seconds_by_fold=per_fold,
        six_fit_seconds=2 * sum(per_fold), evaluation_seconds=resource['evaluation_seconds'],
        sufficient_allowance=True, runtime_guarantee=False)


def validate_profile(receipt, prepared, *, now=None):
    """Metadata-only operator check; identities/allowances are independently derived."""
    now = time.time() if now is None else now
    expected = _identity(prepared)
    extra = {'arms', 'gpu', 'python', 'started_at', 'completed_at', 'elapsed_seconds',
        'batch_decode_seconds', 'estimate', 'finite_gradients'}
    if type(receipt) is not dict or set(receipt) != set(expected) | extra:
        raise ValueError('closed profile receipt required')
    if any(json_bytes(receipt[key]) != json_bytes(value) for key, value in expected.items()):
        raise ValueError('profile/config/recipe/source identity mismatch')
    if prepared['config']['execution_authorized'] is not True or prepared['config']['device'] != 'cuda':
        raise ValueError('explicit authorized CUDA profile required')
    if type(receipt['arms']) is not dict or set(receipt['arms']) != {'B', 'R'}:
        raise ValueError('both discarded arm profiles required')
    for arm in receipt['arms'].values():
        _arm_valid(arm)
    for key in ('initialization_sha256', 'anchor_sha256', 'frozen_prefix_sha256'):
        if receipt['arms']['B'][key] != receipt['arms']['R'][key]:
            raise ValueError('paired arm initialization differs')
    if receipt['finite_gradients'] is not True:
        raise ValueError('finite complete gradients required')
    for key in ('started_at', 'completed_at', 'elapsed_seconds', 'batch_decode_seconds'):
        _number(receipt[key])
    if not prepared['config']['resource']['started_at'] <= receipt['started_at'] <= receipt['completed_at'] <= now:
        raise ValueError('profile must belong to original resource clock')
    gpu = receipt['gpu']
    if (type(gpu) is not dict or set(gpu) != {'name', 'torch', 'cuda'}
            or any(type(v) is not str or not v for v in gpu.values())
            or type(receipt['python']) is not str or not receipt['python']):
        raise ValueError('GPU/software observations required')
    estimate = _estimate(receipt['arms'], prepared, receipt['batch_decode_seconds'])
    if json_bytes(receipt['estimate']) != json_bytes(estimate):
        raise ValueError('profile estimate was not independently reproduced')
    # Full configured bounds, not the heuristic, govern launch permission.
    resource = prepared['config']['resource']
    resource_stop(resource, now, remaining=6 * resource['fit_seconds'] + resource['evaluation_seconds'])
    return receipt


def _gpu_info():
    import torch
    if not torch.cuda.is_available():
        raise ValueError('CUDA unavailable; no CPU fallback')
    return dict(name=torch.cuda.get_device_name(), torch=str(torch.__version__), cuda=str(torch.version.cuda))


def _read_batch(batch, root):
    import torch
    from experiments.leaf_adaptation.train import read_image
    start = time.perf_counter()
    pixels = torch.stack([read_image(row, root) for row in batch])
    return pixels, time.perf_counter() - start


def _deadline(deadline):
    if time.time() >= deadline:
        raise TimeoutError('profile resource deadline reached')


def _profile_arm(prepared, batch, arm, deadline):
    import torch
    try:
        return _arm_steps(prepared, batch, arm, deadline)
    finally:
        # The one-shot worker exits on failure; never retry uncertain work.
        torch.cuda.empty_cache()


def _arm_steps(prepared, batch, arm, deadline):
    import torch
    from experiments.leaf_refinement import assets
    from experiments.leaf_adaptation.model import build_model, state_sha256
    from experiments.leaf_adaptation.train import _finite
    _deadline(deadline)
    torch.cuda.empty_cache()
    free_before, total = torch.cuda.mem_get_info()
    torch.cuda.reset_peak_memory_stats()
    started = time.perf_counter()
    encoder, identity = assets.load_encoder(prepared['config']['admission_path'])
    if identity != prepared['encoder_identity']:
        raise ValueError('loaded encoder admission identity differs')
    model = build_model(encoder, seed=protocol.BASE_SEED, engineering=prepared['authority']['synthetic'])
    result = dict(seed=protocol.BASE_SEED, initialization_sha256=state_sha256(model.state_dict()),
        anchor_sha256=model.anchor_sha256, frozen_prefix_sha256=model.frozen_prefix_sha256)
    model.to('cuda').train()
    optimizer = torch.optim.AdamW(model.optimizer_groups())
    torch.cuda.synchronize()
    result['initialization_seconds'] = time.perf_counter() - started
    losses, durations = [], []
    for step in range(4):
        _deadline(deadline)
        torch.cuda.synchronize()
        started = time.perf_counter()
        images = prepared['_profile_pixels'].to('cuda')
        labels = torch.tensor([protocol.LABELS.index(row['label_id']) for row in batch], device='cuda')
        optimizer.zero_grad(set_to_none=True)
        loss = torch.nn.functional.cross_entropy(model(images), labels)
        if arm == 'R':
            loss = loss + model.anchor_penalty(protocol.RECIPE['anchor_lambda'])
        if not torch.isfinite(loss):
            raise ValueError('nonfinite profile loss')
        loss.backward()
        grads = [p.grad for p in model.parameters() if p.requires_grad]
        if any(g is None for g in grads) or not torch.stack([torch.isfinite(g).all() for g in grads]).all():
            raise ValueError('missing/nonfinite profile gradients')
        optimizer.step()
        torch.cuda.synchronize()
        duration = time.perf_counter() - started
        losses.append(float(loss.detach()))
        if step:
            durations.append(duration)
        _deadline(deadline)
    _finite(model.state_dict())
    model.check_invariants()
    free_after, _ = torch.cuda.mem_get_info()
    result.update(losses=losses, step_seconds=durations,
        peak_allocated_bytes=torch.cuda.max_memory_allocated(),
        peak_reserved_bytes=torch.cuda.max_memory_reserved(), free_before_bytes=free_before,
        free_after_bytes=free_after, total_bytes=total)
    # No checkpoint, prediction or optimizer state survives this function.
    del optimizer, model, encoder, loss, grads, images, labels
    return result


def run_profile(config_path, config_sha256, output, *, execute=False):
    if execute is not True:
        raise ValueError('explicit --execute required; profile consumes compute')
    prepared = preflight(config_path, config_sha256, now=time.time())
    config = prepared['config']
    output = local_path(output)
    if config['execution_authorized'] is not True or config['device'] != 'cuda':
        raise ValueError('authorized CUDA config required before profile')
    if output.exists() or output.is_relative_to(local_path(config['output_root'])) or not output.parent.is_dir():
        raise ValueError('fresh profile file outside campaign with existing parent required')
    resource = config['resource']
    deadline = resource_stop(resource, time.time(), remaining=6 * resource['fit_seconds'] + resource['evaluation_seconds'])
    receipt = _identity(prepared)
    receipt.update(started_at=time.time(), gpu=_gpu_info(), python=platform.python_version(), finite_gradients=True)
    started = time.perf_counter()
    batch = _batch(prepared)
    # Import heavy dependencies only after opt-in and all metadata gates.
    import torch
    old_threads = torch.get_num_threads()
    old_matmul = torch.backends.cuda.matmul.allow_tf32
    old_cudnn = torch.backends.cudnn.allow_tf32
    try:
        torch.set_num_threads(2)
        torch.backends.cuda.matmul.allow_tf32 = False
        torch.backends.cudnn.allow_tf32 = False
        pixels, decode = _read_batch(batch, config['image_root'])
        context = dict(prepared, _profile_pixels=pixels)
        arms = {}
        for arm in protocol.ARMS:
            arms[arm] = _profile_arm(context, batch, arm, deadline)
            _arm_valid(arms[arm])
        receipt.update(arms=arms, batch_decode_seconds=decode, completed_at=time.time(),
            elapsed_seconds=time.perf_counter() - started, estimate=_estimate(arms, prepared, decode))
        if preflight(config_path, config_sha256, now=time.time()) != prepared:
            raise ValueError('profile inputs changed during execution')
        validate_profile(receipt, prepared, now=time.time())
        write_new(output, json_bytes(receipt) + b'\n')
        return receipt
    finally:
        torch.set_num_threads(old_threads)
        torch.backends.cuda.matmul.allow_tf32 = old_matmul
        torch.backends.cudnn.allow_tf32 = old_cudnn


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', required=True, type=Path)
    parser.add_argument('--config-sha256', required=True)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--execute', action='store_true')
    args = parser.parse_args()
    run_profile(args.config, args.config_sha256, args.output, execute=args.execute)


if __name__ == '__main__':
    main()
