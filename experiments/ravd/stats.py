"""Paired classification statistics for RAVD.

Macro recall, accuracy, and the development-set difference and SE are
proportions. NLL is in nats. Bootstrap contrasts and their intervals are in pp.
Every prediction vector follows the same photograph order as y.
"""
from __future__ import annotations

from collections.abc import Mapping
from math import lcm
from typing import NamedTuple

import numpy as np


def _integer(value, name, minimum):
    if isinstance(value, (bool, np.bool_)) or not isinstance(value, (int, np.integer)):
        raise ValueError(f"{name} must be an integer >= {minimum}")
    if value < minimum:
        raise ValueError(f"{name} must be >= {minimum}")
    return int(value)


def _labels(values, name, num_classes=None, size=None):
    values = np.asarray(values)
    if values.ndim != 1 or not values.size or values.dtype.kind not in "iu":
        raise ValueError(f"{name} must be a nonempty vector of integer class indices")
    if size is not None and values.size != size:
        raise ValueError(f"{name} must have one entry per photograph")
    if np.any(values < 0) or (num_classes is not None and np.any(values >= num_classes)):
        raise ValueError(f"{name} contains an out-of-range class index")
    return values if num_classes is None else values.astype(np.intp, copy=False)


def _strata(y):
    return [np.flatnonzero(y == label) for label in np.unique(y)]


def _macro_average(counts, sizes, *, n_seeds=1, scale=1):
    """Average class rates with a common integer denominator before float conversion.

    Exact cancellations and representable pp thresholds survive strict comparisons.
    Python integer weights also allow class-size LCMs larger than int64.
    """
    common = lcm(*map(int, sizes))
    weights = common // sizes.astype(object)
    numerator = (counts @ weights) * scale
    return np.asarray(numerator / (common * len(sizes) * n_seeds), dtype=np.float64)


def confusion_matrix(y, pred, num_classes) -> np.ndarray:
    """Integer counts indexed by [true class, predicted class], including absent classes."""
    num_classes = _integer(num_classes, "num_classes", 1)
    y = _labels(y, "y", num_classes)
    pred = _labels(pred, "pred", num_classes, len(y))
    counts = np.bincount(y * num_classes + pred, minlength=num_classes**2)
    return counts.reshape(num_classes, num_classes)


def macro_recall(y, pred, num_classes) -> float:
    """Equally weighted mean recall over classes with at least one true observation."""
    num_classes = _integer(num_classes, "num_classes", 1)
    y = _labels(y, "y", num_classes)
    pred = _labels(pred, "pred", num_classes, len(y))
    support = np.bincount(y, minlength=num_classes)
    hits = np.bincount(y[y == pred], minlength=num_classes)
    present = support > 0
    return float(_macro_average(hits[present], support[present]))


def accuracy(y, pred) -> float:
    """Top-1 fraction correct across photographs."""
    y = _labels(y, "y")
    pred = _labels(pred, "pred", size=len(y))
    return float(np.mean(pred == y))


def nll(y, probs) -> float:
    """Mean negative natural log of the true-class probability, in nats per photograph."""
    probs = np.asarray(probs)
    if probs.ndim != 2 or probs.shape[1] == 0 or probs.dtype.kind not in "iuf":
        raise ValueError("probs must be a real (N, num_classes) probability matrix")
    y = _labels(y, "y", probs.shape[1], probs.shape[0])
    probs = probs.astype(np.float64, copy=False)
    if not np.isfinite(probs).all() or np.any(probs < 0) or np.any(probs > 1):
        raise ValueError("probabilities must be finite and in [0, 1]")
    if not np.allclose(probs.sum(axis=1), 1.0, rtol=0, atol=1e-6):
        raise ValueError("probability rows must sum to 1 within 1e-6")
    true_probs = np.maximum(probs[np.arange(len(y)), y], 1e-12)
    return float(-np.log(true_probs).mean())


class PairedFlips(NamedTuple):
    a_only: int
    b_only: int
    both_correct: int
    both_wrong: int


def paired_flips(y, pred_a, pred_b) -> PairedFlips:
    """Photograph counts in (A only correct, B only correct, both correct, both wrong) order."""
    y = _labels(y, "y")
    a = _labels(pred_a, "pred_a", size=len(y)) == y
    b = _labels(pred_b, "pred_b", size=len(y)) == y
    return PairedFlips(int((a & ~b).sum()), int((~a & b).sum()),
                       int((a & b).sum()), int((~a & ~b).sum()))


