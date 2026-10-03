"""Fixed terminal-epoch head fits on authenticated, fold-contained features."""
import hashlib
import io
import math
from pathlib import Path
import random
import time

from .assets import digest, json_bytes, local_path, read_bytes, read_json, valid_sha, write_new
from .model import ARMS, LABELS, build_head, validate_tokens
from .runtime import PREPROCESS_IDENTITY

SOURCES = ('plantvillage', 'plantseg')
FIELDS = ('image_id', 'dataset_id', 'group_id', 'image_sha256', 'label_id', 'split', 'fold')
RECIPE = dict(schema_version=1, epochs=50, batch_size=12, optimizer='AdamW',
              learning_rate=.001, weight_decay=.0001, terminal=True,
              dtype='float32', scheduler=None, augmentation=None,
              loss='mean-cross-entropy', sampler='uniform-cell-then-group-then-image-v1')


def _rows(records):
    if not isinstance(records, (list, tuple)) or not records:
        raise ValueError('nonempty canonical records required')
    rows, seen, groups, contents = [], set(), {}, {}
    for record in records:
        if not isinstance(record, dict) or not all(k in record for k in FIELDS):
            raise ValueError('canonical source row required')
        row = {k: record[k] for k in FIELDS}
        if (any(not isinstance(row[k], str) or not row[k] for k in FIELDS[:-1])
                or row['image_id'] in seen or row['dataset_id'] not in SOURCES
                or row['label_id'] not in LABELS or row['split'] != 'train'
                or not valid_sha(row['image_sha256']) or type(row['fold']) is not int
                or row['fold'] not in (0, 1, 2)):
            raise ValueError('unique valid source-training identity required')
        seen.add(row['image_id'])
        group_signature = (row['fold'], row['dataset_id'], row['label_id'])
        if groups.setdefault(row['group_id'], group_signature) != group_signature:
            raise ValueError('group crosses fold/source/label boundary')
        if contents.setdefault(row['image_sha256'], row['fold']) != row['fold']:
            raise ValueError('content duplicate crosses fold boundary')
        rows.append(row)
    return sorted(rows, key=lambda r: r['image_id'])


def balanced_batches(records, *, seed, steps):
    """Return canonical image-ID batches, invariant to input iteration order."""
    if type(seed) is not int or seed < 0 or type(steps) is not int or steps < 1:
        raise ValueError('nonnegative seed and positive steps required')
    rows = _rows(records)
    cells = {}
    for source in SOURCES:
        for label in LABELS:
            groups = {}
            for row in rows:
                if (row['dataset_id'], row['label_id']) == (source, label):
                    groups.setdefault(row['group_id'], []).append(row['image_id'])
            if len(groups) < 2:
                raise ValueError('two distinct fit groups per source/class cell required')
            cells[(source, label)] = groups
    rng, batches = random.Random(seed), []
    for _ in range(steps):
        batch = []
        for groups in cells.values():
            for group in rng.sample(sorted(groups), 2):
                batch.append(rng.choice(groups[group]))
        batches.append(batch)
    return batches


def _deadline(max_seconds):
    if type(max_seconds) not in (int, float) or not math.isfinite(max_seconds) or max_seconds <= 0:
        raise ValueError('positive finite wall-clock bound required')
    return time.monotonic() + max_seconds


def _check_time(deadline):
    if time.monotonic() >= deadline:
        raise TimeoutError('head fit absolute deadline reached')


def code_hashes():
    root = Path(__file__).parent
    return {name: hashlib.sha256(read_bytes(root / name)).hexdigest()
            for name in ('model.py', 'assets.py', 'cache.py', 'runtime.py', 'train.py')}


