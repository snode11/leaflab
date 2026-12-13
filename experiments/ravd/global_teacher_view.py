"""Global-teacher-view controls for the recalibrated MNv3-L student."""
from __future__ import annotations

import argparse
from copy import deepcopy
import json
from fractions import Fraction
from math import lcm
from pathlib import Path

import numpy as np
from scipy.stats import false_discovery_control

from . import single_stats as stats


ARMS = ("G", "R", "G_prime", "R_prime")
RULES = [
    "P1 有正向差異：在全幅教師視圖下，區域項仍有淨收益。必須同時報告 G′ − G，並寫明全幅教師在 Aircraft 上的驗證 MR 較低，所以這不能讀成「在更強的基線下仍有收益」。",
    "P1 未定：不能宣稱在全幅視圖下有淨收益；論文維持把收益限定在中心裁剪教師之上的寫法。",
    "P1 實務等效或負向：照實報告，結論是淨收益依賴全域教師視圖。",
    "只有 P2 有差異時，才能說淨收益的大小隨視圖改變；P2 未定時不得這樣說。",
]
PLAN = {
    "dataset": "aircraft", "student": "mobilenet_v3_large", "recipe": "modern_ft",
    "selection": "Maximum recalibrated validation macro recall, earliest epoch on ties.",
    "primary": {"P1": "R′ − G′", "P2": "(R′ − G′) − (R − G)"},
    "baseline": "Reuse the official Stage 1 G_modern and region_uniform recal test predictions.",
    "descriptive_only": ["G′ − G", "R′ − R", "G MR", "R MR", "G′ MR", "R′ MR"],
    "statistics": {
        "script": "experiments/ravd/single_stats.py", "n_boot": 20000, "rng_seed": 20270115,
        "draws": "Pass rng_seed directly to bootstrap. Resample photos within true classes and paired "
                 "training seeds with replacement. Share each draw across all four arms.",
        "metric": "macro recall, differences in percentage points",
        "intervals": "linear percentiles [2.5, 97.5] and [5, 95]",
        "p": "(1 + count(abs(draw - observed) >= abs(observed))) / (n_boot + 1)",
        "ties": "Report exact zero contrasts and equality at the centered two-sided p boundary separately.",
        "bh_family": ["P1", "P2"], "q_threshold": 0.05, "equivalence_bounds_pp": [-0.5, 0.5],
        "decision": "q <= 0.05 gives difference by mean sign. Otherwise require both 90% endpoints "
                    "strictly inside the bounds for practical equivalence. All other cases are unresolved.",
    },
    "interpretation": RULES,
    "disclosure": "看過原研究測試集結果後設計的後續檢驗。未擬合全域溫度，無法判定最強全域基線下的收益。",
}


PLAN_CUB = deepcopy(PLAN)
PLAN_CUB["dataset"] = "cub"
PLAN_CUB["statistics"]["rng_seed"] = 20270116
PLAN_CUB["disclosure"] = "看過原研究與 Aircraft 全圖檢驗的測試結果後設計的後續檢驗。未重新擬合教師頭或溫度。"
PLAN_CUB["interpretation"] = [
    "P1 有正向差異：在全圖全域教師下，CUB 上的區域項有淨收益。必須同時報告 G′ − G。CUB 兩種視圖的教師驗證 MR 幾乎相同（0.898 vs 0.899），所以不是靠較弱的基線得來；但未擬合溫度，不能說成最強全域基線上的收益。",
    "P1 未定：不能宣稱 CUB 在全圖視圖下有淨收益；論文維持原寫法。",
    "P1 實務等效或負向：照實報告。",
    "只有 P2 有差異時，才能說淨收益的大小隨視圖改變；P2 未定時不得這樣說。",
]
PLANS = {"aircraft": PLAN, "cub": PLAN_CUB}


def plan_for(dataset):
    if dataset not in PLANS:
        raise ValueError(f"unknown dataset: {dataset}")
    return PLANS[dataset]


