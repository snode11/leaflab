"""Prepare DINOv2 targets and run the Stanford Cars development-only mechanism and BN comparisons."""
from __future__ import annotations

import argparse
from collections import Counter
import json
import os
from pathlib import Path
import shlex
from tempfile import TemporaryDirectory

import numpy as np
import torch

from experiments.ravd import selection, single_region, single_targets, single_training, teacher, teacher_pipeline, train, views
from experiments.ravd.data.dataset import _read_manifest, file_sha256
from experiments.ravd.data.splits import EXPECTED
from experiments.ravd.evaluate import write_json
from . import SEEDS, STUDENT, STUDENT_BACKBONE
from . import e4_mech_jobs as e4
from .bn_diagnostic import read
from .bnfix_checks import check_history
from .jobs_c import _assert_safe_output_dir, _make_queue
from .w3_reg_baselines_jobs import DEFAULT_SMOOTHING
from .w8_swint_jobs import CALIBRATED, _calibrations

DATASET = "cars"
TEACHER = "dinov2_vitb14"
SINGLE = ("G_modern", "G_modern_ls", "region_uniform", single_region.REGION_UNIFORM_VFIXED,
          single_region.REGION_UNIFORM_DONOR, single_region.REGION_UNIFORM_CLASS_MEAN)
REPLAY = ("crop_replay_recal", "crop_replay_bn")
ARMS = (*SINGLE, *REPLAY)
SOURCE_KEYS = ("image_root", "manifest_path", "teacher_dir", "teacher_weights_path", "hub_dir",
               "pretrained_state_path", "targets_dir")
TARGETS = {"crop": single_targets.crop_targets, "crop_donor": single_targets.crop_donor_targets,
           "crop_class_mean": single_targets.crop_class_mean_targets}


def load_dataset_paths(spec_path):
    row = read(spec_path)[DATASET]
    paths = {}
    for key in SOURCE_KEYS:
        if not isinstance(row.get(key), str) or not row[key].strip():
            raise ValueError(f"missing Cars path {key}")
        paths[key] = str((spec_path.resolve().parent / row[key]).resolve())
    directory = Path(paths["teacher_dir"])
    paths.update(teacher_global_cache=str(directory / "train_global.npz"),
                 teacher_view_cache=str(directory / "train_views.npz"), formal_head_path=str(directory / "formal_head.npz"),
                 region_targets_path=str(Path(paths["targets_dir"]) / "crop.npz"))
    return paths


def _base(paths, runs_dir):
    base = e4._modern_base_fields(DATASET, paths, seed=17, run_name="w8_cars_dinov2_mnv3l_G_modern_s17",
                                  output_dir=str(runs_dir))
    return train.validate_config({**base, "method": "A", "method_params": {"kd_weight": e4.MECH_KD_WEIGHT},
                                  "coef_a": 0, "development_only": True})


def _manifest(paths):
    manifest = _read_manifest({**paths, "dataset": DATASET, "development_only": True})
    expected = EXPECTED[DATASET]
    rows = manifest["records"]
    n = expected["num_classes"]
    val = Counter(r["label"] for r in rows if r["split"] == "val")
    if (len(manifest["class_names"]) != n or val != {k: expected["val_per_class"] for k in range(n)}
            or len(rows) != expected["official_train"] or len({r["image_id"] for r in rows}) != len(rows)
            or {r["fold"] for r in rows if r["split"] == "train"} != set(range(5))):
        raise ValueError("Cars manifest differs from the registered development split")
    return manifest


