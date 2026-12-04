"""Confirmatory statistics for the single-image student comparisons.

The statistical unit is one photograph and one independent training run;
crops and edges are nested inside their photograph and never resampled on
their own. The primary metric is macro recall with every class present in
the labels weighted equally. Contrasts, intervals and thresholds are in pp
(percentage points); NLL is in nats per photograph.

Each dataset has one set of bootstrap draws, shared by every method and
contrast evaluated on it. A replicate draws photographs with replacement
inside each true class, keeping every class at its original size, and
independently draws the paired training seeds with replacement. A drawn seed
contributes the same seed of both compared methods. The same photograph
draws also give the fixed-model interval, in which every seed is used once.

Inputs are prediction files with the arrays image_ids, labels and
fused_probs (``val_predictions_selected.npz`` or a test prediction file).
All runs on one dataset must list the same photographs and labels in the same
order.

Command line::

    python -m experiments.ravd.single_stats spec.json report.json [--distributions draws.npz]

spec.json::

    {"datasets": {"cub": {"<method>": {"<seed>": "<path to npz>", ...}, ...},
                  "aircraft": {...}},
     "h1": [["cub", "<method>", "<comparator>"], ["aircraft", "<method>", "<comparator>"]],
     "h2": [["cub", "<method>", "<comparator>"], ...],
     "secondary": [["<dataset>", "<method>", "<comparator>"], ...]}

Relative paths are resolved against the directory of spec.json. "h2" and
"secondary" are optional. The command line always uses N_BOOT draws,
RNG_SEED and N_SEEDS seeds per method.
"""
from __future__ import annotations

import argparse
from collections.abc import Iterator, Mapping, Sequence
from fractions import Fraction
import json
from pathlib import Path
from typing import NamedTuple

import numpy as np

from . import stats


N_BOOT = 20_000
RNG_SEED = 20270111
N_SEEDS = 5
ALPHA = 0.05
THRESHOLD_PP = Fraction(1, 2)
CHUNK = 500
QUANTILE_METHOD = "linear"


class Predictions(NamedTuple):
    image_ids: np.ndarray
    labels: np.ndarray
    probs: np.ndarray


class RunMetrics(NamedTuple):
    macro_recall: Fraction
    top1: float
    nll: float


class Dataset(NamedTuple):
    """Aligned runs of one dataset; correct[method] is a (seed, photograph) boolean array."""

    image_ids: tuple
    labels: np.ndarray
    num_classes: int
    seeds: tuple[int, ...]
    correct: dict[str, np.ndarray]
    metrics: dict[str, dict[int, RunMetrics]]


def load_predictions(path) -> Predictions:
    """Read image_ids, labels and fused_probs from one prediction file."""
    with np.load(path, allow_pickle=False) as arrays:
        missing = {"image_ids", "labels", "fused_probs"} - set(arrays.files)
        if missing:
            raise ValueError(f"{path}: missing arrays {sorted(missing)}")
        return Predictions(arrays["image_ids"], arrays["labels"], arrays["fused_probs"])


def _seed_id(value):
    if isinstance(value, (bool, np.bool_)):
        raise ValueError("seed IDs must be integers")
    if isinstance(value, str):
        if not value.isdigit():
            raise ValueError(f"seed ID {value!r} is not a nonnegative integer")
        return int(value)
    if not isinstance(value, (int, np.integer)) or value < 0:
        raise ValueError(f"seed ID {value!r} is not a nonnegative integer")
    return int(value)


def _exact_macro_recall(labels, pred, classes, support):
    hits = np.bincount(labels[pred == labels], minlength=len(support))
    return sum(Fraction(int(hits[k]), int(support[k])) for k in classes) / len(classes)


