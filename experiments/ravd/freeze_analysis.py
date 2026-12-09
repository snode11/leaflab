"""Preregister the analysis_v1 test evaluation matrix and freeze selected checkpoints for unlock.

Subcommands:
  1. preregister --spec <spec.json> --out <prereg_analysis_v1.json>
     Freezes datasets (manifest & test-ID SHA256), code & analysis snapshots, all registered jobs
     with their explicit selection_source ("raw" or "recal"), all paired/interaction contrasts,
     decision rules, statistics settings, and v4 inclusion provenance. Refuses if any test output
     already exists under any run root.
  2. verify --preregistration <path> | --frozen <path>
     Verifies canonical schema, embedded digests, and code/analysis snapshots on disk.
  3. build --spec <build_spec.json> --out <frozen_analysis_v1.json>
     Verifies every preregistered job is completed with matching config.json and run_record.json,
     pins every selected.pt SHA256 (rejecting symlinks and requiring complete coverage), and embeds
     the verified preregistration.
  4. unlock --frozen <frozen_analysis_v1.json> --out <TEST_UNLOCK>
     Verifies code integrity and writes the frozen config SHA256 to TEST_UNLOCK.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
from pathlib import Path

from . import freeze, single_stats, train
from .data.dataset import file_sha256

LABEL = "analysis_v1"
PREREG_SCHEMA = "ravd_analysis_preregistration_v1"
FROZEN_SCHEMA = "ravd_analysis_frozen_config_v1"
DATASETS = ("cub", "aircraft")
CHECKPOINT = "selected.pt"
PILLARS = (
    "P1_efficiency",
    "P2_bn_mismatch",
    "P3_mechanism_divergence",
    "P4_teacher_boundary",
    "V4_confirmation",
)
TIERS = ("primary", "secondary", "reported", "interaction")
DIRECTIONS = ("positive", "negative", "two_sided")
SELECTION_SOURCES = ("raw", "recal")

_REPO_ROOT = Path(__file__).resolve().parents[2]
_ANALYSIS_FILES = (
    "analysis/ravd_replay/analysis_test.py",
    "analysis/ravd_replay/stats_common.py",
    "analysis/ravd_v4/statistics.py",
)

DEFAULT_DECISION_RULES = {
    "positive": {
        "confirmed": "lower_pp > 0 and (min_effect_pp is None or mean_pp >= min_effect_pp)",
        "opposite": "upper_pp < 0",
        "inconclusive": "otherwise",
    },
    "negative": {
        "confirmed": "upper_pp < 0 and (min_effect_pp is None or -mean_pp >= min_effect_pp)",
        "opposite": "lower_pp > 0",
        "inconclusive": "otherwise",
    },
    "two_sided": {
        "confirmed": "lower_pp > 0 or upper_pp < 0",
        "opposite": "none",
        "inconclusive": "lower_pp <= 0 <= upper_pp",
    },
}

_STAT_FIXED = {
    "metric": "macro_recall",
    "n_boot": 20000,
    "image_resampling": "class_stratified",
    "seed_resampling": "paired",
    "shared_indices": True,
    "interval": "percentile",
    "sides": "two_sided",
}


def _raise_walk_error(exc: OSError) -> None:
    raise exc


def _analysis_snapshot() -> dict:
    files = {}
    for rel in _ANALYSIS_FILES:
        path = _REPO_ROOT / rel
        if not path.is_file():
            raise ValueError(f"missing pinned analysis module: {rel}")
        files[rel] = file_sha256(path)
    return {"files": files, "sha256": train._json_sha256(files)}


def verify_code(reg: dict) -> dict:
    stats = reg["statistics"]
    ok, changed, stats_match = freeze._compare_code(reg["code"], stats["script"], stats["script_sha256"])
    analysis_changes = freeze._code_differences(_analysis_snapshot(), reg["analysis_code"])
    stats_ok = (
        stats_match
        and "analysis/ravd_replay/stats_common.py" not in analysis_changes
        and "analysis/ravd_replay/analysis_test.py" not in analysis_changes
    )
    return {
        "ok": ok and not analysis_changes,
        "code_mismatch": sorted(changed + analysis_changes),
        "stats_match": stats_ok,
    }


def require_current_code(reg: dict) -> None:
    report = verify_code(reg)
    if not report["ok"]:
        raise ValueError(f"code or statistics differs from analysis_v1 preregistration: {report['code_mismatch']}")


def interpret_contrast(contrast: dict, mean_pp: float, lower_pp: float, upper_pp: float) -> str:
    """Apply the frozen preregistered decision rule to a bootstrap contrast interval."""
    if not all(math.isfinite(x) for x in (mean_pp, lower_pp, upper_pp)):
        raise ValueError("contrast statistics must be finite")
    if lower_pp > upper_pp:
        raise ValueError("lower_pp must not exceed upper_pp")
    direction = contrast["expected_direction"]
    threshold = contrast.get("min_effect_pp")
    if direction == "positive":
        if lower_pp > 0.0 and (threshold is None or mean_pp >= threshold):
            return "confirmed"
        if upper_pp < 0.0:
            return "opposite"
        return "inconclusive"
    if direction == "negative":
        if upper_pp < 0.0 and (threshold is None or -mean_pp >= threshold):
            return "confirmed"
        if lower_pp > 0.0:
            return "opposite"
        return "inconclusive"
    if direction == "two_sided":
        return "confirmed" if (lower_pp > 0.0 or upper_pp < 0.0) else "inconclusive"
    raise ValueError(f"unsupported expected_direction: {direction!r}")


def _check_no_test_outputs(roots: set[Path]) -> None:
    for root in sorted(roots):
        if not root.exists():
            continue
        if not root.is_dir():
            raise ValueError(f"run root is not a directory: {root}")
        if any(parent in roots for parent in root.parents):
            continue
        for folder, _, files in os.walk(root, onerror=_raise_walk_error):
            for name in files:
                if name.startswith(("test_predictions", "test_metrics")):
                    raise ValueError(f"a test output already exists before preregistration: {Path(folder) / name}")


def _validate_jobs(jobs) -> dict[str, dict]:
    items = freeze._array(jobs, "jobs")
    if not items:
        raise ValueError("jobs must be nonempty")
    by_name: dict[str, dict] = {}
    for index, raw in enumerate(items):
        field = f"jobs[{index}]"
        entry = freeze._object(raw, field, ("group", "arm", "selection_source", "config_sha256", "train_config"))
        freeze._text(entry["group"], f"{field}.group")
        freeze._text(entry["arm"], f"{field}.arm")
        sel = freeze._text(entry["selection_source"], f"{field}.selection_source")
        if sel not in SELECTION_SOURCES:
            raise ValueError(f"{field}.selection_source must be one of {SELECTION_SOURCES}")
        freeze._hex(entry["config_sha256"], f"{field}.config_sha256")
        cfg = train.validate_config(entry["train_config"])
        if cfg["dataset"] not in DATASETS:
            raise ValueError(f"{field}.train_config.dataset must be in {DATASETS}")
        if train.config_sha256(cfg) != entry["config_sha256"]:
            raise ValueError(f"{field}.config_sha256 does not match train_config")
        expected_sel = cfg.get("selection_source", "raw")
        if sel != expected_sel:
            raise ValueError(f"{field}.selection_source ({sel!r}) differs from train_config ({expected_sel!r})")
        name = cfg["run_name"]
        if name in by_name:
            raise ValueError(f"duplicate preregistered run_name: {name}")
        by_name[name] = {
            "group": entry["group"],
            "arm": entry["arm"],
            "selection_source": sel,
            "config_sha256": entry["config_sha256"],
            "train_config": cfg,
        }
    return by_name


def _check_run_list(run_names, field: str, jobs_by_name: dict[str, dict], dataset: str) -> set[int]:
    names = freeze._array(run_names, field)
    if not names:
        raise ValueError(f"{field} must be nonempty")
    seeds: set[int] = set()
    for name in names:
        run_name = freeze._text(name, f"{field} entry")
        if run_name not in jobs_by_name:
            raise ValueError(f"{field} references unregistered run: {run_name}")
        cfg = jobs_by_name[run_name]["train_config"]
        if cfg["dataset"] != dataset:
            raise ValueError(f"{field} run {run_name} has dataset {cfg['dataset']!r}, expected {dataset!r}")
        seed = cfg["seed"]
        if seed in seeds:
            raise ValueError(f"{field} has duplicate seed {seed}")
        seeds.add(seed)
    return seeds


def _validate_contrasts(contrasts, jobs_by_name: dict[str, dict]) -> list[dict]:
    items = freeze._array(contrasts, "contrasts")
    if not items:
        raise ValueError("contrasts must be nonempty")
    seen: set[str] = set()
    for index, raw in enumerate(items):
        field = f"contrasts[{index}]"
        if not isinstance(raw, dict):
            raise ValueError(f"{field} must be a JSON object")
        tier = raw.get("tier")
        if tier not in TIERS:
            raise ValueError(f"{field}.tier must be one of {TIERS}")
        if tier == "interaction":
            keys = ("name", "pillar", "tier", "dataset", "aircraft_a_runs", "aircraft_b_runs",
                    "cub_a_runs", "cub_b_runs", "expected_direction", "confidence", "min_effect_pp")
        else:
            keys = ("name", "pillar", "tier", "dataset", "a_runs", "b_runs",
                    "expected_direction", "confidence", "min_effect_pp")
        entry = freeze._object(raw, field, keys)
        name = freeze._text(entry["name"], f"{field}.name")
        if name in seen:
            raise ValueError(f"duplicate contrast name: {name}")
        seen.add(name)
        if entry["pillar"] not in PILLARS:
            raise ValueError(f"{field}.pillar must be one of {PILLARS}")
        if entry["expected_direction"] not in DIRECTIONS:
            raise ValueError(f"{field}.expected_direction must be one of {DIRECTIONS}")
        conf = entry["confidence"]
        if isinstance(conf, bool) or not isinstance(conf, (int, float)) or not math.isfinite(conf) or not (0.0 < conf < 1.0):
            raise ValueError(f"{field}.confidence must be a finite number in (0, 1)")
        thr = entry["min_effect_pp"]
        if thr is not None:
            if isinstance(thr, bool) or not isinstance(thr, (int, float)) or not math.isfinite(thr) or thr <= 0.0:
                raise ValueError(f"{field}.min_effect_pp must be null or a positive finite number")
        if tier == "interaction":
            freeze._fixed(entry["dataset"], "aircraft_minus_cub", f"{field}.dataset")
            sa_a = _check_run_list(entry["aircraft_a_runs"], f"{field}.aircraft_a_runs", jobs_by_name, "aircraft")
            sa_b = _check_run_list(entry["aircraft_b_runs"], f"{field}.aircraft_b_runs", jobs_by_name, "aircraft")
            sc_a = _check_run_list(entry["cub_a_runs"], f"{field}.cub_a_runs", jobs_by_name, "cub")
            sc_b = _check_run_list(entry["cub_b_runs"], f"{field}.cub_b_runs", jobs_by_name, "cub")
            if not (sa_a == sa_b == sc_a == sc_b):
                raise ValueError(f"{field}: interaction arms must share the exact same seed set")
        else:
            dataset = entry["dataset"]
            if dataset not in DATASETS:
                raise ValueError(f"{field}.dataset must be in {DATASETS}")
            seeds_a = _check_run_list(entry["a_runs"], f"{field}.a_runs", jobs_by_name, dataset)
            seeds_b = _check_run_list(entry["b_runs"], f"{field}.b_runs", jobs_by_name, dataset)
            if seeds_a != seeds_b:
                raise ValueError(f"{field}: a_runs and b_runs must share the exact same seed set")
            if entry["a_runs"] == entry["b_runs"]:
                raise ValueError(f"{field}: a_runs and b_runs must differ")
    return items


def _validate_statistics(stats, code_files: dict[str, str]) -> None:
    expected_keys = (*_STAT_FIXED, "rng_seed", "script", "script_sha256")
    obj = freeze._object(stats, "statistics", expected_keys)
    for k, v in _STAT_FIXED.items():
        freeze._fixed(obj[k], v, f"statistics.{k}")
    freeze._fixed(obj["rng_seed"], single_stats.RNG_SEED, "statistics.rng_seed")
    freeze._fixed(obj["script"], "single_stats.py", "statistics.script")
    freeze._hex(obj["script_sha256"], "statistics.script_sha256")
    if code_files.get("single_stats.py") != obj["script_sha256"]:
        raise ValueError("statistics.script_sha256 does not match code.files['single_stats.py']")


def _validate_v4_inclusion(v4_inc, contrasts: list[dict]) -> None:
    obj = freeze._object(v4_inc, "v4_inclusion", ("included", "v4_preregistration", "note"))
    if type(obj["included"]) is not bool:
        raise ValueError("v4_inclusion.included must be a boolean")
    freeze._text(obj["note"], "v4_inclusion.note")
    ref = obj["v4_preregistration"]
    if ref is not None:
        r = freeze._object(ref, "v4_inclusion.v4_preregistration", ("path", "sha256"))
        freeze._text(r["path"], "v4_inclusion.v4_preregistration.path")
        freeze._hex(r["sha256"], "v4_inclusion.v4_preregistration.sha256")
    has_v4 = any(c["pillar"] == "V4_confirmation" for c in contrasts)
    if obj["included"] and not has_v4:
        raise ValueError("v4_inclusion.included is true but no V4_confirmation contrast is registered")
    if not obj["included"] and has_v4:
        raise ValueError("V4_confirmation contrast registered while v4_inclusion.included is false")


def validate_preregistration(reg: dict) -> dict:
    freeze._object(reg, "analysis_v1 preregistration", (
        "schema", "label", "datasets", "code", "analysis_code", "run_roots",
        "jobs", "contrasts", "decision_rules", "statistics", "v4_inclusion",
    ))
    freeze._fixed(reg["schema"], PREREG_SCHEMA, "schema")
    freeze._fixed(reg["label"], LABEL, "label")
    freeze._object(reg["datasets"], "datasets", DATASETS)
    freeze._validate_datasets(reg["datasets"])
    for field in ("code", "analysis_code"):
        freeze._validate_code(reg[field])
    if not freeze._array(reg["run_roots"], "run_roots"):
        raise ValueError("run_roots must be nonempty")
    for root in reg["run_roots"]:
        freeze._text(root, "run_roots entry")
    jobs_by_name = _validate_jobs(reg["jobs"])
    contrasts = _validate_contrasts(reg["contrasts"], jobs_by_name)
    freeze._fixed(reg["decision_rules"], DEFAULT_DECISION_RULES, "decision_rules")
    _validate_statistics(reg["statistics"], reg["code"]["files"])
    _validate_v4_inclusion(reg["v4_inclusion"], contrasts)
    return reg


def load_preregistration(path) -> tuple[dict, str]:
    return freeze._load_canonical(path, validate_preregistration, "analysis_v1 preregistration")


def verify_preregistration(path) -> dict:
    reg, digest = load_preregistration(path)
    return {"digest": digest, **verify_code(reg)}


def _read_spec(path: Path, required: tuple[str, ...], optional: tuple[str, ...] = ()) -> dict:
    spec = freeze._object(json.loads(path.read_bytes()), "spec")
    req = {"label", *required}
    missing = req - spec.keys()
    extra = spec.keys() - req - set(optional)
    if missing or extra:
        raise ValueError(f"spec: missing {sorted(missing)}, unexpected {sorted(extra)}")
    freeze._fixed(spec["label"], LABEL, "spec.label")
    return spec


def _publish(out_path, record: dict) -> str:
    raw = freeze.canonical_bytes(record)
    freeze._write_new(out_path, raw)
    return hashlib.sha256(raw).hexdigest()


def build_preregistration(spec_path, out_path) -> str:
    path = Path(spec_path).resolve()
    base = path.parent
    spec = _read_spec(path, ("manifests", "run_roots", "jobs", "contrasts", "v4_inclusion"))
    manifests = freeze._object(spec["manifests"], "manifests", DATASETS)
    datasets = {
        d: freeze._dataset_hashes(base / freeze._text(p, f"manifests.{d}"), dataset=d)
        for d, p in manifests.items()
    }
    roots = {(base / freeze._text(p, "run_roots entry")).resolve()
             for p in freeze._array(spec["run_roots"], "run_roots")}
    if not roots:
        raise ValueError("run_roots must be nonempty")
    _check_no_test_outputs(roots)

    jobs = []
    for index, item in enumerate(freeze._array(spec["jobs"], "jobs")):
        field = f"spec.jobs[{index}]"
        entry = freeze._object(item, field, ("group", "arm", "config"))
        cfg_path = (base / freeze._text(entry["config"], f"{field}.config")).resolve()
        cfg = train.validate_config(cfg_path)
        jobs.append({
            "group": freeze._text(entry["group"], f"{field}.group"),
            "arm": freeze._text(entry["arm"], f"{field}.arm"),
            "selection_source": cfg.get("selection_source", "raw"),
            "config_sha256": train.config_sha256(cfg),
            "train_config": cfg,
        })

    v4_raw = freeze._object(spec["v4_inclusion"], "spec.v4_inclusion", ("included", "v4_preregistration", "note"))
    v4_ref = None
    if v4_raw["v4_preregistration"] is not None:
        v4_path = (base / freeze._text(v4_raw["v4_preregistration"], "spec.v4_inclusion.v4_preregistration")).resolve(strict=True)
        if not v4_path.is_file():
            raise ValueError(f"v4 preregistration not found: {v4_path}")
        v4_ref = {"path": str(v4_path), "sha256": file_sha256(v4_path)}
    v4_inc = {"included": v4_raw["included"], "v4_preregistration": v4_ref, "note": v4_raw["note"]}

    code = freeze._code_snapshot()
    analysis_code = _analysis_snapshot()
    statistics = {
        **_STAT_FIXED,
        "rng_seed": single_stats.RNG_SEED,
        "script": "single_stats.py",
        "script_sha256": code["files"]["single_stats.py"],
    }
    record = validate_preregistration({
        "schema": PREREG_SCHEMA,
        "label": LABEL,
        "datasets": datasets,
        "code": code,
        "analysis_code": analysis_code,
        "run_roots": sorted(map(str, roots)),
        "jobs": jobs,
        "contrasts": spec["contrasts"],
        "decision_rules": DEFAULT_DECISION_RULES,
        "statistics": statistics,
        "v4_inclusion": v4_inc,
    })
    return _publish(out_path, record)


def validate_frozen(record: dict) -> dict:
    freeze._object(record, "analysis_v1 frozen config", ("schema", "label", "preregistration", "test_checkpoints"))
    freeze._fixed(record["schema"], FROZEN_SCHEMA, "schema")
    freeze._fixed(record["label"], LABEL, "label")
    ref = freeze._object(record["preregistration"], "preregistration", ("path", "sha256", "record"))
    freeze._text(ref["path"], "preregistration.path")
    reg = validate_preregistration(ref["record"])
    if hashlib.sha256(freeze.canonical_bytes(reg)).hexdigest() != ref["sha256"]:
        raise ValueError("preregistration.sha256 does not match the embedded analysis_v1 preregistration")
    entries = freeze._array(record["test_checkpoints"], "test_checkpoints")
    if not entries:
        raise ValueError("test_checkpoints must be nonempty")
    expected_jobs = {j["train_config"]["run_name"]: j["config_sha256"] for j in reg["jobs"]}
    freeze._validate_checkpoint_entries(entries, expected_jobs)
    names = [e["run_name"] for e in entries]
    if len(set(names)) != len(names):
        raise ValueError("duplicate selected checkpoint for the same run")
    if set(names) != set(expected_jobs):
        missing = sorted(set(expected_jobs) - set(names))
        raise ValueError(f"test_checkpoints must cover every preregistered job; missing: {missing[:5]}")
    for e in entries:
        freeze._fixed(e["checkpoint_name"], CHECKPOINT, "checkpoint_name")
    return record


def _verify_completed_run(run_dir: Path, expected_cfg: dict, expected_digest: str) -> Path:
    cfg_path = run_dir / "config.json"
    rec_path = run_dir / "run_record.json"
    selected = run_dir / CHECKPOINT
    if not cfg_path.is_file() or not rec_path.is_file():
        raise ValueError(f"missing config.json or run_record.json in {run_dir}")
    actual_cfg = train.validate_config(cfg_path)
    if train.config_sha256(actual_cfg) != expected_digest or actual_cfg["run_name"] != expected_cfg["run_name"]:
        raise ValueError(f"run config.json differs from preregistered config: {expected_cfg['run_name']}")
    record = json.loads(rec_path.read_bytes())
    if record.get("status") != "completed":
        raise ValueError(f"run is not completed: {expected_cfg['run_name']} (status={record.get('status')!r})")
    if record.get("config_sha256") != expected_digest:
        raise ValueError(f"run_record.json config_sha256 mismatch: {expected_cfg['run_name']}")
    sel_epoch = record.get("selected_epoch")
    if type(sel_epoch) is not int or sel_epoch < 1:
        raise ValueError(f"invalid selected_epoch in run_record.json: {expected_cfg['run_name']}")
    if selected.is_symlink() or not selected.is_file():
        raise ValueError(f"selected.pt must be a regular non-symlink file: {selected}")
    if selected.resolve(strict=True) != run_dir.resolve() / CHECKPOINT:
        raise ValueError(f"selected.pt resolved outside its run directory: {selected}")
    return selected


def build_frozen(spec_path, out_path) -> str:
    path = Path(spec_path).resolve()
    base = path.parent
    spec = _read_spec(path, ("preregistration", "run_dirs"))
    prereg_path = (base / freeze._text(spec["preregistration"], "preregistration")).resolve(strict=True)
    reg, prereg_digest = load_preregistration(prereg_path)
    require_current_code(reg)

    run_dirs_map = freeze._object(spec["run_dirs"], "run_dirs")
    expected_jobs = {j["train_config"]["run_name"]: j for j in reg["jobs"]}
    if set(run_dirs_map.keys()) != set(expected_jobs.keys()):
        missing = sorted(set(expected_jobs) - set(run_dirs_map))
        extra = sorted(set(run_dirs_map) - set(expected_jobs))
        raise ValueError(f"run_dirs must match all preregistered jobs (missing={missing[:5]}, extra={extra[:5]})")

    entries = []
    for run_name in sorted(expected_jobs):
        job = expected_jobs[run_name]
        run_dir = (base / freeze._text(run_dirs_map[run_name], f"run_dirs.{run_name}")).resolve()
        selected = _verify_completed_run(run_dir, job["train_config"], job["config_sha256"])
        entries.append({
            "run_name": run_name,
            "config_sha256": job["config_sha256"],
            "checkpoint_name": CHECKPOINT,
            "checkpoint_sha256": file_sha256(selected),
        })

    require_current_code(reg)
    if file_sha256(prereg_path) != prereg_digest:
        raise ValueError("analysis_v1 preregistration changed while freezing checkpoints")
    record = validate_frozen({
        "schema": FROZEN_SCHEMA,
        "label": LABEL,
        "preregistration": {"path": str(prereg_path), "sha256": prereg_digest, "record": reg},
        "test_checkpoints": entries,
    })
    return _publish(out_path, record)


def load_frozen(path) -> tuple[dict, str]:
    return freeze._load_canonical(path, validate_frozen, "analysis_v1 frozen config")


def verify_frozen(path, *, expected_sha256: str | None = None) -> dict:
    record, digest = load_frozen(path)
    if expected_sha256 is not None and digest != expected_sha256:
        raise ValueError("analysis_v1 frozen config SHA256 changed during test authorization")
    return {"digest": digest, **verify_code(record["preregistration"]["record"])}


def write_unlock(frozen_path, unlock_path) -> str:
    report = verify_frozen(frozen_path)
    if not report["ok"]:
        raise ValueError(f"code differs from analysis_v1 preregistration: {report['code_mismatch']}")
    freeze._write_new(unlock_path, (report["digest"] + "\n").encode("ascii"))
    return report["digest"]


def main(argv=None) -> int:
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
            fn = build_preregistration if args.command == "preregister" else build_frozen
            print(fn(args.spec, args.out))
    except (OSError, ValueError, KeyError, TypeError) as exc:
        cli.exit(1, f"{exc}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
