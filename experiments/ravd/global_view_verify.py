"""Cross-check the frozen global teacher results using integer-weighted photograph counts."""
from __future__ import annotations

import argparse
from math import lcm
from pathlib import Path

import numpy as np

from . import single_stats
from .global_teacher_view import ARMS, PLANS, check, plan_for, read


def verify(work, run_dirs, dataset="aircraft"):
    plan = plan_for(dataset)
    frozen, results = read(work / "frozen.json"), read(work / "results.json")
    check(frozen["plan"] == plan and frozen["seeds"] == results["seeds"], "plan or seeds")
    locations = read(run_dirs)
    runs = {a: {} for a in ARMS}
    for row in frozen["pairs"]:
        arm, seed, name = row["arm"], row["seed"], row["run_name"]
        for key, path in [(arm, Path(locations[name])), (arm + "_prime", work / "inference" / name)]:
            runs[key][seed] = single_stats.load_predictions(path / "test_predictions_selected.npz")
    data = single_stats.align(runs)
    check(len(data.labels) == results["n_images"] and list(data.seeds) == results["seeds"], "coverage")
    sizes = np.bincount(data.labels)
    denominator = lcm(*map(int, sizes))
    weights = denominator // sizes[data.labels]
    scale = 100 / (denominator * len(sizes))
    hits = {k: v * weights for k, v in data.correct.items()}
    for k, v in hits.items():
        np.testing.assert_allclose(v.sum(1) * scale, results["absolute_mr_percent"][k]["per_seed"],
                                   atol=1e-12, rtol=0)
    for k in ("G", "R"):
        per = (hits[k + "_prime"] - hits[k]).sum(1) * scale
        row = results["descriptive"][k + "′ − " + k]
        np.testing.assert_allclose(per, row["per_seed_pp"], atol=1e-12, rtol=0)
        check("p" not in row and "q" not in row, "descriptive test")
    p1 = hits["R_prime"] - hits["G_prime"]
    effects = np.stack([p1, p1 - hits["R"] + hits["G"]])
    spec = plan["statistics"]
    count = len(data.seeds)
    blocks = []
    for sc, pc in single_stats.resample_counts(data.labels, count, spec["n_boot"], spec["rng_seed"]):
        blocks.append(((pc @ effects.transpose(0, 2, 1)) * sc).sum(2))
    draws = np.concatenate(blocks, axis=1)
    ps = []
    for k, sample, matrix in zip(("P1", "P2"), draws, effects, strict=True):
        row = results["primary"][k]
        per = matrix.sum(1)
        point = per.sum()
        delta = abs(sample - point)
        ps.append((1 + np.count_nonzero(delta >= abs(point))) / (1 + len(sample)))
        check(row["p"] == ps[-1] and row["zero_draws"] == np.count_nonzero(sample == 0)
              and row["p_boundary_ties"] == np.count_nonzero(delta == abs(point))
              and row["wins"] == np.count_nonzero(per > 0), k)
        np.testing.assert_allclose(per * scale, row["per_seed_pp"], rtol=0, atol=1e-12)
        qs = np.quantile(sample, [.025, .975, .05, .95])
        np.testing.assert_allclose(np.r_[point, qs] * scale / count,
                                   [row["mean_pp"], *row["ci95_pp"], *row["ci90_pp"]], rtol=0, atol=1e-12)
    for k, p in zip(("P1", "P2"), ps, strict=True):
        check(results["primary"][k]["q"] == min(2 * p, max(ps)), "BH correction")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", choices=PLANS, default="aircraft")
    parser.add_argument("work", type=Path)
    parser.add_argument("run_dirs", type=Path)
    args = parser.parse_args()
    verify(args.work, args.run_dirs, args.dataset)
    label = {"aircraft": "Aircraft", "cub": "CUB"}[args.dataset]
    print(f"Paired {label} results verified.")
