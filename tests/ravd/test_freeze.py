from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

import pytest
import torch

from experiments.ravd import freeze, train
from tests.ravd.test_train_integration import make_job


def _family(size):
    return [{"name": f"contrast-{i}", "a": "candidate", "b": f"baseline-{i}"} for i in range(size)]


def write_spec(root, config, checkpoint, *, label="v2"):
    (root / "job.json").write_text(json.dumps(config), encoding="utf-8")
    spec = {
        "label": label,
        "manifests": {config["dataset"]: os.path.relpath(config["manifest_path"], root)},
        "job_configs": ["job.json"],
        "selection_rules": {"选择": ["甲", None, {"tie": True}]},
        "primary_family": _family(4) if label == "v2" else [],
        "statistics": {"n_boot": 10000, "rng_seed": 0, "alpha": 0.05, "tost_margin_pp": 0.5,
                       "mean_threshold_pp": 0.5, "required_positive": 4},
        "test_checkpoints": [{"config": "job.json", "checkpoint": os.path.relpath(checkpoint, root)}]
                            if label == "v2" else [],
    }
    path = root / "spec.json"
    path.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")
    return path


@pytest.fixture
def source(tmp_path):
    config = make_job(tmp_path)
    checkpoint = tmp_path / "selected.pt"
    checkpoint.write_bytes(b"synthetic checkpoint\x00")
    return config, checkpoint, write_spec(tmp_path, config, checkpoint)


@pytest.fixture
def frozen_path(tmp_path, source):
    path = tmp_path / "frozen.json"
    freeze.build_frozen(source[2], path)
    return path


@pytest.fixture
def record(frozen_path):
    return json.loads(frozen_path.read_bytes())


def test_build_and_load_match_source_bytes_and_training_provenance(tmp_path, source):
    config, checkpoint, spec = source
    manifest_path = Path(config["manifest_path"])
    manifest = json.loads(manifest_path.read_bytes())
    test_rows = [r for r in manifest["records"] if r["split"] == "test"]
    test_rows[0]["image_id"], test_rows[1]["image_id"] = "鸟", 17
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")

    first, second = tmp_path / "a.json", tmp_path / "b.json"
    digest = freeze.build_frozen(spec, first)
    assert freeze.build_frozen(spec, second) == digest
    raw = first.read_bytes()
    assert raw == second.read_bytes()
    obj, loaded = freeze.load_frozen(first)
    assert loaded == digest == hashlib.sha256(raw).hexdigest()
    assert raw == (json.dumps(obj, sort_keys=True, indent=2, ensure_ascii=False, allow_nan=False) + "\n").encode()
    assert obj["schema"] == "ravd_frozen_config_v1"
    assert obj["label"] == "v2"
    assert obj["selection_rules"] == json.loads(spec.read_bytes())["selection_rules"]
    assert obj["datasets"] == {"synthetic": {
        "manifest_sha256": hashlib.sha256(manifest_path.read_bytes()).hexdigest(),
        "test_ids_sha256": hashlib.sha256("鸟\n17\n".encode()).hexdigest(),
    }}
    provenance = train._provenance(config, torch.device("cpu"))
    assert obj["code"] == {"files": provenance["code_files_sha256"], "sha256": provenance["code_sha256"]}
    stats_file = Path(train.__file__).parent / "stats.py"
    assert obj["statistics"]["stats_sha256"] == hashlib.sha256(stats_file.read_bytes()).hexdigest()
    assert obj["jobs"] == [{"train_config": {k: v for k, v in config.items() if k != "output_dir"},
                            "config_sha256": provenance["config_sha256"]}]
    assert obj["test_checkpoints"] == [{"run_name": config["run_name"], "config_sha256": provenance["config_sha256"],
                                        "checkpoint_name": checkpoint.name,
                                        "checkpoint_sha256": hashlib.sha256(checkpoint.read_bytes()).hexdigest()}]
    with pytest.raises(FileExistsError):
        freeze.build_frozen(spec, first)
    assert first.read_bytes() == raw


def test_output_location_is_excluded_but_training_paths_are_literal(tmp_path, source):
    config, _, spec = source
    config["manifest_path"] = "dataset/manifest.json"
    job_path = spec.parent / "job.json"
    job_path.write_text(json.dumps(config))
    first = freeze.build_frozen(spec, tmp_path / "first.json")
    config["output_dir"] = "/another/output"
    job_path.write_text(json.dumps(config))
    second = tmp_path / "second.json"
    assert freeze.build_frozen(spec, second) == first
    obj, _ = freeze.load_frozen(second)
    assert obj["jobs"][0]["train_config"]["manifest_path"] == "dataset/manifest.json"


