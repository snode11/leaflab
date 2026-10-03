"""Synthetic-only source workflow; no source disease fitting."""
import hashlib
import importlib
import json
from pathlib import Path
import pytest
from PIL import Image

LABELS = ("early_blight", "late_blight", "leaf_mold")
CONDITIONS = ("whole_ce", "tile_ce", "blindfold_reconstruction", "blindfold_discriminative", "blindfold_combined")


def mod():
    return importlib.import_module("experiments.leaf_reference.blindfold_train")


def fixture(root):
    items = []
    for split in ("train", "validation"):
        for n, label in enumerate(LABELS):
            key = f"{split}-{n}"
            p = root / (key + ".png")
            Image.new("RGB", (40, 48), (30 + 30*n, 70, 90 + (split == "validation"))).save(p)
            items.append(dict(image_id=key, group_id=key, dataset_id="plantvillage", image_path=p.name,
                image_sha256=hashlib.sha256(p.read_bytes()).hexdigest(), split=split, label_id=label, eligibility="leaf"))
    path = root / "synthetic.json"
    path.write_text(json.dumps(dict(schema_version=1, synthetic=True, workflow="automatic_leaf_whole_image_v1",
                                  input_kind="whole_image", image_root=str(root), items=items)))
    return path


def tiny(condition, *, encoder_weights=None):
    import torch
    from experiments.leaf_reference.blindfold import mask_and_targets, score_patches
    class Tiny(torch.nn.Module):
        def __init__(self):
            super().__init__()
            self.bias = torch.nn.Parameter(torch.tensor([-.1, .0, .1]))
        def forward(self, rgb, *, context_shift=False):
            if condition in ("whole_ce", "tile_ce"):
                return dict(logits=self.bias[None].expand(len(rgb), -1), class_errors=None, tile_errors=None)
            _, target = mask_and_targets(rgb)
            predictions = self.bias.sigmoid()[None, None, :, None, None, None].expand(len(rgb), 16, 3, 3, 16, 16)
            return score_patches(predictions, target)
    return Tiny()


@pytest.mark.parametrize("condition", CONDITIONS)
def test_fit_predict_resume_all_conditions(tmp_path, monkeypatch, condition):
    t = mod()
    monkeypatch.setattr(t, "build_blindfold_model", tiny)
    path = fixture(tmp_path)
    args = dict(condition=condition, encoder_weights=None, epochs=1, batch_size=3, threads=1, synthetic=True)
    out = tmp_path / "fit"
    t.fit_blindfold(path, out, **args)
    before = {p.name: p.read_bytes() for p in out.iterdir()}
    monkeypatch.setattr(t, "build_blindfold_model", lambda *a, **kw: pytest.fail("resume constructed model"))
    t.fit_blindfold(path, out, **args, resume=True)
    assert before == {p.name: p.read_bytes() for p in out.iterdir()}
    monkeypatch.setattr(t, "build_blindfold_model", tiny)
    output = tmp_path / "p.jsonl"
    result = t.predict_blindfold(out / "selected.pt", path, output, synthetic=True)
    assert isinstance(result, dict) and result["count"] == 6
    rows = [json.loads(s) for s in output.read_text().splitlines()]
    assert all(r["method_id"] == "blindfold_leaf_v1" and r["status"] == "valid" and r["split"] in ("train", "validation") for r in rows)
    assert all(not {"label_id", "true_label", "true_label_id"} & r.keys() for r in rows)
    for row in rows:
        if condition.startswith("blindfold"):
            assert len(row["tile_errors"]) == len(row["context_tile_errors"]) == 16
            for c in range(3): assert row["class_errors"][c] == pytest.approx(sum(v[c] for v in row["tile_errors"]) / 16)
            assert row["predicted_label"] == LABELS[min(range(3), key=row["class_errors"].__getitem__)]
        else: assert row["class_errors"] is row["context_class_errors"] is None
    before = output.read_bytes()
    sidecar = output.with_suffix(".jsonl.binding.json")
    assert json.loads(sidecar.read_text())["output_sha256"] == hashlib.sha256(before).hexdigest()
    monkeypatch.setattr(t, "build_blindfold_model", lambda *a, **kw: pytest.fail("complete prediction constructed model"))
    t.predict_blindfold(out / "selected.pt", path, output, synthetic=True)
    assert output.read_bytes() == before
    with pytest.raises(ValueError): t.fit_blindfold(path, out, **dict(args, seed=8), resume=True)


