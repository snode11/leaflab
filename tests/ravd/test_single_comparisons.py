import pytest
import torch
import torch.nn.functional as F

from experiments.ravd.single_comparisons import comparison_loss, edge_geometry
from experiments.ravd.views import grid_boxes


EDGES = [(0, 1), (1, 2), (3, 4), (4, 5), (6, 7), (7, 8),
         (0, 3), (1, 4), (2, 5), (3, 6), (4, 7), (5, 8)]


def _boxes(width, height):
    return torch.tensor(grid_boxes(width, height)[1:], dtype=torch.float64) / torch.tensor([width, height] * 2)


def _masks(boxes, width, height):
    x = (torch.arange(width, dtype=torch.float64) + 0.5) / width
    y = (torch.arange(height, dtype=torch.float64) + 0.5) / height
    left, top, right, bottom = boxes[:, :, None, None].unbind(1)
    return (x >= left) & (x < right) & (y[:, None] >= top) & (y[:, None] < bottom)


@pytest.mark.parametrize("width,height", [(8, 8), (11, 7), (2, 8), (7, 3), (1, 1)])
def test_edge_geometry_matches_pixel_set_difference(width, height):
    boxes = _boxes(width, height)
    j, k, a, b, valid = edge_geometry(boxes[None])
    assert list(zip(j.tolist(), k.tolist())) == EDGES
    assert j.dtype == k.dtype == torch.long
    masks = _masks(boxes, width, height)
    expected_a, expected_b = masks[j] & ~masks[k], masks[k] & ~masks[j]
    assert torch.equal(_masks(a[0], width, height), expected_a)
    assert torch.equal(_masks(b[0], width, height), expected_b)
    assert torch.equal(valid[0], expected_a.flatten(1).any(1) & expected_b.flatten(1).any(1))


def test_ckd_raw_whole_vector_differences_average_valid_edges_within_each_image():
    dims = [(8, 8), (2, 8), (1, 1)]
    boxes = torch.stack([_boxes(*size) for size in dims])
    rng = torch.Generator().manual_seed(17)
    teacher = torch.randn(3, 9, 4, generator=rng, dtype=torch.float64, requires_grad=True)
    logits = torch.randn(3, 9, 4, generator=rng, dtype=torch.float64, requires_grad=True)
    loss = comparison_loss("region_ckd", logits, {"teacher_region_logits": teacher, "region_boxes": boxes})
    per_image, counts = [], []
    for i, (width, height) in enumerate(dims):
        masks = _masks(boxes[i], width, height)
        edge_losses = []
        for j, k in EDGES:
            if (masks[j] & ~masks[k]).any() and (masks[k] & ~masks[j]).any():
                edge_losses.append(F.mse_loss(logits[i, j] - logits[i, k], teacher[i, j] - teacher[i, k]))
        per_image.append(torch.stack(edge_losses).mean() if edge_losses else logits[i].sum() * 0)
        counts.append(len(edge_losses))
    assert counts == [12, 6, 0]
    expected = torch.stack(per_image).mean()
    torch.testing.assert_close(loss, expected)
    grad, fixed = torch.autograd.grad(loss, (logits, teacher), allow_unused=True)
    assert fixed is None and torch.count_nonzero(grad[-1]) == 0
    torch.testing.assert_close(grad, torch.autograd.grad(expected, logits)[0])


def test_ckd_preserves_classwise_shared_offsets_and_detects_teacher_only_permutation():
    logits = torch.arange(9 * 4, dtype=torch.float64).reshape(1, 9, 4)
    teacher = logits + torch.tensor([11, -2, 7, 1])
    batch = {"teacher_region_logits": teacher, "region_boxes": _boxes(11, 13)[None]}
    assert comparison_loss("region_ckd", logits, batch) == 0
    batch["teacher_region_logits"] = teacher.flip(1)
    assert comparison_loss("region_ckd", logits, batch) > 0
    assert comparison_loss("region_ckd", logits.flip(1), batch) == 0


