"""Pre-training diagnostics for cached scores, local weights and target assignments.

Transition and exposure matrices use receiving rows and source columns in the
order of views 1..9. Each Vepoch exposure counts one scheduled crop assignment.
"""
from __future__ import annotations

import argparse
from collections import Counter
from itertools import combinations
import json
from pathlib import Path

import numpy as np
from scipy.special import entr, log_softmax, logsumexp, softmax
from scipy.stats import spearmanr
import torch

from . import baselines, losses, perms, stats, teacher, weights
from .evaluate import write_json
from .weight_tables import check_ids, hashed_npz, load_training_inputs, split_arrays, table_filename


QUANTILES = (0, 0.01, 0.05, 0.25, 0.5, 0.75, 0.95, 0.99, 1)
UNIT_EDGES = np.linspace(0, 1, 21)
JS_EDGES = np.linspace(0, np.log(2.0), 21)
MAGNITUDE_EDGES = np.array([0, .01, .025, .05, .1, .25, .5, .75, 1, 1.25, 1.5,
                            2, 3, 4, 8, 16, 32, 64, np.inf])
SOURCE_COUNT_EDGES = np.arange(10) - 0.5
FERKD_CONFIGS = tuple(
    {"score_type": score_type, "epsilon": epsilon, "lower": 0.15, "calib_upper": 0.30,
     "upper": 0.95, "apply_to": "local", "denominator": "kept"}
    for score_type, epsilon in (("true", 0.1), ("max", 0.1), ("true", 0.2), ("max", 0.2))
)


def _distribution(values, edges):
    """Counts use left-closed bins, including the last right edge. null denotes an open upper end."""
    values = np.asarray(values).ravel()
    if not values.size or not np.isfinite(values).all():
        raise ValueError("a diagnostic distribution must contain finite observations")
    counts, _ = np.histogram(values, bins=edges)
    if counts.sum() != values.size:
        raise ValueError("observations outside the fixed diagnostic bins")
    quantiles = np.quantile(values, QUANTILES, method="linear")
    return {
        "n": values.size,
        "histogram": {"edges": [float(x) if np.isfinite(x) else None for x in edges],
                      "counts": counts.tolist()},
        "quantiles": {format(p, "g"): float(q) for p, q in zip(QUANTILES, quantiles)},
    }


def _cache(directory, name, manifest, split, ids, labels):
    try:
        arrays, meta = teacher.load_cache(directory / f"{name}.npz", expected_image_ids=ids)
    except ValueError as exc:
        raise ValueError(f"{name}.npz: {exc}") from exc
    if meta["split"] != split or meta["dataset"] != manifest["dataset"] or meta["labels"] != labels.tolist():
        raise ValueError(f"{name}.npz: split, dataset or labels differ from the manifest")
    leading = (len(ids), losses.N_VIEWS) if name.endswith("_views") else (len(ids),)
    features = arrays["features"]
    if features.dtype != np.float32 or features.shape[:-1] != leading or not features.shape[-1]:
        raise ValueError(f"{name}.npz: expected float32 features with leading shape {leading}")
    return features, meta


def _report_vector(report, key, size):
    values = np.asarray(report[key], dtype=np.float64)
    if values.shape != (size,) or not np.isfinite(values).all():
        raise ValueError(f"teacher_report.json.{key} must contain {size} finite values")
    return values


def _validation_metrics(predictions, labels, classes, report):
    metrics = {"val_view_top1": [], "val_view_macro_recall": []}
    for pred in predictions.T:
        metrics["val_view_top1"].append(stats.accuracy(labels, pred))
        metrics["val_view_macro_recall"].append(stats.macro_recall(labels, pred, classes))
    for key, measured in metrics.items():
        reported = _report_vector(report, key, losses.N_VIEWS)
        # Top-1 is a single integer ratio. Macro recall averages class ratios.
        atol = 0 if key == "val_view_top1" else 8 * np.finfo(np.float64).eps
        same = np.isclose(measured, reported, rtol=0, atol=atol)
        if not same.all():
            j = int(np.flatnonzero(~same)[0])
            raise ValueError(f"teacher_report.json.{key}[{j}]={reported[j]}, recomputed {measured[j]}")
    return metrics


