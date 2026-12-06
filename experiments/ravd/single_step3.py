"""Step-3 single-image baselines, mechanism controls and weak-teacher baselines.

Every method keeps the deployment path of a single-view student: one encoding of the overview gives
the logits h(g). Region readouts, deletion readouts, projections and explanation maps exist only
during training. Crop replay methods additionally encode the nine real crops.
"""
from __future__ import annotations

import torch
from torch import nn
import torch.nn.functional as F

from . import baselines, losses, perms, single_v4 as v4
from .single_comparisons import edge_geometry
from .single_ranking import RANK_METHODS, REPLAY_RANK, STRIP_RANK, deleted_features, ranking_loss
from .single_region import _cell_overlap, pool_regions


FERKD_REPLAY = "ferkd_replay"
# The four FerKD score bands use drop / smoothed true class / teacher target / drop.
# The loss uses the kept-count denominator and unit-temperature KL for the smoothed targets.
FERKD_BANDS = (0.15, 0.30, 0.95)
FERKD_EPSILON = 0.2
FERKD_SCORE_TYPES = ("max", "true")

ROI_ALIGN = "roi_align"
EXPLAIN_KD = "explain_kd"
REGION_RLD = "region_rld"
ENTROPY_GATE = "region_entropy_gate"
BUDGET_UNIFORM = "region_budget_uniform"
# Refined logit distillation coefficients for sample confidence and masked correlation terms.
RLD_ALPHA, RLD_BETA = 1.0, 4.0

CALIBRATED = frozenset((FERKD_REPLAY, ROI_ALIGN, EXPLAIN_KD, REGION_RLD))
GATED = frozenset((ENTROPY_GATE, BUDGET_UNIFORM))
MAIN_METHODS = CALIBRATED | GATED
# Methods without their own calibration reuse the gradient ratio of the term they modify.
SCALE_SOURCE = {ENTROPY_GATE: "region_uniform", BUDGET_UNIFORM: "region_uniform"}

CONFUSER_CONTROLS = {"control_formal_confuser": "formal", "control_sampled_confuser": "oof_frequency"}
DONOR_CONTROL = "control_cross_image_donor"
RANK_VFIXED = "control_rank_vfixed"
STRIP_CONTROL = "control_strip_rank"
# Label controls keep the main ranking readout and coefficients and change the edge labels b_jk.
LABEL_CONTROLS = frozenset(CONFUSER_CONTROLS) | {DONOR_CONTROL, RANK_VFIXED}
# Label controls whose labels come from their own table at control_targets_path.
TABLE_CONTROLS = frozenset(CONFUSER_CONTROLS) | {DONOR_CONTROL}
# Readout controls keep the labels and replace the main ranking readout; the ranking coefficient
# is the calibrated ratio of the replacement readout times the main method's ranking multiplier.
READOUT_CONTROLS = {STRIP_CONTROL: STRIP_RANK}
TERM_CONTROLS = frozenset(("control_region_ret", "control_deletion_ce"))
RANKING_CONTROLS = LABEL_CONTROLS | frozenset(READOUT_CONTROLS)
CONTROLS = LABEL_CONTROLS | TERM_CONTROLS | frozenset(READOUT_CONTROLS)
# Main methods admitted by the step-3 rule: a single-pass step-2 method or a replay combination.
CONTROL_MAINS = ("region_uniform", *RANK_METHODS, *REPLAY_RANK)
STEP3_METHODS = MAIN_METHODS | CONTROLS
INHERITED_METHODS = CONTROLS | v4.METHODS


class RoiProjection:
    """Training-only linear map from pooled student features to teacher CLS features.

    The map is created on first use from the seed without touching the global random state. With
    lr set, each parameter takes its own AdamW step as soon as backward accumulates its gradient;
    it is never part of the student state dict.
    """

    def __init__(self, seed: int, lr: float | None = None, weight_decay: float = 0.0):
        self.seed, self.lr, self.weight_decay = seed, lr, weight_decay
        self.module = None
        self.optimizers = {}

    def __call__(self, pooled: torch.Tensor, target_dim: int) -> torch.Tensor:
        if self.module is None:
            with torch.random.fork_rng(devices=[]):
                torch.manual_seed(self.seed)
                module = nn.Linear(pooled.shape[-1], target_dim, dtype=torch.float32)
            self.module = module.to(device=pooled.device, dtype=pooled.dtype)
            if self.lr is not None:
                for parameter in self.module.parameters():
                    self.optimizers[parameter] = torch.optim.AdamW(
                        [parameter], lr=self.lr, weight_decay=self.weight_decay)
                    parameter.register_post_accumulate_grad_hook(self._step)
        if self.module.in_features != pooled.shape[-1] or self.module.out_features != target_dim:
            raise ValueError("ROI projection dimensions changed during training")
        return self.module(pooled)

    def _step(self, parameter):
        optimizer = self.optimizers[parameter]
        optimizer.step()
        optimizer.zero_grad(set_to_none=True)


