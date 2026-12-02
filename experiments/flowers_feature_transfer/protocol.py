"""Frozen preparation; byte authentication is not native numerical admission."""
from collections import Counter
import hashlib
import importlib
from pathlib import Path
import stat
from types import SimpleNamespace

TASK = 'leaflab_flowers_feature_transfer_v1'
SEEDS = (17, 29, 43)
CONDITIONS = ('B', 'C', 'F', 'F_shuffle')
DIAGNOSTICS = tuple((e, b) for e in (1, 5, 10, 20) for b in range(1, 6))
SOURCE_PINS = {
 'experiments/__init__.py': 'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855',
 'experiments/flowers102/__init__.py': '353c2db738deddab38c1b24be05169a913ec8b7bf7cbcf50a59d8c0dbf5930be',
 'experiments/flowers102/model.py': 'd588159d1336d098ec6e0c39fc58575937cb7c5a82a7e9b6e010ca22607dcad1',
 'experiments/flowers102/run.py': '60fc63e84920028bacf797e4751dfef9e81d06a7748015fe64dfb6ae789754a5',
 'experiments/flowers102_distill/__init__.py': '6dd3115d524776dfff008347bc1e4974c9573625b2ac362859b3754904ee2db9',
 'experiments/flowers102_distill/core.py': 'feb52fd5c95ed28014728fafbbd74c199d7f64af7c119e0a1cef282d8d7e3848',
 'experiments/flowers102_view_transfer/__init__.py': '7f4de242f6fd7a8422ca256ef0d87cb589962371019c633d84ef139f770cac84',
 'experiments/flowers102_view_transfer/core.py': '0d1905793f0524c9fc44f55e5a9ca7f7da2d9d9fb6aad1540a97bbf7da6674fe',
}


def sha(path):
    digest = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def authenticate_source(root):
    root = Path(root).resolve(strict=True)
    for relative, expected in SOURCE_PINS.items():
        path = root / relative
        if path.is_symlink() or not stat.S_ISREG(path.stat().st_mode) or sha(path) != expected:
            raise ValueError('original source identity mismatch: ' + relative)
    return dict(source_root=str(root), source_files=dict(SOURCE_PINS),
                arrays_read=False, native_verified=False)


def load_original_source(root):
    """Fresh native interpreter: old `experiments` namespace, new top-level package.

    This avoids copying or rewriting the authenticated G/V/R/model definitions.
    See README for the deliberate PYTHONPATH ordering; fail rather than importing
    a same-named module from the newer repository or bridge.
    """
    root = Path(authenticate_source(root)['source_root'])
    package = importlib.import_module('experiments')
    if not getattr(package, '__file__', None) or Path(package.__file__).resolve() != root / 'experiments/__init__.py':
        raise ValueError('use a fresh interpreter with original source first on PYTHONPATH')
    names = dict(base='experiments.flowers102.run', model='experiments.flowers102.model',
                 global_loss='experiments.flowers102_distill.core',
                 transfer='experiments.flowers102_view_transfer.core')
    modules = {key: importlib.import_module(name) for key, name in names.items()}
    for module in modules.values():
        relative = module.__name__.replace('.', '/') + '.py'
        if Path(module.__file__).resolve() != root / relative or sha(module.__file__) != SOURCE_PINS[relative]:
            raise ValueError('loaded source does not match authenticated original')
    return SimpleNamespace(**modules)


def fit_queue():
    return [(seed, condition) for seed in SEEDS for condition in CONDITIONS]


def feature_coefficient(epoch):
    if type(epoch) is not int or not 1 <= epoch <= 20:
        raise ValueError('epoch 1..20 required')
    return .25 * min(1., epoch / 5.)


def feature_permutation(rows, epoch):
    feature_coefficient(epoch)
    if (not rows or any(r.get('split') != 'train' or type(r.get('label')) is not int
                       or not 0 <= r['label'] < 102 or type(r.get('image_id')) is not int
                       or not 1 <= r['image_id'] <= 8189 for r in rows)
            or len({r['image_id'] for r in rows}) != len(rows)):
        raise ValueError('unique train-only IDs/classes required')
    result = {}
    for label in sorted({r['label'] for r in rows}):
        ids = [r['image_id'] for r in rows if r['label'] == label]
        if len(ids) < 2:
            raise ValueError('class needs at least two images for a derangement')
        order = sorted(ids, key=lambda i: (hashlib.sha256(
            f'flowers-feature-repair-v1|{label}|{epoch}|{i}'.encode()).hexdigest(), i))
        result.update({i: order[(j + 1) % len(order)] for j, i in enumerate(order)})
    return result


def preparation_plan():
    return dict(task_id=TASK, conditions=list(CONDITIONS), seeds=list(SEEDS), fits=12,
                epochs=20, batch_size=12, updates_per_fit=1700, total_updates=20400,
                training_photographs=1020, validation_photographs=1020, test_access=False,
                source_files=dict(SOURCE_PINS), feature_weight=.25, relative_weight_F=0,
                feature_normalization_epsilon=1e-6, projector='bias_free_shared_576_to_768',
                diagnostic_batches=[list(pair) for pair in DIAGNOSTICS],
                native_verified=False, training_authorized=False,
                working_output_cap_bytes=5_000_000_000, gpu_hours_cap=3, paid_setup_hours_cap=1)
