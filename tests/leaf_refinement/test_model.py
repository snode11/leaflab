import importlib

import pytest
import torch


def api():
    try:
        return importlib.import_module('experiments.leaf_refinement.model')
    except ModuleNotFoundError as exc:
        pytest.fail(f'model contract missing: {exc}')


def tokens(batch=2):
    rng = torch.Generator().manual_seed(71)
    return (torch.randn(batch, 384, generator=rng),
            torch.randn(batch, 400, 384, generator=rng))


def test_counts_and_matched_initialization_and_rng_preservation():
    mod = api()
    before = torch.random.get_rng_state().clone()
    p, a, m = (mod.build_head(arm, 20260926) for arm in ('P', 'A', 'M'))
    assert torch.equal(before, torch.random.get_rng_state())
    assert [sum(p.numel() for p in h.parameters()) for h in (p, a, m)] == [2307, 13635, 13635]
    assert all(torch.equal(a.state_dict()[k], m.state_dict()[k]) for k in a.state_dict())


@pytest.mark.parametrize('arm', ['P', 'A', 'M'])
def test_exact_equations_batch_parity_permutation_and_reload(arm):
    mod = api()
    head = mod.build_head(arm, 81)
    cls, patches = tokens()
    c = torch.nn.functional.normalize(cls, dim=-1, eps=1e-6)
    z = torch.nn.functional.normalize(patches, dim=-1, eps=1e-6)
    norm = lambda x: torch.nn.functional.normalize(x, dim=-1, eps=1e-6)
    if arm == 'P':
        features = torch.cat([c, norm(z.mean(1))], -1)
    else:
        q = head.projection(z)
        mu = q.mean(1)
        last = mu.square() if arm == 'A' else (q-mu[:, None]).square().mean(1)
        features = torch.cat([c, norm(mu), norm(last)], -1)
    actual = head(cls, patches)
    assert torch.allclose(actual, head.classifier(features))
    assert torch.allclose(actual, torch.cat([head(cls[i:i+1], patches[i:i+1]) for i in range(2)]), atol=1e-6)
    assert torch.allclose(actual, head(cls, patches.flip(1)), atol=1e-6)
    restored = mod.build_head(arm, 100)
    restored.load_state_dict(head.state_dict(), strict=True)
    assert torch.equal(actual, restored(cls, patches))
    with pytest.raises(RuntimeError):
        restored.load_state_dict({}, strict=True)


def test_spread_not_mean_and_constant_bag_valid():
    mod = api()
    a, m = (mod.build_head(arm, 9) for arm in ('A', 'M'))
    # Exact binary projection isolates the mathematical statistic from near-zero
    # cancellation amplified by the prescribed normalization floor.
    with torch.no_grad():
        for head in (a, m):
            head.projection.weight.zero_()
            head.projection.weight[0, 0] = 1
            head.projection.weight[1, 1] = 1
    cls = torch.ones(1, 384)
    bag = torch.zeros(1, 400, 384)
    bag[:, :200, 0] = 1
    bag[:, 200:, 0] = -1
    other = bag.roll(1, -1)
    assert torch.allclose(a(cls, bag), a(cls, other))
    assert not torch.allclose(m(cls, bag), m(cls, other))
    assert torch.isfinite(m(cls, torch.ones_like(bag))).all()


@pytest.mark.parametrize('bad', ['shape', 'nan', 'dtype'])
def test_invalid_tokens_refused(bad):
    mod = api()
    cls, patches = tokens()
    if bad == 'shape': patches = patches[:, :399]
    if bad == 'nan': patches[0, 0, 0] = float('nan')
    if bad == 'dtype': patches = patches.double()
    with pytest.raises(ValueError): mod.build_head('M', 1)(cls, patches)


def test_reference_definition_and_head_gradients():
    mod = api()
    cls, patches = tokens()
    embedding = mod.reference_features(cls, patches)
    norm = lambda x: torch.nn.functional.normalize(x, dim=-1, eps=1e-6)
    expected = norm(torch.cat([norm(cls), norm(norm(patches).mean(1))], -1))
    assert embedding.shape == (2, 768)
    assert torch.allclose(embedding, expected)
    head = mod.build_head('M', 5)
    head(cls, patches).sum().backward()
    assert all(p.grad is not None and torch.isfinite(p.grad).all() for p in head.parameters())


def test_invalid_arm_and_seed_refused():
    mod = api()
    for arm, seed in [('m', 1), ('P', True), ('P', -1)]:
        with pytest.raises(ValueError): mod.build_head(arm, seed)
