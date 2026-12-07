"""Audit a validation-only Version C return and report within-recipe contrasts."""
from __future__ import annotations

import argparse
from collections import defaultdict
from contextlib import contextmanager
from fractions import Fraction
import json
import math
from pathlib import Path
import re
from zipfile import BadZipFile
import zlib

import numpy as np

from experiments.ravd import single_stats
from experiments.ravd.data.dataset import file_sha256
from experiments.ravd.evaluate import atomic_output, write_json
from experiments.ravd.returns import _parse_sum
from experiments.ravd.train import config_sha256

from . import DATASETS, FORBIDDEN_RUN_DIRS, RESOLUTION, SEEDS, STUDENT
from . import jobs_c
from .eval_c import E3_CONTRASTS, E4_CONTRASTS


_TEST_DIRS = {"test", "test_set", "test_split", "test_data", "test_images"}


def _test_path(path: Path) -> bool:
    return (any(p.lower() in _TEST_DIRS for p in path.parts)
            or path.name.lower().startswith(("test.", "test_", "test-"))
            or path.stem.lower().endswith(("_test", "-test")))


def _restricted(path: Path) -> bool:
    return _test_path(path) or bool(FORBIDDEN_RUN_DIRS.intersection(path.parts))


def _object(value, label: str) -> dict:
    if not isinstance(value, dict):
        raise ValueError(f"{label} must be a JSON object")
    return value


def _finite(value) -> bool:
    return type(value) in (int, float) and math.isfinite(value)


class _Audit:
    def __init__(self, root: Path):
        self.root = root
        self.checks: list[dict] = []
        self.files: set[Path] = set()
        self.dirs: set[Path] = set()

    def add(self, kind: str, path: Path, status: str, **details):
        label = path.relative_to(self.root) if path.is_relative_to(self.root) else path
        self.checks.append({"kind": kind, "path": str(label), "status": status, **details})

    @contextmanager
    def check(self, kind: str, path: Path):
        details = {}
        try:
            yield details
        except (ValueError, KeyError, TypeError, OSError, EOFError, BadZipFile, zlib.error, OverflowError) as exc:
            self.add(kind, path, "failed", **details, reason=str(exc))
        else:
            self.add(kind, path, "passed", **details)

    def inventory(self):
        with self.check("return_dir", self.root):
            sealed = FORBIDDEN_RUN_DIRS | _TEST_DIRS
            if (self.root.is_symlink() or any(sealed.intersection(p.parts) for p in (self.root, self.root.resolve()))
                    or not self.root.is_dir()):
                raise ValueError("expected a validation return directory")
            pending = [self.root]
            while pending:
                directory = pending.pop()
                self.dirs.add(directory)
                for path in sorted(directory.iterdir()):
                    if path.is_symlink() or _restricted(path.relative_to(self.root)):
                        self.add("package_path", path, "failed", reason="sealed path or symbolic link")
                    elif path.is_dir():
                        pending.append(path)
                    elif path.is_file():
                        self.files.add(path)
                    else:
                        self.add("package_path", path, "failed", reason="expected a regular file")

    def json(self, path: Path, expected_type=dict):
        if path not in self.files:
            raise ValueError(f"missing or prohibited {path.name}")
        data = json.loads(path.read_text(encoding="utf-8"))
        if expected_type is not None and not isinstance(data, expected_type):
            raise ValueError(f"{path.name} must contain a {expected_type.__name__}")
        return data


def _manifest(audit: _Audit):
    manifest = audit.root / "SHA256SUMS"
    listed = set()
    if manifest in audit.dirs:
        audit.add("sha256_manifest", manifest, "failed", reason="SHA256SUMS must be a regular file")
        return
    if manifest not in audit.files:
        audit.add("sha256_manifest", manifest, "skipped", reason="not supplied as a regular file")
        return
    with audit.check("sha256_manifest", manifest) as summary:
        lines = manifest.read_text(encoding="utf-8").splitlines()
        if not lines:
            raise ValueError("empty SHA256SUMS")
        verified = 0
        for number, line in enumerate(lines, 1):
            with audit.check("sha256", manifest) as item:
                item["line"] = number
                if line.startswith("\\"):
                    name, digest = _parse_sum(line)
                else:
                    match = re.fullmatch(r"([a-fA-F0-9]{64}) [ *](.+)", line)
                    if not match:
                        raise ValueError("invalid SHA256SUMS entry")
                    digest, name = match.groups()
                rel = Path(name)
                item["file"] = rel.as_posix()
                if rel.is_absolute() or ".." in rel.parts or "\0" in name or _restricted(rel):
                    raise ValueError("prohibited SHA256SUMS path")
                path = audit.root / rel
                if path in listed or path == manifest:
                    raise ValueError("duplicate or self-referential SHA256SUMS entry")
                listed.add(path)
                if path not in audit.files:
                    raise ValueError("listed file missing or prohibited")
                actual = file_sha256(path)
                if actual != digest.lower():
                    raise ValueError(f"SHA256 mismatch (expected {digest}, found {actual})")
                verified += 1
        summary.update(entries=len(lines), verified=verified)
        if verified != len(lines):
            raise ValueError(f"verified {verified} of {len(lines)} SHA256SUMS entries")


