"""Preregister the v4 confirmation matrix and freeze selected checkpoints for test evaluation."""
from __future__ import annotations

import argparse
import hashlib
from itertools import product
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from . import freeze, single_stats, single_v4 as v4, single_v4_jobs as jobs4, train
from .data.dataset import file_sha256
from .single_step3_jobs import STANDARD_EPOCHS, STUDENTS


PREREG_SCHEMA = "ravd_single_preregistration_v2"
FROZEN_SCHEMA = "ravd_single_frozen_config_v2"
DATASETS = ("cub", "aircraft")
CHECKPOINT = "selected.pt"
SELECTION_NOTE = "主方法在看过 v3 验证成绩后选定"
_ANALYSIS_ROOT = Path(__file__).resolve().parents[2] / "analysis"
_ORIGIN_PATHS = ("v3_preregistration", "v3_stop_report", "exploratory_diagnostics")
_AXES = ("a", "b", "dataset", "student")
_CONTRASTS = {
    "primary_family": [(d, "mnv3l", "comparator") for d in DATASETS],
    "secondary_family": [("cub", "mnv3l", r) for r in ("fixed_mismatch", "cross_image_donor")],
    "reported": [(d, s, r) for d in DATASETS for s, r in (("mnv3l", "strongest_aircraft"), ("effb0", "comparator"))],
}
_PLAN = ("methods", *_CONTRASTS, "seeds", "time_limit", "statistics")


def _analysis_snapshot():
    # The run_record code digest covers experiments/ravd. Pin the analysis entry points separately.
    paths = [*_ANALYSIS_ROOT.joinpath("ravd_v4").glob("*.py"), _ANALYSIS_ROOT / "__init__.py"]
    paths.extend(_ANALYSIS_ROOT / "ravd_step3" / f"{module}.py"
                 for module in ("__init__", "__main__", "matrix", "predictions", "report"))
    files = {p.relative_to(_ANALYSIS_ROOT.parent).as_posix(): file_sha256(p) for p in paths if p.is_file()}
    return {"files": files, "sha256": train._json_sha256(files)}


def verify_code(reg):
    stats = reg["statistics"]
    ok, changed, stats_match = freeze._compare_code(reg["code"], stats["script"], stats["script_sha256"])
    analysis_changes = freeze._code_differences(_analysis_snapshot(), reg["analysis_code"])
    return {"ok": ok and not analysis_changes, "code_mismatch": sorted(changed + analysis_changes),
            "stats_match": stats_match and "analysis/ravd_v4/statistics.py" not in analysis_changes}


def require_current_code(reg):
    report = verify_code(reg)
    if not report["ok"]:
        raise ValueError(f"code or statistics differs from v4 preregistration: {report['code_mismatch']}")


def registered_series():
    """Yield each generated series with its group, setting, method and seed-to-run mapping."""
    for group, (settings, methods) in v4.GROUP_LAYOUT.items():
        for (dataset, teacher, student), method in product(settings, methods):
            prefix = f"{dataset}_{teacher}_{student}_{method}_x25"
            yield group, dataset, student, method, {seed: f"{prefix}_s{seed}" for seed in v4.SEEDS}


def _methods(methods):
    freeze._object(methods, "methods", v4.ROLES)
    names = {}
    for role, method in v4.ROLES.items():
        field = f"methods.{role}"
        entry = freeze._object(methods[role], field, ("name", "config"))
        names[role] = freeze._text(entry["name"], f"{field}.name")
        config = freeze._object(entry["config"], f"{field}.config")
        freeze._fixed(config.get("method"), method, f"{field}.config.method")
    if len(set(names.values())) != len(names):
        raise ValueError("methods must have distinct names")
    return names


def _families(names):
    return {field: [{"name": f"{d}-{s}-{role}", "a": names["main"], "b": names[role], "dataset": d, "student": s}
                    for d, s, role in contrasts] for field, contrasts in _CONTRASTS.items()}


def _statistics():
    return {**freeze._V3_STAT_FIXED, "rng_seed": single_stats.RNG_SEED,
            "h1": {"confidence": 0.975, "min_effect_pp": freeze._V3_H1_MIN_EFFECT_PP},
            "h2": {"confidence": 0.975, "requires": "h1"}, "fixed_models_interval": freeze._V3_FIXED_MODELS,
            "script": "single_stats.py"}