def align(runs: Mapping, n_seeds: int | None = N_SEEDS) -> Dataset:
    """Validate and align runs[method][seed] for one dataset.

    Every run must have the same image IDs and labels in the same order and
    the same number of classes; every method must have the same seed IDs.
    When n_seeds is given, each method must have exactly that many seeds.
    """
    if not runs:
        raise ValueError("a dataset needs at least one method")
    reference = None
    seeds = None
    correct, metrics = {}, {}
    for method, by_seed in runs.items():
        if not isinstance(by_seed, Mapping) or not by_seed:
            raise ValueError(f"method {method!r} needs a nonempty mapping from seed ID to predictions")
        keyed = {}
        for key, value in by_seed.items():
            seed = _seed_id(key)
            if seed in keyed:
                raise ValueError(f"method {method!r} repeats seed {seed}")
            keyed[seed] = value
        ids = tuple(sorted(keyed))
        if seeds is None:
            seeds = ids
            if n_seeds is not None and len(seeds) != n_seeds:
                raise ValueError(f"each method needs exactly {n_seeds} seeds, {method!r} has {len(seeds)}")
        elif ids != seeds:
            raise ValueError(f"method {method!r} has seeds {list(ids)}, expected {list(seeds)}")
        rows, scores = [], {}
        for seed in seeds:
            name = f"{method!r} seed {seed}"
            run = keyed[seed]
            image_ids = np.asarray(run.image_ids)
            labels = np.asarray(run.labels)
            probs = np.asarray(run.probs)
            if image_ids.ndim != 1 or not image_ids.size:
                raise ValueError(f"{name}: image_ids must be a nonempty vector")
            if labels.ndim != 1 or labels.dtype.kind not in "iu" or labels.shape != image_ids.shape:
                raise ValueError(f"{name}: labels must be one integer class index per image ID")
            if probs.ndim != 2 or probs.shape[0] != labels.size:
                raise ValueError(f"{name}: fused_probs must have one row per image ID")
            if reference is None:
                if len(set(image_ids.tolist())) != image_ids.size:
                    raise ValueError(f"{name}: image_ids contain duplicates")
                if np.any(labels < 0) or np.any(labels >= probs.shape[1]):
                    raise ValueError(f"{name}: labels outside the probability columns")
                reference = (image_ids.tolist(), labels.astype(np.intp), probs.shape[1])
            if image_ids.tolist() != reference[0]:
                raise ValueError(f"{name}: image IDs or their order differ from the first run")
            if not np.array_equal(labels, reference[1]):
                raise ValueError(f"{name}: labels differ from the first run")
            if probs.shape[1] != reference[2]:
                raise ValueError(f"{name}: number of classes differs from the first run")
            y = reference[1]
            nll = stats.nll(y, probs)
            pred = probs.argmax(axis=1)
            support = np.bincount(y, minlength=reference[2])
            classes = np.flatnonzero(support)
            scores[seed] = RunMetrics(_exact_macro_recall(y, pred, classes, support),
                                      stats.accuracy(y, pred), nll)
            rows.append(pred == y)
        correct[method] = np.stack(rows)
        metrics[method] = scores
    return Dataset(tuple(reference[0]), reference[1], reference[2], seeds, correct, metrics)


def resample_counts(labels, n_seeds: int, n_boot: int, rng_seed: int,
                    chunk: int = CHUNK) -> Iterator[tuple[np.ndarray, np.ndarray]]:
    """Yield (seed_counts, photo_counts) for consecutive blocks of bootstrap replicates.

    seed_counts[r, s] is how often seed position s is drawn in replicate r
    (each row sums to n_seeds). photo_counts[r, i] is how often photograph i
    is drawn; within each true class the counts sum to the class size.
    Seeds and photographs come from two independent streams spawned from
    rng_seed, so the draws do not depend on chunk.
    """
    labels = np.asarray(labels)
    if labels.ndim != 1 or not labels.size or labels.dtype.kind not in "iu":
        raise ValueError("labels must be a nonempty vector of integer class indices")
    for value, name in ((n_seeds, "n_seeds"), (n_boot, "n_boot"), (chunk, "chunk")):
        if isinstance(value, (bool, np.bool_)) or not isinstance(value, (int, np.integer)) or value < 1:
            raise ValueError(f"{name} must be a positive integer")
    order = np.argsort(labels, kind="stable")
    _, starts, sizes = np.unique(labels[order], return_index=True, return_counts=True)
    low = np.repeat(starts, sizes).astype(np.int64)
    high = np.repeat(sizes, sizes).astype(np.int64)
    seed_stream, photo_stream = (np.random.default_rng(child)
                                 for child in np.random.SeedSequence(rng_seed).spawn(2))
    n = labels.size
    for begin in range(0, n_boot, chunk):
        size = min(chunk, n_boot - begin)
        rows = np.arange(size, dtype=np.int64)[:, None]
        seed_draw = seed_stream.integers(0, n_seeds, size=(size, n_seeds), dtype=np.int64)
        photo_draw = order[low + photo_stream.integers(0, high, size=(size, n), dtype=np.int64)]
        seed_counts = np.bincount((rows * n_seeds + seed_draw).ravel(),
                                  minlength=size * n_seeds).reshape(size, n_seeds)
        photo_counts = np.bincount((rows * n + photo_draw).ravel(), minlength=size * n).reshape(size, n)
        yield seed_counts, photo_counts


