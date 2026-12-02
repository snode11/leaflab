"""Build and verify immutable RAVD experiment configurations and test unlock files."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
from pathlib import Path, PurePosixPath
import re
from tempfile import NamedTemporaryFile

from . import train
from .data.dataset import file_sha256


_SCHEMA = "ravd_frozen_config_v1"
_CODE_ROOT = Path(__file__).resolve().parent
_STAT_FIELDS = ("n_boot", "rng_seed", "alpha", "tost_margin_pp", "mean_threshold_pp", "required_positive")


def canonical_bytes(obj) -> bytes:
    return (json.dumps(obj, sort_keys=True, indent=2, ensure_ascii=False, allow_nan=False) + "\n").encode("utf-8")


def test_ids_sha256(image_ids) -> str:
    """Hash IDs in manifest order, including the terminating newline."""
    return hashlib.sha256(("\n".join(map(str, image_ids)) + "\n").encode("utf-8")).hexdigest()


def _code_snapshot() -> dict:
    files = {p.relative_to(_CODE_ROOT).as_posix(): file_sha256(p) for p in sorted(_CODE_ROOT.rglob("*.py"))}
    return {"files": files, "sha256": train._json_sha256(files)}


def _object(value, field, keys=None):
    if not isinstance(value, dict) or not all(isinstance(k, str) for k in value):
        raise ValueError(f"{field} must be a JSON object with string keys")
    if keys is not None:
        expected = set(keys)
        missing, extra = expected - value.keys(), value.keys() - expected
        if missing or extra:
            raise ValueError(f"{field}: missing {sorted(missing)}, unexpected {sorted(extra)}")
    return value


def _array(value, field):
    if not isinstance(value, list):
        raise ValueError(f"{field} must be a JSON array")
    return value


def _text(value, field):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field} must be a nonempty string")
    return value


def _hex(value, field):
    if not isinstance(value, str) or not re.fullmatch(r"[0-9a-f]{64}", value):
        raise ValueError(f"{field} must be 64 lowercase hexadecimal digits")


def _json_object(value, field):
    _object(value, field)
    try:
        if json.loads(canonical_bytes(value)) == value:
            return
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{field}: {exc}") from exc
    raise ValueError(f"{field} must contain only JSON values")


def _validate_code(code):
    _object(code, "code", ("files", "sha256"))
    files = _object(code["files"], "code.files")
    for name, digest in files.items():
        path = PurePosixPath(name)
        if path.is_absolute() or ".." in path.parts or path.as_posix() != name or not name.endswith(".py"):
            raise ValueError(f"code.files[{name!r}] must be a relative Python file path")
        _hex(digest, f"code.files[{name!r}]")
    _hex(code["sha256"], "code.sha256")
    if code["sha256"] != train._json_sha256(files):
        raise ValueError("code.sha256 does not match code.files")


def _validate_statistics(stats, files):
    _object(stats, "statistics", (*_STAT_FIELDS, "stats_sha256"))
    for key, minimum in (("n_boot", 1), ("rng_seed", 0), ("required_positive", 1)):
        if type(stats[key]) is not int or stats[key] < minimum:
            raise ValueError(f"statistics.{key} must be an integer >= {minimum}")
    for key in ("alpha", "tost_margin_pp", "mean_threshold_pp"):
        value = stats[key]
        if type(value) not in (int, float) or (type(value) is float and not math.isfinite(value)):
            raise ValueError(f"statistics.{key} must be a finite number")
    if not 0 < stats["alpha"] < 0.5:
        raise ValueError("statistics.alpha must be between 0 and 0.5 for TOST")
    if stats["tost_margin_pp"] <= 0 or stats["mean_threshold_pp"] < 0:
        raise ValueError("statistics.tost_margin_pp must be positive and mean_threshold_pp nonnegative")
    _hex(stats["stats_sha256"], "statistics.stats_sha256")
    if stats["stats_sha256"] != files.get("stats.py"):
        raise ValueError("statistics.stats_sha256 does not match code.files['stats.py']")


def _validate_jobs(jobs):
    by_name = {}
    for i, job in enumerate(_array(jobs, "jobs")):
        field = f"jobs[{i}]"
        _object(job, field, ("train_config", "config_sha256"))
        config = job["train_config"]
        _json_object(config, f"{field}.train_config")
        if "output_dir" in config:
            raise ValueError(f"{field}.train_config must omit output_dir")
        try:
            train.validate_config({**config, "output_dir": "."})
        except (ValueError, TypeError, OverflowError) as exc:
            raise ValueError(f"{field}.train_config: {exc}") from exc
        digest = job["config_sha256"]
        _hex(digest, f"{field}.config_sha256")
        if digest != train.config_sha256(config):
            raise ValueError(f"{field}.config_sha256 does not match train_config")
        name = config["run_name"]
        if name in by_name:
            raise ValueError(f"{field}.train_config.run_name duplicates {name!r}")
        by_name[name] = digest
    return by_name


def _validate_family(family, label):
    _array(family, "primary_family")
    if label == "v2" and not 4 <= len(family) <= 6:
        raise ValueError("v2 primary_family must contain four to six comparisons")
    names = set()
    for i, pair in enumerate(family):
        field = f"primary_family[{i}]"
        _object(pair, field, ("name", "a", "b"))
        for key in ("name", "a", "b"):
            _text(pair[key], f"{field}.{key}")
        if pair["a"] == pair["b"]:
            raise ValueError(f"{field}.a and b must differ")
        if pair["name"] in names:
            raise ValueError(f"{field}.name must be unique")
        names.add(pair["name"])


def _validate_checkpoints(checkpoints, label, jobs):
    _array(checkpoints, "test_checkpoints")
    if bool(checkpoints) != (label == "v2"):
        raise ValueError("test_checkpoints must be nonempty for v2 and empty for v0/v1")
    for i, entry in enumerate(checkpoints):
        field = f"test_checkpoints[{i}]"
        _object(entry, field, ("run_name", "config_sha256", "checkpoint_name", "checkpoint_sha256"))
        _text(entry["run_name"], f"{field}.run_name")
        _hex(entry["config_sha256"], f"{field}.config_sha256")
        if jobs.get(entry["run_name"]) != entry["config_sha256"]:
            raise ValueError(f"{field}.run_name and config_sha256 must match the same job")
        name = _text(entry["checkpoint_name"], f"{field}.checkpoint_name")
        if Path(name).name != name or name == "..":
            raise ValueError(f"{field}.checkpoint_name must be a filename")
        _hex(entry["checkpoint_sha256"], f"{field}.checkpoint_sha256")


def validate_frozen(obj) -> dict:
    """Validate a frozen record independently of the code currently on disk."""
    _object(obj, "frozen config", ("schema", "label", "datasets", "code", "jobs", "selection_rules",
                                   "primary_family", "statistics", "test_checkpoints"))
    if obj["schema"] != _SCHEMA:
        raise ValueError(f"schema must be {_SCHEMA}")
    label = obj["label"]
    if label not in ("v0", "v1", "v2"):
        raise ValueError("label must be v0, v1 or v2")
    for name, dataset in _object(obj["datasets"], "datasets").items():
        _text(name, "datasets key")
        field = f"datasets[{name!r}]"
        _object(dataset, field, ("manifest_sha256", "test_ids_sha256"))
        for key, digest in dataset.items():
            _hex(digest, f"{field}.{key}")
    _validate_code(obj["code"])
    jobs = _validate_jobs(obj["jobs"])
    _json_object(obj["selection_rules"], "selection_rules")
    _validate_family(obj["primary_family"], label)
    _validate_statistics(obj["statistics"], obj["code"]["files"])
    _validate_checkpoints(obj["test_checkpoints"], label, jobs)
    return obj


def load_frozen(path) -> tuple[dict, str]:
    raw = Path(path).read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    obj = validate_frozen(json.loads(raw.decode("utf-8")))
    if raw != canonical_bytes(obj):
        raise ValueError("frozen config must use canonical UTF-8 JSON bytes")
    return obj, digest


def _write_new(path, raw):
    """Publish complete bytes with an exclusive destination, including under concurrent writers."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent) as temp:
        temp.write(raw)
        temp.flush()
        os.link(temp.name, path)