def _validate_jobs(reg):
    freeze._validate_jobs(reg["jobs"])
    configs = {j["train_config"]["run_name"]: j["train_config"] for j in reg["jobs"]}
    role_configs = {e["config"]["method"]: e["config"] for e in reg["methods"].values()}
    for _, dataset, student, method, names in registered_series():
        for seed, name in names.items():
            if name not in configs:
                raise ValueError(f"missing preregistered job: {name}")
            cfg = configs.pop(name)
            required = {**role_configs[method], "dataset": dataset, "student_backbone": STUDENTS[student],
                        "input_resolution": v4.RESOLUTIONS[student], "seed": seed, "epochs": STANDARD_EPOCHS}
            if (any(k not in cfg or cfg[k] != v for k, v in required.items())
                    or "recipe" in cfg or train.WALL_CLOCK_LIMIT in cfg):
                raise ValueError(f"preregistered job differs from its v4 setting: {name}")
    if configs:
        raise ValueError(f"unexpected preregistered jobs: {sorted(configs)}")


def validate_preregistration(reg):
    freeze._object(reg, "preregistration", ("schema", "label", "datasets", "code", "analysis_code", "run_roots",
                                            "origin", "validation_gate", "jobs", *_PLAN))
    freeze._fixed(reg["schema"], PREREG_SCHEMA, "schema")
    freeze._fixed(reg["label"], "v4", "label")
    freeze._object(reg["datasets"], "datasets", DATASETS)
    freeze._validate_datasets(reg["datasets"])
    for field in ("code", "analysis_code"):
        freeze._validate_code(reg[field])
    if not freeze._array(reg["run_roots"], "run_roots"):
        raise ValueError("run_roots must not be empty")
    for root in reg["run_roots"]:
        freeze._text(root, "run_roots entry")
    origin = freeze._object(reg["origin"], "origin", (*_ORIGIN_PATHS, "selection_note"))
    ref = freeze._object(origin["v3_preregistration"], "origin.v3_preregistration", ("path", "sha256"))
    freeze._text(ref["path"], "origin.v3_preregistration.path")
    freeze._hex(ref["sha256"], "origin.v3_preregistration.sha256")
    for key in _ORIGIN_PATHS[1:]:
        freeze._text(origin[key], f"origin.{key}")
    freeze._fixed(origin["selection_note"], SELECTION_NOTE, "origin.selection_note")
    gate = freeze._object(reg["validation_gate"], "validation_gate", ("enabled",))
    if type(gate["enabled"]) is not bool:
        raise ValueError("validation_gate.enabled must be a boolean")
    if reg["seeds"] != list(v4.SEEDS) or any(type(s) is not int for s in reg["seeds"]):
        raise ValueError(f"seeds must be {list(v4.SEEDS)}")
    freeze._object(reg["time_limit"], "time_limit", ("epochs",))
    freeze._fixed(reg["time_limit"]["epochs"], STANDARD_EPOCHS, "time_limit.epochs")
    names = _methods(reg["methods"])
    seen = set()
    for field, contrasts in _CONTRASTS.items():
        expected = [(names["main"], names[role], d, s) for d, s, role in contrasts]
        freeze._validate_v3_family(reg[field], field, expected, DATASETS, seen, axes=_AXES)
    freeze._validate_v3_statistics(reg["statistics"], reg["code"]["files"],
                                   len(reg["primary_family"]), len(reg["secondary_family"]))
    freeze._fixed(reg["statistics"]["script"], "single_stats.py", "statistics.script")
    _validate_jobs(reg)
    return reg


def load_preregistration(path):
    return freeze._load_canonical(path, validate_preregistration, "v4 preregistration")


def verify_preregistration(path):
    reg, digest = load_preregistration(path)
    return {"digest": digest, **verify_code(reg)}


def _job_paths(source, base):
    if isinstance(source, list):
        return [base / freeze._text(path, "job_configs entry") for path in source]
    index = base / freeze._text(source, "job_configs")
    groups = freeze._object(json.loads(index.read_bytes()), "job config index", v4.GROUP_LAYOUT)
    paths = []
    for group, members in groups.items():
        entries = [index.parent / freeze._text(p, "config path") for p in freeze._array(members, group)]
        expected = {name for g, *_, names in registered_series() if g == group for name in names.values()}
        if {p.stem for p in entries} != expected:
            raise ValueError(f"job config index differs from generated {group} jobs")
        paths.extend(entries)
    return paths


def _check_run_roots(roots):
    for root in sorted(roots):
        if not root.exists():
            continue
        if not root.is_dir():
            raise ValueError(f"run root is not a directory: {root}")
        if any(parent in roots for parent in root.parents):
            continue
        for folder, _, files in os.walk(root, onerror=jobs4._raise_walk_error):
            for name in files:
                if name.startswith(("test_predictions", "test_metrics")):
                    raise ValueError(f"a test output already exists: {Path(folder) / name}")
                if name == "history.json" or ("predictions" in name and name.endswith(".npz")):
                    jobs4._check_result_seed(Path(folder) / name, root, require_seed=True)


