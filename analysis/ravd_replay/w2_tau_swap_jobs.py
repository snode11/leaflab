"""Prepare fixed local-temperature targets, gradient calibrations and the W2 GPU pool queue."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
from typing import NamedTuple

import numpy as np

from experiments.ravd import selection, single_targets, single_training, train
from experiments.ravd.data.dataset import file_sha256
from experiments.ravd.losses import TEMPERATURE
from . import DATASETS, FORBIDDEN_RUN_DIRS, RESOLUTION, SEEDS, STUDENT, STUDENT_BACKBONE
from . import e4_mech_jobs as e4
from .bn_diagnostic import read
from .jobs_c import MODERN_EPOCHS, _check_positive_calibration

SWAP_TAU = {"cub": 2.85, "aircraft": 0.75}
ARMS = ("region_uniform", "region_uniform_vfixed", "region_uniform_donor")
SOURCE_PATHS = ("manifest_path", "teacher_global_cache", "teacher_view_cache", "formal_head_path",
                "image_root", "pretrained_state_path")
CHERN_DEFAULTS = {ds: {key: e4.CHERN_DEFAULTS[ds][key] for key in SOURCE_PATHS} for ds in DATASETS}


def _tau_tag(tau: float) -> str:
    return str(tau).replace(".", "p")


class TauSwapJob(NamedTuple):
    dataset: str
    arm: str
    seed: int
    fixed_tau: float

    @property
    def run_name(self) -> str:
        return f"w2_tauswap_{self.dataset}_t{_tau_tag(self.fixed_tau)}_dinov2_{STUDENT}_{self.arm}_s{self.seed}"


def matrix() -> list[TauSwapJob]:
    return [TauSwapJob(ds, arm, seed, SWAP_TAU[ds]) for ds in DATASETS for arm in ARMS for seed in SEEDS]


def _assert_safe_dir(path: str | Path) -> Path:
    path = Path(path)
    resolved = path.resolve()
    if FORBIDDEN_RUN_DIRS.intersection(path.parts + resolved.parts):
        raise ValueError(f"refusing to write W2 outputs into a frozen directory: {path}")
    return resolved


def load_dataset_paths(*, spec_path: Path | None = None, chern_defaults: bool = False) -> dict:
    if (spec_path is not None) == chern_defaults:
        raise ValueError("specify exactly one of spec_path or chern_defaults")
    if chern_defaults:
        return {ds: dict(paths) for ds, paths in CHERN_DEFAULTS.items()}
    spec = read(spec_path)
    paths = {}
    for ds in DATASETS:
        source = spec.get(ds, {})
        for key in SOURCE_PATHS:
            if not isinstance(source.get(key), str) or not source[key].strip():
                raise ValueError(f"missing input path {ds}/{key}")
        paths[ds] = {key: str((spec_path.parent / source[key]).resolve()) for key in SOURCE_PATHS}
    return paths


def target_file(directory: Path, dataset: str, kind: str) -> Path:
    return directory / f"{dataset}_{kind}_tau{_tau_tag(SWAP_TAU[dataset])}.npz"


def calibration_file(directory: Path, dataset: str) -> Path:
    return directory / f"{dataset}_region_uniform_tau{_tau_tag(SWAP_TAU[dataset])}_s17.json"


def _check_target(path: Path, dataset: str, kind: str, ds_paths: dict) -> None:
    tau = SWAP_TAU[dataset]
    expected = {
        "kind": kind, "T": TEMPERATURE, "fixed_tau": tau,
        "temperature_selection": {"selected": "fixed_override", "fixed_tau": tau},
        "manifest_sha256": file_sha256(ds_paths["manifest_path"]),
        "teacher_report_sha256": file_sha256(Path(ds_paths["formal_head_path"]).with_name("teacher_report.json")),
    }
    with np.load(path, allow_pickle=False) as table:
        meta = json.loads(str(table["metadata"]))
        for key, value in expected.items():
            if meta.get(key) != value:
                raise ValueError(f"{path}: target metadata mismatch for {key}")
        temperatures = table["tau"]
        if temperatures.shape != table["image_ids"].shape or not np.all(temperatures == tau):
            raise ValueError(f"{path}: target temperatures differ from fixed_tau")
        if kind == "crop_donor":
            if meta.get("label_source") != single_targets.DONOR_LABEL_SOURCE:
                raise ValueError(f"{path}: donor target metadata mismatch for label_source")
            if "donor_rows" not in table.files or table["donor_rows"].shape != table["image_ids"].shape:
                raise ValueError(f"{path}: donor target missing valid donor_rows")


def run_targets(paths: dict, targets_dir: Path) -> list[Path]:
    targets_dir = _assert_safe_dir(targets_dir)
    tables = []
    with selection._output_lock(targets_dir):
        for ds in DATASETS:
            ds_paths = paths[ds]
            for kind, writer in (("crop", single_targets.crop_targets), ("crop_donor", single_targets.crop_donor_targets)):
                path = target_file(targets_dir, ds, kind)
                if not path.exists():
                    writer(Path(ds_paths["manifest_path"]), Path(ds_paths["formal_head_path"]).parent,
                           path, fixed_tau=SWAP_TAU[ds])
                _check_target(path, ds, kind, ds_paths)
                tables.append(path)
    return tables


def _calibration_ratio(path: Path, crop: Path, base: dict) -> float:
    report = read(path)
    ratio = _check_positive_calibration(report, expected_method="region_uniform",
                                        batch_size=base["batch_size"], label=str(path))
    if report.get("kd_weight") != base["method_params"]["kd_weight"]:
        raise ValueError(f"{path}: calibration kd_weight mismatch")
    if report.get("target_sha256") != file_sha256(crop):
        raise ValueError(f"{path}: calibration target_sha256 differs from the swapped crop table")
    if report.get("scale_inputs") != single_training._scale_inputs(base):
        raise ValueError(f"{path}: calibration scale_inputs differ from the modern_ft inputs")
    return ratio


def run_calibrations(paths: dict, targets_dir: Path, cal_dir: Path, *,
                     device: str = "cuda:0", workers: int = 4) -> list[Path]:
    cal_dir = _assert_safe_dir(cal_dir)
    if device.startswith("cuda"):
        os.environ.setdefault("CUBLAS_WORKSPACE_CONFIG", ":4096:8")
    calibrations = []
    with selection._output_lock(cal_dir):
        for ds in DATASETS:
            crop = target_file(targets_dir, ds, "crop")
            _check_target(crop, ds, "crop", paths[ds])
            base = e4.calibration_base_config(ds, paths[ds], output_dir=str(cal_dir))
            path = calibration_file(cal_dir, ds)
            if not path.exists():
                single_training.calibrate(base, method="region_uniform", targets_path=crop, out=path,
                                          device=device, workers=workers)
            _calibration_ratio(path, crop, base)
            calibrations.append(path)
    return calibrations


def generate(paths: dict, targets_dir: Path, cal_dir: Path, output: Path, *, runs_dir: str | Path) -> Path:
    output, runs_dir = _assert_safe_dir(output), _assert_safe_dir(runs_dir)
    targets_dir, cal_dir = targets_dir.resolve(), cal_dir.resolve()
    templates = {}
    for ds in DATASETS:
        crop = target_file(targets_dir, ds, "crop")
        _check_target(crop, ds, "crop", paths[ds])
        _check_target(target_file(targets_dir, ds, "crop_donor"), ds, "crop_donor", paths[ds])
        base = e4.calibration_base_config(ds, paths[ds], output_dir=str(runs_dir))
        scale = calibration_file(cal_dir, ds)
        ratio = _calibration_ratio(scale, crop, base)
        templates[ds] = {
            **base, "val_bn_recal": True, "selection_source": "recal",
            "method_params": {"kd_weight": e4.MECH_KD_WEIGHT, "scale_multiplier": e4.MECH_SCALE_MULTIPLIER},
            "coef_a": e4.MECH_SCALE_MULTIPLIER * ratio,
            "gradient_scale_path": str(scale), "region_targets_path": str(crop),
        }

    files, rows = {}, []
    for job in matrix():
        cfg = {**templates[job.dataset], "method": job.arm, "seed": job.seed, "run_name": job.run_name}
        if job.arm == "region_uniform_donor":
            cfg["control_targets_path"] = str(target_file(targets_dir, job.dataset, "crop_donor"))
        name = job.run_name + ".json"
        files[name] = train.validate_config(cfg)
        rows.append({"run_name": job.run_name, "config": name, "dataset": job.dataset,
                     "arm": job.arm, "seed": job.seed, "fixed_tau": job.fixed_tau})
    files["manifest.json"] = {
        "schema": "ravd_w2_tau_swap_v1", "student_backbone": STUDENT_BACKBONE,
        "input_resolution": RESOLUTION, "epochs": MODERN_EPOCHS, "jobs": rows,
    }
    files["queue.json"] = {"schema": "ravd_job_queue_v1", "queue_name": "w2_tau_swap", "jobs": rows}
    selection._publish(output, files)
    return output / "manifest.json"


def prepare_all(paths: dict, targets_dir: Path, cal_dir: Path, output: Path, *, runs_dir: str | Path,
                device: str = "cuda:0", workers: int = 4) -> Path:
    for directory in (targets_dir, cal_dir, output, runs_dir):
        _assert_safe_dir(directory)
    run_targets(paths, targets_dir)
    run_calibrations(paths, targets_dir, cal_dir, device=device, workers=workers)
    return generate(paths, targets_dir, cal_dir, output, runs_dir=runs_dir)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    targets = sub.add_parser("targets", help="write the four swapped-temperature target tables")
    calibrate = sub.add_parser("calibrate", help="calibrate region_uniform at the swapped temperature")
    gen = sub.add_parser("generate", help="publish the training configs, manifest and GPU pool queue")
    all_steps = sub.add_parser("prepare-all", help="prepare targets, calibrations and queue")
    for cmd in (targets, calibrate, gen, all_steps):
        src = cmd.add_mutually_exclusive_group(required=True)
        src.add_argument("--spec", type=Path, help="per-dataset source paths, relative to this JSON file or absolute")
        src.add_argument("--chern-defaults", action="store_true", help="use the E4 chern input paths")
        cmd.add_argument("--targets-dir", type=Path, required=True)
    for cmd in (calibrate, gen, all_steps):
        cmd.add_argument("--cal-dir", type=Path, required=True)
    for cmd in (calibrate, all_steps):
        cmd.add_argument("--device", default="cuda:0")
        cmd.add_argument("--workers", type=int, default=4)
    for cmd in (gen, all_steps):
        cmd.add_argument("--out", type=Path, required=True, help="config and queue directory")
        cmd.add_argument("--runs-dir", type=Path, required=True, help="training output directory")
    args = parser.parse_args(argv)
    paths = load_dataset_paths(spec_path=args.spec, chern_defaults=args.chern_defaults)
    if args.command == "targets":
        outputs = run_targets(paths, args.targets_dir)
    elif args.command == "calibrate":
        outputs = run_calibrations(paths, args.targets_dir, args.cal_dir, device=args.device, workers=args.workers)
    else:
        if args.command == "prepare-all":
            manifest = prepare_all(paths, args.targets_dir, args.cal_dir, args.out, runs_dir=args.runs_dir,
                                   device=args.device, workers=args.workers)
        else:
            manifest = generate(paths, args.targets_dir, args.cal_dir, args.out, runs_dir=args.runs_dir)
        outputs = [manifest, manifest.with_name("queue.json")]
    print(*outputs, sep="\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