def _check_access(data, field="", *, output=False):
    """Inspect recorded split and path evidence without following training-host paths."""
    if isinstance(data, dict):
        operation = data.get("operation", data.get("action", data.get("op")))
        output = output or operation in ("write", "save", "create", "append")
        for key, value in data.items():
            name = f"{field}.{key}" if field else key
            k = key.lower()
            if k in {"code_files_sha256", "forbidden_paths", "excluded_paths"}:
                continue
            if k == "test_sealed":
                if value is not True:
                    raise ValueError(f"{name} does not confirm the test seal")
                continue
            if (k.startswith("test_") or k in {"test", "read_test", "accessed_test", "used_test"}
                    or _test_path(Path(key))) and value:
                raise ValueError(f"{name} records test data or activity")
            is_output = output or any(s in k for s in ("output", "writ", "wrote", "saved", "destination", "run_dir", "run_path"))
            if is_output and any(s in k for s in FORBIDDEN_RUN_DIRS) and value:
                raise ValueError(f"{name} records a step4 write")
            _check_access(value, name, output=is_output)
    elif isinstance(data, list):
        for item in data:
            _check_access(item, field, output=output)
    elif isinstance(data, str):
        path = Path(data)
        if _test_path(path) or (output and FORBIDDEN_RUN_DIRS.intersection(path.parts)):
            raise ValueError(f"{field} contains a prohibited path or split {data!r}")


def _expect(values: dict, fields: dict, prefix=""):
    errors = []
    for key, expected in fields.items():
        actual = values.get(key)
        if (key not in values or actual != expected
                or (type(expected) in (bool, int) and type(actual) is not type(expected))):
            errors.append(f"{prefix}{key} expected {expected!r}, found {actual!r}")
    if errors:
        raise ValueError(", ".join(errors))


def _config(cfg: dict, job: jobs_c.JobC, name: str, group: str, epochs: int):
    method = {"crop_replay_deploy_grid": "crop_replay", "crop_replay_deploy_176": "crop_replay",
              "G_modern": "A", "G_modern_rrc": "A"}.get(job.arm, job.arm)
    _expect(cfg, {"run_name": name, "dataset": job.dataset, "seed": job.seed, "method": method,
                  "epochs": epochs, "selection_metric": "macro_recall",
                  "student_backbone": jobs_c.STUDENT_BACKBONE, "input_resolution": RESOLUTION})
    if Path(cfg["output_dir"]).name != group:
        raise ValueError(f"output_dir must identify {group}")
    params = _object(cfg.get("method_params"), "method_params")
    if params.get("global_target", "formal_raw") != "formal_raw":
        raise ValueError(f"unexpected global_target for {job.arm}")
    if job.group == "R4":
        _expect(cfg, jobs_c._apply_modern_recipe({}, epochs=epochs))
    else:
        _expect(cfg, {"trainable_stages": 12, "drop_last": False})
        if (cfg.get("recipe") is not None or cfg.get("lr_scheduler") is not None
                or cfg.get("bn_mode") is not None):
            raise ValueError("E3 requires the standard recipe without modern_ft scheduler or bn_mode")
        bs = cfg.get("batch_size")
        if (type(bs) is not int or bs < 1
                or not _finite(cfg.get("lr_head")) or cfg["lr_head"] <= 0
                or not _finite(cfg.get("lr_encoder")) or cfg["lr_encoder"] <= 0
                or not _finite(cfg.get("weight_decay")) or cfg["weight_decay"] < 0):
            raise ValueError("E3 requires valid standard batch_size, learning rates and weight_decay")
    if job.arm == "G_modern_rrc":
        rrc = _object(params.get("online_rrc"), "method_params.online_rrc")
        _expect(rrc, {"scale": jobs_c.RRC_SCALE, "ratio": jobs_c.RRC_RATIO, "hflip": True,
                      "teacher_backbone": "dinov2_vitb14", "teacher_resolution": jobs_c.RRC_TEACHER_SIZE,
                      "temperature": 4.0}, "online_rrc.")
    elif "online_rrc" in params:
        raise ValueError("online_rrc belongs to G_modern_rrc")
    if method == "crop_replay":
        deploy = job.arm in ("crop_replay_deploy_176", "crop_replay_deploy_grid")
        if (params.get("replay_source", "native") != ("deploy_grid" if deploy else "native")
                or params.get("replay_target", "region") != "region"):
            raise ValueError(f"replay_source or replay_target differs for {job.arm}")
        if deploy:
            size = 176 if job.arm == "crop_replay_deploy_176" else RESOLUTION
            if params.get("deploy_crop_size", cfg["input_resolution"]) != size:
                raise ValueError(f"deploy_crop_size must be {size} for {job.arm}")
        elif "deploy_crop_size" in params:
            raise ValueError("native crop_replay cannot specify deploy_crop_size")
    elif params.keys() & {"replay_source", "replay_target", "deploy_crop_size"}:
        raise ValueError(f"unexpected replay parameters for {job.arm}")
    if params.get("kd_weight") != 0.25:
        raise ValueError(f"method_params.kd_weight must be 0.25 for {job.arm}")
    if method == "A":
        if cfg.get("coef_a", 0) != 0 or cfg.get("coef_b", 0) != 0:
            raise ValueError(f"{job.arm} requires coef_a == 0 and coef_b == 0")
    else:
        if params.get("scale_multiplier") != 0.25:
            raise ValueError(f"method_params.scale_multiplier must be 0.25 for {job.arm}")
        if not _finite(cfg.get("coef_a")) or cfg["coef_a"] <= 0 or cfg.get("coef_b", 0) != 0:
            raise ValueError(f"{job.arm} requires positive finite coef_a and coef_b == 0")


