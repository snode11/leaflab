from __future__ import annotations

import json
from pathlib import Path
import textwrap

import pytest

from analysis.ravd_step3 import setup_table


JOBS = '''
from experiments.ravd import step3_base as step3
SEEDS = (5, 6, 7)
SHORT_SEEDS = (5, 6)
DEV_SEEDS = (1, 2)
MULTIPLIERS = (0.5, 2.0)
STUDENTS = {"mnv3l": "mobilenet_v3_large", "effb0": "efficientnet_b0"}
TEACHERS = ("dinov2", "vitb16")
STRONG_TEACHER, WEAK_TEACHER = TEACHERS
PRIMARY = ("cub", "aircraft")
CEILING = ("flowers", STRONG_TEACHER, "effb0")
DEV_SETTING = ("cub", STRONG_TEACHER, "mnv3l")
SETTINGS = (*((d, STRONG_TEACHER, s) for d in PRIMARY for s in STUDENTS), CEILING)
STANDARD_EPOCHS, STRONG_EPOCHS, WALL_EPOCHS = 7, 21, 70
STRONG_METHODS = ("A", "crop_replay")
WALL = "wall_clock"
EXPECTED_FITS = {"main": 12, "strong": 4, WALL: 2, "weak_dev": 3}
SCALE_TARGET = {"crop_replay": "crop", "region_uniform": "crop", "edge_rank": "edges"}
GROUP_LAYOUT = {
    "main": ([(d, STRONG_TEACHER, s) for d in PRIMARY for s in STUDENTS], SEEDS),
    "strong": ([(d, STRONG_TEACHER, "mnv3l") for d in PRIMARY], SEEDS),
    WALL: ([CEILING], SHORT_SEEDS),
}
BUDGET = step3.BUDGET_UNIFORM
UNREADABLE = step3.make_budget()
MARKER = open("marker.txt", "w")
'''
STEP3 = '''
import torch
BUDGET_UNIFORM = "region_budget_uniform"
def make_budget():
    return torch.zeros(1)
'''
CONFIGS = '''
_TRAIN_DEFAULTS = {"batch_size": 6, "epochs": 7, "lr_head": 3e-4, "lr_encoder": 1e-5, "weight_decay": 0.02,
                   "drop_last": True, "selection_metric": "macro_recall"}
_SINGLE_VIEW_DEFAULTS = {"mobilenet_v3_large": {"input_resolution": 320, "trainable_stages": 10},
                         "efficientnet_b0": {"input_resolution": 240, "trainable_stages": 5}}
'''
STUDENTS = 'SINGLE_VIEW_BLOCKS = {"mobilenet_v3_large": 16, "efficientnet_b0": 8}\n'
LOSSES = 'TEMPERATURE = 3.0\n'
FLIP = 'from .single_step3_jobs import STRONG_EPOCHS\nFLIP_PROBABILITY = 0.4\n'
TRAIN = '''
import torch
def _optimizer(model, config):
    return torch.optim.SGD(model.parameters(), lr=config["lr_head"])
'''
AUDIT = {"seeds": [1, 2], "gradient_ratios": {"crop_replay": 1.23456, "region_uniform": 0.5},
         "selected_candidates": {"G": "G_050", "crop_replay": "crop_replay_x100",
                                 "region_uniform": "region_uniform_x25"}}


def _repo(root: Path, **overrides):
    files = {"single_step3_jobs.py": JOBS, "step3_base.py": STEP3, "configs.py": CONFIGS, "students.py": STUDENTS,
             "losses.py": LOSSES, "single_flip.py": FLIP, "train.py": TRAIN, **overrides}
    folder = root / "experiments" / "ravd"
    folder.mkdir(parents=True)
    for name, text in files.items():
        (folder / name).write_text(textwrap.dedent(text), encoding="utf-8")
    audit = root / "returns" / "开发" / "audit.json"
    audit.parent.mkdir(parents=True)
    audit.write_text(json.dumps(AUDIT), encoding="utf-8")
    return audit.relative_to(root).as_posix()


def _rows(text, label):
    return [line for line in text.splitlines() if line.startswith(label + " &")]


def test_values_come_from_synthetic_configuration(tmp_path, monkeypatch):
    audit = _repo(tmp_path)
    monkeypatch.chdir(tmp_path)
    text = setup_table.generate(tmp_path, audit)

    expected = {"Optimizer": r"\texttt{SGD}", "Learning rate, head": "0.0003", "Learning rate, encoder": "$10^{-5}$",
                "Weight decay": "0.02", "Batch size": "6", "Drop last batch": "yes",
                "Epochs, standard recipe": "7", "Epochs, strong recipe": "21",
                "Flip probability, strong recipe": "0.4", "Epoch cap, equal wall clock": "70",
                "KD temperature $T$": "3", "Coefficient multiplier candidates": "0.5, 2",
                "Development seeds": "1, 2", "Confirmation seeds": "5, 6, 7", "Ceiling and wall-clock seeds": "5, 6",
                "Methods, strong recipe": "$G$, Crop replay"}
    for label, value in expected.items():
        (row,) = _rows(text, label)
        assert row.split(" & ")[1] == value, row
    (row,) = _rows(text, "Learning rate, head")
    assert row.endswith("% source: experiments/ravd/configs.py::_TRAIN_DEFAULTS[\"lr_head\"]")
    (row,) = _rows(text, "Development seeds")
    assert "returns/开发/audit.json::seeds" in row.split("%", 1)[1]
    assert "开发" not in row.split("%", 1)[0]

    (row,) = _rows(text, "MobileNetV3-Large")
    assert row.split(" & ")[1:4] == ["320", "10", "16"]
    (row,) = _rows(text, "Main table")
    assert row.split(" & ")[1:5] == ["C/D/M; C/D/E; A/D/M; A/D/E", "5, 6, 7", "7", "12"]
    (row,) = _rows(text, "Strong recipe")
    assert row.split(" & ")[3:5] == ["21", "4"]
    (row,) = _rows(text, "Equal wall clock")
    assert row.split(" & ")[1:5] == ["F/D/E", "5, 6", "70", "2"]
    (row,) = _rows(text, "Weak-teacher development")
    assert row.split(" & ")[1:5] == ["C/D/M", "1, 2", "7", "3"]


