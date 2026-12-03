"""Lock unordered class pairs on teacher validation views and compare student image errors.

Contrasts are method minus reference, in numbers of images averaged over the
same fixed seeds. The percentile intervals resample the same images for every
method and seed.
"""
from __future__ import annotations

import argparse
import glob
import json
from pathlib import Path
import re

import numpy as np

from . import diagnostics, selection, stats, teacher
from .evaluate import write_json
from .weight_tables import split_arrays


N_BOOT = 10_000
RNG_SEED = 20261210


def lock_pairs(teacher_dir, manifest_path, k=50):
    if k < 0:
        raise ValueError("k must be nonnegative")
    directory, manifest_path = Path(teacher_dir), Path(manifest_path)
    manifest = json.loads(manifest_path.read_bytes())
    if manifest["schema"] != "ravd_split_manifest_v1":
        raise ValueError("expected ravd_split_manifest_v1")
    _, ids, labels = split_arrays(manifest, "val")
    features, _ = diagnostics._cache(directory, "val_views", manifest, "val", ids, labels)
    n_classes = len(manifest["class_names"])
    with np.load(directory / "formal_head.npz", allow_pickle=False) as head:
        W, b = head["W"], head["b"]
    if W.shape != (n_classes, features.shape[-1]) or b.shape != (n_classes,):
        raise ValueError("formal_head.npz dimensions differ from class_names or val_views features")
    logits = teacher.head_logits(features, W, b)
    if not np.isfinite(logits).all():
        raise ValueError("non-finite formal validation logits")
    predictions = logits.argmax(axis=-1)
    matrix = stats.confusion_matrix(np.repeat(labels, predictions.shape[1]), predictions.ravel(), n_classes)
    np.fill_diagonal(matrix, 0)
    symmetric = matrix + matrix.T
    class_a, class_b = np.nonzero(np.triu(symmetric >= 2, k=1))
    order = np.lexsort((class_b, class_a, -symmetric[class_a, class_b]))[:k]
    pairs = [{"a": int(x), "b": int(y), "S": int(symmetric[x, y]),
              "M_ab": int(matrix[x, y]), "M_ba": int(matrix[y, x])}
             for x, y in zip(class_a[order], class_b[order])]
    return {"pairs": pairs, "k": k, "n_pairs": len(pairs), "n_views": int(predictions.size),
            "class_names": manifest["class_names"], "manifest_path": str(manifest_path.resolve())}


def _run_files(specs, reference):
    runs = {}
    for spec in specs:
        method, separator, pattern = spec.partition("=")
        if not separator or not method.strip() or not pattern or method in runs:
            raise ValueError(f"expected a distinct METHOD=GLOB, got {spec!r}")
        paths = {}
        for filename in sorted(glob.iglob(str(Path(pattern).expanduser()), recursive=True)):
            path = Path(filename)
            if not path.is_file() or path.suffix != ".npz":
                raise ValueError(f"{method}: expected a prediction NPZ file at {path}")
            seeds = {int(s) for s in re.findall(r"_s([0-9]+)(?=$|[/_.-])", path.absolute().as_posix())}
            if len(seeds) != 1:
                raise ValueError(f"{path}: expected one unambiguous _s<seed> in the prediction path")
            if (path.name != selection._PREDICTIONS
                    and (path.name.startswith("test_") or not re.search(r"_s[0-9]+\.npz$", path.name))):
                raise ValueError(f"{path}: expected val_predictions_selected.npz or a returned run NPZ")
            seed = seeds.pop()
            if seed in paths:
                raise ValueError(f"{method}: duplicate seed {seed} in {paths[seed]} and {path}")
            paths[seed] = path
        if not paths:
            raise ValueError(f"{method}: no prediction files match {pattern!r}")
        runs[method] = dict(sorted(paths.items()))
    if reference not in runs:
        raise ValueError(f"reference method {reference!r} is missing from --runs")
    for method, paths in runs.items():
        if paths.keys() != runs[reference].keys():
            raise ValueError(f"{method} and {reference} have different seed sets: "
                             f"{list(paths)} versus {list(runs[reference])}")
    return runs


def _pair_lookup(locked):
    n_classes = len(locked["class_names"])
    lookup = np.full((n_classes, n_classes), -1, dtype=np.intp)
    for i, pair in enumerate(locked["pairs"]):
        a, b = pair["a"], pair["b"]
        if type(a) is not int or type(b) is not int or not 0 <= a < b < n_classes:
            raise ValueError(f"invalid locked pair {(a, b)} for {n_classes} classes")
        if lookup[a, b] != -1:
            raise ValueError(f"duplicate locked pair {(a, b)}")
        lookup[a, b] = lookup[b, a] = i
    return lookup