def _history(history: list, epochs: int, selected_epoch):
    if len(history) != epochs or any(not isinstance(row, dict) or type(row.get("epoch")) is not int
                                     or row["epoch"] != i for i, row in enumerate(history, 1)):
        raise ValueError(f"history must contain consecutive epochs 1 through {epochs}")
    scores = []
    for row in history:
        if "nonfinite" in row:
            raise ValueError(f"epoch {row['epoch']} records a nonfinite result")
        if "val_metrics" in row:
            score = _object(row["val_metrics"], "val_metrics").get("macro_recall")
            if not _finite(score) or not 0 <= score <= 1:
                raise ValueError(f"invalid validation macro_recall at epoch {row['epoch']}")
            scores.append(score)
    if len(scores) == epochs and selected_epoch is not None and selected_epoch != scores.index(max(scores)) + 1:
        raise ValueError("selected_epoch differs from the earliest validation macro_recall maximum")


def _record(record: dict, epochs: int):
    epoch = record.get("selected_epoch")
    if record.get("status") != "completed" or type(epoch) is not int or not 1 <= epoch <= epochs:
        raise ValueError("run must be completed with a valid selected_epoch")
    if record.get("stopped_epoch", epochs) != epochs:
        raise ValueError(f"stopped_epoch differs from {epochs}")


def _run(audit: _Audit, directory: Path, job: jobs_c.JobC, *, smoke=False):
    epochs = 1 if smoke else (jobs_c.MODERN_EPOCHS if job.group == "R4" else 20)
    record_path = directory / "run_record.json"
    record = {}
    with audit.check("smoke_record" if smoke else "run_record", record_path) as details:
        record = audit.json(record_path)
        with audit.check("recorded_access", record_path):
            _check_access(record)
        _record(record, epochs)
        if smoke:
            wall, peak = record.get("total_seconds"), record.get("peak_memory_bytes")
            if not _finite(wall) or wall <= 0 or type(peak) is not int or peak < 0:
                raise ValueError("invalid total_seconds or peak_memory_bytes")
            details.update(total_seconds=wall, peak_memory_bytes=peak)

    cfg_path = directory / "config.json"
    detached = audit.root / "configs" / (directory.name + ".json")
    if cfg_path not in audit.files and detached in audit.files:
        cfg_path = detached
    cfg = {}
    if not smoke or cfg_path in audit.files:
        with audit.check("config", cfg_path):
            cfg = audit.json(cfg_path)
            with audit.check("recorded_access", cfg_path):
                _check_access(cfg)
            _config(cfg, job, directory.name, directory.parent.name, epochs)
            if config_sha256(cfg) != record.get("config_sha256"):
                raise ValueError("config_sha256 differs from run_record.json")

    history_path = directory / "history.json"
    if not smoke or history_path in audit.files:
        with audit.check("history", history_path):
            history = audit.json(history_path, list)
            with audit.check("recorded_access", history_path):
                _check_access(history)
            _history(history, epochs, record.get("selected_epoch"))
    elif cfg_path not in audit.files and record.get("stopped_epoch", record.get("epochs")) != 1:
        audit.add("smoke_epochs", directory, "failed", reason="missing evidence of one completed epoch")
    pred = None
    if not smoke:
        pred_path = directory / "val_predictions_selected.npz"
        with audit.check("validation_predictions", pred_path) as details:
            if pred_path not in audit.files:
                raise ValueError("missing or prohibited validation predictions")
            loaded = single_stats.load_predictions(pred_path)
            _check_access(loaded.image_ids.tolist(), "image_ids")
            single_stats.align({job.arm: {job.seed: loaded}}, n_seeds=1)
            pred = loaded
            details["images"] = len(loaded.image_ids)
    return cfg, record, pred