def fit_head(records, feature_cache, output_dir, *, arm, fold, seed,
             authority, max_seconds, device='cpu', engineering=False):
    """Complete a fixed fit; never selects an epoch using held outcomes.

    `authority` is the immutable source-only 580-row table with original folds.
    `records` must equal its exact fit subset. Generated engineering populations
    are explicitly marked and cannot be loaded as production disease models.
    """
    deadline = _deadline(max_seconds)
    if (arm not in ARMS or type(engineering) is not bool
            or (fold is not None and (type(fold) is not int or fold not in (0, 1, 2)))
            or type(seed) is not int or seed not in (20260926, 20260927, 20260928)
            or (fold is not None and seed != 20260926) or device not in ('cpu', 'cuda')):
        raise ValueError('fixed arm/fold/seed/device recipe required')
    source, fitting = _rows(authority), _rows(records)
    expected = [r for r in source if fold is None or r['fold'] != fold]
    if fitting != expected:
        raise ValueError('fit records differ from authoritative fold membership')
    if not engineering and [sum(r['fold'] == f for r in source) for f in range(3)] != [197,193,190]:
        raise ValueError('scientific source authority must retain 580 and original fold supports')
    cache_identity = feature_cache.identity
    if cache_identity.get('preprocess_identity') != PREPROCESS_IDENTITY:
        raise ValueError('fixed feature recipe required')
    actual_seed = seed + (3 if fold is None else fold)
    steps = math.ceil(len(fitting)/12)
    schedules = [balanced_batches(fitting, seed=actual_seed+epoch, steps=steps) for epoch in range(50)]
    output = local_path(output_dir)
    if output.exists():
        raise ValueError('fresh output required; incomplete work is not blindly resumed')
    import torch
    if device == 'cuda' and not torch.cuda.is_available():
        raise ValueError('explicit CUDA unavailable; no fallback')
    # Read only fit features; a held/target cache entry cannot enter this fit.
    features = {}
    for row in fitting:
        _check_time(deadline)
        cls, patches = feature_cache.get(row)
        validate_tokens(cls[None], patches[None])
        if cls.requires_grad or patches.requires_grad:
            raise ValueError('frozen detached cache required')
        features[row['image_id']] = (cls.detach(), patches.detach())
    labels = {r['image_id']: LABELS.index(r['label_id']) for r in fitting}
    head = build_head(arm, actual_seed).to(device).train()
    initialization_sha = _state_identity(head)
    optimizer = torch.optim.AdamW(head.parameters(), lr=.001, weight_decay=.0001)
    metadata = dict(schema_version=1, method='leaf_spatial_moments_v1', arm=arm, fold=fold,
        base_seed=seed, actual_seed=actual_seed, epochs=50, optimizer_steps=steps*50,
        labels=list(LABELS), engineering=engineering, recipe=RECIPE,
        authority_sha256=digest(source), fit_items_sha256=digest(fitting),
        fit_count=len(fitting), batch_schedule_sha256=digest(schedules),
        initialization_sha256=initialization_sha,
        encoder_identity=cache_identity['encoder_identity'], preprocess_identity=PREPROCESS_IDENTITY,
        producer_sha256=code_hashes(), device=device)
    output.mkdir(parents=True, exist_ok=False)
    old_threads = torch.get_num_threads()
    old_matmul, old_cudnn = torch.backends.cuda.matmul.allow_tf32, torch.backends.cudnn.allow_tf32
    try:
        torch.set_num_threads(2)
        torch.backends.cuda.matmul.allow_tf32 = False
        torch.backends.cudnn.allow_tf32 = False
        losses = []
        for batches in schedules:
            epoch_losses = []
            for batch in batches:
                _check_time(deadline)
                cls = torch.stack([features[i][0] for i in batch]).to(device)
                patches = torch.stack([features[i][1] for i in batch]).to(device)
                target = torch.tensor([labels[i] for i in batch], device=device)
                optimizer.zero_grad(set_to_none=True)
                loss = torch.nn.functional.cross_entropy(head(cls, patches), target)
                if not torch.isfinite(loss): raise ValueError('nonfinite training loss')
                loss.backward()
                if any(p.grad is None or not torch.isfinite(p.grad).all() for p in head.parameters()):
                    raise ValueError('missing or nonfinite head gradients')
                optimizer.step()
                epoch_losses.append(float(loss.detach()))
            losses.append(sum(epoch_losses)/len(epoch_losses))
        _check_time(deadline)
        head = head.cpu().eval()
        if any(not torch.isfinite(v).all() for v in head.state_dict().values()):
            raise ValueError('nonfinite terminal state')
        metadata['training_losses'] = losses
        stream = io.BytesIO()
        torch.save(dict(schema_version=1, metadata=metadata, state_dict=head.state_dict()), stream)
        raw = stream.getvalue()
        receipt = dict(metadata, head_sha256=hashlib.sha256(raw).hexdigest(), head_bytes=len(raw))
        write_new(output/'head.pt', raw)
        write_new(output/'receipt.json', json_bytes(receipt))
        return receipt
    finally:
        torch.set_num_threads(old_threads)
        torch.backends.cuda.matmul.allow_tf32 = old_matmul
        torch.backends.cudnn.allow_tf32 = old_cudnn


