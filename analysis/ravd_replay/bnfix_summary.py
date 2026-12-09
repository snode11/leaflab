"""Verify returned E4 BN results and compute the prespecified paired validation contrasts."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import math
import os
from pathlib import Path

import numpy as np

from experiments.ravd import single_stats
from experiments.ravd.data.dataset import file_sha256
from experiments.ravd.evaluate import atomic_output, write_json
from experiments.ravd.train import config_sha256
from . import DATASETS, SEEDS
from .bn_diagnostic import read
from .bnfix_checks import check_arrays, check_history, check_numbers, compare_trajectory, load_selected, reproduce_selected
from .bnfix_jobs import checked_config, load_jobs
from .jobs_c import MODERN_EPOCHS
from .stats_common import (align_dataset, bootstrap_dataset_pairs, dataset_rng_seeds, format_contrast_table,
                           load_run_prediction, summarize_contrast)

CROP = "crop_replay/val_recal"
UNIFORM = "region_uniform/val_recal"
BATCH = "crop_replay/crop_bn_batch"
PAIRS = ((CROP, UNIFORM), (BATCH, "region_uniform/E4"), (BATCH, CROP), (BATCH, BATCH + "/recal"))
N_BOOT = 20_000


def interpretation(interval):
    lo, hi = interval
    if lo <= 0 <= hi:
        return "(i) 区间含 0。按预登记判读，诊断中残余约 2 个百分点来自失配 BN 下的选轮。"
    if hi < 0:
        return "(ii) 区间整体低于 0。按预登记判读，残余差距来自裁剪训练动态。"
    return "(iii) 区间整体高于 0。此结果属于预登记中的其他情况。"


def verify_selected(directory, cfg, epoch, metrics, device, workers, data_paths):
    if device is None:
        proof = read(directory / "reproduction.json")
        if proof["checkpoint_sha256"] != file_sha256(directory / "selected.pt"):
            raise ValueError("回传选中权重与严格载入时的权重不同")
        replay = directory / "val_predictions_reproduced.npz"
        if file_sha256(replay) != proof["predictions_sha256"]:
            raise ValueError("回传复算数组与严格载入时保存的数组不同")
        with np.load(replay, allow_pickle=False) as reproduced:
            with np.load(directory / "val_predictions_selected.npz", allow_pickle=False) as saved:
                load_selected(directory, cfg, saved["fused_probs"].shape[1])
                check_arrays(saved, reproduced)
    else:
        local = data_paths.get(cfg["dataset"], {})
        if local.keys() - {"image_root", "manifest_path"}:
            raise ValueError("本地数据映射只接受 image_root 和 manifest_path")
        _, proof = reproduce_selected(directory, {**cfg, **local}, device, workers)
    if proof["epoch"] != epoch:
        raise ValueError("复现权重轮次与选轮不同")
    check_numbers(metrics, proof["metrics"], "选中验证指标")
    mode = cfg["selection_source"]
    with np.load(directory / "val_predictions_selected.npz", allow_pickle=False) as saved:
        with np.load(directory / f"val_predictions_selected_{mode}.npz", allow_pickle=False) as explicit:
            check_arrays(saved, explicit)


def sorted_predictions(path):
    pred = single_stats.load_predictions(path)
    order = np.argsort(pred.image_ids)
    return single_stats.Predictions(*(array[order] for array in pred))


def analyze(work, *, device=None, workers=4, data_paths=None):
    manifest = work / "configs" / "manifest.json"
    errors = []
    jobs = []
    counts = {"trajectory": 0, "selected": 0}
    inputs = {ds: defaultdict(dict) for ds in DATASETS}
    contrasts = {}
    distributions = defaultdict(dict)
    seeds = dataset_rng_seeds()
    try:
        rows = load_jobs(manifest)
    except Exception as exc:
        errors.append(f"作业清单：{exc}")
        rows = []
    for row in rows:
        name, ds, arm, seed = (row[k] for k in ("run_name", "dataset", "arm", "seed"))
        directory = work / "runs" / name
        last = Path(row["original_last"])
        reference = work / "e4" / last.parent.name
        if row["group"] == "val_recal":
            try:
                compare_trajectory(reference, directory, MODERN_EPOCHS, reference / last.name)
                counts["trajectory"] += 1
            except Exception as exc:
                errors.append(f"{name} 训练轨迹：{exc}")
        try:
            cfg = checked_config(manifest, row, reference)
            if read(directory / "config.json") != cfg:
                raise ValueError("训练配置与作业清单不同")
            pred, record, _ = load_run_prediction(directory, expected_run_name=name, expected_dataset=ds,
                                                   expected_seed=seed, max_epoch=MODERN_EPOCHS)
            if record["config_sha256"] != config_sha256(cfg):
                raise ValueError("训练记录与配置不同")
            history = read(directory / "history.json")
            check_history(history, MODERN_EPOCHS)
            mode = cfg["selection_source"]
            key = "val_metrics_raw" if mode == "raw" else "val_metrics"
            best = max(history, key=lambda h: h[key]["macro_recall"])
            epoch = best["epoch"]
            if record["selected_epoch"] != epoch:
                raise ValueError("选中轮次与指定口径的首个最佳轮次不同")
            reference_pred, original, _ = load_run_prediction(
                reference, expected_run_name=row["original_run"], expected_dataset=ds,
                expected_seed=seed, max_epoch=MODERN_EPOCHS)
            group = f"{arm}/{row['group']}"
            inputs[ds][group][seed] = pred
            inputs[ds][arm + "/E4"][seed] = reference_pred
            other = "recal" if mode == "raw" else "raw"
            inputs[ds][group + "/" + other][seed] = sorted_predictions(
                directory / f"val_predictions_selected_{other}.npz")
            distributions[ds].setdefault(group, {})[seed] = epoch
            distributions[ds].setdefault(arm + "/E4", {})[seed] = original["selected_epoch"]
            jobs.append({**row, "epoch": epoch, "original_epoch": original["selected_epoch"],
                         "raw": best["val_metrics_raw"]["macro_recall"], "recal": best["val_metrics"]["macro_recall"],
                         "raw_accuracy": best["val_metrics_raw"]["accuracy"], "recal_accuracy": best["val_metrics"]["accuracy"],
                         "raw_nll": best["val_metrics_raw"]["nll"], "recal_nll": best["val_metrics"]["nll"]})
            verify_selected(directory, cfg, epoch, best[key], device, workers, data_paths or {})
            counts["selected"] += 1
        except Exception as exc:
            errors.append(f"{name} 选轮与预测：{exc}")

    for ds in DATASETS:
        try:
            data = align_dataset(inputs[ds], ds)
            for row in jobs:
                if row["dataset"] != ds:
                    continue
                group = f"{row['arm']}/{row['group']}"
                selected = "raw" if group == BATCH else "recal"
                for mode in ("raw", "recal"):
                    label = group if mode == selected else group + "/" + mode
                    measured = data.metrics[label][row["seed"]]
                    if float(measured.macro_recall) != row[mode]:
                        raise ValueError(f"{row['run_name']} {mode} 宏召回与同轮预测不同")
                    if measured.top1 != row[f"{mode}_accuracy"]:
                        raise ValueError(f"{row['run_name']} {mode} 准确率与同轮预测不同")
                    if not math.isclose(measured.nll, row[f"{mode}_nll"], rel_tol=1e-12, abs_tol=1e-12):
                        raise ValueError(f"{row['run_name']} {mode} NLL 与同轮预测不同")
            ps, draws = bootstrap_dataset_pairs(data, PAIRS, dataset_seed=seeds[ds], n_boot=N_BOOT)
            contrasts[ds] = {f"{a} − {b}": summarize_contrast(ps[a, b], draws[a, b],
                             level="主要" if ds == "aircraft" and (a, b) == PAIRS[0] else "辅助")
                             for a, b in PAIRS}
        except Exception as exc:
            errors.append(f"{ds} 配对统计：{exc}")
    primary = contrasts.get("aircraft", {}).get(f"{CROP} − {UNIFORM}")
    return {"passed": not errors, "acceptance": counts, "local_replay_device": device,
            "errors": errors, "contrasts": contrasts,
            "interpretation": interpretation(primary["interval_pp"]) if (primary and not errors) else None,
            "seeds": list(SEEDS), "n_boot": N_BOOT, "dataset_rng_seeds": seeds,
            "coverage": 0.95, "epochs_by_seed": distributions, "jobs": jobs}


def markdown(result):
    title = "E4 裁剪 BN 修正的验证结果"
    lines = [f"# {title}" if result["passed"] else f"# 验收失败 · {title}", "", "## 主要读数与判读", ""]
    contrasts = result["contrasts"]
    primary = contrasts.get("aircraft", {}).get(f"{CROP} − {UNIFORM}")
    if primary and result["passed"]:
        lo, hi = primary["interval_pp"]
        lines.extend([f"Aircraft 重标定选轮下，crop_replay 减 region_uniform 的验证宏召回均差为 "
                      f"**{primary['mean_pp']:+.3f} pp**，95% 区间为 [{lo:+.3f}, {hi:+.3f}] pp。",
                      "", result["interpretation"]])
    elif primary:
        lo, hi = primary["interval_pp"]
        lines.extend(["**验收未通过，以下主读数与对照不作正式判读（详见下方验收错误）。**", "",
                      f"当前未验收读数：Aircraft 重标定选轮下，crop_replay 减 region_uniform 的验证宏召回均差为 "
                      f"{primary['mean_pp']:+.3f} pp，95% 区间为 [{lo:+.3f}, {hi:+.3f}] pp。"])
    else:
        lines.append("主要对照数据不完整，无法判读。")
    lines.extend(["", "宏召回差以百分点（pp）表示。各类别内重抽图像，五个种子配对重抽，共 20,000 次，"
                  "取 2.5% 和 97.5% 分位数。crop_bn_batch 以原始 BN 选轮，组内差为同轮原始减重标定。",
                  "", "## 配对对照", ""])
    for ds in ("aircraft", "cub"):
        if ds in contrasts:
            lines.extend([f"### {ds}", "", *format_contrast_table(contrasts[ds], include_flips=False), ""])
    counts = result["acceptance"]
    lines.extend(["## 验收", "", f"逐轮损失、原始验证指标和第 60 轮主模型全部参数与缓冲区一致的作业为 "
                  f"{counts['trajectory']}/20。选中权重严格载入并逐数组复现同轮验证预测的作业为 {counts['selected']}/30。"])
    device = result["local_replay_device"]
    lines.append(f"验证预测在本地 {device} 上重新推理并逐字节核对。" if device else
                 "验证预测在 L40 上重新推理，本地严格载入回传权重，逐字节核对复算数组与选中预测。")
    if result["errors"]:
        lines.append("")
    lines.extend(f"- {error}" for error in result["errors"])
    lines.extend(["", "## 逐作业验证指标", "", "| 作业 | E4 轮次 | 修正轮次 | 同轮原始（%） | 同轮重标定（%） | 原始 NLL | 重标定 NLL |",
                  "|---|---:|---:|---:|---:|---:|---:|"])
    for row in result["jobs"]:
        lines.append(f"| {row['run_name']} | {row['original_epoch']} | {row['epoch']} | "
                     f"{100 * row['raw']:.3f} | {100 * row['recal']:.3f} | "
                     f"{row['raw_nll']:.6f} | {row['recal_nll']:.6f} |")
    lines.extend(["", "## 选轮分布", "", "| 数据集 | 实验臂 / 组 | 轮次 × 作业数 |", "|---|---|---|"])
    for ds, groups in result["epochs_by_seed"].items():
        for group, by_seed in sorted(groups.items()):
            distribution = "，".join(f"{ep} × {n}" for ep, n in sorted(Counter(by_seed.values()).items()))
            lines.append(f"| {ds} | {group} | {distribution} |")
    return "\n".join(lines) + "\n"


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("work", type=Path, help="returned scheduler work directory")
    p.add_argument("--device", help="rerun strict inference locally instead of checking the returned L40 replay")
    p.add_argument("--workers", type=int, default=4)
    p.add_argument("--data-paths", type=Path, help="local replay JSON mapping dataset to manifest_path and image_root")
    args = p.parse_args(argv)
    if args.device and args.device.startswith("cuda"):
        os.environ.setdefault("CUBLAS_WORKSPACE_CONFIG", ":4096:8")
    result = analyze(args.work, device=args.device, workers=args.workers,
                     data_paths=read(args.data_paths) if args.data_paths else {})
    write_json(args.work / "contrasts.json", result)
    with atomic_output(args.work / "REPORT.md") as stream:
        stream.write(markdown(result).encode("utf-8"))
    print((args.work / "REPORT.md").resolve())
    return int(not result["passed"])


if __name__ == "__main__":
    raise SystemExit(main())