def bootstrap(data: Dataset, pairs: Sequence[tuple[str, str]], n_boot: int = N_BOOT,
              rng_seed: int = RNG_SEED, chunk: int = CHUNK) -> dict:
    """Bootstrap distributions in pp of macro recall A − B for each (A, B) pair.

    Every pair is evaluated on the same replicates. Each pair maps to
    {"seeds_resampled": array, "fixed_models": array}; the second keeps all
    seeds once and resamples photographs only, with the same photograph draws.
    """
    pairs = list(dict.fromkeys((a, b) for a, b in pairs))
    for a, b in pairs:
        for method in (a, b):
            if method not in data.correct:
                raise ValueError(f"no predictions for method {method!r}")
    order = np.argsort(data.labels, kind="stable")
    _, starts, sizes = np.unique(data.labels[order], return_index=True, return_counts=True)
    n_seeds, n_classes = len(data.seeds), len(sizes)
    scale = 100.0 / (n_seeds * n_classes)
    inverse_sizes = 1.0 / sizes
    differences = {pair: (data.correct[pair[0]].astype(np.int16) - data.correct[pair[1]])[:, order]
                   for pair in pairs}
    full = {pair: np.empty(n_boot) for pair in pairs}
    fixed = {pair: np.empty(n_boot) for pair in pairs}
    position = 0
    for seed_counts, photo_counts in resample_counts(data.labels, n_seeds, n_boot, rng_seed, chunk):
        weights = photo_counts[:, order].astype(np.int16)
        block = slice(position, position + len(weights))
        for pair, diff in differences.items():
            class_sums = np.add.reduceat(weights[:, None, :] * diff[None], starts, axis=2, dtype=np.int64)
            per_seed = class_sums @ inverse_sizes
            full[pair][block] = (per_seed * seed_counts).sum(axis=1) * scale
            fixed[pair][block] = per_seed.sum(axis=1) * scale
        position = block.stop
    return {pair: {"seeds_resampled": full[pair], "fixed_models": fixed[pair]} for pair in pairs}


def tail_probabilities(family_size: int, alpha: float = ALPHA) -> tuple[float, float]:
    """Quantile levels of the two-sided Bonferroni percentile interval."""
    if isinstance(family_size, bool) or not isinstance(family_size, int) or family_size < 1:
        raise ValueError("family_size must be a positive integer")
    if not 0 < alpha < 1:
        raise ValueError("alpha must be in (0, 1)")
    tail = alpha / (2 * family_size)
    return tail, 1 - tail


def percentile_interval(draws, family_size: int, alpha: float = ALPHA) -> tuple[float, float]:
    """Two-sided percentile interval at coverage 1 − alpha / family_size."""
    draws = np.asarray(draws, dtype=np.float64)
    if draws.ndim != 1 or not draws.size or not np.isfinite(draws).all():
        raise ValueError("draws must be a nonempty finite vector")
    lower, upper = np.quantile(draws, tail_probabilities(family_size, alpha), method=QUANTILE_METHOD)
    return float(lower), float(upper)


def h1_outcome(point_pp, lower, upper, threshold_pp=THRESHOLD_PP) -> dict:
    """Classify one H1 contrast from its point estimate and adjusted interval, all in pp.

    meets_criterion: point estimate >= threshold and lower bound > 0.
    excludes_prespecified_gain: upper bound < threshold.
    undecided: the closed interval covers both 0 and the threshold.
    outcome takes the first that holds in that order, otherwise "not_met".
    """
    point_pp, threshold_pp = Fraction(point_pp), Fraction(threshold_pp)
    lower, upper = float(lower), float(upper)
    if not (np.isfinite(lower) and np.isfinite(upper)) or lower > upper:
        raise ValueError("interval bounds must be finite and ordered")
    flags = {"meets_criterion": point_pp >= threshold_pp and lower > 0,
             "excludes_prespecified_gain": upper < threshold_pp,
             "undecided": lower <= 0 and upper >= threshold_pp}
    outcome = next((name for name, value in flags.items() if value), "not_met")
    return {"outcome": outcome, **flags}