def test_server_values_are_pending_and_audit_values_are_cited(tmp_path):
    audit = _repo(tmp_path)
    text = setup_table.generate(tmp_path, audit)

    (dev,) = [line for line in text.splitlines() if "(development) &" in line]
    assert dev.split(" & ")[1] == "0.5"
    settings = [line for line in text.splitlines() if "$\\times$" in line and "development" not in line
                and line.count(" & ") == 2]
    assert len(settings) == 5 and all(row.split(" & ")[1] == setup_table.PENDING for row in settings)
    assert all("not in the repository (seed-17 G configuration" in row for row in settings)

    (replay,) = _rows(text, "Crop replay")
    cells = replay.split(" \\\\")[0].split(" & ")
    assert cells[1:4] == ["crop", "1.235", "1"]
    assert cells[4:] == [setup_table.PENDING] * 5
    assert 'gradient_ratios["crop_replay"]' in replay and 'selected_candidates["crop_replay"]' in replay
    (edge,) = _rows(text, "Edge rank")
    assert edge.split(" \\\\")[0].split(" & ")[2:] == [setup_table.PENDING] * 7

    (row,) = _rows(text, "Replay multiplier in the main method")
    assert row.split(" & ")[1] == "1"
    for label in ("Main method", "Comparator $C^*$", "Entropy-gate multiplier"):
        (row,) = _rows(text, label)
        assert row.split(" & ")[1] == setup_table.PENDING
    assert text.count(r"\caption{\pending{caption}}") == 6


def test_without_audit_development_values_are_pending(tmp_path):
    _repo(tmp_path)
    text = setup_table.generate(tmp_path, None)
    for label in ("Development seeds", "Replay multiplier in the main method"):
        (row,) = _rows(text, label)
        assert row.split(" & ")[1] == setup_table.PENDING
    (dev,) = [line for line in text.splitlines() if "(development) &" in line]
    assert dev.split(" & ")[1] == setup_table.PENDING
    assert "audit.json" not in text


def test_constants_are_read_without_running_module_code(tmp_path, monkeypatch):
    _repo(tmp_path)
    monkeypatch.chdir(tmp_path)
    jobs = setup_table.Repository(tmp_path)["jobs"]
    assert jobs.get("BUDGET") == "region_budget_uniform"
    assert "UNREADABLE" not in jobs.values and "MARKER" not in jobs.values
    assert not (tmp_path / "marker.txt").exists()
    with pytest.raises(setup_table.Unavailable):
        jobs.get("UNREADABLE")


def test_unavailable_required_constant_fails(tmp_path):
    _repo(tmp_path, **{"losses.py": "import torch\nTEMPERATURE = torch.tensor(4.0)\n"})
    with pytest.raises(setup_table.Unavailable, match="TEMPERATURE"):
        setup_table.generate(tmp_path, None)


def test_inconsistent_strong_epochs_fail(tmp_path):
    _repo(tmp_path, **{"single_flip.py": "STRONG_EPOCHS = 60\nFLIP_PROBABILITY = 0.5\n"})
    with pytest.raises(ValueError, match="STRONG_EPOCHS"):
        setup_table.generate(tmp_path, None)


def test_audit_without_required_fields_fails(tmp_path):
    audit = _repo(tmp_path)
    (tmp_path / audit).write_text(json.dumps({"seeds": [1, 2]}), encoding="utf-8")
    with pytest.raises(ValueError, match="selected_candidates"):
        setup_table.generate(tmp_path, audit)


def test_cli_writes_and_checks(tmp_path, capsys):
    audit = _repo(tmp_path)
    args = ["--root", str(tmp_path), "--audit", audit, "--out", "paper/appendix_setup.tex"]
    assert setup_table.main(args) == 0
    out = tmp_path / "paper" / "appendix_setup.tex"
    assert out.read_text(encoding="utf-8") == setup_table.generate(tmp_path, audit)
    assert setup_table.main([*args, "--check"]) == 0
    out.write_text(out.read_text(encoding="utf-8") + "%\n", encoding="utf-8")
    assert setup_table.main([*args, "--check"]) == 1
    assert "differs" in capsys.readouterr().err


@pytest.mark.parametrize("value, rendered", [(1e-3, "$10^{-3}$"), (1e-4, "$10^{-4}$"), (0.25, "0.25"), (4.0, "4"),
                                             (12, "12"), (False, "no"), (None, setup_table.PENDING),
                                             ("macro_recall", r"\texttt{macro\_recall}")])
def test_number_formatting(value, rendered):
    assert setup_table.number(value) == rendered


def test_source_text_is_escaped_and_breakable():
    assert setup_table.src('a_b.py: X["y"]') == r'\setupsrc{a\_\allowbreak{}b.py: X\allowbreak{}["y"]}'
