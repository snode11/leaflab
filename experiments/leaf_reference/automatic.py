"""Image-only whole/local consistency. No region or tissue-health assumptions."""
import hashlib
import json
import math
import random

import numpy as np
from PIL import Image, ImageOps

from .regions import oriented_rgb

METHOD_ID = "automatic_leaf_consistency_v1"
CONDITIONS = ("whole_ce", "two_view_ce", "two_view_js")


def automatic_config():
    return dict(schema_version=1, method_id=METHOD_ID, crop_fraction=.8,
                crop_rounding="floor_min_1", resize="pil_bilinear_direct", flip_probability=.5,
                rgb_mean=[.485, .456, .406], rgb_std=[.229, .224, .225], js_weight=.1,
                temperature=1., inference="single_whole_image", orientation="exif_transpose_rgb",
                rng="sha256_json_seed_image_id_epoch_python_random_v1")


def prepare_views(image, *, size=224, crop_fraction=.8, seed, image_id, epoch, training):
    if (type(size) is not int or not 32 <= size <= 512 or type(seed) is not int or seed < 0
            or type(epoch) is not int or epoch < 0 or type(training) is not bool
            or type(image_id) is not str or not image_id or type(crop_fraction) is not float
            or crop_fraction != .8):
        raise ValueError("invalid frozen automatic view configuration")
    image = oriented_rgb(image)
    if min(image.size) < 1:
        raise ValueError("empty image")
    views = [image]
    if training:
        encoded = json.dumps([seed, image_id, epoch], ensure_ascii=True, separators=(",", ":")).encode()
        rng = random.Random(int.from_bytes(hashlib.sha256(encoded).digest(), "big"))
        width, height = image.size
        cw, ch = max(1, math.floor(width * crop_fraction)), max(1, math.floor(height * crop_fraction))
        left, top = rng.randrange(width - cw + 1), rng.randrange(height - ch + 1)
        views.append(image.crop((left, top, left + cw, top + ch)))
        if rng.random() < .5:
            views = [ImageOps.mirror(view) for view in views]
    config = automatic_config()
    mean, std = np.array(config["rgb_mean"]), np.array(config["rgb_std"])
    arrays = []
    for view in views:
        rgb = np.asarray(view.resize((size, size), Image.Resampling.BILINEAR), dtype=np.float64) / 255
        arrays.append(((rgb - mean) / std).transpose(2, 0, 1))
    return np.ascontiguousarray(arrays, dtype=np.float32)


def classification_loss(logits_global, labels, *, logits_local=None, condition):
    import torch
    from torch.nn import functional as F
    if condition not in CONDITIONS:
        raise ValueError("unknown automatic condition")
    if (not isinstance(logits_global, torch.Tensor) or logits_global.ndim != 2
            or logits_global.shape[1] != 3 or logits_global.shape[0] == 0
            or not logits_global.is_floating_point() or not torch.isfinite(logits_global).all()
            or not isinstance(labels, torch.Tensor) or labels.shape != (logits_global.shape[0],)
            or labels.dtype != torch.long or labels.device != logits_global.device
            or (labels < 0).any() or (labels >= 3).any()):
        raise ValueError("invalid global logits or targets")
    if condition == "whole_ce":
        if logits_local is not None:
            raise ValueError("whole condition takes only global logits")
        return F.cross_entropy(logits_global, labels)
    if (not isinstance(logits_local, torch.Tensor) or logits_local.shape != logits_global.shape
            or logits_local.dtype != logits_global.dtype or logits_local.device != logits_global.device
            or not torch.isfinite(logits_local).all()):
        raise ValueError("paired condition requires matching finite logits")
    result = .5 * (F.cross_entropy(logits_global, labels) + F.cross_entropy(logits_local, labels))
    if condition == "two_view_js":
        logp, logq = F.log_softmax(logits_global, 1), F.log_softmax(logits_local, 1)
        logm = torch.logaddexp(logp, logq) - math.log(2)
        js = .5 * ((logp.exp() * (logp - logm)).sum(1) + (logq.exp() * (logq - logm)).sum(1)).mean()
        result = result + automatic_config()["js_weight"] * js
    return result