def _read_job(path):
    config = _object(json.loads(path.read_text(encoding="utf-8")), str(path))
    try:
        config = train.validate_config({"output_dir": ".", **config})
    except (ValueError, TypeError, OverflowError) as exc:
        raise ValueError(f"job config {path}: {exc}") from exc
    return {"train_config": {k: v for k, v in config.items() if k != "output_dir"},
            "config_sha256": train.config_sha256(config)}


def _dataset_hashes(path):
    raw = path.read_bytes()
    try:
        manifest = json.loads(raw.decode("utf-8"))
        records = _array(manifest["records"], "records")
        ids_digest = test_ids_sha256(row["image_id"] for row in records if row["split"] == "test")
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError(f"manifest {path}: {exc}") from exc
    return {"manifest_sha256": hashlib.sha256(raw).hexdigest(), "test_ids_sha256": ids_digest}


def build_frozen(spec_path, out_path) -> str:
    spec_path = Path(spec_path)
    base = spec_path.parent
    spec = _object(json.loads(spec_path.read_text(encoding="utf-8")), "spec",
                   ("label", "manifests", "job_configs", "selection_rules", "primary_family",
                    "statistics", "test_checkpoints"))
    manifests = _object(spec["manifests"], "manifests")
    datasets = {name: _dataset_hashes(base / _text(path, f"manifests[{name!r}]")) for name, path in manifests.items()}
    paths = _array(spec["job_configs"], "job_configs")
    jobs = [_read_job(base / _text(path, f"job_configs[{i}]")) for i, path in enumerate(paths)]
    checkpoints = []
    for i, entry in enumerate(_array(spec["test_checkpoints"], "test_checkpoints")):
        field = f"test_checkpoints[{i}]"
        _object(entry, field, ("config", "checkpoint"))
        job = _read_job(base / _text(entry["config"], f"{field}.config"))
        path = base / _text(entry["checkpoint"], f"{field}.checkpoint")
        checkpoints.append({"run_name": job["train_config"]["run_name"], "config_sha256": job["config_sha256"],
                            "checkpoint_name": path.name, "checkpoint_sha256": file_sha256(path)})
    code = _code_snapshot()
    stats = _object(spec["statistics"], "statistics", _STAT_FIELDS)
    obj = {
        "schema": _SCHEMA, "label": spec["label"], "datasets": datasets, "code": code, "jobs": jobs,
        "selection_rules": spec["selection_rules"], "primary_family": spec["primary_family"],
        "statistics": {**stats, "stats_sha256": code["files"]["stats.py"]}, "test_checkpoints": checkpoints,
    }
    raw = canonical_bytes(validate_frozen(obj))
    _write_new(out_path, raw)
    return hashlib.sha256(raw).hexdigest()


