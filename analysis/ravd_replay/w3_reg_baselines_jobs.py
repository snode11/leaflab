"""Prepare the MNv3-L modern_ft label-smoothing and cross-fold class-mean baselines."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

from experiments.ravd import (
    jobs as training_jobs, objectives, selection, single_region, single_targets, single_training, train,
)
from experiments.ravd.data.dataset import file_sha256
from . import DATASETS, FORBIDDEN_RUN_DIRS, RESOLUTION, SEEDS, STUDENT, STUDENT_BACKBONE
from . import e4_mech_jobs as e4
from .bn_diagnostic import read
from .jobs_c import MODERN_EPOCHS, _check_positive_calibration, _make_queue


ARMS = ("G_modern_ls", single_region.REGION_UNIFORM_CLASS_MEAN)
DEFAULT_SMOOTHING = 0.1
SOURCE_KEYS = ("manifest_path", "teacher_global_cache", "teacher_view_cache", "formal_head_path",
               "image_root", "pretrained_state_path", "region_targets_path", "region_uniform_scale_path")
CLASS_MEAN_PATH = "class_mean_region_targets_path"
CHERN_TARGETS = Path("/home/ET/chenhan/fyp-ravd/run/single-image-w3-reg-baselines/targets")
CHERN_DEFAULTS = {
    ds: {**{key: e4.CHERN_DEFAULTS[ds][key] for key in SOURCE_KEYS},
         CLASS_MEAN_PATH: str(CHERN_TARGETS / f"{ds}_crop_class_mean.npz")}
    for ds in DATASETS
}


def _assert_safe_dir(path: str | Path) -> None:
    path = Path(path)
    if FORBIDDEN_RUN_DIRS.intersection(path.parts + path.resolve().parts):
        raise ValueError(f"refusing to write W3 outputs into a frozen directory: {path}")


def load_dataset_paths(*, spec_path: Path | None = None, chern_defaults: bool = False,
                       targets_dir: Path | None = None, ru_cal_dir: Path | None = None) -> dict:
    if (spec_path is not None) == chern_defaults:
        raise ValueError("specify exactly one of spec_path or chern_defaults")
    source = read(spec_path) if spec_path is not None else CHERN_DEFAULTS
    base = spec_path.resolve().parent if spec_path is not None else Path.cwd()
    paths = {}
    for ds in DATASETS:
        row = dict(source.get(ds, {}))
        if targets_dir is not None:
            row[CLASS_MEAN_PATH] = str(targets_dir.absolute() / f"{ds}_crop_class_mean.npz")
        if ru_cal_dir is not None:
            row["region_uniform_scale_path"] = str(ru_cal_dir.absolute() / f"{ds}_e4_region_uniform.json")
        paths[ds] = {}
        for key in (*SOURCE_KEYS, CLASS_MEAN_PATH):
            value = row.get(key)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{ds} requires a path for {key}")
            paths[ds][key] = str(base / value)
    return paths


def _check_targets(paths: dict) -> None:
    manifest = Path(paths["manifest_path"])
    teacher_dir = Path(paths["formal_head_path"]).parent
    rows, _ = single_targets._training_rows(manifest, teacher_dir)
    labels = [row["label"] for row in rows]
    ids = [row["image_id"] for row in rows]
    folds = [row["fold"] for row in rows]
    provenance = {"T": single_targets.TEMPERATURE, "manifest_sha256": file_sha256(manifest),
                  "teacher_report_sha256": file_sha256(teacher_dir / "teacher_report.json")}
    with (np.load(paths["region_targets_path"], allow_pickle=False) as crop,
          np.load(paths[CLASS_MEAN_PATH], allow_pickle=False) as control):
        crop_meta = json.loads(str(crop["metadata"]))
        control_meta = json.loads(str(control["metadata"]))
        for table, meta, kind in ((crop, crop_meta, "crop"), (control, control_meta, "crop_class_mean")):
            if (meta.get("kind") != kind or any(meta.get(k) != v for k, v in provenance.items())
                    or table["image_ids"].tolist() != ids or table["labels"].tolist() != labels
                    or meta.get("logit_source", "formal") != "formal" or "fixed_tau" in meta):
                raise ValueError(f"{kind} table differs from the formal development crop inputs")
        tau, ref_tau = control["tau"], crop["tau"]
        if (control_meta["temperature_selection"]["selected"] != crop_meta["temperature_selection"]["selected"]
                or tau.shape != (len(rows),) or ref_tau.shape != tau.shape
                or not np.all(np.isfinite(tau) & (tau > 0)) or not np.allclose(tau, ref_tau, rtol=1e-5, atol=1e-6)):
            raise ValueError("class-mean table temperatures differ from the crop temperatures")
        reference = crop["region_targets"]
        single_training.checked_crop_class_mean(control, control_meta, reference, labels, folds, reference.shape)


def run_class_mean_targets(paths: dict) -> list[Path]:
    destinations = [Path(paths[ds][CLASS_MEAN_PATH]) for ds in DATASETS]
    for path in destinations:
        _assert_safe_dir(path)
    for ds, path in zip(DATASETS, destinations):
        row = paths[ds]
        with selection._output_lock(path.parent):
            if not path.exists():
                single_targets.crop_class_mean_targets(
                    Path(row["manifest_path"]), Path(row["formal_head_path"]).parent, path)
            _check_targets(row)
    return destinations


def _calibration_ratio(path, scale_inputs, target_sha256):
    report = read(path)
    ratio = _check_positive_calibration(report, expected_method="region_uniform",
                                        batch_size=scale_inputs["batch_size"], label=str(path))
    inputs = report.get("scale_inputs")
    if (inputs != scale_inputs or any(type(inputs[k]) is not type(v) for k, v in scale_inputs.items())
            or report.get("kd_weight") != e4.MECH_KD_WEIGHT or report.get("target_sha256") != target_sha256):
        raise ValueError(f"{path}: region_uniform calibration differs from the W3 inputs")
    return ratio


def verify_calibrations(paths: dict) -> dict:
    ratios = {}
    for ds in DATASETS:
        row = paths[ds]
        base = e4.calibration_base_config(ds, row, output_dir=".")
        ratios[ds] = _calibration_ratio(row["region_uniform_scale_path"], single_training._scale_inputs(base),
                                        file_sha256(row["region_targets_path"]))
    return {"region_uniform": ratios}


def _publish_configs(paths, ratios, output, *, runs_dir, label_smoothing):
    configs, jobs = [], []
    for ds in DATASETS:
        row = paths[ds]
        for arm in ARMS:
            for seed in SEEDS:
                name = f"w3_reg_baselines_{ds}_dinov2_{STUDENT}_{arm}_s{seed}"
                cfg = e4._modern_base_fields(ds, row, seed=seed, run_name=name, output_dir=str(runs_dir))
                cfg.update(val_bn_recal=True, selection_source="recal")
                if arm == "G_modern_ls":
                    cfg.update(method="A", coef_a=0,
                               method_params={"kd_weight": e4.MECH_KD_WEIGHT, "label_smoothing": label_smoothing})
                else:
                    cfg.update(
                        method=arm, method_params={"kd_weight": e4.MECH_KD_WEIGHT,
                                                   "scale_multiplier": e4.MECH_SCALE_MULTIPLIER},
                        coef_a=e4.MECH_SCALE_MULTIPLIER * ratios["region_uniform"][ds],
                        gradient_scale_path=row["region_uniform_scale_path"],
                        region_targets_path=row["region_targets_path"], control_targets_path=row[CLASS_MEAN_PATH],
                    )
                configs.append(train.validate_config(cfg))
                jobs.append({"run_name": name, "config": name + ".json", "dataset": ds,
                             "arm": arm, "method": cfg["method"], "seed": seed})
    files = {cfg["run_name"] + ".json": cfg for cfg in configs}
    files["manifest.json"] = {"schema": "ravd_w3_reg_baselines_v1", "student_backbone": STUDENT_BACKBONE,
                              "input_resolution": RESOLUTION, "epochs": MODERN_EPOCHS,
                              "label_smoothing": label_smoothing, "jobs": jobs}
    files["queue.json"] = _make_queue("w3_reg_baselines", configs, per_gpu=2)
    selection._publish(output, files, queue="queue.json")
    return output / "manifest.json"


def generate(paths: dict, output: Path, *, runs_dir: str | Path, label_smoothing: float = DEFAULT_SMOOTHING,
             prepare_targets: bool = False) -> Path:
    _assert_safe_dir(output)
    _assert_safe_dir(training_jobs.REPO_ROOT / runs_dir)
    objectives.validate_method("A", {"label_smoothing": label_smoothing})
    ratios = verify_calibrations(paths)
    if prepare_targets:
        run_class_mean_targets(paths)
    else:
        for ds in DATASETS:
            _check_targets(paths[ds])
    return _publish_configs(paths, ratios, output.resolve(), runs_dir=runs_dir, label_smoothing=label_smoothing)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    targets = sub.add_parser("class-mean-targets", help="build the two cross-fold class-mean target tables")
    gen = sub.add_parser("generate", help="verify the prepared inputs and publish the 20-job queue")
    prepare = sub.add_parser("prepare-all", help="prepare the class-mean tables and publish the 20-job queue")
    for cmd in (targets, gen, prepare):
        src = cmd.add_mutually_exclusive_group(required=True)
        src.add_argument("--spec", type=Path, help="JSON paths per dataset (relative to the spec or absolute): "
                         + ", ".join((*SOURCE_KEYS, CLASS_MEAN_PATH)))
        src.add_argument("--chern-defaults", action="store_true", help="use the E4 inputs on chern")
        cmd.add_argument("--targets-dir", "--class-mean-targets-dir", type=Path,
                         help="override the directory for {dataset}_crop_class_mean.npz")
        cmd.add_argument("--ru-cal-dir", type=Path, help="read {dataset}_e4_region_uniform.json from this directory")
    for cmd in (gen, prepare):
        cmd.add_argument("--out", type=Path, required=True, help="config and queue directory")
        cmd.add_argument("--runs-dir", required=True, help="training output directory in each config")
        cmd.add_argument("--label-smoothing", type=float, default=DEFAULT_SMOOTHING)
    args = parser.parse_args(argv)
    paths = load_dataset_paths(spec_path=args.spec, chern_defaults=args.chern_defaults,
                               targets_dir=args.targets_dir, ru_cal_dir=args.ru_cal_dir)
    if args.command == "class-mean-targets":
        print(*run_class_mean_targets(paths), sep="\n")
    else:
        manifest = generate(paths, args.out, runs_dir=args.runs_dir, label_smoothing=args.label_smoothing,
                            prepare_targets=args.command == "prepare-all")
        print(manifest, manifest.with_name("queue.json"), sep="\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
