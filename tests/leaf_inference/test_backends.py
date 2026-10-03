"""Pinned adapter contracts with generated records and tiny tensor-only models."""
import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys

import pytest

from experiments.leaf_inference.backends import create_backend


def test_dino_exact_constructor_and_unchanged_prediction(monkeypatch, tmp_path):
    from experiments import leaf_dino_core as original
    calls = []
    class Core:
        _identity = dict(checkpoint_sha256=original.CHECKPOINT_SHA256,
                         device='cpu', dtype='float32', preprocess_identity={'recipe': 'original'})
        def __init__(self, *args, **kwargs): calls.append((args, kwargs))
        def predict_bytes(self, data): calls.append(data); return {'exact': 'unchanged'}
    monkeypatch.setattr(original, 'PlainDinoCore', Core)
    adapter = create_backend('dino', tmp_path)
    assert calls == [((tmp_path/'outputs/leaf_refinement/assets/dinov2_vits14/admission.json',
                      tmp_path/'outputs/leaf_adaptation/followup_laptop_b_20260926/final-20260926-B'),
                     {'expected_checkpoint_sha256': original.CHECKPOINT_SHA256})]
    assert adapter.predict_bytes(b'generated') == {'exact': 'unchanged'}
    assert adapter.identity['checkpoint_sha256'] == original.CHECKPOINT_SHA256
    assert isinstance(adapter.core, Core)


@pytest.fixture
def compact_fixture(tmp_path, monkeypatch):
    import torch
    from experiments.leaf_interactive import incumbent as pins
    from experiments.leaf_reference import cross_source_train
    labels = ['early_blight', 'late_blight', 'leaf_mold']
    files = {
        'CHECKPOINT_SHA256': ('outputs/leaf_reference/deployment_20260924/model/selected.pt', b'generated checkpoint'),
        'CHECKPOINT_RECEIPT_SHA256': ('outputs/leaf_reference/deployment_20260924/model/receipt.json', b'{}'),
        'SOURCE_SHA256': ('outputs/leaf_reference/deployment_20260924/provenance/source.json',
                         json.dumps(dict(schema_version=1, synthetic=False, labels=labels)).encode())}
    for name, (relative, data) in files.items():
        path = tmp_path/relative; path.parent.mkdir(parents=True, exist_ok=True); path.write_bytes(data)
        monkeypatch.setattr(pins, name, hashlib.sha256(data).hexdigest())
    selection = dict(selected_arm='cross_source', primary_seed=20260926,
                     checkpoint_sha256=pins.CHECKPOINT_SHA256, source_manifest_sha256=pins.SOURCE_SHA256,
                     receipt_sha256=pins.ARCHIVE_RECEIPT_SHA256)
    selection_path = tmp_path/'outputs/research_notes/2026-09-24_deployment_selection.json'
    selection_path.parent.mkdir(parents=True); selection_path.write_text(json.dumps(selection))
    monkeypatch.setattr(pins, 'SELECTION_SHA256', hashlib.sha256(selection_path.read_bytes()).hexdigest())
    metadata = dict(method_id='leaf_cross_source_fit_v1', synthetic=False, arm='cross_source',
                    fold=None, labels=labels, checkpoint_sha256=pins.CHECKPOINT_SHA256,
                    source_manifest_sha256=pins.SOURCE_SHA256, config=dict(seed=20260926, image_size=224))
    class Model(torch.nn.Module):
        def __init__(self):
            super().__init__(); self.bias = torch.nn.Parameter(torch.tensor([.1, .2, .3])); self.seen = []
        def forward(self, views):
            self.seen.append(views.clone())
            logits = views.mean((1, 3, 4)) + self.bias
            return dict(preview_logits=logits, detail_logits=logits, fusion_probs=logits.softmax(-1))
    model = Model().eval(); loads = []
    def load(path, *, device):
        loads.append((path, device)); return model, metadata
    monkeypatch.setattr(cross_source_train, 'load_cross_source', load)
    return model, metadata, files, loads


def test_compact_reuses_original_ten_views_and_fusion(tmp_path, compact_fixture):
    from PIL import Image
    from experiments.leaf_reference.deployment_app import predict_image
    model, metadata, _, loads = compact_fixture
    adapter = create_backend('compact', tmp_path)
    stream = io.BytesIO(); image = Image.new('RGB', (53, 41), (10, 90, 180)); image.save(stream, 'PNG')
    result = adapter.predict_bytes(stream.getvalue())
    expected = predict_image(model, metadata, image)
    assert len(loads) == 1 and loads[0][1] == 'cpu'
    assert result == dict(labels=expected['labels'], probabilities=expected['scores'],
                          predicted_label=expected['predicted_label'])
    assert (model.seen[0] == model.seen[1]).all() and model.seen[0].shape == (1, 10, 3, 224, 224)
    assert adapter.identity['preprocess_identity']['view_count'] == 10
    assert 'views' not in result and adapter.model is model


@pytest.mark.parametrize('key', ['CHECKPOINT_SHA256', 'CHECKPOINT_RECEIPT_SHA256', 'SOURCE_SHA256', 'SELECTION_SHA256'])
def test_compact_pin_mismatch_before_loader(tmp_path, compact_fixture, key):
    _, _, files, loads = compact_fixture
    relative = files[key][0] if key in files else 'outputs/research_notes/2026-09-24_deployment_selection.json'
    with (tmp_path/relative).open('ab') as stream: stream.write(b'changed')
    with pytest.raises(ValueError): create_backend('compact', tmp_path)
    assert not loads


@pytest.mark.parametrize('bad', ['seed', 'labels', 'arm', 'synthetic', 'dtype', 'nonfinite'])
def test_compact_loaded_identity_and_cpu_fp32_refused(tmp_path, compact_fixture, bad):
    model, metadata, _, _ = compact_fixture
    if bad == 'seed': metadata['config']['seed'] = 20261026
    if bad == 'labels': metadata['labels'].reverse()
    if bad == 'arm': metadata['arm'] = 'other'
    if bad == 'synthetic': metadata['synthetic'] = True
    if bad == 'dtype': model.double()
    if bad == 'nonfinite': model.bias.data[0] = float('nan')
    with pytest.raises(ValueError): create_backend('compact', tmp_path)


def test_unknown_model_no_fallback(tmp_path):
    with pytest.raises(ValueError): create_backend('best', tmp_path)


def test_compact_direct_byte_boundary_rejects_tiny_image(tmp_path, compact_fixture):
    from PIL import Image
    model, _, _, _ = compact_fixture
    adapter = create_backend('compact', tmp_path)
    stream = io.BytesIO(); Image.new('RGB', (8, 8)).save(stream, 'PNG')
    with pytest.raises(ValueError): adapter.predict_bytes(stream.getvalue())
    assert not model.seen


def test_import_and_help_no_optional_imports_or_socket():
    script = '''
import builtins, socket
real = builtins.__import__
def guarded(name, *a, **kw):
    if name.split('.')[0] in ('torch', 'torchvision', 'transformers', 'requests', 'httpx'):
        raise AssertionError('heavy/network import '+name)
    return real(name, *a, **kw)
builtins.__import__ = guarded
socket.socket = lambda *a, **k: (_ for _ in ()).throw(AssertionError('socket'))
import experiments.leaf_inference.backends
import experiments.leaf_inference.workflow
from experiments.leaf_inference.__main__ import main
try: main(['--help'])
except SystemExit as error: assert error.code == 0
'''
    result = subprocess.run([sys.executable, '-B', '-c', script], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