def write_unlock(frozen_path, unlock_path) -> str:
    _, digest = load_frozen(frozen_path)
    _write_new(unlock_path, (digest + "\n").encode("ascii"))
    return digest


def verify_frozen(frozen_path, *, expected_sha256=None) -> dict:
    frozen, digest = load_frozen(frozen_path)
    if expected_sha256 is not None and digest != expected_sha256:
        raise ValueError("frozen config SHA256 changed during test authorization")
    current = _code_snapshot()
    files, recorded = current["files"], frozen["code"]["files"]
    mismatch = sorted(name for name in files.keys() | recorded.keys() if files.get(name) != recorded.get(name))
    stats_match = files.get("stats.py") == frozen["statistics"]["stats_sha256"]
    return {"ok": not mismatch and current["sha256"] == frozen["code"]["sha256"] and stats_match,
            "code_mismatch": mismatch, "stats_match": stats_match}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    build = commands.add_parser("build")
    build.add_argument("--spec", required=True)
    build.add_argument("--out", required=True)
    unlock = commands.add_parser("unlock")
    unlock.add_argument("--frozen", required=True)
    unlock.add_argument("--out", required=True)
    verify = commands.add_parser("verify")
    verify.add_argument("--frozen", required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "build":
            print(build_frozen(args.spec, args.out))
        elif args.command == "unlock":
            print(write_unlock(args.frozen, args.out))
        else:
            report = verify_frozen(args.frozen)
            print(json.dumps(report, sort_keys=True))
            return 0 if report["ok"] else 1
    except (OSError, ValueError) as exc:
        parser.exit(1, f"{exc}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
