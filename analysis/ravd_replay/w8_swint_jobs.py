"""Calibrate, smoke-test and queue Swin-T mechanism comparisons on sealed development data."""
from __future__ import annotations

import argparse
from collections import Counter
import json
import math
import os
from pathlib import Path
import shlex
from statistics import median
from tempfile import TemporaryDirectory
from typing import NamedTuple

import numpy as np
import torch

from experiments.ravd import configs, selection, single_diag, single_region, single_training, students, train, views
from experiments.ravd.data.dataset import _read_manifest, file_sha256
from experiments.ravd.evaluate import write_json
from experiments.ravd.losses import N_LOCAL, TEMPERATURE
from . import DATASETS, SEEDS
from .bn_diagnostic import read
from .bnfix_checks import check_history
from .e4_mech_jobs import CHERN_DEFAULTS as E4_INPUTS, MECH_KD_WEIGHT, MECH_SCALE_MULTIPLIER
from .jobs_c import (_apply_modern_recipe, _assert_safe_output_dir, _check_paired_calibrations,
                     _check_positive_calibration, _make_queue)

BACKBONE = "swin_t"
IMAGENET1K_SHA256 = "704ceda373461b0a224fcdddd75cd2a5e9f8064512ed47adbddef7f343fd147b"
ARMS = ("G_modern", "region_uniform", "region_uniform_vfixed", "region_uniform_donor", "crop_replay")
CALIBRATED = ("region_uniform", "crop_replay")
TRAIN_PATHS = (*configs._TRAIN_PATHS, "pretrained_state_path")
SOURCE_KEYS = (*TRAIN_PATHS, "region_targets_path", "donor_region_targets_path")
CHERN_DEFAULTS = {
    ds: {**{key: paths[key] for key in SOURCE_KEYS},
         "pretrained_state_path": str(Path(paths["pretrained_state_path"]).with_name("swin_t-704ceda3.pth"))}
    for ds, paths in E4_INPUTS.items()
}


class SwinJob(NamedTuple):
    dataset: str
    arm: str
    seed: int

    @property
    def run_name(self) -> str:
        return f"w8_{self.dataset}_dinov2_swint_{self.arm}_s{self.seed}"


def matrix() -> list[SwinJob]:
    return [SwinJob(ds, arm, seed) for ds in DATASETS for arm in ARMS for seed in SEEDS]


def load_dataset_paths(*, spec_path: Path | None = None, chern_defaults: bool = False) -> dict:
    if (spec_path is not None) == chern_defaults:
        raise ValueError("specify exactly one of spec_path or chern_defaults")
    source = CHERN_DEFAULTS if chern_defaults else read(spec_path)
    root = spec_path.resolve().parent if spec_path is not None else Path.cwd()
    paths = {}
    for ds in DATASETS:
        paths[ds] = {}
        for key in SOURCE_KEYS:
            value = source.get(ds, {}).get(key)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"missing input path {ds}/{key}")
            paths[ds][key] = str((root / value).resolve())
    return paths


def _base(dataset, paths, runs_dir):
    return _apply_modern_recipe({
        **{key: paths[key] for key in TRAIN_PATHS}, **configs._SINGLE_VIEW_DEFAULTS[BACKBONE],
        "student_backbone": BACKBONE, "dataset": dataset, "seed": 17,
        "run_name": SwinJob(dataset, "G_modern", 17).run_name, "output_dir": str(runs_dir),
        "method": "A", "method_params": {"kd_weight": MECH_KD_WEIGHT}, "coef_a": 0, "coef_b": 0,
        "weight_table_path": None, "selection_metric": "macro_recall", "selection_source": "raw",
        "val_bn_recal": False, "development_only": True,
    })


def calibration_file(cal_dir: Path, dataset: str, method: str) -> Path:
    return cal_dir / f"{dataset}_swint_{method}_s17.json"


