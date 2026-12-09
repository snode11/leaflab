"""Training objectives for ten-view distillation.

View index 0 is the overview and indices 1..9 are the grid crops. Teacher
tensors are treated as constants. Every KL term sums over classes, averages
over photographs and carries an explicit T**2 factor.

Shapes (B photographs, C classes):
    s_over  (B, C)     student overview logits s_0
    s_det   (B, 9, C)  student per-crop logits s_1..s_9 (before attention pooling)
    pooled  (B, C)     student attention-pooled detail logits b
    t_glob  (B, C)     centre-crop teacher logits (global target)
    t_views (B, 10, C) aligned teacher logits t_0..t_9
"""
from __future__ import annotations

import math

import torch
import torch.nn.functional as F

TEMPERATURE = 4.0
HARD_COEF = 0.75
GLOBAL_COEF = 0.25
N_LOCAL = 9
N_VIEWS = 10


def fused_log_probs(s_over: torch.Tensor, pooled: torch.Tensor) -> torch.Tensor:
    """log of p = (softmax(s_0) + softmax(b)) / 2, computed without averaging logits."""
    return torch.logaddexp(F.log_softmax(s_over, -1), F.log_softmax(pooled, -1)) - math.log(2.0)


def hard_loss(s_over: torch.Tensor, pooled: torch.Tensor, y: torch.Tensor, *,
              label_smoothing: float = 0.0) -> torch.Tensor:
    """Mean cross-entropy of the overview and pooled logits with optional label smoothing."""
    return 0.5 * (F.cross_entropy(s_over, y, label_smoothing=label_smoothing)
                  + F.cross_entropy(pooled, y, label_smoothing=label_smoothing))


def kl_from_probs(q: torch.Tensor, s_logits: torch.Tensor, T: float) -> torch.Tensor:
    """Row-wise KL(q || softmax(s/T)), summed over the last axis. q may contain zeros."""
    log_p = F.log_softmax(s_logits / T, -1)
    return (torch.xlogy(q, q) - q * log_p).sum(-1)


def global_kd(t_glob, s_over, pooled, T: float = TEMPERATURE) -> torch.Tensor:
    """K = T^2 KL(softmax(t^g/T) || softmax(log p / T)), averaged over photographs."""
    q = F.softmax(t_glob.detach() / T, -1)
    return T * T * kl_from_probs(q, fused_log_probs(s_over, pooled), T).mean()


def base_objective(t_glob, s_over, pooled, y, T: float = TEMPERATURE) -> torch.Tensor:
    """G = 0.75 H + 0.25 K. Auxiliary terms are added on top without renormalising."""
    return HARD_COEF * hard_loss(s_over, pooled, y) + GLOBAL_COEF * global_kd(t_glob, s_over, pooled, T)


def view_probs(t_views: torch.Tensor, T: float = TEMPERATURE) -> torch.Tensor:
    """Teacher view distributions q_j = softmax(t_j / T), shape (B, 10, C)."""
    return F.softmax(t_views.detach() / T, -1)


def mean_local_targets(t_views: torch.Tensor, T: float = TEMPERATURE) -> torch.Tensor:
    """Vmean: every crop receives the mean of the nine crop distributions at temperature T."""
    q_local = view_probs(t_views, T)[:, 1:]
    return q_local.mean(1, keepdim=True).expand_as(q_local)


def permuted_local_targets(t_views: torch.Tensor, mapping: torch.Tensor, T: float = TEMPERATURE) -> torch.Tensor:
    """Vfixed / Vepoch: student crop j receives teacher crop mapping[:, j] (zero-based, shape (B, 9))."""
    q_local = view_probs(t_views, T)[:, 1:]
    index = mapping.long().unsqueeze(-1).expand_as(q_local)
    return torch.gather(q_local, 1, index)


def view_kd(t_views, s_over, s_det, T: float = TEMPERATURE, local_weights=None, local_targets=None) -> torch.Tensor:
    """V (or V^w) = T^2/10 * [KL_0 + sum_j w_j KL_j], averaged over photographs.

    local_weights: optional (B, 9) fixed weights for the crop terms; the overview weight stays 1.
    local_targets: optional (B, 9, C) probability targets replacing the corresponding crop targets.
    """
    q = view_probs(t_views, T)
    q_over, q_local = q[:, 0], q[:, 1:]
    if local_targets is not None:
        q_local = local_targets.detach()
    kl_over = kl_from_probs(q_over, s_over, T)
    kl_local = kl_from_probs(q_local, s_det, T)
    if local_weights is not None:
        kl_local = kl_local * local_weights.detach()
    return T * T / N_VIEWS * (kl_over + kl_local.sum(1)).mean()


def _decoupled_log_probs(scaled, index, mask):
    """Return log probabilities for (true, other) and for the conditional other classes."""
    other = scaled.masked_fill(mask, -torch.inf)
    binary = torch.cat((scaled.gather(-1, index), other.logsumexp(-1, keepdim=True)), dim=-1)
    return F.log_softmax(binary, -1), F.log_softmax(other, -1)


def decoupled_view_kd(t_views, s_over, s_det, y, w_tc, w_nc, beta_nc, T=TEMPERATURE) -> torch.Tensor:
    """Keep the overview KL and weight the two chain-rule terms of each crop KL separately."""
    teacher = t_views.detach() / T
    kl_over = kl_from_probs(teacher[:, 0].softmax(-1), s_over, T)
    index = y.long()[:, None, None].expand(-1, s_det.shape[1], 1)
    mask = torch.arange(s_det.shape[-1], device=s_det.device) == index
    log_q_binary, log_q_nc = _decoupled_log_probs(teacher[:, 1:], index, mask)
    log_p_binary, log_p_nc = _decoupled_log_probs(s_det / T, index, mask)

    q_binary = log_q_binary.exp()
    tc = F.kl_div(log_p_binary, q_binary, reduction="none").sum(-1)
    # The excluded class has zero target mass. Give its product a finite student log probability.
    nc = F.kl_div(log_p_nc.masked_fill(mask, 0), log_q_nc.exp(), reduction="none").sum(-1)
    local = w_tc.detach() * tc + beta_nc * w_nc.detach() * q_binary[..., 1] * nc
    return T * T / N_VIEWS * (kl_over + local.sum(1)).mean()


def relative_targets(t_views: torch.Tensor, T: float = TEMPERATURE, mapping=None, mean: bool = False) -> torch.Tensor:
    """r^T_j = softmax((t_j - t_0)/T). mapping permutes teacher crops (D); mean shares their average (M)."""
    t = t_views.detach()
    t_local = t[:, 1:]
    if mapping is not None:
        index = mapping.long().unsqueeze(-1).expand_as(t_local)
        t_local = torch.gather(t_local, 1, index)
    r = F.softmax((t_local - t[:, :1]) / T, -1)
    if mean:
        r = r.mean(1, keepdim=True).expand_as(r)
    return r


def relative_kd(t_views, s_over, s_det, T: float = TEMPERATURE, mapping=None, mean: bool = False,
                local_weights=None) -> torch.Tensor:
    """R = T^2/9 * sum_j w_j KL(r^T_j || r^S_j), r^S_j = softmax((s_j - s_0)/T)."""
    r_teacher = relative_targets(t_views, T, mapping=mapping, mean=mean)
    kl = kl_from_probs(r_teacher, s_det - s_over.unsqueeze(1), T)
    if local_weights is not None:
        kl = kl * local_weights.detach()
    return T * T / N_LOCAL * kl.sum(1).mean()
