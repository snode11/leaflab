"""Source-only weighted relative-leaf fitting. Offline; no implicit acquisition."""
from collections import Counter, defaultdict
from contextlib import contextmanager
import hashlib
import io
import json
import math
import os
from pathlib import Path
import time

from PIL import Image

from .automatic_train import load_automatic_inputs
from .data import LABELS, SOURCES
from .train import _atomic, _chunks, _device, _json_bytes, _sha, validate_fit_config

METHOD_ID = 'relative_leaf_evidence_v1'
CONDITIONS = ('attention', 'uniform', 'shuffled', 'learned')
ENCODER_SHA256 = '047dcff4addef86ea5bc2eff13c9614dc11f47ab1160d0a71a25e7db994f4e1f'


def build_relative_model(condition, *, encoder_weights=None):
    from .relative import build_relative_model as build
    return build(condition, encoder_weights=encoder_weights)


def training_weights(items):
    """Equal six-cell mass, then equal observed-group mass within each cell."""
    cells, groups, seen = defaultdict(Counter), {}, set()
    for item in items:
        key, group = item.get('image_id'), item.get('group_id')
        cell = (item.get('dataset_id'), item.get('label_id'))
        if (type(key) is not str or not key.strip() or key in seen
                or type(group) is not str or not group.strip() or item.get('split') != 'train'
                or cell[0] not in SOURCES or cell[1] not in LABELS):
            raise ValueError('unique source training identities required')
        if group in groups and groups[group] != cell:
            raise ValueError('contradictory group source/label')
        groups[group] = cell
        seen.add(key)
        cells[cell][group] += 1
    if set(cells) != {(s, c) for s in SOURCES for c in LABELS}:
        raise ValueError('all six source/class cells required')
    return {r['image_id']: len(items) / (6 * len(cells[(r['dataset_id'], r['label_id'])])
            * cells[(r['dataset_id'], r['label_id'])][r['group_id']]) for r in items}


def code_hashes():
    root = Path(__file__).parent
    return {name: _sha(root / name) for name in ('relative.py', 'relative_train.py',
            'automatic_train.py', 'automatic_data.py', 'data.py', 'train.py', 'evaluate.py')}


def _items_sha(items):
    raw = json.dumps(sorted(items, key=lambda r: r['image_id']), sort_keys=True,
                     separators=(',', ':'), allow_nan=False).encode()
    return hashlib.sha256(raw).hexdigest()


def _deadline(deadline):
    if deadline is not None and time.time() >= deadline:
        raise TimeoutError('shared source-fit deadline reached')


def _images(records, config, epoch, training, device):
    import torch
    from .relative import prepare_image
    values = []
    for record in records:
        raw = record['path'].read_bytes()
        if hashlib.sha256(raw).hexdigest() != record['item']['image_sha256']:
            raise ValueError('image changed after authenticated preflight')
        with Image.open(io.BytesIO(raw)) as image:
            values.append(prepare_image(image, size=config['image_size'], seed=config['seed'],
                image_id=record['item']['image_id'], epoch=epoch, training=training))
    return torch.stack(values).to(device=device, dtype=torch.float32)


def _logits(output, count):
    import torch
    if (not isinstance(output, torch.Tensor) or tuple(output.shape) != (count, 3)
            or not torch.isfinite(output).all()):
        raise ValueError('invalid model output')
    return output


def _validation(model, records, config, device, deadline):
    import torch
    from .evaluate import _measure
    model.eval()
    rows = {}
    with torch.inference_mode():
        for indices in _chunks(list(range(len(records))), config['batch_size']):
            _deadline(deadline)
            batch = [records[i] for i in indices]
            scores = _logits(model(_images(batch, config, 0, False, device)), len(batch))
            for record, chosen in zip(batch, scores.argmax(1).cpu().tolist()):
                rows[record['item']['image_id']] = dict(status='valid', predicted_label=LABELS[chosen])
    _deadline(deadline)
    metrics, _ = _measure([r['item'] for r in records], rows)
    return metrics['macro_f1'], metrics['accuracy']


@contextmanager
def _lock(path):
    """One local writer. A crash-stale lock requires explicit operator inspection."""
    try:
        fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except FileExistsError as exc:
        raise ValueError('output already locked; inspect owner before recovery') from exc
    try:
        os.write(fd, str(os.getpid()).encode())
        yield
    finally:
        os.close(fd)
        path.unlink()


