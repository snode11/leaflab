"""Prespecified paired validation contrasts and per-run tables for E4 BN recalibration."""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np

from experiments.ravd import single_stats
from experiments.ravd.evaluate import write_json
from . import DATASETS, SEEDS
from .bn_diagnostic import compare_arrays, matrix, read
from .jobs_c import E4_ARMS
from .stats_common import align_dataset, bootstrap_dataset_pairs, dataset_rng_seeds, summarize_contrast


def analyze(work, original_runs):
    rows = {}
    inputs = {ds: {} for ds in DATASETS}
    for name, (dataset, arm, seed) in matrix().items():
        path = work / "runs" / name
        record = read(path / "metrics.json")
        reference = original_runs / name
        if (read(path / "config.json") != read(reference / "config.json") or
                record["selected_epoch"] != read(reference / "run_record.json")["selected_epoch"]):
            raise ValueError(f"job identity or selected epoch differs for {name}")
        with np.load(reference / "val_predictions_selected.npz", allow_pickle=False) as ref:
            with np.load(path / "val_predictions_original.npz", allow_pickle=False) as original:
                if not all(f["equal"] for f in compare_arrays(ref, original).values()):
                    raise ValueError(f"local E4 reference differs for {name}")
        rows[name] = record
        for mode in ("original", "recalibrated"):
            pred = single_stats.load_predictions(path / f"val_predictions_{mode}.npz")
            if mode == "original":
                order = np.argsort(pred.image_ids)
                image_ids, labels = pred.image_ids, pred.labels
            elif not (np.array_equal(pred.image_ids, image_ids) and np.array_equal(pred.labels, labels)):
                raise ValueError(f"recalibrated validation order or labels differ for {name}")
            # The E4 evaluator averages the natural logarithm of the unrounded true-class probabilities.
            true_probs = pred.probs[np.arange(len(pred.labels)), pred.labels].astype(np.float64)
            nll = float(-np.log(true_probs).mean())
            if not np.isclose(nll, record[mode]["nll"], rtol=0, atol=1e-12):
                raise ValueError(f"validation NLL differs for {name} {mode}")
            sorted_pred = single_stats.Predictions(*(v[order] for v in pred))
            inputs[dataset].setdefault(f"{arm}/{mode}", {})[seed] = sorted_pred

    seeds = dataset_rng_seeds()
    pairs = [(f"crop_replay/{mode}", f"region_uniform/{mode}") for mode in ("original", "recalibrated")]
    pairs.extend((f"{arm}/recalibrated", f"{arm}/original") for arm in E4_ARMS)
    contrasts = {}
    for dataset in DATASETS:
        data = align_dataset(inputs[dataset], dataset)
        for name, row in rows.items():
            if row["dataset"] != dataset:
                continue
            for mode in ("original", "recalibrated"):
                metric = data.metrics[f"{row['arm']}/{mode}"][row["seed"]]
                if (row[mode]["macro_recall"], row[mode]["accuracy"]) != (float(metric.macro_recall), metric.top1):
                    raise ValueError(f"validation recall or accuracy differs for {name} {mode}")
        per_seed, draws = bootstrap_dataset_pairs(data, pairs, dataset_seed=seeds[dataset], n_boot=20_000)
        contrasts[dataset] = {}
        for a, b in pairs:
            level = "主要" if a == "crop_replay/recalibrated" and b == "region_uniform/recalibrated" and dataset == "aircraft" else "对照或辅助"
            contrasts[dataset][f"{a} - {b}"] = summarize_contrast(per_seed[a, b], draws[a, b], level=level)
    return {"seeds": list(SEEDS), "n_boot": 20_000, "rng_seed": single_stats.RNG_SEED,
            "dataset_rng_seeds": seeds, "interval": "95% paired percentile", "contrasts": contrasts}, rows


def tables(result, rows):
    def entry(c):
        lo, hi = c["interval_pp"]
        return f"{c['mean_pp']:+.3f} | [{lo:+.3f}, {hi:+.3f}]"

    lines = ["## Crop replay 与 region uniform 的验证宏召回差",
             "", "| 数据集 | BN 状态 | 配对均差（pp） | 95% 区间（pp） |", "|---|---|---:|---:|"]
    for ds in ("aircraft", "cub"):
        for mode, title in (("original", "原始"), ("recalibrated", "重标定")):
            c = result["contrasts"][ds][f"crop_replay/{mode} - region_uniform/{mode}"]
            lines.append(f"| {ds.upper() if ds == 'cub' else 'Aircraft'} | {title} | {entry(c)} |")
    lines.extend(["", "## 各臂重标定前后的验证宏召回", "",
                  "| 数据集 | 实验臂 | 原始（%） | 重标定（%） | 配对均差（pp） | 95% 区间（pp） |",
                  "|---|---|---:|---:|---:|---:|"])
    for ds in ("aircraft", "cub"):
        for arm in E4_ARMS:
            arm_rows = [r for r in rows.values() if (r["dataset"], r["arm"]) == (ds, arm)]
            means = [100 * np.mean([r[mode]["macro_recall"] for r in arm_rows]) for mode in ("original", "recalibrated")]
            c = result["contrasts"][ds][f"{arm}/recalibrated - {arm}/original"]
            lines.append(f"| {ds} | {arm} | {means[0]:.3f} | {means[1]:.3f} | {entry(c)} |")
    lines.extend(["", "## 逐作业验证指标", "", "宏召回与准确率单位为 %。NLL 为每张图像的平均负对数似然（自然对数）。", "",
                  "| 数据集 | 实验臂 | 种子 | selected 轮次 | 原始宏召回 | 重标定宏召回 | 原始准确率 | 重标定准确率 | 原始 NLL | 重标定 NLL |",
                  "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|"])
    for ds in ("aircraft", "cub"):
        for arm in E4_ARMS:
            for r in sorted((r for r in rows.values() if (r["dataset"],r["arm"]) == (ds, arm)), key=lambda r: r["seed"]):
                cells = [f"{r[mode][key] * scale:.{digits}f}" for key, scale, digits in
                         (("macro_recall", 100, 3), ("accuracy", 100, 3), ("nll", 1, 6)) for mode in ("original", "recalibrated")]
                lines.append(f"| {ds} | {arm} | {r['seed']} | {r['selected_epoch']} | " + " | ".join(cells) + " |")
    return "\n".join(lines) + "\n"


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("work", type=Path)
    p.add_argument("original_runs", type=Path)
    args = p.parse_args()
    result, rows = analyze(args.work, args.original_runs)
    write_json(args.work / "contrasts.json", result)
    print(tables(result, rows), end="")


if __name__ == "__main__":
    main()
