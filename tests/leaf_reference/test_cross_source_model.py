"""Generated tensors only: architecture controls and exact contrastive masks."""
import importlib
import io
import math
import subprocess
import sys

import pytest
import torch
from torch.nn import functional as F


def module():
    return importlib.import_module('experiments.leaf_reference.cross_source_model')


@pytest.fixture(autouse=True)
def bounded_threads():
    previous = torch.get_num_threads()
    torch.set_num_threads(2)
    try:
        yield
    finally:
        torch.set_num_threads(previous)


def batch():
    generator = torch.Generator().manual_seed(42)
    embedding = F.normalize(torch.randn(12, 128, generator=generator), dim=1).requires_grad_()
    labels = torch.tensor([0, 0, 1, 1, 2, 2]*2)
    sources = torch.tensor([0]*6+[1]*6)
    groups = [f'g{i}' for i in range(12)]
    return embedding, labels, sources, groups


def independent_loss(z, labels, sources, groups, mode, temperature):
    # Scalar loops intentionally independent of the vectorized production masks.
    values = []
    for i in range(len(groups)):
        positive, candidate = [], []
        for j in range(len(groups)):
            if i == j or groups[i] == groups[j]:
                continue
            same_class = labels[i] == labels[j]
            same_source = sources[i] == sources[j]
            is_positive = same_class and (mode == 'supcon' or not same_source)
            is_negative = not same_class and (mode == 'supcon' or same_source)
            if is_positive:
                positive.append(j)
            if is_positive or is_negative:
                candidate.append(j)
        assert positive and len(candidate) > len(positive)
        normalizer = torch.logsumexp(torch.stack([(z[i]*z[j]).sum()/temperature for j in candidate]), 0)
        values.append(torch.stack([normalizer-(z[i]*z[j]).sum()/temperature for j in positive]).mean())
    return torch.stack(values).mean()


@pytest.mark.parametrize('mode', ['supcon', 'cross_source'])
def test_exact_pair_objective_and_gradients(mode):
    z, labels, sources, groups = batch()
    actual = module().contrastive_loss(z, labels, sources, groups, mode=mode)
    expected = independent_loss(z, labels, sources, groups, mode, .1)
    assert torch.allclose(actual, expected, atol=1e-6)
    actual.backward()
    assert torch.isfinite(z.grad).all() and (z.grad.abs().sum(1)>0).all()


@pytest.mark.parametrize('mode', ['supcon', 'cross_source'])
def test_same_group_excluded_even_for_rival_labels(mode):
    z, labels, sources, groups = batch()
    groups[2] = groups[0]  # excludes every same-group pair, not merely diagonal
    loss = module().contrastive_loss(z, labels, sources, groups, mode=mode)
    assert torch.allclose(loss, independent_loss(z, labels, sources, groups, mode, .1), atol=1e-6)
    assert not torch.allclose(loss, module().contrastive_loss(z, labels, sources,
                             [f'new{i}' for i in range(12)], mode=mode))


@pytest.mark.parametrize('mode,denominator_count,positive_count', [('supcon', 11, 3), ('cross_source', 6, 2)])
def test_identical_embeddings_hand_computed_uniform_candidates(mode, denominator_count, positive_count):
    _, labels, sources, groups = batch()
    z = F.normalize(torch.ones(12, 128), dim=1).requires_grad_()
    loss = module().contrastive_loss(z, labels, sources, groups, mode=mode)
    # Mean of positive log-probabilities, not log of summed positive mass.
    assert float(loss.detach()) == pytest.approx(math.log(denominator_count), abs=1e-6)
    assert not math.isclose(float(loss.detach()), math.log(denominator_count/positive_count))


@pytest.mark.parametrize('fault', ['no_positive', 'no_negative', 'same_group', 'same_source',
                                  'nan', 'label_dtype', 'source_shape', 'groups', 'temperature', 'mode'])
