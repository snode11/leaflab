"""Auxiliary comparisons on nine spatial readouts of a single-image student."""
from __future__ import annotations

import torch
import torch.nn.functional as F

from . import baselines, losses


COMPARISON_METHODS = frozenset(("region_sdd", "region_ckd", "region_dkd"))
EDGE_PAIRS = (tuple((j, j + 1) for j in (0, 1, 3, 4, 6, 7))
              + tuple((j, j + 3) for j in range(6)))


def edge_geometry(boxes: torch.Tensor) -> tuple[torch.Tensor, ...]:
    """Endpoints, exclusive strips and validity for six rightward then six downward grid edges.

    The nine row-major boxes have normalized, half-open xyxy coordinates in the oriented image.
    A valid edge has positive exclusive area at both endpoints.
    """
    if boxes.ndim != 3 or boxes.shape[1:] != (losses.N_LOCAL, 4):
        raise ValueError("region_boxes must have shape (B, 9, 4)")
    boxes = boxes.detach()
    if not ((boxes >= 0).all() & (boxes <= 1).all() & (boxes[..., 2:] > boxes[..., :2]).all()):
        raise ValueError("region_boxes must be nonempty normalized rectangles inside the image")

    j, k = torch.as_tensor(EDGE_PAIRS, dtype=torch.long, device=boxes.device).unbind(1)
    a, b = boxes[:, j], boxes[:, k]
    strip_a, strip_b = a.clone(), b.clone()
    strip_a[:, :6, 2], strip_b[:, :6, 0] = b[:, :6, 0], a[:, :6, 2]
    strip_a[:, 6:, 3], strip_b[:, 6:, 1] = b[:, 6:, 1], a[:, 6:, 3]
    valid = ((strip_a[..., 2:] > strip_a[..., :2]) & (strip_b[..., 2:] > strip_b[..., :2])).all(-1)
    return j, k, strip_a, strip_b, valid


def _region_tensor(batch, name, logits):
    tensor = batch[name].detach()
    if tensor.shape != logits.shape:
        raise ValueError(f"{name} must have shape {tuple(logits.shape)}")
    return tensor


def _regional_dkd(logits, q, y, batch):
    temperature = losses.TEMPERATURE
    index = y.long()[:, None, None].expand(-1, losses.N_LOCAL, 1)
    mask = torch.arange(logits.shape[-1], device=logits.device) == index
    q_other = q.masked_fill(mask, 0)
    other_mass = q_other.sum(-1, keepdim=True)
    q_binary = torch.cat((q.gather(-1, index), other_mass), dim=-1)
    log_p_binary, log_p_other = losses._decoupled_log_probs(logits / temperature, index, mask)

    if "region_tau" in batch:
        tau = batch["region_tau"].detach()
        if tau.shape != y.shape or not (torch.isfinite(tau) & (tau > 0)).all():
            raise ValueError("region_tau must contain one positive finite temperature per image")
        raw = _region_tensor(batch, "teacher_region_logits", logits)
        # Mask before softmax to retain the conditional distribution even if q_y rounded to 1.
        scaled = raw / (temperature * tau.to(raw.dtype)[:, None, None])
        q_conditional = scaled.masked_fill(mask, -torch.inf).softmax(-1)
    else:
        if (other_mass <= 0).any():
            raise ValueError("underflowed non-target mass requires teacher_region_logits and region_tau")
        q_conditional = q_other / other_mass

    true_kl = F.kl_div(log_p_binary, q_binary, reduction="none").sum(-1)
    other_kl = F.kl_div(log_p_other.masked_fill(mask, 0), q_conditional, reduction="none").sum(-1)
    return temperature ** 2 * (true_kl + other_kl).mean()


def comparison_loss(method: str, logits: torch.Tensor, batch: dict) -> torch.Tensor:
    """Return an unscaled auxiliary loss for shared-head logits of shape (B, 9, C)."""
    if method not in COMPARISON_METHODS:
        raise ValueError(f"unknown single-image regional comparison {method!r}")
    if logits.ndim != 3 or logits.shape[1] != losses.N_LOCAL or logits.shape[0] < 1 or logits.shape[2] < 2:
        raise ValueError("expected regional student logits with shape (B, 9, C), B > 0 and C >= 2")
    if method == "region_ckd":
        teacher = _region_tensor(batch, "teacher_region_logits", logits)
        if batch["region_boxes"].shape != (*logits.shape[:2], 4):
            raise ValueError("region_boxes must match the batch and region dimensions of the logits")
        j, k, _, _, valid = edge_geometry(batch["region_boxes"])
        delta = (logits[:, j] - logits[:, k]) - (teacher[:, j] - teacher[:, k])
        edge_mse = delta.masked_fill(~valid.unsqueeze(-1), 0).square().mean(-1)
        return (edge_mse.sum(-1) / valid.sum(-1).clamp_min(1)).mean()

    q = _region_tensor(batch, "region_targets", logits)
    y = batch["y"]
    if y.shape != (len(logits),):
        raise ValueError("expected one image label per example")
    if method == "region_dkd":
        return _regional_dkd(logits, q, y, batch)

    overview = batch["teacher_overview_logits"].detach()
    if overview.shape != (len(logits), logits.shape[-1]):
        raise ValueError("teacher_overview_logits must have shape (B, C)")
    teacher = _region_tensor(batch, "teacher_region_logits", logits)
    weights = baselines.sdd_weights(torch.cat((overview[:, None], teacher), 1), y, "label")[:, 1:]
    kl = losses.kl_from_probs(q, logits, losses.TEMPERATURE)
    return losses.TEMPERATURE ** 2 * (weights * kl).mean()
