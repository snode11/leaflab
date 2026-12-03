from __future__ import annotations

import numpy as np
import pytest
import torch

from itertools import permutations

from experiments.ravd import baselines, losses, perms, weights


@pytest.fixture
def batch():
    rng = np.random.default_rng(1421)
    teacher = rng.normal(scale=2.5, size=(3, 10, 5))
    student = rng.normal(size=teacher.shape)
    return teacher, student, np.array([4, 0, 2])


def _inputs(teacher, student, labels):
    return (torch.from_numpy(teacher), torch.from_numpy(student[:, 0]),
            torch.from_numpy(student[:, 1:]), torch.from_numpy(labels))


def _log_probs(logits):
    shifted = logits - np.max(logits, axis=-1, keepdims=True)
    return shifted - np.log(np.exp(shifted).sum(axis=-1, keepdims=True))


def _kl(q, log_p):
    positive = q > 0
    return np.sum(q[positive] * (np.log(q[positive]) - log_p[positive]))


def _kd_row(t, s, temp):
    return temp**2 * _kl(np.exp(_log_probs(t / temp)), _log_probs(s / temp))


def _dkd_row(t, s, target, alpha, beta, temp):
    log_t, log_s = _log_probs(t / temp), _log_probs(s / temp)
    other = np.arange(len(t)) != target
    binary_t = np.array([np.exp(log_t[target]), np.exp(log_t[other]).sum()])
    binary_log_s = np.array([log_s[target], np.logaddexp.reduce(log_s[other])])
    tckd = _kl(binary_t, binary_log_s)
    t_masked, s_masked = t / temp, s / temp
    t_masked[target] -= 1000
    s_masked[target] -= 1000
    nckd = _kl(np.exp(_log_probs(t_masked)), _log_probs(s_masked))
    return temp**2 * (alpha * tckd + beta * nckd)


def _assert_reference(actual, expected):
    np.testing.assert_allclose(actual.detach().numpy(), expected, rtol=1e-10, atol=0)


@pytest.mark.parametrize("mode", ["image_label", "teacher_argmax_local"])
def test_dkd_rows_and_warmed_view_match_numpy(batch, mode):
    teacher, student, labels = batch
    t, s_over, s_det, y = _inputs(*batch)
    temp, alpha, beta, warmup = 2.5, 0.7, 2.3, 0.35
    indices = np.repeat(labels[:, None], 10, axis=1)
    if mode == "teacher_argmax_local":
        indices[:, 1:] = teacher[:, 1:].argmax(axis=-1)
    expected = np.array([[_dkd_row(t_row, s_row, k, alpha, beta, temp)
                          for t_row, s_row, k in zip(t_image, s_image, targets)]
                         for t_image, s_image, targets in zip(teacher, student, indices)])
    targets = baselines.dkd_targets(y, t, mode)
    rows = baselines.dkd_pair(t.flatten(0, 1), torch.from_numpy(student).flatten(0, 1),
                              targets.flatten(), alpha, beta, temp)
    assert rows.shape == (indices.size,)
    _assert_reference(rows, expected.ravel())
    loss = baselines.dkd_view(t, s_over, s_det, targets, alpha, beta, temp, warmup)
    _assert_reference(loss, warmup * (expected.sum(axis=1) / 10).mean())


def test_dkd_decomposition_at_moderate_logits(batch):
    """The finite -1000 penalty approximates exclusion in the KL chain rule."""
    teacher, student, labels = batch
    t = torch.from_numpy(teacher[:, 0]).requires_grad_()
    s = torch.from_numpy(student[:, 0]).requires_grad_()
    y = torch.from_numpy(labels)
    beta = 1 - (t / 4).softmax(dim=-1).gather(1, y[:, None]).squeeze(1)
    got = baselines.dkd_pair(t, s, y, 1.0, beta, 4)
    expected = [_kd_row(t_row, s_row, 4) for t_row, s_row in zip(teacher[:, 0], student[:, 0])]
    np.testing.assert_allclose(got.detach().numpy(), expected, rtol=1e-6, atol=0)
    got.sum().backward()
    assert t.grad is None
    assert s.grad.abs().sum() > 0


@pytest.fixture
def tied_predictions():
    first = torch.tensor([[[2., 2., 0.], [1., 1., 0.], [0., 2., 2.]],
                          [[3., 3., 0.], [0., 0., 2.], [0., 4., 4.]]])
    t = torch.cat((first, first[:, :1].expand(-1, 7, -1)), dim=1)
    return t, torch.tensor([0, 2], dtype=torch.int32)


def test_dkd_targets_keep_overview_label_and_break_local_ties(tied_predictions):
    t, y = tied_predictions
    image = baselines.dkd_targets(y, t, "image_label")
    local = baselines.dkd_targets(y, t, "teacher_argmax_local")
    assert image.dtype == local.dtype == torch.long
    assert image.tolist() == [[0] * 10, [2] * 10]
    assert local.tolist() == [[0, 0, 1] + [0] * 7, [2, 2, 1] + [0] * 7]


