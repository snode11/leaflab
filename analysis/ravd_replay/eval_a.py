"""Statistical analysis and prespecified interpretation rules for Version A experiments (E1, E2).

E1 (Q1, DINOv2):
- Primary: crop_replay - crop_replay_vfixed (CUB, Aircraft)
- Primary decomposition: crop_replay_vfixed - G and crop_replay - G (CUB, Aircraft)
- Secondary: (crop_replay - crop_replay_vfixed) Aircraft minus CUB
- Descriptive: crop_replay_vfixed - crop_replay_overview (CUB, Aircraft)

E2 (Q2, ViT-B/16 vs DINOv2):
- Let H_{t,d} = crop_replay_hard - crop_replay for teacher t and dataset d.
- Top secondary: Delta_bar = 0.5 * [(H_{ViT,CUB} - H_{DINO,CUB}) + (H_{ViT,Air} - H_{DINO,Air})]
- Secondary: H_{ViT,d} - H_{DINO,d} per dataset d; interaction (Air - CUB) of teacher diffs
- Descriptive: all four cells H_{t,d}, plus ViT crop_replay_hard - G and crop_replay - G,
  and side-by-side calibrated coefficients a_KL, a_CE, a_CE / a_KL.
"""
from __future__ import annotations

import argparse
from fractions import Fraction
from pathlib import Path

from experiments.ravd import single_stats as stats
from experiments.ravd.evaluate import atomic_output, write_json

from . import DATASETS, OPPOSITE, SEEDS, STUDENT, SUPPORT, TEACHERS, UNDECIDED
from .jobs_a import check_reuse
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


def _baseline_dir(d1_d3_runs: Path, fallback_runs: Path | None, group: str,
                  dataset: str, teacher: str, row: str, seed: int) -> tuple[Path, str]:
    tag = f"{dataset}_{teacher}_{STUDENT}"
    if fallback_runs is not None:
        name = f"diag_R1_fallback_{tag}_{row}_s{seed}"
        return fallback_runs / "diag_R1_fallback" / name, name
    name = f"diag_{group}_{tag}_{row}_s{seed}"
    return d1_d3_runs / f"diag_{group}" / name, name


def _load_all(d1_d3_runs: Path, new_runs: Path, *, include_e2: bool,
              fallback_runs: Path | None = None) -> tuple[dict[str, stats.Dataset], dict[str, dict], dict[str, dict]]:
    aligned_by_ds: dict[str, stats.Dataset] = {}
    records: dict[str, dict] = {}
    configs: dict[str, dict] = {}

    for dataset in DATASETS:
        methods: dict[str, dict[int, stats.Predictions]] = {}
        # Baseline endpoints
        base_specs = [
            ("D1", "dinov2", "G"),
            ("D2", "dinov2", "crop_replay"),
            ("D2", "dinov2", "crop_replay_overview"),
        ]
        if include_e2:
            base_specs.extend([
                ("D2", "dinov2", "crop_replay_hard"),
                ("D1", "vitb16", "G"),
                ("D3", "vitb16", "crop_replay"),
            ])
        for group, teacher, row in base_specs:
            for seed in SEEDS:
                directory, run_name = _baseline_dir(d1_d3_runs, fallback_runs, group, dataset, teacher, row, seed)
                pred, rec, cfg = load_run_prediction(
                    directory, expected_run_name=run_name, expected_dataset=dataset,
                    expected_seed=seed, max_epoch=20,
                )
                methods.setdefault(f"{teacher}/{row}", {})[seed] = pred
                records[run_name] = rec
                if cfg is not None:
                    configs[run_name] = cfg

        # New E1 runs (diag_R1)
        for seed in SEEDS:
            run_name = f"diag_R1_{dataset}_dinov2_{STUDENT}_crop_replay_vfixed_s{seed}"
            pred, rec, cfg = load_run_prediction(
                new_runs / "diag_R1" / run_name,
                expected_run_name=run_name, expected_dataset=dataset, expected_seed=seed, max_epoch=20,
            )
            methods.setdefault("dinov2/crop_replay_vfixed", {})[seed] = pred
            records[run_name] = rec
            if cfg is not None:
                configs[run_name] = cfg

        # New E2 runs (diag_R2)
        if include_e2:
            for seed in SEEDS:
                run_name = f"diag_R2_{dataset}_vitb16_{STUDENT}_crop_replay_hard_s{seed}"
                pred, rec, cfg = load_run_prediction(
                    new_runs / "diag_R2" / run_name,
                    expected_run_name=run_name, expected_dataset=dataset, expected_seed=seed, max_epoch=20,
                )
                methods.setdefault("vitb16/crop_replay_hard", {})[seed] = pred
                records[run_name] = rec
                if cfg is not None:
                    configs[run_name] = cfg

        aligned_by_ds[dataset] = align_dataset(methods, dataset)
    return aligned_by_ds, records, configs


