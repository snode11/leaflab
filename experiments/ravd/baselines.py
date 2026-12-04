"""Per-view distillation terms for one overview and nine aligned crops."""
from __future__ import annotations

import torch

from .losses import N_VIEWS, TEMPERATURE, kl_from_probs, view_probs


def _student_views(s_over: torch.Tensor, s_det: torch.Tensor) -> torch.Tensor:
    return torch.cat((s_over[:, None], s_det), dim=1)


def _binary_logits(scaled: torch.Tensor, index: torch.Tensor, mask: torch.Tensor) -> torch.Tensor:
    """Two logits whose softmax gives the target and total non-target probabilities."""
    other = scaled.masked_fill(mask, -torch.inf).logsumexp(dim=-1, keepdim=True)
    return torch.cat((scaled.gather(-1, index), other), dim=-1)


def dkd_pair(t: torch.Tensor, s: torch.Tensor, target: torch.Tensor,
             alpha: float | torch.Tensor, beta: float | torch.Tensor, T: float) -> torch.Tensor:
    """Return one DKD loss per row, with scalar or row-wise fixed coefficients."""
    t_scaled, s_scaled = t.detach() / T, s / T
    index = target.long().unsqueeze(-1)
    mask = torch.arange(t.shape[-1], device=t.device) == index

    binary_t = _binary_logits(t_scaled, index, mask).softmax(dim=-1)
    tckd = kl_from_probs(binary_t, _binary_logits(s_scaled, index, mask), 1.0)

    penalty = 1000 * mask
    non_target_t = (t_scaled - penalty).softmax(dim=-1)
    nckd = kl_from_probs(non_target_t, s_scaled - penalty, 1.0)
    if isinstance(alpha, torch.Tensor):
        alpha = alpha.detach()
    if isinstance(beta, torch.Tensor):
        beta = beta.detach()
    return T**2 * (alpha * tckd + beta * nckd)


def dkd_targets(y: torch.Tensor, t_views: torch.Tensor, mode: str) -> torch.Tensor:
    """Return the DKD target class for each photograph and view."""
    overview = y.long()[:, None]
    if mode == "image_label":
        return overview.expand(-1, N_VIEWS)
    if mode == "teacher_argmax_local":
        local = t_views.detach()[:, 1:].argmax(dim=-1)
        return torch.cat((overview, local), dim=1)
    raise ValueError(f"unknown DKD target mode {mode!r}")


def dkd_view(t_views: torch.Tensor, s_over: torch.Tensor, s_det: torch.Tensor,
             targets: torch.Tensor, alpha: float, beta: float, T: float = TEMPERATURE,
             warmup: float = 1.0) -> torch.Tensor:
    """Average the per-view DKD losses with the supplied warmup multiplier."""
    per_view = dkd_pair(t_views, _student_views(s_over, s_det), targets, alpha, beta, T)
    return warmup * per_view.mean()


def zscore(x: torch.Tensor) -> torch.Tensor:
    """Standardize each class vector using its sample standard deviation."""
    return (x - x.mean(dim=-1, keepdim=True)) / (x.std(dim=-1, keepdim=True) + 1e-7)


def ls_view(t_views: torch.Tensor, s_over: torch.Tensor, s_det: torch.Tensor,
            T: float = TEMPERATURE, kd_weight: float = 1.0) -> torch.Tensor:
    """Weighted KD between independently standardized teacher and student views."""
    q = view_probs(zscore(t_views.detach()), T)
    s = zscore(_student_views(s_over, s_det))
    return kd_weight * T**2 * kl_from_probs(q, s, T).mean()


def sdd_weights(t_views: torch.Tensor, y: torch.Tensor, mode: str) -> torch.Tensor:
    """Assign weights 1 or 2 by comparing each teacher view with its overview."""
    predictions = t_views.detach().argmax(dim=-1)
    if mode == "label":
        groups = predictions == y[:, None]
    elif mode == "prediction":
        groups = predictions
    else:
        raise ValueError(f"unknown SDD weight mode {mode!r}")
    return 1 + (groups != groups[:, :1]).to(t_views.dtype)


def sdd_view(t_views: torch.Tensor, s_over: torch.Tensor, s_det: torch.Tensor,
             weights: torch.Tensor, T: float = TEMPERATURE) -> torch.Tensor:
    """Weighted sum of per-view KD divided by the number of images and views."""
    kl = kl_from_probs(view_probs(t_views, T), _student_views(s_over, s_det), T)
    return T**2 * (weights.detach() * kl).mean()


