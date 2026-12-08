"""Verify returned MNv3-L E4 mechanism results and compute pre-registered paired contrasts.

Statistical protocol matches eval_c: 5-seed paired mean difference (pp), positive seed count,
20,000-replicate class-stratified image bootstrap + paired seed resampling with 95% percentile
intervals (no multiple-testing correction), interpreted strictly under pre-registered rules.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import math
import os
from pathlib import Path

import numpy as np

from experiments.ravd import single_stats as stats
from experiments.ravd.evaluate import atomic_output, write_json
from experiments.ravd.train import config_sha256
from . import DATASETS, OPPOSITE, RESOLUTION, SEEDS, STUDENT, STUDENT_BACKBONE, SUPPORT, UNDECIDED
from .bn_diagnostic import read
from .bnfix_checks import check_history
from .bnfix_summary import verify_selected
from .e4_mech_jobs import checked_config, load_jobs
from .jobs_c import MODERN_EPOCHS, MODERN_RECIPE
from .stats_common import (
    FLIP_UNIT,
    align_dataset,
    bootstrap_dataset_pairs,
    dataset_rng_seeds,
    format_contrast_table,
    load_run_prediction,
    summarize_contrast,
    summarize_flips,
)

UNIFORM = "region_uniform"
VFIXED = "region_uniform_vfixed"
DONOR = "region_uniform_donor"
SDD = "region_sdd"
G_MODERN = "G_modern"

ALL_ARMS = (UNIFORM, VFIXED, DONOR, SDD, G_MODERN)

# Pre-registered comparisons: (id, arm_a, arm_b, level)
CONTRAST_SPECS = (
    ("P1", UNIFORM, VFIXED, "主要"),
    ("P2", UNIFORM, DONOR, "主要"),
    ("分解_错配减G", VFIXED, G_MODERN, "次要"),
    ("分解_donor减G", DONOR, G_MODERN, "次要"),
    ("分解_均匀减G", UNIFORM, G_MODERN, "次要"),
    ("P3", SDD, UNIFORM, "次要"),
)

N_BOOT = stats.N_BOOT  # 20_000


def contrast_key(code: str, a: str, b: str) -> str:
    return f"{code}: {a} − {b}"


def _format_ci(item: dict) -> str:
    lo, hi = item["interval_pp"]
    return f"{item['mean_pp']:+.3f} pp（95% 区间 [{lo:+.3f}, {hi:+.3f}] pp，正种子 {item['positive_seeds']}/5，{item['direction']}）"


def interpret_dataset(ds_contrasts: dict[str, dict]) -> dict[str, str]:
    """Apply pre-registered decision rules to one dataset's contrasts."""
    p1 = ds_contrasts[contrast_key("P1", UNIFORM, VFIXED)]
    p2 = ds_contrasts[contrast_key("P2", UNIFORM, DONOR)]
    vf_g = ds_contrasts[contrast_key("分解_错配减G", VFIXED, G_MODERN)]
    dn_g = ds_contrasts[contrast_key("分解_donor减G", DONOR, G_MODERN)]
    ru_g = ds_contrasts[contrast_key("分解_均匀减G", UNIFORM, G_MODERN)]
    p3 = ds_contrasts[contrast_key("P3", SDD, UNIFORM)]

    p1_dir, p2_dir = p1["direction"], p2["direction"]
    vf_dir, p3_dir = vf_g["direction"], p3["direction"]

    if p1_dir == SUPPORT:
        p1_text = f"支持：{_format_ci(p1)}。modern_ft 下的收益依赖位置对应。"
    elif p1_dir == OPPOSITE:
        p1_text = f"相反：{_format_ci(p1)}。固定错配高于正确位置对应，与位置对应预期相反。"
    else:
        p1_text = f"未决：{_format_ci(p1)}。未能确认 modern_ft 下的收益依赖位置对应。"

    if p1_dir == SUPPORT and p2_dir == SUPPORT:
        p2_text = f"支持：{_format_ci(p2)}。结合 P1 支持，收益依赖本图特有的区域信号。"
    elif p1_dir == SUPPORT and p2_dir != SUPPORT:
        p2_text = f"{p2_dir}：{_format_ci(p2)}。仅 P1 支持，故只主张位置对应，不主张本图特有的区域信息。"
    elif p1_dir != SUPPORT and p2_dir == SUPPORT:
        p2_text = f"支持（但 P1 为{p1_dir}）：{_format_ci(p2)}。因 P1 未支持，不单独主张完整的位置与本图信息机制。"
    else:
        p2_text = f"{p2_dir}：{_format_ci(p2)}。未能确认收益依赖本图特有的区域信号。"

    if vf_dir == SUPPORT:
        vf_text = (
            f"支持：{_format_ci(vf_g)}。固定错配相对 G_modern 仍有正增益，说明部分收益来自与位置无关的软目标正则，"
            "主张须收窄。"
        )
    elif vf_dir == OPPOSITE:
        vf_text = f"相反：{_format_ci(vf_g)}。固定错配相对 G_modern 呈负向效应（有害）。"
    else:
        vf_text = f"未决：{_format_ci(vf_g)}。95% 区间跨零，不写成“错配无害”。"

    decomp_text = (
        f"错配 − G_modern：{vf_text} "
        f"donor − G_modern：{_format_ci(dn_g)}。"
        f"region_uniform − G_modern：{_format_ci(ru_g)}。"
    )

    if p3_dir == SUPPORT:
        p3_text = f"支持（方向为 region_sdd 高于 region_uniform）：{_format_ci(p3)}。"
    elif p3_dir == OPPOSITE:
        p3_text = f"相反（方向为 region_sdd 低于 region_uniform）：{_format_ci(p3)}。"
    else:
        p3_text = f"未决：{_format_ci(p3)}。仅报告方向为未决，不写成“两者等效”。"

    return {
        "P1": p1_text,
        "P2": p2_text,
        "decomposition": decomp_text,
        "P3": p3_text,
        "narrow_claim": vf_dir == SUPPORT,
        "position_supported": p1_dir == SUPPORT,
        "image_specific_supported": p1_dir == SUPPORT and p2_dir == SUPPORT,
    }