def flip_counts(data: Dataset, method: str, comparator: str) -> dict:
    """Per-seed, per-class photograph counts that change correctness from comparator to method."""
    classes = np.flatnonzero(np.bincount(data.labels, minlength=data.num_classes))
    a, b = data.correct[method], data.correct[comparator]
    per_seed = {}
    for name, mask in (("correct_to_wrong", b & ~a), ("wrong_to_correct", ~b & a)):
        counts = np.stack([np.bincount(data.labels[row], minlength=data.num_classes)[classes] for row in mask])
        per_seed[name] = counts
    return {"classes": classes.tolist(), "seed_ids": list(data.seeds),
            **{name: counts.tolist() for name, counts in per_seed.items()},
            **{name + "_total": counts.sum(axis=0).tolist() for name, counts in per_seed.items()}}


def _paired_seed_differences(data, method, comparator):
    a, b = data.metrics[method], data.metrics[comparator]
    macro = [(a[s].macro_recall - b[s].macro_recall) * 100 for s in data.seeds]
    return macro, {"seed_ids": list(data.seeds),
                   "macro_recall_pp": [float(v) for v in macro],
                   "top1_pp": [100 * (a[s].top1 - b[s].top1) for s in data.seeds],
                   "nll_nats": [a[s].nll - b[s].nll for s in data.seeds]}


def _contrast(data, draws, method, comparator, family_size, alpha):
    macro, per_seed = _paired_seed_differences(data, method, comparator)
    point = sum(macro, Fraction(0)) / len(macro)
    tails = tail_probabilities(family_size, alpha)
    return {"method": method, "comparator": comparator,
            "point_estimate_pp": float(point), "point_estimate_pp_exact": str(point),
            "per_seed": per_seed, "family_size": family_size, "coverage": 1 - alpha / family_size,
            "quantile_levels": list(tails),
            "interval_pp": list(percentile_interval(draws["seeds_resampled"], family_size, alpha)),
            "fixed_models_interval_pp": list(percentile_interval(draws["fixed_models"], family_size, alpha)),
            "flips": flip_counts(data, method, comparator)}, point


def _method_summary(data):
    summary = {}
    for method, scores in data.metrics.items():
        rows = [scores[s] for s in data.seeds]
        summary[method] = {
            "seed_ids": list(data.seeds),
            "macro_recall": [float(r.macro_recall) for r in rows],
            "top1": [r.top1 for r in rows], "nll": [r.nll for r in rows],
            "mean_macro_recall": float(sum((r.macro_recall for r in rows), Fraction(0)) / len(rows)),
            "mean_top1": float(np.mean([r.top1 for r in rows])),
            "mean_nll": float(np.mean([r.nll for r in rows])),
        }
    return summary


def _contrast_list(entries, name):
    result = []
    for entry in entries:
        if isinstance(entry, str) or len(entry) != 3:
            raise ValueError(f"each {name} contrast is [dataset, method, comparator]")
        dataset, method, comparator = entry
        if method == comparator:
            raise ValueError(f"{name} contrast compares {method!r} with itself")
        result.append((dataset, method, comparator))
    if len(set(result)) != len(result):
        raise ValueError(f"{name} repeats a contrast")
    return result


