"""Build and verify immutable RAVD experiment configurations and test unlock files.

Labels v0, v1 and v2 use the ``ravd_frozen_config_v1`` schema. Label v3 is the single-image
confirmation of the new research plan (step 3 and its statistics section) and has two records.

**Preregistration** (``ravd_single_preregistration_v1``, ``preregister --spec --out``) is written before
any step-3 queue is generated and holds no checkpoint:

- ``datasets``: manifest and test-ID digests; ``code``: the code snapshot.
- ``run_roots`` and ``audits``: the run roots that were checked and the two audit files (path and digest).
  Building is refused when any Aircraft run or any run with a confirmation seed already has a
  ``history.json`` or a prediction file under a run root, when any test prediction or test metrics file
  (``test_predictions*.npz``, ``test_metrics*.json``) exists there, when a run in a root has results but
  no readable ``config.json``, or when a job writes outside the run roots.
- ``methods``: roles ``main``, ``comparator``, ``fixed_mismatch`` and ``cross_image_donor``; when the main
  method is edge ranking (``edge_rank`` or ``replay_edge_rank``) also ``direct_region_ranking`` and
  ``same_strip_ranking``. Each role has ``name`` and ``config``. ``main`` and ``comparator`` come from the
  audits: the main method is ``cstar_audit.main_candidate`` and must be the candidate that
  ``step2_audit.selected_method`` selected; the comparator C* is the selected candidate of
  ``cstar_audit.cstar``, which must hold the highest mean validation macro recall among the baselines.
  Their ``config`` is ``{method, coef_a, coef_b, method_params}`` and must agree across every audited
  seed and with the step-2 audit. Their ``coefficients`` give, for every coefficient with a multiplier in
  ``method_params`` (``coef_a``: ``scale_multiplier``, ``coef_b``: ``rank_scale_multiplier``), the value,
  the multiplier 0.25 and the calibration file (path, digest, method, ratio); the value must equal
  ratio × 0.25 and the calibration digest must equal the audited input digest of every seed.
- ``primary_family`` (H1): main − C* on ``cub`` and on ``aircraft``.
- ``secondary_family`` (H2): main − fixed mismatch and main − cross-image donor on ``cub``, plus main −
  direct region ranking and main − same-strip ranking when the main method is edge ranking.
  Comparison entries are ``{"name", "a", "b", "dataset"}``; ``a`` and ``b`` are method names.
  Each control role's ``config.method`` is fixed: ``fixed_mismatch`` is ``control_rank_vfixed``,
  ``cross_image_donor`` is ``control_cross_image_donor``, ``direct_region_ranking`` is the main method
  with the region readout (``region_rank`` or ``replay_region_rank``) and ``same_strip_ranking`` is
  ``control_strip_rank``; each of these methods must be trained by a job on ``cub``.
- ``jobs``: every job configuration listed by the spec, validated by ``train.validate_config``, all with
  confirmation seeds and without ``wall_clock_limit_seconds``. Standard jobs train ``time_limit.epochs``
  (20) epochs; strong-recipe jobs are left to ``train.validate_config``.
- ``wall_clock``: the rule only. A wall-clock job trains 200 epochs with seed 101, 211 or 307; its limit
  is ``train.training_wall_seconds`` of the standard main-method job with the same dataset, student,
  seed and teacher cache, which must be unique in ``jobs``.
- ``seeds``: 101, 211, 307, 401, 503.
- ``statistics``: every setting of the confirmatory analysis written out (see ``_V3_STAT_FIXED``), with
  the statistics script path and its code-snapshot digest. ``rng_seed`` must equal
  ``single_stats.RNG_SEED``, the seed the statistics command line always uses.

``verify_preregistration(path)`` reports ``ok``, ``code_mismatch``, ``digest`` and ``stats_match``.

**Test unlock** (label v3, ``ravd_single_frozen_config_v1``, ``build --spec --out``) names the
preregistration file. It embeds the preregistration with its digest, copies its methods, families,
seeds, time limit, wall-clock rule and statistics, and is refused when the manifests, jobs or code
snapshot differ from it. After preregistration neither training nor statistics code may change; a code
change requires a new preregistration (the error lists the changed files). Jobs must be the preregistered jobs; wall-clock jobs may add only
``wall_clock_limit_seconds``, which must equal the value measured on the reference main-method run.
``test_checkpoints`` must be nonempty, come from confirmation seeds and name only ``selected.pt``.

The code snapshot, ``verify_frozen`` and the TEST_UNLOCK file work the same way for every label.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
from pathlib import Path, PurePosixPath
import re
from tempfile import NamedTemporaryFile

from . import single_step3, single_stats, train
from .data.dataset import file_sha256


_SCHEMA = "ravd_frozen_config_v1"
_CODE_ROOT = Path(__file__).resolve().parent
_STAT_FIELDS = ("n_boot", "rng_seed", "alpha", "tost_margin_pp", "mean_threshold_pp", "required_positive")

_SCHEMA_V3 = "ravd_single_frozen_config_v1"
_SCHEMA_PREREG = "ravd_single_preregistration_v1"
# Fields the test unlock copies from the preregistration and must keep unchanged.
_V3_SHARED = ("selection_rules", "methods", "primary_family", "secondary_family", "seeds", "time_limit",
              "wall_clock", "statistics")
_V3_FIELDS = ("schema", "label", "preregistration", "datasets", "code", "jobs", *_V3_SHARED, "test_checkpoints")
_V3_SPEC_FIELDS = ("label", "preregistration", "manifests", "job_configs", "test_checkpoints")
_V3_SPEC_OPTIONAL = tuple(key for key in _V3_SHARED if key != "wall_clock")
_PREREG_FIELDS = ("schema", "label", "datasets", "code", "run_roots", "audits", "jobs", *_V3_SHARED)
_PREREG_SPEC_FIELDS = ("label", "manifests", "run_roots", "audits", "calibration", "job_configs",
                       *(key for key in _V3_SHARED if key != "wall_clock"))
_V3_SEEDS = (101, 211, 307, 401, 503)
_V3_EPOCHS = 20
_V3_WALL_CLOCK = {
    "epochs": 200,
    "seeds": [101, 211, 307],
    "limit": "train.training_wall_seconds",
    "reference": {"role": "main", "match": ["dataset", "student_backbone", "seed", "teacher_global_cache"],
                  "epochs": "time_limit.epochs"},
}
_V3_EDGE_METHODS = ("edge_rank", "replay_edge_rank")
_V3_CONTROL_ROLES = ("fixed_mismatch", "cross_image_donor")
_V3_EDGE_ROLES = ("direct_region_ranking", "same_strip_ranking")
_V3_AUDITED_ROLES = ("main", "comparator")
# Method each H2 control role trains: the two label controls keep the main readout; for an edge-ranking
# main method, direct region ranking is the same method with the region readout.
_V3_ROLE_METHODS = {"fixed_mismatch": lambda main: single_step3.RANK_VFIXED,
                    "cross_image_donor": lambda main: single_step3.DONOR_CONTROL,
                    "direct_region_ranking": lambda main: main.replace("edge_rank", "region_rank"),
                    "same_strip_ranking": lambda main: single_step3.STRIP_CONTROL}
# The only checkpoint a v3 test unlock names: the epoch chosen by the validation selection rule.
_V3_TEST_CHECKPOINT = "selected.pt"
_V3_STEP2_MAIN = ("single_forward", "replay_combo")
# Coefficient -> (multiplier in method_params, audited input path key); every calibrated coefficient
# is the calibration ratio times this fixed multiplier.
_V3_COEFFICIENTS = {"coef_a": ("scale_multiplier", "gradient_scale_path"),
                    "coef_b": ("rank_scale_multiplier", "rank_gradient_scale_path")}
_V3_MULTIPLIER = 0.25
_TEST_OUTPUT = re.compile(r"test_predictions.*\.npz|test_metrics.*\.json")
_V3_H1_DATASETS = ("cub", "aircraft")
_V3_H2_DATASET = "cub"
# Settings the plan fixes for the confirmatory analysis. n_boot applies to each formal dataset;
# all methods share one set of resampling indices; intervals are two-sided percentile intervals at
# confidence 1 - familywise_alpha / family size (Bonferroni within each family).
_V3_STAT_FIXED = {
    "metric": "macro_recall",
    "n_boot": 20000,
    "image_resampling": "class_stratified",
    "seed_resampling": "paired",
    "shared_indices": True,
    "interval": "percentile",
    "sides": "two_sided",
    "familywise_alpha": 0.05,
    "correction": "bonferroni",
}
# H1 passes only with both lower bounds > 0 and both point estimates >= min_effect_pp;
# H2 is tested only after H1 passes.
_V3_H1_MIN_EFFECT_PP = 0.5
# Supplementary interval: the five trained models stay fixed and only images are resampled.
_V3_FIXED_MODELS = {"image_resampling": "class_stratified", "seed_resampling": "none"}
_V3_STAT_FIELDS = (*_V3_STAT_FIXED, "rng_seed", "h1", "h2", "fixed_models_interval", "script", "script_sha256")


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


def _validate_datasets(datasets):
    for name, dataset in _object(datasets, "datasets").items():
        _text(name, "datasets key")
        field = f"datasets[{name!r}]"
        _object(dataset, field, ("manifest_sha256", "test_ids_sha256"))
        for key, digest in dataset.items():
            _hex(digest, f"{field}.{key}")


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
    _validate_checkpoint_entries(checkpoints, jobs)


def _validate_checkpoint_entries(checkpoints, jobs):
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
    if isinstance(obj, dict) and obj.get("label") == "analysis_v1":
        from . import freeze_analysis

        return freeze_analysis.validate_frozen(obj)
    if isinstance(obj, dict) and obj.get("label") == "v4":
        from . import freeze_v4

        return freeze_v4.validate_frozen(obj)
    if isinstance(obj, dict) and obj.get("label") == "v3":
        return _validate_v3(obj)
    _object(obj, "frozen config", ("schema", "label", "datasets", "code", "jobs", "selection_rules",
                                   "primary_family", "statistics", "test_checkpoints"))
    if obj["schema"] != _SCHEMA:
        raise ValueError(f"schema must be {_SCHEMA}")
    label = obj["label"]
    if label not in ("v0", "v1", "v2"):
        raise ValueError("label must be v0, v1 or v2")
    _validate_datasets(obj["datasets"])
    _validate_code(obj["code"])
    jobs = _validate_jobs(obj["jobs"])
    _json_object(obj["selection_rules"], "selection_rules")
    _validate_family(obj["primary_family"], label)
    _validate_statistics(obj["statistics"], obj["code"]["files"])
    _validate_checkpoints(obj["test_checkpoints"], label, jobs)
    return obj


def _stats_script(frozen):
    """Return the statistics script path and the digest recorded for it."""
    stats = frozen["statistics"]
    if frozen["label"] == "v3":
        return stats["script"], stats["script_sha256"]
    return "stats.py", stats["stats_sha256"]


def _fixed(value, expected, field):
    if type(value) is not type(expected) or value != expected:
        raise ValueError(f"{field} must be {expected!r}")


def _confidence(value, expected, field):
    if type(value) is not float or not math.isclose(value, expected, rel_tol=0, abs_tol=1e-12):
        raise ValueError(f"{field} must be {expected!r} (two-sided Bonferroni over the family)")


def _v3_roles(edge):
    return (*_V3_AUDITED_ROLES, *_V3_CONTROL_ROLES, *(_V3_EDGE_ROLES if edge else ()))


def _calibration_method(method, coefficient):
    """Method recorded in the calibration file behind a coefficient (a replay combination reuses
    the replay calibration for coef_a and the ranking calibration for coef_b)."""
    if coefficient == "coef_b":
        return method.removeprefix("replay_")
    return "crop_replay" if method.startswith("replay_") else method


def _calibrated_keys(params):
    return [key for key, (multiplier, _) in _V3_COEFFICIENTS.items() if multiplier in params]


def _number(value, field, *, positive=False):
    if type(value) not in (int, float) or not math.isfinite(value) or (positive and value <= 0):
        raise ValueError(f"{field} must be a finite {'positive ' if positive else ''}number")
    return value


def _validate_audited_role(entry, field):
    config = _object(entry["config"], f"{field}.config", ("method", "coef_a", "coef_b", "method_params"))
    method = _text(config["method"], f"{field}.config.method")
    for key in _V3_COEFFICIENTS:
        _number(config[key], f"{field}.config.{key}")
    params = _object(config["method_params"], f"{field}.config.method_params")
    keys = _calibrated_keys(params)
    coefficients = _object(entry["coefficients"], f"{field}.coefficients", keys)
    for key in keys:
        item_field = f"{field}.coefficients.{key}"
        item = _object(coefficients[key], item_field, ("value", "multiplier", "calibration"))
        _fixed(item["multiplier"], _V3_MULTIPLIER, f"{item_field}.multiplier")
        multiplier_key = _V3_COEFFICIENTS[key][0]
        _fixed(params[multiplier_key], _V3_MULTIPLIER, f"{field}.config.method_params.{multiplier_key}")
        calibration = _object(item["calibration"], f"{item_field}.calibration", ("path", "sha256", "method", "ratio"))
        _text(calibration["path"], f"{item_field}.calibration.path")
        _hex(calibration["sha256"], f"{item_field}.calibration.sha256")
        _fixed(calibration["method"], _calibration_method(method, key), f"{item_field}.calibration.method")
        ratio = _number(calibration["ratio"], f"{item_field}.calibration.ratio", positive=True)
        value = _number(item["value"], f"{item_field}.value")
        if value != config[key] or value != ratio * _V3_MULTIPLIER:
            raise ValueError(f"{item_field}: {key} must equal the calibration ratio × {_V3_MULTIPLIER}")


def _validate_v3_methods(methods):
    _object(methods, "methods")
    main = _object(methods.get("main"), "methods.main")
    edge = _object(main.get("config"), "methods.main.config").get("method") in _V3_EDGE_METHODS
    roles = _v3_roles(edge)
    _object(methods, "methods", roles)
    names = {}
    for role in roles:
        field = f"methods.{role}"
        keys = ("name", "config", *(("coefficients",) if role in _V3_AUDITED_ROLES else ()),
                *(("edge_ranking",) if role == "main" else ()))
        entry = _object(methods[role], field, keys)
        name = _text(entry["name"], f"{field}.name")
        if name in names.values():
            raise ValueError(f"{field}.name duplicates another method")
        names[role] = name
        _json_object(entry["config"], f"{field}.config")
        if not entry["config"]:
            raise ValueError(f"{field}.config must not be empty")
        if role in _V3_AUDITED_ROLES:
            _validate_audited_role(entry, field)
        else:
            _fixed(entry["config"].get("method"), _V3_ROLE_METHODS[role](main["config"]["method"]),
                   f"{field}.config.method")
    if type(main["edge_ranking"]) is not bool or main["edge_ranking"] != edge:
        raise ValueError(f"methods.main.edge_ranking must be {str(edge).lower()} for method "
                         f"{main['config']['method']!r}")
    return names, edge


def _validate_v3_family(family, field, expected, datasets, seen, *, axes=("a", "b", "dataset")):
    """Check the registered comparison coordinates and unique names, in any order."""
    _array(family, field)
    if len(family) != len(expected):
        raise ValueError(f"{field} must contain exactly {len(expected)} comparisons")
    found = []
    for i, pair in enumerate(family):
        entry = f"{field}[{i}]"
        _object(pair, entry, ("name", *axes))
        for key in ("name", *axes):
            _text(pair[key], f"{entry}.{key}")
        if pair["name"] in seen:
            raise ValueError(f"{entry}.name must be unique across both families")
        seen.add(pair["name"])
        if pair["dataset"] not in datasets:
            raise ValueError(f"{entry}.dataset {pair['dataset']!r} is missing from datasets")
        found.append(tuple(pair[key] for key in axes))
    if sorted(found) != sorted(expected):
        raise ValueError(f"{field} must list exactly {sorted(expected)} as ({', '.join(axes)})")


def _validate_v3_statistics(stats, files, primary_size, secondary_size):
    _object(stats, "statistics", _V3_STAT_FIELDS)
    for key, expected in _V3_STAT_FIXED.items():
        _fixed(stats[key], expected, f"statistics.{key}")
    # single_stats runs every analysis with its own RNG_SEED, so the record must name that seed.
    _fixed(stats["rng_seed"], single_stats.RNG_SEED, "statistics.rng_seed")
    alpha = _V3_STAT_FIXED["familywise_alpha"]
    h1 = _object(stats["h1"], "statistics.h1", ("confidence", "min_effect_pp"))
    _confidence(h1["confidence"], 1 - alpha / primary_size, "statistics.h1.confidence")
    _fixed(h1["min_effect_pp"], _V3_H1_MIN_EFFECT_PP, "statistics.h1.min_effect_pp")
    h2 = _object(stats["h2"], "statistics.h2", ("confidence", "requires"))
    _confidence(h2["confidence"], 1 - alpha / secondary_size, "statistics.h2.confidence")
    _fixed(h2["requires"], "h1", "statistics.h2.requires")
    _object(stats["fixed_models_interval"], "statistics.fixed_models_interval", _V3_FIXED_MODELS)
    for key, expected in _V3_FIXED_MODELS.items():
        _fixed(stats["fixed_models_interval"][key], expected, f"statistics.fixed_models_interval.{key}")
    script = _text(stats["script"], "statistics.script")
    if script not in files:
        raise ValueError(f"statistics.script {script!r} is not in code.files")
    _hex(stats["script_sha256"], "statistics.script_sha256")
    if stats["script_sha256"] != files[script]:
        raise ValueError(f"statistics.script_sha256 does not match code.files[{script!r}]")


def _strong(config):
    return config.get("recipe") == "strong"


def _is_wall_clock(config):
    return not _strong(config) and config["epochs"] == _V3_WALL_CLOCK["epochs"]


def _wall_clock_reference(configs, wall, main_method):
    """The unique standard main-method job matching a wall-clock job under the preregistered rule."""
    match = _V3_WALL_CLOCK["reference"]["match"]
    found = [c for c in configs if c["method"] == main_method and not _strong(c) and train.WALL_CLOCK_LIMIT not in c
             and c["epochs"] == _V3_EPOCHS and all(c.get(k) == wall.get(k) for k in match)]
    if len(found) != 1:
        raise ValueError(f"wall-clock job {wall['run_name']!r} needs exactly one {main_method!r} job with the same "
                         f"{', '.join(match)} and {_V3_EPOCHS} epochs; found {len(found)}")
    return found[0]


def _validate_prereg_jobs(jobs, main_method):
    if not jobs:
        raise ValueError("jobs must not be empty")
    configs = [job["train_config"] for job in jobs]
    for i, config in enumerate(configs):
        field = f"jobs[{i}].train_config"
        if train.WALL_CLOCK_LIMIT in config:
            raise ValueError(f"{field} must omit {train.WALL_CLOCK_LIMIT}; the preregistration records the rule only")
        if config["seed"] not in _V3_SEEDS:
            raise ValueError(f"{field}.seed must be one of the confirmation seeds {list(_V3_SEEDS)}")
        if _strong(config):
            continue
        if _is_wall_clock(config):
            if config["seed"] not in _V3_WALL_CLOCK["seeds"]:
                raise ValueError(f"{field}.seed must be one of the wall-clock seeds {_V3_WALL_CLOCK['seeds']}")
            _wall_clock_reference(configs, config, main_method)
        elif config["epochs"] != _V3_EPOCHS:
            raise ValueError(f"{field}.epochs must be {_V3_EPOCHS} (or {_V3_WALL_CLOCK['epochs']} for wall-clock jobs)")


def _check_control_jobs(methods, jobs):
    """Every H2 control method is trained by a frozen job on the H2 dataset."""
    trained = {(job["train_config"]["method"], job["train_config"]["dataset"]) for job in jobs}
    for role in methods.keys() - set(_V3_AUDITED_ROLES):
        method = methods[role]["config"]["method"]
        if (method, _V3_H2_DATASET) not in trained:
            raise ValueError(f"methods.{role}: no frozen job trains {method!r} on {_V3_H2_DATASET!r}")


def _validate_v3_plan(obj):
    """Methods, families, seeds, time limit, wall-clock rule and statistics shared by both v3 records."""
    names, edge = _validate_v3_methods(obj["methods"])
    seen = set()
    primary = [(names["main"], names["comparator"], dataset) for dataset in _V3_H1_DATASETS]
    _validate_v3_family(obj["primary_family"], "primary_family", primary, obj["datasets"], seen)
    controls = (*_V3_CONTROL_ROLES, *(_V3_EDGE_ROLES if edge else ()))
    secondary = [(names["main"], names[role], _V3_H2_DATASET) for role in controls]
    _validate_v3_family(obj["secondary_family"], "secondary_family", secondary, obj["datasets"], seen)
    seeds = _array(obj["seeds"], "seeds")
    if len(seeds) != len(_V3_SEEDS) or any(type(s) is not int or s != e for s, e in zip(seeds, _V3_SEEDS)):
        raise ValueError(f"seeds must be {list(_V3_SEEDS)}")
    limit = _object(obj["time_limit"], "time_limit", ("epochs",))
    _fixed(limit["epochs"], _V3_EPOCHS, "time_limit.epochs")
    if canonical_bytes(obj["wall_clock"]) != canonical_bytes(_V3_WALL_CLOCK):
        raise ValueError(f"wall_clock must be {_V3_WALL_CLOCK!r}")
    _validate_v3_statistics(obj["statistics"], obj["code"]["files"], len(primary), len(secondary))


def validate_preregistration(obj) -> dict:
    """Validate a v3 preregistration record independently of the code currently on disk."""
    _object(obj, "preregistration", _PREREG_FIELDS)
    if obj["schema"] != _SCHEMA_PREREG:
        raise ValueError(f"schema must be {_SCHEMA_PREREG}")
    _fixed(obj["label"], "v3", "label")
    _validate_datasets(obj["datasets"])
    _validate_code(obj["code"])
    roots = _array(obj["run_roots"], "run_roots")
    if not roots:
        raise ValueError("run_roots must not be empty")
    for i, root in enumerate(roots):
        _text(root, f"run_roots[{i}]")
    audits = _object(obj["audits"], "audits", ("cstar", "step2"))
    for name, audit in audits.items():
        _object(audit, f"audits.{name}", ("path", "sha256"))
        _text(audit["path"], f"audits.{name}.path")
        _hex(audit["sha256"], f"audits.{name}.sha256")
    _validate_jobs(obj["jobs"])
    _json_object(obj["selection_rules"], "selection_rules")
    _validate_v3_plan(obj)
    _validate_prereg_jobs(obj["jobs"], obj["methods"]["main"]["config"]["method"])
    _check_control_jobs(obj["methods"], obj["jobs"])
    return obj


def _check_unlock_jobs(jobs, prereg_jobs):
    """Unlock jobs are the preregistered jobs; wall-clock jobs add only their limit."""
    before = {job["train_config"]["run_name"]: job["train_config"] for job in prereg_jobs}
    after = {job["train_config"]["run_name"]: job["train_config"] for job in jobs}
    missing, extra = before.keys() - after.keys(), after.keys() - before.keys()
    if missing or extra:
        raise ValueError(f"jobs differ from the preregistration: missing {sorted(missing)}, unexpected {sorted(extra)}")
    for name, config in after.items():
        expected = before[name]
        if _is_wall_clock(expected):
            if train.WALL_CLOCK_LIMIT not in config:
                raise ValueError(f"wall-clock job {name!r} must set {train.WALL_CLOCK_LIMIT}")
            config = {k: v for k, v in config.items() if k != train.WALL_CLOCK_LIMIT}
        if train.config_sha256(config) != train.config_sha256(expected):
            raise ValueError(f"job {name!r} differs from the preregistered configuration")


def _code_differences(code, recorded):
    files, before = code["files"], recorded["files"]
    return sorted(name for name in files.keys() | before.keys() if files.get(name) != before.get(name))


def _check_code_unchanged(code, recorded):
    """Training and statistics code may not change after preregistration."""
    changed = _code_differences(code, recorded)
    if changed or code["sha256"] != recorded["sha256"]:
        raise ValueError(f"code differs from the preregistration: {changed}; preregister again after a code change")


def _validate_v3(obj):
    _object(obj, "frozen config", _V3_FIELDS)
    if obj["schema"] != _SCHEMA_V3:
        raise ValueError(f"schema must be {_SCHEMA_V3} for label v3")
    reference = _object(obj["preregistration"], "preregistration", ("sha256", "record"))
    _hex(reference["sha256"], "preregistration.sha256")
    prereg = validate_preregistration(reference["record"])
    if hashlib.sha256(canonical_bytes(prereg)).hexdigest() != reference["sha256"]:
        raise ValueError("preregistration.sha256 does not match the embedded preregistration")
    _validate_datasets(obj["datasets"])
    if canonical_bytes(obj["datasets"]) != canonical_bytes(prereg["datasets"]):
        raise ValueError("datasets differ from the preregistration")
    _validate_code(obj["code"])
    _check_code_unchanged(obj["code"], prereg["code"])
    jobs = _validate_jobs(obj["jobs"])
    _check_unlock_jobs(obj["jobs"], prereg["jobs"])
    for key in _V3_SHARED:
        if canonical_bytes(obj[key]) != canonical_bytes(prereg[key]):
            raise ValueError(f"{key} differs from the preregistration")
    script = obj["statistics"]["script"]
    if obj["code"]["files"].get(script) != obj["statistics"]["script_sha256"]:
        raise ValueError(f"statistics.script_sha256 does not match code.files[{script!r}]")
    checkpoints = _array(obj["test_checkpoints"], "test_checkpoints")
    if not checkpoints:
        raise ValueError("test_checkpoints must be nonempty for v3")
    _validate_checkpoint_entries(checkpoints, jobs)
    job_seeds = {job["train_config"]["run_name"]: job["train_config"]["seed"] for job in obj["jobs"]}
    for i, entry in enumerate(checkpoints):
        if job_seeds[entry["run_name"]] not in _V3_SEEDS:
            raise ValueError(f"test_checkpoints[{i}] must come from a job trained with one of the seeds")
        _fixed(entry["checkpoint_name"], _V3_TEST_CHECKPOINT, f"test_checkpoints[{i}].checkpoint_name")
    return obj


def _load_canonical(path, validate, kind):
    raw = Path(path).read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    obj = validate(json.loads(raw.decode("utf-8")))
    if raw != canonical_bytes(obj):
        raise ValueError(f"{kind} must use canonical UTF-8 JSON bytes")
    return obj, digest


def load_frozen(path) -> tuple[dict, str]:
    return _load_canonical(path, validate_frozen, "frozen config")


def load_preregistration(path) -> tuple[dict, str]:
    return _load_canonical(path, validate_preregistration, "preregistration")


def _write_new(path, raw):
    """Publish complete bytes with an exclusive destination, including under concurrent writers."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent) as temp:
        temp.write(raw)
        temp.flush()
        os.link(temp.name, path)


