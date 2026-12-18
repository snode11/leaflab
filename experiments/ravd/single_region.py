"""Training-only region readouts and soft targets for single-view students."""
from __future__ import annotations

import torch

from . import losses, perms
from .students import SingleViewStudent


REPLAY_METHODS = frozenset(("crop_replay", "crop_replay_vfixed"))
G9 = "region_uniform_global"
REGION_UNIFORM_VFIXED = "region_uniform_vfixed"
REGION_UNIFORM_DONOR = "region_uniform_donor"
REGION_UNIFORM_CLASS_MEAN = "region_uniform_class_mean"
REGION_UNIFORM_CLASS_MEAN_PERM = "region_uniform_class_mean_perm"
REGION_UNIFORM_CLASS_MEAN_FLAT = "region_uniform_class_mean_flat"
CLASS_MEAN_KINDS = {
    REGION_UNIFORM_CLASS_MEAN: "crop_class_mean",
    REGION_UNIFORM_CLASS_MEAN_PERM: "crop_class_mean_perm",
    REGION_UNIFORM_CLASS_MEAN_FLAT: "crop_class_mean_flat",
}
_IN_LOSS_VFIXED = frozenset(("region_vfixed", "crop_replay_vfixed"))
MATCHED_METHOD = {
    G9: "region_uniform",
    "region_vfixed": "region_uniform",
    "crop_replay_vfixed": "crop_replay",
    REGION_UNIFORM_VFIXED: "region_uniform",
    REGION_UNIFORM_DONOR: "region_uniform",
    **dict.fromkeys(CLASS_MEAN_KINDS, "region_uniform"),
}

AUXILIARY_METHODS = frozenset({
    "region_uniform", "region_vfixed", REGION_UNIFORM_VFIXED, REGION_UNIFORM_DONOR,
    G9, *CLASS_MEAN_KINDS, "patch_region", *REPLAY_METHODS, "whole_ensemble",
})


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
    return area_pool(features, region_boxes)


def area_pool(features: torch.Tensor, boxes: torch.Tensor) -> torch.Tensor:
    """Area-average BCHW features into (B, R, C) for any R nonempty normalized half-open boxes."""
    dtype = torch.promote_types(features.dtype, torch.float32)
    boxes = boxes.detach().to(device=features.device, dtype=dtype)
    if (boxes.ndim != 3 or boxes.shape[0] != features.shape[0] or boxes.shape[-1] != 4
            or not ((boxes >= 0).all() & (boxes <= 1).all() & (boxes[..., 2:] > boxes[..., :2]).all())):
        raise ValueError("region_boxes must be nonempty normalized rectangles inside the image")

    left, top, right, bottom = boxes.unbind(-1)
    height, width = features.shape[-2:]
    x = _cell_overlap(left, right, width)
    y = _cell_overlap(top, bottom, height)
    area = (y.unsqueeze(-1) * x.unsqueeze(-2)).flatten(2)
    weights = area / area.sum(dim=-1, keepdim=True)
    cells = features.to(dtype).flatten(2).transpose(1, 2)
    return torch.bmm(weights, cells).to(features.dtype)


def _target_kl(method, logits, targets, batch):
    if targets.shape != logits.shape:
        raise ValueError(f"{method} expects targets with shape {tuple(logits.shape)}")
    if method in _IN_LOSS_VFIXED:
        if len(batch["image_ids"]) != len(logits):
            raise ValueError("a fixed mismatch requires one image ID per overview")
        mapping = perms.cycle_table(batch["image_ids"], perms.SALT_VFIXED)
        index = torch.as_tensor(mapping, device=targets.device).unsqueeze(-1).expand_as(targets)
        targets = targets.gather(1, index)
    kl = losses.kl_from_probs(targets.detach(), logits, losses.TEMPERATURE)
    return losses.TEMPERATURE ** 2 * kl.mean()


def replay_loss(model, batch, method="crop_replay", *, overview=None, hard=False, freeze_crop_bn: bool = False,
                crop_bn_mode="frozen"):
    """Use the supplied overview when a regional readout already encoded the whole image."""
    if crop_bn_mode not in ("frozen", "batch_stats", "train_update"):
        raise ValueError(f"unsupported crop_bn_mode {crop_bn_mode!r}")
    train_crop_bn = crop_bn_mode != "frozen"
    if train_crop_bn and freeze_crop_bn:
        raise ValueError(f"freeze_crop_bn cannot be combined with crop_bn_mode={crop_bn_mode!r}")
    if train_crop_bn and not model.training:
        raise ValueError(f"crop_bn_mode={crop_bn_mode!r} requires model.training=True")
    if crop_bn_mode == "train_update" and getattr(model, "freeze_bn", True):
        raise ValueError("crop_bn_mode='train_update' requires freeze_bn=False")
    crops, views = batch["crop_views"], batch["views"]
    if (crops.ndim != 5 or crops.shape[:3] != (len(views), losses.N_LOCAL, views.shape[2])
            or not crops.shape[-1] == crops.shape[-2] >= 1):
        raise ValueError("crop_views must contain nine square nonempty crops per overview")
    batched_crops = overview is None
    if batched_crops:
        overview = model(views)
    crop_bns = []
    if train_crop_bn or freeze_crop_bn or (model.training and not getattr(model, "freeze_bn", True)):
        crop_bns = [(m, m.training, m.track_running_stats) for m in model.modules()
                    if isinstance(m, torch.nn.modules.batchnorm._BatchNorm)]
    try:
        for bn, _, _ in crop_bns:
            bn.train(train_crop_bn)
            if crop_bn_mode == "batch_stats":
                # Training BN passes no running buffers to the kernel when tracking is disabled.
                bn.track_running_stats = False
        if batched_crops:
            logits = model(crops.flatten(0, 1).unsqueeze(1))["s_over"].unflatten(0, (len(views), losses.N_LOCAL))
        else:
            logits = torch.stack([model(crop.unsqueeze(1))["s_over"] for crop in crops.unbind(1)], dim=1)
    finally:
        for bn, training, tracking in crop_bns:
            bn.track_running_stats = tracking
            bn.train(training)
    if hard:
        labels = batch["y"][:, None].expand(-1, losses.N_LOCAL)
        return overview, torch.nn.functional.cross_entropy(logits.flatten(0, 1), labels.flatten())
    return overview, _target_kl(method, logits, batch["region_targets"], batch)


def auxiliary_loss(model: SingleViewStudent, batch: dict, method: str, *, crop_bn_mode="frozen") -> tuple[dict, torch.Tensor]:
    """Return deployment logits and mean T² KL from fixed, temperature-calibrated probability targets.

    G9 broadcasts the global KD distribution. Other region methods read nine row-major targets. For patch_region these are supplied by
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
        return replay_loss(model, batch, method, crop_bn_mode=crop_bn_mode)
    else:
        out, features = model.forward_with_features(views)
        logits = model.overview_head(pool_regions(features, batch["region_boxes"]))
        if method == G9:
            q = torch.softmax(batch["t_glob"].detach() / losses.TEMPERATURE, -1)
            targets = q[:, None, :].expand(-1, losses.N_LOCAL, -1)
        else:
            targets = batch["region_targets"]

    return out, _target_kl(method, logits, targets, batch)