def ferkd_scores(t_views: torch.Tensor, y: torch.Tensor, score_type: str,
                 score_T: float = 1.0) -> torch.Tensor:
    """Teacher confidence per view at the scoring temperature."""
    probs = view_probs(t_views, score_T)
    if score_type == "max":
        return probs.amax(dim=-1)
    if score_type == "true":
        index = y.long()[:, None, None].expand(-1, probs.shape[1], 1)
        return probs.gather(-1, index).squeeze(-1)
    raise ValueError(f"unknown FerKD score type {score_type!r}")


def ferkd_plan(scores: torch.Tensor, lower: float = 0.15, calib_upper: float = 0.30,
               upper: float = 0.95, apply_to: str = "local") -> torch.Tensor:
    """Assign each view to drop (0), calibrate (1), or retain its teacher (2)."""
    if not lower <= calib_upper <= upper:
        raise ValueError("expected lower <= calib_upper <= upper")
    calibrate = (scores >= lower) & (scores <= calib_upper)
    retain = (scores > calib_upper) & (scores <= upper)
    plan = calibrate.long() + 2 * retain.long()
    if apply_to == "local":
        plan[:, 0] = 2
    elif apply_to != "all":
        raise ValueError(f"unknown FerKD view selection {apply_to!r}")
    return plan


def calibrated_target(y: torch.Tensor, num_classes: int, epsilon: float | torch.Tensor) -> torch.Tensor:
    """Assign 1-epsilon to the true class and spread epsilon over the other classes."""
    if num_classes < 2:
        raise ValueError("calibration requires at least two classes")
    if not 0 <= epsilon <= 1:
        raise ValueError("epsilon must be in [0, 1]")
    classes = torch.arange(num_classes, device=y.device)
    return torch.where(classes == y[:, None], 1.0 - epsilon, epsilon / (num_classes - 1))


def _validate_calib_T(value: float) -> None:
    if type(value) not in (float, int) or value != 1:
        raise ValueError("calib_T must be 1")


def ferkd_view(t_views: torch.Tensor, s_over: torch.Tensor, s_det: torch.Tensor,
               y: torch.Tensor, plan: torch.Tensor, epsilon: float, T: float = TEMPERATURE,
               denominator: str = "fixed10", *, calib_T: float | None = None) -> torch.Tensor:
    """Use T²-scaled KD for retained views. calib_T=1 gives smoothed labels unit-temperature KL."""
    return ferkd_prob_view(view_probs(t_views, T), _student_views(s_over, s_det), y, plan, epsilon, T,
                           denominator, calib_T=calib_T)


def ferkd_prob_view(q: torch.Tensor, s: torch.Tensor, y: torch.Tensor, plan: torch.Tensor, epsilon: float,
                    T: float = TEMPERATURE, denominator: str = "fixed10", *,
                    calib_T: float | None = None) -> torch.Tensor:
    """FerKD loss for fixed probability targets q (B, V, C) at temperature T and student logits s (B, V, C)."""
    calibrated = calibrated_target(y, q.shape[-1], q.new_tensor(epsilon))
    calibrate = plan == 1
    active = plan != 0
    if denominator == "fixed10":
        divisor = N_VIEWS
    elif denominator == "kept":
        divisor = active.sum(dim=1).clamp_min(1)
    else:
        raise ValueError(f"unknown FerKD denominator {denominator!r}")

    if calib_T is None:
        q = torch.where(calibrate.unsqueeze(-1), calibrated[:, None], q)
        active_kl = kl_from_probs(q[active], s[active], T)
        per_image = active_kl.new_zeros(plan.shape).masked_scatter(active, active_kl).sum(dim=1)
        return T**2 * (per_image / divisor).mean()

    _validate_calib_T(calib_T)
    retain = plan == 2
    retained_kl = T**2 * kl_from_probs(q[retain], s[retain], T)
    targets = calibrated[:, None].expand_as(q)[calibrate]
    calibrated_kl = kl_from_probs(targets, s[calibrate], calib_T)
    per_view = retained_kl.new_zeros(plan.shape).masked_scatter(retain, retained_kl)
    per_view = per_view.masked_scatter(calibrate, calibrated_kl)
    return (per_view.sum(dim=1) / divisor).mean()


def ferkd_stats(plan: torch.Tensor) -> dict[str, int]:
    """Count each state across the batch. The kept count covers teacher targets only."""
    dropped, calibrated, kept = torch.bincount(plan.flatten(), minlength=3).tolist()
    return {"dropped": dropped, "calibrated": calibrated, "kept": kept}