def _theory_blocks(n):
    for start in range(0, n, 64):
        yield slice(start, start + 64)


def _delta_summary(delta):
    if not np.isfinite(delta).all():
        raise ValueError("non-finite true-class log-probability difference")
    levels = QUANTILES[1:-1]
    quantiles = np.quantile(delta, levels, method="linear")
    return {"n": delta.size, "mean": float(delta.mean()), "std": float(delta.std()),
            "quantiles": {format(p, "g"): float(q) for p, q in zip(levels, quantiles)}}


def _spearman(x, y):
    if len(x) < 2 or np.ptp(x) == 0 or np.ptp(y) == 0:
        return {"coefficient": None, "p_value": None}
    rho, p = spearmanr(x, y)
    return {"coefficient": float(rho), "p_value": float(p) if np.isfinite(p) else None}


def _training_theory(data, global_features, W, b):
    n = len(data.labels)
    delta = np.empty((n, losses.N_LOCAL))
    global_log_y = np.empty(n)
    residual = np.empty(n)
    correct = formal_saturated = oof_saturated = 0
    for block in _theory_blocks(n):
        y = data.labels[block]
        rows = np.arange(len(y))
        tau = data.tau_per_image[block]
        formal = data.formal_logits[block, 1:]
        oof = data.oof_logits[block, 1:]
        log_oof = weights.scaled_log_probs(oof, tau)[rows, :, y]
        delta[block] = weights.scaled_log_probs(formal, tau)[rows, :, y] - log_oof

        raw_scores = np.exp(weights.scaled_log_probs(formal, data.formal_temperature)[rows, :, y])
        oof_scores = np.exp(log_oof)
        formal_saturated += np.count_nonzero((raw_scores <= .01) | (raw_scores >= .99))
        oof_saturated += np.count_nonzero((oof_scores <= .01) | (oof_scores >= .99))
        global_logits = teacher.head_logits(global_features[block], W, b)
        if not np.isfinite(global_logits).all():
            raise ValueError("non-finite training global logits")
        correct += np.count_nonzero(global_logits.argmax(axis=-1) == y)
        global_log_y[block] = log_softmax(global_logits, axis=-1)[rows, y]
        residual[block] = 1 - softmax(global_logits, axis=-1)[rows, y]

    image_means = delta.mean(axis=1)
    e1 = {"D_tr": _delta_summary(delta), "D_val": None, "mean_gap": None,
          "within_image_std_mean": float(delta.std(axis=1).mean()),
          "between_image_std": float(image_means.std()),
          "residual_spearman": _spearman(image_means, residual)}
    e2 = {"formal_W_frobenius": float(np.linalg.norm(W, ord="fro")),
          "train_global_top1": correct / n, "train_global_nll": float(-global_log_y.mean()),
          "formal_saturated_fraction": formal_saturated / delta.size,
          "oof_saturated_fraction": oof_saturated / delta.size}
    return e1, e2


def _validation_crop_scores(features, y, formal_logits, fold_W, fold_b, temperatures):
    """Return same-temperature differences, mean true-class probability and mean pairwise JS per crop."""
    rows = np.arange(len(y))
    delta = np.empty((*features.shape[:2], len(temperatures)))
    r_val = np.zeros(features.shape[:2])
    heads = []
    for k, tau in enumerate(temperatures):
        scaled = teacher.head_logits(features, fold_W[k], fold_b[k]) / tau
        if not np.isfinite(scaled).all():
            raise ValueError(f"non-finite validation logits at the temperature of fold {k}")
        log_p = log_softmax(scaled, axis=-1)
        delta[..., k] = log_softmax(formal_logits / tau, axis=-1)[rows, :, y] - log_p[rows, :, y]
        p = softmax(scaled, axis=-1)
        r_val += p[rows, :, y]
        heads.append((p, entr(p).sum(axis=-1)))

    # JS(P,Q) = H((P+Q)/2) - (H(P)+H(Q))/2 in nats, including zero probabilities.
    mean_js = np.zeros_like(r_val)
    for (p, h_p), (q, h_q) in combinations(heads, 2):
        js = entr((p + q) / 2).sum(axis=-1) - (h_p + h_q) / 2
        mean_js += np.clip(js, 0, np.log(2.0))
    pairs = len(heads) * (len(heads) - 1) // 2
    return delta, r_val / len(heads), mean_js / pairs


