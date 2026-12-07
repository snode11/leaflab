"""Shared prediction loading, paired bootstrap, and flip-count utilities."""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from fractions import Fraction
from pathlib import Path

import numpy as np

from experiments.ravd import single_stats as stats
from experiments.ravd.single_dev_jobs import read
from experiments.ravd.train import config_sha256

from . import DATASETS, OPPOSITE, SEEDS, SUPPORT, UNDECIDED

FLIP_UNIT = "图像 × 种子次数"


def load_run_prediction(directory: Path, *, expected_run_name: str, expected_dataset: str,
                        expected_seed: int, max_epoch: int) -> tuple[stats.Predictions, dict, dict | None]:
    """Load and validate one completed validation run directory."""
    directory = Path(directory)
    record = read(directory / "run_record.json")
    epoch = record.get("selected_epoch")
    if record.get("status") != "completed" or type(epoch) is not int or not 1 <= epoch <= max_epoch:
        raise ValueError(f"unfinished run or invalid selected epoch: {directory}")
    cfg = None
    config_path = directory / "config.json"
    if config_path.is_file():
        cfg = read(config_path)
        if (cfg["run_name"] != expected_run_name or cfg["seed"] != expected_seed
                or cfg["dataset"] != expected_dataset or cfg["selection_metric"] != "macro_recall"
                or config_sha256(cfg) != record.get("config_sha256")):
            raise ValueError(f"run record and config differ: {directory}")
    pred = stats.load_predictions(directory / "val_predictions_selected.npz")
    if (pred.image_ids.ndim != 1 or pred.labels.shape != pred.image_ids.shape
            or pred.probs.ndim != 2 or len(pred.probs) != len(pred.image_ids)):
        raise ValueError(f"prediction rows differ in length or dimensions: {directory}")
    order = np.argsort(pred.image_ids)
    aligned = stats.Predictions(*(array[order] for array in pred))
    return aligned, record, cfg


def align_dataset(methods: Mapping[str, Mapping[int, stats.Predictions]], dataset: str) -> stats.Dataset:
    """Align all methods on one dataset and require complete validation class support."""
    data = stats.align(methods, n_seeds=len(SEEDS))
    if data.seeds != SEEDS:
        raise ValueError(f"{dataset}: expected seeds {list(SEEDS)}, got {list(data.seeds)}")
    if np.unique(data.labels).size != data.num_classes:
        raise ValueError(f"{dataset}: incomplete validation class support")
    return data


def dataset_rng_seeds(rng_seed: int = stats.RNG_SEED) -> dict[str, int]:
    """Independent per-dataset RNG seeds matching single_diag_stats.py (CUB, Aircraft order)."""
    streams = np.random.SeedSequence(rng_seed).spawn(len(DATASETS))
    return {dataset: int(stream.generate_state(1)[0]) for dataset, stream in zip(DATASETS, streams)}


def direction_from_interval(low: float, high: float) -> str:
    if low > 0:
        return SUPPORT
    if high < 0:
        return OPPOSITE
    return UNDECIDED


def summarize_flips(data: stats.Dataset, method_a: str, method_b: str) -> dict:
    """Summarize image x seed flips (method_a vs method_b) while keeping per-class counts."""
    raw = stats.flip_counts(data, method_a, method_b)
    w2c = np.asarray(raw["wrong_to_correct"], dtype=np.int64)
    c2w = np.asarray(raw["correct_to_wrong"], dtype=np.int64)
    w2c_total = int(w2c.sum())
    c2w_total = int(c2w.sum())
    return {
        "unit": FLIP_UNIT,
        "n_images": int(len(data.labels)),
        "n_seeds": int(len(data.seeds)),
        "wrong_to_correct_total": w2c_total,
        "correct_to_wrong_total": c2w_total,
        "net_total": w2c_total - c2w_total,
        "total_changed": w2c_total + c2w_total,
        "by_seed": {
            str(seed): {
                "wrong_to_correct": int(w2c[i].sum()),
                "correct_to_wrong": int(c2w[i].sum()),
                "net": int(w2c[i].sum() - c2w[i].sum()),
            }
            for i, seed in enumerate(data.seeds)
        },
        "per_class": raw,
    }


def summarize_contrast(per_seed: Sequence[Fraction], draws: np.ndarray, *,
                       level: str, flips: dict | None = None) -> dict:
    """Format one paired contrast result with exact mean, 95% percentile CI, direction, and flips."""
    low, high = stats.percentile_interval(draws, family_size=1)
    mean = sum(per_seed, Fraction(0)) / len(per_seed)
    out = {
        "level": level,
        "mean_pp": float(mean),
        "mean_pp_exact": str(mean),
        "by_seed_pp": {str(seed): float(val) for seed, val in zip(SEEDS, per_seed)},
        "positive_seeds": sum(x > 0 for x in per_seed),
        "interval_pp": [low, high],
        "direction": direction_from_interval(low, high),
    }
    if flips is not None:
        out["flips"] = flips
    return out


def bootstrap_dataset_pairs(data: stats.Dataset, pairs: Sequence[tuple[str, str]], *,
                            dataset_seed: int, n_boot: int = stats.N_BOOT) -> tuple[dict, dict]:
    """Compute paired seed diffs, bootstrap draws, and flips for all pairs on one dataset."""
    unique_pairs = list(dict.fromkeys(pairs))
    draws = stats.bootstrap(data, unique_pairs, n_boot=n_boot, rng_seed=dataset_seed)
    per_seed = {}
    samples = {}
    for pair in unique_pairs:
        diffs, _ = stats._paired_seed_differences(data, *pair)
        per_seed[pair] = diffs
        samples[pair] = draws[pair]["seeds_resampled"]
    return per_seed, samples


def format_contrast_table(contrasts: Mapping[str, dict], *, include_flips: bool = True) -> list[str]:
    """Render a Markdown table of contrasts."""
    if include_flips:
        lines = [
            "| 对比（前者减后者） | 层级 | 均差 pp | 正种子 / 5 | 95% 区间 pp | 方向 | 翻转（错→对 / 对→错，图像×种子次数） |",
            "|---|---|---:|---:|---:|---|---|",
        ]
    else:
        lines = [
            "| 对比（前者减后者） | 层级 | 均差 pp | 正种子 / 5 | 95% 区间 pp | 方向 |",
            "|---|---|---:|---:|---:|---|",
        ]
    for key, result in contrasts.items():
        lo, hi = result["interval_pp"]
        base = (f"| {key} | {result['level']} | {result['mean_pp']:.4f} | "
                f"{result['positive_seeds']} | [{lo:.4f}, {hi:.4f}] | {result['direction']} |")
        if include_flips:
            flips = result.get("flips")
            flip_cell = (f"+{flips['wrong_to_correct_total']} / -{flips['correct_to_wrong_total']}"
                         if flips is not None else "—")
            lines.append(f"{base} {flip_cell} |")
        else:
            lines.append(base)
    return lines
