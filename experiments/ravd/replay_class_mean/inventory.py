"""Independent CPU preflight checks for CUB crop-replay class-mean inputs and archives."""
from __future__ import annotations

import json
import math
from pathlib import Path
from statistics import median

import numpy as np

from analysis.ravd_replay import w8_swint_jobs as w8
from .. import single_diag, single_flip, single_targets, single_training, train
from ..cars_calibrated.inventory import (Problems, check_file, input_path, official, oof,
                                         photos, read_record)
from ..data import dataset as ds
from ..gcal_plan import check, read
from ..global_view_development import same
from ..target_audit.development import LOCKS
from . import controls
from .checks import checkpoint, epoch1_summary, history_summary
from .plan import COEF_A, DATASET, NEW_ARMS, SEEDS, STUDENTS, native


def inputs(refs: dict, c: dict) -> dict:
    student = "swint" if c["student_backbone"] == "swin_t" else "mnv3l"
    result = dict(refs["inputs"][student])
    if result.get("gradient_scale_path") is None:
        result["gradient_scale_path"] = ds.file_sha256(c["gradient_scale_path"])
    if "control_targets_path" in c:
        result["control_targets_path"] = refs["targets"]["control_sha256"]
    else:
        result.pop("control_targets_path", None)
    return result


def check_scale_report(refs: dict, student: str, c: dict) -> str:
    path = Path(c["gradient_scale_path"])
    report = read_record(path)
    ratio = w8._check_positive_calibration(report, expected_method="crop_replay",
                                           batch_size=c["batch_size"], label=str(path))
    expected = {k: c[k] for k in ("dataset", "student_backbone", "trainable_stages",
                                  "input_resolution", "batch_size", "recipe")}
    for key in ("pretrained_state_path", "manifest_path", "formal_head_path", "teacher_global_cache"):
        expected[key] = refs["inputs"][student][key]
    check(report.get("scale_inputs") == expected
          and report.get("kd_weight") == 0.25
          and report.get("initial_state_sha256")
          and report.get("target_sha256") == refs["targets"]["region_sha256"]
          and single_diag.replay_variant(report) == "crop_replay"
          and "deploy_crop_size" not in report, f"{path} scale inputs or replay variant")
    g_norms, a_norms = report["global_norms"], report["auxiliary_norms"]
    check(len(g_norms) == len(a_norms) == 8
          and all(math.isfinite(x) and x > 0 for x in g_norms + a_norms)
          and ratio == median(g_norms) / median(a_norms)
          and 0.25 * ratio == COEF_A[student] == c["coef_a"], f"{path} gradient norms or coef_a")
    ids = [r["image_id"] for r in ds._read_manifest(c)["records"] if r["split"] == "train"]
    order = ds.epoch_order(len(ids), 17, 1)[:8 * c["batch_size"]]
    check(report["image_ids"] == [[ids[i] for i in batch] for batch in order.reshape(8, -1)],
          f"{path} calibration batch order")
    digest = ds.file_sha256(path)
    expected_digest = refs["inputs"][student].get("gradient_scale_path")
    check(expected_digest is None or digest == expected_digest, f"{path} digest differs from archive")
    return digest


def check_crop_temperatures(c: dict) -> None:
    manifest = ds._read_manifest(c)
    rows = [r for r in manifest["records"] if r["split"] == "train"]
    ids = [r["image_id"] for r in rows]
    folds = np.asarray([r["fold"] for r in rows])
    with np.load(c["region_targets_path"], allow_pickle=False) as table:
        meta = json.loads(str(table["metadata"]))
        check(table["image_ids"].tolist() == ids and meta.get("T") == 4
              and np.array_equal(np.unique(folds), np.arange(5)), "crop table rows or folds")
        if "tau" in table:
            tau = table["tau"]
            check(tau.shape == (len(ids),) and np.isfinite(tau).all() and (tau > 0).all(),
                  "invalid regional temperatures in crop table")
            selection = meta.get("temperature_selection")
            if isinstance(selection, dict) and "local_by_fold" in selection:
                by_fold = np.asarray(selection["local_by_fold"])
                check(by_fold.shape == (5,) and np.array_equal(tau, by_fold[folds]),
                      "crop table fold temperatures differ from local_by_fold")


def targets(refs: dict, student: str) -> None:
    base = native(refs, student, 101)
    cfgs = {arm: train.validate_config(controls.config(refs, student, arm, 101)) for arm in NEW_ARMS}
    raw = ds.RAVDDataset(base, "train")
    expected_glob = single_diag.calibrated_global(base, raw, "formal_cal")
    check(not same(expected_glob, raw.t_glob), "global calibration has no effect")
    loaded = {}
    for arm, c in cfgs.items():
        single_training.check_calibrations(c)
        data = single_training.SingleImageTrainingData(c)
        wrapped = single_flip.training_data(c, data)
        check(wrapped.seed == base["seed"] and wrapped.image_ids == raw.image_ids
              and same(wrapped.data.t_glob, expected_glob), f"{student} {arm} global calibration")
        loaded[arm] = data
    with np.load(base["region_targets_path"], allow_pickle=False) as crop_table:
        check(np.array_equal(loaded["RepR"].targets.numpy(), crop_table["region_targets"]),
              f"{student} RepR aligned targets")
    with np.load(cfgs["RepM"]["control_targets_path"], allow_pickle=False) as mean_table:
        check(np.array_equal(loaded["RepM"].targets.numpy(), mean_table["region_targets"]),
              f"{student} RepM class-mean targets")
    labels = [r["label"] for _, r in raw.rows]
    folds = [r["fold"] for _, r in raw.rows]
    expected_mean, _ = single_targets.compute_crop_class_mean(loaded["RepR"].targets.numpy(), labels, folds)
    check(np.allclose(loaded["RepM"].targets.numpy(), expected_mean, rtol=1e-5, atol=1e-6),
          f"{student} RepM cross-fold mean recomputation")


