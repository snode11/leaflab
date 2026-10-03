"""Investigator model/geometry contracts using generated pixels and random weights."""
import hashlib
import importlib
import inspect
import itertools
import math
import subprocess
import sys

import numpy as np
import pytest
import torch
from PIL import Image, ImageOps


def module():
    return importlib.import_module('experiments.leaf_reference.investigator')


@pytest.fixture(autouse=True)
def cpu_threads():
    previous = torch.get_num_threads()
    torch.set_num_threads(2)
    yield
    torch.set_num_threads(previous)


def test_geometry_stable_exact_unordered_pairs():
    m = module()
    assert m.METHOD_ID == 'leaf_investigator_v1'
    expected = tuple((x, y, x + .5, y + .5) for y in (0., .25, .5) for x in (0., .25, .5))
    assert type(m.BOXES) is tuple and m.BOXES == expected
    assert m.PAIRS == tuple(itertools.combinations(range(9), 2))
    assert len(m.PAIRS) == 36 and len(set(m.PAIRS)) == 36


@pytest.mark.parametrize('region', range(9))
def test_regions_crop_original_oriented_pixels_before_resize(region):
    m = module()
    pixels = np.arange(17 * 13 * 3, dtype=np.uint8).reshape(13, 17, 3)
    image = Image.fromarray(pixels)
    image.getexif()[274] = 6
    original = image.tobytes()
    oriented = ImageOps.exif_transpose(image).convert('RGB')
    w, h = oriented.size; x0, y0, x1, y1 = m.BOXES[region]
    crop = oriented.crop((math.floor(x0*w), math.floor(y0*h), math.ceil(x1*w), math.ceil(y1*h)))
    expected = torch.from_numpy(np.asarray(crop.resize((64, 64), Image.Resampling.BILINEAR),
                                          dtype=np.float32).transpose(2, 0, 1).copy()) / 255
    actual = m.prepare_region(image, region, size=64)
    assert torch.equal(actual, expected)
    assert actual.is_contiguous() and actual.dtype == torch.float32
    assert image.tobytes() == original and image.getexif()[274] == 6


def test_canvas_default_unscaled_rgb_and_no_mutation():
    image = Image.new('RGB', (13, 7), color=(255, 128, 0))
    rgb = module().prepare_canvas(image)
    assert rgb.shape == (3, 224, 224) and rgb.dtype == torch.float32
    assert rgb[:, 0, 0].tolist() == pytest.approx([1, 128/255, 0])
    assert image.size == (13, 7)


@pytest.mark.parametrize('region', [True, -1, 9, 1.0, '1'])
def test_invalid_region_refused(region):
    with pytest.raises(ValueError): module().prepare_region(Image.new('RGB', (8, 8)), region)


def test_shared_encoder_shapes_normalization_and_window_tokens():
    m = module(); torch.manual_seed(5)
    model = m.build_investigator_model().eval()
    encoder_inputs = []; feature_maps = []
    hook = model.encoder.register_forward_pre_hook(lambda layer, args: encoder_inputs.append(args[0].detach()))
    projection_hook = model.projection.register_forward_hook(lambda layer, args, out: feature_maps.append(out.detach()))
    rgb = torch.rand(2, 3, 224, 224)
    preview = model.preview(rgb)
    assert set(preview) == {'state', 'logits', 'tokens'}
    assert preview['state'].shape == (2, 64)
    assert preview['logits'].shape == (2, 3)
    assert preview['tokens'].shape == (2, 9, 64)
    expected = (rgb - torch.tensor([.485, .456, .406])[None, :, None, None])
    expected /= torch.tensor([.229, .224, .225])[None, :, None, None]
    assert len(encoder_inputs) == 1 and torch.equal(encoder_inputs[0], expected)
    fmap = feature_maps[0]; h, w = fmap.shape[2:]
    for i, (x0, y0, x1, y1) in enumerate(m.BOXES):
        expected_token = fmap[:, :, math.floor(y0*h):math.ceil(y1*h),
                              math.floor(x0*w):math.ceil(x1*w)].mean((2, 3))
        assert torch.equal(preview['tokens'][:, i], expected_token)
    regions = model.encode_regions(rgb)
    assert regions.shape == (2, 64) and len(encoder_inputs) == 2
    assert torch.equal(regions, feature_maps[1].mean((2, 3)))
    hook.remove(); projection_hook.remove()
    assert sum(p.numel() for p in model.parameters()) < 5_000_000


