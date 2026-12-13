"""Preregistered comparisons against a calibrated center-crop global teacher."""
from __future__ import annotations

import json
from fractions import Fraction
from math import lcm
from pathlib import Path

import numpy as np
from scipy.stats import false_discovery_control

from . import single_stats as stats

ARMS = ("G", "R", "Gc")
RULES = [
    "P1 正向時，Aircraft 的區域項對中心裁剪教師的校準與未校準全域基線皆有淨收益。不得外推到全幅視圖或其他教師。",
    "P1 未定、實務等效或負向時，淨收益的主張依賴未校準 G，限於相對於未校準 G 的比較。",
    "P2 照實報告，僅正向差異支持 CUB 有淨收益。",
    "P3、P4 僅描述校準對 60 epoch G 的影響。未定時不得聲稱有幫助或沒有影響。",
    "須揭露 RegKL 的 λ 沿用未校準基底的原生值。",
]
PLAN = {
    "datasets": ["aircraft", "cub"], "student": "mobilenet_v3_large", "recipe": "modern_ft",
    "input_resolution": 352, "epochs": 60, "seeds": [101, 211, 307, 401, 503],
    "teacher": "Frozen DINOv2-B/14 with a linear head and the center-crop global view.",
    "arms": {"G": "Stage 1 G_modern, reuse predictions", "R": "Stage 1 RegKL, reuse predictions",
             "Gc": "G_modern with method_params.global_target = formal_cal"},
    "selection": "Maximum recalibrated validation macro recall, earliest epoch on ties.",
    "primary": {"P1": ["aircraft", "R", "Gc"], "P2": ["cub", "R", "Gc"],
                "P3": ["aircraft", "Gc", "G"], "P4": ["cub", "Gc", "G"]},
    "descriptive_only": ["mean and per-seed MR by dataset and arm", "native R − G",
                         "per-seed wins, ties and losses", "selected Gc epochs"],
    "statistics": {
        "script": "experiments/ravd/single_stats.py", "n_boot": 20000, "rng_seed": 20270301,
        "draws": "Call resample_counts separately with the registered seed for each dataset. "
                 "Resample photos within true classes and paired seeds with replacement. "
                 "Share draws across all three arms. Count exact ties on the integer MR grid.",
        "metric": "macro recall, differences in percentage points",
        "intervals": "linear percentiles [2.5, 97.5] and [5, 95]",
        "p": "(1 + count(abs(draw - observed) >= abs(observed))) / (n_boot + 1)",
        "bh_family": ["P1", "P2", "P3", "P4"], "q_threshold": 0.05,
        "equivalence_bounds_pp": [-0.5, 0.5],
        "decision": "q <= 0.05 gives difference by mean sign. Otherwise both 90% endpoints must be "
                    "strictly inside the bounds for practical equivalence. All other cases are unresolved.",
    },
    "interpretation": RULES,
    "hardware": {"gpu": "NVIDIA L40", "constraint": "All ten Gc runs use the same GPU model as Stage 1."},
    "disclosure": [
        "本檢驗在看過原研究測試結果後設計。已知 20 epoch 的 I091 Aircraft Gcal−G +0.43 [−0.42, 1.26] pp、"
        "I093 CUB Gcal−G +0.31 pp 和 I095 Aircraft Gcal−RegKL −1.33 [−2.36, −0.31] pp。",
        "每個交叉擬合頭在 train 的其餘四折訓練，在保留的第 k 折以 NLL 擬合 τ_k。"
        "每張訓練圖的全訓練集正式頭 logits 除以所屬折的 τ_k。溫度擬合不使用驗證或測試資料。",
        "RegKL 的 λ 沿用未校準基底的原生值，沒有為校準基底重擬合。",
    ],
}


def check(condition, message):
    if not condition:
        raise ValueError(message)


def read(path):
    return json.loads(Path(path).read_bytes())