def test_invalid_pair_support_and_inputs_refuse(fault):
    z, labels, sources, groups = batch()
    mode, temperature = 'cross_source', .1
    if fault == 'no_positive':
        labels = torch.tensor([0]*6+[1]*6)
    if fault == 'no_negative':
        labels = torch.zeros(12, dtype=torch.int64)
    if fault == 'same_group':
        groups = ['all']*12
    if fault == 'same_source':
        sources = torch.zeros_like(sources)
    if fault == 'nan':
        z = z.detach(); z[0, 0] = float('nan')
    if fault == 'label_dtype':
        labels = labels.float()
    if fault == 'source_shape':
        sources = sources[:, None]
    if fault == 'groups':
        groups[0] = ''
    if fault == 'temperature':
        temperature = 0
    if fault == 'mode':
        mode = 'other'
    with pytest.raises(ValueError):
        module().contrastive_loss(z, labels, sources, groups, mode=mode, temperature=temperature)


def test_all_arms_identical_initial_state_and_predictions_without_rng_change():
    m = module()
    views = torch.randn(2, 10, 3, 64, 64)
    before_rng = torch.random.get_rng_state().clone()
    previous_state = previous_output = None
    for arm in ('frozen', 'finetune', 'supcon', 'cross_source'):
        model = m.build_cross_source_model(None, arm=arm, synthetic=True).eval()
        assert torch.equal(before_rng, torch.random.get_rng_state())
        with torch.no_grad():
            out = model(views)
        assert set(out) == {'preview_logits', 'detail_logits', 'fusion_probs', 'embedding'}
        assert out['embedding'].shape == (2, 128)
        assert torch.allclose(out['embedding'].norm(dim=1), torch.ones(2), atol=1e-5)
        assert torch.equal(out['fusion_probs'],
                           (out['preview_logits'].softmax(-1)+out['detail_logits'].softmax(-1))*.5)
        assert not any('gate' in name for name in model.state_dict())
        if previous_state is not None:
            assert all(torch.equal(value, previous_state[key]) for key, value in model.state_dict().items())
            assert all(torch.equal(value, previous_output[key]) for key, value in out.items())
        previous_state, previous_output = model.state_dict(), out


def test_projection_uses_mean_class_attention_weighted_original_crop_features():
    model = module().build_cross_source_model(None, arm='cross_source', synthetic=True).eval()
    views = torch.randn(2, 10, 3, 64, 64)
    captured = []
    handle = model.projection.register_forward_pre_hook(lambda _, args: captured.append(args[0]))
    with torch.no_grad():
        out = model(views)
        features = model.encoder(views.flatten(0, 1)).reshape(2, 10, 576)
        detail_features = model.detail_features(features[:, 1:])
        attention = model.detail_attention(detail_features).softmax(dim=1)
        weighted = (features[:, 1:]*attention.mean(-1, keepdim=True)).sum(1)
        expected = torch.cat((features[:, 0], weighted), 1)
    handle.remove()
    assert torch.equal(captured[0], expected)
    assert torch.equal(out['embedding'], F.normalize(model.projection(expected), dim=1))


@pytest.mark.parametrize('arm', ['frozen', 'finetune', 'supcon', 'cross_source'])
def test_freeze_bn_disjoint_parameters_and_backward(arm):
    model = module().build_cross_source_model(None, arm=arm, synthetic=True)
    model.eval(); model.train()
    bn = [layer for layer in model.modules() if isinstance(layer, torch.nn.modules.batchnorm._BatchNorm)]
    assert bn and all(not layer.training for layer in bn)
    before = {key: value.clone() for key, value in model.state_dict().items()}
    encoder_params = list(model.encoder_parameters()); head_params = list(model.head_parameters())
    assert not {id(p) for p in encoder_params} & {id(p) for p in head_params}
    assert {id(p) for p in encoder_params+head_params} == {id(p) for p in model.parameters() if p.requires_grad}
    assert all(not p.requires_grad for p in model.encoder[0][:8].parameters())
    assert all(p.requires_grad == (arm != 'frozen') for p in model.encoder[0][8:].parameters())
    if arm == 'frozen':
        assert not encoder_params and not model.encoder.training
    views = torch.randn(12, 10, 3, 64, 64)
    out = model(views)
    _, labels, sources, groups = batch()
    classification = (F.cross_entropy(out['preview_logits'], labels)+F.cross_entropy(out['detail_logits'], labels))*.5
    loss = classification
    if arm in ('supcon', 'cross_source'):
        loss = loss+.1*module().contrastive_loss(out['embedding'], labels, sources, groups, mode=arm)
    loss.backward()
    assert all(p.grad is None for p in model.encoder[0][:8].parameters())
    if arm != 'frozen':
        assert any(p.grad is not None and p.grad.abs().sum()>0 for p in encoder_params)
    assert (model.projection.weight.grad is not None) == (arm in ('supcon', 'cross_source'))
    assert model.preview_head[0].weight.grad.abs().sum()>0
    assert model.detail_classifier.weight.grad.abs().sum()>0
    torch.optim.SGD(encoder_params+head_params, lr=.01).step()
    after = model.state_dict()
    for key, value in before.items():
        if key.startswith('encoder.0.') and (arm == 'frozen' or int(key.split('.')[2]) < 8):
            assert torch.equal(value, after[key]), key
        if any(part in key for part in ('running_mean', 'running_var', 'num_batches_tracked')):
            assert torch.equal(value, after[key]), key
    if arm != 'frozen':
        assert any(not torch.equal(value, after[key]) for key, value in before.items()
                   if key.startswith('encoder.0.8.'))


