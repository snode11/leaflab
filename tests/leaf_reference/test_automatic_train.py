"""Explicit generated fixtures, tiny CPU training; no disease-result evidence."""
import hashlib
import importlib
import json
from pathlib import Path
import pytest
from PIL import Image

LABELS = ["early_blight", "late_blight", "leaf_mold"]


def fixture(root):
    rows = []
    for split in ("train", "validation"):
        for n, label in enumerate(LABELS):
            key = f"{split}-{n}"
            path = root / (key + ".png")
            Image.new("RGB", (48, 40), (30 + n * 30, 60, 90 if split == "train" else 91)).save(path)
            rows.append(dict(image_id=key, dataset_id="plantvillage", group_id=key,
                image_path=path.name, image_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                label_id=label, split=split, eligibility="leaf"))
    path = root / "fixture.json"
    path.write_text(json.dumps(dict(schema_version=1, synthetic=True,
        workflow="automatic_leaf_whole_image_v1", input_kind="whole_image", image_root=str(root), items=rows)))
    return path


def module():
    return importlib.import_module("experiments.leaf_reference.automatic_train")


def tiny(mode):
    import torch
    assert mode == "raw_crop"
    return torch.nn.Sequential(torch.nn.AdaptiveAvgPool2d(1), torch.nn.Flatten(), torch.nn.Linear(3, 3))


@pytest.mark.parametrize("condition", ["whole_ce", "two_view_ce", "two_view_js"])
def test_fit_predict_exact_resume(tmp_path, monkeypatch, condition):
    import torch
    t = module()
    monkeypatch.setattr(t, "build_model", tiny)
    path = fixture(tmp_path)
    args = dict(condition=condition, encoder_weights=None, synthetic=True, epochs=1, batch_size=3, image_size=32)
    out = tmp_path / "fit"
    result = t.fit_automatic(path, out, **args)
    assert result["method_id"] == "automatic_leaf_consistency_v1"
    state = torch.load(out / "selected.pt", weights_only=True)
    assert state["condition"] == condition and state["synthetic"] is True
    before = {p.name: p.read_bytes() for p in out.iterdir()}
    forbidden = lambda *a, **kw: pytest.fail("complete resume built model")
    monkeypatch.setattr(t, "build_model", forbidden)
    t.fit_automatic(path, out, **args, resume=True)
    assert before == {p.name: p.read_bytes() for p in out.iterdir()}
    monkeypatch.setattr(t, "build_model", tiny)
    pred = tmp_path / "predictions.jsonl"
    rows = t.predict_automatic(out / "selected.pt", path, pred, synthetic=True)
    assert len(rows) == 6
    assert all(r["condition"] == condition and r["status"] == "valid" for r in rows)
    assert all(abs(sum(r["probabilities"]) - 1) < 1e-6 for r in rows)
    assert all(not {"label_id", "true_label", "true_label_id"} & r.keys() for r in rows)
    before = pred.read_bytes()
    sidecar = json.loads(pred.with_suffix(".jsonl.binding.json").read_text())
    assert sidecar["output_sha256"] == hashlib.sha256(before).hexdigest()
    monkeypatch.setattr(t, "build_model", forbidden)
    assert t.predict_automatic(out / "selected.pt", path, pred, synthetic=True) == rows
    assert pred.read_bytes() == before
    with pytest.raises(ValueError): t.fit_automatic(path, out, **dict(args, seed=9), resume=True)


@pytest.mark.parametrize("defect", ["hash", "group", "sha", "external", "synthetic"])
def test_preflight_before_model_output(tmp_path, monkeypatch, defect):
    t = module()
    path = fixture(tmp_path)
    doc = json.loads(path.read_text())
    if defect == "hash": doc["items"][0]["image_sha256"] = "0" * 64
    if defect == "group": doc["items"][3]["group_id"] = doc["items"][0]["group_id"]
    if defect == "external": doc["items"][0]["dataset_id"] = "plantcity"
    if defect == "sha":
        doc["items"][3].update(image_path=doc["items"][0]["image_path"], image_sha256=doc["items"][0]["image_sha256"])
    path.write_text(json.dumps(doc))
    monkeypatch.setattr(t, "build_model", lambda *a, **kw: pytest.fail("preflight accessed model"))
    with pytest.raises(ValueError):
        t.fit_automatic(path, tmp_path / "out", condition="whole_ce", encoder_weights=None,
                        synthetic=defect != "synthetic", image_size=32)
    assert not (tmp_path / "out").exists()