def _count_intervals(photo_counts, reference, n_seeds):
    """Bootstrap signed counts summed across seeds, dividing each draw by the seed count."""
    rng = np.random.default_rng(RNG_SEED)
    n_images = len(photo_counts[reference])
    differences = {name: counts - photo_counts[reference] for name, counts in photo_counts.items()}
    sampled = {name: np.empty(N_BOOT, dtype=np.float64) for name in differences}
    for start in range(0, N_BOOT, 128):
        stop = min(start + 128, N_BOOT)
        indices = rng.integers(n_images, size=(stop - start, n_images))
        for name, delta in differences.items():
            sampled[name][start:stop] = delta[indices].sum(axis=1) / n_seeds
    return {name: np.quantile(values, [0.025, 0.975]).tolist() for name, values in sampled.items()}


def compare_runs(pairs_path, run_specs, reference):
    locked = json.loads(Path(pairs_path).read_bytes())
    lookup = _pair_lookup(locked)
    runs = _run_files(run_specs, reference)
    seeds = list(runs[reference])
    first = runs[reference][seeds[0]]
    with np.load(first, allow_pickle=False) as archive:
        image_ids, labels = archive["image_ids"], archive["labels"]
    if (image_ids.ndim != 1 or not image_ids.size or image_ids.dtype.kind not in "UiuS"
            or len(np.unique(image_ids)) != len(image_ids) or labels.shape != image_ids.shape):
        raise ValueError(f"{first}: expected unique image_ids and one label per image")

    methods, photo_counts = {}, {}
    per_pair = [{"a": p["a"], "b": p["b"], "mean_counts": {}} for p in locked["pairs"]]
    for method, paths in runs.items():
        predictions = []
        for path in paths.values():
            pred, _ = selection._predictions(path.read_bytes(), str(path), image_ids, labels, len(lookup))
            predictions.append(pred)
        predictions = np.stack(predictions)
        pair_ids = lookup[labels, predictions]
        neighbor = pair_ids >= 0
        photo_counts[method] = neighbor.sum(axis=0)
        counts = neighbor.sum(axis=1)
        errors = (predictions != labels).sum(axis=1)
        methods[method] = {
            "per_seed": {str(s): {"neighbor_errors": int(count), "total_errors": int(error)}
                         for s, count, error in zip(seeds, counts, errors)},
            "mean_neighbor_errors": float(counts.mean()), "mean_total_errors": float(errors.mean()),
        }
        pair_counts = np.bincount(pair_ids[neighbor], minlength=len(per_pair))
        for pair, count in zip(per_pair, pair_counts):
            pair["mean_counts"][method] = int(count) / len(seeds)

    intervals = _count_intervals(photo_counts, reference, len(seeds))
    baseline = methods[reference]["per_seed"]
    for method, result in methods.items():
        differences = []
        for seed, run in result["per_seed"].items():
            delta = run["neighbor_errors"] - baseline[seed]["neighbor_errors"]
            run["neighbor_difference"] = delta
            differences.append(delta)
        result["mean_neighbor_difference"] = float(np.mean(differences))
        result["neighbor_difference_ci95"] = intervals[method]
    return {
        "reference": reference, "seed_ids": seeds, "n_images": len(image_ids),
        "class_names": locked["class_names"], "pairs_path": str(Path(pairs_path).resolve()),
        "n_boot": N_BOOT, "rng_seed": RNG_SEED, "methods": methods, "per_pair": per_pair,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    lock = commands.add_parser("lock", help="lock class pairs from all ten teacher validation views")
    lock.add_argument("--teacher-dir", type=Path, required=True)
    lock.add_argument("--manifest", type=Path, required=True)
    lock.add_argument("--k", type=int, default=50)
    compare = commands.add_parser("compare", help="compare student image counts over paired seeds")
    compare.add_argument("--pairs", type=Path, required=True)
    compare.add_argument("--runs", nargs="+", action="extend", required=True, metavar="METHOD=GLOB")
    compare.add_argument("--reference", required=True)
    for command in (lock, compare):
        command.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    if args.command == "lock":
        result = lock_pairs(args.teacher_dir, args.manifest, args.k)
    else:
        result = compare_runs(args.pairs, args.runs, args.reference)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    write_json(args.out, result)


if __name__ == "__main__":
    main()
