"""v4 registration, selected-checkpoint authorization and confirmation on synthetic data."""
import copy
import json
from pathlib import Path
import shutil

import pytest

from analysis.ravd_step3.matrix import read_json
from analysis.ravd_step3.predictions import Inputs
from analysis.ravd_v4.__main__ import main as analyze
from experiments.ravd import evaluate, freeze, freeze_v4, students, train, views
from experiments.ravd.data.dataset import file_sha256
from tests.analysis.fixtures import TinyStudent
from tests.analysis.v4_fixtures import Case, COMP, DONOR, FIXED, MAIN, METHODS, SDD, SEEDS
from tests.ravd.test_freeze import _statistics


@pytest.fixture
def inputs(tmp_path):
    return Case(tmp_path)


@pytest.fixture
def trained(inputs):
    inputs.register()
    inputs.synthetic_runs()
    return inputs


def preregister(case):
    return freeze_v4.build_preregistration(case.spec, case.registration)


def test_registration_is_canonical_and_matches_every_generated_config(inputs, capsys):
    inputs.register()
    reg = inputs.reg
    assert reg["schema"] == "ravd_single_preregistration_v2" and reg["label"] == "v4"
    assert set(reg["datasets"]) == {"cub", "aircraft"}
    assert reg["datasets"] == {d: freeze._dataset_hashes(inputs.root / f"{d}-full.json") for d in reg["datasets"]}
    assert reg["methods"] == {r: {"name": m, "config": {"method": m}} for r, m in METHODS.items()}
    assert (reg["seeds"], reg["time_limit"]) == (SEEDS, {"epochs": 20})
    assert len(reg["jobs"]) == 80
    assert reg["jobs"] == [freeze._job_entry(train.validate_config(cfg)) for cfg in inputs.cfg.values()]
    assert reg["statistics"] == {**_statistics(.975), "script_sha256": reg["code"]["files"]["single_stats.py"]}
    expected = {"primary_family": [(d, "mnv3l", COMP) for d in ("cub", "aircraft")],
                "secondary_family": [("cub", "mnv3l", m) for m in (FIXED, DONOR)],
                "reported": [(d, s, m) for d in ("cub", "aircraft") for s, m in (("mnv3l", SDD), ("effb0", COMP))]}
    for family, comparisons in expected.items():
        assert all(row["a"] == MAIN for row in reg[family])
        assert [(row["dataset"], row["student"], row["b"]) for row in reg[family]] == comparisons
    assert reg["origin"] == {"v3_preregistration": {"path": str(inputs.source.prereg), "sha256": file_sha256(inputs.source.prereg)},
                             "v3_stop_report": str(inputs.root / "stop.json"),
                             "exploratory_diagnostics": str(inputs.root / "diagnostics.md"),
                             "selection_note": "主方法在看过 v3 验证成绩后选定"}
    digest = file_sha256(inputs.registration)
    assert inputs.registration.read_bytes() == freeze.canonical_bytes(reg)
    capsys.readouterr()
    assert freeze_v4.main(["verify", "--preregistration", str(inputs.registration)]) == 0
    assert json.loads(capsys.readouterr().out) == {"ok": True, "digest": digest, "code_mismatch": [], "stats_match": True}

    # V3-style path lists and the generator's grouped index freeze the same jobs in the same order.
    spec = read_json(inputs.spec)
    index = read_json(inputs.index)
    evaluate.write_json(inputs.spec, {**spec, "job_configs": list(reversed(index["main"] + index["mechanism"]))})
    assert freeze_v4.build_preregistration(inputs.spec, inputs.root / "second.json") == digest
    with pytest.raises(FileExistsError):
        preregister(inputs)
    assert file_sha256(inputs.registration) == digest


@pytest.mark.parametrize("role", METHODS)
def test_preregister_checks_the_method_of_every_role(inputs, role):
    spec = read_json(inputs.spec)
    spec["methods"] = {r: {"name": m, "config": {"method": m}} for r, m in METHODS.items()}
    spec["methods"][role]["config"]["method"] = "control_region_ret"
    evaluate.write_json(inputs.spec, spec)
    with pytest.raises(ValueError, match=rf"methods\.{role}\.config\.method"):
        preregister(inputs)
    assert not inputs.registration.exists()


