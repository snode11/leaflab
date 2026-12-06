"""End-to-end v4 analysis on local synthetic manifests, runs and predictions."""
from pathlib import Path
import shutil
import subprocess
import sys
from types import SimpleNamespace

import numpy as np
import pytest
import torch

from analysis.ravd_step3.matrix import read_json
from analysis.ravd_step3.predictions import Inputs
from analysis.ravd_v4.__main__ import main
from experiments import ravd
from experiments.ravd import evaluate, freeze, single_stats, students, train
from experiments.ravd.data.dataset import file_sha256
from tests.ravd._support import make_job
from tests.ravd.test_freeze import _statistics
from .fixtures import TinyStudent


SEEDS = [613, 727, 839, 947, 1051]
MAIN, COMP, SDD = "replay_region_ret", "crop_replay", "region_sdd"
FIXED, DONOR = "replay_region_ret_vfixed", "replay_region_ret_donor"
METHODS = {"main": MAIN, "comparator": COMP, "strongest_aircraft": SDD,
           "fixed_mismatch": FIXED, "cross_image_donor": DONOR}


def pair(dataset, student, b):
    return {"name": f"{dataset}-{student}-{b}", "a": MAIN, "b": b, "dataset": dataset, "student": student}


class Case:
    def __init__(self, root):
        self.root = root
        self.registration = root / "prereg.json"
        self.out = root / "analysis" / "ravd_v4"
        self.common = ["--work", str(root), "--preregistration", str(self.registration)]
        self.cfg = {}
        self.manifests = []
        base = make_job(root, n_val=4)
        catalog = read_json(base["manifest_path"])
        code = freeze._code_snapshot()
        spec = _statistics(0.975)
        self.reg = {
            "schema": "ravd_single_preregistration_v2", "label": "v4", "code": code, "datasets": {},
            "run_roots": [str(root / "runs")], "seeds": SEEDS,
            "methods": {r: {"name": m, "config": {"method": m}} for r, m in METHODS.items()},
            "jobs": [], "validation_gate": {"enabled": True}, "origin": "synthetic",
            "statistics": {**spec, "script_sha256": code["files"][spec["script"]]},
            "primary_family": [pair(d, "mnv3l", COMP) for d in ("cub", "aircraft")],
            "secondary_family": [pair("cub", "mnv3l", m) for m in (FIXED, DONOR)],
            "reported": [pair(d, s, m) for d in ("cub", "aircraft") for s, m in (("mnv3l", SDD), ("effb0", COMP))],
        }
        for dataset in ("cub", "aircraft"):
            full, dev = root / f"{dataset}-full.json", root / f"{dataset}-dev.json"
            evaluate.write_json(full, {**catalog, "dataset": dataset})
            evaluate.write_json(dev, {**catalog, "dataset": dataset,
                                      "records": [r for r in catalog["records"] if r["split"] != "test"]})
            self.manifests.extend(["--test-manifest", f"{dataset}={full}"])
            self.reg["datasets"][dataset] = freeze._dataset_hashes(full)
            for student, backbone in (("mnv3l", "mobilenet_v3_large"), ("effb0", "efficientnet_b0")):
                for method in METHODS.values() if student == "mnv3l" else (MAIN, COMP, SDD):
                    group = "mechanism" if method in (FIXED, DONOR) else "main"
                    for seed in SEEDS:
                        name = f"{dataset}_dinov2_{student}_{method}_x25_s{seed}"
                        directory = root / "runs" / ("step4_" + group) / name
                        directory.mkdir(parents=True)
                        cfg = {**base, "run_name": name, "output_dir": str(directory.parent), "dataset": dataset,
                               "student_backbone": backbone, "trainable_stages": 12 if student == "mnv3l" else 6,
                               "input_resolution": 32, "method": method, "seed": seed, "manifest_path": str(dev)}
                        self.cfg[dataset, student, method, seed] = cfg
                        self.reg["jobs"].append(freeze._job_entry(cfg))
                        evaluate.write_json(directory / "config.json", cfg)
                        evaluate.write_json(directory / "run_record.json", {
                            "status": "completed", "config_sha256": train.config_sha256(cfg),
                            "code_sha256": code["sha256"], "input_sha256": {"manifest_path": file_sha256(dev)},
                            "selected_epoch": 1})
                        torch.save({"epoch": 1, "model_state_dict": TinyStudent().state_dict()}, directory / "selected.pt")
                        self.predict(cfg, method == (MAIN if student == "mnv3l" else COMP))
        self.save()

    def save(self):
        self.registration.write_bytes(freeze.canonical_bytes(self.reg))

    @staticmethod
    def directory(cfg):
        return Path(cfg["output_dir"]) / cfg["run_name"]

    def predict(self, cfg, correct):
        rows = [r for r in read_json(cfg["manifest_path"])["records"] if r["split"] == "val"]
        y = np.asarray([r["label"] for r in rows])
        chosen = np.where(correct, y, (y + 1) % 3)
        directory = self.directory(cfg)
        evaluate.write_predictions(directory / "val_predictions_selected.npz", {
            "image_ids": np.array([r["image_id"] for r in rows]), "labels": y, "fused_probs": np.eye(3)[chosen] * .7 + .1})
        recall = np.mean([(chosen[y == c] == c).mean() for c in np.unique(y)])
        evaluate.write_json(directory / "history.json", [
            {"epoch": i + 1, "train_seconds": 1.0, "val_seconds": .5, "val_metrics": {"macro_recall": recall}}
            for i in range(cfg["epochs"])])

    def zero_gate(self):
        for seed in SEEDS:
            for method, winning_seed in ((MAIN, SEEDS[0]), (COMP, SEEDS[1])):
                self.predict(self.cfg["cub", "mnv3l", method, seed], seed == winning_seed)

    def authorize(self, monkeypatch, configs=None):
        configs = self.cfg.values() if configs is None else configs
        self.frozen, self.token = self.root / "frozen.json", self.root / "TEST_UNLOCK"
        entries = [{"run_name": cfg["run_name"], "config_sha256": train.config_sha256(cfg),
                    "checkpoint_name": "selected.pt", "checkpoint_sha256": file_sha256(self.directory(cfg) / "selected.pt")}
                   for cfg in configs]
        evaluate.write_json(self.frozen, {"schema": "ravd_single_frozen_config_v2", "label": "v4",
            "preregistration": {"record": self.reg, "sha256": file_sha256(self.registration)}, "test_checkpoints": entries})
        self.token.write_text(file_sha256(self.frozen))
        provider = SimpleNamespace(
            verify_preregistration=lambda path: {"ok": True, "digest": file_sha256(path)},
            load_frozen=lambda path: (read_json(path), file_sha256(path)),
            verify_frozen=lambda path, expected_sha256: {"ok": file_sha256(path) == expected_sha256})
        monkeypatch.setattr(ravd, "freeze_v4", provider, raising=False)
        return ["--frozen", str(self.frozen), "--unlock", str(self.token)]

    def result(self, stem):
        return read_json(self.out / f"{stem}.json")["result"]