def _groups(audit: _Audit, scale_evidence: dict):
    groups = {}
    for group, jobs in (("diag_R3", jobs_c.e3_jobs()), ("diag_R4", jobs_c.e4_jobs())):
        locations = [base / group for base in (audit.root, audit.root / "runs") if base / group in audit.dirs]
        folder = locations[0] if locations else audit.root / "runs" / group
        expected = {job.run_name for job in jobs}
        present = {p.name for p in audit.dirs if p.parent == folder and p.name != "_queue"}
        groups[group] = {"expected_jobs": len(jobs), "present_jobs": len(expected & present)}
        with audit.check("job_inventory", folder) as item:
            item.update(groups[group], missing=sorted(expected - present), unexpected=sorted(present - expected))
            if len(locations) != 1 or expected != present:
                raise ValueError("expected exactly one group directory with the registered jobs")
        versions = defaultdict(list)
        preds_by_dataset: dict[str, list[tuple[str, object]]] = defaultdict(list)
        for job in jobs:
            if job.run_name not in present:
                continue
            cfg, rec, pred = _run(audit, folder / job.run_name, job)
            version = rec.get("code_sha256")
            if not isinstance(version, str) or not version.strip():
                audit.add("code_sha256", folder / job.run_name, "failed", reason="missing code_sha256")
            else:
                versions[version].append(job.run_name)
            if pred is not None:
                preds_by_dataset[job.dataset].append((job.run_name, pred))
            if job.arm in ("crop_replay_deploy_176", "crop_replay", "region_uniform"):
                scale_evidence[job.group, job.dataset, job.arm].append((cfg, rec))
        for dataset in DATASETS:
            loaded_runs = preds_by_dataset.get(dataset, [])
            if not loaded_runs:
                continue
            with audit.check("dataset_alignment", folder) as item:
                item.update(dataset=dataset, runs=len(loaded_runs))
                ref_name, ref_pred = loaded_runs[0]
                for run_name, pred in loaded_runs[1:]:
                    if (not np.array_equal(pred.image_ids, ref_pred.image_ids)
                            or not np.array_equal(pred.labels, ref_pred.labels)
                            or pred.probs.shape != ref_pred.probs.shape):
                        raise ValueError(f"validation split of {run_name} differs from {ref_name}")
        with audit.check("group_code_sha256", folder) as item:
            item["counts"] = {v: len(names) for v, names in versions.items()}
            if len(versions) != 1 or sum(item["counts"].values()) != len(jobs):
                item["runs_by_hash"] = dict(versions)
                raise ValueError("expected one code_sha256 across all registered jobs in this group")
            groups[group]["code_sha256"] = next(iter(versions))
    return groups


def _smoke(audit: _Audit):
    group = "diag_R4_smoke"
    paths = (audit.root / group, audit.root / "runs" / group)
    for path in paths:
        if path in audit.files:
            audit.add("smoke", path, "failed", reason="expected a smoke directory")
    locations = [p for p in paths if p in audit.dirs]
    if not locations:
        audit.add("smoke", audit.root / group, "skipped", reason="not supplied")
    for folder in locations:
        runs = sorted(p for p in audit.dirs if p.parent == folder and p.name != "_queue")
        with audit.check("smoke_inventory", folder):
            if not runs or len(locations) != 1:
                raise ValueError("expected one smoke group with a G_modern_rrc run")
        for directory in runs:
            with audit.check("smoke_job", directory):
                match = re.fullmatch(rf"diag_R4_smoke_({'|'.join(DATASETS)})_dinov2_{STUDENT}_G_modern_rrc_s(\d+)_e1",
                                     directory.name)
                if not match:
                    raise ValueError("expected a one-epoch G_modern_rrc run name")
                job = jobs_c.JobC("R4", match[1], "G_modern_rrc", int(match[2]))
                _run(audit, directory, job, smoke=True)


