from __future__ import annotations

import numpy as np
import pytest
import torch

from experiments.ravd import baselines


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


def test_dkd_finite_mask_preserves_competitive_target():
    # After division by T and the penalty, the teacher target still has logit 1.
    t = np.array([[4004.0, 0.0, 4.0]])
    s = np.array([[3996.0, 0.0, 4.0]])
    expected = _dkd_row(t[0], s[0], 0, 0.0, 1.0, 4)
    got = baselines.dkd_pair(torch.from_numpy(t), torch.from_numpy(s), torch.tensor([0]), 0.0, 1.0, 4)
    assert expected > 0
    _assert_reference(got, [expected])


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


def test_ls_independent_affine_transforms_per_view(batch):
    teacher, student, labels = batch
    shape = (*teacher.shape[:2], 1)
    rng = np.random.default_rng(221)
    a_t, a_s = rng.uniform(0.5, 3, size=(2, *shape))
    b_t, b_s = rng.normal(size=(2, *shape))

    def loss(t, s):
        return baselines.ls_view(*_inputs(t, s, labels)[:3])

    base = loss(teacher, student)
    _assert_reference(loss(teacher + b_t, student + b_s), base.item())

    # Z(a*x+b) = (x-mean(x))/(std(x)+epsilon/a) for each positive scale a.
    def scaled_z(x, scale):
        return (x - x.mean(-1, keepdims=True)) / (x.std(-1, ddof=1, keepdims=True) + 1e-7 / scale)

    expected = _mean_kd(scaled_z(teacher, a_t), scaled_z(student, a_s), 4)
    _assert_reference(loss(a_t * teacher + b_t, a_s * student + b_s), expected)

    # At large class spreads the epsilon correction is below the reference tolerance.
    wide_t, wide_s = 1e4 * teacher, 1e4 * student
    _assert_reference(loss(a_t * wide_t + b_t, a_s * wide_s + b_s), loss(wide_t, wide_s).item())


def test_ls_scaling_at_epsilon_changes_the_loss():
    teacher = np.tile([1.0, -1.0, 0.0], (1, 10, 1))
    student = -teacher
    labels = np.array([0])
    base = baselines.ls_view(*_inputs(teacher, student, labels)[:3])
    scaled = baselines.ls_view(*_inputs(1e-7 * teacher, 1e-7 * student, labels)[:3])
    _assert_reference(base, _mean_kd(_zscore(teacher), _zscore(student), 4))
    _assert_reference(scaled, _mean_kd(_zscore(1e-7 * teacher), _zscore(1e-7 * student), 4))
    assert scaled < base


def test_ls_student_gradients_match_central_differences(batch):
    t, s_over, s_det, _ = _inputs(*batch)
    s_over.requires_grad_()
    s_det.requires_grad_()

    def loss(overview, detail):
        return baselines.ls_view(t, overview, detail)

    gradients = torch.autograd.grad(loss(s_over, s_det), (s_over, s_det))
    assert all(grad.abs().sum() > 0 for grad in gradients)
    assert torch.autograd.gradcheck(loss, (s_over, s_det), eps=1e-5, atol=1e-9, rtol=1e-6)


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


def test_sdd_exposes_nonfinite_local_logits(batch):
    t, s_over, s_det, y = _inputs(*batch)
    s_det[1, 2, 3] = torch.nan
    loss = baselines.sdd_view(t, s_over, s_det, baselines.sdd_weights(t, y, "label"))
    assert torch.isnan(loss)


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


def test_ferkd_custom_thresholds():
    scores = torch.tensor([[0.25, 0.50, 0.75, 0.8, 0.1] * 2], dtype=torch.float64)
    plan = baselines.ferkd_plan(scores, lower=0.25, calib_upper=0.50, upper=0.75, apply_to="all")
    assert plan.tolist() == [[1, 1, 2, 0, 0] * 2]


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
def test_ferkd_matches_numpy_with_an_empty_image(batch, denominator, epsilon):
    teacher, student, labels = batch
    t, s_over, s_det, y = _inputs(*batch)
    temp = 2.5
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
            total += temp**2 * _kl(q, _log_probs(s_row / temp))
        kept = np.count_nonzero(states)
        divisor = 10 if denominator == "fixed10" else kept
        expected.append(total / divisor if kept else 0.0)
    got = baselines.ferkd_view(t, s_over, s_det, y, torch.from_numpy(plan), epsilon, temp, denominator)
    _assert_reference(got, np.mean(expected))


@pytest.mark.parametrize("denominator", ["fixed10", "kept"])
def test_ferkd_all_dropped_zero_loss_and_gradients(batch, denominator):
    t, s_over, s_det, y = _inputs(*batch)
    t.fill_(torch.nan).requires_grad_()
    s_over.fill_(torch.nan).requires_grad_()
    s_det.fill_(torch.nan).requires_grad_()
    plan = torch.zeros(t.shape[:2], dtype=torch.long)
    loss = baselines.ferkd_view(t, s_over, s_det, y, plan, 0.1, denominator=denominator)
    assert loss.item() == 0
    loss.backward()
    assert t.grad is None
    assert torch.equal(s_over.grad, torch.zeros_like(s_over))
    assert torch.equal(s_det.grad, torch.zeros_like(s_det))


def test_ferkd_requires_explicit_epsilon(batch):
    t, s_over, s_det, y = _inputs(*batch)
    with pytest.raises(TypeError, match="epsilon"):
        baselines.calibrated_target(y, t.shape[-1])
    with pytest.raises(TypeError, match="epsilon"):
        baselines.ferkd_view(t, s_over, s_det, y, torch.ones_like(t[..., 0], dtype=torch.long))


@pytest.mark.parametrize("method", ["dkd", "ls", "sdd", "ferkd"])
def test_only_students_receive_gradients(batch, method):
    t, s_over, s_det, y = _inputs(*batch)
    t.requires_grad_()
    s_over.requires_grad_()
    s_det.requires_grad_()
    if method == "dkd":
        targets = baselines.dkd_targets(y, t, "teacher_argmax_local")
        loss = baselines.dkd_view(t, s_over, s_det, targets, alpha=1.0, beta=2.0)
    elif method == "ls":
        loss = baselines.ls_view(t, s_over, s_det)
    elif method == "sdd":
        weights = baselines.sdd_weights(t, y, "label").requires_grad_()
        loss = baselines.sdd_view(t, s_over, s_det, weights)
    else:
        plan = baselines.ferkd_plan(baselines.ferkd_scores(t, y, "true"))
        loss = baselines.ferkd_view(t, s_over, s_det, y, plan, epsilon=0.1)
    loss.backward()
    assert t.grad is None
    if method == "sdd":
        assert weights.grad is None
    for grad in (s_over.grad, s_det.grad):
        assert torch.isfinite(grad).all() and grad.abs().sum() > 0