def decision(mean, ci90, q):
    spec = PLAN["statistics"]
    if q <= spec["q_threshold"]:
        return "正向差異" if mean > 0 else "負向差異"
    low, high = spec["equivalence_bounds_pp"]
    return "實務等效" if low < ci90[0] <= ci90[1] < high else "未定"


def _summary(left, right):
    values = [a - b for a, b in zip(left, right, strict=True)]
    return {"mean_pp": float(sum(values) / len(values)), "per_seed_pp": list(map(float, values)),
            "wins": sum(x > 0 for x in values), "losses": sum(x < 0 for x in values),
            "tied_seeds": sum(x == 0 for x in values)}


def _dataset(data, pairs, spec):
    order = np.argsort(data.labels, kind="stable")
    _, starts, sizes = np.unique(data.labels[order], return_index=True, return_counts=True)
    count = len(data.seeds)
    base = lcm(*map(int, sizes))
    denominator = base * len(sizes) * count
    check(2 * denominator < 2**63, "MR grid overflow")
    weights = base // sizes
    scores = {k: [100 * data.metrics[k][s].macro_recall for s in data.seeds] for k in ARMS}
    effects = np.stack([data.correct[a].astype(np.int64) - data.correct[b] for a, b in pairs.values()])
    effects = effects[:, :, order]
    blocks = []
    for sc, pc in stats.resample_counts(data.labels, count, spec["n_boot"], spec["rng_seed"]):
        sums = np.add.reduceat(pc[:, order][:, None, None, :] * effects, starts, axis=-1)
        blocks.append(((sums @ weights) * sc[:, None, :]).sum(axis=-1))
    primary = {}
    for (key, (a, b)), draws in zip(pairs.items(), np.concatenate(blocks).T, strict=True):
        row = _summary(scores[a], scores[b])
        point = (sum(scores[a]) - sum(scores[b])) * Fraction(denominator, 100 * count)
        check(point.denominator == 1, "off-grid MR")
        delta, edge = np.abs(draws - int(point)), abs(int(point))
        lo, l90, u90, hi = np.quantile(draws, [.025, .05, .95, .975], method=stats.QUANTILE_METHOD)
        unit = 100 / denominator
        primary[key] = dict(row, ci95_pp=[lo * unit, hi * unit], ci90_pp=[l90 * unit, u90 * unit],
                            zero_draws=int(np.count_nonzero(draws == 0)),
                            p_boundary_ties=int(np.count_nonzero(delta == edge)),
                            p=(1 + int(np.count_nonzero(delta >= edge))) / (1 + len(draws)))
    return {"n_images": len(data.labels), "primary": primary,
            "absolute_mr_percent": {a: {"mean": float(sum(v) / count), "per_seed": list(map(float, v))}
                                    for a, v in scores.items()},
            "descriptive": {"R − G": _summary(scores["R"], scores["G"])}}


def analyze(runs, frozen):
    check(frozen["plan"] == PLAN and frozen["seeds"] == PLAN["seeds"], "analysis plan or seeds")
    check(set(runs) == set(PLAN["datasets"]), "dataset coverage")
    spec = PLAN["statistics"]
    datasets, family = {}, {}
    for name, arms in runs.items():
        check(set(arms) == set(ARMS), "arm coverage")
        data = stats.align(arms)
        check(list(data.seeds) == frozen["seeds"], "seed coverage")
        pairs = {k: (a, b) for k, (d, a, b) in PLAN["primary"].items() if d == name}
        result = datasets[name] = _dataset(data, pairs, spec)
        epochs = {r["seed"]: r["epoch"] for r in frozen["pairs"] if r["dataset"] == name}
        result["selected_epochs"] = [epochs[s] for s in data.seeds]
        family.update(result["primary"])
    rows = [family[k] for k in spec["bh_family"]]
    for row, q in zip(rows, false_discovery_control([r["p"] for r in rows], method="bh"), strict=True):
        row.update(q=float(q), decision=decision(row["mean_pp"], row["ci90_pp"], q))
    return {"seeds": frozen["seeds"], "statistics": spec, "datasets": datasets}
