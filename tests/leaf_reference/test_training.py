"""Explicitly synthetic provenance and tiny CPU fits; never human evidence."""
import hashlib
import importlib
import json
from pathlib import Path
import sys

from PIL import Image
import pytest

ROOT = Path(__file__).parents[2]
sys.path.insert(0, str(ROOT))
LABELS = ["early_blight", "late_blight", "leaf_mold"]


def load(name):
    assert (ROOT / "experiments/leaf_reference" / (name + ".py")).exists(), f"{name} missing"
    return importlib.import_module("experiments.leaf_reference." + name)


def fixture(tmp_path):
    items, annotations = [], []
    for split in ("train", "validation"):
        for n, label in enumerate(LABELS):
            image_id = f"{split}-{n}"
            image = tmp_path / (image_id + ".png")
            Image.new("RGB", (64, 64), (30 + n * 40, 110, 50)).save(image)
            items.append(dict(image_id=image_id, dataset_id="plantvillage", group_id=image_id,
                image_path=image.name, image_sha256=hashlib.sha256(image.read_bytes()).hexdigest(),
                label_id=label, split=split, eligibility="leaf"))
            annotations.append(dict(image_id=image_id, annotator_id="synthetic-test",
                human_confirmed=True, organ_target="leaf", reference_status="usable",
                concern_box=[0, 0, .5, 1], reference_box=[.5, 0, 1, 1], elapsed_seconds=0))
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps(dict(schema_version=1, synthetic=True, source_cohort="synthetic-fixture",
        image_root=str(tmp_path), items=items)))
    annotation = tmp_path / "annotations.json"
    annotation.write_text(json.dumps(dict(schema_version=1, annotator_id="synthetic-test",
        manifest_sha256=hashlib.sha256(manifest.read_bytes()).hexdigest(), annotations=annotations, revisions=[])))
    return manifest, annotation


def mutate(manifest, annotations, change):
    value = json.loads(manifest.read_text())
    change(value)
    manifest.write_text(json.dumps(value))
    marks = json.loads(annotations.read_text())
    marks["manifest_sha256"] = hashlib.sha256(manifest.read_bytes()).hexdigest()
    annotations.write_text(json.dumps(marks))


def test_tiny_cpu_fit_selected_export_resume_predict(tmp_path):
    import torch
    torch.set_num_threads(1)
    train = load("train")
    manifest, annotations = fixture(tmp_path)
    out = tmp_path / "fit"
    args = dict(manifest_path=manifest, annotations_path=annotations, output_dir=out,
                mode="log_relative", epochs=1, batch_size=3, image_size=32, synthetic=True)
    result = train.fit(**args)
    assert result["synthetic"] is True and result["epochs_done"] == 1
    assert {p.name for p in out.iterdir()} == {"last.pt", "selected.pt", "history.json"}
    selected = torch.load(out / "selected.pt", map_location="cpu", weights_only=True)
    assert "optimizer_state" not in selected
    assert selected["labels"] == LABELS and selected["transform_config"]["log_mad_floor"] > 0
    before = {p.name: p.read_bytes() for p in out.iterdir()}
    train.fit(**args, resume=True)
    assert before == {p.name: p.read_bytes() for p in out.iterdir()}
    prediction = tmp_path / "predictions.jsonl"
    rows = train.predict(out / "selected.pt", manifest, annotations, prediction, synthetic=True)
    assert len(rows) == 6 and all(r["status"] == "valid" for r in rows)
    assert all(r["predicted_label"] in LABELS for r in rows)
    prediction_bytes = prediction.read_bytes()
    train.predict(out / "selected.pt", manifest, annotations, prediction, synthetic=True)
    assert prediction.read_bytes() == prediction_bytes


@pytest.mark.parametrize("defect", ["pending", "external", "group", "hash", "binding", "human"])
def test_fit_preflight_refuses_before_output_or_model(tmp_path, monkeypatch, defect):
    t = load("train")
    manifest, annotations = fixture(tmp_path)
    if defect == "pending": mutate(manifest, annotations, lambda v: v["items"][0].update(eligibility="pending"))
    if defect == "external": mutate(manifest, annotations, lambda v: v["items"][0].update(dataset_id="plantcity"))
    if defect == "group": mutate(manifest, annotations, lambda v: v["items"][3].update(group_id=v["items"][0]["group_id"]))
    if defect == "hash": mutate(manifest, annotations, lambda v: v["items"][0].update(image_sha256="0" * 64))
    if defect in {"binding", "human"}:
        value = json.loads(annotations.read_text())
        if defect == "binding": value["manifest_sha256"] = "0" * 64
        else: value["annotations"][0]["human_confirmed"] = False
        annotations.write_text(json.dumps(value))
    monkeypatch.setattr(t, "build_model", lambda *a, **kw: pytest.fail("model before preflight"))
    with pytest.raises(ValueError):
        t.fit(manifest, annotations, tmp_path / "out", "raw_crop", synthetic=True, image_size=32)
    assert not (tmp_path / "out").exists()