def _read_config(path):
    """A validated job configuration, still holding output_dir."""
    config = _object(json.loads(path.read_text(encoding="utf-8")), str(path))
    try:
        return train.validate_config({"output_dir": ".", **config})
    except (ValueError, TypeError, OverflowError) as exc:
        raise ValueError(f"job config {path}: {exc}") from exc


def _job_entry(config):
    return {"train_config": {k: v for k, v in config.items() if k != "output_dir"},
            "config_sha256": train.config_sha256(config)}


def _read_job(path):
    return _job_entry(_read_config(path))


def _dataset_hashes(path, *, dataset=None):
    raw = path.read_bytes()
    try:
        manifest = json.loads(raw.decode("utf-8"))
        if dataset is not None and (manifest["schema"] != "ravd_split_manifest_v1" or manifest["dataset"] != dataset):
            raise ValueError(f"expected a split manifest for {dataset}")
        records = _array(manifest["records"], "records")
        ids_digest = test_ids_sha256(row["image_id"] for row in records if row["split"] == "test")
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError(f"manifest {path}: {exc}") from exc
    return {"manifest_sha256": hashlib.sha256(raw).hexdigest(), "test_ids_sha256": ids_digest}


def _spec_datasets(spec, base):
    manifests = _object(spec["manifests"], "manifests")
    return {name: _dataset_hashes(base / _text(path, f"manifests[{name!r}]")) for name, path in manifests.items()}