def _reliability_groups(r_val, mean_js, correct):
    r_val, mean_js, correct = r_val.ravel(), mean_js.ravel(), correct.ravel()
    order = np.argsort(r_val, kind="stable")
    groups = []
    for group, idx in enumerate(np.array_split(order, 10), 1):
        groups.append({"group": group, "n": idx.size,
                       "mean_r_val": float(r_val[idx].mean()) if idx.size else None,
                       "formal_top1": float(correct[idx].mean()) if idx.size else None,
                       "mean_pairwise_js": float(mean_js[idx].mean()) if idx.size else None})
    nonempty = [g for g in groups if g["n"]]
    ranks = [g["group"] for g in nonempty]
    return {"groups": groups,
            "formal_top1_spearman": _spearman(ranks, [g["formal_top1"] for g in nonempty]),
            "pairwise_js_spearman": _spearman(ranks, [g["mean_pairwise_js"] for g in nonempty])}


def _validation_diagnostics(directory, data, report, W, b):
    _, ids, labels = split_arrays(data.manifest, "val")
    features, _ = _cache(directory, "val_views", data.manifest, "val", ids, labels)
    with hashed_npz(directory / "oof_heads.npz") as (archive, digest):
        if digest != data.input_sha256["oof_heads.npz"]:
            raise ValueError("oof_heads.npz changed between loading temperatures and validation heads")
        fold_W, fold_b = archive["W"], archive["b"]
    if fold_W.shape != (len(data.tau), *W.shape) or fold_b.shape != (len(data.tau), *b.shape):
        raise ValueError("oof_heads.npz: expected one compatible W and b per fold")
    predictions = np.empty(features.shape[:2], dtype=np.int64)
    delta = np.empty((len(ids), losses.N_LOCAL, len(data.tau)))
    r_val = np.empty(delta.shape[:2])
    mean_js = np.empty_like(r_val)
    for block in _theory_blocks(len(ids)):
        local = features[block, 1:].astype(np.float64)
        formal_logits = teacher.head_logits(local, W, b)
        overview = teacher.head_logits(features[block, 0], W, b)
        if not np.isfinite(overview).all() or not np.isfinite(formal_logits).all():
            raise ValueError("non-finite formal validation logits")
        predictions[block, 0] = overview.argmax(axis=-1)
        predictions[block, 1:] = formal_logits.argmax(axis=-1)
        delta[block], r_val[block], mean_js[block] = _validation_crop_scores(
            local, labels[block], formal_logits, fold_W, fold_b, data.tau)
    metrics = _validation_metrics(predictions, labels, len(b), report)
    reliability = _reliability_groups(r_val, mean_js, predictions[:, 1:] == labels[:, None])
    return metrics, _delta_summary(delta), reliability


def _theory_and_validation(directory, data, report, global_features):
    with np.load(directory / "formal_head.npz", allow_pickle=False) as head:
        W, b = (head[key].astype(np.float64, copy=False) for key in ("W", "b"))
    if W.shape != (len(data.manifest["class_names"]), global_features.shape[-1]) or b.shape != W.shape[:1]:
        raise ValueError("formal_head.npz: class or feature dimension differs from the training inputs")
    e1, e2 = _training_theory(data, global_features, W, b)
    missing = [name for name in ("val_views.npz", "val_views.json") if not (directory / name).exists()]
    if missing:
        reason = "missing validation feature cache: " + ", ".join(missing)
        validation = {"val_view_top1": None, "val_view_macro_recall": None, "val_view_metrics_reason": reason}
        e3 = None
    else:
        reason = None
        validation, e1["D_val"], e3 = _validation_diagnostics(directory, data, report, W, b)
        e1["mean_gap"] = e1["D_tr"]["mean"] - e1["D_val"]["mean"]
    return {"E1": e1, "E2": e2, "E3": e3, "validation_reason": reason}, validation