def _check_inputs(base, paths, *, donor=False):
    _read_manifest(base)
    manifest_hash = file_sha256(base["manifest_path"])
    teacher_report = Path(base["formal_head_path"]).with_name("teacher_report.json")
    report = read(teacher_report)
    if report.get("split_manifest_sha256") != manifest_hash:
        raise ValueError("teacher report differs from the sealed development manifest")
    expected = {"split": "train", "dataset": base["dataset"], "split_manifest_sha256": manifest_hash,
                "preprocessing_id": views.PREPROCESSING_ID}
    if "encoder_sha256" in report:
        expected["encoder_sha256"] = report["encoder_sha256"]
    for cache in ("teacher_global_cache", "teacher_view_cache"):
        meta = read(Path(base[cache]).with_suffix(".json"))["meta"]
        if any(meta.get(k) != v for k, v in expected.items()):
            raise ValueError(f"{cache} differs from the DINOv2 development training inputs")
        expected["encoder_sha256"] = meta["encoder_sha256"]
    provenance = {"manifest_sha256": manifest_hash, "teacher_report_sha256": file_sha256(teacher_report),
                  "T": TEMPERATURE}
    tables = [("region_targets_path", "crop")]
    if donor:
        tables.append(("donor_region_targets_path", "crop_donor"))
    for key, kind in tables:
        with np.load(paths[key], allow_pickle=False) as table:
            meta = json.loads(str(table["metadata"]))
        if (meta.get("kind") != kind or any(meta.get(k) != v for k, v in provenance.items())
                or meta.get("logit_source", "formal") != "formal" or "fixed_tau" in meta):
            raise ValueError(f"{paths[key]} differs from the formal development {kind} targets")
    inputs = single_training._scale_inputs(base)
    if inputs["pretrained_state_path"] != IMAGENET1K_SHA256:
        raise ValueError("expected the torchvision Swin_T_Weights.IMAGENET1K_V1 checkpoint (swin_t-704ceda3.pth)")
    return inputs


def _calibrations(base, paths, cal_dir, methods, inputs, *, device=None, workers=4, scale_file=calibration_file):
    """Read verified scales, measuring missing scales on the requested device when supplied."""
    crop = Path(paths["region_targets_path"])
    crop_hash = file_sha256(crop)
    reports, ratios = {}, {}
    for method in methods:
        path = scale_file(cal_dir, base["dataset"], method)
        if device is not None and not path.exists():
            _assert_safe_output_dir(cal_dir.resolve())
            cal_dir.mkdir(parents=True, exist_ok=True)
            with TemporaryDirectory(dir=cal_dir) as tmp:
                measured = Path(tmp) / path.name
                single_training.calibrate(base, method, crop, measured, device, workers)
                selection._publish(cal_dir, {path.name: read(measured)})
        report = read(path)
        ratio = _check_positive_calibration(report, expected_method=method, batch_size=base["batch_size"],
                                            label=str(path))
        saved = report.get("scale_inputs")
        if (saved != inputs or any(type(saved[k]) is not type(v) for k, v in inputs.items())
                or report.get("kd_weight") != MECH_KD_WEIGHT or report.get("target_sha256") != crop_hash
                or not report.get("initial_state_sha256")):
            raise ValueError(f"{path}: calibration does not match the {base['student_backbone']} development inputs")
        for key in ("global_norms", "auxiliary_norms"):
            norms = report[key]
            if len(norms) != 8 or not all(math.isfinite(n) and n > 0 for n in norms):
                raise ValueError(f"{path}: expected eight positive finite {key}")
        if ratio != median(report["global_norms"]) / median(report["auxiliary_norms"]):
            raise ValueError(f"{path}: calibration ratio differs from the measured gradient norms")
        if method == "crop_replay" and (single_diag.replay_variant(report) != method or "deploy_crop_size" in report):
            raise ValueError(f"{path}: expected native crop_replay calibration")
        reports[method], ratios[method] = report, ratio
    if len(reports) == 2:
        _check_paired_calibrations(reports["crop_replay"], reports["region_uniform"], label=base["dataset"])
    return ratios