def test_full_state_reload_is_exact_without_initializer():
    m = module(); model = m.build_cross_source_model(None, arm='cross_source', synthetic=True).eval()
    views = torch.randn(2, 10, 3, 64, 64)
    with torch.no_grad():
        model.projection.bias.add_(.03)
        next(model.encoder[0][8:].parameters()).add_(.001)
        expected = model(views)
    buffer = io.BytesIO(); torch.save(model.state_dict(), buffer); buffer.seek(0)
    restored = m.build_cross_source_model(None, arm='cross_source', synthetic=True, seed=42).eval()
    restored.load_state_dict(torch.load(buffer, weights_only=True), strict=True)
    with torch.no_grad():
        actual = restored(views)
    assert all(torch.equal(value, actual[key]) for key, value in expected.items())
    assert all(torch.isfinite(value).all() for value in actual.values())
    restored.synthetic = False  # loader restores authenticated real metadata after state
    with pytest.raises(ValueError, match='224'):
        restored(views)


@pytest.mark.parametrize('mode', ['supcon', 'cross_source'])
def test_auxiliary_loss_alone_reaches_late_encoder_and_bag_attention(mode):
    model = module().build_cross_source_model(None, arm=mode, synthetic=True)
    out = model(torch.randn(12, 10, 3, 64, 64))
    _, labels, sources, groups = batch()
    module().contrastive_loss(out['embedding'], labels, sources, groups, mode=mode).backward()
    assert model.projection.weight.grad.abs().sum()>0
    assert model.detail_attention.weight.grad.abs().sum()>0
    assert any(p.grad is not None and p.grad.abs().sum()>0 for p in model.encoder_parameters())
    assert all(p.grad is None for p in model.encoder[0][:8].parameters())
    assert all(p.grad is None for p in model.preview_head.parameters())


@pytest.mark.parametrize('fault', ['arm', 'real_missing', 'initializer', 'view_shape', 'nan', 'dtype', 'small'])
def test_model_invalid_boundaries(tmp_path, fault):
    m = module()
    if fault in ('arm', 'real_missing', 'initializer'):
        path = tmp_path/'wrong.pt'; path.write_bytes(b'not pinned weights')
        with pytest.raises(ValueError):
            m.build_cross_source_model(path if fault == 'initializer' else None,
                arm='other' if fault == 'arm' else 'frozen', synthetic=fault != 'real_missing')
        return
    model = m.build_cross_source_model(None, arm='frozen', synthetic=True)
    views = torch.zeros(2, 10, 3, 64, 64)
    if fault == 'view_shape': views = views[:, :9]
    if fault == 'nan': views[0, 0, 0, 0, 0] = float('nan')
    if fault == 'dtype': views = views.double()
    if fault == 'small': views = views[..., :32, :32]
    with pytest.raises(ValueError): model(views)


def test_lazy_import():
    subprocess.run([sys.executable, '-B', '-c',
        "import sys; import experiments.leaf_reference.cross_source_model; "
        "assert not any(k in sys.modules for k in ('torch','torchvision','PIL'))"], check=True)