def test_freeze_preserves_explicit_statistical_parameters(tmp_path, source):
    spec_path = source[2]
    spec = json.loads(spec_path.read_bytes())
    spec["statistics"].update(n_boot=256, rng_seed=19, alpha=0.025, tost_margin_pp=0.25)
    spec_path.write_text(json.dumps(spec))
    path = tmp_path / "frozen.json"
    freeze.build_frozen(spec_path, path)
    obj, _ = freeze.load_frozen(path)
    assert obj["statistics"] == {**spec["statistics"], "stats_sha256": obj["code"]["files"]["stats.py"]}


@pytest.mark.parametrize(("keys", "bad_value", "field"), [
    (("schema",), "v2", "schema"),
    (("label",), "v3", "label"),
    (("datasets", "synthetic", "manifest_sha256"), "A" * 64, "manifest_sha256"),
    (("datasets", "synthetic", "test_ids_sha256"), "a" * 63, "test_ids_sha256"),
    (("code", "files", "stats.py"), "g" * 64, "code.files"),
    (("code", "sha256"), "0" * 64, "code.sha256"),
    (("statistics", "stats_sha256"), "F" * 64, "stats_sha256"),
    (("jobs", 0, "config_sha256"), "a" * 64, "config_sha256"),
    (("jobs", 0, "train_config", "seed"), -1, "seed"),
    (("jobs", 0, "train_config", "output_dir"), ".", "output_dir"),
    (("test_checkpoints", 0, "config_sha256"), "f" * 64, "config_sha256"),
    (("test_checkpoints", 0, "run_name"), "another-run", "run_name"),
    (("test_checkpoints", 0, "checkpoint_name"), "../selected.pt", "checkpoint_name"),
    (("test_checkpoints", 0, "checkpoint_sha256"), "A" * 64, "checkpoint_sha256"),
    (("test_checkpoints",), [], "test_checkpoints"),
    (("primary_family", 1, "name"), "contrast-0", "name"),
    (("primary_family", 1, "b"), "candidate", "primary_family"),
    (("primary_family", 1, "a"), "  ", "primary_family"),
    (("selection_rules",), [], "selection_rules"),
    (("selection_rules", "score"), float("nan"), "selection_rules"),
    (("statistics", "n_boot"), True, "n_boot"),
    (("statistics", "rng_seed"), -1, "rng_seed"),
    (("statistics", "alpha"), 0, "alpha"),
])
def test_validate_rejects_invalid_field(record, keys, bad_value, field):
    parent = record
    for key in keys[:-1]:
        parent = parent[key]
    parent[keys[-1]] = bad_value
    with pytest.raises(ValueError, match=field):
        freeze.validate_frozen(record)


def test_validate_requires_exact_fields(record):
    del record["statistics"]["alpha"]
    with pytest.raises(ValueError, match="alpha"):
        freeze.validate_frozen(record)
    record["statistics"]["alpha"] = 0.05
    record["jobs"][0]["unexpected"] = True
    with pytest.raises(ValueError, match="unexpected"):
        freeze.validate_frozen(record)
    del record["jobs"][0]["unexpected"]
    record["extra"] = "value"
    with pytest.raises(ValueError, match="extra"):
        freeze.validate_frozen(record)
    del record["extra"], record["selection_rules"]
    with pytest.raises(ValueError, match="selection_rules"):
        freeze.validate_frozen(record)


def test_job_names_are_unique_even_for_distinct_config_hashes(record):
    other = {**record["jobs"][0]["train_config"], "seed": 29}
    record["jobs"].append({"train_config": other, "config_sha256": train.config_sha256(other)})
    with pytest.raises(ValueError, match="run_name"):
        freeze.validate_frozen(record)


@pytest.mark.parametrize("name", ["/tmp/model.py", "../model.py", "data/./model.py", "data/model.json"])
def test_code_files_use_relative_python_paths(record, name):
    files = record["code"]["files"]
    files[name] = "a" * 64
    record["code"]["sha256"] = train._json_sha256(files)
    with pytest.raises(ValueError, match="code.files"):
        freeze.validate_frozen(record)


@pytest.mark.parametrize("size", [3, 4, 5, 6, 7])
def test_v2_family_size(record, size):
    record["primary_family"] = _family(size)
    if 4 <= size <= 6:
        assert freeze.validate_frozen(record) == record
    else:
        with pytest.raises(ValueError, match="primary_family"):
            freeze.validate_frozen(record)


@pytest.mark.parametrize("label", ["v0", "v1"])
def test_development_labels_require_empty_checkpoints(record, label):
    record.update(label=label, primary_family=[])
    with pytest.raises(ValueError, match="test_checkpoints"):
        freeze.validate_frozen(record)
    record["test_checkpoints"] = []
    assert freeze.validate_frozen(record) == record