def _config(job, base, paths, cal_dir, ratios):
    cfg = {**base, "run_name": job.run_name, "seed": job.seed}
    if job.arm != "G_modern":
        source = single_region.MATCHED_METHOD.get(job.arm, job.arm)
        cfg.update(method=job.arm, coef_a=MECH_SCALE_MULTIPLIER * ratios[source],
                   method_params={"kd_weight": MECH_KD_WEIGHT, "scale_multiplier": MECH_SCALE_MULTIPLIER},
                   gradient_scale_path=str(calibration_file(cal_dir, job.dataset, source)),
                   region_targets_path=paths["region_targets_path"])
        if job.arm == "region_uniform_donor":
            cfg["control_targets_path"] = paths["donor_region_targets_path"]
        if job.arm == "crop_replay":
            cfg["crop_bn_mode"] = "frozen"
    return train.validate_config(cfg)


def generate(paths, cal_dir: Path, output: Path, *, runs_dir: Path) -> Path:
    cal_dir, output, runs_dir = cal_dir.resolve(), output.resolve(), Path(runs_dir).resolve()
    for directory in (output, runs_dir):
        _assert_safe_output_dir(directory)
    bases = {ds: _base(ds, paths[ds], runs_dir) for ds in DATASETS}
    ratios = {}
    for ds, base in bases.items():
        inputs = _check_inputs(base, paths[ds], donor=True)
        ratios[ds] = _calibrations(base, paths[ds], cal_dir, CALIBRATED, inputs)
    files, rows = {}, []
    queues = {"single": [], "replay": []}
    for job in matrix():
        cfg = _config(job, bases[job.dataset], paths[job.dataset], cal_dir, ratios[job.dataset])
        name = job.run_name + ".json"
        files[name] = cfg
        rows.append({**job._asdict(), "run_name": job.run_name, "method": cfg["method"], "config": name})
        queues["replay" if job.arm == "crop_replay" else "single"].append(cfg)
    files["manifest.json"] = {"schema": "ravd_w8_swint_v1", "teacher": "dinov2_vitb14",
                              "student_backbone": BACKBONE, "jobs": rows}
    for kind, group in queues.items():
        files[f"{kind}.queue.json"] = _make_queue(f"w8_swint_{kind}", group, per_gpu=1)
    selection._publish(output, files)
    return output / "manifest.json"


