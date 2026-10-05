import dataclasses
import json

import pytest

from experiments.leaf_second_opinion.admission import expected_keys
from experiments.leaf_second_opinion.contracts import CollectionError, Limits, SessionSpec
from experiments.leaf_second_opinion.journal import CollectionJournal, inspect_collection


def session(admitted):
    key = expected_keys(admitted, purpose="production")[0]
    return SessionSpec("production", "compact", 0, (key,))


def test_reserve_is_durable_and_duplicate_refused(tmp_path, admitted):
    root = tmp_path / "run"
    with CollectionJournal.create(root, admitted, Limits()) as journal:
        spec = session(admitted)
        load = journal.reserve_load(spec)
        reservation = journal.reserve_attempt(spec.keys[0], load.load_id)
        assert reservation.sequence == 1
        assert len(list((root/"events").glob("*"))) == 2
        with pytest.raises(CollectionError):
            journal.reserve_attempt(spec.keys[0], load.load_id)
    partial = inspect_collection(root, admitted)
    assert partial.status == "partial"
    assert len(partial.attempts) == 1
    assert partial.attempts[0].status == "unknown"
    with pytest.raises(CollectionError):
        CollectionJournal.create(root, admitted, Limits())


def test_writer_excluded(tmp_path, admitted):
    root = tmp_path / "run"
    with CollectionJournal.create(root, admitted, Limits()):
        with pytest.raises(CollectionError):
            inspect_collection(root, admitted)
        with pytest.raises(CollectionError):
            CollectionJournal.create(root, admitted, Limits())


def test_record_binding_and_no_overwrite(tmp_path, admitted, response_row):
    with CollectionJournal.create(tmp_path/"run", admitted, Limits()) as journal:
        spec = session(admitted)
        load = journal.reserve_load(spec)
        reservation = journal.reserve_attempt(spec.keys[0], load.load_id)
        row = response_row(journal, reservation)
        wrong = dict(row, checkpoint_sha256="0"*64)
        with pytest.raises(CollectionError):
            journal.finish_attempt(reservation, wrong)
        journal.finish_attempt(reservation, row)
        with pytest.raises(CollectionError):
            journal.finish_attempt(reservation, row)
        result = journal.publish()
        assert result.status == "partial"
    before = {p.name:p.read_bytes() for p in (tmp_path/"run").glob("*.json*")}
    inspect_collection(tmp_path/"run", admitted)
    assert {p.name:p.read_bytes() for p in (tmp_path/"run").glob("*.json*")} == before
    (tmp_path/"run"/"attempts.jsonl").write_text("{}\n")
    with pytest.raises(CollectionError):
        inspect_collection(tmp_path/"run", admitted)


def test_charged_budget_and_bad_record(tmp_path, admitted, response_row):
    with CollectionJournal.create(tmp_path/"run", admitted, Limits(attempts=1)) as journal:
        spec = session(admitted)
        load = journal.reserve_load(spec)
        reserve = journal.reserve_attempt(spec.keys[0], load.load_id)
        row = response_row(journal, reserve)
        row["probabilities"] = [float("nan"), 0, 0]
        with pytest.raises(CollectionError):
            journal.finish_attempt(reserve, row)
        with pytest.raises(CollectionError, match="budget"):
            journal.reserve_attempt(expected_keys(admitted, purpose="production")[1], load.load_id)


def test_symlink_and_changed_admission_refused(tmp_path, admitted):
    (tmp_path/"link").symlink_to(tmp_path/"missing")
    with pytest.raises(CollectionError):
        CollectionJournal.create(tmp_path/"link", admitted, Limits())
    with CollectionJournal.create(tmp_path/"run", admitted, Limits()):
        pass
    with pytest.raises(CollectionError):
        inspect_collection(tmp_path/"run", dataclasses.replace(admitted, profile_sha256="f"*64))


def test_full_fold_load_reservation_within_record_bound(tmp_path, admitted):
    keys = tuple(k for k in expected_keys(admitted, purpose="production") if k.model == "compact" and k.fold == 0)
    with CollectionJournal.create(tmp_path/"run", admitted, Limits()) as journal:
        load = journal.reserve_load(SessionSpec("production", "compact", 0, keys))
        assert load.sequence == 1
        assert max(p.stat().st_size for p in (tmp_path/"run"/"events").iterdir()) <= 65536


def test_missing_manifest_cannot_claim_complete(tmp_path, admitted, monkeypatch):
    import experiments.leaf_second_opinion.journal as module
    with CollectionJournal.create(tmp_path/"run", admitted, Limits()):
        pass
    original = module._reconstruct
    def full_events(*args):
        return dataclasses.replace(original(*args), status="complete")
    monkeypatch.setattr(module, "_reconstruct", full_events)
    # Isolate final-marker gating, independently of expensive generated collection.
    assert inspect_collection(tmp_path/"run", admitted).status == "partial"


def test_publication_rechecks_time_and_headroom(tmp_path, admitted, monkeypatch):
    import experiments.leaf_second_opinion.journal as module
    now = [0.]
    with CollectionJournal.create(tmp_path/"expired", admitted, Limits(), clock=lambda:now[0]) as journal:
        now[0] = 14401.
        assert journal.publish().status == "partial"
        assert not (tmp_path/"expired"/"collection.json").exists()
    with CollectionJournal.create(tmp_path/"disk", admitted, Limits()) as journal:
        monkeypatch.setattr(module.shutil, "disk_usage", lambda _: type("Usage", (), {"free": 0})())
        with pytest.raises(CollectionError, match="headroom"):
            journal.publish()
        assert not (tmp_path/"disk"/"collection.json").exists()
