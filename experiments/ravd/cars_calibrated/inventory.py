"""Independent CPU checks for archived development files and official replay inputs."""
from pathlib import Path

import numpy as np

from .. import single_diag, single_flip, single_training, train
from ..data import dataset as ds
from ..gcal_plan import check, read
from ..global_view_development import same
from ..target_audit.development import LOCKS
from . import controls
from .checks import checkpoint, history_summary
from .plan import METHODS, SEEDS, native


class Problems:
    def __init__(self):
        self.errors = []

    def inspect(self, label, function, *args):
        try:
            return function(*args)
        except Exception as exc:
            self.errors.append(f"{label}: {type(exc).__name__}: {exc}")

    def require(self, ok, label):
        if not ok:
            self.errors.append(str(label))

    def finish(self):
        if self.errors:
            raise ValueError("Preflight failed:\n" + "\n".join(dict.fromkeys(self.errors)))


def inputs(refs, c):
    result = dict(refs["inputs"][c["dataset"]])
    for key in ("gradient_scale_path", "region_targets_path", "control_targets_path"):
        if key not in c:
            result.pop(key, None)
    if c["dataset"] == "cars" and c["student_backbone"] == "swin_t":
        result["pretrained_state_path"] = refs["inputs"]["cub"]["pretrained_state_path"]
        if "gradient_scale_path" in c:
            result["gradient_scale_path"] = ds.file_sha256(controls.scale_path())
    return result


def read_record(path):
    value = read(path)
    check(isinstance(value, dict), "expected JSON object")
    return value


def check_file(path, digest):
    check(ds.file_sha256(path) == digest, "file differs from archive")


def photo(root, r):
    path = root / r["path"]
    check(ds.file_sha256(path) == r["file_sha256"], f"{path} differs from manifest")


def photos(problems, root, rows):
    root = Path(root)
    problems.require(root.is_dir(), f"{root} missing image directory")
    for i, r in enumerate(rows):
        problems.inspect(f"{root} row {i}", photo, root, r)


def official(problems, refs):
    for d, spec in refs["official"].items():
        path = spec["manifest"]
        problems.inspect(path, check_file, path, spec["manifest_sha256"])
        problems.require(Path(spec["images"]).is_dir(), spec["images"] + " missing official images")
        manifest = problems.inspect(path, read_record, path)
        if manifest is not None:
            def check_manifest():
                rows = [r for r in manifest["records"] if r["split"] == "test"]
                photos(problems, spec["images"], rows)
                check(manifest["dataset"] == d and len(rows) == spec["n_images"]
                      and len(manifest["class_names"]) == spec["classes"]
                      and train._json_sha256([r["label"] for r in rows]) == spec["labels_sha256"], "official order")
            problems.inspect(path, check_manifest)


def oof(c):
    directory = Path(c["formal_head_path"]).parent
    manifest = ds._read_manifest(c)
    rows = [r for r in manifest["records"] if r["split"] == "train"]
    ids = [r["image_id"] for r in rows]
    folds = np.array([r["fold"] for r in rows])
    report = read(directory / "teacher_report.json")
    n, classes = len(rows), len(manifest["class_names"])
    check(report["split_manifest_sha256"] == ds.file_sha256(c["manifest_path"])
          and (report["N_train"], report["N_val"], report["C"]) == (n, len(manifest["records"]) - n, classes)
          and folds.dtype.kind in "iu" and np.array_equal(np.unique(folds), np.arange(5)), "teacher report or folds")
    with np.load(directory / "oof_heads.npz") as heads, np.load(directory / "oof_view_logits.npz") as views:
        tau = heads["tau"]
        check(tau.shape == (5,) and np.isfinite(tau).all() and (tau > 0).all()
              and np.array_equal(tau, report["tau"]) and np.array_equal(views["tau_per_image"], tau[folds]),
              "OOF temperatures differ from heads or teacher report")
        for k in range(5):
            check(np.array_equal(heads[f"train_indices_{k}"], np.flatnonzero(folds != k)), f"OOF training fold {k}")
        check(views["image_ids"].tolist() == ids and np.array_equal(views["folds"], folds), "OOF order or folds")
        for value, shape in ((heads["W"], (5, classes, report["D"])), (heads["b"], (5, classes)),
                             (views["logits"], (n, 10, classes))):
            check(value.shape == shape and np.isfinite(value).all(), "OOF dimensions or values")
    for key in ("teacher_global_cache", "teacher_view_cache"):
        meta = read(Path(c[key]).with_suffix(".json"))["meta"]
        check(meta["image_ids"] == ids and meta["labels"] == [r["label"] for r in rows]
              and meta["split_manifest_sha256"] == report["split_manifest_sha256"]
              and meta["encoder_sha256"] == report["encoder_sha256"], key + " order or provenance")