def _calibration_role(cal: dict):
    method = cal.get("method")
    if "run_name" in cal or method not in ("crop_replay", "region_uniform"):
        return None
    inputs = _object(cal.get("scale_inputs"), "scale_inputs")
    if cal.get("replay_target", "region") != "region":
        return None
    if cal.get("deploy_crop_size") == 176:
        return "R3", inputs["dataset"], "crop_replay_deploy_176"
    if cal.get("replay_source", "native") == "native":
        if inputs.get("recipe") == jobs_c.MODERN_RECIPE or inputs.get("trainable_stages") == 0:
            return "R4", inputs["dataset"], method
        if method == "crop_replay":
            return "reference", inputs["dataset"], method
    return None


def _calibrations(audit: _Audit, evidence: dict, reference_dir: Path | None = None):
    folder = audit.root / "calibrations"
    if folder in audit.files:
        audit.add("calibrations", folder, "failed", reason="expected a calibration directory")
        return
    if folder not in audit.dirs:
        if reference_dir is not None:
            audit.add("reference_calibrations", reference_dir, "failed",
                      reason="return calibrations directory is missing")
        else:
            audit.add("calibrations", folder, "skipped", reason="not supplied")
        return
    candidates = defaultdict(list)
    for path in sorted(p for p in audit.files if p.is_relative_to(folder) and p.suffix == ".json"):
        with audit.check("calibration_file", path):
            cal = audit.json(path)
            key = _calibration_role(cal)
            if key is not None:
                candidates[key].append((path, cal))

    if reference_dir is not None:
        ref_root = Path(reference_dir).absolute()
        with audit.check("reference_calibrations", ref_root):
            if ref_root.is_symlink() or _restricted(ref_root) or _restricted(ref_root.resolve()) or not ref_root.is_dir():
                raise ValueError("expected a non-sealed reference calibrations directory")
            for path in sorted(ref_root.rglob("*.json")):
                if path.is_symlink() or _restricted(path.relative_to(ref_root)):
                    raise ValueError(f"prohibited reference calibration path {path}")
                cal = _object(json.loads(path.read_text(encoding="utf-8")), path.name)
                key = _calibration_role(cal)
                if key is not None and key[0] == "reference":
                    candidates[key].append((path, cal))

    require_reference = reference_dir is not None or any(
        candidates["reference", ds, "crop_replay"] for ds in DATASETS
    )

    for dataset in DATASETS:
        verified = {}
        roles = [("R3", "crop_replay_deploy_176"), ("R4", "region_uniform"), ("R4", "crop_replay")]
        if require_reference:
            roles.insert(1, ("reference", "crop_replay"))
        for group, arm in roles:
            key = group, dataset, arm
            matches = candidates[key]
            path = matches[0][0] if len(matches) == 1 else folder
            with audit.check("calibration", path) as item:
                item.update(group=group, dataset=dataset, arm=arm)
                if len(matches) != 1:
                    raise ValueError(f"expected one calibration for {'/'.join(key)}, found {len(matches)}")
                _, cal = matches[0]
                for field in ("initial_state_sha256", "image_ids", "kd_weight", "scale_inputs", "target_sha256"):
                    if cal.get(field) is None:
                        raise ValueError(f"missing pairing field {field}")
                inputs = cal["scale_inputs"]
                bs = inputs.get("batch_size")
                if type(bs) is not int or bs < 1:
                    raise ValueError("invalid calibration batch_size")
                if not isinstance(cal["image_ids"], list) or not all(isinstance(b, list) for b in cal["image_ids"]):
                    raise ValueError("image_ids must list batches of image IDs")
                if group == "R3":
                    _expect(cal, {"replay_source": "deploy_grid", "deploy_crop_size": 176})
                if group == "R4":
                    _expect(inputs, {"recipe": jobs_c.MODERN_RECIPE, "trainable_stages": 0, "batch_size": 12})
                method = "crop_replay" if group == "R3" else arm
                ratio = jobs_c._check_positive_calibration(cal, expected_method=method, batch_size=bs)
                item["ratio"] = ratio
                digest = file_sha256(path)
                for cfg, record in evidence.get(key, []):
                    if cfg:
                        if cfg.get("batch_size") != bs:
                            raise ValueError(f"batch_size differs from {cfg['run_name']}")
                        expected_coef = 0.25 * ratio
                        actual_coef = cfg.get("coef_a")
                        if not _finite(actual_coef) or not math.isclose(actual_coef, expected_coef, rel_tol=1e-12, abs_tol=0.0):
                            raise ValueError(
                                f"coef_a of {cfg['run_name']} ({actual_coef!r}) differs from 0.25 * ratio ({expected_coef!r})"
                            )
                    recorded = _object(record.get("input_sha256", {}), "input_sha256").get("gradient_scale_path")
                    if recorded is not None and recorded != digest:
                        raise ValueError(f"gradient_scale_path hash differs from {cfg.get('run_name')}")
                verified[group, arm] = cal
        if require_reference:
            with audit.check("calibration_pair", folder) as item:
                item.update(group="R3", dataset=dataset)
                if ("R3", "crop_replay_deploy_176") not in verified or ("reference", "crop_replay") not in verified:
                    raise ValueError("incomplete calibration pair")
                jobs_c._check_paired_calibrations(
                    verified["R3", "crop_replay_deploy_176"], verified["reference", "crop_replay"],
                    label=f"R3/{dataset}",
                )
        else:
            audit.add("calibration_pair", folder, "skipped", group="R3", dataset=dataset,
                      reason="reference crop_replay calibration not supplied")
        with audit.check("calibration_pair", folder) as item:
            item.update(group="R4", dataset=dataset)
            if ("R4", "region_uniform") not in verified or ("R4", "crop_replay") not in verified:
                raise ValueError("incomplete calibration pair")
            jobs_c._check_paired_calibrations(
                verified["R4", "region_uniform"], verified["R4", "crop_replay"], label=f"R4/{dataset}",
            )


