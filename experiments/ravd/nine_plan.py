"""Paired nine-site and symmetric calibration follow-up."""
from math import lcm

import numpy as np
from scipy.stats import false_discovery_control, t

from . import single_stats
from .gcal_plan import _summary, check

DATASETS = ("aircraft", "cub", "cars")
SEEDS = (101, 211, 307, 401, 503)
FAMILIES = {
    "A": [[d, a, b] for d in DATASETS for a, b in
          (("G9", "G"), ("R", "G9"), ("M", "G9"), ("D", "G9"))],
    "B": [[d, "Rcal", "Gcal"] for d in DATASETS[:2]],
}
PLAN = {
    "datasets": list(DATASETS), "seeds": list(SEEDS), "families": FAMILIES,
    "design": "NVIDIA L40 with UUID recorded. MobileNetV3-Large, 352 square, modern_ft, 60 epochs. "
              "Use the archived native RegKL configuration for each dataset and seed, including exact coef_a, "
              "initialization, order, horizontal flips, grid, pooling and shared head. Frozen DINOv2-B/14 formal head.",
    "selection": "Maximum validation macro recall after BN recalibration, earliest epoch for ties. "
                 "Repeat native R s101 for each dataset. Require identical selected epoch and all raw and "
                 "recalibrated validation metrics at all 60 epochs before freeze. Exclude repeats from inference. "
                 "Require a pushed freeze and successful verification before test access.",
    "arms": {
        "G9": "Broadcast the same image's uncalibrated center-crop global KD distribution (T=4) to all nine sites.",
        "Rcal": "Native R with formal_cal global logits divided by the same held-out fold temperature as Gcal. "
                "Keep aligned regional targets unchanged. Aircraft and CUB only.",
        "Gcal": "Reuse 60-epoch Gcal predictions for Aircraft and CUB.",
        "G": "Reuse G_modern", "R": "Reuse aligned RegKL", "M": "Reuse ClassMean", "D": "Reuse Donor",
    },
    "references": "Stage 1 recalibrated G, R and D plus W3 ClassMean for Aircraft and CUB. "
                  "Stage 2 5b for Cars. Reuse existing predictions without retraining.",
    "statistics": {
        "root": 20270319, "n_boot": 20000,
        "sampling": "SeedSequence(root).spawn(3) in dataset order, each child generates one uint64 seed "
                    "for single_stats.resample_counts. Resample photos within class and paired seeds with "
                    "replacement. Share draws across arms and families. For missing seeds restrict comparisons "
                    "to the paired intersection, sharing photo draws and seed positions for equal sample sizes.",
        "metric": "Macro recall differences in pp on the exact integer grid using the LCM of class sizes.",
        "intervals": "Linear percentile intervals at [2.5,97.5] and [5,95].",
        "p": "(1 + count(abs(draw - observed) >= abs(observed))) / (n_boot + 1)",
        "decision": "BH separately within A (12) and B (2). At q <= 0.05 report difference by mean sign. "
                    "Otherwise practical equivalence requires both 90% endpoints strictly inside (-0.5,+0.5) pp. "
                    "All other results are unresolved.",
        "sensitivity": "BY and Holm within each family. Two-sided paired t across seeds (df=4 for five, "
                       "n-1 for incomplete pairs), unadjusted. Zero variance makes the t test undefined.",
    },
    "failures": "Nonfinite loss is missing without retry or seed replacement. Pause per pool rules. "
                "Stop below four paired seeds or on any failed reproduction. Pool retries crashes and OOM from scratch.",
    "descriptive": ["Mean and per-seed MR and selected epochs by arm", "Rcal - R", "Rcal - G"],
    "interpretation": [
        "Positive R - G9 supports information in aligned regional targets beyond the global target at equal structure.",
        "Positive G9 - G with unresolved or equivalent R - G9 means the zero-additional-information structure "
        "can account for the gain. Do not attribute it to regional content. State this in the paper.",
        "Apply both rules to M - G9 and D - G9 for class-mean and borrowed targets respectively.",
        "G9 - G describes structure alone. Unresolved does not establish absence of an effect.",
        "Only positive Aircraft Rcal - Gcal supports a 60-epoch regional gain under shared global calibration. "
        "Otherwise restrict the claim to uncalibrated G. Report CUB as observed.",
    ],
    "disclosure": "Designed after seeing all Stage 1, Stage 2, class-prior and Gcal test results and reviewer "
                  "comments. Both new arms inherit lambda from native uncalibrated RegKL without refitting.",
}


def decision(mean, interval, q):
    if q <= .05:
        return "positive" if mean > 0 else "negative"
    return "equivalent" if -.5 < interval[0] <= interval[1] < .5 else "unresolved"


def _adjust(rows):
    p = np.array([r["p"] for r in rows])
    order = np.argsort(p)
    holm = np.empty_like(p)
    holm[order] = np.minimum(1, np.maximum.accumulate(p[order] * np.arange(len(p), 0, -1)))
    for row, bh, by, h in zip(rows, false_discovery_control(p), false_discovery_control(p, method="by"),
                              holm, strict=True):
        row.update(q=float(bh), by=float(by), holm=float(h), decision=decision(row["mean_pp"], row["ci90_pp"], bh))


