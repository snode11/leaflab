"""Parameter counts and forward MACs per original photograph for RAVD students."""
from __future__ import annotations

from collections.abc import Iterable, Sequence
from contextlib import ExitStack
import math
from numbers import Integral, Real

import torch
from torch import nn

from .losses import N_VIEWS
from .students import SingleViewStudent, ViewStudent


_EXCLUDED_OPS = (
    "bias additions", "batch normalization", "activations", "pooling",
    "SE channel scaling", "residual additions", "attention weighting and reductions",
    "softmax and probability fusion", "data preprocessing",
)


def count_params(model: nn.Module) -> dict[str, int]:
    """Count distinct parameter elements, including frozen parameters in the total."""
    return {"total": sum(p.numel() for p in model.parameters()),
            "trainable": sum(p.numel() for p in model.parameters() if p.requires_grad)}


def count_macs(model: nn.Module, example_input: torch.Tensor) -> dict:
    """Count one multiply-accumulate as one MAC on the first example in a batch.

    Eval-mode forward hooks count every call to a Conv2d or Linear module.
    Each convolution output element uses (in_channels / groups) * kH * kW
    MACs. Each linear output element uses in_features MACs, including every
    view and spatial position. SE convolutions are included. Biases, BN,
    activations, pooling, elementwise SE and attention, residual sums, softmax,
    preprocessing and other operations outside these modules are excluded.
    The result contains the total, totals by module type, and the exclusions.
    """
    if example_input.ndim == 0 or example_input.shape[0] == 0:
        raise ValueError("example_input must have a nonempty batch dimension")
    by_type = {"Conv2d": 0, "Linear": 0}

    def count(module, _inputs, output):
        if isinstance(module, nn.Conv2d):
            kh, kw = module.kernel_size
            by_type["Conv2d"] += output.numel() * (module.in_channels // module.groups) * kh * kw
        else:
            by_type["Linear"] += output.numel() * module.in_features

    modes = [(module, module.training) for module in model.modules()]
    try:
        with ExitStack() as hooks, torch.inference_mode():
            for module, _ in modes:
                if isinstance(module, (nn.Conv2d, nn.Linear)):
                    hooks.enter_context(module.register_forward_hook(count))
            model.eval()
            model(example_input[:1])
    finally:
        for module, training in modes:
            module.training = training
    return {"total": sum(by_type.values()), "by_type": by_type, "excluded_ops": list(_EXCLUDED_OPS)}


def ten_view_macs(num_classes: int, backbone: str, trainable_stages: Sequence[str] | None = None) -> int:
    """Count ten 224px encoder passes, the overview head and nine local head evaluations.

    Profiling ResNet-18 with no stage selection uses a frozen encoder. Its
    forward graph is identical for every selection of trainable stages.
    """
    if backbone == "resnet18" and trainable_stages is None:
        trainable_stages = ()
    with torch.random.fork_rng(devices=[]):
        student = ViewStudent(num_classes, backbone, trainable_stages=trainable_stages)
    return count_macs(student, torch.zeros(1, N_VIEWS, 3, 224, 224))["total"]


def match_resolution(single_backbone: str, num_classes: int, target_macs: int | float,
                     candidates: Iterable[int] = range(96, 641, 32)) -> dict:
    """Measure each distinct side length and return an ascending, JSON-serializable table.

    relative_diff is abs(macs - target_macs) / target_macs. Equal absolute
    differences select the smaller resolution. The freeze range has no effect
    on forward MACs, so profiling uses a fully trainable encoder in eval mode.
    """
    if isinstance(target_macs, bool) or not isinstance(target_macs, Real) or not 0 < target_macs < math.inf:
        raise ValueError("target_macs must be positive and finite")
    target = int(target_macs) if isinstance(target_macs, Integral) else float(target_macs)
    sizes = list(candidates)
    if not sizes or any(isinstance(r, bool) or not isinstance(r, Integral) or r < 1 for r in sizes):
        raise ValueError("candidates must contain positive integer resolutions")
    with torch.random.fork_rng(devices=[]):
        student = SingleViewStudent(num_classes, single_backbone, trainable_stages=0)
    table = []
    for size in sorted(set(map(int, sizes))):
        macs = count_macs(student, torch.zeros(1, 1, 3, size, size))["total"]
        table.append({"resolution": size, "macs": macs, "relative_diff": abs(macs - target) / target})
    best = min(table, key=lambda row: (abs(row["macs"] - target), row["resolution"]))
    return {"target_macs": target, **best, "candidates": table}