def test_real_compact_synthetic_epoch(tmp_path):
    t = module()
    path = fixture(tmp_path)
    result = t.fit_automatic(path, tmp_path / "fit", condition="two_view_js", encoder_weights=None,
                            synthetic=True, epochs=1, batch_size=3, image_size=32)
    assert result["epochs_done"] == 1


def test_cli_help_no_optional_imports():
    import subprocess, sys
    result = subprocess.run([sys.executable, "-c", "from experiments.leaf_reference.automatic_train import main; import sys; "
        "assert 'torch' not in sys.modules; main(['--help'])"], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr


def test_completed_prediction_tamper_not_repaired(tmp_path, monkeypatch):
    t = module()
    monkeypatch.setattr(t, "build_model", tiny)
    path = fixture(tmp_path)
    t.fit_automatic(path, tmp_path / "fit", condition="whole_ce", encoder_weights=None,
                    synthetic=True, epochs=1, image_size=32)
    out = tmp_path / "p.jsonl"
    rows = t.predict_automatic(tmp_path / "fit/selected.pt", path, out, synthetic=True)
    rows[0].update(probabilities=[1., 0., 0.], predicted_label=LABELS[0])
    out.write_text("".join(json.dumps(r) + "\n" for r in rows))
    before = out.read_bytes()
    monkeypatch.setattr(t, "build_model", lambda *a: pytest.fail("tamper loaded model"))
    with pytest.raises(ValueError): t.predict_automatic(tmp_path / "fit/selected.pt", path, out, synthetic=True)
    assert out.read_bytes() == before


@pytest.mark.parametrize("phase", ["before_export", "after_export"])
def test_epoch_transaction_resume(tmp_path, monkeypatch, phase):
    import torch
    t = module()
    monkeypatch.setattr(t, "build_model", tiny)
    path = fixture(tmp_path)
    settings = dict(condition="two_view_js", encoder_weights=None, synthetic=True,
                    epochs=2, batch_size=3, image_size=32)
    t.fit_automatic(path, tmp_path / "baseline", **settings)
    atomic = t._atomic
    def interrupted(path, writer):
        if Path(path).name == "selected.pt" and phase == "before_export":
            raise OSError("synthetic interruption")
        atomic(path, writer)
        if Path(path).name == "selected.pt" and phase == "after_export":
            raise OSError("synthetic interruption")
    monkeypatch.setattr(t, "_atomic", interrupted)
    with pytest.raises(OSError): t.fit_automatic(path, tmp_path / "resume", **settings)
    monkeypatch.setattr(t, "_atomic", atomic)
    t.fit_automatic(path, tmp_path / "resume", **settings, resume=True)
    left = torch.load(tmp_path / "baseline/last.pt", weights_only=True)
    right = torch.load(tmp_path / "resume/last.pt", weights_only=True)
    assert left["history"] == right["history"]
    assert all(torch.equal(v, right["model_state"][k]) for k, v in left["model_state"].items())


@pytest.mark.parametrize("condition,expected", [("whole_ce", 3), ("two_view_ce", 6), ("two_view_js", 6)])
def test_shared_single_call_view_batch(tmp_path, monkeypatch, condition, expected):
    t = module()
    path = fixture(tmp_path)
    calls = []
    def factory(mode):
        model = tiny(mode)
        model.register_forward_pre_hook(lambda m, args: calls.append((m.training, tuple(args[0].shape))))
        return model
    monkeypatch.setattr(t, "build_model", factory)
    t.fit_automatic(path, tmp_path / "fit", condition=condition, encoder_weights=None,
                    synthetic=True, epochs=1, batch_size=3, image_size=32)
    assert [shape for training, shape in calls if training] == [(expected, 3, 32, 32)]
    assert [shape for training, shape in calls if not training] == [(3, 3, 32, 32)]


def test_nonfinite_prediction_retained(tmp_path, monkeypatch):
    import torch
    t = module()
    monkeypatch.setattr(t, "build_model", tiny)
    path = fixture(tmp_path)
    t.fit_automatic(path, tmp_path / "fit", condition="whole_ce", encoder_weights=None,
                    synthetic=True, epochs=1, image_size=32)
    def broken(mode):
        model = tiny(mode)
        model.register_forward_hook(lambda m, args, output: torch.full_like(output, float("nan")))
        return model
    monkeypatch.setattr(t, "build_model", broken)
    rows = t.predict_automatic(tmp_path / "fit/selected.pt", path, tmp_path / "p.jsonl", synthetic=True)
    assert len(rows) == 6
    assert all(r["status"] == "error" and r["predicted_label"] is None and r["probabilities"] is None for r in rows)