def test_symmetric_update_all_three_classes_and_finite_gradients():
    torch.manual_seed(6)
    model = module().build_investigator_model().eval()
    preview = model.preview(torch.rand(2, 3, 64, 64))
    features = model.encode_regions(torch.rand(4, 3, 64, 64)).reshape(2, 2, 64)
    update = model.update(preview['state'], features)
    swapped = model.update(preview['state'], features.flip(1))
    assert set(update) == {'state', 'logits'}
    assert update['state'].shape == (2, 64) and update['logits'].shape == (2, 3)
    assert all(torch.equal(update[key], swapped[key]) for key in update)
    scores = model.score_actions(update['state'], preview['tokens'], update['logits'])
    assert scores.shape == (2, 36) and torch.isfinite(scores).all()
    loss = update['logits'].square().mean() + scores.square().mean() + preview['logits'].square().mean()
    loss.backward()
    assert all(p.grad is not None and torch.isfinite(p.grad).all() for p in model.parameters())
    assert model.encoder[0][0].weight.grad.abs().sum() > 0


def test_action_scoring_no_encoding_no_labels_no_batch_or_rng_dependency(monkeypatch):
    torch.manual_seed(10)
    model = module().build_investigator_model().eval()
    preview = model.preview(torch.rand(2, 3, 64, 64))
    def forbidden(*args, **kwargs): pytest.fail('action scoring acquired unseen high-detail evidence')
    monkeypatch.setattr(model.encoder, 'forward', forbidden)
    monkeypatch.setattr(model, 'encode_regions', forbidden)
    monkeypatch.setattr(module(), 'prepare_region', forbidden)
    assert tuple(inspect.signature(model.score_actions).parameters) == ('state', 'tokens', 'logits')
    args = {key: preview[key] for key in ('state', 'tokens', 'logits')}
    before = torch.get_rng_state().clone()
    scores = model.score_actions(**args)
    assert torch.equal(scores, model.score_actions(**args)) and torch.equal(before, torch.get_rng_state())
    alone = model.score_actions(**{k:v[1:] for k,v in args.items()})
    assert torch.allclose(scores[1:], alone, atol=1e-7, rtol=1e-6)
    with pytest.raises(TypeError): model.score_actions(**args, labels=torch.tensor([0, 2]))


def test_action_head_uses_all_alternatives_and_is_only_selector_parameter_owner():
    torch.manual_seed(15)
    model = module().build_investigator_model().eval()
    state = torch.randn(2, 64, requires_grad=True)
    tokens = torch.randn(2, 9, 64, requires_grad=True)
    logits = torch.randn(2, 3, requires_grad=True)
    scores = model.score_actions(state, tokens, logits)
    scores.square().sum().backward()
    assert (logits.grad.abs().sum(0) > 0).all()
    assert state.grad.abs().sum() > 0 and tokens.grad.abs().sum() > 0
    assert all((p.grad is not None) == name.startswith('action_head.')
               for name, p in model.named_parameters())
    assert torch.allclose(scores, model.score_actions(state, tokens, logits + 100), atol=1e-6)


def test_action_head_can_learn_beneficial_vs_harmful_pair_ranking():
    torch.manual_seed(2)
    model = module().build_investigator_model().eval()
    for p in model.parameters(): p.requires_grad_(False)
    for p in model.action_head.parameters(): p.requires_grad_(True)
    state = torch.zeros(1, 64); tokens = torch.zeros(1, 9, 64); logits = torch.zeros(1, 3)
    tokens[0, :, 0] = torch.arange(9) / 8
    targets = torch.tensor([[(i+j)/16 - .25 for i,j in module().PAIRS]])
    optimizer = torch.optim.Adam(model.action_head.parameters(), lr=.02)
    initial = (model.score_actions(state, tokens, logits) - targets).square().mean().item()
    for _ in range(60):
        optimizer.zero_grad(set_to_none=True)
        loss = (model.score_actions(state, tokens, logits) - targets).square().mean()
        loss.backward(); optimizer.step()
    scores = model.score_actions(state, tokens, logits)
    assert (scores-targets).square().mean().item() < initial * .05
    assert scores.argmax(1).item() == targets.argmax(1).item()
    assert scores[0, 0] < 0 < scores[0, -1]


