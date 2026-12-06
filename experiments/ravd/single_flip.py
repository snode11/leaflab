"""Strong single-image recipe: deterministic horizontal flips with mirrored regional inputs.

A flipped training sample is the mirror image of the standard sample. The overview and every
replay crop are flipped; the 3 x 3 regional slots are reordered by column c -> 2 - c; the
normalized region boxes are mirrored from their own coordinates (left' = 1 - right,
right' = 1 - left) and reordered; edge targets and validity follow the mirrored edges, and a
rightward edge whose endpoints swap gets the complementary label b -> 1 - b. Confusers and the
global teacher logits are unchanged.
"""
from __future__ import annotations

from copy import copy

import torch
from torch.utils.data import Dataset

from . import single_diag
from .single_augmentation import _generator
from .single_comparisons import EDGE_PAIRS

STRONG = "strong"
STRONG_EPOCHS = 60
STRONG_METHODS = frozenset(("A", "crop_replay", "replay_region_rank", "region_uniform", "region_sdd"))
FLIP_PROBABILITY = 0.5
FLIP_STREAM = "strong-recipe-flip"
_WALL_CLOCK = "wall_clock_limit_seconds"

# Row-major slot r * 3 + c of the mirrored image holds the old slot r * 3 + (2 - c).
CROP_PERMUTATION = tuple(3 * r + 2 - c for r in range(3) for c in range(3))


def _edge_mirror():
    index = {pair: e for e, pair in enumerate(EDGE_PAIRS)}
    order, reversed_ = [], []
    for a, b in EDGE_PAIRS:
        old = (CROP_PERMUTATION[a], CROP_PERMUTATION[b])
        reversed_.append(old not in index)
        order.append(index[old[::-1] if reversed_[-1] else old])
    return tuple(order), tuple(reversed_)


# Mirrored edge e is old edge EDGE_PERMUTATION[e], with its endpoints swapped where EDGE_REVERSED[e].
EDGE_PERMUTATION, EDGE_REVERSED = _edge_mirror()

_UNCHANGED = frozenset(("row_index", "y", "image_id", "confusers", "t_glob"))
_MIRRORED = frozenset(("views", "crop_views", "region_targets", "region_boxes", "edge_targets",
                       "valid_edges", "t_views"))


def validate_recipe(config: dict, resolution: int | None) -> None:
    """Accept an absent recipe (standard) or the strong recipe with its fixed epochs and methods."""
    if "recipe" not in config:
        return
    if config["recipe"] != STRONG:
        raise ValueError('recipe must be "strong" or absent for the standard recipe')
    if resolution is None:
        raise ValueError("the strong recipe requires a single-view student")
    if config["method"] not in STRONG_METHODS:
        raise ValueError(f"the strong recipe supports only methods {sorted(STRONG_METHODS)}")
    if type(config["epochs"]) is not int or config["epochs"] != STRONG_EPOCHS:
        raise ValueError(f"the strong recipe requires epochs = {STRONG_EPOCHS}")
    if _WALL_CLOCK in config:
        raise ValueError("the strong recipe does not take a wall-clock limit")


def flipped(seed: int, epoch: int, image_id: str) -> bool:
    """Flip decision of one image in one epoch from its own stream; no shared RNG is consumed."""
    return bool(_generator(FLIP_STREAM, seed, epoch, [image_id]).random() < FLIP_PROBABILITY)


def mirror_sample(sample: dict) -> dict:
    """Return the horizontally mirrored copy of one training sample."""
    unknown = sample.keys() - _UNCHANGED - _MIRRORED
    # SDD supplies both raw teacher readouts. Only its local readout has a region axis.
    if {"teacher_overview_logits", "teacher_region_logits"} <= sample.keys():
        unknown -= {"teacher_overview_logits", "teacher_region_logits"}
    if unknown:
        raise ValueError(f"the strong recipe cannot mirror sample fields {sorted(unknown)}")
    out = dict(sample)
    crops = list(CROP_PERMUTATION)
    out["views"] = sample["views"].flip(-1)
    if "crop_views" in sample:
        out["crop_views"] = sample["crop_views"].flip(-1)[crops]
    if "region_targets" in sample:
        out["region_targets"] = sample["region_targets"][crops]
    if "teacher_region_logits" in sample:
        out["teacher_region_logits"] = sample["teacher_region_logits"][crops]
    if "t_views" in sample:
        t_views = sample["t_views"]
        out["t_views"] = torch.cat((t_views[:1], t_views[1:][crops]))
    if "region_boxes" in sample:
        left, top, right, bottom = sample["region_boxes"].unbind(-1)
        out["region_boxes"] = torch.stack((1 - right, top, 1 - left, bottom), -1)[crops]
    edges = list(EDGE_PERMUTATION)
    if "edge_targets" in sample:
        targets = sample["edge_targets"][edges]
        swap = torch.tensor(EDGE_REVERSED)
        out["edge_targets"] = torch.where(swap, 1 - targets, targets)
    if "valid_edges" in sample:
        out["valid_edges"] = sample["valid_edges"][edges]
    return out


class StrongRecipeData(Dataset):
    """Training rows of a standard dataset, mirrored per (seed, epoch, image_id)."""

    def __init__(self, data, seed: int):
        self.data = data
        self.seed = seed
        self.epoch = 1
        self.num_classes = data.num_classes
        self.image_ids = data.image_ids

    def __len__(self):
        return len(self.data)

    def __getitem__(self, index):
        sample = self.data[index]
        if flipped(self.seed, self.epoch, sample["image_id"]):
            return mirror_sample(sample)
        return sample


def training_data(config: dict, data):
    """Adapt A's ordinary RAVDDataset before applying any strong-recipe flips."""
    target = config.get("method_params", {}).get("global_target", "formal_raw")
    if config.get("method") == "A" and target != "formal_raw":
        data = copy(data)
        data.t_glob = single_diag.calibrated_global(config, data, target)
    return StrongRecipeData(data, config["seed"]) if config.get("recipe") == STRONG else data