def _zscore(x):
    return (x - x.mean(axis=-1, keepdims=True)) / (x.std(axis=-1, ddof=1, keepdims=True) + 1e-7)


def _mean_kd(t, s, temp):
    return np.mean([sum(_kd_row(t_row, s_row, temp) for t_row, s_row in zip(t_image, s_image)) / 10
                    for t_image, s_image in zip(t, s)])


def test_ls_matches_numpy_sample_std_per_view(batch):
    teacher, student, _ = batch
    teacher[0, 1] = 3.25
    student[1, 5] = -1.0
    t, s_over, s_det, _ = _inputs(*batch)
    temp, weight = 2.5, 3.1
    _assert_reference(baselines.zscore(t), _zscore(teacher))
    got = baselines.ls_view(t, s_over, s_det, T=temp, kd_weight=weight)
    _assert_reference(got, weight * _mean_kd(_zscore(teacher), _zscore(student), temp))


def test_ls_registered_temperatures(batch):
    teacher, student, _ = batch
    t, over, detail, _ = _inputs(*batch)
    assert torch.equal(baselines.ls_view(t, over, detail, kd_weight=9),
                       baselines.ls_view(t, over, detail, T=4, kd_weight=9))
    _assert_reference(baselines.ls_view(t, over, detail, T=2, kd_weight=9),
                      9 * _mean_kd(_zscore(teacher), _zscore(student), 2))


def test_sdd_correctness_and_prediction_groups(tied_predictions):
    t, y = tied_predictions
    label = baselines.sdd_weights(t, y, "label")
    prediction = baselines.sdd_weights(t, y, "prediction")
    assert label.tolist() == [[1, 1, 2] + [1] * 7, [1, 2, 1] + [1] * 7]
    assert prediction.tolist() == [[1, 1, 2] + [1] * 7, [1, 2, 2] + [1] * 7]


@pytest.mark.parametrize("mode", ["label", "prediction"])
def test_sdd_matches_numpy_without_weight_renormalization(batch, mode):
    teacher, student, labels = batch
    t, s_over, s_det, y = _inputs(*batch)
    temp = 3.5
    expected = []
    for t_image, s_image, label in zip(teacher, student, labels):
        overview = t_image[0].argmax()
        total = 0.0
        for t_row, s_row in zip(t_image, s_image):
            predicted = t_row.argmax()
            if mode == "label":
                different = (predicted == label) != (overview == label)
            else:
                different = predicted != overview
            total += (1 + int(different)) * _kd_row(t_row, s_row, temp)
        expected.append(total / 10)
    weights = baselines.sdd_weights(t, y, mode)
    _assert_reference(baselines.sdd_view(t, s_over, s_det, weights, temp), np.mean(expected))


@pytest.mark.parametrize("score_type", ["max", "true"])
def test_ferkd_scores_match_numpy_and_detach(batch, score_type):
    teacher, _, labels = batch
    t, _, _, y = _inputs(*batch)
    t.requires_grad_()
    for temp in (1.0, 2.5):
        probs = np.exp(_log_probs(teacher / temp))
        expected = probs.max(-1) if score_type == "max" else probs[np.arange(len(labels)), :, labels]
        scores = (baselines.ferkd_scores(t, y, score_type) if temp == 1.0
                  else baselines.ferkd_scores(t, y, score_type, score_T=temp))
        assert not scores.requires_grad
        _assert_reference(scores, expected)


@pytest.mark.parametrize("apply_to", ["local", "all"])
def test_ferkd_threshold_endpoints_and_batch_counts(apply_to):
    values = [0.1499, 0.15, 0.30, 0.95, 0.9501, 0.1501, 0.2999, 0.3001, 0.9499, 0.0]
    scores = torch.tensor([values, values[1:] + values[:1]], dtype=torch.float64)
    states = [0, 1, 1, 2, 0, 1, 1, 2, 2, 0]
    expected = np.array([states, states[1:] + states[:1]])
    if apply_to == "local":
        expected[:, 0] = 2
    plan = baselines.ferkd_plan(scores, apply_to=apply_to)
    assert plan.dtype == torch.long
    np.testing.assert_array_equal(plan.numpy(), expected)
    counts = baselines.ferkd_stats(plan)
    assert counts == {key: np.count_nonzero(expected == state)
                      for state, key in enumerate(("dropped", "calibrated", "kept"))}
    assert all(type(count) is int for count in counts.values())


@pytest.mark.parametrize("epsilon", [0.0, 0.137, 1.0])
def test_calibrated_targets(epsilon):
    y = torch.tensor([2, 0, 3])
    expected = np.full((3, 4), epsilon / 3)
    expected[np.arange(3), y.numpy()] = 1 - epsilon
    q = baselines.calibrated_target(y, 4, torch.tensor(epsilon, dtype=torch.float64))
    _assert_reference(q, expected)
    _assert_reference(q.sum(dim=-1), np.ones(3))
    q_default = baselines.calibrated_target(y, 4, epsilon)
    torch.testing.assert_close(q_default, torch.from_numpy(expected).to(torch.get_default_dtype()), rtol=0, atol=0)