def _state_identity(head):
    value = hashlib.sha256()
    for name, tensor in sorted(head.state_dict().items()):
        value.update(name.encode())
        value.update(tensor.detach().cpu().contiguous().numpy().tobytes())
    return value.hexdigest()


def load_head(output_dir, expected_identity=None):
    import torch
    root = local_path(output_dir)
    receipt = read_json(root/'receipt.json')
    if (receipt.get('schema_version') != 1 or receipt.get('arm') not in ARMS
            or receipt.get('labels') != list(LABELS) or receipt.get('recipe') != RECIPE
            or receipt.get('epochs') != 50 or receipt.get('preprocess_identity') != PREPROCESS_IDENTITY
            or receipt.get('producer_sha256') != code_hashes()
            or type(receipt.get('engineering')) is not bool):
        raise ValueError('head receipt/producer/recipe identity mismatch')
    if expected_identity is not None and any(receipt.get(k) != v for k,v in expected_identity.items()):
        raise ValueError('expected head identity mismatch')
    raw = read_bytes(root/'head.pt', maximum=2*2**20)
    if len(raw) != receipt['head_bytes'] or hashlib.sha256(raw).hexdigest() != receipt['head_sha256']:
        raise ValueError('head integrity mismatch')
    try:
        payload = torch.load(io.BytesIO(raw), map_location='cpu', weights_only=True)
        metadata = {k:v for k,v in receipt.items() if k not in ('head_sha256','head_bytes')}
        if payload['schema_version'] != 1 or payload['metadata'] != metadata:
            raise ValueError('head metadata mismatch')
        head = build_head(receipt['arm'], receipt['actual_seed'])
        head.load_state_dict(payload['state_dict'], strict=True)
        if any(not torch.isfinite(v).all() for v in head.state_dict().values()):
            raise ValueError('nonfinite head state')
    except Exception as exc:
        raise ValueError('invalid head state') from exc
    head.feature_identity = dict(schema_version=1, encoder_identity=receipt['encoder_identity'],
                                 preprocess_identity=receipt['preprocess_identity'])
    return head.eval(), receipt


def predict_records(head, records, feature_cache):
    """Canonical source/held cached predictions; caller owns cohort authority."""
    import torch
    if getattr(head, 'feature_identity', None) != feature_cache.identity:
        raise ValueError('loaded head/cache encoder and recipe identity mismatch')
    rows, seen = [], set()
    head.eval()
    with torch.inference_mode():
        for record in records:
            if record['image_id'] in seen: raise ValueError('duplicate prediction ID')
            seen.add(record['image_id'])
            cls, patches = feature_cache.get(record)
            scores = head(cls[None], patches[None]).softmax(-1)[0]
            rows.append(dict(record, schema_version=1, labels=list(LABELS), scores=scores.tolist(),
                             predicted_label=LABELS[int(scores.argmax())]))
    return rows