def _teacher_inputs(paths, manifest):
    directory = Path(paths["teacher_dir"])
    report = read(directory / "teacher_report.json")
    digest = file_sha256(paths["manifest_path"])
    encoder = file_sha256(paths["teacher_weights_path"])
    if report["split_manifest_sha256"] != digest or report["encoder_sha256"] != encoder:
        raise ValueError("Cars teacher report differs from the development manifest or DINOv2 weights")
    for name in teacher_pipeline._ARCHIVES:
        single_targets._checked_file(directory, name, report)
    for split in ("train", "val"):
        rows = [r for r in manifest["records"] if r["split"] == split]
        expected = {"dataset": DATASET, "split": split, "split_manifest_sha256": digest,
                    "encoder_sha256": encoder, "preprocessing_id": views.PREPROCESSING_ID,
                    "image_ids": [r["image_id"] for r in rows], "labels": [r["label"] for r in rows]}
        for kind in ("global", "views"):
            cache = f"{split}_{kind}"
            single_targets._checked_file(directory, cache + ".npz", report)
            meta = read(single_targets._checked_file(directory, cache + ".json", report))["meta"]
            if any(meta.get(k) != v for k, v in expected.items()):
                raise ValueError(f"{cache} differs from the DINOv2 Cars development inputs")


def _check_targets(paths, manifest, files):
    rows = [r for r in manifest["records"] if r["split"] == "train"]
    ids, labels, folds = ([r[k] for r in rows] for k in ("image_id", "label", "fold"))
    shape = (len(rows), single_targets.N_LOCAL, len(manifest["class_names"]))
    provenance = {"manifest_sha256": file_sha256(paths["manifest_path"]), "T": single_targets.TEMPERATURE,
                  "teacher_report_sha256": file_sha256(Path(paths["teacher_dir"]) / "teacher_report.json")}

    def metadata(table, kind):
        meta = json.loads(str(table["metadata"]))
        if (meta.get("kind") != kind or any(meta.get(k) != v for k, v in provenance.items())
                or meta.get("logit_source", "formal") != "formal" or "fixed_tau" in meta
                or table["image_ids"].tolist() != ids or table["labels"].tolist() != labels):
            raise ValueError(f"{kind} differs from the formal Cars development targets")
        return meta

    with np.load(files["crop"], allow_pickle=False) as crop:
        selection_rule = metadata(crop, "crop")["temperature_selection"]
        nll = selection_rule["nll"]
        rule = min(("global", "local_lofo"), key=nll.__getitem__)
        if not np.isfinite([nll["global"], nll["local_lofo"]]).all() or selection_rule["selected"] != rule:
            raise ValueError("Cars requires minimum pooled OOF local NLL")
        per_fold = np.asarray(selection_rule["global_by_fold" if rule == "global" else "local_by_fold"])
        if per_fold.shape != (5,) or not np.all(np.isfinite(per_fold) & (per_fold > 0)):
            raise ValueError("expected five positive finite Cars temperatures")
        tau = per_fold[folds]
        if not np.array_equal(tau, crop["tau"]):
            raise ValueError("crop temperatures differ from the selected OOF rule")
        reference = single_training._check_probs(crop["region_targets"], shape)

    for kind in ("crop_donor", "crop_class_mean"):
        with np.load(files[kind], allow_pickle=False) as table:
            meta = metadata(table, kind)
            if meta["temperature_selection"] != selection_rule:
                raise ValueError("Cars target temperature rules differ")
            if kind == "crop_donor":
                single_training.checked_crop_donor(table, meta, reference, ids, labels, folds, shape)
                expected_tau = tau[table["donor_rows"]]
            else:
                single_training.checked_crop_class_mean(table, meta, reference.numpy(), labels, folds, shape)
                expected_tau = tau
            if not np.array_equal(table["tau"], expected_tau):
                raise ValueError(f"{kind} temperatures differ from the selected OOF rule")


def prepare_targets(paths, *, device, workers, batch_size):
    manifest = _manifest(paths)
    directory, output = Path(paths["teacher_dir"]), Path(paths["targets_dir"])
    for path in (directory, output):
        _assert_safe_output_dir(path)
    if not (directory / "teacher_report.json").exists():
        spec = teacher.TEACHERS[TEACHER]
        encoder = spec.load(Path(paths["hub_dir"]), Path(paths["teacher_weights_path"])).requires_grad_(False).eval()
        teacher_pipeline.run_pipeline(paths["manifest_path"], paths["image_root"], directory, encoder=encoder,
                                      encoder_sha256=file_sha256(paths["teacher_weights_path"]), teacher_size=spec.size,
                                      device=device, batch_size=batch_size, num_workers=workers)
    _teacher_inputs(paths, manifest)
    files = {kind: output / f"{kind}.npz" for kind in TARGETS}
    with selection._output_lock(output), TemporaryDirectory(dir=output) as tmp:
        staged = dict(files)
        for kind, path in files.items():
            if not path.exists():
                staged[kind] = Path(tmp) / path.name
                TARGETS[kind](Path(paths["manifest_path"]), directory, staged[kind])
        _check_targets(paths, manifest, staged)
        for kind, path in files.items():
            if staged[kind] != path:
                path.hardlink_to(staged[kind])
    return files