@pytest.mark.parametrize(("fault", "reason"), [
    ("flowers", "flowers"), ("missing_gate", "validation_gate"), ("nonboolean", "boolean"),
    ("stats", "statistics.rng_seed"), ("family", "reported"), ("origin", "missing-diagnostics"),
])
def test_preregister_rejects_invalid_plan(inputs, fault, reason):
    spec = read_json(inputs.spec)
    if fault == "flowers":
        spec["manifests"]["flowers"] = "flowers.json"
    elif fault == "missing_gate":
        del spec["validation_gate"]
    elif fault == "nonboolean":
        spec["validation_gate"] = {"enabled": 1}
    elif fault == "stats":
        spec["statistics"] = {**_statistics(.975), "rng_seed": 1}
    elif fault == "family":
        spec["reported"] = []
    else:
        spec["origin"]["exploratory_diagnostics"] = "missing-diagnostics.md"
    evaluate.write_json(inputs.spec, spec)
    with pytest.raises((ValueError, FileNotFoundError), match=reason):
        preregister(inputs)
    assert not inputs.registration.exists()


@pytest.mark.parametrize(("root", "directory", "seed", "filename"), [
    ("confirmation", "partial", 727, "history.json"), ("runs", "orphan_s947", None, "nested/val_predictions_selected.npz"),
    ("extra", "old_s17", 17, "test_predictions_selected.npz"), ("runs", "old_s503", 503, "test_metrics_last.json"),
])
def test_preregister_refuses_existing_results_in_any_root(inputs, root, directory, seed, filename):
    evaluate.write_json(inputs.spec, {**read_json(inputs.spec), "run_roots": ["extra"]})
    folder = inputs.root / root / directory
    output = folder / filename
    output.parent.mkdir(parents=True, exist_ok=True)
    output.touch()
    if seed is not None:
        evaluate.write_json(folder / "config.json", {"seed": seed})
    with pytest.raises(ValueError, match="already") as error:
        preregister(inputs)
    assert str(output) in str(error.value)
    assert not inputs.registration.exists()


@pytest.mark.parametrize("fault", ["valid_edit", "invalid_config", "missing_h2", "duplicate", "output_dir"])
def test_preregister_requires_the_original_eighty_configs(inputs, fault):
    index = read_json(inputs.index)
    if fault == "missing_h2":
        index["mechanism"] = [p for p in index["mechanism"] if not Path(p).stem.startswith(f"cub_dinov2_mnv3l_{DONOR}_")]
    elif fault == "duplicate":
        index["main"].append(index["main"][0])
    else:
        path = Path(index["main"][0])
        cfg = read_json(path)
        if fault == "valid_edit":
            cfg["lr_head"] *= 2
            train.validate_config(cfg)
        elif fault == "output_dir":
            cfg["output_dir"] = str(inputs.root / "elsewhere")
        else:
            cfg["batch_size"] = 0
        evaluate.write_json(path, cfg)
    evaluate.write_json(inputs.index, index)
    with pytest.raises(ValueError, match="job config|batch_size"):
        preregister(inputs)
    assert not inputs.registration.exists()


def test_build_recomputes_gate_from_validation_and_publishes_nothing_on_stop(trained):
    assert analyze(["gate", *trained.common]) == 0 and trained.result("gate")["decision"] == "proceed"
    trained.zero_gate()
    evaluate.write_json(trained.build_spec, trained.unlock_spec())
    with pytest.raises(PermissionError, match="gate stopped"):
        freeze_v4.build_frozen(trained.build_spec, trained.frozen)
    assert not trained.frozen.exists() and not trained.token.exists()


