import json
import multiprocessing
import time

import pytest

from experiments.leaf_second_opinion.admission import expected_keys
from experiments.leaf_second_opinion.contracts import CollectionError, Limits, SessionSpec
from experiments.leaf_second_opinion.journal import CollectionJournal
from experiments.leaf_second_opinion.lifecycle import run_session


class SlowAdapter:
    def predict(self, data):
        time.sleep(10)
    def close(self):
        pass


def slow_factory(spec):
    return SlowAdapter()


def slow_load(spec):
    time.sleep(10)


def dispatch(key):
    # This generated test reaches a blocking fake, not a native/image boundary.
    return b"generated"


@pytest.mark.parametrize("factory,load_limit,prediction_limit", [
    (slow_load, .05, 1.), (slow_factory, 2., .05)])
def test_actual_child_timeout_reaped(tmp_path, admitted, factory, load_limit, prediction_limit):
    key = expected_keys(admitted, purpose="production")[0]
    before = {p.pid for p in multiprocessing.active_children()}
    with CollectionJournal.create(tmp_path/"run", admitted,
            Limits(load_seconds=load_limit, prediction_seconds=prediction_limit)) as journal:
        start = time.monotonic()
        run_session(SessionSpec("production", "compact", 0, (key,)), dispatch=dispatch,
                    process_factory=factory, journal=journal, clock=time.monotonic, cancel=lambda:False)
        assert time.monotonic()-start < 5
        result = journal.publish()
    assert result.status == "partial"
    assert result.loads[0].worker_reaped
    assert result.loads[0].status == "unknown"
    assert {p.pid for p in multiprocessing.active_children()} == before
    if factory is slow_factory:
        assert len(result.attempts) == 1 and result.attempts[0].status == "unknown"


def test_cumulative_deadline_reaps(tmp_path, admitted):
    key = expected_keys(admitted, purpose="production")[0]
    with CollectionJournal.create(tmp_path/"run", admitted, Limits(total_seconds=.1)) as journal:
        run_session(SessionSpec("production", "compact", 0, (key,)), dispatch=dispatch,
                    process_factory=slow_load, journal=journal, clock=time.monotonic, cancel=lambda:False)
        assert journal.publish().status == "partial"
    assert not multiprocessing.active_children()


class BoundaryAdapter:
    def __init__(self, outcome, calls):
        self.outcome, self.calls = outcome, calls

    def predict(self, data):
        self.calls.value += 1
        if self.outcome == "prediction_integrity":
            raise CollectionError("PRIVATE-generated-input-binding")
        if self.outcome == "prediction_error":
            raise RuntimeError("PRIVATE-generated-exception")
        return {"missing": {}, "extra": {"raw_text": "early_blight", "extra": 1},
                "non_dict": [], "non_string": {"raw_text": 7},
                "invalid": {"raw_text": " early_blight\n"}}.get(
                    self.outcome, {"raw_text": "early_blight"})

    def close(self):
        pass


class BoundaryFactory:
    def __init__(self, outcome, calls):
        self.outcome, self.calls = outcome, calls

    def __call__(self, spec):
        return BoundaryAdapter(self.outcome, self.calls)


class BoundaryDispatch:
    def __init__(self, admission, outcome, calls):
        self.items = {item.image_id: item for item in admission.source_items}
        self.outcome, self.calls = outcome, calls

    def __call__(self, key):
        self.calls.value += 1
        if self.outcome in ("source_digest", "recipe"):
            raise CollectionError("PRIVATE-generated-" + self.outcome)
        item = self.items[key.image_id]
        return dict(data=b"generated", view=dict(view_id="original",
            original_sha256=item.image_sha256, encoded_sha256=item.image_sha256,
            rgb_sha256="a"*64, width=448, height=448, parameters={}, pillow_version="12.2.0"))


@pytest.mark.parametrize("purpose", ["production", "cold"])
@pytest.mark.parametrize("outcome", ["missing", "extra", "non_dict", "non_string", "source_digest", "recipe",
                                      "prediction_integrity"])
def test_integrity_failure_stops_collection_unknown(tmp_path, admitted, monkeypatch, purpose, outcome):
    from experiments.leaf_second_opinion import collector
    from experiments.leaf_second_opinion.analysis_admission import admit_collection

    keys = tuple(k for k in expected_keys(admitted, purpose=purpose) if k.model == "qwen")
    specs = (SessionSpec(purpose, "qwen", None, keys[:2]),
             SessionSpec(purpose, "qwen", None, keys[2:3]))
    ctx = multiprocessing.get_context("spawn")
    predictions, dispatches = ctx.Value("i", 0), ctx.Value("i", 0)
    boundary = BoundaryDispatch(admitted, outcome, dispatches)
    monkeypatch.setattr(collector, "sessions", lambda _: specs)
    monkeypatch.setattr(collector, "SourceDispatch", lambda *_: boundary)
    before = {p.pid for p in multiprocessing.active_children()}
    root = tmp_path/"integrity"
    result = collector.collect_generated(admitted, root, source_bytes=None,
        worker_factory=BoundaryFactory(outcome, predictions))
    assert result.status == "partial"
    assert len(result.attempts) == len(result.loads) == 1
    row = result.attempts[0]
    assert row.status == "unknown" and row.error_code == "worker_exit"
    assert row.raw_text is None and row.view is None
    assert row.worker_reaped and result.loads[0].worker_reaped
    assert result.loads[0].status == "unknown"
    assert dispatches.value == 1
    assert predictions.value == (0 if outcome in ("source_digest", "recipe") else 1)
    assert {p.pid for p in multiprocessing.active_children()} == before
    assert sum(event["kind"] == "reserve_attempt" for event in
               (json.loads(p.read_bytes()) for p in (root/"events").glob("*.json"))) == 1
    assert all(b"PRIVATE-generated" not in p.read_bytes() for p in root.rglob("*") if p.is_file())
    with pytest.raises(CollectionError):
        collector.load_collection(root, admitted)
    with pytest.raises(ValueError):
        admit_collection(admitted, result)


@pytest.mark.parametrize("purpose", ["production", "cold"])
@pytest.mark.parametrize("outcome,status", [("prediction_error", "failed"), ("invalid", "invalid")])
def test_terminal_prediction_semantics_preserved(tmp_path, admitted, purpose, outcome, status):
    keys = tuple(k for k in expected_keys(admitted, purpose=purpose) if k.model == "qwen")[:2]
    ctx = multiprocessing.get_context("spawn")
    predictions, dispatches = ctx.Value("i", 0), ctx.Value("i", 0)
    with CollectionJournal.create(tmp_path/"terminal", admitted, Limits()) as journal:
        run_session(SessionSpec(purpose, "qwen", None, keys),
            dispatch=BoundaryDispatch(admitted, outcome, dispatches),
            process_factory=BoundaryFactory(outcome, predictions), journal=journal)
        result = journal.publish()
    assert predictions.value == dispatches.value == 2
    assert result.loads[0].status == "loaded" and result.loads[0].worker_reaped
    assert all(row.status == status and row.worker_reaped for row in result.attempts)
    assert all(row.raw_text == (" early_blight\n" if outcome == "invalid" else None)
               for row in result.attempts)
    assert all(row.error_code == ("invalid_output" if outcome == "invalid" else "prediction_failed")
               for row in result.attempts)