def calibration_file(cal_dir, dataset, method):
    return cal_dir / f"{dataset}_{STUDENT}_{method}_s17.json"


def _scales(base, paths, cal_dir, methods, *, device=None, workers=4):
    manifest = _manifest(paths)
    _teacher_inputs(paths, manifest)
    _check_targets(paths, manifest, {kind: Path(paths["targets_dir"]) / f"{kind}.npz" for kind in TARGETS})
    return _calibrations(base, paths, cal_dir, methods, single_training._scale_inputs(base), device=device,
                         workers=workers, scale_file=calibration_file)


def _config(arm, seed, base, paths, cal_dir, ratios):
    cfg = {**base, "seed": seed, "run_name": f"w8_cars_dinov2_{STUDENT}_{arm}_s{seed}",
           "val_bn_recal": True, "selection_source": "raw" if arm == "crop_replay_bn" else "recal"}
    if arm == "G_modern_ls":
        cfg["method_params"] = {**base["method_params"], "label_smoothing": DEFAULT_SMOOTHING}
    elif arm != "G_modern":
        source = "crop_replay" if arm in REPLAY else "region_uniform"
        cfg.update(method="crop_replay" if arm in REPLAY else arm,
                   method_params={"kd_weight": e4.MECH_KD_WEIGHT, "scale_multiplier": e4.MECH_SCALE_MULTIPLIER},
                   coef_a=e4.MECH_SCALE_MULTIPLIER * ratios[source], region_targets_path=paths["region_targets_path"],
                   gradient_scale_path=str(calibration_file(cal_dir, DATASET, source)))
        if arm in REPLAY:
            cfg["crop_bn_mode"] = "batch_stats" if arm == "crop_replay_bn" else "frozen"
        controls = {single_region.REGION_UNIFORM_DONOR: "crop_donor", single_region.REGION_UNIFORM_CLASS_MEAN: "crop_class_mean"}
        if arm in controls:
            cfg["control_targets_path"] = str(Path(paths["targets_dir"]) / f"{controls[arm]}.npz")
    return train.validate_config(cfg)


def generate(paths, cal_dir, output, *, runs_dir):
    for path in (output, runs_dir):
        _assert_safe_output_dir(path.resolve())
    base = _base(paths, runs_dir.resolve())
    ratios = _scales(base, paths, cal_dir.resolve(), CALIBRATED)
    files, jobs = {}, []
    queues = {"single": [], "replay": []}
    for arm in ARMS:
        for seed in SEEDS:
            cfg = _config(arm, seed, base, paths, cal_dir.resolve(), ratios)
            name = cfg["run_name"] + ".json"
            files[name] = cfg
            jobs.append({"run_name": cfg["run_name"], "dataset": DATASET, "seed": seed, "arm": arm,
                         "method": cfg["method"], "config": name})
            queues["replay" if arm in REPLAY else "single"].append(cfg)
    files["manifest.json"] = {"schema": "ravd_w8_cars_v1", "dataset": DATASET, "teacher": TEACHER,
                              "student_backbone": STUDENT_BACKBONE, "development_only": True, "jobs": jobs}
    for name, group in queues.items():
        files[f"{name}.queue.json"] = _make_queue(f"w8_cars_{name}", group, per_gpu=1)
    selection._publish(output, files)
    return output / "manifest.json"