def _registered_jobs(source, base, generator):
    paths = _job_paths(source, base)
    supplied = {}
    for path in paths:
        config = train.validate_config(path)
        name = config["run_name"]
        if name in supplied:
            raise ValueError(f"duplicate job config: {name}")
        supplied[name] = config
    # Reproduce the generator in a private directory so missing or edited inputs cannot be repaired in place.
    jobs4.write_jobs(generator)
    jobs = []
    for path in _job_paths("step4_job_configs.json", generator.work):
        reference = train.validate_config(path)
        name = reference["run_name"]
        if name not in supplied or freeze.canonical_bytes(supplied.pop(name)) != freeze.canonical_bytes(reference):
            raise ValueError(f"job config differs from single_v4_jobs configs: {name}")
        jobs.append(freeze._job_entry(reference))
    if supplied:
        raise ValueError(f"unexpected v4 job configs: {sorted(supplied)}")
    return jobs


def _publish(out_path, record):
    raw = freeze.canonical_bytes(record)
    freeze._write_new(out_path, raw)
    return hashlib.sha256(raw).hexdigest()


def _read_spec(path, required, optional=()):
    spec = freeze._object(json.loads(path.read_bytes()), "spec")
    required = {"label", *required}
    missing = required - spec.keys()
    extra = spec.keys() - required - set(optional)
    if missing or extra:
        raise ValueError(f"spec: missing {sorted(missing)}, unexpected {sorted(extra)}")
    freeze._fixed(spec["label"], "v4", "spec.label")
    return spec


def build_preregistration(spec_path, out_path):
    path = Path(spec_path).resolve()
    base = path.parent
    spec = _read_spec(path, ("manifests", "step3_spec", "job_configs", "origin", "validation_gate"),
                      (*_PLAN, "run_roots"))
    origin = freeze._object(spec["origin"], "origin", _ORIGIN_PATHS)
    paths = {k: (base / freeze._text(v, f"origin.{k}")).resolve(strict=True) for k, v in origin.items()}
    for p in paths.values():
        if not p.is_file():
            raise ValueError(f"expected an origin file: {p}")
    v3_path = paths["v3_preregistration"]
    _, v3_digest = freeze.load_preregistration(v3_path)
    manifests = freeze._object(spec["manifests"], "manifests", DATASETS)
    datasets = {d: freeze._dataset_hashes(base / freeze._text(p, f"manifests.{d}"), dataset=d)
                for d, p in manifests.items()}
    methods = spec.get("methods", {r: {"name": m, "config": {"method": m}} for r, m in v4.ROLES.items()})
    families = _families(_methods(methods))
    roots = {(base / freeze._text(p, "run root")).resolve() for p in freeze._array(spec.get("run_roots", []), "run_roots")}
    with TemporaryDirectory() as scratch:
        generator = jobs4.Spec(base / freeze._text(spec["step3_spec"], "step3_spec"), v3_path, scratch)
        roots.update(generator.run_roots)
        jobs = _registered_jobs(spec["job_configs"], base, generator)
    code = freeze._code_snapshot()
    stats = freeze._object(spec.get("statistics", _statistics()), "statistics", freeze._V3_STAT_FIELDS[:-1])
    record = validate_preregistration({
        "schema": PREREG_SCHEMA, "label": "v4", "datasets": datasets, "code": code, "analysis_code": _analysis_snapshot(),
        "origin": {**{k: str(p) for k, p in paths.items()}, "v3_preregistration": {"path": str(v3_path), "sha256": v3_digest},
                   "selection_note": SELECTION_NOTE},
        "jobs": jobs, "run_roots": sorted(map(str, roots)), "methods": methods, "validation_gate": spec["validation_gate"],
        "seeds": spec.get("seeds", list(v4.SEEDS)), "time_limit": spec.get("time_limit", {"epochs": STANDARD_EPOCHS}),
        "statistics": {**stats, "script_sha256": code["files"]["single_stats.py"]},
        **{field: spec.get(field, defaults) for field, defaults in families.items()},
    })
    if file_sha256(v3_path) != v3_digest:
        raise ValueError("v3 preregistration changed during registration")
    _check_run_roots(roots)
    return _publish(out_path, record)


