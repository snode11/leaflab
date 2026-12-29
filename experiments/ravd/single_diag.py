"""Training targets and deployment crop geometry for single-image diagnostics."""
from __future__ import annotations

from pathlib import Path

import numpy as np
from scipy.special import softmax
import torch

from . import single_targets, teacher, views
from .losses import N_LOCAL, TEMPERATURE

GLOBAL_TARGETS = ("formal_raw", "formal_cal", "oof_cal")
# Canonical rows in the D2 job matrix.
REPLAY_VARIANTS = {
    "crop_replay_overview": {"replay_target": "overview"},
    "crop_replay_hard": {"replay_target": "hard"},
    "crop_replay_deploy_grid": {"replay_source": "deploy_grid"},
}


def replay_variant(params):
    target = params.get("replay_target", "region")
    source = params.get("replay_source", "native")
    if target == "region" and source == "native":
        return "crop_replay"
    if (target, source) == ("class_mean", "native"):
        return "crop_replay_class_mean"
    if (target, source) == ("region", "deploy_grid") and params.get("deploy_crop_size") == 176:
        return "crop_replay_deploy_176"
    for name, options in REPLAY_VARIANTS.items():
        if (target, source) == (options.get("replay_target", "region"), options.get("replay_source", "native")):
            return name
    raise ValueError("unsupported replay_target and replay_source combination")


def validate_options(method, params):
    if "global_target" in params and (method not in ("A", "region_uniform")
                                      or params["global_target"] not in GLOBAL_TARGETS):
        raise ValueError("global_target requires A or region_uniform and a supported target")
    if "deploy_crop_size" in params:
        size = params["deploy_crop_size"]
        if (method != "crop_replay" or params.get("replay_source") != "deploy_grid"
                or type(size) is not int or size < 1):
            raise ValueError("deploy_crop_size requires deploy_grid crop_replay and a positive integer")
    if params.keys() & {"replay_target", "replay_source"}:
        if method != "crop_replay":
            raise ValueError("replay_target and replay_source require crop_replay")
        if params.get("replay_target") == "class_mean":
            raise ValueError("class_mean replay requires a registered replay_class_mean configuration")
        if replay_variant(params) != "crop_replay" and params.get("scale_multiplier", 0.25) != 0.25:
            raise ValueError("diagnostic replay uses a quarter of its calibrated gradient ratio")


def _teacher_inputs(config, data):
    directory = Path(config["formal_head_path"]).parent
    rows, report = single_targets._training_rows(Path(config["manifest_path"]), directory)
    ids = data.image_ids
    folds = np.asarray([r["fold"] for r in rows])
    if ([r["image_id"] for r in rows] != ids or folds.dtype.kind not in "iu"
            or not np.array_equal(np.unique(folds), np.arange(5))):
        raise ValueError("expected the teacher's five aligned training folds")
    with np.load(single_targets._checked_file(directory, "oof_view_logits.npz", report)) as oof:
        tau = oof["tau_per_image"]
        if (not np.array_equal(oof["image_ids"], ids) or not np.array_equal(oof["folds"], folds)
                or tau.shape != folds.shape or not np.isfinite(tau).all() or not (tau > 0).all()):
            raise ValueError("invalid aligned OOF temperatures or folds")
    return directory, report, folds, tau


def calibrated_global(config, data, target):
    directory, report, folds, tau = _teacher_inputs(config, data)
    with np.load(single_targets._checked_file(directory, "oof_heads.npz", report)) as heads:
        temperatures = heads["tau"]
        if temperatures.shape != (5,) or not np.array_equal(tau, temperatures[folds]):
            raise ValueError("tau_per_image differs from the held-out head temperature")
        if target == "formal_cal":
            logits = data.t_glob.numpy()
        elif target == "oof_cal":
            arrays, meta = teacher.load_cache(config["teacher_global_cache"], expected_image_ids=data.image_ids)
            if meta["split_manifest_sha256"] != report["split_manifest_sha256"]:
                raise ValueError("global features and OOF heads come from different manifests")
            features = arrays["features"]
            W, b = heads["W"], heads["b"]
            if W.shape != (5, data.num_classes, features.shape[-1]) or b.shape != W.shape[:2]:
                raise ValueError("invalid OOF head dimensions")
            logits = np.empty((len(folds), data.num_classes), dtype=np.float64)
            for fold in range(5):
                held_out = folds == fold
                logits[held_out] = teacher.head_logits(features[held_out], W[fold], b[fold])
        else:
            raise ValueError(f"unknown calibrated global target {target!r}")
    scaled = (logits / tau[:, None]).astype(np.float32)
    if not np.isfinite(scaled).all():
        raise ValueError("nonfinite calibrated global logits")
    return torch.from_numpy(scaled)


def overview_targets(config, data):
    directory, report, _, tau = _teacher_inputs(config, data)
    with np.load(single_targets._checked_file(directory, "formal_view_logits.npz", report)) as formal:
        logits = formal["logits"]
        if (not np.array_equal(formal["image_ids"], data.image_ids)
                or logits.shape != (len(data), 1 + N_LOCAL, data.num_classes)):
            raise ValueError("formal view logits differ from the training rows")
        overview = softmax(logits[:, 0] / (TEMPERATURE * tau[:, None]), axis=-1)
    if not np.isfinite(overview).all():
        raise ValueError("nonfinite overview probabilities")
    return torch.from_numpy(overview.astype(np.float32))[:, None].expand(-1, N_LOCAL, -1)


def deploy_grid(overview, boxes, width, height, *, crop_size=None):
    """Crop the unnormalized deployment overview, rounding half-open bounds outwards."""
    size = overview.shape[-1]
    if crop_size is None:
        crop_size = size
    elif type(crop_size) is not int or crop_size < 1:
        raise ValueError("crop_size must be a positive integer")
    mapped = [(l * size // width, t * size // height,
               (r * size + width - 1) // width, (b * size + height - 1) // height)
              for l, t, r, b in boxes]
    return views.normalize(torch.stack([views.direct_view(overview, box, crop_size) for box in mapped]))