def _spec_configs(spec, base):
    return [_read_config(base / _text(path, f"job_configs[{i}]"))
            for i, path in enumerate(_array(spec["job_configs"], "job_configs"))]


def _spec_checkpoints(spec, base):
    checkpoints = []
    for i, entry in enumerate(_array(spec["test_checkpoints"], "test_checkpoints")):
        field = f"test_checkpoints[{i}]"
        _object(entry, field, ("config", "checkpoint"))
        job = _read_job(base / _text(entry["config"], f"{field}.config"))
        path = base / _text(entry["checkpoint"], f"{field}.checkpoint")
        checkpoints.append({"run_name": job["train_config"]["run_name"], "config_sha256": job["config_sha256"],
                            "checkpoint_name": path.name, "checkpoint_sha256": file_sha256(path)})
    return checkpoints


def _check_not_run(roots):
    """Refuse when results exist that the preregistration must precede."""
    for root in roots:
        for path in sorted(root.rglob("*")):
            if not path.is_file():
                continue
            name = path.name
            if _TEST_OUTPUT.fullmatch(name):
                raise ValueError(f"a test output already exists: {path}")
            if name != "history.json" and not (name.endswith(".npz") and "predictions" in name):
                continue
            try:
                config = json.loads((path.parent / "config.json").read_text(encoding="utf-8"))
                dataset, seed = config["dataset"], config["seed"]
            except (OSError, ValueError, KeyError, TypeError) as exc:
                raise ValueError(f"{path} has no readable config.json naming its dataset and seed") from exc
            if dataset == "aircraft":
                raise ValueError(f"an Aircraft run already has results: {path}")
            if type(seed) is int and seed in _V3_SEEDS:
                raise ValueError(f"a run with confirmation seed {seed} already has results: {path}")


