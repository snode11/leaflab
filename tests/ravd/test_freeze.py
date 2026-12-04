"""Frozen-record checks for the v3 single-image confirmation label and the unchanged v0-v2 labels."""
from __future__ import annotations

import copy
import hashlib
import json
import os
from pathlib import Path

import pytest
import torch

from experiments.ravd import evaluate, freeze
from tests.ravd._support import make_job, write_spec
from tests.ravd.test_train import StubStudent


@pytest.fixture
def code_root(tmp_path, monkeypatch):
    """A synthetic code tree holding the statistics script, used for snapshots and verification."""
    root = tmp_path / "code"
    root.mkdir()
    (root / "stats.py").write_text("# legacy statistics\n", encoding="utf-8")
    (root / "single_stats.py").write_text("# confirmation statistics\n", encoding="utf-8")
    monkeypatch.setattr(freeze, "_CODE_ROOT", root)
    return root


def _statistics(h2_confidence):
    return {"metric": "macro_recall", "n_boot": 20000, "rng_seed": 0, "image_resampling": "class_stratified",
            "seed_resampling": "paired", "shared_indices": True, "interval": "percentile", "sides": "two_sided",
            "familywise_alpha": 0.05, "correction": "bonferroni",
            "h1": {"confidence": 0.975, "min_effect_pp": 0.5},
            "h2": {"confidence": h2_confidence, "requires": "h1"},
            "fixed_models_interval": {"image_resampling": "class_stratified", "seed_resampling": "none"},
            "script": "single_stats.py"}


def _v3_spec(root, config, checkpoint, *, edge_ranking=True, wall_clock=None, seed=101):
    job = {**config, "seed": seed}
    (root / "job.json").write_text(json.dumps(job), encoding="utf-8")
    manifest = os.path.relpath(config["manifest_path"], root)
    methods = {
        "main": {"name": "edge_rank", "config": {"method": "edge_rank", "coef": 0.25}, "edge_ranking": edge_ranking},
        "comparator": {"name": "crop_replay", "config": {"method": "crop_replay", "coef": 1.0}},
        "fixed_mismatch": {"name": "edge_rank_vfixed", "config": {"method": "edge_rank_vfixed", "coef": 0.25}},
    }
    secondary = [{"name": "H2-mismatch", "a": "edge_rank", "b": "edge_rank_vfixed", "dataset": "cub"}]
    if edge_ranking:
        methods["direct_region_ranking"] = {"name": "direct_rank", "config": {"method": "direct_rank", "coef": 1.0}}
        secondary.append({"name": "H2-direct", "a": "edge_rank", "b": "direct_rank", "dataset": "cub"})
    spec = {
        "label": "v3",
        "manifests": {name: manifest for name in ("cub", "aircraft", config["dataset"])},
        "job_configs": ["job.json"],
        "selection_rules": {"main_method": "两种子平均验证宏召回最高"},
        "methods": methods,
        "primary_family": [{"name": f"H1-{d}", "a": "edge_rank", "b": "crop_replay", "dataset": d}
                           for d in ("cub", "aircraft")],
        "secondary_family": secondary,
        "seeds": [101, 211, 307, 401, 503],
        "time_limit": {"epochs": 20, "wall_clock_seconds": wall_clock},
        "statistics": _statistics(0.975 if edge_ranking else 0.95),
        "test_checkpoints": [{"config": "job.json", "checkpoint": os.path.relpath(checkpoint, root)}],
    }
    path = root / "spec_v3.json"
    path.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")
    return path


def _checkpoint(config, path):
    torch.manual_seed(29)
    model = StubStudent(3, config["student_backbone"], config["pretrained_state_path"])
    torch.save({"model_state_dict": model.state_dict(), "epoch": 3}, path)


@pytest.fixture
def job(tmp_path):
    config = make_job(tmp_path)
    checkpoint = tmp_path / "selected.pt"
    _checkpoint(config, checkpoint)
    return config, checkpoint