@pytest.fixture
def case(tmp_path):
    return Case(tmp_path)


def test_imports_do_not_load_v4_training_or_freeze():
    code = """
import importlib, pkgutil, sys
import analysis.ravd_v4 as package
class Forbidden:
    def find_spec(self, fullname, path, target=None):
        assert fullname not in ('experiments.ravd.single_v4', 'experiments.ravd.freeze_v4'), fullname
sys.meta_path.insert(0, Forbidden())
for module in pkgutil.iter_modules(package.__path__, package.__name__ + '.'):
    importlib.import_module(module.name)
"""
    subprocess.run([sys.executable, "-c", code], check=True)


def test_collect_requires_the_whole_registered_matrix_and_selected_artifacts(case):
    assert main(["collect", *case.common]) == 0
    inv = case.result("collect")
    assert inv["complete"] and (inv["expected"], inv["completed"]) == (80, 80)
    assert inv["groups"] == {"main": {"expected": 60, "completed": 60}, "mechanism": {"expected": 20, "completed": 20}}
    assert all(r["selected_epoch"] == 1 and r["training_wall_seconds"] == 3 for r in inv["runs"].values())
    assert not list(case.root.rglob("last.pt"))

    configs = list(case.cfg.values())
    dirs = [case.directory(c) for c in configs]
    shutil.rmtree(dirs[0])
    (dirs[1] / "selected.pt").write_bytes(b"")
    evaluate.write_json(dirs[2] / "config.json", {**configs[2], "batch_size": 42})
    record = dirs[3] / "run_record.json"
    evaluate.write_json(record, {**read_json(record), "selected_epoch": 2})
    unknown = dirs[4].parent / "unregistered"
    unknown.mkdir()
    (unknown / "config.json").write_text("{}")
    queue = dirs[4].parent / "_queue" / "workers"
    queue.mkdir(parents=True)
    evaluate.write_json(queue / "jobs.json", {"jobs": [{"run_name": dirs[4].name, "status": "running"}]})
    dirs[5].rename(case.root / "runs" / "step4_mechanism" / dirs[5].name)
    assert main(["collect", *case.common]) == 1
    inv = case.result("collect")
    assert inv["completed"] == 74 and not inv["complete"]
    assert set(inv["missing"]) == {d.name for d in dirs[:2]}
    assert set(inv["failed"]) == {dirs[i].name for i in (2, 3, 5)}
    assert inv["unfinished"] == [dirs[4].name] and inv["unregistered"] == [unknown.name]
    assert "batch_size" in inv["issues"][dirs[2].name]["reason"]
    assert "earliest" in inv["issues"][dirs[3].name]["reason"]
    assert main(["gate", *case.common]) == main(["report", *case.common]) == 1