def _audit_role(groups, name, seeds, field):
    """The configuration shared by every audited seed of one candidate."""
    rows = _array(groups.get(name), f"{field}.groups[{name!r}]")
    if not rows:
        raise ValueError(f"{field}.groups[{name!r}] must not be empty")
    configs = []
    for i, row in enumerate(rows):
        row_field = f"{field}.groups[{name!r}][{i}]"
        _object(row, row_field)
        missing = {"seed", "method", "coef_a", "method_params", "config_sha256", "input_sha256"} - row.keys()
        if missing:
            raise ValueError(f"{row_field}: missing {sorted(missing)}")
        configs.append({"method": row["method"], "coef_a": row["coef_a"], "coef_b": row.get("coef_b", 0),
                        "method_params": row["method_params"]})
    if any(canonical_bytes(c) != canonical_bytes(configs[0]) for c in configs):
        raise ValueError(f"{field}.groups[{name!r}] records disagree on method, coefficients or method_params")
    if sorted(row["seed"] for row in rows) != sorted(seeds):
        raise ValueError(f"{field}.groups[{name!r}] seeds differ from {field}.seeds")
    return configs[0], rows


def _match_step2(step2, method, name, config, field):
    entry = _object(step2["methods"].get(method), f"step2 audit methods[{method!r}]")
    if entry.get("selected_candidate") != name:
        raise ValueError(f"{field}: step2 audit selected {entry.get('selected_candidate')!r} for {method!r}, "
                         f"cstar audit gives {name!r}")
    for key in ("coef_a", "coef_b", "method_params"):
        if key not in entry or canonical_bytes(entry[key]) != canonical_bytes(config[key]):
            raise ValueError(f"{field}: {key} differs between the step2 and cstar audits")