@pytest.mark.parametrize(("fault", "reason"), [
    ("last", "selected.pt"), ("v3_config", "preregistered v4 job"), ("changed_config", "same config"),
    ("foreign_selected", "of the preregistered run"), ("other_v4_run", "of the preregistered run"),
    ("symlink", "of the preregistered run"), ("empty", "nonempty"), ("duplicate", "duplicate"),
])
def test_build_binds_selected_to_its_audited_job(trained, fault, reason):
    cfg, other = list(trained.cfg.values())[:2]
    spec = trained.unlock_spec([cfg])
    entry = spec["test_checkpoints"][0]
    if fault == "last":
        entry["checkpoint"] = str(trained.directory(cfg) / "last.pt")
    elif fault == "v3_config":
        entry["config"] = str(trained.root / "configs" / (next(iter(trained.source.sources)) + ".json"))
    elif fault == "changed_config":
        path = trained.root / "changed.json"
        evaluate.write_json(path, {**cfg, "lr_head": cfg["lr_head"] * 2})
        entry["config"] = str(path)
    elif fault == "other_v4_run":
        entry["checkpoint"] = str(trained.directory(other) / "selected.pt")
    elif fault in ("foreign_selected", "symlink"):
        path = trained.root / "v3_s503" / "selected.pt"
        path.parent.mkdir()
        if fault == "symlink":
            path.symlink_to(entry["checkpoint"])
        else:
            shutil.copyfile(entry["checkpoint"], path)
        entry["checkpoint"] = str(path)
    elif fault == "empty":
        spec["test_checkpoints"] = []
    else:
        spec["test_checkpoints"].append(entry)
    evaluate.write_json(trained.build_spec, spec)
    with pytest.raises(ValueError, match=reason):
        freeze_v4.build_frozen(trained.build_spec, trained.frozen)
    assert not trained.frozen.exists()


def test_verify_and_build_list_live_training_and_statistics_code_changes(inputs, monkeypatch, capsys):
    train_root = inputs.root / "training-code"
    train_root.mkdir()
    for name in ("single_stats.py", "train.py"):
        shutil.copyfile(freeze._CODE_ROOT / name, train_root / name)
    analysis_root = inputs.root / "analysis-code" / "analysis"
    shutil.copytree(freeze_v4._ANALYSIS_ROOT, analysis_root, ignore=shutil.ignore_patterns("__pycache__"))
    monkeypatch.setattr(freeze, "_CODE_ROOT", train_root)
    monkeypatch.setattr(freeze_v4, "_ANALYSIS_ROOT", analysis_root)
    inputs.register()
    inputs.synthetic_runs()
    inputs.authorize([next(iter(inputs.cfg.values()))])
    for path in (train_root / "train.py", train_root / "single_stats.py", analysis_root / "ravd_v4" / "statistics.py"):
        with path.open("a") as stream:
            stream.write("\n")
    changed = ["analysis/ravd_v4/statistics.py", "single_stats.py", "train.py"]
    for key, path in (("--preregistration", inputs.registration), ("--frozen", inputs.frozen)):
        capsys.readouterr()
        assert freeze_v4.main(["verify", key, str(path)]) == 1
        assert json.loads(capsys.readouterr().out) == {
            "ok": False, "digest": file_sha256(path), "code_mismatch": changed, "stats_match": False}
    out = inputs.root / "denied.json"
    with pytest.raises(ValueError) as error:
        freeze_v4.build_frozen(inputs.build_spec, out)
    assert all(p in str(error.value) for p in changed) and not out.exists()
    with pytest.raises(ValueError, match="code differs"):
        freeze_v4.write_unlock(inputs.frozen, out)
    assert not out.exists()


def test_frozen_verification_checks_embedded_digest_membership_and_canonical_bytes(trained):
    cfg = next(iter(trained.cfg.values()))
    trained.authorize([cfg])
    record, digest = freeze_v4.load_frozen(trained.frozen)
    assert record["schema"] == "ravd_single_frozen_config_v2" and record["label"] == "v4"
    assert record["preregistration"] == {"path": str(trained.registration), "sha256": file_sha256(trained.registration),
                                         "record": trained.reg}
    assert record["test_checkpoints"] == [{"run_name": cfg["run_name"], "config_sha256": train.config_sha256(cfg),
                                          "checkpoint_name": "selected.pt",
                                          "checkpoint_sha256": file_sha256(trained.directory(cfg) / "selected.pt")}]
    assert trained.token.read_bytes() == (digest + "\n").encode("ascii")
    assert freeze_v4.verify_frozen(trained.frozen, expected_sha256=digest)["ok"]
    with pytest.raises(ValueError, match="SHA256 changed"):
        freeze_v4.verify_frozen(trained.frozen, expected_sha256="0" * 64)
    for key, value in (("checkpoint_name", "last.pt"), ("run_name", "v3_s503"), ("config_sha256", "0" * 64)):
        wrong = copy.deepcopy(record)
        wrong["test_checkpoints"][0][key] = value
        trained.frozen.write_bytes(freeze.canonical_bytes(wrong))
        with pytest.raises(ValueError, match="checkpoint_name|same job"):
            freeze_v4.load_frozen(trained.frozen)
    trained.frozen.write_text(json.dumps(record))
    with pytest.raises(ValueError, match="canonical"):
        freeze_v4.load_frozen(trained.frozen)