def validate_frozen(record):
    freeze._object(record, "v4 frozen config", ("schema", "label", "preregistration", "test_checkpoints"))
    freeze._fixed(record["schema"], FROZEN_SCHEMA, "schema")
    freeze._fixed(record["label"], "v4", "label")
    ref = freeze._object(record["preregistration"], "preregistration", ("path", "sha256", "record"))
    freeze._text(ref["path"], "preregistration.path")
    reg = validate_preregistration(ref["record"])
    if hashlib.sha256(freeze.canonical_bytes(reg)).hexdigest() != ref["sha256"]:
        raise ValueError("preregistration.sha256 does not match the embedded v4 preregistration")
    entries = freeze._array(record["test_checkpoints"], "test_checkpoints")
    if not entries:
        raise ValueError("test_checkpoints must be nonempty")
    freeze._validate_checkpoint_entries(entries, {j["train_config"]["run_name"]: j["config_sha256"] for j in reg["jobs"]})
    if len({e["run_name"] for e in entries}) != len(entries):
        raise ValueError("duplicate selected checkpoint for the same run")
    for e in entries:
        freeze._fixed(e["checkpoint_name"], CHECKPOINT, "checkpoint_name")
    return record


def require_selected_checkpoint(path, run):
    if path.is_symlink() or path.resolve(strict=True) != run.directory.resolve() / CHECKPOINT:
        raise ValueError(f"checkpoint must be the selected.pt of the preregistered run {run.name}")


def build_frozen(spec_path, out_path):
    from analysis.ravd_v4.matrix import Matrix
    from analysis.ravd_v4.predictions import require_validation_gate

    path = Path(spec_path).resolve()
    spec = _read_spec(path, ("preregistration", "test_checkpoints"), ("work",))
    registration = path.parent / freeze._text(spec["preregistration"], "preregistration")
    matrix = Matrix(path.parent / freeze._text(spec.get("work", "."), "work"), registration)
    if matrix.reg["validation_gate"]["enabled"]:
        require_validation_gate(matrix)
    entries = []
    for entry in freeze._array(spec["test_checkpoints"], "test_checkpoints"):
        freeze._object(entry, "test_checkpoints entry", ("config", "checkpoint"))
        cfg = train.validate_config(path.parent / freeze._text(entry["config"], "checkpoint config"))
        name = cfg["run_name"]
        selected = path.parent / freeze._text(entry["checkpoint"], "checkpoint path")
        freeze._fixed(selected.name, CHECKPOINT, "checkpoint_name")
        run = matrix.runs.get(name)
        if run is None or train.config_sha256(cfg) != train.config_sha256(run.config):
            raise ValueError(f"checkpoint needs a completed preregistered v4 job with the same config: {name}")
        require_selected_checkpoint(selected, run)
        entries.append({"run_name": name, "config_sha256": train.config_sha256(cfg),
                        "checkpoint_name": CHECKPOINT, "checkpoint_sha256": file_sha256(selected)})
    record = {"schema": FROZEN_SCHEMA, "label": "v4", "test_checkpoints": entries,
              "preregistration": {"path": str(matrix.path), "sha256": matrix.digest, "record": matrix.reg}}
    require_current_code(matrix.reg)
    if file_sha256(matrix.path) != matrix.digest:
        raise ValueError("v4 preregistration changed while freezing checkpoints")
    return _publish(out_path, validate_frozen(record))


def load_frozen(path):
    return freeze._load_canonical(path, validate_frozen, "v4 frozen config")


def verify_frozen(path, *, expected_sha256=None):
    record, digest = load_frozen(path)
    if expected_sha256 is not None and digest != expected_sha256:
        raise ValueError("v4 frozen config SHA256 changed during test authorization")
    return {"digest": digest, **verify_code(record["preregistration"]["record"])}


def write_unlock(frozen_path, unlock_path):
    report = verify_frozen(frozen_path)
    if not report["ok"]:
        raise ValueError(f"code differs from v4 preregistration: {report['code_mismatch']}")
    freeze._write_new(unlock_path, (report["digest"] + "\n").encode("ascii"))
    return report["digest"]


def main(argv=None):
    cli = argparse.ArgumentParser(description=__doc__)
    commands = cli.add_subparsers(dest="command", required=True)
    for command in ("preregister", "build"):
        parser = commands.add_parser(command)
        parser.add_argument("--spec", required=True)
        parser.add_argument("--out", required=True)
    verify = commands.add_parser("verify").add_mutually_exclusive_group(required=True)
    verify.add_argument("--preregistration")
    verify.add_argument("--frozen")
    unlock = commands.add_parser("unlock")
    unlock.add_argument("--frozen", required=True)
    unlock.add_argument("--out", required=True)
    args = cli.parse_args(argv)
    try:
        if args.command == "verify":
            report = verify_preregistration(args.preregistration) if args.preregistration else verify_frozen(args.frozen)
            print(json.dumps(report, sort_keys=True))
            return int(not report["ok"])
        if args.command == "unlock":
            print(write_unlock(args.frozen, args.out))
        else:
            build = build_preregistration if args.command == "preregister" else build_frozen
            print(build(args.spec, args.out))
    except (OSError, ValueError, KeyError, TypeError) as exc:
        cli.exit(1, f"{exc}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
