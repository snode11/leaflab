"""Teacher edge ordering from the final spatial map of one student overview."""
from __future__ import annotations

import torch
import torch.nn.functional as F

from .single_comparisons import edge_geometry
from .single_region import _cell_overlap, area_pool, pool_regions


RANK_METHODS = ("region_rank", "edge_rank")
REPLAY_RANK = {"replay_region_rank": "region_rank", "replay_edge_rank": "edge_rank"}
# Same-strip direct ranking: the region-pooling readout on the exclusive strips of the edge readout.
STRIP_RANK = "strip_rank"
EDGE_METHODS = (*RANK_METHODS, STRIP_RANK)


def _margins(logits, labels, confusers):
    rows = torch.arange(len(labels), device=logits.device)
    return logits[rows, :, labels] - logits[rows, :, confusers]


def _area(boxes):
    return (boxes[..., 2:] - boxes[..., :2]).clamp_min(0).prod(-1)


def deleted_features(features, strips):
    """Return the pooled overview followed by one pooled vector per strip replaced by the image mean."""
    height, width = features.shape[-2:]
    cells = features.flatten(2).transpose(1, 2).to(strips.dtype)
    # Center offsets from the first cell so a spatially constant map has exactly zero offsets.
    offsets = cells - cells[:, :1]
    centered = offsets - offsets.mean(1, keepdim=True)
    g = cells.mean(1, keepdim=True)
    left, top, right, bottom = strips.unbind(-1)
    x = _cell_overlap(left, right, width)
    y = _cell_overlap(top, bottom, height)
    coverage = (y.unsqueeze(-1) * x.unsqueeze(-2)).flatten(2)
    # Averaging the soft replacement only requires the covered sum of centered features.
    deleted = g - torch.bmm(coverage, centered) / (height * width)
    return torch.cat((g, deleted), dim=1).to(features.dtype)


def deletion_responses(head, features, strips, labels, confusers):
    """Compute the change in margin per unit normalized strip area for each image."""
    margins = _margins(head(deleted_features(features, strips)), labels, confusers)
    area = _area(strips)
    return (margins[:, :1] - margins[:, 1:]) / area.masked_fill(area == 0, 1)


def strip_scores(head, features, strips, valid, labels, confusers):
    """m(h(f_A)) - m(h(f_B)) from area-pooled features of the exclusive strips, without kappa.

    An invalid edge pools the whole map in place of its strips; its score must be masked.
    """
    whole = torch.tensor([0., 0., 1., 1.], dtype=strips.dtype, device=strips.device)
    keep = torch.cat((valid, valid), dim=1).unsqueeze(-1)
    margins = _margins(head(area_pool(features, torch.where(keep, strips, whole))), labels, confusers)
    first, second = margins.chunk(2, dim=1)
    return first - second


def edge_mask(batch, valid):
    """Edges that enter the loss: the geometric edges, narrowed by a control's optional edge_mask."""
    if "edge_mask" not in batch:
        return valid
    mask = batch["edge_mask"].to(valid.device)
    if mask.shape != valid.shape or mask.dtype != torch.bool or (mask & ~valid).any():
        raise ValueError("edge_mask must select a subset of the geometrically valid edges")
    return mask


def ranking_loss(method, head, features, overview, batch):
    """Average BCE over the edges in the mask within each image, including teacher ties."""
    if method not in EDGE_METHODS:
        raise ValueError(f"unknown ranking method {method!r}")
    boxes = batch["region_boxes"].detach().to(features.device, torch.promote_types(features.dtype, torch.float32))
    j, k, a, b, valid = edge_geometry(boxes)
    if not torch.equal(batch["valid_edges"], valid):
        raise ValueError("teacher valid_edges differ from the image geometry")
    mask = edge_mask(batch, valid)
    if not mask.any():
        return overview.sum() * 0
    labels, confusers = batch["y"], batch["confusers"]
    if method == "region_rank":
        margins = _margins(head(pool_regions(features, boxes)), labels, confusers)
        unique_area = _area(a) + _area(b)
        kappa = (_area(boxes[:, j]) + _area(boxes[:, k])) / unique_area.masked_fill(~valid, 1)
        scores = kappa * (margins[:, j] - margins[:, k])
    elif method == STRIP_RANK:
        scores = strip_scores(head, features, torch.cat((a, b), dim=1), valid, labels, confusers)
    else:
        responses = deletion_responses(head, features, torch.cat((a, b), dim=1), labels, confusers)
        first, second = responses.chunk(2, dim=1)
        scores = first - second
    targets = batch["edge_targets"].detach().to(scores.dtype)
    terms = F.binary_cross_entropy_with_logits(scores, targets, reduction="none")
    return (terms.masked_fill(~mask, 0).sum(1) / mask.sum(1).clamp_min(1)).mean()
