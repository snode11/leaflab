import numpy as np
import pytest
from scipy.special import softmax

from experiments.ravd import weights


def test_fit_temperature_recovers_generating_temperature():
    rng = np.random.default_rng(11)
    logits = rng.normal(scale=6.0, size=(40000, 5))
    true_tau = 3.0
    probs = softmax(logits / true_tau, axis=1)
    labels = np.array([rng.choice(5, p=p) for p in probs])
    assert weights.fit_temperature(logits, labels) == pytest.approx(true_tau, rel=0.03)


def test_true_class_scores_use_per_image_temperature():
    rng = np.random.default_rng(1)
    logits = rng.normal(size=(4, 9, 6))
    tau = np.array([1.0, 2.0, 0.5, 4.0])
    labels = np.array([0, 5, 2, 3])
    got = weights.true_class_scores(logits, tau, labels)
    for i in range(4):
        np.testing.assert_allclose(got[i], softmax(logits[i] / tau[i], axis=-1)[:, labels[i]], rtol=1e-12)


def test_js_consistency_bounds_and_identity():
    rng = np.random.default_rng(2)
    logits = rng.normal(scale=5.0, size=(50, 10, 8))
    scores = weights.js_consistency_scores(logits, np.ones(50))
    assert scores.shape == (50, 9)
    assert np.all(scores >= 0.5 - 1e-12) and np.all(scores <= 1.0 + 1e-12)
    same = np.repeat(logits[:, :1], 10, axis=1)
    np.testing.assert_allclose(weights.js_consistency_scores(same, np.ones(50)), 1.0, rtol=1e-12)


def test_normalise_has_unit_mean_and_rejects_bad_scores():
    scores = np.random.default_rng(4).uniform(0.01, 1.0, size=(30, 9))
    for gamma in (0.5, 1.0, 2.0):
        assert weights.normalise(scores, gamma).mean() == pytest.approx(1.0, rel=1e-14)
    with pytest.raises(ValueError):
        weights.normalise(np.zeros((3, 9)), 1.0)
    with pytest.raises(ValueError):
        weights.normalise(np.ones((3, 8)), 1.0)


def test_match_gamma_reaches_target_cv():
    rng = np.random.default_rng(5)
    js_like = rng.uniform(0.5, 1.0, size=(200, 9))
    target = weights.coefficient_of_variation(weights.normalise(rng.uniform(0.05, 1.0, size=(200, 9)), 1.0))
    gamma, achieved = weights.match_gamma(js_like, target)
    assert achieved == pytest.approx(target, rel=1e-8)
    assert gamma > 1.0
    with pytest.raises(RuntimeError):
        weights.match_gamma(js_like, 1e6)


def test_image_mean_and_permuted_weights_preserve_structure():
    rng = np.random.default_rng(6)
    w = weights.normalise(rng.uniform(0.1, 1.0, size=(12, 9)), 1.0)
    wm = weights.image_mean_weights(w)
    np.testing.assert_allclose(wm.std(1), 0.0, atol=1e-15)
    np.testing.assert_allclose(wm.mean(1), w.mean(1), rtol=1e-14)
    assert wm.mean() == pytest.approx(1.0, rel=1e-14)
    mapping = np.array([[(j + 1) % 9 for j in range(9)]] * 12)
    ws = weights.permute_weights(w, mapping)
    np.testing.assert_allclose(np.sort(ws, 1), np.sort(w, 1), rtol=0)
    np.testing.assert_allclose(ws[:, 0], w[:, 1], rtol=0)
