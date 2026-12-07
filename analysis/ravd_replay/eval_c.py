"""Statistical analysis for Version C experiments: E3 (diag_R3) and E4 (diag_R4).

All arms within E3 and within E4 are run in the same batch on Version C (no cross-version
pairing with D1–D3). Uses the exact same 20,000-replicate paired bootstrap and flip-count
reporting as Step 0 and Version A.
"""
from __future__ import annotations

import argparse
from pathlib import Path

from experiments.ravd import single_stats as stats
from experiments.ravd.evaluate import atomic_output, write_json

from . import DATASETS, SEEDS, STUDENT
from .jobs_c import E3_ARMS, E4_ARMS, MODERN_EPOCHS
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

E3_CONTRASTS = (
    ("crop_replay_deploy_grid", "crop_replay_deploy_176", "次要"),
    ("crop_replay_deploy_176", "region_uniform", "次要"),
    ("crop_replay_deploy_grid", "region_uniform", "描述"),
)

E4_CONTRASTS = (
    ("crop_replay", "region_uniform", "次要"),
    ("crop_replay", "G_modern", "次要"),
    ("crop_replay", "G_modern_rrc", "次要"),
    ("region_uniform", "G_modern", "描述"),
    ("G_modern_rrc", "G_modern", "描述"),
)


def _analyze_group(runs: Path, *, group: str, arms: tuple[str, ...], max_epoch: int,
                   contrast_specs: tuple[tuple[str, str, str], ...], label_prefix: str,
                   n_boot: int, rng_seed: int) -> dict:
    runs = Path(runs)
    rng_by_dataset = dataset_rng_seeds(rng_seed)
    pairs = [(a, b) for a, b, _ in contrast_specs]
    records, scores = {}, {}
    per_seed_by_ds, draws_by_ds, flips_by_ds = {}, {}, {}

    for dataset in DATASETS:
        methods = {}
        tag = f"{dataset}_dinov2_{STUDENT}"
        for arm in arms:
            for seed in SEEDS:
                run_name = f"diag_{group}_{tag}_{arm}_s{seed}"
                pred, rec, _ = load_run_prediction(
                    runs / f"diag_{group}" / run_name,
                    expected_run_name=run_name,
                    expected_dataset=dataset,
                    expected_seed=seed,
                    max_epoch=max_epoch,
                )
                methods.setdefault(arm, {})[seed] = pred
                records[run_name] = rec
        data = align_dataset(methods, dataset)
        for arm in arms:
            for seed in SEEDS:
                scores[f"diag_{group}_{tag}_{arm}_s{seed}"] = float(data.metrics[arm][seed].macro_recall)
        ps, dr = bootstrap_dataset_pairs(data, pairs, dataset_seed=rng_by_dataset[dataset], n_boot=n_boot)
        per_seed_by_ds[dataset] = ps
        draws_by_ds[dataset] = dr
        flips_by_ds[dataset] = {pair: summarize_flips(data, *pair) for pair in pairs}

    versions = {r["code_sha256"] for r in records.values() if "code_sha256" in r}
    if len(versions) > 1:
        raise ValueError(f"diag_{group} runs use different training code versions")

    contrasts = {}
    for a, b, level in contrast_specs:
        pair = (a, b)
        for dataset in DATASETS:
            contrasts[f"{label_prefix}/{dataset}/dinov2/{a}-{b}"] = summarize_contrast(
                per_seed_by_ds[dataset][pair], draws_by_ds[dataset][pair],
                level=level, flips=flips_by_ds[dataset][pair],
            )
        contrasts[f"{label_prefix}/aircraft-cub/dinov2/{a}-{b}"] = summarize_contrast(
            [x - y for x, y in zip(per_seed_by_ds["aircraft"][pair], per_seed_by_ds["cub"][pair])],
            draws_by_ds["aircraft"][pair] - draws_by_ds["cub"][pair],
            level=level,
        )

    return {
        "group": f"diag_{group}",
        "code_sha256": next(iter(versions), None),
        "macro_recall": scores,
        "contrasts": contrasts,
    }


def analyze(runs: Path, *, include_e3: bool = True, include_e4: bool = True,
            n_boot: int = stats.N_BOOT, rng_seed: int = stats.RNG_SEED) -> dict:
    """Analyze Version C E3 (diag_R3) and/or E4 (diag_R4) validation predictions."""
    if not include_e3 and not include_e4:
        raise ValueError("at least one of include_e3 or include_e4 must be True")
    sections = {}
    all_contrasts = {}
    all_scores = {}
    if include_e3:
        e3 = _analyze_group(runs, group="R3", arms=E3_ARMS, max_epoch=20,
                            contrast_specs=E3_CONTRASTS, label_prefix="E3",
                            n_boot=n_boot, rng_seed=rng_seed)
        sections["E3"] = e3
        all_contrasts.update(e3["contrasts"])
        all_scores.update(e3["macro_recall"])
    if include_e4:
        e4 = _analyze_group(runs, group="R4", arms=E4_ARMS, max_epoch=MODERN_EPOCHS,
                            contrast_specs=E4_CONTRASTS, label_prefix="E4",
                            n_boot=n_boot, rng_seed=rng_seed)
        sections["E4"] = e4
        all_contrasts.update(e4["contrasts"])
        all_scores.update(e4["macro_recall"])
    return {
        "step": "version_C_E3_E4",
        "n_boot": n_boot,
        "rng_seed": rng_seed,
        "seeds": list(SEEDS),
        "coverage": 0.95,
        "flip_unit": FLIP_UNIT,
        "sections": {k: {"group": v["group"], "code_sha256": v["code_sha256"]} for k, v in sections.items()},
        "macro_recall": all_scores,
        "contrasts": all_contrasts,
    }


def markdown(report: dict) -> str:
    lines = [
        "# 版本 C 探索结果：E3（部署网格尺度分解）与 E4（常规微调配方压力测试）",
        "",
        f"同版本同批配对，五种子宏召回差（pp），按类分层抽图与配对种子重抽 {report['n_boot']:,} 次，"
        "95% 百分位区间，不做多重校正。",
        f"翻转数单位：{report['flip_unit']}。",
        "",
        *format_contrast_table(report["contrasts"], include_flips=True),
    ]
    return "\n".join(lines) + "\n"


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runs", type=Path, help="Directory containing diag_R3 and/or diag_R4")
    parser.add_argument("--e3-only", action="store_true")
    parser.add_argument("--e4-only", action="store_true")
    parser.add_argument("--json", required=True, type=Path)
    parser.add_argument("--markdown", required=True, type=Path)
    args = parser.parse_args(argv)
    if args.e3_only and args.e4_only:
        parser.error("--e3-only and --e4-only are mutually exclusive")
    if args.json.resolve() == args.markdown.resolve():
        parser.error("JSON and Markdown need different output paths")
    report = analyze(args.runs, include_e3=not args.e4_only, include_e4=not args.e3_only)
    for path in (args.json, args.markdown):
        path.parent.mkdir(parents=True, exist_ok=True)
    write_json(args.json, report)
    with atomic_output(args.markdown) as stream:
        stream.write(markdown(report).encode("utf-8"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
