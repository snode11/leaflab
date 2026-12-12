"""Synthetic development evidence for the Stage 2 validation gate."""
from copy import deepcopy

import pytest
import torch

from tools import stage2_validation as check


def evidence():
    a = torch.tensor([[1.0, -120.0], [0.0, 2.0]])
    b = torch.tensor([[1.0, -130.0], [0.0, 3.0]])
    probs = (a.softmax(-1) + b.softmax(-1)) / 2
    row = check.probabilities(["a", "b"], torch.tensor([1, 1]), a, b, probs)
    assert list(row["zero_true"]) == ["a"] and row["zero_true"]["a"] < -120
    assert row["macro_recall"] == 0.5
    row.update(nonfinite_parameters=[], nonfinite_buffers=[], images=1000)
    return dict(same_inputs=True, loss_bit_equal=True, order_equal=True, same_failure=True,
                trigger_finite=True, trigger_view="raw", trigger_ids=["a"],
                loss={"total": 1.0}, raw=row, recal=deepcopy(row))


@pytest.mark.parametrize("view", ["raw", "recal"])
def test_only_verified_underflow_is_eligible(view):
    case = evidence()
    case["trigger_view"] = view
    assert check.decide(case) == "eligible_underflow"
    case["trigger_ids"] = ["b"]
    assert check.decide(case) == "unverified"


@pytest.mark.parametrize("field", ["order_equal", "loss_bit_equal", "same_inputs", "same_failure"])
def test_provenance_mismatch(field):
    case = evidence()
    case[field] = False
    assert check.decide(case) == "unverified"


@pytest.mark.parametrize("view", ["raw", "recal"])
@pytest.mark.parametrize("field,bad", [
    ("nonfinite_parameters", ["head.weight"]), ("nonfinite_buffers", ["bn.running_mean"]),
    ("logits_finite", False), ("probabilities_valid", False), ("logp64_finite", False),
])
def test_real_failure_stays_missing(view, field, bad):
    case = evidence()
    case[view][field] = bad
    assert check.decide(case) == "retain_missing"


def test_failed_batch_must_itself_be_finite():
    case = evidence()
    case["trigger_finite"] = False
    assert check.decide(case) == "retain_missing"


def test_incomplete_scan_or_nonfinite_loss_cannot_qualify():
    case = evidence()
    case["raw"]["images"] -= 1
    assert check.decide(case) == "unverified"
    case = evidence()
    case["loss"]["total"] = float("nan")
    assert check.decide(case) == "retain_missing"


def test_reject_wrong_freeze_before_reading_any_run(tmp_path):
    path = tmp_path / "frozen.json"
    path.write_text("{}")
    with pytest.raises(ValueError, match="freeze"):
        check.inventory(path, tmp_path / "runs", tmp_path / "release")


def test_scan_includes_both_heads_and_bn_buffers():
    class Pair(torch.nn.Module):
        def __init__(self):
            super().__init__()
            self.scale = torch.nn.Parameter(torch.tensor(1.0))
            self.bn = torch.nn.BatchNorm1d(2)

        def forward(self, views):
            return {"s_over": views[:, 0] * self.scale, "pooled": views[:, 1]}

    def fuse(out):
        return (out["s_over"].softmax(-1) + out["pooled"].softmax(-1)) / 2

    model = Pair()
    views = torch.tensor([[[0., -120.], [0., -125.]]])
    batches = [{"y": torch.tensor([1]), "image_ids": ["sample"], "views": views}]
    report = check.scan(model, batches, "cpu", fuse)
    assert report["logits_finite"] and report["logp64_finite"]
    assert list(report["zero_true"]) == ["sample"]
    model.bn.running_var[0] = float("inf")
    views[0, 1, 1] = float("-inf")
    report = check.scan(model, batches, "cpu", fuse)
    assert report["nonfinite_buffers"] == ["bn.running_var"]
    assert report["probabilities_valid"] and not report["logits_finite"]