def development_inputs(problems: Problems, refs: dict) -> tuple[dict, dict]:
    extra, scales = {}, {}
    checked_shared = False
    for student in STUDENTS:
        c = refs["templates"][student]
        for key, digest in refs["inputs"][student].items():
            if digest is None:
                continue
            path = input_path(c, key)
            problems.inspect(path, check_file, path, digest)
        if not checked_shared:
            checked_shared = True
            ctrl_path = Path(refs["targets"]["control_targets_path"])
            problems.inspect(ctrl_path, check_file, ctrl_path, refs["targets"]["control_sha256"])
            problems.require(Path(c["image_root"]).is_dir(), c["image_root"] + " missing development images")
            manifest = problems.inspect(c["manifest_path"], ds._read_manifest, c)
            if manifest:
                problems.inspect(c["image_root"], photos, problems, c["image_root"], manifest["records"])
            directory = Path(c["formal_head_path"]).parent
            report_path = directory / "teacher_report.json"
            report = problems.inspect(report_path, read_record, report_path)
            artifacts = report.get("artifact_sha256") if report else None
            if not isinstance(artifacts, dict):
                problems.require(False, f"{report_path} missing artifact identities")
                artifacts = {}
            for key in ("formal_head_path", "teacher_global_cache", "teacher_view_cache",
                        "teacher_global_cache_sidecar", "teacher_view_cache_sidecar"):
                path = input_path(c, key)
                problems.require(artifacts.get(path.name) == refs["inputs"][student][key],
                                 f"{path} inconsistent teacher report")
            problems.inspect(directory, oof, c)
            for name in ("teacher_report.json", "oof_heads.npz", "oof_view_logits.npz"):
                path = directory / name
                extra[f"{DATASET}/{name}"] = problems.inspect(path, ds.file_sha256, path)
                if report and name != "teacher_report.json":
                    problems.require(extra[f"{DATASET}/{name}"] == artifacts.get(name),
                                     f"{path} differs from teacher_report.json")
            problems.inspect(c["region_targets_path"], check_crop_temperatures, c)
        scale_digest = problems.inspect(c["gradient_scale_path"], check_scale_report, refs, student, c)
        if scale_digest is not None:
            scales[student] = scale_digest
        problems.inspect(f"{student} native calibration", single_training.check_calibrations, c)
        problems.inspect(f"{student} RepR/RepM targets", targets, refs, student)
    return extra, scales


def archive(problems: Problems, refs: dict, student: str, c: dict, scale_digest: str | None):
    name = c["run_name"]
    ref = refs["runs"][name]
    pairing = refs["pairing"][student][str(c["seed"])]
    path = Path(ref["directory"])
    cfg = problems.inspect(path / "config.json", train.validate_config, path / "config.json")
    if cfg is not None:
        problems.require(train._json_sha256(cfg) == train._json_sha256(c), f"{path}/config.json drift")
    problems.inspect(path / "history.json", check_file, path / "history.json", ref["history_sha256"])
    history = problems.inspect(path / "history.json", read, path / "history.json")
    summary = problems.inspect(path / "history.json", history_summary, history, c) if history is not None else None
    ep1 = None
    if history is not None and c["seed"] == 101:
        ep1 = problems.inspect(f"{path}/history.json epoch 1", epoch1_summary, history, c)
        if "epoch1" in ref and ep1 is not None:
            problems.require(ep1 == ref["epoch1"], f"{path}/history.json epoch 1 differs from local archive")
    problems.inspect(path / "selected.pt", checkpoint, path / "selected.pt", ref["selected_epoch"],
                     ref["checkpoint_sha256"])
    record = problems.inspect(path / "run_record.json", read_record, path / "run_record.json")
    if record is not None:
        expected_inputs = dict(refs["inputs"][student])
        if expected_inputs.get("gradient_scale_path") is None:
            expected_inputs["gradient_scale_path"] = scale_digest
        problems.require(record.get("status") == "completed"
                         and record.get("config_sha256") == ref["config_sha256"]
                         and record.get("input_sha256") == expected_inputs
                         and record.get("gpu_name") == "NVIDIA L40"
                         and record.get("selected_epoch") == ref["selected_epoch"]
                         and record.get("initial_state_sha256") == ref["initial"] == pairing["initial"],
                         f"{path}/run_record.json drift")
        if summary:
            problems.require(summary["epoch"] == ref["selected_epoch"]
                             and summary["order"] == ref["order"] == pairing["order"],
                             f"{path}/history.json selection or Gc pairing")
            out = dict(summary, initial=ref["initial"], record=train._json_sha256(record))
            if ep1 is not None:
                out["epoch1"] = ep1
            return out


def inspect_server(refs: dict, *, gpus=(), replay: bool = False) -> dict:
    problems = Problems()
    for gpu in gpus:
        path = LOCKS / f"gpu{gpu}.lock"
        problems.require(path.is_file(), f"missing shared lock {path}")
    extra, scales = development_inputs(problems, refs)
    archives = {}
    for student in STUDENTS:
        for seed in SEEDS:
            c = native(refs, student, seed)
            archives[c["run_name"]] = problems.inspect(
                c["run_name"], archive, problems, refs, student, c, scales.get(student))
    if replay:
        official(problems, refs)
    problems.finish()
    return dict(archives=archives, teacher=extra, scales=scales)