class RecallDiffSE(tuple):
    """Two-tuple (delta, se) with singleton_classes identifying zero variance terms."""

    singleton_classes: tuple[int, ...]

    def __new__(cls, delta, se, singleton_classes):
        result = super().__new__(cls, (delta, se))
        result.singleton_classes = tuple(singleton_classes)
        return result

    def __getnewargs__(self):
        return self[0], self[1], self.singleton_classes


def macro_recall_diff_se(y, pred_a, pred_b, num_classes) -> RecallDiffSE:
    """Return (A minus B, paired SE) in proportions. See result.singleton_classes."""
    num_classes = _integer(num_classes, "num_classes", 1)
    y = _labels(y, "y", num_classes)
    a = _labels(pred_a, "pred_a", num_classes, len(y)) == y
    b = _labels(pred_b, "pred_b", num_classes, len(y)) == y
    differences = a.astype(np.int8) - b
    strata = _strata(y)
    totals = []
    variance_sum = 0.0
    singletons = []
    for rows in strata:
        d = differences[rows]
        totals.append(d.sum())
        if len(d) == 1:
            singletons.append(int(y[rows[0]]))
        else:
            variance_sum += d.var(ddof=1) / len(d)
    delta = _macro_average(np.asarray(totals), np.array([len(rows) for rows in strata]))
    return RecallDiffSE(float(delta), float(np.sqrt(variance_sum) / len(strata)), singletons)


def simpler_config_choice(means, ses_or_se, order):
    """给定候选配置的三种子均值和标准误阈值，若最高者与按预定简单顺序 `order` 排在前面的某配置之差 < 阈值，选排在前面的那个；否则选最高者。

    means maps configuration IDs to three-seed means. The SE is either a
    common scalar or a mapping from an earlier candidate to the paired SE of
    its difference from the best. Both inputs use the same units. Exact ties
    for the highest mean go to the first tied configuration in order.
    """
    order = tuple(order)
    if not order or len(set(order)) != len(order) or set(order) != set(means):
        raise ValueError("order must contain each configuration in means exactly once")
    means = {key: float(means[key]) for key in order}
    if not all(np.isfinite(value) for value in means.values()):
        raise ValueError("means must be finite")
    best = max(order, key=means.__getitem__)
    earlier = order[:order.index(best)]
    thresholds = ses_or_se if isinstance(ses_or_se, Mapping) else dict.fromkeys(order, ses_or_se)
    if not set(earlier).issubset(thresholds):
        raise ValueError("a paired SE is required for each candidate before the best")
    thresholds = {key: float(value) for key, value in thresholds.items()}
    if any(not np.isfinite(se) or se < 0 for se in thresholds.values()):
        raise ValueError("SE thresholds must be finite and nonnegative")
    for candidate in earlier:
        if means[best] - means[candidate] < thresholds[candidate]:
            return candidate
    return best


def _paired_differences(y, preds, pairs, num_classes):
    """Signed per-photograph correctness differences in (pair, seed, photo) order."""
    seed_ids = None
    correct = {}
    for method in dict.fromkeys(method for pair in pairs for method in pair):
        if method not in preds:
            raise ValueError(f"missing predictions for method {method!r}")
        runs = preds[method]
        ids = (tuple(sorted(_integer(key, "seed ID", 0) for key in runs))
               if isinstance(runs, Mapping) else tuple(range(len(runs))))
        if not ids or (seed_ids is not None and ids != seed_ids):
            raise ValueError("compared methods must have the same nonempty set of seed IDs")
        seed_ids = ids
        correct[method] = np.stack([
            _labels(runs[seed], f"preds[{method!r}][{seed}]", num_classes, len(y)) == y
            for seed in ids
        ]).astype(np.int8)
    return seed_ids, np.stack([correct[a] - correct[b] for a, b in pairs])


def _cluster_strata(clusters, photo_strata, n_photos):
    cluster_ids = np.asarray(clusters, dtype=object)
    if cluster_ids.shape != (n_photos,):
        raise ValueError("clusters must have one ID per photograph")
    strata = []
    seen = set()
    for rows in photo_strata:
        groups = {}
        for row in rows:
            key = cluster_ids[row]
            if key is None:
                key = object()  # Each ungrouped photograph in a split manifest is a singleton.
            elif isinstance(key, (float, np.floating)) and not np.isfinite(key):
                raise ValueError("numeric cluster IDs must be finite")
            groups.setdefault(key, []).append(row)
        if seen.intersection(groups):
            raise ValueError("a whole cluster must belong to a single true class")
        seen.update(groups)
        strata.append([np.asarray(members, dtype=np.intp) for members in groups.values()])
    return strata