def targets(refs, student):
    configs = {a: train.validate_config(controls.config(refs, student, a, 101)) for a in METHODS}
    g = configs["Gc"]
    raw = ds.RAVDDataset(g, "train")
    expected = single_diag.calibrated_global(g, raw, "formal_cal")
    check(not same(expected, raw.t_glob), "global calibration has no effect")
    for arm, c in configs.items():
        data = raw if arm == "Gc" else single_training.SingleImageTrainingData(c)
        wrapped = single_flip.training_data(c, data)
        check(wrapped.seed == g["seed"] and wrapped.image_ids == raw.image_ids
              and same(wrapped.data.t_glob, expected), arm + " global calibration")
        if arm != "Gc":
            with np.load(c.get("control_targets_path", c["region_targets_path"])) as table:
                check(np.array_equal(data.targets.numpy(), table["region_targets"]), arm + " regional targets")


def input_path(c, key):
    path = Path(c[key.removesuffix("_sidecar")])
    return path.with_suffix(".json") if key.endswith("_sidecar") else path


def development_inputs(problems, refs):
    extra = {}
    for d, c in refs["templates"].items():
        for key, digest in refs["inputs"][d].items():
            if digest is None:
                continue
            path = input_path(c, key)
            problems.inspect(path, check_file, path, digest)
        problems.require(Path(c["image_root"]).is_dir(), c["image_root"] + " missing development images")
        manifest = problems.inspect(c["manifest_path"], ds._read_manifest, c)
        if manifest:
            problems.inspect(c["image_root"], photos, problems, c["image_root"], manifest["records"])
        directory = Path(c["formal_head_path"]).parent
        report = problems.inspect(directory / "teacher_report.json", read_record, directory / "teacher_report.json")
        artifacts = report.get("artifact_sha256") if report else None
        if not isinstance(artifacts, dict):
            problems.require(False, f"{directory}/teacher_report.json missing artifact identities")
            artifacts = {}
        files = ["teacher_report.json"]
        if d == "cars":
            files.extend(["oof_heads.npz", "oof_view_logits.npz"])
            for key in ("formal_head_path", "teacher_global_cache", "teacher_view_cache",
                        "teacher_global_cache_sidecar", "teacher_view_cache_sidecar"):
                path = input_path(c, key)
                problems.require(artifacts.get(path.name) == refs["inputs"][d][key],
                                 f"{path} inconsistent teacher report")
            problems.inspect(directory, oof, c)
            problems.inspect("Cars Gc/Rc/Mc targets", targets, refs, "mnv3l")
            problems.inspect("Swin-T raw G", train.validate_config, controls.swin_base(refs))
        for name in files:
            path = directory / name
            extra[f"{d}/{name}"] = problems.inspect(path, ds.file_sha256, path)
            if report and name != "teacher_report.json":
                problems.require(extra[f"{d}/{name}"] == artifacts.get(name),
                                 f"{path} differs from teacher_report.json")
        problems.inspect(c["gradient_scale_path"], single_training.check_calibrations, c)
        problems.inspect(c["region_targets_path"], single_training.SingleImageTrainingData, c)
    return extra


def archive(problems, refs, c):
    name = c["run_name"]
    ref = refs["runs"][name]
    path = Path(ref["directory"])
    cfg = problems.inspect(path / "config.json", train.validate_config, path / "config.json")
    if cfg is not None:
        problems.require(train._json_sha256(cfg) == train._json_sha256(c), f"{path}/config.json drift")
    problems.inspect(path / "history.json", check_file, path / "history.json", ref["history_sha256"])
    history = problems.inspect(path / "history.json", read, path / "history.json")
    summary = problems.inspect(path / "history.json", history_summary, history, c)
    problems.inspect(path / "selected.pt", checkpoint, path / "selected.pt", ref["selected_epoch"],
                     ref["checkpoint_sha256"])
    record = problems.inspect(path / "run_record.json", read_record, path / "run_record.json")
    if record is not None:
        pairing = ref if "initial" in ref else refs["runs"][native(refs, "cars", "Rc", c["seed"])["run_name"]]
        problems.require(record.get("status") == "completed" and record.get("config_sha256") == ref["config_sha256"]
                         and record.get("input_sha256") == inputs(refs, c) and record.get("gpu_name") == "NVIDIA L40"
                         and record.get("selected_epoch") == ref["selected_epoch"]
                         and record.get("initial_state_sha256") == pairing["initial"], f"{path}/run_record.json drift")
        if summary:
            problems.require(summary["epoch"] == ref["selected_epoch"] and summary["order"] == pairing["order"],
                             f"{path}/history.json selection or pairing")
            return dict(summary, initial=pairing["initial"], record=train._json_sha256(record))


def inspect_server(refs, *, gpus=(), replay=False):
    problems = Problems()
    for gpu in gpus:
        path = LOCKS / f"gpu{gpu}.lock"
        problems.require(path.is_file(), f"missing shared lock {path}")
    extra = development_inputs(problems, refs)
    archives = {}
    for d in ("cars", "cub"):
        for arm in (METHODS if d == "cars" else ["Rc"]):
            for s in (SEEDS if d == "cars" else [101]):
                c = native(refs, d, arm, s)
                archives[c["run_name"]] = problems.inspect(c["run_name"], archive, problems, refs, c)
    if replay:
        official(problems, refs)
    problems.finish()
    return dict(archives=archives, teacher=extra)
