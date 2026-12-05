"""Train-fold-locked class pairs and directed student error counts on held-out photographs."""
from __future__ import annotations

import numpy as np

from experiments.ravd import neighbor_confusion, single_stats, stats


def lock_pairs(training, k=50):
    """Apply the neighbor_confusion pair ranking to verified out-of-fold training logits."""
    if k < 0:
        raise ValueError("k must be nonnegative")
    predictions = training.oof_logits.argmax(axis=-1)
    names = training.manifest["class_names"]
    matrix = stats.confusion_matrix(np.repeat(training.labels, predictions.shape[1]), predictions.ravel(), len(names))
    np.fill_diagonal(matrix, 0)
    symmetric = matrix + matrix.T
    a, b = np.nonzero(np.triu(symmetric >= 2, k=1))
    order = np.lexsort((b, a, -symmetric[a, b]))[:k]
    pairs = [{"a": int(a[i]), "b": int(b[i]), "M_ab": int(matrix[a[i], b[i]]),
              "M_ba": int(matrix[b[i], a[i]]), "S": int(symmetric[a[i], b[i]])} for i in order]
    return {"pairs": pairs, "class_names": names, "k": k, "n_pairs": len(pairs),
            "n_views": int(predictions.size), "split": "train", "teacher_logits": "out_of_fold"}


def compare_runs(locked, runs, spec):
    """Count both directions of every locked pair. Contrasts are M minus each reference."""
    data = single_stats.align(runs)
    lookup = neighbor_confusion._pair_lookup(locked)
    pairs = [{**p, "per_seed": {}, "mean_difference": {}} for p in locked["pairs"]]
    counts, neighbors, methods = {}, {}, {}
    for method, by_seed in runs.items():
        pred = np.stack([by_seed[s].probs.argmax(axis=1) for s in data.seeds])
        ids = lookup[data.labels, pred]
        neighbors[method] = (ids >= 0).astype(np.int8)
        totals = neighbors[method].sum(axis=1)
        methods[method] = {"neighbor_errors": totals.tolist(), "mean_neighbor_errors": float(totals.mean()),
                           "total_errors": (pred != data.labels).sum(axis=1).tolist()}
        # Class-index order gives the direction within an unordered pair.
        counts[method] = np.zeros((len(pairs), len(data.seeds), 2), dtype=np.int64)
        for i, row in enumerate(ids):
            valid = row >= 0
            indices = 2 * row[valid] + (data.labels[valid] > pred[i, valid])
            counts[method][:, i] = np.bincount(indices, minlength=2 * len(pairs)).reshape(-1, 2)
        for p, per_seed in zip(pairs, counts[method]):
            p["per_seed"][method] = per_seed.tolist()
    differences = {ref: neighbors["main"] - neighbors[ref] for ref in ("comparator", "G")}
    samples = {ref: [[], []] for ref in differences}
    for seeds, photos in single_stats.resample_counts(data.labels, len(data.seeds), spec["n_boot"], spec["rng_seed"]):
        for ref, delta in differences.items():
            by_seed = photos @ delta.T
            samples[ref][0].append((seeds * by_seed).sum(axis=1) / len(data.seeds))
            samples[ref][1].append(by_seed.mean(axis=1))
    contrasts = {}
    for ref, delta in differences.items():
        full, fixed = (single_stats.percentile_interval(np.concatenate(blocks), 1, spec["familywise_alpha"])
                       for blocks in samples[ref])
        per_seed = delta.sum(axis=1)
        contrasts[ref] = {"per_seed": per_seed.tolist(), "mean": float(per_seed.mean()),
                          "interval": list(full), "fixed_models_interval": list(fixed)}
        for p, ds in zip(pairs, (counts["main"] - counts[ref]).mean(axis=1)):
            p["mean_difference"][ref] = ds.tolist()
    return {"seed_ids": list(data.seeds), "n_images": len(data.labels), "methods": methods, "main_minus": contrasts,
            "per_pair": pairs, "direction_columns": ["a_to_b", "b_to_a"], "coverage": 1 - spec["familywise_alpha"],
            "n_boot": spec["n_boot"], "rng_seed": spec["rng_seed"]}