@pytest.fixture
def v3_record(tmp_path, code_root, job):
    frozen = tmp_path / "frozen_v3.json"
    freeze.build_frozen(_v3_spec(tmp_path, *job), frozen)
    return freeze.load_frozen(frozen)[0]


@pytest.mark.parametrize(("edge_ranking", "wall_clock"), [(True, None), (False, 3600)])
def test_v3_build_records_the_confirmation_settings(tmp_path, code_root, job, edge_ranking, wall_clock):
    frozen, unlock = tmp_path / "frozen_v3.json", tmp_path / "TEST_UNLOCK.sha256"
    spec = _v3_spec(tmp_path, *job, edge_ranking=edge_ranking, wall_clock=wall_clock)
    assert freeze.main(["build", "--spec", str(spec), "--out", str(frozen)]) == 0
    record, digest = freeze.load_frozen(frozen)
    assert record["schema"] == "ravd_single_frozen_config_v1" and record["label"] == "v3"
    assert record["seeds"] == [101, 211, 307, 401, 503]
    assert record["time_limit"] == {"epochs": 20, "wall_clock_seconds": wall_clock}
    assert [p["dataset"] for p in record["primary_family"]] == ["cub", "aircraft"]
    assert len(record["secondary_family"]) == (2 if edge_ranking else 1)
    assert record["methods"]["main"]["config"] == {"method": "edge_rank", "coef": 0.25}
    script = hashlib.sha256((code_root / "single_stats.py").read_bytes()).hexdigest()
    assert record["statistics"]["script_sha256"] == script == record["code"]["files"]["single_stats.py"]
    assert record["test_checkpoints"][0]["run_name"] == job[0]["run_name"]
    assert freeze.verify_frozen(frozen) == {"ok": True, "code_mismatch": [], "stats_match": True}
    assert freeze.write_unlock(frozen, unlock) == digest
    assert unlock.read_text() == digest + "\n"


def test_v3_snapshot_detects_a_changed_statistics_script(tmp_path, code_root, job):
    frozen = tmp_path / "frozen_v3.json"
    freeze.build_frozen(_v3_spec(tmp_path, *job), frozen)
    (code_root / "single_stats.py").write_text("# edited\n", encoding="utf-8")
    assert freeze.verify_frozen(frozen) == {"ok": False, "code_mismatch": ["single_stats.py"], "stats_match": False}
    assert freeze.main(["verify", "--frozen", str(frozen)]) == 1


def test_v3_build_requires_the_statistics_script_in_the_snapshot(tmp_path, code_root, job):
    spec_path = _v3_spec(tmp_path, *job)
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    spec["statistics"]["script"] = "missing_stats.py"
    spec_path.write_text(json.dumps(spec), encoding="utf-8")
    with pytest.raises(ValueError, match="not in the code snapshot"):
        freeze.build_frozen(spec_path, tmp_path / "frozen_v3.json")
    assert not (tmp_path / "frozen_v3.json").exists()


def test_v3_test_checkpoints_must_come_from_confirmation_seeds(tmp_path, code_root, job):
    with pytest.raises(ValueError, match="seeds"):
        freeze.build_frozen(_v3_spec(tmp_path, *job, seed=17), tmp_path / "frozen_v3.json")


def _drop_stat(key):
    return lambda r: r["statistics"].pop(key)


def _set(path, value):
    def apply(record):
        *parents, last = path
        target = record
        for key in parents:
            target = target[key]
        target[last] = value
    return apply


def _no_edge_ranking_with_two_controls(record):
    record["methods"]["main"]["edge_ranking"] = False
    del record["methods"]["direct_region_ranking"]


def _no_edge_ranking_with_one_control(record):
    _no_edge_ranking_with_two_controls(record)
    record["secondary_family"].pop()