def test_preregistration_and_code_drift_are_rejected(case, capsys):
    last = case.reg["jobs"].pop()
    case.save()
    assert main(["collect", *case.common]) == 1
    assert "preregistered job" in capsys.readouterr().err
    case.reg["jobs"].append(last)
    case.reg["statistics"]["script_sha256"] = "0" * 64
    case.save()
    assert main(["collect", *case.common]) == 1
    assert "statistics differs" in capsys.readouterr().err


def test_collect_finds_external_run_root_from_generated_config_index(case):
    new_root = case.root / "separate-run-root"
    (case.root / "runs").rename(new_root)
    index = {}
    for group in ("main", "mechanism"):
        folder = new_root / ("step4_" + group)
        cfg = read_json(next(folder.glob("*/config.json")))
        cfg_path = case.root / (cfg["run_name"] + ".json")
        evaluate.write_json(cfg_path, {**cfg, "output_dir": str(folder)})
        index[group] = [cfg_path.name]
    evaluate.write_json(case.root / "step4_job_configs.json", index)
    assert main(["collect", *case.common]) == 0
    assert case.result("collect")["completed"] == 80


@pytest.mark.parametrize("enabled,expected", [(True, "stop"), (False, "proceed")])
def test_gate_enabled_and_disabled_at_exact_zero(case, enabled, expected):
    case.zero_gate()
    case.reg["validation_gate"]["enabled"] = enabled
    case.save()
    assert main(["gate", *case.common]) == 0
    gate = case.result("gate")
    assert gate["enabled"] is enabled and gate["decision"] == expected
    cub = gate["datasets"]["cub"]
    assert cub["seed_ids"] == SEEDS and cub["per_seed_pp"] == [100, -100, 0, 0, 0]
    assert cub["mean_pp"] == 0 and cub["mean_pp_exact"] == "0"
    assert gate["datasets"]["aircraft"]["mean_pp"] == 100