def _restore(out, state):
    payload = state['selected_payload']
    if payload is not None:
        digest = hashlib.sha256(payload).hexdigest()
        if digest != state['selected_sha256']:
            raise ValueError('selected payload corrupt')
        selected = out / 'selected.pt'
        current = _sha(selected) if selected.exists() else None
        if current != digest:
            if current != state['previous_selected_sha256']:
                raise ValueError('selected export conflict')
            _atomic(selected, lambda f: f.write(payload))
    elif (out / 'selected.pt').exists():
        raise ValueError('unexpected selected checkpoint')
    content = _json_bytes(dict(state['summary'], history=state['history']))
    path = out / 'history.json'
    if not path.exists() or path.read_bytes() != content:
        if path.exists() and _sha(path) != state['previous_history_sha256']:
            raise ValueError('history export conflict')
        _atomic(path, lambda f: f.write(content))


def fit_relative(manifest_path, output_dir, *, condition, encoder_weights, epochs=10,
                 batch_size=16, image_size=448, learning_rate=.001, threads=2,
                 seed=20260923, device='cpu', resume=False, synthetic=False, deadline=None):
    if condition not in CONDITIONS or type(resume) is not bool:
        raise ValueError('invalid relative fitting condition/resume')
    validate_fit_config(mode='raw_crop', epochs=epochs, batch_size=batch_size,
        learning_rate=learning_rate, image_size=image_size, seed=seed, threads=threads)
    if image_size < 64:
        raise ValueError('relative image size must be at least 64')
    if deadline is not None and (type(deadline) not in (int, float) or not math.isfinite(deadline)):
        raise ValueError('deadline must be finite absolute wall-clock seconds')
    _, records = load_automatic_inputs(manifest_path, purpose='train', synthetic=synthetic)
    train = [r for r in records if r['item']['split'] == 'train']
    validation = [r for r in records if r['item']['split'] == 'validation']
    weights = training_weights([r['item'] for r in train])
    group_labels = {}
    for record in records:
        item = record['item']
        cell = item['dataset_id'], item['label_id']
        if item['group_id'] in group_labels and group_labels[item['group_id']] != cell:
            raise ValueError('contradictory source/label in group')
        group_labels[item['group_id']] = cell
    initializer = _sha(encoder_weights) if encoder_weights is not None else None
    if initializer != ENCODER_SHA256 and not (synthetic and initializer is None):
        raise ValueError('pinned local ImageNet initializer required; no download/fallback')
    config = dict(condition=condition, epochs=epochs, batch_size=batch_size, image_size=image_size,
                  learning_rate=learning_rate, weight_decay=.0001, threads=threads, seed=seed, device=device)
    binding = dict(method_id=METHOD_ID, manifest_sha256=_sha(manifest_path), code_sha256s=code_hashes(),
        encoder_sha256=initializer, config=config, synthetic=synthetic,
        validation_items_sha256=_items_sha([r['item'] for r in validation]))
    out = Path(output_dir)
    allowed = {'last.pt', 'selected.pt', 'history.json'}
    if out.is_symlink() or (out.exists() and any(p.is_symlink() or p.name not in allowed for p in out.iterdir())):
        raise ValueError('unsafe or foreign output paths')
    if (out / 'last.pt').exists() and not resume:
        raise ValueError('existing fit requires explicit resume')
    if out.exists() and any(out.iterdir()) and not (out / 'last.pt').exists():
        raise ValueError('nonempty output has no resumable state')
    import torch
    out.mkdir(parents=True, exist_ok=True)
    with _lock(out / '.lock'):
        state = torch.load(out / 'last.pt', map_location='cpu', weights_only=True) if (out / 'last.pt').exists() else None
        if state:
            if not resume:
                raise ValueError('existing fit requires explicit resume')
            if state.get('binding') != binding:
                raise ValueError('relative resume identity changed')
            _restore(out, state)
            if state['summary']['complete']:
                return state['summary']
        old_threads = torch.get_num_threads()
        torch.set_num_threads(threads)
        try:
            torch.manual_seed(seed)
            target = _device(device)
            model = build_relative_model(condition, encoder_weights=encoder_weights).to(target)
            optimizer = torch.optim.AdamW(model.parameters(), lr=learning_rate, weight_decay=.0001)
            shuffle = torch.Generator().manual_seed(seed)
            epoch, cursor, order, total = 0, 0, [], 0.
            history, best, payload = [], (-1., -1.), None
            if state:
                model.load_state_dict(state['model_state'], strict=True)
                optimizer.load_state_dict(state['optimizer_state'])
                torch.set_rng_state(state['torch_rng_state'])
                shuffle.set_state(state['shuffle_state'])
                if target.type == 'cuda': torch.cuda.set_rng_state_all(state['cuda_rng_state'])
                epoch, cursor, order, total = state['epochs_done'], state['cursor'], state['order'], state['epoch_loss']
                history, best, payload = state['history'], tuple(state['best_metric']), state['selected_payload']

            def save(complete=False):
                summary = dict(schema_version=1, method_id=METHOD_ID, condition=condition, synthetic=synthetic,
                    config=config, epochs_done=epoch, complete=complete,
                    best_validation_macro_f1=best[0], best_validation_accuracy=best[1])
                rolling = dict(binding=binding, model_state=model.state_dict(), optimizer_state=optimizer.state_dict(),
                    epochs_done=epoch, cursor=cursor, order=order, epoch_loss=total, history=history,
                    best_metric=list(best), selected_payload=payload,
                    selected_sha256=hashlib.sha256(payload).hexdigest() if payload is not None else None,
                    previous_selected_sha256=_sha(out / 'selected.pt') if (out / 'selected.pt').exists() else None,
                    previous_history_sha256=_sha(out / 'history.json') if (out / 'history.json').exists() else None,
                    torch_rng_state=torch.get_rng_state(), shuffle_state=shuffle.get_state(),
                    cuda_rng_state=torch.cuda.get_rng_state_all() if target.type == 'cuda' else [], summary=summary)
                _atomic(out / 'last.pt', lambda f: torch.save(rolling, f))
                _restore(out, rolling)
                return summary

            if state is None: save()
            try:
                while epoch < epochs:
                    _deadline(deadline)
                    if not order: order = torch.randperm(len(train), generator=shuffle).tolist()
                    model.train()
                    while cursor < len(order):
                        _deadline(deadline)
                        indices = order[cursor:cursor + batch_size]
                        batch = [train[i] for i in indices]
                        optimizer.zero_grad(set_to_none=True)
                        logits = _logits(model(_images(batch, config, epoch, True, target)), len(batch))
                        labels = torch.tensor([LABELS.index(r['item']['label_id']) for r in batch], device=target)
                        per_image = torch.nn.functional.cross_entropy(logits, labels, reduction='none')
                        batch_weights = torch.tensor([weights[r['item']['image_id']] for r in batch], device=target)
                        loss = (per_image * batch_weights).mean()
                        if not torch.isfinite(loss): raise ValueError('nonfinite training loss')
                        loss.backward()
                        if any(p.grad is not None and not torch.isfinite(p.grad).all() for p in model.parameters()):
                            raise ValueError('nonfinite training gradient')
                        optimizer.step()
                        total += float(loss.detach()) * len(batch)
                        cursor += len(batch)
                    metric = _validation(model, validation, config, target, deadline)
                    history.append(dict(epoch=epoch + 1, loss=total / len(train),
                                        validation_macro_f1=metric[0], validation_accuracy=metric[1]))
                    if metric > best:
                        best = metric
                        selected = dict(schema_version=1, method_id=METHOD_ID, condition=condition,
                            labels=list(LABELS), synthetic=synthetic, binding=binding, selected_epoch=epoch + 1,
                            validation_macro_f1=best[0], validation_accuracy=best[1],
                            model_state={k: v.detach().cpu() for k, v in model.state_dict().items()})
                        buffer = io.BytesIO()
                        torch.save(selected, buffer)
                        payload = buffer.getvalue()
                    epoch += 1
                    cursor, order, total = 0, [], 0.
                    summary = save(complete=epoch == epochs)
                return summary
            except TimeoutError:
                return save(complete=False)
        finally:
            torch.set_num_threads(old_threads)