def test_sdd_complements_by_correctness_and_divides_by_nine_regions_per_image():
    y = torch.tensor([2, 1])
    local_ids = torch.tensor([[2, 1, 3, 2, 0, 1, 2, 0, 0], [3, 1, 0, 2, 1, 3, 0, 1, 2]])
    raw = (6 * F.one_hot(local_ids, 4).double()).requires_grad_()
    overview = F.one_hot(torch.tensor([2, 0]), 4).double().requires_grad_()
    tau = torch.tensor([1.5, 0.7], dtype=torch.float64)
    q = (raw.detach() / (4 * tau[:, None, None])).softmax(-1).requires_grad_()
    logits = torch.randn(2, 9, 4, generator=torch.Generator().manual_seed(42),
                         dtype=torch.float64, requires_grad=True)
    batch = {"y": y, "region_targets": q, "teacher_overview_logits": overview, "teacher_region_logits": raw}
    actual = comparison_loss("region_sdd", logits, batch)
    weights = torch.tensor([[1, 2, 2, 1, 2, 2, 1, 2, 2], [1, 2, 1, 1, 2, 1, 1, 2, 1]])
    terms = (q * (q.log() - (logits / 4).log_softmax(-1))).sum(-1)
    expected = 16 * (weights * terms).sum() / 18
    torch.testing.assert_close(actual, expected)
    grad, *fixed = torch.autograd.grad(actual, (logits, q, overview, raw), allow_unused=True)
    assert fixed == [None, None, None]
    torch.testing.assert_close(grad, torch.autograd.grad(expected, logits)[0])


def _dkd_reference(logits, raw, q, tau, y):
    terms = []
    for i, target in enumerate(y.tolist()):
        other = torch.arange(logits.shape[-1]) != target
        for j in range(9):
            s = logits[i, j] / 4
            binary_logits = torch.stack((s[target], s[other].logsumexp(0)))
            binary_q = torch.stack((q[i, j, target], q[i, j, other].sum()))
            conditional_q = (raw[i, j, other] / (4 * tau[i])).softmax(0)
            terms.append(F.kl_div(binary_logits.log_softmax(0), binary_q, reduction="sum")
                         + F.kl_div(s[other].log_softmax(0), conditional_q, reduction="sum"))
    return 16 * torch.stack(terms).mean()


@pytest.mark.parametrize("with_raw", [True, False])
def test_dkd_matches_two_separately_normalized_kl_terms_and_gradients(with_raw):
    rng = torch.Generator().manual_seed(29)
    raw = torch.randn(2, 9, 5, generator=rng, dtype=torch.float64, requires_grad=True)
    logits = torch.randn(2, 9, 5, generator=rng, dtype=torch.float64, requires_grad=True)
    y = torch.tensor([0, 3])
    tau = torch.tensor([0.3, 2.2], dtype=torch.float64, requires_grad=True)
    q = (raw.detach() / (4 * tau.detach()[:, None, None])).softmax(-1).requires_grad_()
    batch = {"region_targets": q, "y": y}
    if with_raw:
        batch.update(teacher_region_logits=raw, region_tau=tau)
    actual = comparison_loss("region_dkd", logits, batch)
    expected = _dkd_reference(logits, raw, q, tau, y)
    torch.testing.assert_close(actual, expected, rtol=1e-10, atol=1e-12)
    grad, *fixed = torch.autograd.grad(actual, (logits, q, tau, raw), allow_unused=True)
    assert fixed == [None, None, None]
    torch.testing.assert_close(grad, torch.autograd.grad(expected, logits)[0], rtol=1e-10, atol=1e-12)


def test_dkd_recovers_underflowed_conditional_teacher_and_keeps_student_gradient_finite():
    y = torch.tensor([1, 3])
    tau = torch.tensor([2.0, 0.5])
    raw = torch.tensor([1.0, -3.0, 7.0, 3.0]).repeat(2, 9, 1)
    raw[0, :, 1], raw[1, :, 3] = 10000, 100
    q = (raw / (4 * tau[:, None, None])).softmax(-1)
    assert (q[0, :, [0, 2, 3]] == 0).all() and (q[1, :, :3] > 0).all()
    logits = torch.zeros_like(q)
    logits[0, :, 1], logits[1, :, 3] = 10000, -10000
    logits.requires_grad_()
    batch = {"region_targets": q, "y": y}
    with pytest.raises(ValueError, match="underflowed"):
        comparison_loss("region_dkd", logits, batch)
    actual = comparison_loss("region_dkd", logits, {**batch, "region_tau": tau, "teacher_region_logits": raw})
    expected = _dkd_reference(logits.double(), raw.double(), q.double(), tau.double(), y)
    actual_grad = torch.autograd.grad(actual, logits)[0]
    expected_grad = torch.autograd.grad(expected, logits)[0]
    assert torch.isfinite(actual) and torch.isfinite(actual_grad).all()
    assert actual_grad[0, :, [0, 2, 3]].abs().sum() > 0
    torch.testing.assert_close(actual.double(), expected, rtol=1e-6, atol=1e-6)
    torch.testing.assert_close(actual_grad, expected_grad, rtol=1e-5, atol=1e-6)
