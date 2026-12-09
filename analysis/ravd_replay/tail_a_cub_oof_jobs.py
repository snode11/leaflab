"""Prepare CUB out-of-fold regional targets, their gradient calibration and the Tail A GPU pool queue."""
from __future__ import annotations

import argparse
import json
import os
from itertools import product
from pathlib import Path

import numpy as np

from experiments.ravd import selection, single_targets, single_training, train
from experiments.ravd.data.dataset import file_sha256
from experiments.ravd.losses import TEMPERATURE
from . import FORBIDDEN_RUN_DIRS, SEEDS, STUDENT
from .bn_diagnostic import read
from .e4_mech_jobs import CHERN_DEFAULTS, MECH_KD_WEIGHT, MECH_SCALE_MULTIPLIER, calibration_base_config
from .jobs_c import _check_positive_calibration

DATASET = "cub"
ARMS = ("region_uniform", "region_uniform_vfixed", "region_uniform_donor")
QUEUE_NAME = "tail_a_cub_oof"
SOURCE_PATHS = ("manifest_path", "teacher_global_cache", "teacher_view_cache", "formal_head_path",
                "image_root", "pretrained_state_path")


def _assert_safe_dir(path: str | Path) -> Path:
    path = Path(path)
    resolved = path.resolve()
    if FORBIDDEN_RUN_DIRS.intersection(path.parts + resolved.parts):
        raise ValueError(f"refusing to write Tail A outputs into a frozen directory: {path}")
    return resolved


def load_dataset_paths(*, spec_path: Path | None = None, chern_defaults: bool = False) -> dict[str, str]:
    if (spec_path is not None) == chern_defaults:
        raise ValueError("specify exactly one of spec_path or chern_defaults")
    if chern_defaults:
        return {key: CHERN_DEFAULTS[DATASET][key] for key in SOURCE_PATHS}
    spec = read(spec_path)
    source = spec.get(DATASET, spec) if isinstance(spec, dict) else spec
    if not isinstance(source, dict):
        raise ValueError("expected a CUB path dictionary")
    paths = {}
    for key in SOURCE_PATHS:
        if not isinstance(source.get(key), str) or not source[key].strip():
            raise ValueError(f"missing CUB input path: {key}")
        paths[key] = str((spec_path.parent / source[key]).resolve())
    return paths


def target_file(directory: Path, kind: str) -> Path:
    return directory / f"{DATASET}_{kind}_oof.npz"


def calibration_file(directory: Path) -> Path:
    return directory / f"{DATASET}_region_uniform_oof_s17.json"


def _target_provenance(paths: dict) -> dict:
    manifest = Path(paths["manifest_path"])
    if read(manifest).get("dataset") != DATASET:
        raise ValueError(f"expected a CUB manifest: {manifest}")
    report = Path(paths["formal_head_path"]).with_name("teacher_report.json")
    return {"logit_source": "oof", "T": TEMPERATURE, "manifest_sha256": file_sha256(manifest),
            "teacher_report_sha256": file_sha256(report)}


def _check_target(path: Path, kind: str, provenance: dict) -> None:
    with np.load(path, allow_pickle=False) as table:
        meta = json.loads(str(table["metadata"]))
    for key, expected in {"kind": kind, **provenance}.items():
        if meta.get(key) != expected:
            raise ValueError(f"{path}: target metadata mismatch for {key}")
    if "fixed_tau" in meta or meta.get("temperature_selection", {}).get("selected") not in ("global", "local_lofo"):
        raise ValueError(f"{path}: expected a fitted OOF temperature")


def run_targets(paths: dict, targets_dir: Path) -> list[Path]:
    targets_dir = _assert_safe_dir(targets_dir)
    provenance = _target_provenance(paths)
    manifest, teacher = Path(paths["manifest_path"]), Path(paths["formal_head_path"]).parent
    tables, missing = [], []
    with selection._output_lock(targets_dir):
        for kind, writer in (("crop", single_targets.crop_targets), ("crop_donor", single_targets.crop_donor_targets)):
            path = target_file(targets_dir, kind)
            if path.exists():
                _check_target(path, kind, provenance)
            else:
                missing.append((kind, path, writer))
            tables.append(path)
        for kind, path, writer in missing:
            writer(manifest, teacher, path, logit_source="oof")
            _check_target(path, kind, provenance)
    return tables


def _calibration_ratio(path: Path, crop: Path, base: dict) -> float:
    report = read(path)
    ratio = _check_positive_calibration(report, expected_method="region_uniform",
                                        batch_size=base["batch_size"], label=str(path))
    expected = {"kd_weight": base["method_params"]["kd_weight"], "target_sha256": file_sha256(crop),
                "scale_inputs": single_training._scale_inputs(base)}
    for key, value in expected.items():
        if report.get(key) != value:
            raise ValueError(f"{path}: calibration mismatch for {key}")
    return ratio


