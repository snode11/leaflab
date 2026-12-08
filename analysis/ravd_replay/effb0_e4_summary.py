"""Verify returned EfficientNet-B0 E4 results and compute paired validation contrasts."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import math
import os
from pathlib import Path

import numpy as np

from experiments.ravd.evaluate import atomic_output, write_json
from experiments.ravd.train import config_sha256
from . import DATASETS, SEEDS
from .bn_diagnostic import read
from .bnfix_checks import check_history
from .bnfix_summary import sorted_predictions, verify_selected
from .effb0_e4_jobs import checked_config, load_jobs
from .jobs_c import MODERN_EPOCHS
from .stats_common import (align_dataset, bootstrap_dataset_pairs, dataset_rng_seeds,
                           format_contrast_table, load_run_prediction, summarize_contrast)

G_RAW = "G_modern/raw"
G_RECAL = "G_modern/raw/recal"
UNIFORM = "region_uniform/val_recal"
UNIFORM_RAW = "region_uniform/val_recal/raw"
CROP_RECAL = "crop_replay/val_recal"
CROP_RAW_AT_SEL = "crop_replay/val_recal/raw"
CROP_BATCH = "crop_replay/crop_bn_batch"
CROP_BATCH_RECAL = "crop_replay/crop_bn_batch/recal"

PAIRS = (
    (UNIFORM, G_RAW),
    (UNIFORM, G_RECAL),
    (CROP_RECAL, UNIFORM),
    (CROP_BATCH, UNIFORM),
    (CROP_BATCH, G_RAW),
    (CROP_RECAL, G_RAW),
    (CROP_BATCH, CROP_RECAL),
    (CROP_BATCH, CROP_BATCH_RECAL),
    (CROP_RECAL, CROP_RAW_AT_SEL),
)
PRIMARY_PAIRS = {(UNIFORM, G_RAW), (CROP_RECAL, UNIFORM), (CROP_BATCH, UNIFORM)}
N_BOOT = 20_000


def analyze(work: Path, *, device: str | None = None, workers: int = 4,
            data_paths: dict | None = None, n_boot: int = N_BOOT) -> dict:
    manifest = work / "configs" / "manifest.json"
    errors: list[str] = []
    jobs: list[dict] = []
    counts = {"selected": 0, "total": 0}
    inputs = {ds: defaultdict(dict) for ds in DATASETS}
    contrasts = {}
    distributions = defaultdict(dict)
    bn_trajectory = defaultdict(lambda: defaultdict(list))
    seeds = dataset_rng_seeds()
    try:
        rows = load_jobs(manifest)
    except Exception as exc:
        errors.append(f"作业清单：{exc}")
        rows = []
    counts["total"] = len(rows)

    for row in rows:
        name, ds, arm, group, seed = (row[k] for k in ("run_name", "dataset", "arm", "group", "seed"))
        directory = work / "runs" / name
        try:
            cfg = checked_config(manifest, row)
            if read(directory / "config.json") != cfg:
                raise ValueError("训练配置与作业清单不同")
            pred, record, _ = load_run_prediction(
                directory, expected_run_name=name, expected_dataset=ds,
                expected_seed=seed, max_epoch=MODERN_EPOCHS,
            )
            if record["config_sha256"] != config_sha256(cfg):
                raise ValueError("训练记录与配置不同")
            history = read(directory / "history.json")
            check_history(history, MODERN_EPOCHS)
            mode = cfg["selection_source"]
            key = "val_metrics_raw" if mode == "raw" else "val_metrics"
            best = max(history, key=lambda h: h[key]["macro_recall"])
            best_raw = max(history, key=lambda h: h["val_metrics_raw"]["macro_recall"])
            last = history[-1]
            epoch = best["epoch"]
            if record["selected_epoch"] != epoch:
                raise ValueError("选中轮次与指定口径的首个最佳轮次不同")

            label = f"{arm}/{group}"
            other = "recal" if mode == "raw" else "raw"
            inputs[ds][label][seed] = pred
            inputs[ds][f"{label}/{other}"][seed] = sorted_predictions(
                directory / f"val_predictions_selected_{other}.npz"
            )
            distributions[ds].setdefault(label, {})[seed] = epoch
            bn_trajectory[ds][label].append({
                "seed": seed,
                "selected_epoch": epoch,
                "raw_best_epoch": best_raw["epoch"],
                "raw_best_recall": best_raw["val_metrics_raw"]["macro_recall"],
                "epoch60_raw_recall": last["val_metrics_raw"]["macro_recall"],
                "epoch60_recal_recall": last["val_metrics"]["macro_recall"],
                "epoch60_raw_nll": last["val_metrics_raw"]["nll"],
                "epoch60_recal_nll": last["val_metrics"]["nll"],
            })
            jobs.append({
                **row,
                "epoch": epoch,
                "raw_best_epoch": best_raw["epoch"],
                "raw_best": best_raw["val_metrics_raw"]["macro_recall"],
                "raw": best["val_metrics_raw"]["macro_recall"],
                "recal": best["val_metrics"]["macro_recall"],
                "raw_accuracy": best["val_metrics_raw"]["accuracy"],
                "recal_accuracy": best["val_metrics"]["accuracy"],
                "raw_nll": best["val_metrics_raw"]["nll"],
                "recal_nll": best["val_metrics"]["nll"],
                "epoch60_raw": last["val_metrics_raw"]["macro_recall"],
                "epoch60_recal": last["val_metrics"]["macro_recall"],
            })
            verify_selected(directory, cfg, epoch, best[key], device, workers, data_paths or {})
            counts["selected"] += 1
        except Exception as exc:
            errors.append(f"{name} 验收：{exc}")

    arm_means = defaultdict(dict)
    for ds in DATASETS:
        try:
            data = align_dataset(inputs[ds], ds)
            for row in jobs:
                if row["dataset"] != ds:
                    continue
                label = f"{row['arm']}/{row['group']}"
                selected = "raw" if row["group"] in ("raw", "crop_bn_batch") else "recal"
                for mode in ("raw", "recal"):
                    key_label = label if mode == selected else f"{label}/{mode}"
                    measured = data.metrics[key_label][row["seed"]]
                    if float(measured.macro_recall) != row[mode]:
                        raise ValueError(f"{row['run_name']} {mode} 宏召回与同轮预测不同")
                    if measured.top1 != row[f"{mode}_accuracy"]:
                        raise ValueError(f"{row['run_name']} {mode} 准确率与同轮预测不同")
                    if not math.isclose(measured.nll, row[f"{mode}_nll"], rel_tol=1e-12, abs_tol=1e-12):
                        raise ValueError(f"{row['run_name']} {mode} NLL 与同轮预测不同")
            for label, seed_metrics in data.metrics.items():
                arm_means[ds][label] = float(np.mean([m.macro_recall for m in seed_metrics.values()])) * 100.0
            ps, draws = bootstrap_dataset_pairs(data, PAIRS, dataset_seed=seeds[ds], n_boot=n_boot)
            contrasts[ds] = {
                f"{a} − {b}": summarize_contrast(
                    ps[a, b], draws[a, b],
                    level="主要" if ds == "aircraft" and (a, b) in PRIMARY_PAIRS else "辅助",
                )
                for a, b in PAIRS
            }
        except Exception as exc:
            errors.append(f"{ds} 配对统计：{exc}")

    return {
        "passed": not errors,
        "acceptance": counts,
        "local_replay_device": device,
        "errors": errors,
        "arm_means_pct": {ds: dict(v) for ds, v in arm_means.items()},
        "contrasts": contrasts,
        "bn_trajectory": {ds: dict(v) for ds, v in bn_trajectory.items()},
        "seeds": list(SEEDS),
        "n_boot": n_boot,
        "dataset_rng_seeds": seeds,
        "coverage": 0.95,
        "epochs_by_seed": {ds: dict(v) for ds, v in distributions.items()},
        "jobs": jobs,
    }


def markdown(result: dict) -> str:
    title = "E4 EfficientNet-B0 现代微调复现与 BN 验证结果"
    lines = [f"# {title}" if result["passed"] else f"# 验收失败 · {title}", "", "## 核心读数", ""]
    contrasts = result["contrasts"]
    if not result["passed"]:
        lines.extend(["**验收未通过，以下读数不作正式结论（详见下方验收错误）。**", ""])
    for ds in ("aircraft", "cub"):
        if ds not in contrasts:
            continue
        c = contrasts[ds]
        lines.append(f"### {ds}")
        lines.append("")
        for key in (f"{UNIFORM} − {G_RAW}", f"{CROP_RECAL} − {UNIFORM}", f"{CROP_BATCH} − {UNIFORM}"):
            if key in c:
                item = c[key]
                lo, hi = item["interval_pp"]
                lines.append(
                    f"- `{key}`: **{item['mean_pp']:+.3f} pp**，95% 区间 [{lo:+.3f}, {hi:+.3f}] pp"
                    f"（正种子 {item['positive_seeds']}/5，{item['direction']}）"
                )
        lines.append("")

    lines.extend([
        "宏召回差以百分点（pp）表示。各类别内重抽图像，五个种子配对重抽，共 20,000 次，取 2.5% 和 97.5% 分位数。",
        "",
        "## 配对对照",
        "",
    ])
    for ds in ("aircraft", "cub"):
        if ds in contrasts:
            lines.extend([f"### {ds}", "", *format_contrast_table(contrasts[ds], include_flips=False), ""])

    lines.extend(["## BN 漂移与第 60 轮轨迹汇总", "",
                  "| 数据集 | 实验臂 | 选中轮 raw (%) | 选中轮 recal (%) | 原始最佳轮均值 (%) | 第 60 轮 raw (%) | 第 60 轮 recal (%) |",
                  "|---|---|---:|---:|---:|---:|---:|"])
    for ds in ("aircraft", "cub"):
        ds_jobs = [j for j in result["jobs"] if j["dataset"] == ds]
        by_label = defaultdict(list)
        for j in ds_jobs:
            by_label[f"{j['arm']}/{j['group']}"].append(j)
        for label in sorted(by_label):
            rows = by_label[label]
            mean = lambda k: 100.0 * sum(r[k] for r in rows) / len(rows)
            lines.append(
                f"| {ds} | {label} | {mean('raw'):.2f} | {mean('recal'):.2f} | "
                f"{mean('raw_best'):.2f} | {mean('epoch60_raw'):.2f} | {mean('epoch60_recal'):.2f} |"
            )

    counts = result["acceptance"]
    lines.extend([
        "", "## 验收", "",
        f"选中权重严格载入并逐数组复现同轮验证预测的作业为 {counts['selected']}/{counts['total']}。",
    ])
    device = result["local_replay_device"]
    lines.append(
        f"验证预测在本地 {device} 上重新推理并逐字节核对。" if device else
        "验证预测在 L40 上重新推理，本地严格载入回传权重，逐字节核对复算数组与选中预测。"
    )
    if result["errors"]:
        lines.append("")
        lines.extend(f"- {error}" for error in result["errors"])

    lines.extend([
        "", "## 逐作业验证指标", "",
        "| 作业 | 选轮 | 原始最佳轮 | 同轮 raw (%) | 同轮 recal (%) | 第 60 轮 raw (%) | 第 60 轮 recal (%) | raw NLL | recal NLL |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ])
    for row in result["jobs"]:
        lines.append(
            f"| {row['run_name']} | {row['epoch']} | {row['raw_best_epoch']} | "
            f"{100 * row['raw']:.3f} | {100 * row['recal']:.3f} | "
            f"{100 * row['epoch60_raw']:.3f} | {100 * row['epoch60_recal']:.3f} | "
            f"{row['raw_nll']:.6f} | {row['recal_nll']:.6f} |"
        )

    lines.extend(["", "## 选轮分布", "", "| 数据集 | 实验臂 / 组 | 轮次 × 作业数 |", "|---|---|---|"])
    for ds, groups in result["epochs_by_seed"].items():
        for group, by_seed in sorted(groups.items()):
            distribution = "，".join(f"{ep} × {n}" for ep, n in sorted(Counter(by_seed.values()).items()))
            lines.append(f"| {ds} | {group} | {distribution} |")
    return "\n".join(lines) + "\n"


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("work", type=Path, help="EffB0 E4 scheduler work directory")
    p.add_argument("--device", help="rerun strict inference locally instead of checking returned L40 replay")
    p.add_argument("--workers", type=int, default=4)
    p.add_argument("--data-paths", type=Path, help="local replay JSON mapping dataset to manifest_path and image_root")
    p.add_argument("--n-boot", type=int, default=N_BOOT)
    args = p.parse_args(argv)
    if args.device and args.device.startswith("cuda"):
        os.environ.setdefault("CUBLAS_WORKSPACE_CONFIG", ":4096:8")
    result = analyze(args.work, device=args.device, workers=args.workers,
                     data_paths=read(args.data_paths) if args.data_paths else {},
                     n_boot=args.n_boot)
    write_json(args.work / "contrasts.json", result)
    with atomic_output(args.work / "REPORT.md") as stream:
        stream.write(markdown(result).encode("utf-8"))
    print((args.work / "REPORT.md").resolve())
    return int(not result["passed"])


if __name__ == "__main__":
    raise SystemExit(main())