def _draw_indices(rng, seeds, photo_strata, cluster_strata, resample_seeds):
    """One replicate's seed positions and photograph indices grouped by true class."""
    seed_draw = rng.choice(seeds, size=len(seeds), replace=True) if resample_seeds else seeds
    if cluster_strata is None:
        photos = [rng.choice(rows, size=len(rows), replace=True) for rows in photo_strata]
    else:
        photos = []
        for groups in cluster_strata:
            draw = rng.integers(len(groups), size=len(groups))
            photos.append(np.concatenate([groups[index] for index in draw]))
    return seed_draw, photos


def _class_sums(differences, photo_strata):
    """Signed correct-count differences and actual photo denominators for each stratum."""
    sizes = np.array([len(rows) for rows in photo_strata], dtype=np.intp)
    starts = sizes.cumsum() - sizes
    sampled = differences[..., np.concatenate(photo_strata)]
    return np.add.reduceat(sampled, starts, axis=-1, dtype=np.int64), sizes


def paired_bootstrap(y, preds, pairs, num_classes, n_boot, rng_seed, clusters=None,
                     resample_seeds=True) -> dict:
    """Estimate paired A-minus-B macro recall contrasts in percentage points.

    preds[method] is either a seed-ID mapping or a sequence indexed from zero.
    Every compared method must have every seed, with aligned photographs. The
    registered formal analysis uses five seeds. Within a class the draw size
    is its original count of photographs or distinct clusters. Each occurrence
    of a cluster contributes all its photographs. Cluster IDs are global and
    each cluster must have one true class. A None entry in the split manifest's
    dup_group column designates an individual ungrouped photograph.

    Each pair maps to point_estimate, per_seed_diffs (ascending seed_ids),
    distribution, p_value, and interval_95 (two-sided, unadjusted percentile
    interval). n_boot, rng_seed, resample_seeds, and resampling_unit describe
    the draw. With fixed seeds interval_95 measures image sampling variation.
    """
    num_classes = _integer(num_classes, "num_classes", 1)
    n_boot = _integer(n_boot, "n_boot", 1)
    rng_seed = _integer(rng_seed, "rng_seed", 0)
    if not isinstance(resample_seeds, (bool, np.bool_)):
        raise ValueError("resample_seeds must be boolean")
    y = _labels(y, "y", num_classes)
    pairs = [(a, b) for a, b in pairs]
    if not pairs or len(set(pairs)) != len(pairs):
        raise ValueError("pairs must contain distinct ordered comparisons")
    seed_ids, differences = _paired_differences(y, preds, pairs, num_classes)
    seeds = np.arange(len(seed_ids))
    photos = _strata(y)
    groups = None if clusters is None else _cluster_strata(clusters, photos, len(y))
    sums, sizes = _class_sums(differences, photos)
    per_seed = _macro_average(sums, sizes, scale=100)
    point_estimates = _macro_average(sums.sum(axis=1), sizes, n_seeds=len(seeds), scale=100)
    rng = np.random.default_rng(rng_seed)
    distribution = np.empty((len(pairs), n_boot), dtype=np.float64)
    for repeat in range(n_boot):
        seed_draw, photo_draw = _draw_indices(rng, seeds, photos, groups, resample_seeds)
        sums, sizes = _class_sums(differences, photo_draw)
        pooled = sums[:, seed_draw, :].sum(axis=1)
        distribution[:, repeat] = _macro_average(pooled, sizes, n_seeds=len(seeds), scale=100)

    result = {}
    for i, pair in enumerate(pairs):
        draws = distribution[i]
        result[pair] = {
            "point_estimate": float(point_estimates[i]),
            "per_seed_diffs": per_seed[i],
            "seed_ids": seed_ids,
            "distribution": draws,
            "p_value": (1 + int(np.count_nonzero(draws <= 0))) / (n_boot + 1),
            "interval_95": tuple(np.quantile(draws, [0.025, 0.975], method="linear").tolist()),
            "n_boot": n_boot,
            "rng_seed": rng_seed,
            "resampling_unit": "photo" if groups is None else "cluster",
            "resample_seeds": bool(resample_seeds),
        }
    return result


def holm(pvalues: dict, alpha=0.05) -> dict:
    """Holm step-down decisions. Ties follow the input family's insertion order."""
    alpha = float(alpha)
    if not pvalues or not 0 < alpha < 1:
        raise ValueError("Holm needs a nonempty family and 0 < alpha < 1")
    pvalues = {key: float(p) for key, p in pvalues.items()}
    if any(not 0 <= p <= 1 for p in pvalues.values()):
        raise ValueError("p-values must be finite and in [0, 1]")
    adjusted = 0.0
    result = {}
    for rank, key in enumerate(sorted(pvalues, key=pvalues.__getitem__), start=1):
        remaining = len(pvalues) - rank + 1
        p = pvalues[key]
        adjusted = min(1.0, max(adjusted, remaining * p))
        result[key] = {"p_value": p, "adjusted_p": adjusted, "reject": adjusted <= alpha,
                       "rank": rank, "level": alpha / remaining,
                       "family_alpha": alpha, "family_size": len(pvalues)}
    return result