@pytest.mark.parametrize("defect", ["hash", "heldout", "synthetic"])
def test_preflight_before_output(tmp_path, monkeypatch, defect):
    t = mod()
    path = fixture(tmp_path)
    doc = json.loads(path.read_text())
    if defect == "hash": doc["items"][0]["image_sha256"] = "0" * 64
    if defect == "heldout": doc["items"][0].update(split="external", dataset_id="plantcity")
    path.write_text(json.dumps(doc))
    monkeypatch.setattr(t, "build_blindfold_model", lambda *a, **kw: pytest.fail("preflight constructed model"))
    with pytest.raises(ValueError):
        t.fit_blindfold(path, tmp_path / "out", condition="whole_ce", encoder_weights=None, synthetic=defect != "synthetic")
    assert not (tmp_path / "out").exists()


def test_partial_prediction_no_resend_and_tamper_refusal(tmp_path, monkeypatch):
    t = mod()
    monkeypatch.setattr(t, "build_blindfold_model", tiny)
    path = fixture(tmp_path)
    out = tmp_path / "fit"
    t.fit_blindfold(path, out, condition="blindfold_combined", encoder_weights=None, epochs=1, synthetic=True)
    dest = tmp_path / "p.jsonl"
    t.predict_blindfold(out / "selected.pt", path, dest, synthetic=True)
    full = dest.read_bytes()
    lines = full.splitlines(keepends=True)
    dest.write_bytes(lines[0])
    side = dest.with_suffix(".jsonl.binding.json")
    binding = json.loads(side.read_text()); binding.pop("output_sha256")
    side.write_text(json.dumps(binding))
    calls = []
    def tracked(condition, **kw):
        model = tiny(condition, **kw)
        model.register_forward_pre_hook(lambda m, a: calls.append(1))
        return model
    monkeypatch.setattr(t, "build_blindfold_model", tracked)
    t.predict_blindfold(out / "selected.pt", path, dest, synthetic=True)
    assert len(calls) == 10  # five remaining, each original + context diagnostic
    assert dest.read_bytes() == full
    dest.write_bytes(full + b"\n")
    monkeypatch.setattr(t, "build_blindfold_model", lambda *a, **kw: pytest.fail("tamper constructed model"))
    with pytest.raises(ValueError): t.predict_blindfold(out / "selected.pt", path, dest, synthetic=True)


def test_atomic_fit_interruption_and_selected_tamper(tmp_path, monkeypatch):
    import torch
    t = mod()
    monkeypatch.setattr(t, "build_blindfold_model", tiny)
    path = fixture(tmp_path)
    args = dict(condition="blindfold_combined", encoder_weights=None, epochs=2, batch_size=3, threads=1, synthetic=True)
    t.fit_blindfold(path, tmp_path / "full", **args)
    original = t._atomic
    def interrupted(path, writer):
        original(path, writer)
        if Path(path).name == "last.pt": raise OSError("synthetic interruption before exports")
    monkeypatch.setattr(t, "_atomic", interrupted)
    with pytest.raises(OSError): t.fit_blindfold(path, tmp_path / "resume", **args)
    monkeypatch.setattr(t, "_atomic", original)
    t.fit_blindfold(path, tmp_path / "resume", **args, resume=True)
    a = torch.load(tmp_path / "full/last.pt", weights_only=True)
    b = torch.load(tmp_path / "resume/last.pt", weights_only=True)
    assert a["history"] == b["history"]
    assert all(torch.equal(v, b["model_state"][k]) for k, v in a["model_state"].items())
    selected = tmp_path / "resume/selected.pt"
    selected.write_bytes(b"tampered")
    with pytest.raises(ValueError): t.fit_blindfold(path, tmp_path / "resume", **args, resume=True)
    assert selected.read_bytes() == b"tampered"