def _e1_rules(contrasts: dict[str, dict]) -> dict[str, dict]:
    rules: dict[str, dict] = {}
    primary_dirs = {}
    for dataset in DATASETS:
        primary = contrasts[f"E1/{dataset}/dinov2/crop_replay-crop_replay_vfixed"]["direction"]
        vfixed_g = contrasts[f"E1/{dataset}/dinov2/crop_replay_vfixed-G"]["direction"]
        replay_g = contrasts[f"E1/{dataset}/dinov2/crop_replay-G"]["direction"]
        primary_dirs[dataset] = primary

        if primary == SUPPORT and vfixed_g == OPPOSITE:
            wording = (
                "主比较为“支持”且错配减 G 为“相反”：主比较同时含正确配对的增益与错误监督的损害，"
                "论文写为“破坏对应关系的代价”；正确配对相对 G 的增益只以 crop_replay - G 计。"
            )
            label = "破坏对应关系的代价"
        elif primary == SUPPORT and vfixed_g in (UNDECIDED, SUPPORT):
            extra = "错配减 G 为“未决”，不得写成“错配无损害”。" if vfixed_g == UNDECIDED else "错配目标本身仍带来增益。"
            wording = f"主比较为“支持”：写“正确配对相对同取值的固定错配有额外收益”。{extra}"
            label = "正确配对额外收益"
        elif primary == OPPOSITE:
            wording = "正确配对反而劣于固定错配，如实报告。"
            label = "正确配对更差"
        else:
            wording = "主比较为“未决”：不主张位置配对本身的作用。"
            label = "未决（不主张配对作用）"

        rules[f"E1/{dataset}/主比较写法"] = {
            "primary_direction": primary,
            "vfixed_minus_G_direction": vfixed_g,
            "replay_minus_G_direction": replay_g,
            "label": label,
            "wording": wording,
        }

    both_support = all(d == SUPPORT for d in primary_dirs.values())
    rules["E1/论文主张与退路更新"] = {
        "both_datasets_support": both_support,
        "wording": (
            "两数据集主比较均为“支持”：替换《新研究方案》“论文主张与退路”中依赖重复整图目标的表述。"
            if both_support
            else "未在两数据集同时为“支持”：该处只写“逐区域教师分布相对重复整图目标有贡献，未确立配对本身的作用”。"
        ),
    }
    return rules


