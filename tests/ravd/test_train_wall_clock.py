"""Wall-clock-limited training: stopping at epoch ends, selection among finished epochs, budget lookup."""
from __future__ import annotations

import json
import math
from pathlib import Path

import pytest
import torch

from experiments.ravd import train
from tests.ravd._support import make_job
from tests.ravd.test_train import StubStudent

TRAIN_SECONDS, VAL_SECONDS = 1.0, 0.5  # exactly representable, so boundary sums are exact
EPOCH_SECONDS = TRAIN_SECONDS + VAL_SECONDS
TIMING_KEYS = {"train_seconds", "val_seconds", "wall_seconds"}
ORIGINAL_RECORD_KEYS = {
    "config_sha256", "code_sha256", "code_files_sha256", "input_sha256", "device", "torch_version",
    "cuda_version", "cudnn_version", "gpu_name", "gpu_uuid", "initial_state_sha256", "status",
    "selected_epoch", "peak_memory_bytes", "total_seconds"}
LIMIT_RECORD_KEYS = {"wall_clock_limit_seconds", "wall_clock_used_seconds", "stopped_epoch",
                     "stopped_by_wall_clock"}


@pytest.fixture
def fake_clock(monkeypatch):
    """Each epoch costs TRAIN_SECONDS of training and VAL_SECONDS of validation on a fake clock.

    ``scores`` (when set) replaces the validation macro recall of epoch i with ``scores[i - 1]``.
    """
    state = {"now": 0.0, "evaluations": 0, "scores": None}
    train_epoch, evaluate_model = train._train_epoch, train.evaluate_model

    def timed_train_epoch(*args):
        entry = train_epoch(*args)
        state["now"] += TRAIN_SECONDS
        return entry

    def timed_evaluate(*args, **kwargs):
        predictions, metrics = evaluate_model(*args, **kwargs)
        state["now"] += VAL_SECONDS
        state["evaluations"] += 1
        if state["scores"] is not None:
            metrics = {**metrics, "macro_recall": state["scores"][state["evaluations"] - 1]}
        return predictions, metrics

    monkeypatch.setattr(train, "perf_counter", lambda: state["now"])
    monkeypatch.setattr(train, "_train_epoch", timed_train_epoch)
    monkeypatch.setattr(train, "evaluate_model", timed_evaluate)
    return state


def _job(tmp_path, name, limit=None, **updates):
    root = tmp_path / name
    root.mkdir()
    config = {**make_job(root), "run_name": name, "epochs": 4, **updates}
    if limit is not None:
        config["wall_clock_limit_seconds"] = limit
    return config


def _run(config):
    record = train.run_training(config, device="cpu", num_workers=0, student_factory=StubStudent)
    directory = Path(config["output_dir"]) / config["run_name"]
    history = json.loads((directory / "history.json").read_text())
    return record, history, directory


def _epoch(directory, name):
    return torch.load(directory / name, weights_only=True)["epoch"]


def test_config_field_is_optional_and_validated(tmp_path):
    config = make_job(tmp_path)
    assert train.validate_config(config) == config and "wall_clock_limit_seconds" not in config
    for good in (1, 0.25, 3600.0):
        train.validate_config({**config, "wall_clock_limit_seconds": good})
    for bad in (0, -1.0, math.nan, math.inf, True, "60", None, [60]):
        with pytest.raises(ValueError, match="wall_clock_limit_seconds"):
            train.validate_config({**config, "wall_clock_limit_seconds": bad})


def test_unset_limit_keeps_original_record_and_training(tmp_path):
    plain_config = _job(tmp_path, "plain")
    plain, plain_history, plain_dir = _run(plain_config)
    assert set(plain) == ORIGINAL_RECORD_KEYS
    assert plain["config_sha256"] == train.config_sha256(plain_config)
    assert [entry["epoch"] for entry in plain_history] == [1, 2, 3, 4]
    assert all(set(entry) >= TIMING_KEYS for entry in plain_history)

    # A limit that is never reached changes only the record's limit fields, not training or selection.
    loose, loose_history, loose_dir = _run(_job(tmp_path, "loose", limit=1e9))
    assert set(loose) == ORIGINAL_RECORD_KEYS | LIMIT_RECORD_KEYS
    assert (loose["stopped_epoch"], loose["stopped_by_wall_clock"]) == (4, False)
    assert loose["selected_epoch"] == plain["selected_epoch"]
    strip = lambda rows: [{k: v for k, v in row.items() if k not in TIMING_KEYS} for row in rows]
    assert strip(loose_history) == strip(plain_history)
    for name in ("selected.pt", "last.pt"):
        a = torch.load(plain_dir / name, weights_only=True)["model_state_dict"]
        b = torch.load(loose_dir / name, weights_only=True)["model_state_dict"]
        assert a.keys() == b.keys() and all(torch.equal(a[k], b[k]) for k in a)