def _checkpoint(saved, synthetic):
    binding = saved.get('binding', {})
    if (type(saved.get('schema_version')) is not int or saved['schema_version'] != 1
            or saved.get('method_id') != METHOD_ID or saved.get('condition') not in CONDITIONS
            or saved.get('labels') != list(LABELS) or saved.get('synthetic') is not synthetic
            or binding.get('method_id') != METHOD_ID or binding.get('synthetic') is not synthetic
            or binding.get('code_sha256s') != code_hashes()
            or binding.get('config', {}).get('condition') != saved['condition']):
        raise ValueError('relative checkpoint identity mismatch')
    if binding.get('encoder_sha256') != ENCODER_SHA256 and not (synthetic and binding.get('encoder_sha256') is None):
        raise ValueError('checkpoint initializer mismatch')


def _validate_rows(rows, records, binding):
    from .evaluate import evaluate
    evaluate([r['item'] for r in records], rows)
    for row, record in zip(rows, records):
        item = record['item']
        if (any(row.get(k) != item[k] for k in ('image_id', 'dataset_id', 'group_id', 'image_sha256', 'split'))
                or any(row.get(k) != binding[k] for k in ('method_id', 'condition', 'synthetic', 'labels', 'checkpoint_sha256'))
                or type(row.get('schema_version')) is not int or row['schema_version'] != 1):
            raise ValueError('retained prediction identity/order mismatch')
        values = row.get('probabilities')
        if row['status'] == 'valid':
            if (type(values) is not list or len(values) != 3 or any(type(v) not in (int, float)
                    or not math.isfinite(v) or not 0 <= v <= 1 for v in values)
                    or abs(sum(values) - 1) > 1e-5
                    or values[LABELS.index(row['predicted_label'])] != max(values)):
                raise ValueError('invalid retained probability vector')
        elif (row['status'] != 'error' or values is not None or row.get('predicted_label') is not None
              or row.get('reason') != 'invalid_model_output'):
            raise ValueError('invalid retained error row')


