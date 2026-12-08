"""Calibration and 40-job matrix generation for EfficientNet-B0 E4 modern fine-tuning.

Matrix: DINOv2 x {cub, aircraft} x 5 seeds (101, 211, 307, 401, 503) x 4 arms = 40 jobs
under the modern fine-tuning recipe (efficientnet_b0 256^2, trainable_stages=0, freeze_bn=False,
batch_size=12, drop_last=True, lr_head=1e-3, lr_encoder=1e-4, weight_decay=1e-4,
CosineAnnealingLR 60 epochs eta_min=1e-6, synchronized horizontal flip):
  - G_modern           (method="A", val_bn_recal=True, selection_source="raw")
  - region_uniform     (method="region_uniform", val_bn_recal=True, selection_source="recal")
  - crop_replay        (method="crop_replay", crop_bn_mode="frozen", val_bn_recal=True, selection_source="recal")
  - crop_replay_batch  (method="crop_replay", crop_bn_mode="batch_stats", val_bn_recal=True, selection_source="raw")
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
from typing import NamedTuple

import numpy as np

from experiments.ravd import selection, single_training, train
from . import DATASETS, FORBIDDEN_RUN_DIRS, SEEDS
from .bn_diagnostic import read
from .jobs_c import MODERN_EPOCHS, MODERN_ETA_MIN, MODERN_RECIPE, _check_paired_calibrations, _check_positive_calibration

EFFB0_STUDENT = "effb0"
EFFB0_BACKBONE = "efficientnet_b0"
EFFB0_RESOLUTION = 256
EFFB0_BN_LAYERS = 49
EFFB0_KD_WEIGHT = 0.25
EFFB0_SCALE_MULTIPLIER = 0.25

ARMS = (
    ("G_modern", "A", "raw"),
    ("region_uniform", "region_uniform", "val_recal"),
    ("crop_replay", "crop_replay", "val_recal"),
    ("crop_replay", "crop_replay", "crop_bn_batch"),
)

# Verified paths on chern from the completed Step 3 EfficientNet-B0 configurations.
CHERN_DEFAULTS = {
    "cub": {
        "manifest_path": "/home/ET/chenhan/fyp-ravd/manifests/ebfd30010f18c4e9f78bbf6b07ce8174ad32dafb/cub.json",
        "teacher_global_cache": "/home/ET/chenhan/fyp-ravd/runs/teacher/cub/train_global.npz",
        "teacher_view_cache": "/home/ET/chenhan/fyp-ravd/runs/teacher/cub/train_views.npz",
        "formal_head_path": "/home/ET/chenhan/fyp-ravd/runs/teacher/cub/formal_head.npz",
        "image_root": "/home/ET/chenhan/fyp-ravd/data/cub",
        "pretrained_state_path": "/home/ET/chenhan/fyp-ravd/weights/efficientnet_b0_rwightman-7f5810bc.pth",
        "region_targets_path": "/home/ET/chenhan/fyp-ravd/run/single-image-region-dev/targets/crop.npz",
    },
    "aircraft": {
        "manifest_path": "/home/ET/chenhan/fyp-ravd/manifests/ebfd30010f18c4e9f78bbf6b07ce8174ad32dafb/provisional/aircraft.json",
        "teacher_global_cache": "/home/ET/chenhan/fyp-ravd/runs/teacher/aircraft/train_global.npz",
        "teacher_view_cache": "/home/ET/chenhan/fyp-ravd/runs/teacher/aircraft/train_views.npz",
        "formal_head_path": "/home/ET/chenhan/fyp-ravd/runs/teacher/aircraft/formal_head.npz",
        "image_root": "/home/ET/chenhan/fyp-ravd/data/provisional/aircraft",
        "pretrained_state_path": "/home/ET/chenhan/fyp-ravd/weights/efficientnet_b0_rwightman-7f5810bc.pth",
        "region_targets_path": "/home/ET/chenhan/fyp-ravd/run/single-image-step3/settings/aircraft_dinov2_mnv3l/targets/crop.npz",
    },
}

REQUIRED_PATH_KEYS = (
    "manifest_path",
    "teacher_global_cache",
    "teacher_view_cache",
    "formal_head_path",
    "image_root",
    "pretrained_state_path",
    "region_targets_path",
)


class EffB0Job(NamedTuple):
    dataset: str
    arm: str
    method: str
    group: str
    seed: int

    @property
    def run_name(self) -> str:
        return f"e4_effb0_{self.group}_{self.dataset}_dinov2_{EFFB0_STUDENT}_{self.arm}_s{self.seed}"


def matrix() -> list[EffB0Job]:
    return [
        EffB0Job(dataset, arm, method, group, seed)
        for dataset in DATASETS
        for arm, method, group in ARMS
        for seed in SEEDS
    ]


def _assert_safe_dir(path: str | Path) -> None:
    forbidden = set(Path(path).parts) & FORBIDDEN_RUN_DIRS
    if forbidden:
        raise ValueError(f"refusing to write exploratory EffB0 E4 jobs into v4 directory: {sorted(forbidden)}")


def load_dataset_paths(*, templates_dir: Path | None = None, spec_path: Path | None = None,
                       chern_defaults: bool = False) -> dict[str, dict[str, str]]:
    modes = sum(bool(x) for x in (templates_dir, spec_path, chern_defaults))
    if modes != 1:
        raise ValueError("specify exactly one of templates_dir, spec_path, or chern_defaults")
    if chern_defaults:
        paths = {ds: dict(CHERN_DEFAULTS[ds]) for ds in DATASETS}
    elif spec_path is not None:
        raw = read(spec_path)
        paths = {ds: {k: str(raw[ds][k]) for k in REQUIRED_PATH_KEYS} for ds in DATASETS}
    else:
        assert templates_dir is not None
        paths = {}
        for ds in DATASETS:
            tpl_path = templates_dir / f"{ds}_dinov2_{EFFB0_STUDENT}_crop_replay_x25_s{SEEDS[0]}.json"
            if not tpl_path.is_file():
                raise ValueError(f"missing Step 3 EfficientNet-B0 template config: {tpl_path}")
            tpl = read(tpl_path)
            if tpl.get("student_backbone") != EFFB0_BACKBONE or tpl.get("input_resolution") != EFFB0_RESOLUTION:
                raise ValueError(f"template {tpl_path} is not {EFFB0_BACKBONE}@{EFFB0_RESOLUTION}")
            paths[ds] = {k: str(tpl[k]) for k in REQUIRED_PATH_KEYS}
    for ds in DATASETS:
        missing = [k for k in REQUIRED_PATH_KEYS if not paths[ds].get(k)]
        if missing:
            raise ValueError(f"missing required paths for {ds}: {missing}")
    return paths


def _modern_base_fields(dataset: str, ds_paths: dict[str, str], *, seed: int, run_name: str, output_dir: str) -> dict:
    return {
        "batch_size": 12,
        "epochs": MODERN_EPOCHS,
        "lr_head": 1e-3,
        "lr_encoder": 1e-4,
        "weight_decay": 1e-4,
        "drop_last": True,
        "selection_metric": "macro_recall",
        "coef_b": 0,
        "manifest_path": ds_paths["manifest_path"],
        "teacher_global_cache": ds_paths["teacher_global_cache"],
        "teacher_view_cache": ds_paths["teacher_view_cache"],
        "formal_head_path": ds_paths["formal_head_path"],
        "image_root": ds_paths["image_root"],
        "pretrained_state_path": ds_paths["pretrained_state_path"],
        "trainable_stages": 0,
        "input_resolution": EFFB0_RESOLUTION,
        "dataset": dataset,
        "student_backbone": EFFB0_BACKBONE,
        "seed": seed,
        "run_name": run_name,
        "output_dir": output_dir,
        "weight_table_path": None,
        "recipe": MODERN_RECIPE,
        "lr_scheduler": {"name": "cosine", "T_max": MODERN_EPOCHS, "eta_min": MODERN_ETA_MIN},
        "bn_mode": {"overview": "train", "crops": "eval"},
    }


def calibration_base_config(dataset: str, ds_paths: dict[str, str], *, output_dir: str) -> dict:
    """Seed-17 modern_ft G base configuration used by single_training.calibrate."""
    cfg = _modern_base_fields(dataset, ds_paths, seed=17,
                              run_name=f"e4_effb0_cal_base_{dataset}_G_s17", output_dir=output_dir)
    cfg.update(method="A", method_params={"kd_weight": EFFB0_KD_WEIGHT}, coef_a=0)
    return train.validate_config(cfg)


def calibration_file(cal_dir: Path, dataset: str, method: str) -> Path:
    return cal_dir / f"{dataset}_e4_effb0_{method}.json"


def run_calibrations(paths: dict[str, dict[str, str]], cal_dir: Path, *,
                     device: str = "cuda:0", workers: int = 4, output_dir: str | None = None) -> dict[str, Path]:
    cal_dir = cal_dir.resolve()
    cal_dir.mkdir(parents=True, exist_ok=True)
    run_out = str((cal_dir / "runs").resolve()) if output_dir is None else output_dir
    _assert_safe_dir(run_out)
    if device.startswith("cuda"):
        os.environ.setdefault("CUBLAS_WORKSPACE_CONFIG", ":4096:8")
    written: dict[str, Path] = {}
    for ds in DATASETS:
        base_cfg = calibration_base_config(ds, paths[ds], output_dir=run_out)
        base_path = cal_dir / f"{ds}_effb0_modern_G_s17.json"
        selection._publish(cal_dir, {base_path.name: base_cfg})
        for method in ("region_uniform", "crop_replay"):
            out_path = calibration_file(cal_dir, ds, method)
            if not out_path.is_file():
                single_training.calibrate(
                    base_path, method, Path(paths[ds]["region_targets_path"]),
                    out_path, device, workers,
                )
            written[f"{ds}/{method}"] = out_path
    verify_calibrations(cal_dir)
    return written


def verify_calibrations(cal_dir: Path) -> dict[str, dict[str, float]]:
    ratios: dict[str, dict[str, float]] = {"region_uniform": {}, "crop_replay": {}}
    for ds in DATASETS:
        ru = read(calibration_file(cal_dir, ds, "region_uniform"))
        cr = read(calibration_file(cal_dir, ds, "crop_replay"))
        _check_paired_calibrations(ru, cr, label=f"E4_effb0/{ds}")
        inputs = ru.get("scale_inputs", {})
        if (inputs.get("student_backbone") != EFFB0_BACKBONE
                or inputs.get("input_resolution") != EFFB0_RESOLUTION
                or inputs.get("trainable_stages") != 0
                or inputs.get("recipe") != MODERN_RECIPE):
            raise ValueError(f"E4_effb0/{ds}: calibration scale_inputs mismatch: {inputs}")
        bs = inputs["batch_size"]
        ratios["region_uniform"][ds] = _check_positive_calibration(
            ru, expected_method="region_uniform", batch_size=bs, label=f"E4_effb0/{ds}/region_uniform"
        )
        ratios["crop_replay"][ds] = _check_positive_calibration(
            cr, expected_method="crop_replay", batch_size=bs, label=f"E4_effb0/{ds}/crop_replay"
        )
    return ratios


def config_for(job: EffB0Job, ds_paths: dict[str, str], ratios: dict[str, dict[str, float]],
               cal_dir: Path, output_dir: str) -> dict:
    _assert_safe_dir(output_dir)
    cfg = _modern_base_fields(job.dataset, ds_paths, seed=job.seed, run_name=job.run_name, output_dir=output_dir)
    if job.arm == "G_modern":
        cfg.update(
            method="A",
            method_params={"kd_weight": EFFB0_KD_WEIGHT},
            coef_a=0,
            val_bn_recal=True,
            selection_source="raw",
        )
    elif job.arm == "region_uniform":
        cfg.update(
            method="region_uniform",
            method_params={"kd_weight": EFFB0_KD_WEIGHT, "scale_multiplier": EFFB0_SCALE_MULTIPLIER},
            coef_a=EFFB0_SCALE_MULTIPLIER * ratios["region_uniform"][job.dataset],
            gradient_scale_path=str(calibration_file(cal_dir, job.dataset, "region_uniform").resolve()),
            region_targets_path=ds_paths["region_targets_path"],
            val_bn_recal=True,
            selection_source="recal",
        )
    elif job.arm == "crop_replay":
        batch = job.group == "crop_bn_batch"
        cfg.update(
            method="crop_replay",
            method_params={"kd_weight": EFFB0_KD_WEIGHT, "scale_multiplier": EFFB0_SCALE_MULTIPLIER},
            coef_a=EFFB0_SCALE_MULTIPLIER * ratios["crop_replay"][job.dataset],
            gradient_scale_path=str(calibration_file(cal_dir, job.dataset, "crop_replay").resolve()),
            region_targets_path=ds_paths["region_targets_path"],
            val_bn_recal=True,
            selection_source="raw" if batch else "recal",
            crop_bn_mode="batch_stats" if batch else "frozen",
        )
    else:
        raise ValueError(f"unsupported EffB0 E4 arm: {job.arm!r}")
    return train.validate_config(cfg)


def generate(paths: dict[str, dict[str, str]], cal_dir: Path, output: Path, *, runs_dir: str) -> Path:
    _assert_safe_dir(runs_dir)
    cal_dir = cal_dir.resolve()
    output = output.resolve()
    ratios = verify_calibrations(cal_dir)
    files: dict[str, object] = {}
    jobs = []
    for job in matrix():
        cfg = config_for(job, paths[job.dataset], ratios, cal_dir, runs_dir)
        files[job.run_name + ".json"] = cfg
        jobs.append({
            "run_name": job.run_name,
            "group": job.group,
            "dataset": job.dataset,
            "arm": job.arm,
            "method": job.method,
            "seed": job.seed,
            "config": job.run_name + ".json",
            "student_backbone": EFFB0_BACKBONE,
            "input_resolution": EFFB0_RESOLUTION,
        })
    files["manifest.json"] = {
        "schema": "ravd_effb0_e4_v1",
        "student_backbone": EFFB0_BACKBONE,
        "input_resolution": EFFB0_RESOLUTION,
        "epochs": MODERN_EPOCHS,
        "jobs": jobs,
    }
    selection._publish(output, files)
    return output / "manifest.json"


def load_jobs(manifest: Path) -> list[dict]:
    data = read(manifest)
    rows = data["jobs"]
    expected = {job.run_name: job for job in matrix()}
    if len(rows) != len(expected) or {r["run_name"] for r in rows} != expected.keys():
        raise ValueError(f"expected the complete {len(expected)}-run EffB0 E4 matrix, got {len(rows)}")
    for row in rows:
        job = expected[row["run_name"]]
        if (row["group"], row["dataset"], row["arm"], row["method"], row["seed"], row["config"],
                row["student_backbone"], row["input_resolution"]) != (
                job.group, job.dataset, job.arm, job.method, job.seed, job.run_name + ".json",
                EFFB0_BACKBONE, EFFB0_RESOLUTION):
            raise ValueError(f"incorrect EffB0 E4 matrix entry for {job.run_name}")
    return rows


def checked_config(manifest: Path, row: dict) -> dict:
    cfg = train.validate_config(read(manifest.parent / row["config"]))
    expected_batch = row["group"] == "crop_bn_batch"
    expected_selection = "raw" if row["group"] in ("raw", "crop_bn_batch") else "recal"
    expected_crop_mode = "batch_stats" if expected_batch else "frozen"
    if (cfg["run_name"], cfg["dataset"], cfg["method"], cfg["seed"], cfg["recipe"],
            cfg["input_resolution"], cfg["student_backbone"], cfg["trainable_stages"],
            cfg["epochs"], cfg["selection_metric"], cfg.get("val_bn_recal"),
            cfg.get("selection_source"), cfg.get("crop_bn_mode", "frozen")) != (
            row["run_name"], row["dataset"], row["method"], row["seed"], MODERN_RECIPE,
            EFFB0_RESOLUTION, EFFB0_BACKBONE, 0, MODERN_EPOCHS, "macro_recall",
            True, expected_selection, expected_crop_mode):
        raise ValueError(f"configuration does not match EffB0 E4 specification: {row['run_name']}")
    return cfg


def _add_source_args(parser: argparse.ArgumentParser) -> None:
    src = parser.add_mutually_exclusive_group(required=True)
    src.add_argument("--templates", type=Path, help="directory containing Step 3 effb0 configs")
    src.add_argument("--spec", type=Path, help="JSON mapping dataset -> required server paths")
    src.add_argument("--chern-defaults", action="store_true", help="use verified chern paths")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    p_cal = sub.add_parser("calibrate", help="run the 4 EfficientNet-B0 modern_ft gradient calibrations")
    _add_source_args(p_cal)
    p_cal.add_argument("--cal-dir", type=Path, required=True)
    p_cal.add_argument("--device", default="cuda:0")
    p_cal.add_argument("--workers", type=int, default=4)

    p_gen = sub.add_parser("generate", help="generate the 40 validated configs and manifest.json")
    _add_source_args(p_gen)
    p_gen.add_argument("--cal-dir", type=Path, required=True)
    p_gen.add_argument("--out", type=Path, required=True)
    p_gen.add_argument("--runs-dir", required=True)

    p_all = sub.add_parser("prepare-all", help="run calibrations and generate the 40 configs + manifest.json")
    _add_source_args(p_all)
    p_all.add_argument("--cal-dir", type=Path, required=True)
    p_all.add_argument("--out", type=Path, required=True)
    p_all.add_argument("--runs-dir", required=True)
    p_all.add_argument("--device", default="cuda:0")
    p_all.add_argument("--workers", type=int, default=4)

    args = parser.parse_args(argv)
    paths = load_dataset_paths(templates_dir=args.templates, spec_path=args.spec,
                               chern_defaults=args.chern_defaults)
    if args.command == "calibrate":
        written = run_calibrations(paths, args.cal_dir, device=args.device, workers=args.workers)
        print(json.dumps({k: str(v) for k, v in written.items()}, indent=2))
        return 0
    if args.command == "generate":
        manifest = generate(paths, args.cal_dir, args.out, runs_dir=args.runs_dir)
        print(manifest)
        return 0
    run_calibrations(paths, args.cal_dir, device=args.device, workers=args.workers)
    manifest = generate(paths, args.cal_dir, args.out, runs_dir=args.runs_dir)
    print(manifest)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