@pytest.mark.parametrize("limit, stopped", [(2 * EPOCH_SECONDS, 2), (2 * EPOCH_SECONDS - 0.25, 2),
                                            (2 * EPOCH_SECONDS + 0.25, 3)])
def test_stops_at_the_first_epoch_end_reaching_the_limit(tmp_path, fake_clock, limit, stopped):
    record, history, directory = _run(_job(tmp_path, "boundary", limit=limit))
    assert [entry["epoch"] for entry in history] == list(range(1, stopped + 1))
    assert all(entry["train_seconds"] + entry["val_seconds"] == EPOCH_SECONDS for entry in history)
    assert record["status"] == "completed"
    assert record["wall_clock_limit_seconds"] == limit
    assert record["wall_clock_used_seconds"] == stopped * EPOCH_SECONDS >= limit
    assert (record["stopped_epoch"], record["stopped_by_wall_clock"]) == (stopped, True)
    assert _epoch(directory, "last.pt") == stopped
    assert fake_clock["evaluations"] == stopped


def test_selection_ties_take_earliest_among_finished_epochs_only(tmp_path, fake_clock):
    # Epoch 4 would win, but the limit ends training after epoch 3; epochs 2 and 3 tie.
    fake_clock["scores"] = [0.2, 0.6, 0.6, 0.9]
    record, history, directory = _run(_job(tmp_path, "tie", limit=3 * EPOCH_SECONDS))
    assert [entry["val_metrics"]["macro_recall"] for entry in history] == [0.2, 0.6, 0.6]
    assert (record["stopped_epoch"], record["stopped_by_wall_clock"]) == (3, True)
    assert record["selected_epoch"] == _epoch(directory, "selected.pt") == 2


def test_limit_shorter_than_one_epoch_still_finishes_and_selects_epoch_one(tmp_path, fake_clock):
    record, history, directory = _run(_job(tmp_path, "short", limit=0.1))
    assert len(history) == 1 and history[0]["val_metrics"] is not None
    assert record["status"] == "completed" and record["selected_epoch"] == 1
    assert record["wall_clock_used_seconds"] == EPOCH_SECONDS > record["wall_clock_limit_seconds"]
    assert (record["stopped_epoch"], record["stopped_by_wall_clock"]) == (1, True)
    assert _epoch(directory, "selected.pt") == _epoch(directory, "last.pt") == 1


def test_limit_reached_on_the_last_planned_epoch_is_not_a_limit_stop(tmp_path, fake_clock):
    record, history, _ = _run(_job(tmp_path, "exact_end", limit=4 * EPOCH_SECONDS))
    assert len(history) == 4
    assert (record["stopped_epoch"], record["stopped_by_wall_clock"]) == (4, False)


def test_reference_budget_from_main_run_reproduces_its_duration(tmp_path, fake_clock):
    main, main_history, _ = _run(_job(tmp_path, "main", epochs=3))
    budget = train.training_wall_seconds(main, main_history)
    assert budget == 3 * EPOCH_SECONDS
    record, history, _ = _run(_job(tmp_path, "matched", limit=budget, epochs=10))
    assert len(history) == 3 and record["wall_clock_used_seconds"] == budget
    assert train.training_wall_seconds(record, history) == budget


def test_reference_budget_rejects_unusable_runs():
    row = lambda epoch, val=0.5: {"epoch": epoch, "train_seconds": 1.0, "val_seconds": val}
    record = {"status": "completed"}
    assert train.training_wall_seconds(record, [row(1), row(2)]) == 3.0
    assert train.training_wall_seconds({**record, "stopped_epoch": 2}, [row(1), row(2)]) == 3.0
    for bad_record, bad_history, message in [
            ({"status": "nan"}, [row(1)], "completed"),
            ({}, [row(1)], "completed"),
            (record, [], "nonempty"),
            (record, [row(2)], "consecutive"),
            (record, [row(1), row(1)], "consecutive"),
            ({**record, "stopped_epoch": 3}, [row(1), row(2)], "stopped_epoch"),
            (record, [row(1, None)], "val_seconds"),
            (record, [row(1, math.nan)], "val_seconds"),
            (record, [{"epoch": 1, "train_seconds": -1.0, "val_seconds": 0.5}], "train_seconds"),
            (record, [row(1, 0.0) | {"train_seconds": 0.0}], "positive")]:
        with pytest.raises(ValueError, match=message):
            train.training_wall_seconds(bad_record, bad_history)