def _e2_rules(contrasts: dict[str, dict]) -> dict[str, dict]:
    rules: dict[str, dict] = {}
    delta_bar_dir = contrasts["E2/mean/vitb16-dinov2/H"]["direction"]
    rules["E2/Delta_bar/教师配置改变硬软相对效果"] = {
        "direction": delta_bar_dir,
        "wording": (
            "写“硬软的相对效果随教师配置改变”。"
            if delta_bar_dir in (SUPPORT, OPPOSITE)
            else "未决：不主张硬软相对效果随教师配置改变。"
        ),
    }
    for dataset in DATASETS:
        h_vit = contrasts[f"E2/{dataset}/vitb16/crop_replay_hard-crop_replay"]["direction"]
        h_dino = contrasts[f"E2/{dataset}/dinov2/crop_replay_hard-crop_replay"]["direction"]
        reversal = {h_vit, h_dino} == {SUPPORT, OPPOSITE}
        rules[f"E2/{dataset}/硬软优劣反转"] = {
            "vitb16_direction": h_vit,
            "dinov2_direction": h_dino,
            "reversal": reversal,
            "wording": (
                "同一数据集内两位教师的 H 区间分别为“支持”与“相反”：可写“硬软优劣反转”。"
                if reversal
                else "未满足同一数据集内分别“支持”与“相反”的条件：不得写“硬软优劣反转”。"
            ),
        }
    return rules


def _coefficient_table(configs: dict[str, dict], fallback_runs: Path | None) -> dict[str, dict]:
    """Collect side-by-side calibrated coefficients a_KL, a_CE and a_CE / a_KL for the 4 cells."""
    table = {}
    seed = SEEDS[0]
    for teacher in TEACHERS:
        for dataset in DATASETS:
            tag = f"{dataset}_{teacher}_{STUDENT}"
            if fallback_runs is not None:
                kl_name = f"diag_R1_fallback_{tag}_crop_replay_s{seed}"
                ce_name = (f"diag_R1_fallback_{tag}_crop_replay_hard_s{seed}"
                           if teacher == "dinov2" else f"diag_R2_{tag}_crop_replay_hard_s{seed}")
            else:
                kl_group = "D2" if teacher == "dinov2" else "D3"
                kl_name = f"diag_{kl_group}_{tag}_crop_replay_s{seed}"
                ce_name = (f"diag_D2_{tag}_crop_replay_hard_s{seed}"
                           if teacher == "dinov2" else f"diag_R2_{tag}_crop_replay_hard_s{seed}")
            kl_cfg = configs.get(kl_name)
            ce_cfg = configs.get(ce_name)
            if kl_cfg is not None and ce_cfg is not None:
                a_kl = float(kl_cfg["coef_a"])
                a_ce = float(ce_cfg["coef_a"])
                table[f"{dataset}/{teacher}"] = {
                    "a_KL": a_kl,
                    "a_CE": a_ce,
                    "a_CE_over_a_KL": a_ce / a_kl,
                }
    return table