@pytest.mark.parametrize('operation', ['preview', 'encode_regions', 'update', 'score_actions'])
@pytest.mark.parametrize('fault', ['shape', 'nonfinite'])
def test_numeric_boundaries(operation, fault):
    model = module().build_investigator_model().eval()
    rgb = torch.rand(2, 3, 64, 64)
    state = torch.zeros(2, 64); features = torch.zeros(2, 2, 64)
    tokens = torch.zeros(2, 9, 64); logits = torch.zeros(2, 3)
    if operation in ('preview', 'encode_regions'):
        if fault == 'shape': rgb = rgb[:, :2]
        else: rgb[0, 0, 0, 0] = float('nan')
        args = (rgb,)
    elif operation == 'update':
        if fault == 'shape': features = features[:, :1]
        else: features[0, 0, 0] = float('inf')
        args = (state, features)
    else:
        if fault == 'shape': tokens = tokens[:, :8]
        else: logits[0, 0] = float('nan')
        args = (state, tokens, logits)
    with pytest.raises(ValueError): getattr(model, operation)(*args)


def test_initializer_pin_before_load_and_no_automatic_download(tmp_path, monkeypatch):
    m = module(); path = tmp_path/'bad.pth'; path.write_bytes(b'not a checkpoint')
    monkeypatch.setattr(torch, 'load', lambda *a, **k: pytest.fail('unverified load'))
    with pytest.raises(ValueError): m.build_investigator_model(encoder_weights=path)
    monkeypatch.setattr(torch.hub, 'load_state_dict_from_url', lambda *a, **k: pytest.fail('download'))
    model = m.build_investigator_model().eval()
    assert torch.isfinite(model.preview(torch.zeros(1, 3, 64, 64))['logits']).all()


def test_verified_generated_initializer_and_state_roundtrip(tmp_path, monkeypatch):
    from torchvision.models import mobilenet_v3_small
    m = module(); state = mobilenet_v3_small(weights=None).state_dict()
    path = tmp_path/'generated.pth'; torch.save(state, path)
    monkeypatch.setattr(m, 'ENCODER_SHA256', hashlib.sha256(path.read_bytes()).hexdigest())
    model = m.build_investigator_model(encoder_weights=path).eval()
    assert torch.equal(model.encoder[0][0].weight, state['features.0.0.weight'])
    clone = m.build_investigator_model().eval(); clone.load_state_dict(model.state_dict(), strict=True)
    image = torch.rand(2, 3, 64, 64)
    assert all(torch.equal(v, clone.preview(image)[k]) for k,v in model.preview(image).items())
    alias = tmp_path/'alias.pth'; alias.symlink_to(path)
    with pytest.raises(ValueError): m.build_investigator_model(encoder_weights=alias)


def test_module_geometry_import_has_no_ml_side_effects():
    code = ('import sys; from experiments.leaf_reference.investigator import BOXES,PAIRS; '
            'assert len(BOXES)==9 and len(PAIRS)==36; '
            'assert not any(k in sys.modules for k in ("torch","torchvision","transformers"))')
    module()
    subprocess.run([sys.executable, '-B', '-c', code], check=True)


@pytest.mark.parametrize('operation', ['preview', 'update', 'score_actions'])
def test_nonfinite_completed_head_output_refuses(operation):
    model = module().build_investigator_model().eval()
    head = model.action_head if operation == 'score_actions' else model.classifier
    hook = head.register_forward_hook(lambda layer, args, out: torch.full_like(out, float('nan')))
    try:
        with pytest.raises(ValueError):
            if operation == 'preview': model.preview(torch.zeros(1, 3, 64, 64))
            elif operation == 'update': model.update(torch.zeros(1, 64), torch.zeros(1, 2, 64))
            else: model.score_actions(torch.zeros(1, 64), torch.zeros(1, 9, 64), torch.zeros(1, 3))
    finally:
        hook.remove()


@pytest.mark.parametrize('fault', ['range', 'integer', 'empty', 'small'])
def test_additional_rgb_contract(fault):
    model = module().build_investigator_model().eval()
    rgb = torch.zeros(1, 3, 64, 64)
    if fault == 'range': rgb[0, 0, 0, 0] = 1.01
    elif fault == 'integer': rgb = rgb.to(torch.uint8)
    elif fault == 'empty': rgb = rgb[:0]
    else: rgb = rgb[:, :, :32, :32]
    with pytest.raises(ValueError): model.encode_regions(rgb)


def test_bad_preparation_size_and_image():
    m = module()
    for size in (True, 32, 513):
        with pytest.raises(ValueError): m.prepare_canvas(Image.new('RGB', (8, 8)), size=size)
    with pytest.raises(ValueError): m.prepare_region(None, 0)
