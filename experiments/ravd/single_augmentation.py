"""Training transforms and hard-label mixing for the single-view supervised baseline."""
from __future__ import annotations

import hashlib
import json
import math
from collections.abc import Sequence

import numpy as np
from PIL import Image
import torch
import torch.nn.functional as F

from . import views


def _generator(stream: str, seed: int, epoch: int, image_ids: Sequence[str]) -> np.random.Generator:
    if epoch < 1:
        raise ValueError("epoch numbering starts at 1")
    key = json.dumps([stream, seed, epoch, *image_ids], separators=(",", ":")).encode("utf-8")
    entropy = int.from_bytes(hashlib.sha256(key).digest(), "big")
    return np.random.Generator(np.random.PCG64(entropy))


def _crop_box(width: int, height: int, rng: np.random.Generator) -> tuple[int, int, int, int]:
    min_ratio, max_ratio = 0.75, 4 / 3
    for _ in range(10):
        area = width * height * rng.uniform(0.6, 1.0)
        ratio = math.exp(rng.uniform(math.log(min_ratio), math.log(max_ratio)))
        crop_w = round(math.sqrt(area * ratio))
        crop_h = round(math.sqrt(area / ratio))
        if 0 < crop_w <= width and 0 < crop_h <= height:
            left = int(rng.integers(width - crop_w + 1))
            top = int(rng.integers(height - crop_h + 1))
            return left, top, left + crop_w, top + crop_h

    # RandomResizedCrop's central fallback fits the nearest permitted aspect ratio.
    crop_w = min(width, round(height * max_ratio))
    crop_h = min(height, round(width / min_ratio))
    left, top = (width - crop_w) // 2, (height - crop_h) // 2
    return left, top, left + crop_w, top + crop_h


def augmented_overview(image: Image.Image, size: int, seed: int, epoch: int,
                       image_id: str) -> torch.Tensor:
    """Return one normalized training view (1, 3, size, size) from an EXIF-oriented image."""
    if min(size, image.width, image.height) < 1:
        raise ValueError("image dimensions and training resolution must be positive")
    rng = _generator("overview", seed, epoch, [image_id])
    box = _crop_box(image.width, image.height, rng)
    overview = views.direct_view(views.to_float_tensor(image), box, size)
    if rng.random() < 0.5:
        overview = overview.flip(-1)
    return views.normalize(overview).unsqueeze(0)


def _cutmix(pixels: torch.Tensor, shift: int, keep: float,
            rng: np.random.Generator) -> tuple[torch.Tensor, float]:
    height, width = pixels.shape[-2:]
    extent = math.sqrt(1.0 - keep)
    cut_w, cut_h = int(width * extent), int(height * extent)
    left = int(rng.integers(width)) - cut_w // 2
    top = int(rng.integers(height)) - cut_h // 2
    right, bottom = min(width, left + cut_w), min(height, top + cut_h)
    left, top = max(0, left), max(0, top)
    mixed = pixels.clone()
    mixed[..., top:bottom, left:right] = pixels[..., top:bottom, left:right].roll(shift, 0)
    retained = 1.0 - (right - left) * (bottom - top) / (height * width)
    return mixed, retained


def mixed_loss(model, batch: dict, variant: str, seed: int, epoch: int) -> torch.Tensor:
    """Single-forward CE with batch-probability 0.5 MixUp or CutMix of true labels."""
    if variant not in ("mixup", "cutmix"):
        raise ValueError("the strong-augmentation variant must be mixup or cutmix")
    pixels, labels, image_ids = batch["views"], batch["y"], batch["image_ids"]
    if len(labels) == 0 or len(image_ids) != len(labels) or len(pixels) != len(labels):
        raise ValueError("a training batch needs one label and image ID per image")
    rng = _generator("batch-mix", seed, epoch, image_ids)
    if len(labels) == 1 or rng.random() >= 0.5:
        return F.cross_entropy(model(pixels)["s_over"], labels)

    # A nonzero shift gives every row a uniformly chosen different partner.
    shift = int(rng.integers(1, len(labels)))
    alpha = 0.2 if variant == "mixup" else 1.0
    keep = rng.beta(alpha, alpha)
    if variant == "mixup":
        mixed = pixels.lerp(pixels.roll(shift, 0), 1.0 - keep)
    else:
        mixed, keep = _cutmix(pixels, shift, keep, rng)

    logits = model(mixed)["s_over"]
    hard = F.one_hot(labels, num_classes=logits.shape[-1]).to(dtype=logits.dtype)
    target = hard.lerp(hard.roll(shift, 0), 1.0 - keep)
    return F.cross_entropy(logits, target)