def synthesize_interpretation(contrasts: dict[str, dict]) -> dict:
    """Apply pre-registered per-dataset and cross-dataset interpretation rules."""
    per_ds = {ds: interpret_dataset(contrasts[ds]) for ds in ("aircraft", "cub") if ds in contrasts}
    if set(per_ds) != {"aircraft", "cub"}:
        return {"overall": "对照数据不完整，无法给出完整判读。", "by_dataset": per_ds}

    ac, cb = per_ds["aircraft"], per_ds["cub"]
    notes = []
    if ac["position_supported"] and cb["position_supported"]:
        notes.append("P1 在 Aircraft 和 CUB 上均为支持，证实 modern_ft 下的收益依赖位置对应。")
    elif ac["position_supported"] or cb["position_supported"]:
        supported = "Aircraft" if ac["position_supported"] else "CUB"
        notes.append(f"P1 仅在 {supported} 上支持，位置对应证据仅限于该数据集。")
    else:
        notes.append("P1 在两个数据集上均未支持，未能证实收益依赖位置对应。")

    if ac["image_specific_supported"] and cb["image_specific_supported"]:
        notes.append("P2 在两个数据集上均支持，证实收益依赖本图特有的区域信号。")
    elif ac["image_specific_supported"]:
        notes.append("P2 在 Aircraft 上支持、CUB 上未支持：在 Aircraft 上可主张本图特有的区域信号，在 CUB 上不主张本图信息。")
    elif cb["image_specific_supported"]:
        notes.append("P2 仅在 CUB 上支持、Aircraft 上未支持：仅在 CUB 上主张本图信息，在 Aircraft 上只主张位置对应。")
    else:
        if ac["position_supported"] or cb["position_supported"]:
            notes.append("P2 在两个数据集上均未支持，只主张位置对应，不主张本图特有的区域信息。")
        else:
            notes.append("P2 在两个数据集上均未支持。")

    narrow_ds = [ds for ds in ("aircraft", "cub") if per_ds[ds]["narrow_claim"]]
    if narrow_ds:
        notes.append(
            f"分解项 vfixed − G_modern 在 {'、'.join(narrow_ds)} 上为支持，说明部分收益来自与位置无关的软目标正则，论文主张须收窄。"
        )
    else:
        notes.append("分解项 vfixed − G_modern 在两个数据集上均非支持（未决项不写成“错配无害”）。")

    p3_dirs = {ds: contrasts[ds][contrast_key("P3", SDD, UNIFORM)]["direction"] for ds in ("aircraft", "cub")}
    notes.append(
        f"P3（region_sdd − region_uniform）方向：Aircraft 为{p3_dirs['aircraft']}，CUB 为{p3_dirs['cub']}"
        "（未决时不写成“两者等效”）。"
    )
    return {"overall": " ".join(notes), "by_dataset": per_ds}