def predict_relative(checkpoint, manifest_path, output_path, *, batch_size=16, threads=2,
                     device='cpu', synthetic=False):
    if type(batch_size) is not int or not 1 <= batch_size <= 64 or type(threads) is not int or not 1 <= threads <= 16:
        raise ValueError('invalid prediction batch/threads')
    _, records = load_automatic_inputs(manifest_path, purpose='predict', synthetic=synthetic)
    if any(r['item']['dataset_id'] not in SOURCES or r['item']['split'] != 'validation' for r in records):
        raise ValueError('relative pilot prediction requires source validation only')
    import torch
    raw = Path(checkpoint).read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    saved = torch.load(io.BytesIO(raw), map_location='cpu', weights_only=True)
    _checkpoint(saved, synthetic)
    trained = saved['binding']
    if _items_sha([r['item'] for r in records]) != trained['validation_items_sha256']:
        raise ValueError('validation population differs from checkpoint source')
    binding = dict(schema_version=1, method_id=METHOD_ID, condition=saved['condition'], synthetic=synthetic,
        checkpoint_sha256=digest, manifest_sha256=_sha(manifest_path), training_manifest_sha256=trained['manifest_sha256'],
        labels=list(LABELS), seed=trained['config']['seed'], config=trained['config'],
        code_sha256s=trained['code_sha256s'], encoder_sha256=trained['encoder_sha256'],
        validation_items_sha256=trained['validation_items_sha256'])
    output = Path(output_path)
    side = output.with_suffix(output.suffix + '.binding.json')
    if output.is_symlink() or side.is_symlink(): raise ValueError('unsafe prediction paths')
    output.parent.mkdir(parents=True, exist_ok=True)
    with _lock(output.with_suffix(output.suffix + '.lock')):
        completed = None
        if side.exists():
            old = json.loads(side.read_text())
            completed = old.pop('output_sha256', None)
            if old != binding: raise ValueError('prediction binding changed')
            if completed is not None and (not output.exists() or _sha(output) != completed):
                raise ValueError('completed prediction bytes changed')
        elif output.exists():
            raise ValueError('prediction output missing binding')
        rows = []
        if output.exists():
            content = output.read_bytes()
            if content and not content.endswith(b'\n'): raise ValueError('incomplete prediction tail')
            rows = [json.loads(line) for line in content.splitlines()]
        _validate_rows(rows, records, binding)
        if completed is not None and len(rows) != len(records): raise ValueError('incomplete completed population')
        if len(rows) < len(records):
            old_threads = torch.get_num_threads()
            torch.set_num_threads(threads)
            try:
                model = build_relative_model(saved['condition'])
                model.load_state_dict(saved['model_state'], strict=True)
                target = _device(device)
                model.to(target).eval()
                if not side.exists(): _atomic(side, lambda f: f.write(_json_bytes(binding)))
                for indices in _chunks(list(range(len(rows), len(records))), batch_size):
                    batch = [records[i] for i in indices]
                    with torch.inference_mode():
                        scores = model(_images(batch, trained['config'], 0, False, target))
                    valid_shape = isinstance(scores, torch.Tensor) and tuple(scores.shape) == (len(batch), 3)
                    for index, record in enumerate(batch):
                        row = {k: record['item'][k] for k in ('image_id', 'dataset_id', 'group_id', 'image_sha256', 'split')}
                        row.update({k: binding[k] for k in ('schema_version', 'method_id', 'condition', 'synthetic', 'labels', 'checkpoint_sha256')})
                        row.update(status='error', predicted_label=None, probabilities=None, reason='invalid_model_output')
                        if valid_shape and torch.isfinite(scores[index]).all():
                            probabilities = scores[index].softmax(0).cpu().tolist()
                            # FP32 softmax can round distinct logits to a tie.
                            # Keep the raw-logit decision used by validation.
                            chosen = int(scores[index].argmax().item())
                            row.update(status='valid', predicted_label=LABELS[chosen], probabilities=probabilities)
                            row.pop('reason')
                        rows.append(row)
                        with output.open('a', encoding='utf-8') as stream:
                            stream.write(json.dumps(row, sort_keys=True, allow_nan=False) + '\n')
                            stream.flush()
                            os.fsync(stream.fileno())
            finally:
                torch.set_num_threads(old_threads)
        _validate_rows(rows, records, binding)
        _atomic(side, lambda f: f.write(_json_bytes(dict(binding, output_sha256=_sha(output)))))
        return dict(schema_version=1, method_id=METHOD_ID, condition=saved['condition'], synthetic=synthetic,
                    count=len(rows), output_sha256=_sha(output))