def _contrast_report(path: Path) -> dict:
    if _restricted(path) or _restricted(path.resolve()):
        raise ValueError("prohibited contrast input")
    report = _object(json.loads(path.read_text(encoding="utf-8")), path.name)
    if report.get("coverage", 0.95) != 0.95:
        raise ValueError("expected 95% interval coverage")
    if report.get("seeds", list(SEEDS)) != list(SEEDS):
        raise ValueError("contrast report has different training seeds")
    _object(report.get("contrasts"), "contrasts")
    return report


def _standard_contrasts(path: Path) -> dict:
    if path.suffix.lower() == ".json":
        return _contrast_report(path)["contrasts"]
    wanted = {f"D2/{ds}/dinov2/crop_replay-{arm}" for ds in DATASETS for arm in ("G", "region_uniform")}
    rows = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        key = cells[0].strip("`")
        if key not in wanted:
            continue
        if key in rows or len(cells) < 4:
            raise ValueError(f"ambiguous or incomplete D1–D3 row {key}")
        rows[key] = {"mean_pp": float(cells[1]), "positive_seeds": int(cells[2]),
                     "interval_pp": json.loads(cells[3])}
    return rows


def _statistics(rows: dict, key: str) -> dict:
    row = _object(rows[key], key)
    mean, count, interval = row["mean_pp"], row["positive_seeds"], row["interval_pp"]
    if (not _finite(mean) or type(count) is not int or not 0 <= count <= len(SEEDS)
            or not isinstance(interval, list) or len(interval) != 2
            or not all(_finite(x) for x in interval) or interval[0] > interval[1]):
        raise ValueError(f"invalid mean, seed count or 95% interval for {key}")
    return {"contrast": key, "mean_pp": mean, "positive_seeds": count, "interval_pp": interval}


def _decomposition(contrasts: dict, dataset: str) -> dict:
    parts = []
    exact = True
    for a, b, _ in E3_CONTRASTS:
        key = f"E3/{dataset}/dinov2/{a}-{b}"
        row = _object(contrasts[key], key)
        if not _finite(row.get("mean_pp")):
            raise ValueError(f"invalid mean_pp for {key}")
        exact = exact and "mean_pp_exact" in row
        try:
            parts.append(Fraction(str(row.get("mean_pp_exact", row["mean_pp"]))))
        except ZeroDivisionError as exc:
            raise ValueError(f"invalid mean_pp_exact for {key}") from exc
    scale, remainder, total = parts
    if exact and scale + remainder != total:
        raise ValueError("exact E3 components do not sum to the reported total")
    return {"grid_minus_176_pp": float(scale), "176_minus_uniform_pp": float(remainder),
            "grid_minus_uniform_pp": float(total),
            "grid_minus_176_share": float(scale / total) if total else None,
            "176_minus_uniform_share": float(remainder / total) if total else None}


