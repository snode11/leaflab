"""Generate the W4 crop replay configs, manifest and GPU queue from E4 calibrations."""
from __future__ import annotations

import argparse
from pathlib import Path

from experiments.ravd import jobs as training_jobs, selection, single_diag, train
from . import DATASETS, RESOLUTION, SEEDS, STUDENT, STUDENT_BACKBONE
from .bn_diagnostic import read
from .e4_mech_jobs import CHERN_DEFAULTS as E4_DEFAULTS, MECH_KD_WEIGHT, MECH_SCALE_MULTIPLIER, _modern_base_fields
from .jobs_c import MODERN_RECIPE, _assert_safe_output_dir, _check_positive_calibration, _make_queue


DATA_PATH_KEYS = (
    "manifest_path", "teacher_global_cache", "teacher_view_cache", "formal_head_path",
    "image_root", "pretrained_state_path", "region_targets_path",
)
CHERN_DEFAULTS = {
    ds: {
        **{key: paths[key] for key in DATA_PATH_KEYS},
        "crop_replay_scale_path": str(Path(paths["region_uniform_scale_path"]).with_name(f"{ds}_e4_crop_replay.json")),
    }
    for ds, paths in E4_DEFAULTS.items()
}


def load_dataset_paths(*, spec_path: Path | None = None, chern_defaults: bool = False,
                       cal_dir: Path | None = None) -> dict[str, dict[str, str]]:
    """Resolve input paths relative to the spec and a calibration override relative to the working directory."""
    if (spec_path is not None) == chern_defaults:
        raise ValueError("specify exactly one of spec_path or chern_defaults")
    source = CHERN_DEFAULTS if chern_defaults else read(spec_path)
    base = spec_path.resolve().parent if spec_path is not None else Path.cwd()
    paths = {}
    for ds in DATASETS:
        row = dict(source.get(ds, {}))
        if cal_dir is not None:
            row["crop_replay_scale_path"] = str(cal_dir.resolve() / f"{ds}_e4_crop_replay.json")
        paths[ds] = {}
        for key in (*DATA_PATH_KEYS, "crop_replay_scale_path"):
            value = row.get(key)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{ds} requires a nonempty path for {key}")
            paths[ds][key] = str(base / value)
    return paths


def _calibration_ratio(dataset: str, path: str) -> float:
    report = read(path)
    expected = {
        "dataset": dataset, "student_backbone": STUDENT_BACKBONE, "input_resolution": RESOLUTION,
        "trainable_stages": 0, "recipe": MODERN_RECIPE, "batch_size": 12,
    }
    inputs = report.get("scale_inputs", {})
    if not isinstance(inputs, dict) or any(
        type(inputs.get(key)) is not type(value) or inputs[key] != value for key, value in expected.items()
    ):
        raise ValueError(f"{path}: calibration scale_inputs must match {expected}")
    if (report.get("kd_weight") != MECH_KD_WEIGHT or single_diag.replay_variant(report) != "crop_replay"
            or "deploy_crop_size" in report):
        raise ValueError(f"{path}: expected native crop_replay calibration with kd_weight={MECH_KD_WEIGHT}")
    return _check_positive_calibration(report, expected_method="crop_replay", batch_size=12, label=path)


def generate(paths: dict[str, dict[str, str]], output: Path, *, runs_dir: str | Path,
             selection_source: str = "raw") -> Path:
    """Publish the ten validated configs and their queue, returning the manifest path."""
    for directory in (output, training_jobs.REPO_ROOT / runs_dir):
        _assert_safe_output_dir(directory)
        _assert_safe_output_dir(Path(directory).resolve())
    configs = []
    jobs = []
    for ds in DATASETS:
        ds_paths = paths[ds]
        scale_path = ds_paths["crop_replay_scale_path"]
        ratio = _calibration_ratio(ds, scale_path)
        for seed in SEEDS:
            name = f"w4_naive_bn_{ds}_dinov2_{STUDENT}_crop_replay_train_update_s{seed}"
            cfg = _modern_base_fields(ds, ds_paths, seed=seed, run_name=name, output_dir=str(runs_dir))
            cfg.update(
                method="crop_replay", crop_bn_mode="train_update",
                val_bn_recal=True, selection_source=selection_source,
                method_params={"kd_weight": MECH_KD_WEIGHT, "scale_multiplier": MECH_SCALE_MULTIPLIER},
                coef_a=ratio * MECH_SCALE_MULTIPLIER,
                gradient_scale_path=scale_path, region_targets_path=ds_paths["region_targets_path"],
            )
            configs.append(train.validate_config(cfg))
            jobs.append({"dataset": ds, "seed": seed, "arm": cfg["method"], "method": cfg["method"],
                         "run_name": name, "config": name + ".json"})

    files = {cfg["run_name"] + ".json": cfg for cfg in configs}
    files["manifest.json"] = {"schema": "ravd_w4_naive_bn_v1", "selection_source": selection_source, "jobs": jobs}
    files["queue.json"] = _make_queue("w4_naive_bn", configs, per_gpu=1)
    output = output.resolve()
    selection._publish(output, files, queue="queue.json")
    return output / "manifest.json"


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--spec", type=Path, help="JSON mapping each dataset to its paths: "
                        + ", ".join((*DATA_PATH_KEYS, "crop_replay_scale_path")))
    source.add_argument("--chern-defaults", action="store_true", help="use the E4 input paths on chern")
    parser.add_argument("--cal-dir", type=Path, help="read {dataset}_e4_crop_replay.json from this directory")
    parser.add_argument("--out", type=Path, required=True, help="directory for configs, manifest and queue")
    parser.add_argument("--runs-dir", required=True, help="training output directory in each config")
    parser.add_argument("--selection-source", choices=("raw", "recal"), default="raw")
    args = parser.parse_args(argv)
    paths = load_dataset_paths(spec_path=args.spec, chern_defaults=args.chern_defaults, cal_dir=args.cal_dir)
    print(generate(paths, args.out, runs_dir=args.runs_dir, selection_source=args.selection_source))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