def _scores_and_caches(directory, data):
    teacher.assert_cross_fit_disjoint(data.heads, data.folds)
    global_features, _ = _cache(directory, "train_global", data.manifest, "train", data.ids, data.labels)
    meta = _cache(directory, "train_views", data.manifest, "train", data.ids, data.labels)[1]
    report = json.loads((directory / "teacher_report.json").read_text(encoding="utf-8"))
    if not np.array_equal(_report_vector(report, "tau", 5), data.tau):
        raise ValueError("teacher_report.json.tau differs from oof_heads.npz")
    if not np.isclose(report["formal_raw_temperature"], data.formal_temperature, rtol=1e-15, atol=0):
        raise ValueError("teacher_report.json.formal_raw_temperature differs from the fold mean")
    _report_vector(report, "fold_accuracy_gap", 5)
    theory, validation = _theory_and_validation(directory, data, report, global_features)

    distributions = {"local": {}, "overview": {}}
    ones = np.ones(len(data.ids))
    rows = np.arange(len(data.ids))
    for name, logits, tau in (("formal_t1", data.formal_logits, ones),
                              ("oof_t1", data.oof_logits, ones),
                              ("oof_tau", data.oof_logits, data.tau_per_image)):
        local = weights.true_class_scores(logits[:, 1:], tau, data.labels)
        overview = np.exp(weights.scaled_log_probs(logits[:, 0], tau)[rows, data.labels])
        distributions["local"][name] = _distribution(local, UNIT_EDGES)
        distributions["overview"][name] = _distribution(overview, UNIT_EDGES)
    return {
        "image_ids_match_manifest": {f"{name}.npz": True for name in
                                     ("train_global", "train_views", "oof_view_logits", "formal_view_logits")},
        "cross_fit_disjoint": True,
        "true_class_probability": distributions,
        "tau": data.tau.tolist(), "formal_raw_temperature": data.formal_temperature,
        "fold_accuracy_gap": report["fold_accuracy_gap"],
        "fold_accuracy_gap_source": "teacher_report.json.fold_accuracy_gap",
        **validation,
    }, meta, theory


def _image_cv(values):
    # A common reduction order makes the statistic invariant to crop permutations.
    ordered = np.sort(values, axis=1)
    mean = ordered.mean(axis=1)
    if np.any(mean <= 0):
        raise ValueError("per-image CV is undefined for an image of zero mean weight")
    return np.where(ordered[:, 0] == ordered[:, -1], 0.0, ordered.std(axis=1) / mean)


def _within_between(values, wm, ws):
    positions = []
    for view, column in enumerate(values.T, 1):
        positions.append({"view": view, "mean": float(column.mean()), "std": float(column.std()),
                          **_distribution(column, MAGNITUDE_EDGES)})
    perturbations = {}
    for name, control in (("Wm", wm), ("Ws", ws), ("B", 1.0)):
        delta = np.abs(values - control)
        perturbations[name] = {"mean_abs": float(delta.mean()), "rms": float(np.sqrt(np.mean(delta**2))),
                               "max_abs": float(delta.max())}
    return {
        "per_image_cv": _distribution(_image_cv(values), MAGNITUDE_EDGES),
        "per_image_mean": _distribution(values.mean(axis=1), MAGNITUDE_EDGES),
        "positions": positions, "perturbations": perturbations,
    }


