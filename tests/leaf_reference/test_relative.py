"""Task 1: generated pixels/random weights only; no downloaded initializer."""
import hashlib
import importlib
import json
import random
import subprocess
import sys

import numpy as np
import pytest
import torch
from PIL import Image


def module():
    return importlib.import_module('experiments.leaf_reference.relative')


@pytest.fixture(autouse=True)
def cpu_threads():
    previous = torch.get_num_threads()
    torch.set_num_threads(2)
    yield
    torch.set_num_threads(previous)


@pytest.mark.parametrize('condition', ['attention', 'uniform', 'shuffled', 'learned'])
def test_actual_network_forward_backward_determinism_and_cap(condition, monkeypatch):
    monkeypatch.setattr(torch.hub, 'load_state_dict_from_url', lambda *a, **k: pytest.fail('download'))
    torch.manual_seed(3)
    model = module().build_relative_model(condition).eval()
    image = torch.rand(2, 3, 64, 64)
    before = torch.get_rng_state().clone()
    logits = model(image)
    assert logits.shape == (2, 3) and torch.isfinite(logits).all()
    assert torch.equal(logits, model(image))
    assert torch.equal(before, torch.get_rng_state())
    assert sum(p.numel() for p in model.parameters()) <= 5_000_000
    loss = torch.nn.functional.cross_entropy(logits, torch.tensor([0, 2]))
    loss.backward()
    assert all(p.grad is not None and torch.isfinite(p.grad).all()
               for p in model.parameters() if p.requires_grad)
    assert model.projection.weight.grad.abs().sum() > 0


def test_contract_and_one_encoder_call_with_internal_normalization():
    m = module()
    assert m.CONDITIONS == ('attention', 'uniform', 'shuffled', 'learned')
    assert m.METHOD_ID == 'relative_leaf_evidence_v1'
    model = m.build_relative_model('learned').eval()
    seen = []
    handle = model.encoder.register_forward_pre_hook(lambda layer, args: seen.append(args[0].detach().clone()))
    image = torch.rand(2, 3, 64, 64)
    model(image)
    handle.remove()
    expected = (image - torch.tensor([.485, .456, .406])[None, :, None, None])
    expected /= torch.tensor([.229, .224, .225])[None, :, None, None]
    assert len(seen) == 1 and torch.equal(seen[0], expected)


def test_uniform_corner_edge_center_and_no_self_or_padding():
    m = module(); layer = m._reference_layer('uniform', channels=1)
    grid = torch.arange(9, dtype=torch.float32).reshape(1, 1, 3, 3)
    context, weights = layer(grid)
    table = m._neighbor_table(3, 3, shuffled=False)
    assert set(x for x in table[0] if x >= 0) == {1, 3, 4}
    assert [sum(j >= 0 for j in row) for row in table] == [3, 5, 3, 5, 8, 5, 3, 5, 3]
    assert all(i not in row for i, row in enumerate(table))
    for i, row in enumerate(table):
        expected = grid.flatten()[[j for j in row if j >= 0]].mean()
        assert context.flatten()[i] == pytest.approx(expected.item())
        assert weights[0, i, [j < 0 for j in row]].eq(0).all()
    assert context.flatten()[0].item() == pytest.approx(8 / 3)
    assert torch.allclose(weights.sum(-1), torch.ones(1, 9))


@pytest.mark.parametrize('condition', ['uniform', 'learned', 'shuffled'])
def test_constant_features_zero_residual_and_normalized_valid_weights(condition):
    m = module(); layer = m._reference_layer(condition, channels=4)
    features = torch.full((2, 4, 3, 4), 2.5)
    context, weights = layer(features)
    assert torch.allclose(context, features, atol=1e-6)
    assert torch.allclose(weights.sum(-1), torch.ones(2, 12))
    assert torch.isfinite(weights).all() and (weights >= 0).all()