@pytest.mark.parametrize(("fault", "reason"), [
    ("no_work", "--work and --preregistration"), ("no_registration", "--work and --preregistration"),
    ("incomplete", "incomplete v4 matrix"), ("stop", "gate stopped"), ("last", "only selected.pt"),
    ("unregistered", "not listed together"), ("checkpoint_bytes", "checkpoint SHA256"),
    ("wrong_registration", "must match"), ("wrong_token", "unlock SHA256"),
])
def test_evaluate_refuses_before_any_test_access(trained, monkeypatch, fault, reason):
    cfg, other = list(trained.cfg.values())[:2]
    trained.authorize([cfg])
    selected = trained.directory(cfg) / "selected.pt"
    locations = {"work": trained.root, "preregistration": trained.registration}
    if fault == "no_work":
        del locations["work"]
    elif fault == "no_registration":
        del locations["preregistration"]
    elif fault == "incomplete":
        (trained.directory(other) / "val_predictions_selected.npz").unlink()
    elif fault == "stop":
        trained.zero_gate()
    elif fault == "last":
        selected = selected.with_name("last.pt")
    elif fault == "unregistered":
        cfg, selected = other, trained.directory(other) / "selected.pt"
    elif fault == "checkpoint_bytes":
        selected.write_bytes(b"wrong checkpoint")
    elif fault == "wrong_registration":
        trained.reg["validation_gate"]["enabled"] = False
        trained.save()
    else:
        trained.token.write_text("wrong")
    catalog = Inputs.catalog

    def only_val(self, run):
        assert self.split == "val", "test manifest opened before authorization"
        return catalog(self, run)

    monkeypatch.setattr(Inputs, "catalog", only_val)
    monkeypatch.setattr(views, "load_oriented_rgb", lambda p: pytest.fail(f"opened test image {p}"))
    with pytest.raises(PermissionError, match=reason):
        evaluate.evaluate_checkpoint(cfg, selected, "test", trained.frozen, trained.token, device="cpu",
                                     num_workers=0, student_factory=TinyStudent, **locations)
    assert not list(trained.root.rglob("test_predictions*.npz"))
    assert not list(trained.root.rglob("test_metrics*.json"))


def test_generated_jobs_to_authorized_test_and_confirmation(inputs, monkeypatch):
    inputs.register()
    inputs.synthetic_runs()
    assert analyze(["collect", *inputs.common]) == 0
    assert inputs.result("collect")["completed"] == inputs.result("collect")["expected"] == 80
    assert analyze(["gate", *inputs.common]) == 0
    assert inputs.result("gate")["decision"] == "proceed"
    auth = inputs.authorize()
    cfg = inputs.cfg["cub", "mnv3l", MAIN, SEEDS[0]]
    selected = inputs.directory(cfg) / "selected.pt"
    metrics = evaluate.evaluate_checkpoint(cfg, selected, "test", inputs.frozen, inputs.token, device="cpu",
                                          num_workers=0, student_factory=TinyStudent, work=inputs.root,
                                          preregistration=inputs.registration, test_manifest=inputs.root / "cub-full.json")
    assert metrics["frozen_config_sha256"] == file_sha256(inputs.frozen)
    assert metrics["checkpoint_sha256"] == file_sha256(selected)
    assert len(list(inputs.root.rglob("test_predictions_selected.npz"))) == 1
    monkeypatch.setattr(students, "build_student", TinyStudent)
    args = [*inputs.common, *auth, *inputs.manifests]
    assert analyze(["generate-test", *args, "--device", "cpu", "--num-workers", "0"]) == 0
    assert len(inputs.result("generate-test")["predictions"]) == 80
    assert analyze(["confirm", *args]) == 0
    product = read_json(inputs.out / "confirm.json")
    assert product["frozen_digest"] == file_sha256(inputs.frozen)
    assert product["preregistration_digest"] == file_sha256(inputs.registration)
    assert product["result"]["gate"] == inputs.result("gate")
    assert len(product["sources"]["test_metrics"]) == 60