def _weight_diagnostics(directory, data):
    index = json.loads((directory / "index.json").read_text(encoding="utf-8"))
    if index["input_sha256"] != data.input_sha256:
        raise ValueError("weight index input SHA256 differs from the teacher files or manifest")
    tables, cvs = {}, {}
    for entry in index["tables"]:
        name = entry["filename"]
        if name != table_filename(entry["type"], entry["gamma"]) or Path(name).name != name or name in tables:
            raise ValueError(f"invalid or duplicate weight table filename: {name}")
        with hashed_npz(directory / name) as (archive, digest):
            if digest != entry["sha256"]:
                raise ValueError(f"{name}: weight table SHA256 mismatch")
            check_ids(archive["image_ids"], data.ids, name)
            values = archive["weights"]
        if (values.shape != (len(data.ids), losses.N_LOCAL) or values.dtype != np.float64
                or not np.isfinite(values).all() or np.any(values < 0)):
            raise ValueError(f"{name}: expected finite nonnegative float64 weights of shape (N, 9)")
        tables[name] = values
        cvs[name] = weights.coefficient_of_variation(values)

    ratios, within = [], {}
    for entry in index["tables"]:
        kind, gamma, name = entry["type"], entry["gamma"], entry["filename"]
        if kind == "bw_tc":
            raw_name = table_filename("wraw_match", gamma)
            if raw_name not in cvs:
                raw_name = table_filename("wraw", gamma)
            raw_cv, bw_cv = cvs[raw_name], cvs[name]
            ratio = {"gamma": gamma, "wraw_cv": raw_cv, "bw_tc_cv": bw_cv,
                     "cv_ratio": raw_cv / bw_cv if bw_cv != 0 else None}
            if bw_cv == 0:
                ratio["cv_ratio_reason"] = "CV(bw_tc) is zero"
            ratios.append(ratio)
        if kind in ("bw_tc", "js_match"):
            family = "tc" if kind == "bw_tc" else "js_match"
            within[name] = _within_between(tables[name], tables[table_filename("wm_" + family, gamma)],
                                           tables[table_filename("ws_" + family, gamma)])
    return {"weight_cv": cvs, "wraw_vs_bw_tc": ratios}, within


def _relative_boxes(meta):
    sizes = np.asarray(meta["oriented_sizes"], dtype=np.float64)
    boxes = np.asarray(meta["view_boxes"], dtype=np.float64)
    n = len(meta["image_ids"])
    if (sizes.shape != (n, 2) or not np.isfinite(sizes).all() or np.any(sizes <= 0) or
            boxes.shape != (n, losses.N_VIEWS, 4)):
        raise ValueError("train_views geometry needs oriented (W, H) and ten xyxy boxes per image")
    local = boxes[:, 1:] / sizes[:, None, [0, 1, 0, 1]]
    if (not np.isfinite(local).all() or np.any(local < 0) or np.any(local > 1)
            or np.any(local[..., 2:] <= local[..., :2])):
        raise ValueError("train_views local boxes must be nonempty and inside the oriented image")
    return local


def _box_iou(a, b):
    """IoU of broadcastable half-open xyxy rectangles."""
    extent = np.minimum(a[..., 2:], b[..., 2:]) - np.maximum(a[..., :2], b[..., :2])
    intersection = np.maximum(extent, 0).prod(axis=-1)
    area_a = (a[..., 2:] - a[..., :2]).prod(axis=-1)
    area_b = (b[..., 2:] - b[..., :2]).prod(axis=-1)
    return intersection / (area_a + area_b - intersection)