def test_synthetic_flag_is_never_implicit(tmp_path):
    t = load("train")
    m, a = fixture(tmp_path)
    with pytest.raises(ValueError, match="synthetic"):
        t.fit(m, a, tmp_path / "out", "raw_crop")


def test_benchmark_schema_with_tiny_fake_architecture(tmp_path, monkeypatch):
    import torch
    b = load("benchmark")
    monkeypatch.setattr(b, "build_model", lambda mode: torch.nn.Sequential(
        torch.nn.AdaptiveAvgPool2d(1), torch.nn.Flatten(),
        torch.nn.Linear(6 if mode == "raw_pair" else 3, 3)))
    report = b.benchmark(repeats=3, warmup=1, image_size=32)
    assert report["trained"] is False and report["device"] == "cpu"
    assert report["synthetic"] is True and report["machine"]
    assert len(report["modes"]) == 5 and report["peak_rss_bytes"] > 0
    assert all(len(r["warm_seconds"]) == 3 for r in report["modes"])
    assert report["warm_p95_seconds"] == max(r["warm_p95_seconds"] for r in report["modes"])


def tiny_model(mode):
    import torch
    return torch.nn.Sequential(torch.nn.AdaptiveAvgPool2d(1), torch.nn.Flatten(),
        torch.nn.Dropout(.2), torch.nn.Linear(6 if mode == "raw_pair" else 3, 3))


def test_interrupted_epoch_resume_matches_uninterrupted_fit(tmp_path, monkeypatch):
    import torch
    t = load("train")
    monkeypatch.setattr(t, "build_model", tiny_model)
    m, a = fixture(tmp_path)
    settings = dict(mode="raw_crop", synthetic=True, image_size=32, epochs=2, batch_size=2)
    t.fit(m, a, tmp_path / "baseline", **settings)
    original = t._atomic
    def interrupt(path, writer):
        if Path(path).name == "history.json":
            raise OSError("synthetic interruption after durable last checkpoint")
        original(path, writer)
    monkeypatch.setattr(t, "_atomic", interrupt)
    with pytest.raises(OSError): t.fit(m, a, tmp_path / "resume", **settings)
    monkeypatch.setattr(t, "_atomic", original)
    t.fit(m, a, tmp_path / "resume", **settings, resume=True)
    left = torch.load(tmp_path / "baseline/last.pt", weights_only=True)
    right = torch.load(tmp_path / "resume/last.pt", weights_only=True)
    assert left["history"] == right["history"]
    assert all(torch.equal(left["model_state"][k], right["model_state"][k]) for k in left["model_state"])


def test_unavailable_and_complete_prediction_resume_without_model(tmp_path, monkeypatch):
    t = load("train")
    monkeypatch.setattr(t, "build_model", tiny_model)
    m, a = fixture(tmp_path)
    t.fit(m, a, tmp_path / "fit", "raw_crop", synthetic=True, image_size=32)
    marks = json.loads(a.read_text())
    marks["annotations"][0].update(reference_status="none", reference_box=None)
    a.write_text(json.dumps(marks))
    out = tmp_path / "predictions.jsonl"
    # Inference must never call the training-target batch builder.
    monkeypatch.setattr(t, "_batch", lambda *args: pytest.fail("inference built truth targets"))
    rows = t.predict(tmp_path / "fit/selected.pt", m, a, out, synthetic=True)
    assert len(rows) == 6 and rows[0]["status"] == "unavailable" and rows[0]["predicted_label"] is None
    before = out.read_bytes()
    monkeypatch.setattr(t, "build_model", lambda *a, **kw: pytest.fail("completed resume loaded model"))
    assert t.predict(tmp_path / "fit/selected.pt", m, a, out, synthetic=True) == rows
    assert out.read_bytes() == before


def test_partial_prediction_tamper_is_rejected_before_model(tmp_path, monkeypatch):
    t = load("train")
    monkeypatch.setattr(t, "build_model", tiny_model)
    m, a = fixture(tmp_path)
    t.fit(m, a, tmp_path / "fit", "raw_crop", synthetic=True, image_size=32)
    out = tmp_path / "predictions.jsonl"
    t.predict(tmp_path / "fit/selected.pt", m, a, out, synthetic=True)
    rows = [json.loads(line) for line in out.read_text().splitlines()]
    rows[0]["image_sha256"] = "0" * 64
    out.write_text(json.dumps(rows[0]) + "\n")
    monkeypatch.setattr(t, "build_model", lambda *a, **kw: pytest.fail("model before identity validation"))
    with pytest.raises(ValueError): t.predict(tmp_path / "fit/selected.pt", m, a, out, synthetic=True)