def ferkd_replay_loss(model, batch):
    """Encode the overview once and the nine real crops once; FerKD bands act on the crop targets."""
    crops, views = batch["crop_views"], batch["views"]
    if crops.shape != (views.shape[0], losses.N_LOCAL, *views.shape[2:]):
        raise ValueError("crop_views must contain nine real crops at the overview resolution")
    plan, q = batch["ferkd_plan"], batch["region_targets"].detach()
    if plan.shape != q.shape[:2] or q.shape[1] != losses.N_LOCAL:
        raise ValueError("ferkd_plan must assign one band to each of the nine crops")
    overview = model(views)
    logits = model(crops.flatten(0, 1).unsqueeze(1))["s_over"].unflatten(0, (len(views), losses.N_LOCAL))
    loss = baselines.ferkd_prob_view(q, logits, batch["y"], plan, FERKD_EPSILON, losses.TEMPERATURE,
                                     "kept", calib_T=1)
    return overview, loss


def roi_alignment_loss(projected: torch.Tensor, teacher_cls: torch.Tensor) -> torch.Tensor:
    """Mean of 1 - cos(P f_j, teacher CLS of crop j) over images and the nine regions."""
    if projected.shape != teacher_cls.shape:
        raise ValueError(f"teacher_crop_cls must have shape {tuple(projected.shape)}")
    return (1 - F.cosine_similarity(projected, teacher_cls.detach().to(projected.dtype), dim=-1)).mean()


def student_gradcam(logits: torch.Tensor, features: torch.Tensor, classes: torch.Tensor) -> torch.Tensor:
    """Differentiable GradCAM of the given classes on the final BCHW feature map, shape (B, H, W)."""
    score = logits.gather(1, classes.long()[:, None]).sum()
    gradient, = torch.autograd.grad(score, features, create_graph=True)
    return (gradient.mean((-2, -1), keepdim=True) * features).sum(1).clamp_min(0)


def pool_to_grid(maps: torch.Tensor, height: int, width: int) -> torch.Tensor:
    """Area-average (B, h, w) maps covering the whole image onto a height x width grid."""
    dtype = torch.promote_types(maps.dtype, torch.float32)
    rows = torch.arange(height + 1, device=maps.device, dtype=dtype) / height
    cols = torch.arange(width + 1, device=maps.device, dtype=dtype) / width
    y = _cell_overlap(rows[:-1], rows[1:], maps.shape[-2])
    x = _cell_overlap(cols[:-1], cols[1:], maps.shape[-1])
    y, x = y / y.sum(-1, keepdim=True), x / x.sum(-1, keepdim=True)
    return y @ maps.to(dtype) @ x.T


def explanation_loss(student_cam: torch.Tensor, teacher_cam: torch.Tensor) -> torch.Tensor:
    """Mean 1 - cosine similarity of flattened maps after pooling the teacher map onto the student grid."""
    if teacher_cam.ndim != 3 or len(teacher_cam) != len(student_cam):
        raise ValueError("teacher_cam must contain one map per image")
    target = pool_to_grid(teacher_cam.detach(), *student_cam.shape[-2:]).to(student_cam.dtype)
    return (1 - F.cosine_similarity(student_cam.flatten(1), target.flatten(1), dim=-1)).mean()


def regional_rld(logits: torch.Tensor, teacher: torch.Tensor, y: torch.Tensor,
                 T: float = losses.TEMPERATURE) -> torch.Tensor:
    """Refined logit distillation on each region readout, averaged over images and regions.

    Sample confidence: KL({p^T_max, 1 - p^T_max} || {p^S_y, 1 - p^S_y}). Masked correlation: drop every
    class whose teacher logit is at least the true-class logit (the true class included) and match the
    remaining renormalized distributions; a region with no remaining class has no correlation term.
    Both terms use temperature T and carry T².
    """
    if logits.shape != teacher.shape or logits.ndim != 3:
        raise ValueError("expected student and teacher region logits of the same shape (B, 9, C)")
    t, s = teacher.detach().to(logits.dtype) / T, logits / T
    index = y.long()[:, None, None].expand(-1, logits.shape[1], 1)
    true = torch.arange(logits.shape[-1], device=logits.device) == index
    log_s = s.log_softmax(-1)
    log_binary_s = torch.stack((log_s.gather(-1, index).squeeze(-1),
                                log_s.masked_fill(true, -torch.inf).logsumexp(-1)), -1)
    p_max = t.softmax(-1).amax(-1)
    binary_t = torch.stack((p_max, 1 - p_max), -1)
    confidence = (torch.xlogy(binary_t, binary_t) - binary_t * log_binary_s).sum(-1)

    keep = t < t.gather(-1, index)
    has = keep.any(-1, keepdim=True)
    q = torch.where(has, t.masked_fill(~keep, -torch.inf), 0).softmax(-1).masked_fill(~keep, 0)
    log_p = torch.where(has, s.masked_fill(~keep, -torch.inf), 0).log_softmax(-1).masked_fill(~keep, 0)
    correlation = (torch.xlogy(q, q) - q * log_p).sum(-1)
    return T ** 2 * (RLD_ALPHA * confidence + RLD_BETA * correlation).mean()