def analyze(datasets: Mapping, h1, h2=(), secondary=(), *, n_boot: int = N_BOOT,
            rng_seed: int = RNG_SEED, n_seeds: int | None = N_SEEDS, alpha: float = ALPHA,
            threshold_pp=THRESHOLD_PP, chunk: int = CHUNK) -> tuple[dict, dict]:
    """Run the confirmatory analysis and return (report, distributions).

    datasets[name][method][seed] holds Predictions. h1 has two contrasts on
    two different datasets and forms one Bonferroni family; h2, when given,
    is a second family whose decisions are reported only after H1 passes;
    secondary contrasts use unadjusted 1 − alpha intervals. Each dataset is
    resampled once with rng_seed and n_boot replicates shared by all of its
    contrasts. distributions[(dataset, method, comparator)] holds both draws.
    """
    h1 = _contrast_list(h1, "h1")
    h2 = _contrast_list(h2, "h2")
    secondary = _contrast_list(secondary, "secondary")
    if len(h1) != 2 or h1[0][0] == h1[1][0]:
        raise ValueError("H1 needs exactly two contrasts on two different datasets")
    families = (("h1", h1), ("h2", h2), ("secondary", secondary))
    needed = {}
    for _, contrasts in families:
        for dataset, method, comparator in contrasts:
            if dataset not in datasets:
                raise ValueError(f"no runs for dataset {dataset!r}")
            needed.setdefault(dataset, []).append((method, comparator))
    aligned = {name: align(datasets[name], n_seeds) for name in needed}
    draws = {name: bootstrap(aligned[name], pairs, n_boot, rng_seed, chunk) for name, pairs in needed.items()}

    report = {
        "settings": {"n_boot": n_boot, "rng_seed": rng_seed, "alpha": alpha,
                     "threshold_pp": float(Fraction(threshold_pp)), "quantile_method": QUANTILE_METHOD,
                     "metric": "macro recall over classes present, equal class weights",
                     "unit": "photograph and independent training run",
                     "resampling": "photographs stratified by true class and paired seeds, "
                                   "independently, with replacement; draws shared within a dataset"},
        "datasets": {name: {"n_photos": len(data.labels), "n_classes": data.num_classes,
                            "n_present_classes": int(np.count_nonzero(np.bincount(data.labels))),
                            "seed_ids": list(data.seeds), "methods": _method_summary(data)}
                     for name, data in aligned.items()},
    }

    h1_rows = []
    for dataset, method, comparator in h1:
        row, point = _contrast(aligned[dataset], draws[dataset][(method, comparator)],
                               method, comparator, len(h1), alpha)
        row.update(h1_outcome(point, *row["interval_pp"], threshold_pp))
        h1_rows.append({"dataset": dataset, **row})
    h1_pass = all(row["meets_criterion"] for row in h1_rows)
    report["h1"] = {"verdict": "pass" if h1_pass else "fail", "contrasts": h1_rows}

    if h2:
        h2_rows = []
        for dataset, method, comparator in h2:
            row, _ = _contrast(aligned[dataset], draws[dataset][(method, comparator)],
                               method, comparator, len(h2), alpha)
            row["lower_bound_positive"] = row["interval_pp"][0] > 0 if h1_pass else None
            h2_rows.append({"dataset": dataset, **row})
        report["h2"] = {"tested": h1_pass, "contrasts": h2_rows}

    if secondary:
        report["secondary"] = [
            {"dataset": dataset, **_contrast(aligned[dataset], draws[dataset][(method, comparator)],
                                             method, comparator, 1, alpha)[0]}
            for dataset, method, comparator in secondary]

    distributions = {(dataset, a, b): values
                     for dataset, by_pair in draws.items() for (a, b), values in by_pair.items()}
    return report, distributions


def load_spec(path) -> tuple[dict, list, list, list]:
    """Read a spec file and load every prediction file it names."""
    path = Path(path)
    spec = json.loads(path.read_text(encoding="utf-8"))
    unknown = set(spec) - {"datasets", "h1", "h2", "secondary"}
    if unknown:
        raise ValueError(f"unknown spec keys {sorted(unknown)}")
    datasets = {}
    for dataset, methods in spec["datasets"].items():
        datasets[dataset] = {}
        for method, files in methods.items():
            datasets[dataset][method] = {
                _seed_id(seed): load_predictions(path.parent / file) for seed, file in files.items()}
    return datasets, spec["h1"], spec.get("h2", []), spec.get("secondary", [])


def main(argv=None):
    parser = argparse.ArgumentParser(description="Confirmatory statistics for single-image students.")
    parser.add_argument("spec", type=Path)
    parser.add_argument("report", type=Path)
    parser.add_argument("--distributions", type=Path,
                        help="also save every bootstrap distribution to this .npz file")
    args = parser.parse_args(argv)
    datasets, h1, h2, secondary = load_spec(args.spec)
    report, distributions = analyze(datasets, h1, h2, secondary)
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
                           encoding="utf-8")
    if args.distributions is not None:
        arrays = {f"{d}/{a}-vs-{b}/{kind}": values[kind]
                  for (d, a, b), values in distributions.items() for kind in values}
        np.savez(args.distributions, **arrays)
    print(json.dumps({"h1": report["h1"]["verdict"],
                      "h2_tested": report.get("h2", {}).get("tested")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
