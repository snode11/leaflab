"""Donor table generation, region_sdd calibration, and 40-job matrix generation for MNv3-L E4 mechanism controls.

Matrix: DINOv2 x {cub, aircraft} x 5 seeds (101, 211, 307, 401, 503) x 4 arms = 40 jobs
under the modern fine-tuning recipe (mobilenet_v3_large 352^2, trainable_stages=0, freeze_bn=False,
batch_size=12, drop_last=True, lr_head=1e-3, lr_encoder=1e-4, weight_decay=1e-4,
CosineAnnealingLR 60 epochs eta_min=1e-6, synchronized horizontal flip, val_bn_recal=True,
selection_source="recal"):
  - region_uniform_vfixed (method="region_uniform_vfixed", reuses region_uniform calibration)
  - region_uniform_donor  (method="region_uniform_donor", reuses region_uniform calibration)
  - region_sdd            (method="region_sdd", calibrated under modern_ft)
  - G_modern              (method="A", val_bn_recal=True, selection_source="recal")

Optional fallback (--include-region-uniform, 50 jobs): adds the 10 region_uniform val_recal jobs
in-batch when Smoke Gate 1 fails to match bnfix byte-for-byte.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
from typing import NamedTuple

from experiments.ravd import selection, single_targets, single_training, train
from . import DATASETS, FORBIDDEN_RUN_DIRS, RESOLUTION, SEEDS, STUDENT, STUDENT_BACKBONE
from .bn_diagnostic import read
from .jobs_c import MODERN_EPOCHS, MODERN_ETA_MIN, MODERN_RECIPE, _check_paired_calibrations, _check_positive_calibration

MECH_KD_WEIGHT = 0.25
MECH_SCALE_MULTIPLIER = 0.25

BASE_ARMS = (
    ("region_uniform_vfixed", "region_uniform_vfixed", "val_recal"),
    ("region_uniform_donor", "region_uniform_donor", "val_recal"),
    ("region_sdd", "region_sdd", "val_recal"),
    ("G_modern", "A", "val_recal"),
)
REGION_UNIFORM_ARM = ("region_uniform", "region_uniform", "val_recal")

# Verified paths on chern from effb0_e4_jobs and completed MNv3-L E4 / bnfix configurations.
CHERN_DEFAULTS = {
    "cub": {
        "manifest_path": "/home/ET/chenhan/fyp-ravd/manifests/ebfd30010f18c4e9f78bbf6b07ce8174ad32dafb/cub.json",
        "teacher_global_cache": "/home/ET/chenhan/fyp-ravd/runs/teacher/cub/train_global.npz",
        "teacher_view_cache": "/home/ET/chenhan/fyp-ravd/runs/teacher/cub/train_views.npz",
        "formal_head_path": "/home/ET/chenhan/fyp-ravd/runs/teacher/cub/formal_head.npz",
        "image_root": "/home/ET/chenhan/fyp-ravd/data/cub",
        "pretrained_state_path": "/home/ET/chenhan/fyp-ravd/weights/mobilenet_v3_large-8738ca79.pth",
        "region_targets_path": "/home/ET/chenhan/fyp-ravd/run/single-image-region-dev/targets/crop.npz",
        "donor_region_targets_path": "/home/ET/chenhan/fyp-ravd/run/single-image-e4-mech/targets/cub_crop_donor.npz",
        "region_uniform_scale_path": "/home/ET/chenhan/fyp-ravd/run/single-image-replay-c/calibrations/cub_e4_region_uniform.json",
    },
    "aircraft": {
        "manifest_path": "/home/ET/chenhan/fyp-ravd/manifests/ebfd30010f18c4e9f78bbf6b07ce8174ad32dafb/provisional/aircraft.json",
        "teacher_global_cache": "/home/ET/chenhan/fyp-ravd/runs/teacher/aircraft/train_global.npz",
        "teacher_view_cache": "/home/ET/chenhan/fyp-ravd/runs/teacher/aircraft/train_views.npz",
        "formal_head_path": "/home/ET/chenhan/fyp-ravd/runs/teacher/aircraft/formal_head.npz",
        "image_root": "/home/ET/chenhan/fyp-ravd/data/provisional/aircraft",
        "pretrained_state_path": "/home/ET/chenhan/fyp-ravd/weights/mobilenet_v3_large-8738ca79.pth",
        "region_targets_path": "/home/ET/chenhan/fyp-ravd/run/single-image-step3/settings/aircraft_dinov2_mnv3l/targets/crop.npz",
        "donor_region_targets_path": "/home/ET/chenhan/fyp-ravd/run/single-image-e4-mech/targets/aircraft_crop_donor.npz",
        "region_uniform_scale_path": "/home/ET/chenhan/fyp-ravd/run/single-image-replay-c/calibrations/aircraft_e4_region_uniform.json",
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
    "donor_region_targets_path",
    "region_uniform_scale_path",
)


class MechJob(NamedTuple):
    dataset: str
    arm: str
    method: str
    group: str
    seed: int

    @property
    def run_name(self) -> str:
        return f"e4_mech_{self.group}_{self.dataset}_dinov2_{STUDENT}_{self.arm}_s{self.seed}"


def arms_for(*, include_region_uniform: bool = False) -> tuple[tuple[str, str, str], ...]:
    return (*BASE_ARMS, REGION_UNIFORM_ARM) if include_region_uniform else BASE_ARMS


def matrix(*, include_region_uniform: bool = False) -> list[MechJob]:
    return [
        MechJob(dataset, arm, method, group, seed)
        for dataset in DATASETS
        for arm, method, group in arms_for(include_region_uniform=include_region_uniform)
        for seed in SEEDS
    ]


def _assert_safe_dir(path: str | Path) -> None:
    forbidden = set(Path(path).parts) & FORBIDDEN_RUN_DIRS
    if forbidden:
        raise ValueError(f"refusing to write exploratory E4 mechanism jobs into v4 directory: {sorted(forbidden)}")


def load_dataset_paths(*, spec_path: Path | None = None, chern_defaults: bool = False,
                       donor_targets_dir: Path | None = None,
                       ru_cal_dir: Path | None = None) -> dict[str, dict[str, str]]:
    if bool(spec_path) == bool(chern_defaults):
        raise ValueError("specify exactly one of spec_path or chern_defaults")
    if chern_defaults:
        paths = {ds: dict(CHERN_DEFAULTS[ds]) for ds in DATASETS}
    else:
        assert spec_path is not None
        raw = read(spec_path)
        paths = {ds: {k: str(raw[ds][k]) for k in REQUIRED_PATH_KEYS} for ds in DATASETS}
    if donor_targets_dir is not None:
        base = donor_targets_dir.resolve()
        for ds in DATASETS:
            paths[ds]["donor_region_targets_path"] = str(base / f"{ds}_crop_donor.npz")
    if ru_cal_dir is not None:
        base = ru_cal_dir.resolve()
        for ds in DATASETS:
            paths[ds]["region_uniform_scale_path"] = str(base / f"{ds}_e4_region_uniform.json")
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
        "input_resolution": RESOLUTION,
        "dataset": dataset,
        "student_backbone": STUDENT_BACKBONE,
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
    cfg = _modern_base_fields(
        dataset, ds_paths, seed=17,
        run_name=f"e4_mech_cal_base_{dataset}_G_s17", output_dir=output_dir,
    )
    cfg.update(method="A", method_params={"kd_weight": MECH_KD_WEIGHT}, coef_a=0)
    return train.validate_config(cfg)


def calibration_file(cal_dir: Path, dataset: str, method: str = "region_sdd") -> Path:
    return cal_dir / f"{dataset}_e4_mech_{method}.json"


def run_donor_targets(paths: dict[str, dict[str, str]]) -> dict[str, dict]:
    """Generate the same-class cross-fold donor region target tables for CUB and Aircraft."""
    results: dict[str, dict] = {}
    for ds in DATASETS:
        out_path = Path(paths[ds]["donor_region_targets_path"])
        out_path.parent.mkdir(parents=True, exist_ok=True)
        if not out_path.is_file():
            meta = single_targets.crop_donor_targets(
                Path(paths[ds]["manifest_path"]),
                Path(paths[ds]["formal_head_path"]).parent,
                out_path,
            )
            results[ds] = {
                "path": str(out_path),
                "n_train": meta["n_train"],
                "donor_match_failures": meta["donor_match_failures"],
            }
        else:
            import numpy as np
            with np.load(out_path, allow_pickle=False) as table:
                meta = json.loads(str(table["metadata"]))
            results[ds] = {
                "path": str(out_path),
                "n_train": meta.get("n_train", len(table["image_ids"])),
                "donor_match_failures": meta.get("donor_match_failures", 0),
                "reused_existing": True,
            }
    return results


def run_calibrations(paths: dict[str, dict[str, str]], cal_dir: Path, *,
                     device: str = "cuda:0", workers: int = 4, output_dir: str | None = None) -> dict[str, Path]:
    """Run the two modern_ft gradient calibrations for region_sdd (CUB and Aircraft)."""
    cal_dir = cal_dir.resolve()
    cal_dir.mkdir(parents=True, exist_ok=True)
    run_out = str((cal_dir / "runs").resolve()) if output_dir is None else output_dir
    _assert_safe_dir(run_out)
    if device.startswith("cuda"):
        os.environ.setdefault("CUBLAS_WORKSPACE_CONFIG", ":4096:8")
    written: dict[str, Path] = {}
    for ds in DATASETS:
        base_cfg = calibration_base_config(ds, paths[ds], output_dir=run_out)
        base_path = cal_dir / f"{ds}_mnv3l_modern_G_s17.json"
        selection._publish(cal_dir, {base_path.name: base_cfg})
        out_path = calibration_file(cal_dir, ds, "region_sdd")
        if not out_path.is_file():
            single_training.calibrate(
                base_path, "region_sdd", Path(paths[ds]["region_targets_path"]),
                out_path, device, workers,
            )
        written[f"{ds}/region_sdd"] = out_path
    verify_calibrations(cal_dir, paths)
    return written


def verify_calibrations(cal_dir: Path, paths: dict[str, dict[str, str]]) -> dict[str, dict[str, float]]:
    """Verify paired modern_ft calibrations for region_uniform (reused) and region_sdd (new)."""
    ratios: dict[str, dict[str, float]] = {"region_uniform": {}, "region_sdd": {}}
    for ds in DATASETS:
        ru = read(paths[ds]["region_uniform_scale_path"])
        sdd = read(calibration_file(cal_dir, ds, "region_sdd"))
        _check_paired_calibrations(sdd, ru, label=f"E4_mech/{ds}")
        inputs = ru.get("scale_inputs", {})
        if (inputs.get("student_backbone") != STUDENT_BACKBONE
                or inputs.get("input_resolution") != RESOLUTION
                or inputs.get("trainable_stages") != 0
                or inputs.get("recipe") != MODERN_RECIPE):
            raise ValueError(f"E4_mech/{ds}: calibration scale_inputs mismatch: {inputs}")
        bs = inputs["batch_size"]
        ratios["region_uniform"][ds] = _check_positive_calibration(
            ru, expected_method="region_uniform", batch_size=bs, label=f"E4_mech/{ds}/region_uniform"
        )
        ratios["region_sdd"][ds] = _check_positive_calibration(
            sdd, expected_method="region_sdd", batch_size=bs, label=f"E4_mech/{ds}/region_sdd"
        )
    return ratios


def config_for(job: MechJob, ds_paths: dict[str, str], ratios: dict[str, dict[str, float]],
               cal_dir: Path, output_dir: str) -> dict:
    _assert_safe_dir(output_dir)
    cfg = _modern_base_fields(job.dataset, ds_paths, seed=job.seed, run_name=job.run_name, output_dir=output_dir)
    cfg.update(val_bn_recal=True, selection_source="recal")
    ru_scale = str(Path(ds_paths["region_uniform_scale_path"]))
    if job.arm == "G_modern":
        cfg.update(
            method="A",
            method_params={"kd_weight": MECH_KD_WEIGHT},
            coef_a=0,
        )
    elif job.arm == "region_uniform":
        cfg.update(
            method="region_uniform",
            method_params={"kd_weight": MECH_KD_WEIGHT, "scale_multiplier": MECH_SCALE_MULTIPLIER},
            coef_a=MECH_SCALE_MULTIPLIER * ratios["region_uniform"][job.dataset],
            gradient_scale_path=ru_scale,
            region_targets_path=ds_paths["region_targets_path"],
        )
    elif job.arm == "region_uniform_vfixed":
        cfg.update(
            method="region_uniform_vfixed",
            method_params={"kd_weight": MECH_KD_WEIGHT, "scale_multiplier": MECH_SCALE_MULTIPLIER},
            coef_a=MECH_SCALE_MULTIPLIER * ratios["region_uniform"][job.dataset],
            gradient_scale_path=ru_scale,
            region_targets_path=ds_paths["region_targets_path"],
        )
    elif job.arm == "region_uniform_donor":
        cfg.update(
            method="region_uniform_donor",
            method_params={"kd_weight": MECH_KD_WEIGHT, "scale_multiplier": MECH_SCALE_MULTIPLIER},
            coef_a=MECH_SCALE_MULTIPLIER * ratios["region_uniform"][job.dataset],
            gradient_scale_path=ru_scale,
            region_targets_path=ds_paths["region_targets_path"],
            control_targets_path=ds_paths["donor_region_targets_path"],
        )
    elif job.arm == "region_sdd":
        cfg.update(
            method="region_sdd",
            method_params={"kd_weight": MECH_KD_WEIGHT, "scale_multiplier": MECH_SCALE_MULTIPLIER},
            coef_a=MECH_SCALE_MULTIPLIER * ratios["region_sdd"][job.dataset],
            gradient_scale_path=str(calibration_file(cal_dir, job.dataset, "region_sdd").resolve()),
            region_targets_path=ds_paths["region_targets_path"],
        )
    else:
        raise ValueError(f"unsupported E4 mechanism arm: {job.arm!r}")
    return train.validate_config(cfg)


def generate(paths: dict[str, dict[str, str]], cal_dir: Path, output: Path, *,
             runs_dir: str, include_region_uniform: bool = False) -> Path:
    _assert_safe_dir(runs_dir)
    cal_dir = cal_dir.resolve()
    output = output.resolve()
    ratios = verify_calibrations(cal_dir, paths)
    files: dict[str, object] = {}
    jobs = []
    for job in matrix(include_region_uniform=include_region_uniform):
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
            "student_backbone": STUDENT_BACKBONE,
            "input_resolution": RESOLUTION,
        })
    files["manifest.json"] = {
        "schema": "ravd_e4_mech_v1",
        "student_backbone": STUDENT_BACKBONE,
        "input_resolution": RESOLUTION,
        "epochs": MODERN_EPOCHS,
        "include_region_uniform": include_region_uniform,
        "jobs": jobs,
    }
    selection._publish(output, files)
    return output / "manifest.json"


def load_jobs(manifest: Path) -> list[dict]:
    data = read(manifest)
    include_ru = bool(data.get("include_region_uniform", False))
    rows = data["jobs"]
    expected = {job.run_name: job for job in matrix(include_region_uniform=include_ru)}
    if len(rows) != len(expected) or {r["run_name"] for r in rows} != expected.keys():
        raise ValueError(f"expected the complete {len(expected)}-run E4 mechanism matrix, got {len(rows)}")
    for row in rows:
        job = expected[row["run_name"]]
        if (row["group"], row["dataset"], row["arm"], row["method"], row["seed"], row["config"],
                row["student_backbone"], row["input_resolution"]) != (
                job.group, job.dataset, job.arm, job.method, job.seed, job.run_name + ".json",
                STUDENT_BACKBONE, RESOLUTION):
            raise ValueError(f"incorrect E4 mechanism matrix entry for {job.run_name}")
    return rows


def checked_config(manifest: Path, row: dict) -> dict:
    cfg = train.validate_config(read(manifest.parent / row["config"]))
    if (cfg["run_name"], cfg["dataset"], cfg["method"], cfg["seed"], cfg["recipe"],
            cfg["input_resolution"], cfg["student_backbone"], cfg["trainable_stages"],
            cfg["epochs"], cfg["batch_size"], cfg["drop_last"], cfg["selection_metric"],
            cfg.get("val_bn_recal"), cfg.get("selection_source"), cfg.get("crop_bn_mode", "frozen")) != (
            row["run_name"], row["dataset"], row["method"], row["seed"], MODERN_RECIPE,
            RESOLUTION, STUDENT_BACKBONE, 0, MODERN_EPOCHS, 12, True, "macro_recall",
            True, "recal", "frozen"):
        raise ValueError(f"configuration does not match E4 mechanism specification: {row['run_name']}")
    return cfg


def _add_source_args(parser: argparse.ArgumentParser) -> None:
    src = parser.add_mutually_exclusive_group(required=True)
    src.add_argument("--spec", type=Path, help="JSON mapping dataset -> required server paths")
    src.add_argument("--chern-defaults", action="store_true", help="use verified chern paths")
    parser.add_argument("--donor-targets-dir", type=Path, help="override directory for {ds}_crop_donor.npz")
    parser.add_argument("--ru-cal-dir", type=Path, help="override directory for {ds}_e4_region_uniform.json")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    p_donor = sub.add_parser("donor-targets", help="generate CUB and Aircraft crop_donor.npz tables")
    _add_source_args(p_donor)

    p_cal = sub.add_parser("calibrate", help="run the 2 MNv3-L modern_ft region_sdd gradient calibrations")
    _add_source_args(p_cal)
    p_cal.add_argument("--cal-dir", type=Path, required=True)
    p_cal.add_argument("--device", default="cuda:0")
    p_cal.add_argument("--workers", type=int, default=4)

    p_gen = sub.add_parser("generate", help="generate the 40 (or 50) validated configs and manifest.json")
    _add_source_args(p_gen)
    p_gen.add_argument("--cal-dir", type=Path, required=True)
    p_gen.add_argument("--out", type=Path, required=True)
    p_gen.add_argument("--runs-dir", required=True)
    p_gen.add_argument("--include-region-uniform", action="store_true",
                       help="include 10 in-batch region_uniform jobs (fallback if Smoke Gate 1 fails)")

    p_all = sub.add_parser("prepare-all", help="generate donor tables, calibrate region_sdd, and generate configs")
    _add_source_args(p_all)
    p_all.add_argument("--cal-dir", type=Path, required=True)
    p_all.add_argument("--out", type=Path, required=True)
    p_all.add_argument("--runs-dir", required=True)
    p_all.add_argument("--device", default="cuda:0")
    p_all.add_argument("--workers", type=int, default=4)
    p_all.add_argument("--include-region-uniform", action="store_true",
                       help="include 10 in-batch region_uniform jobs (fallback if Smoke Gate 1 fails)")

    args = parser.parse_args(argv)
    paths = load_dataset_paths(
        spec_path=args.spec,
        chern_defaults=args.chern_defaults,
        donor_targets_dir=args.donor_targets_dir,
        ru_cal_dir=args.ru_cal_dir,
    )
    if args.command == "donor-targets":
        print(json.dumps(run_donor_targets(paths), indent=2, ensure_ascii=False))
        return 0
    if args.command == "calibrate":
        written = run_calibrations(paths, args.cal_dir, device=args.device, workers=args.workers)
        print(json.dumps({k: str(v) for k, v in written.items()}, indent=2))
        return 0
    if args.command == "generate":
        manifest = generate(
            paths, args.cal_dir, args.out, runs_dir=args.runs_dir,
            include_region_uniform=args.include_region_uniform,
        )
        print(manifest)
        return 0
    run_donor_targets(paths)
    run_calibrations(paths, args.cal_dir, device=args.device, workers=args.workers)
    manifest = generate(
        paths, args.cal_dir, args.out, runs_dir=args.runs_dir,
        include_region_uniform=args.include_region_uniform,
    )
    print(manifest)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
