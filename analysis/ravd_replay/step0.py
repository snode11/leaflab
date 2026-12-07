"""Step 0 (S1–S3): Paired validation bootstrap recalculations on existing D1–D3 predictions.

Computes without any new training:
- S1 (次要, DINOv2 D2): crop_replay_hard - crop_replay (CUB, Aircraft, Aircraft - CUB)
- S2 (描述, ViT-B/16 D3/D1):
    * crop_replay - region_uniform (CUB, Aircraft, Aircraft - CUB)
    * crop_replay - G (CUB, Aircraft, Aircraft - CUB)
    * cross-teacher difference (ViT-B/16 minus DINOv2) for both contrasts on shared draws
- S3 (描述, DINOv2 D2/D1): crop_replay_deploy_grid - region_uniform (CUB, Aircraft, Aircraft - CUB)

Every contrast uses 20,000 class-stratified photo + paired seed bootstrap replicates with
single_stats.RNG_SEED (independent dataset streams in CUB, Aircraft order; shared draws
within each dataset across teachers and methods) and reports flips in "图像 × 种子次数".
"""
from __future__ import annotations

import argparse
from collections.abc import Iterator
import json
from pathlib import Path
from typing import NamedTuple

from experiments.ravd import single_stats as stats
from experiments.ravd.evaluate import atomic_output, write_json

from . import DATASETS, SEEDS, STUDENT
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


class RequiredRun(NamedTuple):
    group: str
    dataset: str
    teacher: str
    row: str
    seed: int

    @property
    def tag(self) -> str:
        return f"{self.dataset}_{self.teacher}_{STUDENT}"

    @property
    def run_name(self) -> str:
        return f"diag_{self.group}_{self.tag}_{self.row}_s{self.seed}"

    @property
    def relative_dir(self) -> str:
        return f"diag_{self.group}/{self.run_name}"

    @property
    def method_key(self) -> str:
        return f"{self.teacher}/{self.row}"


_STEP0_SPECS = (
    ("D1", "dinov2", "G"),
    ("D1", "dinov2", "region_uniform"),
    ("D1", "vitb16", "G"),
    ("D1", "vitb16", "region_uniform"),
    ("D2", "dinov2", "crop_replay"),
    ("D2", "dinov2", "crop_replay_hard"),
    ("D2", "dinov2", "crop_replay_deploy_grid"),
    ("D3", "vitb16", "crop_replay"),
)

_E1_EXTRA_SPECS = (
    ("D2", "dinov2", "crop_replay_overview"),
)


def required_d1_d3_runs(*, include_e1_e2: bool = False) -> Iterator[RequiredRun]:
    """Yield every D1–D3 run directory required for Step 0 (and optionally E1/E2 pairing)."""
    specs = _STEP0_SPECS + (_E1_EXTRA_SPECS if include_e1_e2 else ())
    for dataset in DATASETS:
        for group, teacher, row in specs:
            for seed in SEEDS:
                yield RequiredRun(group, dataset, teacher, row, seed)


def _load_dataset(runs: Path, dataset: str) -> tuple[stats.Dataset, dict[str, dict]]:
    methods: dict[str, dict[int, stats.Predictions]] = {}
    records: dict[str, dict] = {}
    for item in required_d1_d3_runs(include_e1_e2=False):
        if item.dataset != dataset:
            continue
        aligned, record, _ = load_run_prediction(
            runs / item.relative_dir,
            expected_run_name=item.run_name,
            expected_dataset=item.dataset,
            expected_seed=item.seed,
            max_epoch=20,
        )
        methods.setdefault(item.method_key, {})[item.seed] = aligned
        records[item.run_name] = record
    return align_dataset(methods, dataset), records