def test_gate_uses_macro_recall_and_checks_manifest_order(case, capsys):
    cfg = case.cfg["cub", "mnv3l", MAIN, SEEDS[0]]
    case.predict(cfg, [True, True, False, False])
    assert main(["gate", *case.common]) == 0
    gate = case.result("gate")
    assert gate["decision"] == "proceed"
    assert gate["datasets"]["cub"]["per_seed_pp"] == pytest.approx([100 / 3, 100, 100, 100, 100])
    assert gate["datasets"]["cub"]["mean_pp_exact"] == "260/3"
    path = case.directory(cfg) / "val_predictions_selected.npz"
    with np.load(path) as arrays:
        reordered = {key: arrays[key][::-1] for key in arrays.files}
    evaluate.write_predictions(path, reordered)
    assert main(["gate", *case.common]) == 1
    assert "differ from the val manifest" in capsys.readouterr().err


@pytest.mark.parametrize("expected,word", [
    ("meets_criterion", "达到标准"), ("excludes_prespecified_gain", "排除预设收益"), ("undecided", "未决")])
def test_validation_report_outcomes_families_directions_and_flips(case, expected, word):
    if expected == "undecided":
        case.zero_gate()
    elif expected == "excludes_prespecified_gain":
        for seed in SEEDS:
            case.predict(case.cfg["cub", "mnv3l", MAIN, seed], False)
            case.predict(case.cfg["cub", "mnv3l", COMP, seed], True)
    assert main(["report", "--split", "val", *case.common]) == 0
    result = case.result("report-val")
    md = (case.out / "report-val.md").read_text()
    assert all(s in md for s in ("主表", "机制对照", "H1 主比较", "H2 机制比较", "reported 比较", "逐种子配对差", "由对转错", word))
    assert result["settings"]["n_boot"] == 20_000 and result["settings"]["rng_seed"] == single_stats.RNG_SEED
    assert result["settings"]["threshold_pp"] == .5
    cub, aircraft = result["h1"]["contrasts"]
    assert cub["outcome"] == expected and cub["coverage"] == .975
    assert aircraft["outcome"] == "meets_criterion"
    assert result["h2"]["tested"] == (expected == "meets_criterion")
    assert [r["name"] for r in result["h2"]["contrasts"]] == [p["name"] for p in case.reg["secondary_family"]]
    assert [r["name"] for r in result["reported"]] == [p["name"] for p in case.reg["reported"]]
    for r in result["reported"]:
        if r["student"] == "effb0":
            assert r["direction_only"] and r["direction"] == "negative" and "interval_pp" not in r
        else:
            assert r["comparator"] == SDD and r["coverage"] == .95
    flips = [sum(c) for c in cub["flips"]["correct_to_wrong"]]
    expected_flips = {"meets_criterion": [0] * 5, "excludes_prespecified_gain": [4] * 5, "undecided": [0, 4, 0, 0, 0]}
    assert flips == expected_flips[expected]
    assert cub["per_seed"]["seed_ids"] == SEEDS
    assert main(["gate", *case.common]) == 0 and case.result("gate") == result["gate"]
    assert set(result["datasets"]["aircraft"]["students"]["mnv3l"]) == set(METHODS.values())
    assert read_json(case.out / "report-val.json")["frozen_digest"] is None


TEST_COMMANDS = (["generate-test"], ["confirm"], ["report", "--split", "test"])


