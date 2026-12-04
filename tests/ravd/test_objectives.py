from __future__ import annotations

import pytest
import torch

from experiments.ravd import baselines, losses, perms
from experiments.ravd.objectives import build_objective


DKD = {"alpha": 0.6, "beta": 2.1, "target_mode": "teacher_argmax_local", "warmup_epochs": 4}
FERKD = {"score_type": "true", "score_T": 1.3, "lower": 0.18, "calib_upper": 0.32, "upper": 0.8,
         "apply_to": "local", "epsilon": 0.12, "denominator": "kept"}
CASES = [(method, {}) for method in ("L", "A", "B", "Vmean", "Vfixed", "Vepoch", "weighted", "C", "M", "C_w")]
CASES += [("D", {"salt": "relative-fixture"}), ("dkd", DKD), ("ls", {"kd_weight": 1.8}),
          ("sdd", {"weight_mode": "label"}), ("ferkd", FERKD)]


@pytest.fixture
def inputs():
    generator = torch.Generator().manual_seed(43)

    def rand(*shape):
        return torch.randn(*shape, dtype=torch.float64, generator=generator)

    out = {"s_over": rand(3, 4).requires_grad_(), "s_det": rand(3, 9, 4).requires_grad_(),
           "pooled": rand(3, 4).requires_grad_(), "attention": rand(3, 9, 4).softmax(1)}
    batch = {"y": torch.tensor([1, 2, 0]), "t_glob": rand(3, 4), "t_views": rand(3, 10, 4),
             "image_ids": ["third", "first", "second"], "weights": rand(3, 9).exp()}
    return out, batch


def _reference(method, params, out, batch, epoch, a, b):
    over, det, pooled = out["s_over"], out["s_det"], out["pooled"]
    glob, views, y = batch["t_glob"], batch["t_views"], batch["y"]
    weights, ids = batch["weights"], batch["image_ids"]
    hard = losses.hard_loss(over, pooled, y)
    terms = {"H": hard.item()}
    if method == "L":
        return hard, terms
    base = losses.base_objective(glob, over, pooled, y)
    terms["K"] = losses.global_kd(glob, over, pooled).item()
    if method == "A":
        return base, terms
    args = (views, over, det)
    view_name = "V"
    if method == "dkd":
        targets = baselines.dkd_targets(y, views, params["target_mode"])
        view = baselines.dkd_view(*args, targets, params["alpha"], params["beta"],
                                  warmup=min(1, epoch / params["warmup_epochs"]))
        view_name = "dkd"
    elif method == "ls":
        view = baselines.ls_view(*args, kd_weight=params["kd_weight"])
        view_name = "ls"
    elif method == "sdd":
        view = baselines.sdd_view(*args, baselines.sdd_weights(views, y, params["weight_mode"]))
        view_name = "sdd"
    elif method == "ferkd":
        scores = baselines.ferkd_scores(views, y, params["score_type"], params["score_T"])
        plan = baselines.ferkd_plan(scores, params["lower"], params["calib_upper"], params["upper"],
                                    params["apply_to"])
        view = baselines.ferkd_view(*args, y, plan, params["epsilon"], denominator=params["denominator"])
        terms.update({name: (plan == state).sum().item()
                      for state, name in enumerate(("dropped", "calibrated", "kept"))})
        view_name = "ferkd"
    elif method == "Vmean":
        view = losses.view_kd(*args, local_targets=losses.mean_local_targets(views))
    elif method in ("Vfixed", "Vepoch"):
        mapping = (perms.cycle_table(ids, perms.SALT_VFIXED) if method == "Vfixed"
                   else perms.cycle_table(ids, perms.SALT_VEPOCH, epoch))
        view = losses.view_kd(*args, local_targets=losses.permuted_local_targets(views, torch.from_numpy(mapping)))
    elif method in ("weighted", "C_w"):
        view = losses.view_kd(*args, local_weights=weights)
    else:
        view = losses.view_kd(*args)
    terms[view_name] = view.item()
    total = base + a * view
    if method == "D":
        mapping = torch.from_numpy(perms.cycle_table(ids, params["salt"], epoch))
        ret = losses.relative_kd(*args, mapping=mapping)
    elif method == "M":
        ret = losses.relative_kd(*args, mean=True)
    elif method == "C_w":
        ret = losses.relative_kd(*args, local_weights=weights)
    elif method == "C":
        ret = losses.relative_kd(*args)
    else:
        return total, terms
    terms["R"] = ret.item()
    return total + b * ret, terms


