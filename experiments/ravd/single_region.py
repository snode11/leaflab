"""Training-only region readouts and soft targets for single-view students."""
from __future__ import annotations

import torch

from . import losses, perms
from .students import SingleViewStudent


REPLAY_METHODS = frozenset(("crop_replay", "crop_replay_vfixed"))
MATCHED_METHOD = {"region_vfixed": "region_uniform", "crop_replay_vfixed": "crop_replay"}

AUXILIARY_METHODS = frozenset({"region_uniform", "region_vfixed", "patch_region",
                               *REPLAY_METHODS, "whole_ensemble"})


def _cell_overlap(low: torch.Tensor, high: torch.Tensor, cells: int) -> torch.Tensor:
    edges = torch.arange(cells + 1, device=low.device, dtype=low.dtype)
    left = torch.maximum((low * cells).unsqueeze(-1), edges[:-1])
    right = torch.minimum((high * cells).unsqueeze(-1), edges[1:])
    return (right - left).clamp_min(0)


def pool_regions(features: torch.Tensor, region_boxes: torch.Tensor) -> torch.Tensor:
    """Area-average BCHW features into (B, 9, C) for normalized half-open (left, top, right, bottom) boxes."""
    if features.ndim != 4 or min(features.shape[-2:]) < 1 or not features.is_floating_point():
        raise ValueError("expected floating BCHW features with a nonempty spatial grid")
    if region_boxes.shape != (features.shape[0], losses.N_LOCAL, 4):
        raise ValueError("region_boxes must have shape (B, 9, 4)")
    dtype = torch.promote_types(features.dtype, torch.float32)
    boxes = region_boxes.detach().to(device=features.device, dtype=dtype)
    if not ((boxes >= 0).all() & (boxes <= 1).all() & (boxes[..., 2:] > boxes[..., :2]).all()):
        raise ValueError("region_boxes must be nonempty normalized rectangles inside the image")

    left, top, right, bottom = boxes.unbind(-1)
    height, width = features.shape[-2:]
    x = _cell_overlap(left, right, width)
    y = _cell_overlap(top, bottom, height)
    area = (y.unsqueeze(-1) * x.unsqueeze(-2)).flatten(2)
    weights = area / area.sum(dim=-1, keepdim=True)
    cells = features.to(dtype).flatten(2).transpose(1, 2)
    return torch.bmm(weights, cells).to(features.dtype)


def auxiliary_loss(model: SingleViewStudent, batch: dict, method: str) -> tuple[dict, torch.Tensor]:
    """Return deployment logits and mean T² KL from fixed, temperature-calibrated probability targets.

    Region methods read nine row-major region_targets. For patch_region these are supplied by
    the teacher patch-token head. Each distillation target already includes the KD temperature.
    """
    if method not in AUXILIARY_METHODS:
        raise ValueError(f"unknown single-view auxiliary method {method!r}")
    views = batch["views"]
    if method == "whole_ensemble":
        out = model(views)
        logits = out["s_over"]
        targets = batch["ensemble_targets"]
    elif method in REPLAY_METHODS:
        crops = batch["crop_views"]
        if crops.shape != (views.shape[0], losses.N_LOCAL, *views.shape[2:]):
            raise ValueError("crop_views must contain nine real crops at the overview resolution")
        out = model(views)
        crop_logits = model(crops.flatten(0, 1).unsqueeze(1))["s_over"]
        logits = crop_logits.unflatten(0, (views.shape[0], losses.N_LOCAL))
        targets = batch["region_targets"]
    else:
        out, features = model.forward_with_features(views)
        logits = model.overview_head(pool_regions(features, batch["region_boxes"]))
        targets = batch["region_targets"]

    if targets.shape != logits.shape:
        raise ValueError(f"{method} expects targets with shape {tuple(logits.shape)}")
    if method in MATCHED_METHOD:
        if len(batch["image_ids"]) != views.shape[0]:
            raise ValueError("a fixed mismatch requires one image ID per overview")
        mapping = perms.cycle_table(batch["image_ids"], perms.SALT_VFIXED)
        index = torch.as_tensor(mapping, device=targets.device).unsqueeze(-1).expand_as(targets)
        targets = targets.gather(1, index)
    kl = losses.kl_from_probs(targets.detach(), logits, losses.TEMPERATURE)
    return out, losses.TEMPERATURE ** 2 * kl.mean()