def analyze(d1_d3_runs: Path, new_runs: Path, *, include_e2: bool = True,
            fallback_runs: Path | None = None, verify_reuse: bool = True,
            n_boot: int = stats.N_BOOT, rng_seed: int = stats.RNG_SEED) -> dict:
    """Run E1 (and optionally E2) statistical analysis and prespecified interpretation rules."""
    d1_d3_runs = Path(d1_d3_runs)
    new_runs = Path(new_runs)

    reuse_report = None
    if fallback_runs is None and verify_reuse:
        reuse_report = check_reuse(d1_d3_runs, new_runs, include_e2=include_e2)
        if not reuse_report["ok"]:
            raise ValueError(
                "cross-batch baseline reuse audit failed; rerun the 60 paired endpoints on Version A "
                f"and pass --fallback-runs ({len(reuse_report['issues'])} issue(s))"
            )

    aligned_by_ds, records, configs = _load_all(
        d1_d3_runs, new_runs, include_e2=include_e2, fallback_runs=fallback_runs
    )
    rng_by_dataset = dataset_rng_seeds(rng_seed)

    pairs = [
        ("dinov2/crop_replay", "dinov2/crop_replay_vfixed"),
        ("dinov2/crop_replay_vfixed", "dinov2/G"),
        ("dinov2/crop_replay", "dinov2/G"),
        ("dinov2/crop_replay_vfixed", "dinov2/crop_replay_overview"),
    ]
    if include_e2:
        pairs.extend([
            ("dinov2/crop_replay_hard", "dinov2/crop_replay"),
            ("vitb16/crop_replay_hard", "vitb16/crop_replay"),
            ("vitb16/crop_replay_hard", "vitb16/G"),
            ("vitb16/crop_replay", "vitb16/G"),
        ])

    per_seed_by_ds, draws_by_ds, flips_by_ds = {}, {}, {}
    scores = {}
    for dataset in DATASETS:
        data = aligned_by_ds[dataset]
        for method, by_seed in data.metrics.items():
            for seed, m in by_seed.items():
                scores[f"{dataset}/{method}/s{seed}"] = float(m.macro_recall)
        ps, dr = bootstrap_dataset_pairs(data, pairs, dataset_seed=rng_by_dataset[dataset], n_boot=n_boot)
        per_seed_by_ds[dataset] = ps
        draws_by_ds[dataset] = dr
        flips_by_ds[dataset] = {pair: summarize_flips(data, *pair) for pair in pairs}

    contrasts: dict[str, dict] = {}

    # E1 contrasts
    e1_specs = [
        ("crop_replay", "crop_replay_vfixed", "主要"),
        ("crop_replay_vfixed", "G", "主要分解项"),
        ("crop_replay", "G", "主要分解项"),
        ("crop_replay_vfixed", "crop_replay_overview", "描述"),
    ]
    for a, b, level in e1_specs:
        pair = (f"dinov2/{a}", f"dinov2/{b}")
        for dataset in DATASETS:
            contrasts[f"E1/{dataset}/dinov2/{a}-{b}"] = summarize_contrast(
                per_seed_by_ds[dataset][pair], draws_by_ds[dataset][pair],
                level=level, flips=flips_by_ds[dataset][pair],
            )
    # Secondary E1 cross-dataset difference for primary contrast
    p_e1 = ("dinov2/crop_replay", "dinov2/crop_replay_vfixed")
    contrasts["E1/aircraft-cub/dinov2/crop_replay-crop_replay_vfixed"] = summarize_contrast(
        [x - y for x, y in zip(per_seed_by_ds["aircraft"][p_e1], per_seed_by_ds["cub"][p_e1])],
        draws_by_ds["aircraft"][p_e1] - draws_by_ds["cub"][p_e1],
        level="次要",
    )

    rules = _e1_rules(contrasts)

    # E2 contrasts
    if include_e2:
        h_dino = ("dinov2/crop_replay_hard", "dinov2/crop_replay")
        h_vit = ("vitb16/crop_replay_hard", "vitb16/crop_replay")
        tdiff_seed, tdiff_draws = {}, {}
        for dataset in DATASETS:
            for teacher, pair in (("dinov2", h_dino), ("vitb16", h_vit)):
                contrasts[f"E2/{dataset}/{teacher}/crop_replay_hard-crop_replay"] = summarize_contrast(
                    per_seed_by_ds[dataset][pair], draws_by_ds[dataset][pair],
                    level="描述", flips=flips_by_ds[dataset][pair],
                )
            tdiff_seed[dataset] = [
                x - y for x, y in zip(per_seed_by_ds[dataset][h_vit], per_seed_by_ds[dataset][h_dino])
            ]
            tdiff_draws[dataset] = draws_by_ds[dataset][h_vit] - draws_by_ds[dataset][h_dino]
            contrasts[f"E2/{dataset}/vitb16-dinov2/H"] = summarize_contrast(
                tdiff_seed[dataset], tdiff_draws[dataset], level="次要",
            )

        # Delta_bar = 0.5 * ((H_ViT,CUB - H_DINO,CUB) + (H_ViT,Air - H_DINO,Air))
        delta_bar_seed = [Fraction(1, 2) * (x + y) for x, y in zip(tdiff_seed["cub"], tdiff_seed["aircraft"])]
        delta_bar_draws = 0.5 * (tdiff_draws["cub"] + tdiff_draws["aircraft"])
        contrasts["E2/mean/vitb16-dinov2/H"] = summarize_contrast(
            delta_bar_seed, delta_bar_draws, level="次要中的首要",
        )
        # Teacher x dataset interaction: Aircraft minus CUB
        contrasts["E2/aircraft-cub/vitb16-dinov2/H"] = summarize_contrast(
            [x - y for x, y in zip(tdiff_seed["aircraft"], tdiff_seed["cub"])],
            tdiff_draws["aircraft"] - tdiff_draws["cub"],
            level="次要",
        )
        # Descriptive ViT G contrasts
        for a, b in (("crop_replay_hard", "G"), ("crop_replay", "G")):
            pair = (f"vitb16/{a}", f"vitb16/{b}")
            for dataset in DATASETS:
                contrasts[f"E2/{dataset}/vitb16/{a}-{b}"] = summarize_contrast(
                    per_seed_by_ds[dataset][pair], draws_by_ds[dataset][pair],
                    level="描述", flips=flips_by_ds[dataset][pair],
                )

        rules.update(_e2_rules(contrasts))

    report = {
        "step": "version_A_E1_E2" if include_e2 else "version_A_E1",
        "pairing_mode": "same_batch_fallback" if fallback_runs is not None else "cross_batch_reused",
        "n_boot": n_boot,
        "rng_seed": rng_seed,
        "seeds": list(SEEDS),
        "coverage": 0.95,
        "flip_unit": FLIP_UNIT,
        "reuse_audit_ok": True if reuse_report is None else reuse_report["ok"],
        "macro_recall": scores,
        "contrasts": contrasts,
        "rules": rules,
    }
    if include_e2:
        report["coefficients"] = _coefficient_table(configs, fallback_runs)
    return report