@pytest.mark.parametrize(("method", "params"), CASES)
def test_method_matches_direct_losses_components_and_gradients(inputs, method, params):
    out, batch = inputs
    objective = build_objective(method, params, 1.7, 0.43)
    for epoch in (2, 6):
        total, terms = objective(out, batch, epoch)
        expected, expected_terms = _reference(method, params, out, batch, epoch, 1.7, 0.43)
        assert torch.equal(total, expected)
        assert terms == expected_terms
        assert all(isinstance(value, float) for value in terms.values())
        tensors = (out["s_over"], out["pooled"], out["s_det"])
        grads = torch.autograd.grad(total, tensors, allow_unused=True)
        reference = torch.autograd.grad(expected, tensors, allow_unused=True)
        for grad, direct in zip(grads, reference):
            if direct is None:
                assert grad is None
            else:
                assert torch.equal(grad, direct)


@pytest.mark.parametrize("weight", [0.25, 0.5])
def test_single_view_global_kd_weight(inputs, weight):
    out, batch = inputs
    logits = out["s_over"]
    target = (batch["t_glob"] / 4).softmax(-1)
    hard = torch.nn.functional.cross_entropy(logits, batch["y"])
    kd = 16 * torch.nn.functional.kl_div((logits / 4).log_softmax(-1), target, reduction="batchmean")
    expected = (1 - weight) * hard + weight * kd
    objective = build_objective("A", {"kd_weight": weight}, 0, 0)
    actual, _ = objective({"s_over": logits, "pooled": logits}, batch, 1)
    torch.testing.assert_close(actual, expected)
    torch.testing.assert_close(torch.autograd.grad(actual, logits)[0], torch.autograd.grad(expected, logits)[0])


def test_fixed_and_epoch_mappings_are_keyed_by_image(inputs, monkeypatch):
    out, batch = inputs
    seen = []
    original = losses.permuted_local_targets

    def trace(views, mapping):
        seen.append(mapping.clone())
        return original(views, mapping)

    monkeypatch.setattr(losses, "permuted_local_targets", trace)
    for method in ("Vfixed", "Vepoch"):
        objective = build_objective(method, {}, 1, 1)
        for epoch in (1, 2):
            objective(out, batch, epoch)
    assert torch.equal(seen[0], seen[1]) and not torch.equal(seen[2], seen[3])
    ids = batch["image_ids"]
    assert torch.equal(seen[0], torch.from_numpy(perms.cycle_table(ids, perms.SALT_VFIXED)))
    for epoch, mapping in enumerate(seen[2:], 1):
        assert torch.equal(mapping, torch.from_numpy(perms.cycle_table(ids, perms.SALT_VEPOCH, epoch)))


@pytest.mark.parametrize(("method", "params"), [("A", {}), ("dkd", DKD)])
def test_method_rejects_unknown_and_each_missing_parameter(method, params):
    with pytest.raises(ValueError, match="unknown"):
        build_objective(method, {**params, "unexpected": 1}, 1, 1)
    for key in params:
        with pytest.raises(ValueError, match=key):
            build_objective(method, {k: v for k, v in params.items() if k != key}, 1, 1)


def test_unknown_method_non_dict_and_undefined_warmup():
    with pytest.raises(ValueError, match="unknown method"):
        build_objective("typo", {}, 1, 1)
    with pytest.raises(ValueError, match="dict"):
        build_objective("A", [], 1, 1)
    with pytest.raises(ValueError, match="warmup_epochs"):
        build_objective("dkd", {**DKD, "warmup_epochs": 0}, 1, 1)


@pytest.mark.parametrize("value", [0, 2, True, None, float("nan")])
def test_ferkd_rejects_invalid_calibration_temperature(value):
    with pytest.raises(ValueError, match="calib_T"):
        build_objective("ferkd", {**FERKD, "calib_T": value}, 1, 1)


@pytest.mark.parametrize("value", [0, -1, True, None, float("inf"), float("nan")])
def test_ls_rejects_invalid_temperature(value):
    with pytest.raises(ValueError, match="finite positive"):
        build_objective("ls", {"kd_weight": 9, "T": value}, 1, 1)


def test_ls_objective_uses_requested_temperature(inputs):
    out, batch = inputs
    _, terms = build_objective("ls", {"kd_weight": 9, "T": 2}, 1, 1)(out, batch, 1)
    direct = baselines.ls_view(batch["t_views"], out["s_over"], out["s_det"], T=2, kd_weight=9)
    assert terms["ls"] == direct.item()