def analyze(runs: Path, *, n_boot: int = stats.N_BOOT, rng_seed: int = stats.RNG_SEED) -> dict:
    """Compute S1–S3 paired contrasts, cross-teacher diffs, and flip counts on D1–D3 predictions."""
    runs = Path(runs)
    rng_by_dataset = dataset_rng_seeds(rng_seed)

    base_pairs = [
        ("dinov2/crop_replay_hard", "dinov2/crop_replay"),
        ("vitb16/crop_replay", "vitb16/region_uniform"),
        ("vitb16/crop_replay", "vitb16/G"),
        ("dinov2/crop_replay", "dinov2/region_uniform"),
        ("dinov2/crop_replay", "dinov2/G"),
        ("dinov2/crop_replay_deploy_grid", "dinov2/region_uniform"),
    ]

    records: dict[str, dict] = {}
    scores: dict[str, float] = {}
    per_seed_by_ds: dict[str, dict] = {}
    draws_by_ds: dict[str, dict] = {}
    flips_by_ds: dict[str, dict] = {}

    for dataset in DATASETS:
        data, completed = _load_dataset(runs, dataset)
        records.update(completed)
        for item in required_d1_d3_runs(include_e1_e2=False):
            if item.dataset == dataset:
                scores[item.run_name] = float(data.metrics[item.method_key][item.seed].macro_recall)
        per_seed, draws = bootstrap_dataset_pairs(
            data, base_pairs, dataset_seed=rng_by_dataset[dataset], n_boot=n_boot
        )
        per_seed_by_ds[dataset] = per_seed
        draws_by_ds[dataset] = draws
        flips_by_ds[dataset] = {pair: summarize_flips(data, *pair) for pair in base_pairs}

    versions = {r["code_sha256"] for r in records.values() if "code_sha256" in r}
    if len(versions) > 1:
        raise ValueError("D1–D3 runs use different training code versions")
    initial: dict[tuple[str, int], str] = {}
    for item in required_d1_d3_runs(include_e1_e2=False):
        digest = records[item.run_name].get("initial_state_sha256")
        if digest is not None and initial.setdefault((item.tag, item.seed), digest) != digest:
            raise ValueError(f"unpaired initial states for {item.run_name}")

    contrasts: dict[str, dict] = {}

    def add_single(prefix: str, teacher: str, a: str, b: str, level: str) -> None:
        pair = (f"{teacher}/{a}", f"{teacher}/{b}")
        for dataset in DATASETS:
            key = f"{prefix}/{dataset}/{teacher}/{a}-{b}"
            contrasts[key] = summarize_contrast(
                per_seed_by_ds[dataset][pair],
                draws_by_ds[dataset][pair],
                level=level,
                flips=flips_by_ds[dataset][pair],
            )
        diff_seed = [x - y for x, y in zip(per_seed_by_ds["aircraft"][pair], per_seed_by_ds["cub"][pair])]
        diff_draws = draws_by_ds["aircraft"][pair] - draws_by_ds["cub"][pair]
        contrasts[f"{prefix}/aircraft-cub/{teacher}/{a}-{b}"] = summarize_contrast(
            diff_seed, diff_draws, level=level
        )

    def add_teacher_diff(prefix: str, a: str, b: str, level: str) -> None:
        vit_pair = (f"vitb16/{a}", f"vitb16/{b}")
        dino_pair = (f"dinov2/{a}", f"dinov2/{b}")
        per_ds_seed = {}
        per_ds_draws = {}
        for dataset in DATASETS:
            per_ds_seed[dataset] = [
                x - y for x, y in zip(per_seed_by_ds[dataset][vit_pair], per_seed_by_ds[dataset][dino_pair])
            ]
            per_ds_draws[dataset] = draws_by_ds[dataset][vit_pair] - draws_by_ds[dataset][dino_pair]
            contrasts[f"{prefix}/{dataset}/vitb16-dinov2/{a}-{b}"] = summarize_contrast(
                per_ds_seed[dataset], per_ds_draws[dataset], level=level
            )
        contrasts[f"{prefix}/aircraft-cub/vitb16-dinov2/{a}-{b}"] = summarize_contrast(
            [x - y for x, y in zip(per_ds_seed["aircraft"], per_ds_seed["cub"])],
            per_ds_draws["aircraft"] - per_ds_draws["cub"],
            level=level,
        )

    # S1: DINOv2 hard vs soft crop replay
    add_single("S1", "dinov2", "crop_replay_hard", "crop_replay", "次要")

    # S2: ViT-B/16 crop replay vs region_uniform and G, plus cross-teacher differences
    add_single("S2", "vitb16", "crop_replay", "region_uniform", "描述")
    add_single("S2", "vitb16", "crop_replay", "G", "描述")
    add_teacher_diff("S2", "crop_replay", "region_uniform", "描述")
    add_teacher_diff("S2", "crop_replay", "G", "描述")

    # S3: DINOv2 deploy_grid vs region_uniform (total gap decomposed by E3)
    add_single("S3", "dinov2", "crop_replay_deploy_grid", "region_uniform", "描述")

    return {
        "step": "step0_S1_S3",
        "n_boot": n_boot,
        "rng_seed": rng_seed,
        "seeds": list(SEEDS),
        "coverage": 0.95,
        "flip_unit": FLIP_UNIT,
        "resampling": (
            "Independent dataset streams in CUB, Aircraft order (matching single_diag_stats.py). "
            "Within each dataset, all methods and teachers share the class-stratified photo and "
            "paired training-seed draws."
        ),
        "code_sha256": next(iter(versions), None),
        "macro_recall": scores,
        "contrasts": contrasts,
    }


def markdown(report: dict) -> str:
    lines = [
        "# 第 0 步 S1–S3：已有 D1–D3 验证预测的配对补算",
        "",
        f"五种子配对宏召回差（pp）。按类分层抽图、配对重抽种子 {report['n_boot']:,} 次，"
        f"随机种子 {report['rng_seed']}。区间为未经多重校正的 95% 百分位区间。",
        f"翻转数单位：{report['flip_unit']}（同一照片在五个种子中重复计入，不视为独立样本）。",
        "",
        *format_contrast_table(report["contrasts"], include_flips=True),
    ]
    return "\n".join(lines) + "\n"


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runs", nargs="?", type=Path, help="Directory containing diag_D1, diag_D2, diag_D3")
    parser.add_argument("--json", type=Path)
    parser.add_argument("--markdown", type=Path)
    parser.add_argument("--list-required", action="store_true",
                        help="Print the relative D1–D3 run directories required for Step 0 + E1/E2 fetch")
    parser.add_argument("--step0-only", action="store_true",
                        help="With --list-required, list only the 80 runs required for S1–S3 (exclude overview)")
    args = parser.parse_args(argv)

    if args.list_required:
        items = [r.relative_dir for r in required_d1_d3_runs(include_e1_e2=not args.step0_only)]
        print(json.dumps({"count": len(items), "runs": items}, indent=2, ensure_ascii=False))
        return 0

    if args.runs is None or args.json is None or args.markdown is None:
        parser.error("RUNS, --json and --markdown are required unless --list-required is set")
    if args.json.resolve() == args.markdown.resolve():
        parser.error("JSON and Markdown need different output paths")

    report = analyze(args.runs)
    for path in (args.json, args.markdown):
        path.parent.mkdir(parents=True, exist_ok=True)
    write_json(args.json, report)
    with atomic_output(args.markdown) as stream:
        stream.write(markdown(report).encode("utf-8"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