def _paired(arms, pairs, seed):
    seeds = sorted(set.intersection(*(set(arms[a]) for a in {v for pair in pairs for v in pair})))
    n = len(seeds)
    check(n >= 4, "insufficient pairs")
    data = single_stats.align({a: {s: runs[s] for s in seeds} for a, runs in arms.items()
                               if set(seeds) <= runs.keys()}, n_seeds=n)
    _, index, sizes = np.unique(data.labels, return_inverse=True, return_counts=True)
    base = lcm(*map(int, sizes))
    denom = base * len(sizes) * n
    effects = np.stack([data.correct[a].astype(np.int64) - data.correct[b] for a, b in pairs])
    # Combine classes of equal size before applying arbitrary-precision weights on large grids.
    groups = [(np.flatnonzero(sizes[index] == size), base // int(size)) for size in np.unique(sizes)]
    large = 2 * denom >= 2**63
    blocks = []
    for sc, pc in single_stats.resample_counts(data.labels, n, PLAN["statistics"]["n_boot"], seed):
        block = np.zeros((len(pairs), len(sc)), dtype=object if large else np.int64)
        for idx, weight in groups:
            hits = pc[:, idx] @ effects[:, :, idx].transpose(0, 2, 1)
            totals = (hits * sc).sum(2)
            block += (totals.astype(object) if large else totals) * weight
        blocks.append(block)
    for (a, b), draws in zip(pairs, np.concatenate(blocks, axis=1), strict=True):
        left, right = ([100 * data.metrics[k][s].macro_recall for s in seeds] for k in (a, b))
        row = _summary(left, right)
        point = (sum(left) - sum(right)) * denom / (100 * n)
        check(point.denominator == 1, "off-grid point")
        delta = np.abs(draws - int(point))
        edge = abs(int(point))
        lo, l90, u90, hi = np.quantile(draws, [.025, .05, .95, .975], method="linear") * (100 / denom)
        diff = np.array(row["per_seed_pp"])
        sd = diff.std(ddof=1)
        stat = None if np.ptp(diff) == 0 else float(diff.mean() * np.sqrt(n) / sd)
        yield dict(row, left=a, right=b, seeds=seeds, ci95_pp=[float(lo), float(hi)],
                   ci90_pp=[float(l90), float(u90)], zero_draws=int(np.count_nonzero(draws == 0)),
                   p_boundary_ties=int(np.count_nonzero(delta == edge)),
                   p=(1 + int(np.count_nonzero(delta >= edge))) / (1 + len(draws)),
                   t=stat, df=n - 1, t_p=None if stat is None else float(2 * t.sf(abs(stat), n - 1)))


def analyze(runs, epochs):
    check(set(runs) == set(DATASETS), "datasets")
    families = {k: [] for k in FAMILIES}
    datasets = {}
    streams = np.random.SeedSequence(PLAN["statistics"]["root"]).spawn(len(DATASETS))
    for d, stream in zip(DATASETS, streams, strict=True):
        arms = runs[d]
        pairs = {(a, b): k for k, rows in FAMILIES.items() for ds, a, b in rows if d == ds}
        check(set(arms) == {a for pair in pairs for a in pair}, "arms")
        absolute, descriptive, groups = {}, {}, {}
        for a, by_seed in arms.items():
            check(set(by_seed) <= set(SEEDS) and len(by_seed) >= 4 and set(by_seed) == set(epochs[d][a]), a)
            data = single_stats.align({a: by_seed}, n_seeds=len(by_seed))
            scores = [100 * data.metrics[a][s].macro_recall for s in data.seeds]
            absolute[a] = dict(seeds=list(data.seeds), per_seed=list(map(float, scores)),
                               mean=float(sum(scores) / len(scores)), epochs=[epochs[d][a][s] for s in data.seeds])
        for a, b in pairs:
            groups.setdefault(tuple(sorted(arms[a].keys() & arms[b].keys())), []).append((a, b))
        seed = int(stream.generate_state(1, dtype=np.uint64)[0])
        for group in groups.values():
            for row in _paired(arms, group, seed):
                families[pairs[row["left"], row["right"]]].append(dict(row, dataset=d))
        if "Rcal" in arms:
            for b in ("R", "G"):
                ss = sorted(arms["Rcal"].keys() & arms[b].keys())
                data = single_stats.align({a: {s: arms[a][s] for s in ss} for a in ("Rcal", b)}, n_seeds=len(ss))
                descriptive["Rcal - " + b] = dict(_summary(*([100 * data.metrics[a][s].macro_recall for s in ss]
                                                             for a in ("Rcal", b))), seeds=ss)
        datasets[d] = dict(absolute_mr_percent=absolute, descriptive=descriptive, rng_seed=seed, n_images=len(data.labels))
    for rows in families.values():
        _adjust(rows)
    return dict(families=families, datasets=datasets)