def test_all_test_entries_require_unlock_and_recompute_gate_before_test_io(case, monkeypatch, capsys):
    auth = case.authorize(monkeypatch)
    original = Inputs.catalog

    def val_only(self, run):
        assert self.split == "val", "read test manifest before authorization and validation gate"
        return original(self, run)

    monkeypatch.setattr(Inputs, "catalog", val_only)
    for cmd in TEST_COMMANDS:
        assert main([*cmd, *case.common, *auth[:2]]) == 1
        assert "requires --frozen and --unlock" in capsys.readouterr().err
    case.token.write_text("wrong")
    assert main(["confirm", *case.common, *auth]) == 1 and "TEST_UNLOCK" in capsys.readouterr().err
    case.token.write_text(file_sha256(case.frozen))
    assert main(["gate", *case.common]) == 0 and case.result("gate")["decision"] == "proceed"
    case.zero_gate()
    for cmd in TEST_COMMANDS:
        assert main([*cmd, *case.common, *auth]) == 1
        assert "test remains sealed" in capsys.readouterr().err
    assert not list(case.root.rglob("test_predictions_selected.npz"))


def test_a_matching_unlock_cannot_authorize_a_different_registration_or_label(case, monkeypatch, capsys):
    auth = case.authorize(monkeypatch)
    record = read_json(case.frozen)
    for wrong in ({**record, "label": "v3"},
                  {**record, "preregistration": {**record["preregistration"], "sha256": "0" * 64}}):
        evaluate.write_json(case.frozen, wrong)
        case.token.write_text(file_sha256(case.frozen))
        assert main(["confirm", *case.common, *auth]) == 1
        assert "must match" in capsys.readouterr().err
    evaluate.write_json(case.frozen, record)
    case.token.write_text(file_sha256(case.frozen))
    monkeypatch.setattr(ravd.freeze_v4, "verify_frozen", lambda *a, **kw: {"ok": False})
    assert main(["confirm", *case.common, *auth]) == 1
    assert "frozen code differs" in capsys.readouterr().err


def test_generation_checks_membership_manifests_receipts_and_can_retry(case, monkeypatch, capsys):
    cfg, other = list(case.cfg.values())[:2]
    auth = case.authorize(monkeypatch, [cfg])
    monkeypatch.setattr(students, "build_student", TinyStudent)
    args = ["generate-test", *case.common, *auth, "--device", "cpu", "--num-workers", "0"]
    assert main([*args, "--run", other["run_name"]]) == 1 and "authorized" in capsys.readouterr().err
    assert main(args) == 1 and "manifest differs" in capsys.readouterr().err
    assert main([*args, *case.manifests]) == 0
    path = case.directory(cfg) / "test_predictions_selected.npz"
    before = file_sha256(path)
    assert main([*args, *case.manifests]) == 0 and file_sha256(path) == before
    path.write_bytes(path.read_bytes() + b"corrupt")
    assert main([*args, *case.manifests]) == 1 and "receipt" in capsys.readouterr().err


def test_authorized_confirmation_and_official_report_with_gate_disabled(case, monkeypatch):
    case.zero_gate()
    case.reg["validation_gate"]["enabled"] = False
    case.save()
    auth = case.authorize(monkeypatch)
    monkeypatch.setattr(students, "build_student", TinyStudent)
    args = [*case.common, *auth, *case.manifests]
    assert main(["generate-test", *args, "--device", "cpu", "--num-workers", "0"]) == 0
    assert main(["report", *args, "--split", "test"]) == 0
    report = read_json(case.out / "report-test.json")
    assert len(report["sources"]["test_metrics"]) == 80
    for (dataset, student, method, _), cfg in case.cfg.items():
        if (student, method) == ("effb0", SDD) or (dataset == "aircraft" and method in (FIXED, DONOR)):
            (case.directory(cfg) / "test_predictions_selected.npz").unlink()
    assert main(["confirm", *args]) == 0
    product = read_json(case.out / "confirm.json")
    assert product["frozen_digest"] == file_sha256(case.frozen)
    assert product["split"] == "test" and len(product["sources"]["test_metrics"]) == 60
    for field in ("h1", "h2", "reported", "gate"):
        assert product["result"][field] == report["result"][field]
    assert product["result"]["gate"]["decision"] == "proceed"
    assert all(r["outcome"] == "excludes_prespecified_gain" for r in product["result"]["h1"]["contrasts"])
    assert "官方测试集" in (case.out / "report-test.md").read_text()