def test_learned_reference_has_trainable_nonuniform_weights_and_gradients():
    torch.manual_seed(23)
    layer = module()._reference_layer('learned', channels=4)
    features = torch.randn(2, 4, 4, 4, requires_grad=True)
    context, weights = layer(features)
    assert weights[0, 5].std() > 0
    context.square().mean().backward()
    assert features.grad is not None and torch.isfinite(features.grad).all()
    assert all(p.grad is not None and p.grad.abs().sum() > 0 for p in layer.parameters())


def test_shuffled_is_real_topology_change_not_neighbor_slot_reordering():
    m = module()
    regular = m._neighbor_table(4, 4, shuffled=False)
    shuffled = m._neighbor_table(4, 4, shuffled=True)
    assert any(set(a) != set(b) for a, b in zip(regular, shuffled))
    assert all(i not in row for i, row in enumerate(shuffled))
    assert sorted(sum(x >= 0 for x in row) for row in regular) == sorted(
        sum(x >= 0 for x in row) for row in shuffled)
    learned = m._reference_layer('learned', channels=1)
    control = m._reference_layer('shuffled', channels=1)
    for p in learned.parameters(): torch.nn.init.zeros_(p)
    control.load_state_dict(learned.state_dict())
    grid = torch.arange(16, dtype=torch.float32).reshape(1, 1, 4, 4)
    expected = control(grid)[0]
    assert not torch.allclose(learned(grid)[0], expected)
    torch.manual_seed(999); random.seed(9)
    assert torch.equal(expected, control(grid)[0])
    unrelated = torch.randn_like(grid)
    assert torch.equal(expected, control(torch.cat([unrelated, grid]))[0][1:])
    assert m._neighbor_table(4, 4, shuffled=True) == shuffled


def test_invalid_single_cell_reference_refuses():
    with pytest.raises(ValueError):
        module()._reference_layer('uniform', channels=2)(torch.zeros(1, 2, 1, 1))


@pytest.mark.parametrize('fault', ['channels', 'rank', 'integer', 'nan', 'range', 'small', 'empty'])
def test_rgb_boundary_refuses(fault):
    model = module().build_relative_model('attention').eval()
    image = torch.rand(2, 3, 64, 64)
    if fault == 'channels': image = image[:, :2]
    if fault == 'rank': image = image[0]
    if fault == 'integer': image = (image * 255).to(torch.uint8)
    if fault == 'nan': image[0, 0, 0, 0] = float('nan')
    if fault == 'range': image[0, 0, 0, 0] = 1.01
    if fault == 'small': image = image[:, :, :32, :32]
    if fault == 'empty': image = image[:0]
    with pytest.raises(ValueError): model(image)


def test_prepare_image_rgb_unscaled_and_deterministic_flip_only():
    m = module()
    raw = np.zeros((64, 64, 3), dtype=np.uint8)
    raw[:, :32, 0] = 255; raw[:, 32:, 1] = 128
    image = Image.fromarray(raw)
    args = dict(size=64, seed=20260923, image_id='generated', epoch=2)
    base = m.prepare_image(image, **args, training=False)
    assert isinstance(base, torch.Tensor) and base.dtype == torch.float32
    assert base.shape == (3, 64, 64) and base.is_contiguous()
    assert base[0, 0, 0] == 1 and base[1, 0, 63] == pytest.approx(128 / 255)
    outputs = [m.prepare_image(image, **dict(args, epoch=e), training=True) for e in range(20)]
    assert any(torch.equal(x, base) for x in outputs)
    assert any(torch.equal(x, base.flip(-1)) for x in outputs)
    assert all(torch.equal(x, base) or torch.equal(x, base.flip(-1)) for x in outputs)
    rng = torch.get_rng_state().clone(); py_rng = random.getstate()
    assert torch.equal(outputs[2], m.prepare_image(image, **args, training=True))
    assert torch.equal(rng, torch.get_rng_state()) and py_rng == random.getstate()
    assert np.array_equal(np.asarray(image), raw)