def markdown(report: dict) -> str:
    lines = [
        "# 版本 A 探索结果：E1（位置错配重放）与 E2（ViT 教师真标签重放）",
        "",
        f"配对模式：`{report['pairing_mode']}`；五种子配对宏召回差（pp），"
        f"按类分层抽图与配对种子重抽 {report['n_boot']:,} 次，95% 百分位区间，不做多重校正。",
        f"翻转数单位：{report['flip_unit']}。",
        "",
        *format_contrast_table(report["contrasts"], include_flips=True),
        "",
        "## 预先写定的判读与写法规则",
        "",
        "| 规则 | 判读与写法 |",
        "|---|---|",
    ]
    for name, rule in report["rules"].items():
        lines.append(f"| {name} | {rule['wording']} |")
    if report.get("coefficients"):
        lines += [
            "",
            "## E2 并列报告：实测标定系数",
            "",
            "| 格子 | $a_{\\rm KL}$ | $a_{\\rm CE}$ | $a_{\\rm CE}/a_{\\rm KL}$ |",
            "|---|---:|---:|---:|",
        ]
        for cell, vals in report["coefficients"].items():
            lines.append(f"| {cell} | {vals['a_KL']:.6f} | {vals['a_CE']:.6f} | {vals['a_CE_over_a_KL']:.4f} |")
    return "\n".join(lines) + "\n"


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--d1-d3-runs", required=True, type=Path)
    parser.add_argument("--new-runs", required=True, type=Path)
    parser.add_argument("--fallback-runs", type=Path, help="Optional directory containing diag_R1_fallback")
    parser.add_argument("--e1-only", action="store_true")
    parser.add_argument("--skip-reuse-check", action="store_true")
    parser.add_argument("--json", required=True, type=Path)
    parser.add_argument("--markdown", required=True, type=Path)
    args = parser.parse_args(argv)
    if args.json.resolve() == args.markdown.resolve():
        parser.error("JSON and Markdown need different output paths")
    report = analyze(
        args.d1_d3_runs,
        args.new_runs,
        include_e2=not args.e1_only,
        fallback_runs=args.fallback_runs,
        verify_reuse=not args.skip_reuse_check,
    )
    for path in (args.json, args.markdown):
        path.parent.mkdir(parents=True, exist_ok=True)
    write_json(args.json, report)
    with atomic_output(args.markdown) as stream:
        stream.write(markdown(report).encode("utf-8"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