def smoke(dataset, paths, cal_dir, output, *, device, workers):
    """Measure one epoch of G_modern and native crop replay with the production schedule and batch size."""
    output, cal_dir = output.resolve(), cal_dir.resolve()
    _assert_safe_output_dir(output)
    output.mkdir(parents=True, exist_ok=True)
    seed = SEEDS[0]
    report = {"passed": False, "dataset": dataset, "seed": seed, "device": device, "arms": {}}
    try:
        with TemporaryDirectory(dir=output) as root:
            base = _base(dataset, paths, root)
            inputs = _check_inputs(base, paths)
            for arm in ("G_modern", "crop_replay"):
                ratios = (_calibrations(base, paths, cal_dir, (arm,), inputs, device=device, workers=workers)
                          if arm == "crop_replay" else {})
                cfg = _config(SwinJob(dataset, arm, seed), base, paths, cal_dir, ratios)
                shapes = Counter()

                def observe(model, args):
                    if model.training:
                        shapes[tuple(args[0].shape)] += 1

                def student_factory(**kwargs):
                    model = students.build_student(**kwargs)
                    if any(isinstance(m, torch.nn.modules.batchnorm._BatchNorm) for m in model.modules()):
                        raise ValueError("Swin-T smoke requires a student without BatchNorm")
                    model.register_forward_pre_hook(observe)
                    return model

                record = train.run_training(cfg, stop_after=1, device=device, num_workers=workers,
                                            student_factory=student_factory)
                history = read(Path(root) / "smoke_1" / cfg["run_name"] / "history.json")
                check_history(history, 1)
                epoch = history[0]
                batch, size = cfg["batch_size"], cfg["input_resolution"]
                expected = {(batch, 1, 3, size, size): epoch["steps"]}
                if arm == "crop_replay":
                    expected[(N_LOCAL * batch, 1, 3, size, size)] = epoch["steps"]
                if record["status"] != "smoke_completed" or not epoch["steps"] or shapes != expected:
                    raise ValueError(f"incomplete {arm} smoke or unexpected training forward shapes: {shapes}")
                report["arms"][arm] = {
                    "run_name": cfg["run_name"], "pretrained_sha256": record["input_sha256"]["pretrained_state_path"],
                    "gpu_name": record["gpu_name"], "total_seconds": record["total_seconds"],
                    "peak_cuda_memory_bytes": record["peak_memory_bytes"] if torch.device(device).type == "cuda" else None,
                    "epoch": epoch, "training_forwards": [{"shape": list(s), "count": n} for s, n in shapes.items()],
                }
        report["passed"] = True
    except Exception as exc:
        report["error"] = f"{type(exc).__name__}: {exc}"
        raise
    finally:
        write_json(output / f"smoke_{dataset}_s{seed}.json", report)
    return report


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    commands = sub.add_parser("calibration-commands", help="print the four independent seed-17 calibration commands")
    cal = sub.add_parser("calibrate", help="measure missing scales on eight full training batches and verify them")
    gen = sub.add_parser("generate", help="publish the 50 training configs, manifest and two GPU queues")
    test = sub.add_parser("smoke", help="run both one-epoch smokes, measuring the dataset's replay scale if missing")
    for cmd in (commands, cal, gen, test):
        source = cmd.add_mutually_exclusive_group(required=True)
        source.add_argument("--spec", type=Path, help="JSON mapping cub and aircraft to paths: " + ", ".join(SOURCE_KEYS))
        source.add_argument("--chern-defaults", action="store_true", help="use E4 teacher inputs and weights/swin_t-704ceda3.pth")
        cmd.add_argument("--cal-dir", type=Path, required=True)
    for cmd in (commands, cal, test):
        cmd.add_argument("--device", default="cuda:0")
        cmd.add_argument("--workers", type=int, default=4)
    cal.add_argument("--dataset", choices=DATASETS)
    cal.add_argument("--method", choices=CALIBRATED)
    test.add_argument("--dataset", choices=DATASETS, default="aircraft")
    test.add_argument("--out", type=Path, required=True, help="directory for the smoke measurements")
    gen.add_argument("--out", type=Path, required=True, help="config and queue directory")
    gen.add_argument("--runs-dir", type=Path, required=True)
    args = parser.parse_args(argv)
    cal_dir = args.cal_dir.resolve()
    if args.command == "calibration-commands":
        source = ["--chern-defaults"] if args.chern_defaults else ["--spec", str(args.spec.resolve())]
        for ds in DATASETS:
            for method in CALIBRATED:
                print(shlex.join(["python", "-m", "analysis.ravd_replay.w8_swint_jobs", "calibrate", *source,
                                  "--cal-dir", str(cal_dir), "--dataset", ds, "--method", method,
                                  "--device", args.device, "--workers", str(args.workers)]))
        return 0
    paths = load_dataset_paths(spec_path=args.spec, chern_defaults=args.chern_defaults)
    if args.command == "generate":
        manifest = generate(paths, cal_dir, args.out, runs_dir=args.runs_dir)
        print(manifest, manifest.with_name("single.queue.json"), manifest.with_name("replay.queue.json"), sep="\n")
    else:
        if torch.device(args.device).type == "cuda":
            os.environ.setdefault("CUBLAS_WORKSPACE_CONFIG", ":4096:8")
        if args.command == "smoke":
            report = smoke(args.dataset, paths[args.dataset], cal_dir, args.out, device=args.device, workers=args.workers)
            print(json.dumps(report, indent=2, allow_nan=False))
        else:
            for ds in (args.dataset,) if args.dataset else DATASETS:
                methods = (args.method,) if args.method else CALIBRATED
                base = _base(ds, paths[ds], cal_dir)
                _calibrations(base, paths[ds], cal_dir, methods, _check_inputs(base, paths[ds]),
                              device=args.device, workers=args.workers)
                print(*(calibration_file(cal_dir, ds, method) for method in methods), sep="\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
