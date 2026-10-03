"""Bounded user images -> fresh JSONL export; not a scientific evaluation."""
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import stat

LABELS = ['early_blight', 'late_blight', 'leaf_mold']
SUFFIXES = {'.jpg', '.jpeg', '.png', '.webp'}
MAX_BYTES = 8 * 2**20


def _read_image(path):
    """No-follow bounded regular-file read; reject mutations during the read."""
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as stream:
        before = os.fstat(stream.fileno())
        if not stat.S_ISREG(before.st_mode) or not 0 < before.st_size <= MAX_BYTES:
            raise ValueError('regular image of 1 byte through 8 MiB required')
        data = stream.read(MAX_BYTES + 1)
        after = os.fstat(stream.fileno())
        if (len(data) != before.st_size or len(data) > MAX_BYTES
                or (before.st_size, before.st_mtime_ns, before.st_ctime_ns)
                != (after.st_size, after.st_mtime_ns, after.st_ctime_ns)):
            raise ValueError('image changed or exceeded the bounded read')
        return data


def _selection(input_path, output_path):
    if input_path.is_symlink():
        raise ValueError('explicit input symlink is not allowed')
    if output_path.exists() or output_path.is_symlink():
        raise ValueError('fresh output directory required; preserve prior runs')
    if input_path.is_dir():
        if output_path.resolve().is_relative_to(input_path.resolve()):
            raise ValueError('output must be outside the input directory tree')
        entries = sorted(input_path.iterdir(), key=lambda path: path.name)
        selected = [p for p in entries if not p.is_symlink() and p.is_file()
                    and p.suffix.lower() in SUFFIXES]
        if not selected:
            raise ValueError('input directory contains no supported regular images')
        return selected, len(entries)-len(selected), True
    if not input_path.is_file() or input_path.suffix.lower() not in SUFFIXES:
        raise ValueError('existing JPEG/PNG/WebP image or directory required')
    return [input_path], 0, False


def _prediction(result):
    scores = result.get('probabilities')
    if (result.get('labels') != LABELS or type(scores) is not list or len(scores) != 3
            or any(type(p) not in (float, int) or not math.isfinite(p) or not 0 <= p <= 1 for p in scores)
            or abs(sum(scores)-1) > 1e-5
            or result.get('predicted_label') != LABELS[max(range(3), key=scores.__getitem__)]):
        raise ValueError('finite normalized scores in the exact label order required')
    return dict(labels=list(LABELS), probabilities=scores, predicted_label=result['predicted_label'])


def _json(value):
    return json.dumps(value, sort_keys=True, allow_nan=False, ensure_ascii=True) + '\n'


def run_prediction(model, input_path, output_path, *, root, backend_factory=None):
    """Load once, export sequentially, summary last. Exceptions never mark completion."""
    if model not in ('dino', 'compact'):
        raise ValueError('explicit dino or compact model required')
    input_path = Path(os.path.abspath(input_path))
    output_path = Path(os.path.abspath(output_path))
    selected, skipped, batch = _selection(input_path, output_path)
    from .backends import decode_input
    # Explicit malformed files are configuration errors, before loading a model.
    single_data = None
    if not batch:
        single_data = _read_image(selected[0])
        decode_input(model, single_data)
    if backend_factory is None:
        from .backends import create_backend
        backend_factory = create_backend
    import torch
    previous_threads = torch.get_num_threads()
    try:
        torch.set_num_threads(2)
        backend = backend_factory(model, Path(root))
        output_path.mkdir(parents=True, exist_ok=False)
        success = errors = 0
        with (output_path/'predictions.jsonl').open('x', encoding='utf-8') as stream:
            for path in selected:
                row = dict(schema_version=1, input_path=path.name, sha256=None)
                try:
                    data = single_data if single_data is not None else _read_image(path)
                    row['sha256'] = hashlib.sha256(data).hexdigest()
                    decode_input(model, data)
                except (ValueError, OSError):
                    row.update(status='error', error=dict(category='invalid_image',
                               message='Unreadable, changed, malformed or oversized JPEG/PNG/WebP image.'))
                    errors += 1
                else:
                    # Model exceptions abort; they are not disguised as image errors.
                    row.update(status='success', **_prediction(backend.predict_bytes(data)))
                    success += 1
                stream.write(_json(row)); stream.flush()
            os.fsync(stream.fileno())
        summary = dict(schema_version=1, complete=True, model=model, selected=len(selected),
                       success=success, error=errors, skipped=skipped, labels=list(LABELS),
                       identity=backend.identity,
                       runtime=dict(python=platform.python_version(), torch=torch.__version__,
                                    device='cpu', dtype='float32', threads=2),
                       scope='uncalibrated_closed_set_user_inference')
        # Only a completely written summary becomes the completion marker.
        temporary = output_path/'.summary.partial'
        with temporary.open('x', encoding='utf-8') as stream:
            stream.write(_json(summary)); stream.flush(); os.fsync(stream.fileno())
        os.link(temporary, output_path/'summary.json')
        temporary.unlink()
        return summary
    finally:
        torch.set_num_threads(previous_threads)