def smoke(paths, cal_dir, output, *, device, workers):
    _assert_safe_output_dir(output.resolve())
    output.mkdir(parents=True, exist_ok=True)
    report = {"dataset": DATASET, "device": device, "seed": SEEDS[0], "passed": False, "arms": {}}
    try:
        with TemporaryDirectory(dir=output) as tmp:
            base = _base(paths, tmp)
            ratios = _scales(base, paths, cal_dir, ("crop_replay",), device=device, workers=workers)
            for arm in ("G_modern", "crop_replay_bn"):
                cfg = _config(arm, SEEDS[0], base, paths, cal_dir, ratios)
                record = train.run_training(cfg, stop_after=1, device=device, num_workers=workers)
                epoch, = read(Path(tmp) / "smoke_1" / cfg["run_name"] / "history.json")
                check_history([epoch], 1)
                if (record["status"] != "smoke_completed" or not epoch["steps"]
                        or epoch["val_metrics_raw"].keys() != epoch["val_metrics"].keys()):
                    raise ValueError(f"incomplete Cars {arm} smoke")
                report["arms"][arm] = {"run_name": cfg["run_name"], "selection_source": cfg["selection_source"],
                                       "epoch": epoch, "total_seconds": record["total_seconds"],
                                       "peak_memory_bytes": record["peak_memory_bytes"]}
        report["passed"] = True
    except Exception as exc:
        report["error"] = f"{type(exc).__name__}: {exc}"
        raise
    finally:
        write_json(output / f"smoke_cars_s{SEEDS[0]}.json", report)
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    targets = sub.add_parser("prepare-targets", help="build or verify the DINOv2 teacher and three regional tables")
    commands = sub.add_parser("calibration-commands", help="print two independent seed-17 calibration commands")
    cal = sub.add_parser("calibrate", help="measure or verify gradient norms from eight training batches")
    test = sub.add_parser("smoke", help="run G_modern and batch-stat crop replay for one epoch")
    gen = sub.add_parser("generate", help="publish 40 development jobs and two queues")
    for cmd in (targets, commands, cal, test, gen):
        cmd.add_argument("--spec", type=Path, required=True, help="JSON with cars paths: " + ", ".join(SOURCE_KEYS))
    for cmd in (commands, cal, test, gen):
        cmd.add_argument("--cal-dir", type=Path, required=True)
    for cmd in (targets, commands, cal, test):
        cmd.add_argument("--device", default="cuda:0")
        cmd.add_argument("--workers", type=int, default=4)
    targets.add_argument("--batch-size", type=int, default=16)
    cal.add_argument("--method", choices=CALIBRATED)
    for cmd in (test, gen):
        cmd.add_argument("--out", type=Path, required=True)
    gen.add_argument("--runs-dir", type=Path, required=True)
    args = parser.parse_args(argv)
    if args.command == "calibration-commands":
        for method in CALIBRATED:
            print(shlex.join(["python", "-m", "analysis.ravd_replay.w8_cars_jobs", "calibrate", "--spec",
                              str(args.spec.resolve()), "--cal-dir", str(args.cal_dir.resolve()), "--method", method,
                              "--device", args.device, "--workers", str(args.workers)]))
        return 0
    paths = load_dataset_paths(args.spec)
    if args.command == "generate":
        print(generate(paths, args.cal_dir, args.out, runs_dir=args.runs_dir))
    else:
        if torch.device(args.device).type == "cuda":
            os.environ.setdefault("CUBLAS_WORKSPACE_CONFIG", ":4096:8")
        if args.command == "prepare-targets":
            print(*prepare_targets(paths, device=args.device, workers=args.workers, batch_size=args.batch_size).values(), sep="\n")
        elif args.command == "calibrate":
            methods = (args.method,) if args.method else CALIBRATED
            cal_dir = args.cal_dir.resolve()
            _scales(_base(paths, cal_dir), paths, cal_dir, methods, device=args.device, workers=args.workers)
            print(*(calibration_file(cal_dir, DATASET, m) for m in methods), sep="\n")
        else:
            smoke(paths, args.cal_dir.resolve(), args.out, device=args.device, workers=args.workers)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