def test_build_rejects_invalid_record_without_publishing(tmp_path, source):
    spec = source[2]
    obj = json.loads(spec.read_bytes())
    obj["primary_family"].pop()
    spec.write_text(json.dumps(obj))
    dest = tmp_path / "invalid.json"
    with pytest.raises(ValueError, match="primary_family"):
        freeze.build_frozen(spec, dest)
    assert not dest.exists()


def test_load_and_unlock_require_canonical_bytes(tmp_path, frozen_path):
    frozen_path.write_text(json.dumps(json.loads(frozen_path.read_bytes())))
    with pytest.raises(ValueError, match="canonical"):
        freeze.load_frozen(frozen_path)
    dest = tmp_path / "TEST_UNLOCK.sha256"
    with pytest.raises(ValueError, match="canonical"):
        freeze.write_unlock(frozen_path, dest)
    assert not dest.exists()


def test_unlock_digest_and_exclusive_destination(tmp_path, frozen_path):
    digest = hashlib.sha256(frozen_path.read_bytes()).hexdigest()
    path = tmp_path / "TEST_UNLOCK.sha256"
    assert freeze.write_unlock(frozen_path, path) == digest
    assert path.read_bytes() == (digest + "\n").encode("ascii")
    path.write_bytes(b"existing unlock")
    with pytest.raises(FileExistsError):
        freeze.write_unlock(frozen_path, path)
    assert path.read_bytes() == b"existing unlock"


def test_concurrent_unlock_publication_keeps_the_winning_digest(tmp_path, frozen_path, record):
    other = tmp_path / "other.json"
    record["selection_rules"] = {"alternative": True}
    other.write_bytes(freeze.canonical_bytes(record))
    dest = tmp_path / "nested" / "TEST_UNLOCK.sha256"
    with ThreadPoolExecutor(max_workers=2) as pool:
        attempts = [pool.submit(freeze.write_unlock, path, dest) for path in (frozen_path, other)]
    successes = [attempt.result() for attempt in attempts if attempt.exception() is None]
    assert len(successes) == 1
    assert sum(isinstance(attempt.exception(), FileExistsError) for attempt in attempts) == 1
    assert dest.read_bytes() == (successes[0] + "\n").encode("ascii")
    assert list(dest.parent.iterdir()) == [dest]


def test_verify_reports_changed_added_and_removed_python_files(tmp_path, source, monkeypatch):
    code = tmp_path / "code"
    shutil.copytree(Path(freeze.__file__).parent, code, ignore=shutil.ignore_patterns("__pycache__"))
    monkeypatch.setattr(freeze, "_CODE_ROOT", code)
    path = tmp_path / "frozen.json"
    freeze.build_frozen(source[2], path)
    assert freeze.verify_frozen(path) == {"ok": True, "code_mismatch": [], "stats_match": True}
    (code / "data" / "dataset.py").write_bytes(b"# synthetic modification\n")
    (code / "data" / "extra.py").write_bytes(b"")
    (code / "views.py").unlink()
    (code / "ignored.txt").write_bytes(b"not Python")
    changed = ["data/dataset.py", "data/extra.py", "views.py"]
    assert freeze.verify_frozen(path) == {"ok": False, "code_mismatch": changed, "stats_match": True}
    (code / "stats.py").unlink()
    assert freeze.verify_frozen(path) == {"ok": False, "code_mismatch": sorted([*changed, "stats.py"]),
                                          "stats_match": False}


def test_cli_build_unlock_and_verify_exit_codes(tmp_path, source):
    def run(*args):
        return subprocess.run([sys.executable, "-m", "experiments.ravd.freeze", *args],
                              capture_output=True, text=True, check=False)

    frozen, unlock = tmp_path / "cli.json", tmp_path / "cli.sha256"
    built = run("build", "--spec", source[2], "--out", frozen)
    assert built.returncode == 0, built.stderr
    digest = hashlib.sha256(frozen.read_bytes()).hexdigest()
    assert built.stdout.strip() == digest
    unlocked = run("unlock", "--frozen", frozen, "--out", unlock)
    assert unlocked.returncode == 0, unlocked.stderr
    assert unlocked.stdout == unlock.read_text() == digest + "\n"
    verified = run("verify", "--frozen", frozen)
    assert verified.returncode == 0, verified.stderr
    assert json.loads(verified.stdout) == {"ok": True, "code_mismatch": [], "stats_match": True}
    obj, _ = freeze.load_frozen(frozen)
    obj["code"]["files"]["old.py"] = hashlib.sha256(b"old source").hexdigest()
    obj["code"]["sha256"] = train._json_sha256(obj["code"]["files"])
    frozen.write_bytes(freeze.canonical_bytes(obj))
    mismatch = run("verify", "--frozen", frozen)
    assert mismatch.returncode == 1
    assert json.loads(mismatch.stdout) == {"ok": False, "code_mismatch": ["old.py"], "stats_match": True}