def _mechanisms(audit: _Audit, evaluation: Path, standard: Path | None, groups: dict) -> dict:
    summary = {"eval_c_json": str(evaluation), "e3_decomposition": {}}
    with audit.check("eval_c_json", evaluation):
        report = _contrast_report(evaluation)
        for section, metadata in _object(report.get("sections", {}), "sections").items():
            group = {"E3": "diag_R3", "E4": "diag_R4"}.get(section)
            if group and groups[group].get("code_sha256") is not None:
                _expect(_object(metadata, section), {"group": group, "code_sha256": groups[group]["code_sha256"]})
        contrasts = report["contrasts"]
        for dataset in DATASETS:
            with audit.check("e3_decomposition", evaluation) as item:
                item["dataset"] = dataset
                summary["e3_decomposition"][dataset] = _decomposition(contrasts, dataset)
        did_key = "E4/aircraft-cub/dinov2/crop_replay-region_uniform"
        if did_key in contrasts:
            with audit.check("e4_reversal_did", evaluation) as item:
                item["contrast"] = did_key
                summary["e4_reversal_did"] = _statistics(contrasts, did_key)
        if standard is not None:
            summary.update(standard_source=str(standard), e4_recipe_comparison=[])
            with audit.check("standard_contrasts", standard):
                if _restricted(standard) or _restricted(standard.resolve()):
                    raise ValueError("prohibited standard-recipe input")
                baseline = _standard_contrasts(standard)
                for dataset in DATASETS:
                    for a, b, _ in E4_CONTRASTS[:3]:
                        key = f"E4/{dataset}/dinov2/{a}-{b}"
                        ref = b if b == "region_uniform" else "G"
                        with audit.check("e4_recipe_comparison", evaluation) as item:
                            item["contrast"] = key
                            summary["e4_recipe_comparison"].append({
                                "dataset": dataset, "standard": _statistics(baseline, f"D2/{dataset}/dinov2/{a}-{ref}"),
                                "modern_ft": _statistics(contrasts, key),
                            })
    return summary


def audit_return(return_dir: Path, *, eval_c_json: Path | None = None, d1_d3_md: Path | None = None,
                 reference_calibrations: Path | None = None) -> dict:
    """Inspect returned files. Paths recorded by training are provenance, never input locations."""
    audit = _Audit(Path(return_dir).absolute())
    audit.inventory()
    _manifest(audit)
    for path in sorted(audit.files):
        rel = path.relative_to(audit.root)
        if (rel == Path("jobs.json") or (path.name == "jobs.json" and "_queue" in rel.parts)
                or (rel.parent == Path("logs") and path.name in {"status.json", "access.json", "finished.json"})):
            with audit.check("recorded_access", path):
                _check_access(audit.json(path, expected_type=None))
    evidence = defaultdict(list)
    groups = _groups(audit, evidence)
    _calibrations(audit, evidence, reference_dir=reference_calibrations)
    _smoke(audit)
    result = {"return_dir": str(audit.root), "groups": groups}
    if eval_c_json is not None:
        result["mechanisms"] = _mechanisms(audit, Path(eval_c_json), Path(d1_d3_md) if d1_d3_md else None, groups)
    elif d1_d3_md is not None:
        audit.add("standard_contrasts", Path(d1_d3_md), "failed", reason="comparison requires --eval-c-json")
    issues = [item for item in audit.checks if item["status"] == "failed"]
    return {"ok": not issues, **result, "checks": audit.checks, "issues": issues}