def _check_bnfix_region_uniform_config(cfg: dict, *, run_name: str, dataset: str, seed: int) -> dict:
    if (cfg.get("run_name"), cfg.get("dataset"), cfg.get("method"), cfg.get("seed"),
            cfg.get("recipe"), cfg.get("input_resolution"), cfg.get("student_backbone"),
            cfg.get("trainable_stages"), cfg.get("epochs"), cfg.get("batch_size"),
            cfg.get("drop_last"), cfg.get("selection_metric"), cfg.get("val_bn_recal"),
            cfg.get("selection_source"), cfg.get("crop_bn_mode", "frozen")) != (
            run_name, dataset, "region_uniform", seed, MODERN_RECIPE, RESOLUTION,
            STUDENT_BACKBONE, 0, MODERN_EPOCHS, 12, True, "macro_recall", True, "recal", "frozen"):
        raise ValueError(f"bnfix region_uniform 配置不符合口径：{run_name}")
    return cfg


def _load_one_run(
    directory: Path,
    cfg: dict,
    *,
    run_name: str,
    dataset: str,
    arm: str,
    seed: int,
    source: str,
    device: str | None,
    workers: int,
    data_paths: dict,
):
    if read(directory / "config.json") != cfg:
        raise ValueError("训练配置与作业清单不同")
    pred, record, _ = load_run_prediction(
        directory,
        expected_run_name=run_name,
        expected_dataset=dataset,
        expected_seed=seed,
        max_epoch=MODERN_EPOCHS,
    )
    if record["config_sha256"] != config_sha256(cfg):
        raise ValueError("训练记录与配置不同")
    history = read(directory / "history.json")
    check_history(history, MODERN_EPOCHS)
    best = max(history, key=lambda h: h["val_metrics"]["macro_recall"])
    epoch = best["epoch"]
    if record["selected_epoch"] != epoch:
        raise ValueError("选中轮次与重标定口径的首个最佳轮次不同")
    verify_selected(directory, cfg, epoch, best["val_metrics"], device, workers, data_paths)
    job_row = {
        "run_name": run_name,
        "source": source,
        "dataset": dataset,
        "arm": arm,
        "seed": seed,
        "epoch": epoch,
        "raw": best["val_metrics_raw"]["macro_recall"],
        "recal": best["val_metrics"]["macro_recall"],
        "raw_accuracy": best["val_metrics_raw"]["accuracy"],
        "recal_accuracy": best["val_metrics"]["accuracy"],
        "raw_nll": best["val_metrics_raw"]["nll"],
        "recal_nll": best["val_metrics"]["nll"],
    }
    return pred, epoch, job_row