@pytest.mark.parametrize("denominator", ["fixed10", "kept"])
@pytest.mark.parametrize("epsilon", [0.0, 0.137, 1.0])
@pytest.mark.parametrize("calib_T", [None, 1])
def test_ferkd_matches_numpy_with_an_empty_image(batch, denominator, epsilon, calib_T):
    teacher, student, labels = batch
    t, s_over, s_det, y = _inputs(*batch)
    temp = 2.5 if calib_T is None else 4.0
    plan = np.array([[0] * 10, [0, 1, 0, 2, 0, 0, 1, 0, 0, 0], [2, 1, 2, 0, 2, 2, 2, 2, 0, 1]])
    expected = []
    for t_image, s_image, label, states in zip(teacher, student, labels, plan):
        total = 0.0
        for t_row, s_row, state in zip(t_image, s_image, states):
            if state == 0:
                continue
            if state == 1:
                q = np.full(len(t_row), epsilon / (len(t_row) - 1))
                q[label] = 1 - epsilon
            else:
                q = np.exp(_log_probs(t_row / temp))
            student_T = calib_T if state == 1 and calib_T is not None else temp
            total += student_T**2 * _kl(q, _log_probs(s_row / student_T))
        kept = np.count_nonzero(states)
        divisor = 10 if denominator == "fixed10" else kept
        expected.append(total / divisor if kept else 0.0)
    options = {} if calib_T is None else {"calib_T": calib_T}
    got = baselines.ferkd_view(t, s_over, s_det, y, torch.from_numpy(plan), epsilon, temp, denominator, **options)
    _assert_reference(got, np.mean(expected))


def test_cycle_successors_and_shared_target_are_distinct(batch):
    teacher, _, _ = batch
    t = torch.from_numpy(teacher)
    local = np.exp(_log_probs(teacher[:, 1:] / 4))
    shared = local.mean(1, keepdims=True)
    np.testing.assert_allclose(losses.mean_local_targets(t), np.repeat(shared, 9, axis=1))
    # Fix the first vertex to count each directed nine-cycle once.
    counts = np.zeros((9, 9), dtype=np.int64)
    for tail in permutations(range(1, 9)):
        order = (0,) + tail
        counts[list(order), list(order[1:] + order[:1])] += 1
    expected = np.einsum("jk,bkc->bjc", counts / counts.sum(1, keepdims=True), local)
    np.testing.assert_allclose(expected, (9 * shared - local) / 8)
    for salt in (perms.SALT_VFIXED, perms.SALT_WS):
        idx = perms.cycle_table(["a", "b", "c"], salt)
        for row in idx:
            assert len(set(row)) == 9 and np.all(row != np.arange(9))
            walk = [0]
            for _ in range(8):
                walk.append(int(row[walk[-1]]))
            assert len(set(walk)) == 9 and row[walk[-1]] == 0
        actual = losses.permuted_local_targets(t, torch.from_numpy(idx))
        np.testing.assert_allclose(actual, local[np.arange(len(local))[:, None], idx])


def test_population_covariances_and_expected_shuffled_gradient(batch):
    teacher, student, _ = batch
    n = len(teacher)
    rng = np.random.default_rng(51)
    direction = rng.normal(size=student[:, 1:].shape)
    scores = rng.uniform(.1, 1, size=(n, 9))
    w = weights.normalise(scores, .5)
    np.testing.assert_allclose(w, np.sqrt(scores) / np.sqrt(scores).mean())
    wm = weights.image_mean_weights(w)
    row_mean = w.mean(1, keepdims=True)
    expected_ws = (9 * row_mean - w) / 8
    np.testing.assert_allclose(wm, np.broadcast_to(row_mean, w.shape))

    # Derivative of one unscaled KL in a scalar shared-parameter direction.
    prob_gap = np.exp(_log_probs(student[:, 1:] / 4)) - np.exp(_log_probs(teacher[:, 1:] / 4))
    gradient = (direction * prob_gap).sum(-1) / 4
    coef = .5
    factor = 9 * coef * 4**2 / 10
    theta = torch.tensor(0., dtype=torch.float64, requires_grad=True)
    def derivative(values):
        logits = torch.from_numpy(student[:, 1:]) + theta * torch.from_numpy(direction)
        loss = coef * losses.view_kd(torch.from_numpy(teacher), torch.from_numpy(student[:, 0]),
                                     logits, local_weights=torch.from_numpy(values))
        return torch.autograd.grad(loss, theta)[0].item()

    bw, mean, plain = (derivative(v) for v in (w, wm, np.ones_like(w)))
    within = ((w - row_mean) * (gradient - gradient.mean(1, keepdims=True))).mean()
    between = ((row_mean.ravel() - w.mean()) * (gradient.mean(1) - gradient.mean())).mean()
    np.testing.assert_allclose([bw - mean, mean - plain], factor * np.array([within, between]),
                               rtol=1e-10, atol=1e-13)
    np.testing.assert_allclose(bw - derivative(expected_ws), 9 / 8 * (bw - mean),
                               rtol=1e-10, atol=1e-13)
