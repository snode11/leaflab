import itertools

import numpy as np
import pytest
import torch
import torch.nn.functional as F

from experiments.ravd import losses

T = losses.TEMPERATURE
B, C = 5, 7


@pytest.fixture
def batch():
    g = torch.Generator().manual_seed(20261202)
    def rand(*shape):
        return torch.randn(*shape, generator=g, dtype=torch.float64)
    return {
        "s_over": rand(B, C).requires_grad_(),
        "s_det": rand(B, 9, C).requires_grad_(),
        "pooled": rand(B, C).requires_grad_(),
        "t_glob": rand(B, C) * 3,
        "t_views": rand(B, 10, C) * 3,
        "y": torch.randint(0, C, (B,), generator=g),
        "w": torch.rand(B, 9, generator=g, dtype=torch.float64) + 0.2,
    }


def np_kl(q, s, temp):
    q = np.asarray(q, dtype=np.float64)
    log_p = s / temp - np.log(np.exp(s / temp).sum(-1, keepdims=True))
    return (q * (np.log(q) - log_p)).sum(-1)


def softmax(x):
    e = np.exp(x - x.max(-1, keepdims=True))
    return e / e.sum(-1, keepdims=True)


def test_fused_log_probs_is_log_of_mean_probabilities(batch):
    got = losses.fused_log_probs(batch["s_over"], batch["pooled"]).detach().numpy()
    want = np.log(0.5 * (softmax(batch["s_over"].detach().numpy()) + softmax(batch["pooled"].detach().numpy())))
    np.testing.assert_allclose(got, want, rtol=1e-12, atol=1e-12)


def test_base_objective_matches_explicit_formula(batch):
    s0, b, y = batch["s_over"].detach().numpy(), batch["pooled"].detach().numpy(), batch["y"].numpy()
    rows = np.arange(B)
    hard = 0.5 * (-np.log(softmax(s0)[rows, y]).mean() - np.log(softmax(b)[rows, y]).mean())
    log_p = np.log(0.5 * (softmax(s0) + softmax(b)))
    kd = T * T * np_kl(softmax(batch["t_glob"].numpy() / T), log_p, T).mean()
    got = losses.base_objective(batch["t_glob"], batch["s_over"], batch["pooled"], batch["y"]).item()
    assert got == pytest.approx(0.75 * hard + 0.25 * kd, rel=1e-12)


def test_view_kd_matches_explicit_formula_and_unit_weights(batch):
    t = batch["t_views"].numpy()
    s = np.concatenate([batch["s_over"].detach().numpy()[:, None], batch["s_det"].detach().numpy()], 1)
    kl = np_kl(softmax(t / T), s, T)
    want = T * T / 10 * kl.sum(1).mean()
    plain = losses.view_kd(batch["t_views"], batch["s_over"], batch["s_det"]).item()
    ones = losses.view_kd(batch["t_views"], batch["s_over"], batch["s_det"],
                          local_weights=torch.ones(B, 9, dtype=torch.float64)).item()
    assert plain == pytest.approx(want, rel=1e-12)
    assert ones == pytest.approx(want, rel=1e-12)


def test_weighted_view_kd_crop_gradient(batch):
    """dV^w/ds_ij = (T / (10 B)) w_ij (p_ij - q_ij); overview gradient carries weight 1."""
    loss = losses.view_kd(batch["t_views"], batch["s_over"], batch["s_det"], local_weights=batch["w"])
    g_over, g_det = torch.autograd.grad(loss, [batch["s_over"], batch["s_det"]])
    q = losses.view_probs(batch["t_views"])
    p_det = F.softmax(batch["s_det"].detach() / T, -1)
    p_over = F.softmax(batch["s_over"].detach() / T, -1)
    torch.testing.assert_close(g_det, T / (10 * B) * batch["w"].unsqueeze(-1) * (p_det - q[:, 1:]))
    torch.testing.assert_close(g_over, T / (10 * B) * (p_over - q[:, 0]))


def test_weights_and_targets_are_not_differentiated(batch):
    w = batch["w"].clone().requires_grad_()
    loss = losses.view_kd(batch["t_views"], batch["s_over"], batch["s_det"], local_weights=w)
    loss.backward()
    assert w.grad is None


def test_identity_mapping_and_mean_targets(batch):
    q_local = losses.view_probs(batch["t_views"])[:, 1:]
    identity = torch.arange(9).expand(B, 9)
    torch.testing.assert_close(losses.permuted_local_targets(batch["t_views"], identity), q_local)
    mean = losses.mean_local_targets(batch["t_views"])
    torch.testing.assert_close(mean, q_local.mean(1, keepdim=True).expand_as(q_local))
    torch.testing.assert_close(mean.sum(-1), torch.ones(B, 9, dtype=torch.float64))


def test_uniform_derangement_expected_target():
    """Over all fixed-point-free permutations, crop j receives (9 q_bar - q_j) / 8 on average."""
    q = softmax(np.random.default_rng(3).normal(size=(9, 4)))
    derangements = np.array([p for p in itertools.permutations(range(9))
                             if all(p[j] != j for j in range(9))])
    expected = q[derangements].mean(0)
    # Tolerance covers float64 accumulation over 133,496 derangements.
    np.testing.assert_allclose(expected, (9 * q.mean(0) - q) / 8, rtol=1e-10, atol=1e-12)


def test_relative_terms_share_overview_gradient_and_local_identity(batch):
    """Unweighted C, D and M give the same overview gradient; d(R_C - R_M)/ds_ij = -(T/(9B))(r_ij - r_bar_i)."""
    mapping = torch.tensor([[(j + 1) % 9 for j in range(9)]] * B)
    grads = {}
    for name, kwargs in {"C": {}, "D": {"mapping": mapping}, "M": {"mean": True}}.items():
        loss = losses.relative_kd(batch["t_views"], batch["s_over"], batch["s_det"], **kwargs)
        grads[name] = torch.autograd.grad(loss, [batch["s_over"], batch["s_det"]])
    torch.testing.assert_close(grads["C"][0], grads["D"][0])
    torch.testing.assert_close(grads["C"][0], grads["M"][0])
    r = losses.relative_targets(batch["t_views"])
    want = -(T / (9 * B)) * (r - r.mean(1, keepdim=True))
    torch.testing.assert_close(grads["C"][1] - grads["M"][1], want)


def test_relative_mapping_permutes_teacher_crops_only(batch):
    mapping = torch.tensor([[(j + 2) % 9 for j in range(9)]] * B)
    t = batch["t_views"]
    permuted = torch.cat([t[:, :1], t[:, 1:][:, mapping[0]]], 1)
    torch.testing.assert_close(losses.relative_targets(t, mapping=mapping), losses.relative_targets(permuted))


def test_kl_handles_zero_target_entries():
    q = torch.tensor([[1.0, 0.0, 0.0]], dtype=torch.float64)
    s = torch.tensor([[2.0, -1.0, 0.5]], dtype=torch.float64)
    got = losses.kl_from_probs(q, s, 1.0)
    assert torch.isfinite(got).all()
    assert got.item() == pytest.approx(-F.log_softmax(s, -1)[0, 0].item(), rel=1e-12)