def check(condition, message):
    if not condition:
        raise ValueError(message)


def read(path):
    return json.loads(Path(path).read_bytes())


def decision(mean, ci90, q):
    if q <= 0.05:
        return "正向差異" if mean > 0 else "負向差異"
    if ci90[0] > -0.5 and ci90[1] < 0.5:
        return "實務等效"
    return "未定"


def _summary(values):
    return {"mean_pp": float(sum(values) / len(values)), "per_seed_pp": list(map(float, values)),
            "wins": sum(v > 0 for v in values), "tied_seeds": sum(v == 0 for v in values)}


def _primary(values, draws, unit):
    # The class sizes and seed count fix the rational grid of every resampled MR.
    # Represent draws in grid units so roundoff cannot split exact ties.
    scaled = draws / float(unit)
    check(np.isfinite(scaled).all() and np.max(np.abs(scaled)) < 2**50, "unrepresentable MR grid")
    ticks = np.rint(scaled).astype(np.int64)
    check(np.max(np.abs(scaled - ticks)) < 1e-5, "off-grid bootstrap draw")
    point = sum(values) / len(values) / unit
    check(point.denominator == 1, "off-grid observed MR")
    dist = np.abs(ticks - int(point))
    edge = abs(int(point))
    lo, lo90, hi90, hi = np.quantile(ticks * float(unit), [.025, .05, .95, .975],
                                     method=stats.QUANTILE_METHOD).tolist()
    return {**_summary(values), "ci95_pp": [lo, hi], "ci90_pp": [lo90, hi90],
            "zero_draws": int(np.count_nonzero(ticks == 0)),
            "p_boundary_ties": int(np.count_nonzero(dist == edge)),
            "p": (1 + int(np.count_nonzero(dist >= edge))) / (1 + len(ticks))}


def analyze(runs, frozen, dataset="aircraft"):
    """Compute only the two registered tests and descriptive MR summaries."""
    check(frozen["plan"] == plan_for(dataset), "analysis plan differs from the registered specification")
    check(set(runs) == set(ARMS), "expected exactly four arms")
    data = stats.align(runs)
    check(list(data.seeds) == frozen["seeds"], "unpaired or incorrect seed IDs")
    spec = frozen["plan"]["statistics"]
    a, b = ("R_prime", "G_prime"), ("R", "G")
    draws = stats.bootstrap(data, [a, b], n_boot=spec["n_boot"], rng_seed=spec["rng_seed"])
    d1, d0 = (draws[p]["seeds_resampled"] for p in (a, b))
    sizes = np.unique(data.labels, return_counts=True)[1]
    unit = Fraction(100, len(data.seeds) * len(sizes) * lcm(*map(int, sizes)))
    scores = {k: [100 * data.metrics[k][s].macro_recall for s in data.seeds] for k in ARMS}

    def diff(left, right):
        return [x - y for x, y in zip(left, right, strict=True)]

    p1 = diff(scores["R_prime"], scores["G_prime"])
    p2 = diff(p1, diff(scores["R"], scores["G"]))
    primary = {"P1": _primary(p1, d1, unit), "P2": _primary(p2, d1 - d0, unit)}
    q_values = false_discovery_control([v["p"] for v in primary.values()], method="bh")
    for row, q in zip(primary.values(), q_values, strict=True):
        row.update(q=float(q), decision=decision(row["mean_pp"], row["ci90_pp"], q))
    return {"seeds": list(data.seeds), "n_images": len(data.image_ids), "primary": primary,
            "absolute_mr_percent": {k: {"mean": float(sum(v) / len(v)), "per_seed": list(map(float, v))}
                                    for k, v in scores.items()},
            "descriptive": {k + "′ − " + k: _summary(diff(scores[k + "_prime"], scores[k]))
                            for k in ("G", "R")}}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", choices=PLANS, default="aircraft")
    print(json.dumps(plan_for(parser.parse_args().dataset), ensure_ascii=False, indent=2))