def test_cli_help_without_torch():
    import subprocess, sys
    r = subprocess.run([sys.executable, "-c", "from experiments.leaf_reference.blindfold_train import main; import sys; assert 'torch' not in sys.modules; main(['--help'])"], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr


def test_invalid_model_output_retained_and_old_method_refused(tmp_path, monkeypatch):
    import torch
    t = mod()
    monkeypatch.setattr(t, "build_blindfold_model", tiny)
    path = fixture(tmp_path)
    out = tmp_path / "fit"
    t.fit_blindfold(path, out, condition="blindfold_combined", encoder_weights=None, epochs=1, synthetic=True)
    def invalid(condition, **kw):
        model = tiny(condition, **kw)
        def corrupt(m, inputs, output):
            output["logits"] = torch.full_like(output["logits"], float("nan"))
            return output
        model.register_forward_hook(corrupt)
        return model
    monkeypatch.setattr(t, "build_blindfold_model", invalid)
    dest = tmp_path / "errors.jsonl"
    t.predict_blindfold(out / "selected.pt", path, dest, synthetic=True)
    rows = [json.loads(s) for s in dest.read_text().splitlines()]
    assert len(rows) == 6 and all(r["status"] == "error" for r in rows)
    assert all(r["predicted_label"] is r["probabilities"] is r["class_errors"] is r["tile_errors"] is None for r in rows)
    assert all(r["reason"] == "invalid_model_output" for r in rows)
    from experiments.leaf_reference.blindfold_evaluate import evaluate_blindfold
    report = evaluate_blindfold(json.loads(path.read_text())["items"], rows)
    assert report
    saved = torch.load(out / "selected.pt", weights_only=True)
    saved["method_id"] = "automatic_leaf_consistency_v1"
    old = tmp_path / "old.pt"
    torch.save(saved, old)
    monkeypatch.setattr(t, "build_blindfold_model", lambda *a, **kw: pytest.fail("old method loaded model"))
    with pytest.raises(ValueError): t.predict_blindfold(old, path, tmp_path / "old.jsonl", synthetic=True)
    assert not (tmp_path / "old.jsonl").exists()


def near_tie_output(case, batch=1):
    import torch
    from experiments.leaf_reference.blindfold import score_patches
    if case == "reduction":
        pred = torch.full((batch, 16, 3, 3, 16, 16), .5)
        pred[:, :, 2] = .6
        pred[:, 0, 0] = torch.nextafter(torch.tensor(.5), torch.tensor(1.))
        return score_patches(pred, torch.zeros(batch, 16, 3, 16, 16))
    first = torch.tensor(.01 if case != "scaled" else .003176017664372921)
    second = first if case == "exact" else torch.nextafter(first, torch.tensor(0.))
    ce = torch.stack([first, second, torch.tensor(1.)])[None].expand(batch, -1).clone()
    return dict(class_errors=ce, tile_errors=ce[:, None].expand(-1, 16, -1).clone(), logits=-ce / .05)


@pytest.mark.parametrize("case", ["reduction", "softmax", "exact", "scaled"])
def test_near_tie_producer_consumer_and_partial_complete_resume(tmp_path, monkeypatch, case):
    t = mod()
    path = fixture(tmp_path)
    monkeypatch.setattr(t, "build_blindfold_model", tiny)
    out = tmp_path / "fit"
    t.fit_blindfold(path, out, condition="blindfold_combined", encoder_weights=None, epochs=1, threads=1, synthetic=True)
    calls = []
    def factory(condition, **kw):
        model = tiny(condition, **kw)
        def replace(m, args, output):
            calls.append(1)
            return near_tie_output(case, len(args[0]))
        model.register_forward_hook(replace)
        return model
    monkeypatch.setattr(t, "build_blindfold_model", factory)
    dest = tmp_path / "near.jsonl"
    t.predict_blindfold(out / "selected.pt", path, dest, synthetic=True)
    full = dest.read_bytes()
    rows = [json.loads(line) for line in full.splitlines()]
    expected = LABELS[int(near_tie_output(case)["class_errors"].argmin(1))]
    assert all(row["status"] == "valid" and row["predicted_label"] == expected for row in rows)
    from experiments.leaf_reference.blindfold_evaluate import evaluate_blindfold
    assert evaluate_blindfold(json.loads(path.read_text())["items"], rows)
    sidecar = dest.with_suffix(".jsonl.binding.json")
    binding = json.loads(sidecar.read_text()); binding.pop("output_sha256")
    sidecar.write_text(json.dumps(binding))
    dest.write_bytes(full.splitlines(keepends=True)[0])
    calls.clear()
    t.predict_blindfold(out / "selected.pt", path, dest, synthetic=True)
    assert len(calls) == 10 and dest.read_bytes() == full
    monkeypatch.setattr(t, "build_blindfold_model", lambda *a, **kw: pytest.fail("complete near-tie resume loaded model"))
    t.predict_blindfold(out / "selected.pt", path, dest, synthetic=True)
    assert dest.read_bytes() == full


def test_validation_selection_uses_error_argmin_not_rounded_logits(tmp_path):
    import torch
    t = mod()
    path = fixture(tmp_path)
    _, records = t.load_automatic_inputs(path, synthetic=True)
    records = [r for r in records if r["item"]["split"] == "validation" and r["item"]["label_id"] == LABELS[1]]
    output = near_tie_output("scaled")
    assert int(output["class_errors"].argmin(1)) == 1 and int(output["logits"].argmax(1)) == 0
    class Fixed(torch.nn.Module):
        def forward(self, rgb): return near_tie_output("scaled", len(rgb))
    score = t._validation(Fixed(), records, dict(batch_size=3, seed=1, condition="blindfold_combined"), torch.device("cpu"))
    assert score == pytest.approx(1 / 3)


def test_ce_validation_uses_normalized_score_ties(tmp_path):
    import torch
    t = mod()
    path = fixture(tmp_path)
    _, records = t.load_automatic_inputs(path, synthetic=True)
    records = [r for r in records if r["item"]["split"] == "validation" and r["item"]["label_id"] == LABELS[0]]
    logits = torch.tensor([[0., 1e-8, -20.]])
    assert int(logits.argmax(1)) == 1 and int(logits.softmax(1).argmax(1)) == 0
    class Fixed(torch.nn.Module):
        def forward(self, rgb): return dict(logits=logits, class_errors=None, tile_errors=None)
    assert t._validation(Fixed(), records, dict(batch_size=3, seed=1, condition="whole_ce"), torch.device("cpu")) == pytest.approx(1 / 3)


@pytest.mark.parametrize("defect", ["label", "errors", "scores"])
def test_near_tie_mismatches_still_refused(tmp_path, defect):
    t = mod()
    path = fixture(tmp_path)
    _, records = t.load_automatic_inputs(path, synthetic=True)
    output = near_tie_output("softmax")
    item = records[0]["item"]
    row = {k: item[k] for k in ("image_id", "dataset_id", "group_id", "image_sha256", "split")}
    row.update(schema_version=1, method_id="blindfold_leaf_v1", condition="blindfold_combined", synthetic=True,
               status="valid", predicted_label=LABELS[1], probabilities=output["logits"].softmax(1)[0].tolist())
    for prefix in ("", "context_"):
        for key in ("class_errors", "tile_errors"): row[prefix + key] = output[key][0].tolist()
    if defect == "label": row["predicted_label"] = LABELS[0]
    if defect == "errors": row["class_errors"][0] += .1
    if defect == "scores": row["probabilities"] = [0., 1., 0.]
    with pytest.raises(ValueError): t._validate_rows([row], records, "blindfold_combined", True)