_FAULTS = {
    "h1 one comparison": (lambda r: r["primary_family"].pop(), "primary_family must contain exactly 2"),
    "h1 three comparisons": (lambda r: r["primary_family"].append(
        {"name": "H1-flowers", "a": "edge_rank", "b": "crop_replay", "dataset": "cub"}),
        "primary_family must contain exactly 2"),
    "h1 same dataset twice": (_set(("primary_family", 1, "dataset"), "cub"), "primary_family must list"),
    "h1 wrong comparator": (_set(("primary_family", 0, "b"), "edge_rank_vfixed"), "primary_family must list"),
    "h1 unknown dataset": (lambda r: r["datasets"].pop("aircraft"), "missing from datasets"),
    "h1 entry format": (lambda r: r["primary_family"][0].pop("dataset"), r"primary_family\[0\]: missing"),
    "h2 missing direct ranking": (lambda r: r["secondary_family"].pop(), "secondary_family must contain exactly 2"),
    "h2 direct ranking without edge ranking": (_no_edge_ranking_with_two_controls,
                                               "secondary_family must contain exactly 1"),
    "direct ranking method without edge ranking": (_set(("methods", "main", "edge_ranking"), False),
                                                   r"methods: missing \[\], unexpected \['direct_region_ranking'\]"),
    "h2 wrong control": (_set(("secondary_family", 0, "b"), "crop_replay"), "secondary_family must list"),
    "h2 dataset": (_set(("secondary_family", 0, "dataset"), "aircraft"), "secondary_family must list"),
    "duplicate comparison name": (_set(("secondary_family", 0, "name"), "H1-cub"), "unique across both families"),
    "missing comparator": (lambda r: r["methods"].pop("comparator"), "methods: missing"),
    "empty method config": (_set(("methods", "main", "config"), {}), "must not be empty"),
    "edge flag type": (_set(("methods", "main", "edge_ranking"), 1), "edge_ranking must be true or false"),
    "duplicate method name": (_set(("methods", "fixed_mismatch", "name"), "crop_replay"), "duplicates"),
    "n_boot 10000": (_set(("statistics", "n_boot"), 10000), "n_boot must be 20000"),
    "n_boot float": (_set(("statistics", "n_boot"), 20000.0), "n_boot must be 20000"),
    "metric": (_set(("statistics", "metric"), "top1"), "metric must be"),
    "unstratified images": (_set(("statistics", "image_resampling"), "simple"), "image_resampling must be"),
    "seeds not resampled": (_set(("statistics", "seed_resampling"), "none"), "seed_resampling must be"),
    "separate indices": (_set(("statistics", "shared_indices"), False), "shared_indices must be"),
    "bca interval": (_set(("statistics", "interval"), "bca"), "interval must be"),
    "one-sided": (_set(("statistics", "sides"), "one_sided"), "sides must be"),
    "holm": (_set(("statistics", "correction"), "holm"), "correction must be"),
    "alpha": (_set(("statistics", "familywise_alpha"), 0.1), "familywise_alpha must be"),
    "h1 95%": (_set(("statistics", "h1", "confidence"), 0.95), "h1.confidence must be 0.975"),
    "h1 threshold": (_set(("statistics", "h1", "min_effect_pp"), 1.0), "min_effect_pp must be 0.5"),
    "h2 95% with two comparisons": (_set(("statistics", "h2", "confidence"), 0.95), "h2.confidence must be 0.975"),
    "h2 not gated": (_set(("statistics", "h2", "requires"), "none"), "h2.requires must be"),
    "fixed models resample seeds": (_set(("statistics", "fixed_models_interval", "seed_resampling"), "paired"),
                                    "fixed_models_interval.seed_resampling must be"),
    "fixed models field": (lambda r: r["statistics"]["fixed_models_interval"].pop("image_resampling"),
                           "fixed_models_interval: missing"),
    "script digest": (_set(("statistics", "script_sha256"), "0" * 64), "script_sha256 does not match"),
    "script not in snapshot": (_set(("statistics", "script"), "other.py"), "not in code.files"),
    "empty test_checkpoints": (_set(("test_checkpoints",), []), "test_checkpoints must be nonempty for v3"),
    "seeds": (_set(("seeds",), [17, 29, 101, 211, 307]), "seeds must be"),
    "seed order": (_set(("seeds",), [503, 401, 307, 211, 101]), "seeds must be"),
    "epochs": (_set(("time_limit", "epochs"), 0), "time_limit.epochs"),
    "wall clock": (_set(("time_limit", "wall_clock_seconds"), -1), "wall_clock_seconds"),
    "time limit field": (lambda r: r["time_limit"].pop("wall_clock_seconds"), "time_limit: missing"),
    "old schema": (_set(("schema",), "ravd_frozen_config_v1"), "schema must be ravd_single_frozen_config_v1"),
    "missing secondary family": (lambda r: r.pop("secondary_family"), "frozen config: missing"),
}