def markdown(report: dict) -> str:
    status = "通过" if report["ok"] else "未通过"
    lines = ["# 版本 C 回传审计", "", f"**{status}**，共 {len(report['issues'])} 个问题。", "",
             "| 训练组 | 已回传 / 应回传 | 组内 code_sha256 |", "|---|---:|---|"]
    for name, group in report["groups"].items():
        lines.append(f"| {name} | {group['present_jobs']} / {group['expected_jobs']} | "
                     f"{group.get('code_sha256', '未核实')} |")
    lines += ["", "访问范围按回传文件名、配置、训练历史、验证样本 ID 与运行回执核对。", "",
              "| 检查项 | 通过 | 失败 | 未提供 |", "|---|---:|---:|---:|"]
    counts = defaultdict(lambda: defaultdict(int))
    for check in report["checks"]:
        counts[check["kind"]][check["status"]] += 1
    for kind, count in counts.items():
        lines.append(f"| {kind} | {count['passed']} | {count['failed']} | {count['skipped']} |")
    for check in report["checks"]:
        if check["kind"] == "smoke_record" and check["status"] == "passed":
            lines += ["", f"冒烟记录 `{check['path']}` 的墙钟为 {check['total_seconds']:.3f} 秒，"
                          f"峰值显存为 {check['peak_memory_bytes']} 字节。"]
    if report["issues"]:
        lines += ["", "## 不通过项", ""]
        for item in report["issues"]:
            context = " ".join(str(item[k]) for k in ("dataset", "arm", "contrast", "file") if k in item)
            lines.append(f"- `{item['path']}` {item['kind']} {context} — {item['reason']}")
            for key in ("missing", "unexpected"):
                if item.get(key):
                    lines.append(f"  - {key} " + ", ".join(item[key]))
    if "mechanisms" not in report:
        return "\n".join(lines) + "\n"
    summary = report["mechanisms"]
    lines += ["", "## E3 尺度分解", "", f"均差取自 `{summary['eval_c_json']}`。占比保留符号，总差为零时未定义。", "",
              "| 数据集 | grid − 176 (pp) | 占总差 | 176 − region_uniform (pp) | 占总差 | 总差 (pp) |",
              "|---|---:|---:|---:|---:|---:|"]
    for ds, row in summary["e3_decomposition"].items():
        shares = ["未定义" if row[k] is None else f"{row[k]:.2%}" for k in ("grid_minus_176_share", "176_minus_uniform_share")]
        lines.append(f"| {ds} | {row['grid_minus_176_pp']:.4f} | {shares[0]} | {row['176_minus_uniform_pp']:.4f} | "
                     f"{shares[1]} | {row['grid_minus_uniform_pp']:.4f} |")
    if "e4_recipe_comparison" in summary:
        lines += ["", "## E4 与标准配方", "", f"标准配方取自 `{summary['standard_source']}`。各列沿用各自配方内的五种子配对结果。", "",
                  "| 数据集 | 标准配方对比 | 均差 pp | 正种子 / 5 | 95% 区间 pp | modern_ft 对比 | 均差 pp | 正种子 / 5 | 95% 区间 pp |",
                  "|---|---|---:|---:|---|---|---:|---:|---|"]
        for pair in summary["e4_recipe_comparison"]:
            cells = [pair["dataset"]]
            for recipe in ("standard", "modern_ft"):
                row = pair[recipe]
                lo, hi = row["interval_pp"]
                cells.extend((row["contrast"].split("/")[-1], f"{row['mean_pp']:.4f}", str(row["positive_seeds"]),
                              f"[{lo:.4f}, {hi:.4f}]"))
            lines.append("| " + " | ".join(cells) + " |")
    if "e4_reversal_did" in summary:
        did = summary["e4_reversal_did"]
        lo, hi = did["interval_pp"]
        lines += ["", f"现代微调配方下跨数据集差中差（`{did['contrast']}`）："
                  f"{did['mean_pp']:.4f} pp，正种子 {did['positive_seeds']}/5，"
                  f"95% 区间 [{lo:.4f}, {hi:.4f}] pp。"]
    return "\n".join(lines) + "\n"


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("return_dir", type=Path)
    parser.add_argument("--reference-calibrations", type=Path,
                        help="Optional directory with Step 3 reference crop_replay calibrations for E3 pairing checks")
    parser.add_argument("--eval-c-json", type=Path)
    parser.add_argument("--d1-d3-md", "--d1-d3-json", type=Path, help="D1–D3 contrast table (.md) or report (.json)")
    parser.add_argument("--json", type=Path, help="Audit JSON (stdout by default)")
    parser.add_argument("--markdown", type=Path)
    args = parser.parse_args(argv)
    destinations = [p for p in (args.json, args.markdown) if p is not None]
    outputs = [p.resolve() for p in destinations]
    root = args.return_dir.resolve()
    inputs = {p.resolve() for p in (args.eval_c_json, args.d1_d3_md, args.reference_calibrations, root / "SHA256SUMS")
              if p is not None}
    if len(set(outputs)) != len(outputs) or inputs.intersection(outputs):
        parser.error("report outputs must be distinct from each other and the audit inputs")
    for path in destinations:
        if _restricted(path.absolute()) or _restricted(path.resolve()):
            parser.error(f"prohibited report output {path}")
    report = audit_return(args.return_dir, eval_c_json=args.eval_c_json, d1_d3_md=args.d1_d3_md,
                          reference_calibrations=args.reference_calibrations)
    evidence = {(root / entry["path"]).resolve() for entry in report["checks"]}
    evidence.update((root / entry["file"]).resolve() for entry in report["checks"]
                    if entry["kind"] == "sha256" and "file" in entry)
    if evidence.intersection(outputs):
        parser.error("report output would overwrite audit evidence")
    for path in outputs:
        path.parent.mkdir(parents=True, exist_ok=True)
    if args.json:
        write_json(args.json, report)
    else:
        print(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False))
    if args.markdown:
        with atomic_output(args.markdown) as stream:
            stream.write(markdown(report).encode("utf-8"))
    return int(not report["ok"])


if __name__ == "__main__":
    raise SystemExit(main())