def run_calibration(paths: dict, targets_dir: Path, cal_dir: Path, *, device: str, workers: int) -> Path:
    cal_dir = _assert_safe_dir(cal_dir)
    crop = target_file(targets_dir.resolve(), "crop")
    _check_target(crop, "crop", _target_provenance(paths))
    base = calibration_base_config(DATASET, paths, output_dir=str(cal_dir))
    scale = calibration_file(cal_dir)
    with selection._output_lock(cal_dir):
        if not scale.exists():
            if device.startswith("cuda"):
                os.environ.setdefault("CUBLAS_WORKSPACE_CONFIG", ":4096:8")
            single_training.calibrate(base, "region_uniform", crop, scale, device, workers)
        _calibration_ratio(scale, crop, base)
    return scale


def generate(paths: dict, targets_dir: Path, cal_dir: Path, output: Path, *, runs_dir: Path) -> Path:
    output, runs_dir = _assert_safe_dir(output), _assert_safe_dir(runs_dir)
    targets_dir = targets_dir.resolve()
    crop, donor = target_file(targets_dir, "crop"), target_file(targets_dir, "crop_donor")
    provenance = _target_provenance(paths)
    _check_target(crop, "crop", provenance)
    _check_target(donor, "crop_donor", provenance)
    base = calibration_base_config(DATASET, paths, output_dir=str(runs_dir))
    scale = calibration_file(cal_dir.resolve())
    ratio = _calibration_ratio(scale, crop, base)
    files, jobs = {}, []
    for arm, seed in product(ARMS, SEEDS):
        run_name = f"{QUEUE_NAME}_dinov2_{STUDENT}_{arm}_s{seed}"
        cfg = {**base, "run_name": run_name, "seed": seed, "method": arm,
               "val_bn_recal": True, "selection_source": "recal",
               "method_params": {"kd_weight": MECH_KD_WEIGHT, "scale_multiplier": MECH_SCALE_MULTIPLIER},
               "coef_a": MECH_SCALE_MULTIPLIER * ratio, "gradient_scale_path": str(scale),
               "region_targets_path": str(crop)}
        if arm == "region_uniform_donor":
            cfg["control_targets_path"] = str(donor)
        name = run_name + ".json"
        files[name] = train.validate_config(cfg)
        jobs.append({"run_name": run_name, "config": name, "dataset": DATASET,
                     "arm": arm, "seed": seed, "logit_source": "oof"})
    files["manifest.json"] = {"schema": "ravd_tail_a_cub_oof_v1", "student_backbone": base["student_backbone"],
                              "input_resolution": base["input_resolution"], "epochs": base["epochs"], "jobs": jobs}
    files["queue.json"] = {"schema": "ravd_job_queue_v1", "queue_name": QUEUE_NAME, "jobs": jobs}
    selection._publish(output, files)
    return output / "manifest.json"


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    targets = sub.add_parser("targets", help="write the OOF crop and donor tables")
    cal = sub.add_parser("calibrate", help="calibrate region_uniform on the OOF crop table")
    gen = sub.add_parser("generate", help="publish the training configs, manifest and GPU pool queue")
    prepare = sub.add_parser("prepare-all", help="prepare the targets, calibration and queue")
    for cmd in (targets, cal, gen, prepare):
        src = cmd.add_mutually_exclusive_group(required=True)
        src.add_argument("--spec", type=Path, help="CUB source paths, absolute or relative to this JSON file")
        src.add_argument("--chern-defaults", action="store_true", help="use the E4 CUB source paths on chern")
        cmd.add_argument("--targets-dir", type=Path, required=True)
    for cmd in (cal, gen, prepare):
        cmd.add_argument("--cal-dir", type=Path, required=True)
    for cmd in (cal, prepare):
        cmd.add_argument("--device", default="cuda:0")
        cmd.add_argument("--workers", type=int, default=4)
    for cmd in (gen, prepare):
        cmd.add_argument("--out", type=Path, required=True, help="config and queue directory")
        cmd.add_argument("--runs-dir", type=Path, required=True, help="training output directory")
    args = parser.parse_args(argv)
    paths = load_dataset_paths(spec_path=args.spec, chern_defaults=args.chern_defaults)
    if args.command == "prepare-all":
        for directory in (args.targets_dir, args.cal_dir, args.out, args.runs_dir):
            _assert_safe_dir(directory)
    if args.command in ("targets", "prepare-all"):
        print(*run_targets(paths, args.targets_dir), sep="\n")
    if args.command in ("calibrate", "prepare-all"):
        print(run_calibration(paths, args.targets_dir, args.cal_dir, device=args.device, workers=args.workers))
    if args.command in ("generate", "prepare-all"):
        manifest = generate(paths, args.targets_dir, args.cal_dir, args.out, runs_dir=args.runs_dir)
        print(manifest, manifest.with_name("queue.json"), sep="\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