def _finite_vector(values, name):
    values = np.asarray(values)
    if values.ndim != 1 or not values.size or values.dtype.kind not in "iuf":
        raise ValueError(f"{name} must be a nonempty real vector")
    values = values.astype(np.float64, copy=False)
    if not np.isfinite(values).all():
        raise ValueError(f"{name} must be finite")
    return values


def holm_lower_bounds(boot, holm_result) -> dict:
    """这是与 Holm 程序水平一致的逐假设下界，不是同时置信区间。

    For each Holm entry, add lower, the linear percentile at its step-down
    level. boot maps hypothesis keys to paired_bootstrap entries or pp draws.
    """
    result = {}
    for key, test in holm_result.items():
        entry = boot[key]
        draws = entry["distribution"] if isinstance(entry, Mapping) else entry
        draws = _finite_vector(draws, "bootstrap distribution")
        lower = float(np.quantile(draws, test["level"], method="linear"))
        result[key] = {**test, "lower": lower}
    return result


def tost(boot_distribution, margin=0.5, alpha=0.05) -> dict:
    """Percentile interval at (alpha, 1-alpha) and its inclusion in the closed pp margin."""
    margin, alpha = float(margin), float(alpha)
    if not 0 < alpha < 0.5 or not np.isfinite(margin) or margin <= 0:
        raise ValueError("TOST needs 0 < alpha < 0.5 and a finite positive margin")
    draws = _finite_vector(boot_distribution, "bootstrap distribution")
    lo, hi = np.quantile(draws, [alpha, 1 - alpha], method="linear").tolist()
    return {"interval": (lo, hi), "equivalent": -margin <= lo and hi <= margin,
            "margin": margin, "alpha": alpha}


def classify(pair_result, per_seed_diffs, holm_lb, tost_result) -> dict:
    """Return all applicable formal labels and their numerical evidence in pp.

    For a primary claim, supply the seed-resampled pair, its bound from the
    registered four-to-six-comparison family and the TOST for its distribution.
    Both superiority and small_improvement require Holm rejection for this
    hypothesis and a strictly positive step-down lower bound. The report's
    holm_reject field copies holm_lb["reject"], which must be a Python bool.
    The reported point estimate retains the common-denominator
    mean across the five seeds. Numerical consistency checks allow 1e-12 pp
    of input roundoff. All decision comparisons use the thresholds directly.
    Directional labels precede equivalence. When no rule qualifies, the sole
    label is inconclusive.
    """
    diffs = _finite_vector(per_seed_diffs, "per_seed_diffs")
    if diffs.size != 5:
        raise ValueError("formal classification requires five paired seed differences")
    if "per_seed_diffs" in pair_result:
        recorded = _finite_vector(pair_result["per_seed_diffs"], "recorded per_seed_diffs")
        if recorded.shape != diffs.shape or not np.allclose(recorded, diffs, rtol=0, atol=1e-12):
            raise ValueError("per_seed_diffs must match the pair's differences in seed order")
        diffs = recorded
    mean = float(pair_result["point_estimate"])
    if not np.isclose(mean, diffs.mean(), rtol=0, atol=1e-12):
        raise ValueError("point estimate must match the mean of the five paired differences")
    positive = int(np.count_nonzero(diffs > 0))
    holm_reject = holm_lb.get("reject")
    if not isinstance(holm_reject, bool):
        raise ValueError("holm_lb['reject'] is required and must be a bool")
    lower, level = holm_lb["lower"], holm_lb["level"]
    directional = holm_reject and lower > 0
    draws = _finite_vector(pair_result["distribution"], "bootstrap distribution")
    upper = float(np.quantile(draws, 1 - level, method="linear"))
    threshold, required_positive = 0.5, 4
    labels = []
    if directional:
        if mean >= threshold and positive >= required_positive:
            labels.append("superiority")
        elif mean < threshold:
            labels.append("small_improvement")
    if upper < 0:
        labels.append("worse")
    if tost_result["equivalent"]:
        labels.append("equivalent")
    return {
        "labels": labels or ["inconclusive"],
        "mean_diff": mean, "per_seed_diffs": tuple(diffs.tolist()),
        "n_seeds": len(diffs), "n_positive": positive,
        "mean_threshold": threshold, "required_positive": required_positive,
        "holm_reject": holm_reject,
        "holm": {**holm_lb, "upper": upper}, "tost": dict(tost_result),
    }