@pytest.mark.parametrize("fault", list(_FAULTS))
def test_v3_rejects_records_that_depart_from_the_plan(v3_record, fault):
    mutate, reason = _FAULTS[fault]
    record = copy.deepcopy(v3_record)
    mutate(record)
    with pytest.raises(ValueError, match=reason):
        freeze.validate_frozen(record)


@pytest.mark.parametrize("key", freeze._V3_STAT_FIELDS)
def test_v3_requires_every_statistics_field(v3_record, key):
    record = copy.deepcopy(v3_record)
    record["statistics"].pop(key)
    with pytest.raises(ValueError, match=f"statistics: missing \\['{key}'\\]"):
        freeze.validate_frozen(record)


def test_v3_without_edge_ranking_needs_only_the_mismatch_control(v3_record):
    record = copy.deepcopy(v3_record)
    _no_edge_ranking_with_one_control(record)
    with pytest.raises(ValueError, match="h2.confidence must be 0.95"):
        freeze.validate_frozen(record)
    record["statistics"]["h2"]["confidence"] = 0.95
    assert freeze.validate_frozen(record) is record


def test_v3_spec_needs_v3_fields(tmp_path, code_root, job):
    spec_path = _v3_spec(tmp_path, *job)
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    del spec["methods"]
    spec_path.write_text(json.dumps(spec), encoding="utf-8")
    with pytest.raises(ValueError, match=r"spec: missing \['methods'\]"):
        freeze.build_frozen(spec_path, tmp_path / "frozen_v3.json")


@pytest.mark.parametrize("label", ["v0", "v1", "v2"])
def test_earlier_labels_keep_their_schema(tmp_path, job, label):
    frozen = tmp_path / f"frozen_{label}.json"
    freeze.build_frozen(write_spec(tmp_path, *job, label=label), frozen)
    record, _ = freeze.load_frozen(frozen)
    assert record["schema"] == "ravd_frozen_config_v1"
    assert set(record) == {"schema", "label", "datasets", "code", "jobs", "selection_rules", "primary_family",
                           "statistics", "test_checkpoints"}
    assert record["statistics"]["stats_sha256"] == record["code"]["files"]["stats.py"]
    assert freeze.verify_frozen(frozen)["ok"]
    as_v3 = {**record, "schema": "ravd_single_frozen_config_v1"}
    with pytest.raises(ValueError, match="schema must be ravd_frozen_config_v1"):
        freeze.validate_frozen(as_v3)


def test_v3_lock_admits_test_evaluation(tmp_path, code_root, job, monkeypatch):
    config, checkpoint = job
    config = {**config, "seed": 101}
    frozen, unlock = tmp_path / "frozen_v3.json", tmp_path / "TEST_UNLOCK.sha256"
    freeze.build_frozen(_v3_spec(tmp_path, config, checkpoint), frozen)
    digest = freeze.write_unlock(frozen, unlock)
    metrics = evaluate.evaluate_checkpoint(config, checkpoint, "test", frozen, unlock, device="cpu",
                                           num_workers=0, student_factory=StubStudent)
    assert metrics["frozen_config_sha256"] == digest
    assert Path(config["output_dir"], config["run_name"], "test_metrics_selected.json").exists()
    unlock.write_text("0" * 64 + "\n")
    with pytest.raises(PermissionError, match="test unlock SHA256"):
        evaluate.evaluate_checkpoint(config, checkpoint, "test", frozen, unlock, device="cpu",
                                     num_workers=0, student_factory=StubStudent)
