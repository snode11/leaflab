import hashlib
import io
import json
import time

from PIL import Image
import pytest

from experiments.leaf_second_opinion.admission import admit_metadata
from experiments.leaf_second_opinion.collector import collect_generated, load_collection
from experiments.leaf_second_opinion.contracts import CollectionError, Limits, historical_profile


class SourceBytes:
    def __init__(self, data):
        self.data = data
    def __call__(self, item):
        return self.data


class Adapter:
    def __init__(self, model):
        self.model = model
    def predict(self, data):
        if self.model == "qwen":
            return {"raw_text": "early_blight"}
        return {"probabilities": [.7,.2,.1], "predicted_label": "early_blight"}
    def close(self):
        pass


def factory(spec):
    return Adapter(spec.model)


def fixture_input(metadata):
    image = Image.new("RGB", (448,448), (80,120,200))
    stream = io.BytesIO()
    image.save(stream, format="JPEG")
    raw = stream.getvalue()
    source = json.loads(metadata["source"].read_text())
    for item in source["items"]:
        item["image_sha256"] = hashlib.sha256(raw).hexdigest()
    metadata["source"].write_text(json.dumps(source))
    admission = admit_metadata(metadata["source"], metadata["compact_receipts"],
        metadata["dino_receipts"], historical_profile(), synthetic=True)
    return admission, SourceBytes(raw)


def tree(root):
    return {str(p.relative_to(root)): p.read_bytes() for p in root.rglob("*") if p.is_file()}


def test_complete_generated_collection(metadata, tmp_path):
    admission, source = fixture_input(metadata)
    root = tmp_path/"collection"
    result = collect_generated(admission, root, source_bytes=source, worker_factory=factory,
                               limits=Limits(), clock=time.monotonic, cancel=lambda:False)
    assert result.status == "complete"
    assert len(result.attempts) == 6389
    assert len(result.loads) == 16
    assert len(result.timing_events) == 6389
    assert all(r.worker_reaped for r in result.attempts)
    assert sum(r.key.purpose == "production" for r in result.attempts) == 6380
    assert sum(r.key.model == "qwen" for r in result.attempts) == 583
    before = tree(root)
    restored = load_collection(root, admission)
    assert restored == result
    assert tree(root) == before
    with pytest.raises(CollectionError):
        collect_generated(admission, root, source_bytes=source, worker_factory=factory,
                          limits=Limits(), clock=time.monotonic, cancel=lambda:False)
    assert tree(root) == before
    # Feed the actual persisted/reloaded collector result to the pure consumers.
    from experiments.leaf_second_opinion.analysis_admission import admit_collection
    from experiments.leaf_second_opinion.features import build_feature_rows
    from experiments.leaf_second_opinion.selector import fit_selectors
    from experiments.leaf_second_opinion.evaluation import evaluate_policies
    from experiments.leaf_second_opinion.replay import replay_costs

    data = admit_collection(admission, restored)
    rows = build_feature_rows(data)
    assert len(rows) == 580
    selectors = fit_selectors(rows)
    assert len(selectors.fits) == 252
    evaluation = evaluate_policies(data, rows, selectors)
    assert evaluation["metrics"]
    for metric in evaluation["metrics"]:
        assert (metric["correct"] - metric["baseline_correct"]
                == metric["corrections"] - metric["harms"])
    for decision in evaluation["decisions"]:
        assert (int(decision["final_label"] == decision["truth"])
                - int(decision["specialist"] == decision["truth"])
                == decision["correction"] - decision["harm"])
    replay = replay_costs(data, evaluation["decisions"])
    assert replay["collection"]["attempts"] == 6389
    assert replay["collection"]["cold_attempts"] == 9
    assert replay["native_latency"] is False
    writes = {event["attempt_id"]: event["write_seconds"]
              for event in restored.timing_events}
    specialist_write = sum(writes[row.attempt_id] for row in data.production
                           if row.key.model == "compact" and row.key.view == "original")
    baseline = next(row for row in replay["policies"] if row["policy"] == "specialist")
    assert baseline["components"]["write"]["complete"] is True
    assert baseline["components"]["write"]["missing"] == 0
    assert baseline["components"]["write"]["observed_seconds"] == pytest.approx(specialist_write)
    assert all(row["components"]["write"]["complete"] for row in replay["policies"])
    assert tree(root) == before
    (root/"timings.jsonl").write_bytes(b"{}\n")
    tampered = tree(root)
    with pytest.raises(CollectionError):
        load_collection(root, admission)
    assert tree(root) == tampered


def test_budget_exhaustion_is_partial_not_resumed(metadata, tmp_path):
    admission, source = fixture_input(metadata)
    root = tmp_path/"partial"
    result = collect_generated(admission, root, source_bytes=source, worker_factory=factory,
                               limits=Limits(attempts=1), clock=time.monotonic, cancel=lambda:False)
    assert result.status == "partial" and len(result.attempts) == 1
    with pytest.raises(CollectionError):
        load_collection(root, admission)
    assert load_collection(root, admission, require_complete=False).status == "partial"