def _audited_methods(spec_methods, calibration, cstar, step2, base):
    """Main method and C* read from the two audits, cross-checked, with their calibration files."""
    cstar = _object(cstar, "cstar audit")
    missing = {"seeds", "groups", "main_candidate", "baselines", "cstar"} - cstar.keys()
    if missing:
        raise ValueError(f"cstar audit: missing {sorted(missing)}")
    step2 = _object(step2, "step2 audit")
    missing = {"methods", "main_method", "selected_method"} - step2.keys()
    if missing:
        raise ValueError(f"step2 audit: missing {sorted(missing)}")
    _object(step2["methods"], "step2 audit methods")
    if step2["main_method"] not in _V3_STEP2_MAIN or not isinstance(step2["selected_method"], str):
        raise ValueError("step2 audit selected no main method; step 3 does not run")
    groups = _object(cstar["groups"], "cstar audit groups")
    baselines = _object(cstar["baselines"], "cstar audit baselines")
    winner = _text(cstar["cstar"], "cstar audit cstar")
    means = {m: _number(_object(b, f"cstar audit baselines[{m!r}]").get("mean_macro_recall"),
                        f"cstar audit baselines[{m!r}].mean_macro_recall") for m, b in baselines.items()}
    if winner not in means or means[winner] != max(means.values()):
        raise ValueError(f"cstar audit: {winner!r} is not the baseline with the highest mean_macro_recall")
    names = {"main": _text(cstar["main_candidate"], "cstar audit main_candidate"),
             "comparator": _text(baselines[winner].get("selected_candidate"), "cstar audit C* selected_candidate")}
    methods = {}
    for role, name in names.items():
        field = f"methods.{role}"
        declared = _object(spec_methods.get(role), f"spec {field}", ("name",))
        if declared["name"] != name:
            raise ValueError(f"spec {field}.name {declared['name']!r} differs from the audited selection {name!r}")
        config, rows = _audit_role(groups, name, cstar["seeds"], "cstar audit")
        if role == "main":
            if config["method"] != step2["selected_method"]:
                raise ValueError(f"{field}: cstar audit main method {config['method']!r} differs from "
                                 f"step2 selected_method {step2['selected_method']!r}")
            _match_step2(step2, config["method"], name, config, field)
        elif winner in step2["methods"]:
            _match_step2(step2, winner, name, config, field)
        params = _object(config["method_params"], f"{field}.config.method_params")
        paths = _object(calibration.get(role), f"calibration.{role}", _calibrated_keys(params))
        coefficients = {}
        for key, path in paths.items():
            path = _text(path, f"calibration.{role}.{key}")
            data = _object(json.loads((base / path).read_text(encoding="utf-8")), f"calibration file {path}")
            digest = file_sha256(base / path)
            input_key = _V3_COEFFICIENTS[key][1]
            if any(_object(row["input_sha256"], "input_sha256").get(input_key) != digest for row in rows):
                raise ValueError(f"calibration.{role}.{key}: {path} differs from the audited {input_key}")
            coefficients[key] = {"value": config[key], "multiplier": _V3_MULTIPLIER,
                                 "calibration": {"path": path, "sha256": digest, "method": data.get("method"),
                                                 "ratio": data.get("ratio")}}
        methods[role] = {"name": name, "config": config, "coefficients": coefficients,
                         **({"edge_ranking": config["method"] in _V3_EDGE_METHODS} if role == "main" else {})}
    methods.update({role: entry for role, entry in spec_methods.items() if role not in _V3_AUDITED_ROLES})
    return methods