def _target_distances(logits):
    """Directed KL, symmetric JS and per-image RET dispersion in nats."""
    n = len(logits)
    kl = np.empty((n, losses.N_LOCAL, losses.N_LOCAL))
    js = np.empty_like(kl)
    ret = np.empty(n)
    temperature = losses.TEMPERATURE
    # Keep the class dimension out of epoch storage; each ordered crop pair has one distance.
    for start in range(0, n, 64):
        block = slice(start, start + 64)
        t = torch.from_numpy(logits[block])
        q = losses.view_probs(t, temperature).numpy()[:, 1:, None, :]
        log_q = torch.log_softmax(t[:, 1:] / temperature, dim=-1).numpy()[:, :, None, :]
        source = log_q.swapaxes(1, 2)
        kl[block] = np.maximum((q * (log_q - source)).sum(axis=-1), 0)
        log_mid = np.logaddexp(log_q, source) - np.log(2.0)
        to_mid = (q * (log_q - log_mid)).sum(axis=-1)
        js[block] = np.clip((to_mid + to_mid.swapaxes(1, 2)) / 2, 0, np.log(2.0))

        relative = losses.relative_targets(t, temperature).numpy()
        log_r = torch.log_softmax((t[:, 1:] - t[:, :1]) / temperature, dim=-1).numpy()
        log_image_mean = logsumexp(log_r, axis=1, keepdims=True) - np.log(losses.N_LOCAL)
        ret[block] = np.maximum((relative * (log_r - log_image_mean)).sum(axis=-1).mean(axis=1), 0)
    return kl, js, ret


def _mismatch_distributions(iou, kl, js):
    return {"iou": _distribution(iou, UNIT_EDGES), "zero_iou_fraction": float(np.mean(iou == 0)),
            "kl": _distribution(kl, MAGNITUDE_EDGES), "js": _distribution(js, JS_EDGES)}


def _assignment(pair_distances, mapping):
    n_local = losses.N_LOCAL
    iou, kl, js = (np.take_along_axis(x, mapping[..., None], axis=2)[..., 0] for x in pair_distances)
    if np.any((iou == 0).sum(axis=1) > 7):
        raise ValueError("a nine-cycle exceeds the seven zero-IoU pairs possible on the cached grid")
    bins = np.arange(n_local) * n_local + mapping
    transitions = np.bincount(bins.ravel(), minlength=n_local**2).reshape(n_local, n_local)
    return {**_mismatch_distributions(iou, kl, js), "transition_counts": transitions.tolist()}


def _mismatch(data, meta, epochs):
    boxes = _relative_boxes(meta)
    iou = _box_iou(boxes[:, :, None], boxes[:, None, :])
    kl, js, ret = _target_distances(data.formal_logits)
    distances = (iou, kl, js)
    fixed = _assignment(distances, perms.cycle_table(data.ids, perms.SALT_VFIXED))
    exposures = np.zeros(iou.shape, dtype=np.int64)
    rows, positions = np.arange(len(data.ids))[:, None], np.arange(losses.N_LOCAL)
    per_epoch = []
    for epoch in range(1, epochs + 1):
        mapping = perms.cycle_table(data.ids, perms.SALT_VEPOCH, epoch)
        exposures[rows, positions, mapping] += 1
        per_epoch.append({"epoch": epoch, **_assignment(distances, mapping)})
    # Repeating scalar distances by their actual exposure gives exact pooled quantiles.
    pooled = _mismatch_distributions(*(np.repeat(x.ravel(), exposures.ravel()) for x in distances))
    return {
        "epochs": epochs, "temperature": losses.TEMPERATURE,
        "salts": {"vfixed": perms.SALT_VFIXED, "vepoch": perms.SALT_VEPOCH, "ws": perms.SALT_WS},
        "zero_iou_fraction_upper_bound": 7 / 9,
        "vfixed": fixed,
        "vepoch": {**pooled, "per_epoch": per_epoch, "exposure_counts": exposures.sum(axis=0).tolist(),
                   "distinct_sources_per_image_position":
                       _distribution(np.count_nonzero(exposures, axis=2), SOURCE_COUNT_EDGES)},
        "ret": {"per_image_mean_kl": _distribution(ret, MAGNITUDE_EDGES)},
    }