def analyze(
    work: Path,
    *,
    bnfix_runs: Path | None = None,
    device: str | None = None,
    workers: int = 4,
    data_paths: dict | None = None,
    n_boot: int = N_BOOT,
    rng_seed: int = stats.RNG_SEED,
) -> dict:
    manifest = work / "configs" / "manifest.json"
    errors: list[str] = []
    jobs: list[dict] = []
    inputs = {ds: defaultdict(dict) for ds in DATASETS}
    epochs_by_seed = {ds: defaultdict(dict) for ds in DATASETS}
    counts = {"selected": 0, "total": 0}
    include_ru = False
    smoke_path = work / "smoke.json"
    smoke_info = read(smoke_path) if smoke_path.is_file() else None

    try:
        manifest_data = read(manifest)
        include_ru = bool(manifest_data.get("include_region_uniform", False))
        rows = load_jobs(manifest)
    except Exception as exc:
        errors.append(f"作业清单：{exc}")
        rows = []

    ru_source = "in_batch_rerun" if include_ru else "bnfix_val_recal"
    counts["total"] = len(rows) + (0 if include_ru else len(DATASETS) * len(SEEDS))

    if not include_ru:
        if smoke_info is None or not smoke_info.get("cross_batch_region_uniform_ok"):
            errors.append("冒烟门 1 未通过或缺少 smoke.json，不允许与 bnfix region_uniform 跨批配对")
        if bnfix_runs is None:
            errors.append("跨批配对模式必须提供 --bnfix-runs 目录以读取 bnfix val_recal region_uniform 结果")

    for row in rows:
        name, ds, arm, seed = row["run_name"], row["dataset"], row["arm"], row["seed"]
        directory = work / "runs" / name
        try:
            cfg = checked_config(manifest, row)
            pred, epoch, job_row = _load_one_run(
                directory,
                cfg,
                run_name=name,
                dataset=ds,
                arm=arm,
                seed=seed,
                source="e4_mech",
                device=device,
                workers=workers,
                data_paths=data_paths or {},
            )
            inputs[ds][arm][seed] = pred
            epochs_by_seed[ds][arm][seed] = epoch
            jobs.append(job_row)
            counts["selected"] += 1
        except Exception as exc:
            errors.append(f"{name} 验收：{exc}")

    if not include_ru and bnfix_runs is not None:
        for ds in DATASETS:
            for seed in SEEDS:
                name = f"bnfix_val_recal_{ds}_dinov2_{STUDENT}_{UNIFORM}_s{seed}"
                directory = bnfix_runs / name
                try:
                    cfg = _check_bnfix_region_uniform_config(
                        read(directory / "config.json"),
                        run_name=name,
                        dataset=ds,
                        seed=seed,
                    )
                    pred, epoch, job_row = _load_one_run(
                        directory,
                        cfg,
                        run_name=name,
                        dataset=ds,
                        arm=UNIFORM,
                        seed=seed,
                        source="bnfix_val_recal",
                        device=device,
                        workers=workers,
                        data_paths=data_paths or {},
                    )
                    inputs[ds][UNIFORM][seed] = pred
                    epochs_by_seed[ds][UNIFORM][seed] = epoch
                    jobs.append(job_row)
                    counts["selected"] += 1
                except Exception as exc:
                    errors.append(f"{name} 验收：{exc}")

    arm_means = defaultdict(dict)
    contrasts: dict[str, dict] = {}
    per_seed_by_ds: dict[str, dict] = {}
    draws_by_ds: dict[str, dict] = {}
    seeds_rng = dataset_rng_seeds(rng_seed)
    pairs = [(a, b) for _, a, b, _ in CONTRAST_SPECS]

    for ds in DATASETS:
        try:
            data = align_dataset(inputs[ds], ds)
            for row in jobs:
                if row["dataset"] != ds:
                    continue
                measured = data.metrics[row["arm"]][row["seed"]]
                if float(measured.macro_recall) != row["recal"]:
                    raise ValueError(f"{row['run_name']} 重标定宏召回与同轮预测不同")
                if measured.top1 != row["recal_accuracy"]:
                    raise ValueError(f"{row['run_name']} 重标定准确率与同轮预测不同")
                if not math.isclose(measured.nll, row["recal_nll"], rel_tol=1e-12, abs_tol=1e-12):
                    raise ValueError(f"{row['run_name']} 重标定 NLL 与同轮预测不同")
            for arm in ALL_ARMS:
                arm_means[ds][arm] = float(np.mean([m.macro_recall for m in data.metrics[arm].values()])) * 100.0
            ps, draws = bootstrap_dataset_pairs(data, pairs, dataset_seed=seeds_rng[ds], n_boot=n_boot)
            flips = {pair: summarize_flips(data, *pair) for pair in pairs}
            per_seed_by_ds[ds] = ps
            draws_by_ds[ds] = draws
            contrasts[ds] = {
                contrast_key(code, a, b): summarize_contrast(
                    ps[a, b], draws[a, b], level=level, flips=flips[a, b]
                )
                for code, a, b, level in CONTRAST_SPECS
            }
        except Exception as exc:
            errors.append(f"{ds} 配对统计：{exc}")

    if "aircraft" in per_seed_by_ds and "cub" in per_seed_by_ds:
        contrasts["aircraft_minus_cub"] = {
            contrast_key(code, a, b): summarize_contrast(
                [x - y for x, y in zip(per_seed_by_ds["aircraft"][a, b], per_seed_by_ds["cub"][a, b])],
                draws_by_ds["aircraft"][a, b] - draws_by_ds["cub"][a, b],
                level="描述",
            )
            for code, a, b, _ in CONTRAST_SPECS
        }

    interpretation = synthesize_interpretation(contrasts) if ("aircraft" in contrasts and "cub" in contrasts) else None

    return {
        "passed": not errors,
        "region_uniform_source": ru_source,
        "acceptance": counts,
        "errors": errors,
        "arm_means_pct": {ds: dict(v) for ds, v in arm_means.items()},
        "contrasts": contrasts,
        "interpretation": interpretation,
        "seeds": list(SEEDS),
        "n_boot": n_boot,
        "dataset_rng_seeds": seeds_rng,
        "coverage": 0.95,
        "flip_unit": FLIP_UNIT,
        "epochs_by_seed": {ds: {arm: dict(by_seed) for arm, by_seed in v.items()} for ds, v in epochs_by_seed.items()},
        "jobs": jobs,
    }