def test_local_encoder_initialization_is_strict(tmp_path):
    import torch
    from torchvision.models import mobilenet_v3_small
    t = load("train")
    model = load("models").build_model("raw_pair")
    source = mobilenet_v3_small(weights=None).state_dict()
    path = tmp_path / "synthetic_encoder.pt"
    torch.save(source, path)
    t._initialize_encoder(model, path)
    assert torch.equal(model.encoder.state_dict()["0.0.weight"], source["features.0.0.weight"])
    torch.save({"unrelated": torch.zeros(1)}, path)
    with pytest.raises(ValueError): t._initialize_encoder(model, path)


@pytest.mark.parametrize("phase", ["before", "after"])
def test_interruption_between_selected_and_last_recovers(tmp_path, monkeypatch, phase):
    import torch
    t = load("train")
    monkeypatch.setattr(t, "build_model", tiny_model)
    m, a = fixture(tmp_path)
    settings = dict(mode="raw_crop", synthetic=True, image_size=32, epochs=2, batch_size=2)
    metrics = iter([.1, .2])
    monkeypatch.setattr(t, "_validation", lambda *args: next(metrics))
    original = t._atomic
    def interrupt(path, writer):
        if Path(path).name == "selected.pt" and phase == "before" and Path(path).exists():
            raise OSError("synthetic interruption before selected export")
        original(path, writer)
        if Path(path).name == "selected.pt" and phase == "after":
            selected = torch.load(path, weights_only=True)
            if selected["selected_epoch"] == 2:
                raise OSError("synthetic interruption after selected publication")
    monkeypatch.setattr(t, "_atomic", interrupt)
    with pytest.raises(OSError): t.fit(m, a, tmp_path / "fit", **settings)
    monkeypatch.setattr(t, "_atomic", original)
    result = t.fit(m, a, tmp_path / "fit", **settings, resume=True)
    assert result["epochs_done"] == 2
    selected = tmp_path / "fit/selected.pt"
    last = torch.load(tmp_path / "fit/last.pt", weights_only=True)
    assert last["selected_sha256"] == hashlib.sha256(selected.read_bytes()).hexdigest()
    selected.write_bytes(b"unknown modification")
    with pytest.raises(ValueError, match="selected-checkpoint"):
        t.fit(m, a, tmp_path / "fit", **settings, resume=True)
    assert selected.read_bytes() == b"unknown modification"


@pytest.mark.parametrize("field,value", [("status", "invented"), ("predicted_label", "fruit"),
    ("mode", "raw_pair"), ("synthetic", False), ("true_label", "early_blight")])
def test_completed_prediction_resume_validates_records(tmp_path, monkeypatch, field, value):
    t = load("train")
    monkeypatch.setattr(t, "build_model", tiny_model)
    m, a = fixture(tmp_path)
    t.fit(m, a, tmp_path / "fit", "raw_crop", synthetic=True, image_size=32)
    out = tmp_path / "predictions.jsonl"
    rows = t.predict(tmp_path / "fit/selected.pt", m, a, out, synthetic=True)
    rows[0][field] = value
    out.write_text("".join(json.dumps(row) + "\n" for row in rows))
    before = out.read_bytes()
    monkeypatch.setattr(t, "build_model", lambda *a, **kw: pytest.fail("resume loaded model"))
    with pytest.raises(ValueError): t.predict(tmp_path / "fit/selected.pt", m, a, out, synthetic=True)
    assert out.read_bytes() == before


@pytest.mark.parametrize("defect", ["admission", "duplicate_sha"])
def test_real_preflight_requires_admission_and_no_crosssplit_bytes(tmp_path, monkeypatch, defect):
    t = load("train")
    m, a = fixture(tmp_path)
    manifest = json.loads(m.read_text())
    manifest["synthetic"] = False
    if defect == "duplicate_sha":
        manifest["admission"] = dict(status="human_adjudicated_leaf_derivative", role="source",
            full_candidate_decisions=True, training_authorized=False, reviewer_id="fixture-only",
            parent_manifest_sha256="a" * 64, decisions_sha256="b" * 64, annotations_sha256="c" * 64)
    m.write_text(json.dumps(manifest))
    marks = json.loads(a.read_text())
    marks.update(manifest_sha256=hashlib.sha256(m.read_bytes()).hexdigest(),
                 parent_manifest_sha256="a" * 64, parent_annotations_sha256="c" * 64)
    a.write_text(json.dumps(marks))
    # Exercise the real preflight policy with generated pixels, not real data.
    monkeypatch.setattr(t, "load_manifest", lambda path: manifest)
    with pytest.raises(ValueError, match="admission|SHA"):
        t.load_training_inputs(m, a)


def test_public_data_only_preflight_interfaces(tmp_path):
    t = load("train")
    m, a = fixture(tmp_path)
    with pytest.raises(ValueError):
        t.validate_fit_config(mode="raw_crop", epochs=1, batch_size=1,
            learning_rate=.001, image_size=32, seed=1)
    manifest, records = t.load_prediction_inputs(m, a, synthetic=True)
    assert manifest["synthetic"] is True and len(records) == 6