def build_preregistration(spec_path, out_path) -> str:
    """Write the v3 preregistration; refuse if Aircraft, confirmation-seed or test results exist."""
    spec_path = Path(spec_path)
    base = spec_path.parent
    spec = _object(json.loads(spec_path.read_text(encoding="utf-8")), "spec", _PREREG_SPEC_FIELDS)
    _fixed(spec["label"], "v3", "spec.label")
    datasets = _spec_datasets(spec, base)
    roots = _array(spec["run_roots"], "run_roots")
    if not roots:
        raise ValueError("run_roots must not be empty")
    resolved = []
    for i, root in enumerate(roots):
        path = (base / _text(root, f"run_roots[{i}]")).resolve()
        if not path.is_dir():
            raise ValueError(f"run root {root!r} is not a directory")
        resolved.append(path)
    configs = _spec_configs(spec, base)
    for config in configs:
        output = (base / config["output_dir"]).resolve()
        if not any(output.is_relative_to(root) for root in resolved):
            raise ValueError(f"job {config['run_name']!r} writes to {config['output_dir']!r}, outside every run root")
    _check_not_run(resolved)
    audit_paths = _object(spec["audits"], "audits", ("cstar", "step2"))
    audits, contents = {}, {}
    for name, path in audit_paths.items():
        path = _text(path, f"audits.{name}")
        contents[name] = json.loads((base / path).read_text(encoding="utf-8"))
        audits[name] = {"path": path, "sha256": file_sha256(base / path)}
    methods = _audited_methods(_object(spec["methods"], "spec methods"), _object(spec["calibration"], "calibration", _V3_AUDITED_ROLES),
                               contents["cstar"], contents["step2"], base)
    code = _code_snapshot()
    stats = _object(spec["statistics"], "statistics", _V3_STAT_FIELDS[:-1])
    script = _text(stats["script"], "statistics.script")
    if script not in code["files"]:
        raise ValueError(f"statistics.script {script!r} is not in the code snapshot")
    obj = {
        "schema": _SCHEMA_PREREG, "label": "v3", "datasets": datasets, "code": code, "run_roots": roots,
        "audits": audits, "jobs": [_job_entry(config) for config in configs], "methods": methods,
        **{key: spec[key] for key in ("selection_rules", "primary_family", "secondary_family", "seeds",
                                      "time_limit")},
        "wall_clock": _V3_WALL_CLOCK, "statistics": {**stats, "script_sha256": code["files"][script]},
    }
    raw = canonical_bytes(validate_preregistration(obj))
    _write_new(out_path, raw)
    return hashlib.sha256(raw).hexdigest()