def markdown(result: dict) -> str:
    title = "E4 modern_ft 区域池化蒸馏机制对照验证结果"
    lines = [f"# {title}" if result["passed"] else f"# 验收失败 · {title}", "", "## 预先写定判读", ""]

    if not result["passed"]:
        lines.extend(["**验收未通过，以下读数不作正式结论（详见验收摘要）。**", ""])

    if result["region_uniform_source"] == "bnfix_val_recal":
        lines.append("`region_uniform` 对照组采用已通过冒烟门 1 逐位元核验的 `bnfix` 重标定选轮结果（跨批配对）。")
    else:
        lines.append("因冒烟门 1 未通过逐位元核验，`region_uniform`（10 个作业）已纳入本批同批重跑。")
    lines.append("")

    interp = result.get("interpretation")
    if interp is not None:
        lines.extend([interp["overall"], ""])
        for ds in ("aircraft", "cub"):
            ds_interp = interp["by_dataset"].get(ds)
            if not ds_interp:
                continue
            lines.extend([
                f"### {ds}",
                "",
                f"- **P1（主要）**：{ds_interp['P1']}",
                f"- **P2（主要）**：{ds_interp['P2']}",
                f"- **分解（次要）**：{ds_interp['decomposition']}",
                f"- **P3（次要）**：{ds_interp['P3']}",
                "",
            ])
    else:
        lines.extend(["对照数据不完整，无法给出判读。", ""])

    lines.extend([
        f"统计口径：五种子配对宏召回均差（pp），按类分层抽图与配对种子重抽 {result['n_boot']:,} 次，"
        "95% 百分位区间，不做多重校正，按“支持 / 相反 / 未决”判读。",
        f"翻转数单位：{result['flip_unit']}。",
        "",
        "## 配对对照",
        "",
    ])
    contrasts = result["contrasts"]
    for ds in ("aircraft", "cub"):
        if ds in contrasts:
            lines.extend([f"### {ds}", "", *format_contrast_table(contrasts[ds], include_flips=True), ""])

    if "aircraft_minus_cub" in contrasts:
        lines.extend([
            "## 跨数据集描述（Aircraft − CUB）",
            "",
            *format_contrast_table(contrasts["aircraft_minus_cub"], include_flips=False),
            "",
        ])

    lines.extend([
        "## 各臂验证宏召回均值（重标定选轮）",
        "",
        "| 数据集 | 实验臂 | 五种子均值（%） |",
        "|---|---|---:|",
    ])
    for ds in ("aircraft", "cub"):
        means = result["arm_means_pct"].get(ds, {})
        for arm in ALL_ARMS:
            if arm in means:
                lines.append(f"| {ds} | {arm} | {means[arm]:.3f} |")

    lines.extend(["", "## 各臂选中轮次分布", "", "| 数据集 | 实验臂 | 轮次 × 作业数 |", "|---|---|---|"])
    for ds in ("aircraft", "cub"):
        groups = result["epochs_by_seed"].get(ds, {})
        for arm in ALL_ARMS:
            if arm in groups:
                distribution = "，".join(f"{ep} × {n}" for ep, n in sorted(Counter(groups[arm].values()).items()))
                lines.append(f"| {ds} | {arm} | {distribution} |")

    counts = result["acceptance"]
    lines.extend([
        "",
        "## 验收摘要",
        "",
        f"选中权重严格载入并逐数组复现同轮验证预测的作业为 {counts['selected']}/{counts['total']}。",
    ])
    if result["errors"]:
        lines.append("")
        lines.extend(f"- {error}" for error in result["errors"])

    lines.extend([
        "",
        "## 逐作业验证指标",
        "",
        "| 作业 | 来源 | 数据集 | 实验臂 | 种子 | 选轮 | 同轮原始（%） | 同轮重标定（%） | 原始 NLL | 重标定 NLL |",
        "|---|---|---|---|---:|---:|---:|---:|---:|---:|",
    ])
    for row in result["jobs"]:
        lines.append(
            f"| {row['run_name']} | {row['source']} | {row['dataset']} | {row['arm']} | {row['seed']} | "
            f"{row['epoch']} | {100 * row['raw']:.3f} | {100 * row['recal']:.3f} | "
            f"{row['raw_nll']:.6f} | {row['recal_nll']:.6f} |"
        )
    return "\n".join(lines) + "\n"


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("work", type=Path, help="E4 mechanism scheduler work directory")
    p.add_argument("--bnfix-runs", type=Path,
                   help="directory containing completed bnfix_val_recal_*_region_uniform_s* runs (required for 40-job mode)")
    p.add_argument("--device", help="rerun strict inference locally instead of checking returned L40 replay")
    p.add_argument("--workers", type=int, default=4)
    p.add_argument("--data-paths", type=Path, help="local replay JSON mapping dataset to manifest_path and image_root")
    p.add_argument("--n-boot", type=int, default=N_BOOT)
    args = p.parse_args(argv)
    if args.device and args.device.startswith("cuda"):
        os.environ.setdefault("CUBLAS_WORKSPACE_CONFIG", ":4096:8")
    result = analyze(
        args.work,
        bnfix_runs=args.bnfix_runs,
        device=args.device,
        workers=args.workers,
        data_paths=read(args.data_paths) if args.data_paths else {},
        n_boot=args.n_boot,
    )
    write_json(args.work / "contrasts.json", result)
    with atomic_output(args.work / "REPORT.md") as stream:
        stream.write(markdown(result).encode("utf-8"))
    print((args.work / "REPORT.md").resolve())
    return int(not result["passed"])


if __name__ == "__main__":
    raise SystemExit(main())