def test_initializer_wrong_pin_rejected_before_torch_load(tmp_path, monkeypatch):
    path = tmp_path/'bad.pth'; path.write_bytes(b'not a checkpoint')
    monkeypatch.setattr(torch, 'load', lambda *a, **k: pytest.fail('unverified load'))
    with pytest.raises(ValueError, match='initializer'):
        module().build_relative_model('learned', encoder_weights=path)


def test_initializer_exact_synthetic_receipt_and_strict_load(tmp_path, monkeypatch):
    from torchvision.models import mobilenet_v3_small
    m = module(); torch.manual_seed(1)
    state = mobilenet_v3_small(weights=None).state_dict()
    path = tmp_path/'generated.pth'; torch.save(state, path)
    monkeypatch.setattr(m, 'ENCODER_SHA256', hashlib.sha256(path.read_bytes()).hexdigest())
    model = m.build_relative_model('uniform', encoder_weights=path)
    assert torch.equal(model.encoder.state_dict()['0.0.weight'], state['features.0.0.weight'])
    alias = tmp_path/'alias.pth'; alias.symlink_to(path)
    with pytest.raises(ValueError): m.build_relative_model('uniform', encoder_weights=alias)


def test_unknown_condition_and_lazy_import():
    with pytest.raises(ValueError): module().build_relative_model('blindfold')
    code = ('import sys; import experiments.leaf_reference.relative; '
            'assert not any(k in sys.modules for k in ("torch", "torchvision", "transformers"))')
    subprocess.run([sys.executable, '-B', '-c', code], check=True)


def test_shared_initialization_and_state_dict_roundtrip():
    m = module(); models = {}
    for condition in m.CONDITIONS:
        torch.manual_seed(20260923)
        models[condition] = m.build_relative_model(condition).eval()
    baseline = models['attention'].state_dict()
    for model in models.values():
        state = model.state_dict()
        assert all(torch.equal(value, state[name]) for name, value in baseline.items())
    learned = models['learned'].state_dict()
    assert all(torch.equal(v, models['shuffled'].state_dict()[k]) for k, v in learned.items())
    clone = m.build_relative_model('learned').eval()
    clone.load_state_dict(learned, strict=True)
    image = torch.rand(2, 3, 64, 64)
    assert torch.equal(clone(image), models['learned'](image))


def test_actual_448_geometry_and_shuffled_nonlocal_edges():
    m = module(); model = m.build_relative_model('shuffled').eval(); seen = []
    hook = model.projection.register_forward_hook(lambda layer, args, value: seen.append(value.shape))
    with torch.inference_mode():
        logits = model(torch.rand(1, 3, 448, 448))
    hook.remove()
    assert seen == [torch.Size([1, 64, 14, 14])]
    assert logits.shape == (1, 3) and torch.isfinite(logits).all()
    ordinary = m._neighbor_table(14, 14, shuffled=False)
    shuffled = m._neighbor_table(14, 14, shuffled=True)
    assert any(any(j >= 0 and j not in ordinary[i] for j in row)
               for i, row in enumerate(shuffled))


@pytest.mark.parametrize('bad', [dict(size=32), dict(training=1), dict(seed=True),
                               dict(epoch=-1), dict(image_id='')])
def test_preparation_invalid_settings(bad):
    args = dict(size=64, seed=1, image_id='generated', epoch=0, training=False)
    args.update(bad)
    with pytest.raises(ValueError): module().prepare_image(Image.new('RGB', (4, 4)), **args)


def test_completed_nonfinite_logits_reach_caller_boundary():
    model = module().build_relative_model('learned').eval()
    completed = []
    def inject_nan(layer, inputs, output):
        altered = output.clone()
        altered[0, 1] = float('nan')
        completed.append(altered)
        return altered
    hook = model.classifier.register_forward_hook(inject_nan)
    try:
        with torch.inference_mode():
            logits = model(torch.rand(2, 3, 64, 64))
    finally:
        hook.remove()
    assert logits is completed[0] and logits.shape == (2, 3)
    assert torch.isnan(logits[0, 1]) and torch.isfinite(logits[1]).all()