def gated_region_kl(logits: torch.Tensor, targets: torch.Tensor, gates: torch.Tensor) -> torch.Tensor:
    """(T²/9) sum_j lambda_j KL(q_j || softmax(h(f_j)/T)), averaged over images."""
    if targets.shape != logits.shape or gates.shape != logits.shape[:2]:
        raise ValueError("expected region targets (B, 9, C) and gate weights (B, 9)")
    kl = losses.kl_from_probs(targets.detach(), logits, losses.TEMPERATURE)
    return losses.TEMPERATURE ** 2 * (gates.detach().to(kl.dtype) * kl).mean()


def region_ret(head, features, overview, batch):
    """RET on the region readouts: KL(softmax((t_j - t_0)/T) || softmax((h(f_j) - h(g))/T))."""
    teacher = torch.cat((batch["teacher_overview_logits"][:, None], batch["teacher_region_logits"]), 1)
    if teacher.shape != (len(overview), losses.N_VIEWS, overview.shape[-1]):
        raise ValueError("teacher logits must contain the overview and nine regions")
    regions = head(pool_regions(features, batch["region_boxes"]))
    return losses.relative_kd(teacher.to(regions.dtype), overview, regions)


def deletion_ce(head, features, boxes, y):
    """True-class CE on h(g) - [h(g_notA) + h(g_notB)]/2 over each valid edge's exclusive strips.

    Edges average within an image; an image without valid edges contributes zero.
    """
    boxes = boxes.detach().to(features.device, torch.promote_types(features.dtype, torch.float32))
    _, _, a, b, valid = edge_geometry(boxes)
    if not valid.any():
        return features.sum() * 0
    logits = head(deleted_features(features, torch.cat((a, b), dim=1)))
    edges = valid.shape[1]
    contrast = logits[:, :1] - (logits[:, 1:1 + edges] + logits[:, 1 + edges:]) / 2
    terms = F.cross_entropy(contrast.flatten(0, 1), y.long().repeat_interleave(edges),
                            reduction="none").view_as(valid)
    return (terms.masked_fill(~valid, 0).sum(1) / valid.sum(1).clamp_min(1)).mean()


def rank_vfixed(edge_targets, valid_edges, image_ids):
    """Fixed within-group edge-label derangement and the edges whose both sides are valid.

    Edge e takes the teacher label of edge m[e] from perms.edge_cycles; it enters the loss only
    when e and m[e] are both geometrically valid.
    """
    if len(image_ids) != len(edge_targets) or edge_targets.shape != valid_edges.shape or edge_targets.shape[1:] != (12,):
        raise ValueError("expected one image ID and twelve edge labels per image")
    mapping = torch.as_tensor(perms.edge_cycle_table(image_ids, perms.SALT_RANK_VFIXED), device=edge_targets.device)
    return edge_targets.gather(1, mapping), valid_edges & valid_edges.gather(1, mapping)


def control_term(method, head, features, overview, batch):
    """The regional term that replaces the main method's regional or ranking term."""
    if method == v4.VFIXED:
        local = batch["teacher_region_logits"]
        ids = batch["image_ids"]
        if len(ids) != len(local):
            raise ValueError("fixed RET mismatch requires one image ID per row")
        slots = torch.as_tensor(perms.cycle_table(ids, perms.SALT_VFIXED), device=local.device)
        batch = {**batch, "teacher_region_logits": local.gather(1, slots[:, :, None].expand_as(local))}
    if method == v4.RET_CONTROL or method in v4.METHODS:
        return region_ret(head, features, overview, batch)
    if method == "control_deletion_ce":
        return deletion_ce(head, features, batch["region_boxes"], batch["y"])
    if method in READOUT_CONTROLS:
        return ranking_loss(READOUT_CONTROLS[method], head, features, overview, batch)
    raise ValueError(f"unknown replacement control {method!r}")


def auxiliary_loss(model, batch, method, state=None):
    """Return deployment logits and the unscaled auxiliary term of a step-3 main method."""
    if method == FERKD_REPLAY:
        return ferkd_replay_loss(model, batch)
    if method not in MAIN_METHODS - {FERKD_REPLAY}:
        raise ValueError(f"unknown step-3 method {method!r}")
    out, features = model.forward_with_features(batch["views"])
    if method == EXPLAIN_KD:
        cam = student_gradcam(out["s_over"], features, batch["explain_class"])
        return out, explanation_loss(cam, batch["teacher_cam"])
    pooled = pool_regions(features, batch["region_boxes"])
    if method == ROI_ALIGN:
        if state is None:
            raise ValueError("roi_align requires its training-only projection")
        target = batch["teacher_crop_cls"]
        return out, roi_alignment_loss(state(pooled, target.shape[-1]), target)
    logits = model.overview_head(pooled)
    if method == REGION_RLD:
        return out, regional_rld(logits, batch["teacher_region_logits"] / batch["region_tau"][:, None, None],
                                 batch["y"])
    gates = batch["gate_weights"] if method == ENTROPY_GATE else torch.ones_like(logits[..., 0])
    return out, gated_region_kl(logits, batch["region_targets"], gates)