def ferkd_diagnostics(formal_logits, labels, score_T, configs=FERKD_CONFIGS):
    """Count FerKD assignments on the ten training views in manifest order.

    Each block of cached float64 logits is cast to float32 to match the inputs
    RAVDDataset supplies to ferkd_scores during training. Histogram bin k counts
    images with k local views retaining their original teacher targets. Both
    kept and calibrated targets contribute to the training denominator "kept".
    """
    score_T = float(score_T)
    if not np.isfinite(score_T) or score_T <= 0:
        raise ValueError("FerKD score_T must be positive and finite")
    labels = torch.as_tensor(labels, device="cpu")
    if (formal_logits.ndim != 3 or formal_logits.shape[1] != losses.N_VIEWS
            or not len(formal_logits) or not formal_logits.shape[2] or labels.shape != (len(formal_logits),)):
        raise ValueError("expected nonempty FerKD logits (N, 10, C) and labels (N,)")

    totals = [(cfg, Counter(), Counter(), torch.zeros(losses.N_LOCAL + 1, dtype=torch.long))
              for cfg in configs]
    for start in range(0, len(labels), 64):
        block = slice(start, start + 64)
        logits = torch.as_tensor(formal_logits[block], dtype=torch.float32, device="cpu")
        scores_by_type = {}
        for cfg, all_counts, local_counts, histogram in totals:
            kind = cfg["score_type"]
            if kind not in scores_by_type:
                scores = baselines.ferkd_scores(logits, labels[block], kind, score_T)
                if not torch.isfinite(scores).all():
                    raise ValueError("non-finite FerKD scores at training precision")
                scores_by_type[kind] = scores
            plan = baselines.ferkd_plan(scores_by_type[kind], cfg["lower"], cfg["calib_upper"],
                                        cfg["upper"], cfg["apply_to"])
            local = plan[:, 1:]
            all_counts.update(baselines.ferkd_stats(plan))
            local_counts.update(baselines.ferkd_stats(local))
            histogram += torch.bincount((local == 2).sum(dim=1), minlength=losses.N_LOCAL + 1)

    entries = []
    n_local = len(labels) * losses.N_LOCAL
    near_a, near_b = 0.01, 0.99
    for cfg, all_counts, local_counts, histogram in totals:
        fractions = {name: count / n_local for name, count in local_counts.items()}
        degenerate = None
        if fractions["kept"] > near_b:
            degenerate = "near_B"
        elif fractions["kept"] < near_a:
            degenerate = "near_A"
        active = local_counts["kept"] + local_counts["calibrated"]
        entries.append({
            **cfg, "overview_always_kept": cfg["apply_to"] == "local",
            "all_counts": dict(all_counts), "local_counts": dict(local_counts),
            "local_fractions": fractions, "local_kept_plus_calibrated_fraction": active / n_local,
            "kept_locals_per_image_histogram": histogram.tolist(), "degenerate": degenerate,
        })
    return {"score_T": score_T, "logits_dtype": "float32",
            "degenerate_thresholds": {"near_A": near_a, "near_B": near_b}, "configs": entries}


def run_diagnostics(teacher_dir, manifest_path, weights_dir, out, epochs=20, ferkd_score_T=None):
    if isinstance(epochs, bool) or not isinstance(epochs, (int, np.integer)) or epochs < 1:
        raise ValueError("epochs must be a positive integer")
    directory = Path(teacher_dir)
    data = load_training_inputs(directory, manifest_path)
    cache_scores, meta, theory = _scores_and_caches(directory, data)
    cv, within = _weight_diagnostics(Path(weights_dir), data)
    score_T = data.formal_temperature if ferkd_score_T is None else ferkd_score_T
    ferkd = ferkd_diagnostics(data.formal_logits, data.labels, score_T)
    ferkd["score_T_source"] = "formal_raw_temperature" if ferkd_score_T is None else "explicit"
    report = {"caches_and_scores": {**cache_scores, **cv}, "within_between": within,
              "mismatch": _mismatch(data, meta, int(epochs)), "ferkd": ferkd, "theory": theory}
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    write_json(out, report)
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--teacher-dir", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--weights-dir", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--epochs", type=int, default=20)
    parser.add_argument("--ferkd-score-T", type=float, help="FerKD scoring temperature (default: formal_raw_temperature)")
    args = parser.parse_args(argv)
    run_diagnostics(args.teacher_dir, args.manifest, args.weights_dir, args.out, args.epochs,
                    ferkd_score_T=args.ferkd_score_T)


if __name__ == "__main__":
    main()
