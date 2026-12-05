from __future__ import annotations

import shutil

import pytest

from analysis.ravd_step3.__main__ import main
from analysis.ravd_step3.matrix import Matrix, read_json
from analysis.ravd_step3.predictions import Inputs
from experiments.ravd import freeze, students, train
from experiments.ravd.evaluate import write_json
from .fixtures import Case, TinyStudent


def test_inventory_reports_missing_failed_and_config_drift(tmp_path):
    case = Case(tmp_path)
    names = list(case.configs)
    shutil.rmtree(case.directory(names[0]))
    path = case.directory(names[1]) / "config.json"
    write_json(path, {**read_json(path), "batch_size": 7})
    path = case.directory(names[2]) / "run_record.json"
    write_json(path, {**read_json(path), "status": "nan"})
    (case.directory(names[3]) / "last.pt").unlink()
    assert main(["collect", *case.common]) == 1
    inv = read_json(case.out / "collect.json")["result"]
    assert set(inv["missing"]) == {names[0], names[3]}
    assert set(inv["failed"]) == {names[1], names[2]}
    assert "batch_size" in inv["issues"][names[1]]["reason"]
    assert "nan" in inv["issues"][names[2]]["reason"]
    assert not inv["complete"] and inv["completed"] == len(names) - 4
    for command in ("stop-rule", "mechanism", "report", "h3"):
        assert main([command, *case.common]) == 1


def test_zero_boundary_stops_even_with_a_valid_unlock(tmp_path, capsys):
    case = Case(tmp_path)
    case.authorize()
    for run in case.configs.values():
        if run["dataset"] == "cub":
            case.prediction(run, True)
    assert main(["collect", *case.common]) == main(["stop-rule", *case.common]) == 0
    stop = read_json(case.out / "stop-rule.json")["result"]
    assert stop["datasets"]["cub"]["per_seed_pp"] == [0] * 5
    assert stop["datasets"]["cub"]["mean_pp"] == 0 and stop["decision"] == "stop"
    assert stop["datasets"]["aircraft"]["mean_pp"] == 100
    assert main(["generate-test", *case.common, *case.auth, *case.full_paths]) == 1
    assert "test remains sealed" in capsys.readouterr().err
    assert main(["report", *case.common]) == 0
    assert "保持测试封存" in (case.out / "report-val.md").read_text()
    assert not list((tmp_path / "runs").rglob("test_predictions*.npz"))


def test_collect_distinguishes_queue_failure_from_archived_attempt(tmp_path):
    case = Case(tmp_path)
    first, second = list(case.configs)[:2]
    p = case.directory(first)
    p.rename(p.with_name(first + ".failed1"))
    queue = p.parent / "_queue" / "step3_main_replay"
    queue.mkdir(parents=True)
    write_json(queue / "jobs.json", {"jobs": [{"run_name": first, "status": "failed"},
                                              {"run_name": second, "status": "running"}]})
    inv = Matrix(tmp_path, case.registration).inventory()
    assert inv["failed"] == [first] and inv["unfinished"] == [second]
    assert not inv["missing"] and not inv["unregistered"]


def test_wall_clock_limit_comes_from_same_registered_main_run(tmp_path):
    case = Case(tmp_path, wall=True)
    assert Matrix(tmp_path, case.registration).inventory()["complete"]
    cfg = next(job for job in case.configs.values() if train.WALL_CLOCK_LIMIT in job)
    directory = case.directory(cfg["run_name"])
    cfg[train.WALL_CLOCK_LIMIT] -= .25
    write_json(directory / "config.json", cfg)
    path = directory / "run_record.json"
    write_json(path, {**read_json(path), train.WALL_CLOCK_LIMIT: cfg[train.WALL_CLOCK_LIMIT],
                      "config_sha256": train.config_sha256(cfg)})
    inv = Matrix(tmp_path, case.registration).inventory()
    assert inv["failed"] == [cfg["run_name"]]
    assert "wall-clock limit differs from" in inv["issues"][cfg["run_name"]]["reason"]


def test_sealed_commands_require_both_records_and_token_before_prediction_io(tmp_path, monkeypatch, capsys):
    case = Case(tmp_path)
    case.authorize()
    monkeypatch.setattr(Inputs, "prediction", lambda *args: pytest.fail("prediction read before authorization"))
    for command in ("confirm", "generate-test", "h3", "mechanism", "report"):
        split = [] if command in ("confirm", "generate-test") else ["--split", "test"]
        assert main([command, *split, *case.common]) == 1
        assert "test requires" in capsys.readouterr().err
    case.token.write_text("wrong")
    assert main(["confirm", *case.common, *case.auth]) == 1
    assert "TEST_UNLOCK" in capsys.readouterr().err
    case.token.unlink()
    freeze.write_unlock(case.frozen, case.token)
    # A valid freeze referring to a different canonical preregistration cannot unlock this one.
    other = read_json(case.registration)
    other["selection_rules"]["description"] = "independent registration"
    case.registration.write_bytes(freeze.canonical_bytes(other))
    assert main(["confirm", *case.common, *case.auth]) == 1
    assert "TEST_UNLOCK" in capsys.readouterr().err


def test_code_drift_denies_test_without_touching_the_freeze_tree(tmp_path, monkeypatch):
    case = Case(tmp_path)
    case.authorize()
    matrix = Matrix(tmp_path, case.registration)
    root = tmp_path / "different_code"
    root.mkdir()
    monkeypatch.setattr(freeze, "_CODE_ROOT", root)
    with pytest.raises(PermissionError, match="code changed"):
        Inputs(matrix, "test", frozen=case.frozen, unlock=case.token)


def test_separate_full_manifest_checkpoint_membership_and_prediction_receipt(tmp_path, monkeypatch, capsys):
    case = Case(tmp_path)
    name, other = list(case.configs)[:2]
    case.authorize([name])
    monkeypatch.setattr(students, "build_student", TinyStudent)
    args = ["generate-test", *case.common, *case.auth, "--device", "cpu", "--num-workers", "0"]
    assert main(args) == 1 and "manifest differs" in capsys.readouterr().err
    assert main([*args, *case.full_paths, "--run", other]) == 1 and "authorized" in capsys.readouterr().err
    assert main([*args, *case.full_paths]) == 0
    assert main([*args, *case.full_paths]) == 0
    path = case.directory(name) / "test_predictions_selected.npz"
    path.write_bytes(path.read_bytes() + b"other run")
    assert main([*args, *case.full_paths]) == 1 and "evaluation receipt" in capsys.readouterr().err