def _check_wall_clock_limits(configs, main_method):
    """Each wall-clock limit equals the training wall seconds of its reference main-method run."""
    for config in configs:
        if train.WALL_CLOCK_LIMIT not in config:
            continue
        reference = _wall_clock_reference(configs, config, main_method)
        directory = Path(reference["output_dir"]) / reference["run_name"]
        try:
            record = json.loads((directory / "run_record.json").read_text(encoding="utf-8"))
            history = json.loads((directory / "history.json").read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise ValueError(f"reference run {directory} for wall-clock job {config['run_name']!r}: {exc}") from exc
        expected = train.training_wall_seconds(record, history)
        if config[train.WALL_CLOCK_LIMIT] != expected:
            raise ValueError(f"wall-clock job {config['run_name']!r} must set {train.WALL_CLOCK_LIMIT} to {expected!r}, "
                             f"the training wall seconds of {reference['run_name']!r}")


def _build_v3(spec, base, out_path):
    _object(spec, "spec")
    missing = set(_V3_SPEC_FIELDS) - spec.keys()
    extra = spec.keys() - set(_V3_SPEC_FIELDS) - set(_V3_SPEC_OPTIONAL)
    if missing or extra:
        raise ValueError(f"spec: missing {sorted(missing)}, unexpected {sorted(extra)}")
    prereg, digest = load_preregistration(base / _text(spec["preregistration"], "preregistration"))
    code = _code_snapshot()
    _check_code_unchanged(code, prereg["code"])
    for key in _V3_SPEC_OPTIONAL:
        expected = prereg[key]
        if key == "statistics":
            expected = {k: v for k, v in expected.items() if k != "script_sha256"}
        if key in spec and canonical_bytes(spec[key]) != canonical_bytes(expected):
            raise ValueError(f"spec {key} differs from the preregistration")
    configs = _spec_configs(spec, base)
    obj = {
        "schema": _SCHEMA_V3, "label": "v3", "preregistration": {"sha256": digest, "record": prereg},
        "datasets": _spec_datasets(spec, base), "code": code,
        "jobs": [_job_entry(config) for config in configs], **{key: prereg[key] for key in _V3_SHARED},
        "test_checkpoints": _spec_checkpoints(spec, base),
    }
    raw = canonical_bytes(validate_frozen(obj))
    _check_wall_clock_limits(configs, prereg["methods"]["main"]["config"]["method"])
    _write_new(out_path, raw)
    return hashlib.sha256(raw).hexdigest()


def build_frozen(spec_path, out_path) -> str:
    spec_path = Path(spec_path)
    base = spec_path.parent
    spec = _object(json.loads(spec_path.read_text(encoding="utf-8")), "spec")
    if spec.get("label") == "v3":
        return _build_v3(spec, base, out_path)
    _object(spec, "spec", ("label", "manifests", "job_configs", "selection_rules", "primary_family",
                           "statistics", "test_checkpoints"))
    datasets = _spec_datasets(spec, base)
    jobs = [_job_entry(config) for config in _spec_configs(spec, base)]
    checkpoints = _spec_checkpoints(spec, base)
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


def _compare_code(recorded, script, script_sha256):
    current = _code_snapshot()
    mismatch = _code_differences(current, recorded)
    stats_match = current["files"].get(script) == script_sha256
    return not mismatch and current["sha256"] == recorded["sha256"] and stats_match, mismatch, stats_match


def verify_frozen(frozen_path, *, expected_sha256=None) -> dict:
    frozen, digest = load_frozen(frozen_path)
    if expected_sha256 is not None and digest != expected_sha256:
        raise ValueError("frozen config SHA256 changed during test authorization")
    if frozen["label"] == "analysis_v1":
        from . import freeze_analysis

        return freeze_analysis.verify_code(frozen["preregistration"]["record"])
    if frozen["label"] == "v4":
        from . import freeze_v4

        return freeze_v4.verify_code(frozen["preregistration"]["record"])
    ok, mismatch, stats_match = _compare_code(frozen["code"], *_stats_script(frozen))
    return {"ok": ok, "code_mismatch": mismatch, "stats_match": stats_match}


def verify_preregistration(path) -> dict:
    """Check a preregistration and compare its code snapshot with the code on disk."""
    prereg, digest = load_preregistration(path)
    stats = prereg["statistics"]
    ok, mismatch, stats_match = _compare_code(prereg["code"], stats["script"], stats["script_sha256"])
    return {"ok": ok, "code_mismatch": mismatch, "digest": digest, "stats_match": stats_match}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    prereg = commands.add_parser("preregister", help="write the v3 preregistration")
    prereg.add_argument("--spec", required=True)
    prereg.add_argument("--out", required=True)
    check = commands.add_parser("verify-preregistration", help="verify a v3 preregistration against the code")
    check.add_argument("--preregistration", required=True)
    build = commands.add_parser("build", help="write a frozen record (v0-v2, or the v3 test unlock record)")
    build.add_argument("--spec", required=True)
    build.add_argument("--out", required=True)
    unlock = commands.add_parser("unlock")
    unlock.add_argument("--frozen", required=True)
    unlock.add_argument("--out", required=True)
    verify = commands.add_parser("verify")
    verify.add_argument("--frozen", required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "preregister":
            print(build_preregistration(args.spec, args.out))
        elif args.command == "build":
            print(build_frozen(args.spec, args.out))
        elif args.command == "unlock":
            print(write_unlock(args.frozen, args.out))
        else:
            report = (verify_preregistration(args.preregistration) if args.command == "verify-preregistration"
                      else verify_frozen(args.frozen))
            print(json.dumps(report, sort_keys=True))
            return 0 if report["ok"] else 1
    except (OSError, ValueError) as exc:
        parser.exit(1, f"{exc}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
