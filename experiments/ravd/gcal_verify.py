"""Verify paired macro recall and BH decisions using integer photograph weights."""
from __future__ import annotations

import argparse
from math import lcm
from pathlib import Path

import numpy as np

from . import single_stats
from .gcal_evaluation import authorize, predictions
from .gcal_plan import PLAN, check, decision, read


def close(x, y):
    np.testing.assert_allclose(x, y, atol=1e-12, rtol=0)


def verify(args):
    frozen, source, configs = authorize(args.commit, args.work, args.stage1)
    results = read(args.work / "results.json")
    spec = PLAN["statistics"]
    check(results["freeze_commit"] == args.commit and results["statistics"] == spec
          and results["seeds"] == PLAN["seeds"] and set(results["datasets"]) == set(PLAN["datasets"])
          and results["jobs"] == dict(training=10, inference=10, retries=0, failed=0, nan=0), "metadata")
    family = {}
    for d, runs in predictions(args, frozen, source, configs).items():
        result = results["datasets"][d]
        data = single_stats.align(runs)
        count = len(data.seeds)
        check(list(data.seeds) == results["seeds"] and result["n_images"] == len(data.labels), "coverage")
        epochs = {r["seed"]: r["epoch"] for r in frozen["pairs"] if r["dataset"] == d}
        check(result["selected_epochs"] == [epochs[s] for s in data.seeds], "epochs")
        _, inverse, sizes = np.unique(data.labels, return_inverse=True, return_counts=True)
        base = lcm(*map(int, sizes))
        weights = base // sizes[inverse]
        scale = 100 / (base * len(sizes))
        hits = {a: v * weights for a, v in data.correct.items()}
        for a, matrix in hits.items():
            mr = result["absolute_mr_percent"][a]
            close(matrix.sum(1) * scale, mr["per_seed"])
            close(matrix.sum() * scale / count, mr["mean"])
        desc = result["descriptive"]["R − G"]
        check("p" not in desc and "q" not in desc, "descriptive test")
        effects = np.stack([hits["R"] - hits["Gc"], hits["Gc"] - hits["G"]])
        blocks = []
        for sc, pc in single_stats.resample_counts(data.labels, count, spec["n_boot"], spec["rng_seed"]):
            blocks.append(((pc @ effects.transpose(0, 2, 1)) * sc).sum(2))
        keys = ("P1", "P3") if d == "aircraft" else ("P2", "P4")
        check(set(result["primary"]) == set(keys), "primary family")
        for key, sample, matrix in zip(keys, np.concatenate(blocks, axis=1), effects, strict=True):
            row = family[key] = result["primary"][key]
            point = matrix.sum()
            delta = abs(sample - point)
            check(row["p"] == (1 + np.count_nonzero(delta >= abs(point))) / (1 + len(sample))
                  and row["zero_draws"] == np.count_nonzero(sample == 0)
                  and row["p_boundary_ties"] == np.count_nonzero(delta == abs(point)), key)
            close(np.quantile(sample, [.025, .975, .05, .95]) * scale / count,
                  [*row["ci95_pp"], *row["ci90_pp"]])
        for row, matrix in zip([family[k] for k in keys] + [desc], [*effects, hits["R"] - hits["G"]], strict=True):
            per = matrix.sum(1)
            close(per * scale, row["per_seed_pp"])
            close(per.sum() * scale / count, row["mean_pp"])
            check(row["wins"] == np.count_nonzero(per > 0) and row["losses"] == np.count_nonzero(per < 0)
                  and row["tied_seeds"] == np.count_nonzero(per == 0), "seed signs")
    q = 1.
    for rank, row in zip(range(4, 0, -1), sorted(family.values(), key=lambda r: -r["p"]), strict=True):
        q = min(q, row["p"] * 4 / rank)
        close(q, row["q"])
        check(row["decision"] == decision(row["mean_pp"], row["ci90_pp"], q), "decision")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("commit")
    for key in ("work", "stage1", "run_dirs"):
        parser.add_argument(key, type=Path)
    verify(parser.parse_args())
    print("Verified both datasets and the four paired contrasts.")
