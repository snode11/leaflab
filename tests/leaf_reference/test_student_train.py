"""Conditional student contracts using generated images and tiny CPU models."""
import hashlib
import importlib
import json
from pathlib import Path

import pytest

from test_qwen_train import fixture


def mod():
    return importlib.import_module("experiments.leaf_reference.student_train")


def inputs(root, monkeypatch, *, eligible=True):
    t = mod(); source = fixture(root)
    document = json.loads(source.read_text())
    validation = root / "validation.json"
    validation.write_text(json.dumps(dict(document, items=[r for r in document["items"] if r["split"] == "validation"])))
    teacher, gate = root / "teacher.pt", root / "gate.json"
    import torch
    torch.save({"model_state": {"bias": torch.tensor([-.1, .0, .1])}}, teacher)
    gate.write_text(json.dumps({"eligible": eligible}))
    monkeypatch.setattr(t, "_authenticated_gate", lambda *a, **kw: {"eligible": eligible})
    return t, dict(manifest=source, prediction_manifest=validation, gate=gate,
        teacher=teacher, encoder_weights=None, output=root / "student", device="cpu", synthetic=True)


def tiny(calls, *, capture=None, interrupt=False):
    import torch
    class Model(torch.nn.Module):
        def __init__(self, condition):
            super().__init__(); self.condition = condition
            self.bias = torch.nn.Parameter(torch.tensor([-.1, .0, .1])); self.count = 0
        def forward(self, rgb):
            self.count += 1
            if capture is not None: capture.append((self.condition, rgb.detach().clone(), self.training, torch.is_grad_enabled()))
            if interrupt and self.condition == "whole_ce" and self.training and self.count > 2:
                raise RuntimeError("synthetic interrupt")
            if self.condition == "blindfold_combined":
                errors = self.bias.sigmoid()[None].expand(len(rgb), -1)
                return dict(logits=-errors/.05, class_errors=errors,
                            tile_errors=errors[:, None].expand(-1, 16, -1))
            return dict(logits=self.bias[None].expand(len(rgb), -1), class_errors=None, tile_errors=None)
    def create(condition, *, encoder_weights=None):
        calls.append(condition); return Model(condition)
    return create


def test_distillation_arithmetic_and_detached_teacher():
    import torch
    from torch.nn import functional as F
    t = mod()
    logits = torch.tensor([[.2, -.1, .4], [.3, .1, -.2]], requires_grad=True)
    truth = torch.tensor([0, 2]); teacher = torch.tensor([[.5, .3, .2], [.1, .2, .7]], requires_grad=True)
    expected = .5*F.cross_entropy(logits, truth) + 2*F.kl_div(F.log_softmax(logits/2, dim=1),
                                                            teacher.detach(), reduction="batchmean")
    actual = t.distillation_loss(logits, truth, teacher)
    assert torch.equal(actual, expected)
    actual.backward()
    assert logits.grad is not None and teacher.grad is None


@pytest.mark.parametrize("bad", [[[-1., 1., 1.]], [[.2, .2, .2]], [[float("nan"), 0., 1.]]])
def test_invalid_teacher_scores_refuse(bad):
    import torch
    with pytest.raises(ValueError): mod().distillation_loss(torch.zeros(1, 3), torch.tensor([0]), torch.tensor(bad))


def test_negative_gate_no_model_cache_or_pixel_access(tmp_path, monkeypatch):
    t, args = inputs(tmp_path, monkeypatch, eligible=False)
    monkeypatch.setattr(t, "build_blindfold_model", lambda *a, **kw: pytest.fail("skip loaded model"))
    monkeypatch.setattr(t, "load_automatic_inputs", lambda *a, **kw: pytest.fail("skip read images"))
    result = t.run_student(**args)
    assert result["status"] == "skipped" and result["artifacts"] == {}
    assert [p.name for p in args["output"].iterdir()] == ["receipt.json"]
    before = (args["output"] / "receipt.json").read_bytes()
    t.run_student(**args, resume=True)
    assert (args["output"] / "receipt.json").read_bytes() == before


def test_cache_fit_predict_complete_and_immutable_resume(tmp_path, monkeypatch):
    import torch
    t, args = inputs(tmp_path, monkeypatch); calls = []; captured = []
    monkeypatch.setattr(t, "build_blindfold_model", tiny(calls, capture=captured))
    receipt = t.run_student(**args, epochs=1, batch_size=2)
    assert calls == ["blindfold_combined", "whole_ce"]
    assert receipt["status"] == "complete"
    assert set(receipt["artifacts"]) == {"selected.pt", "history.json", "teacher_scores.json",
                                       "predictions.jsonl", "predictions.jsonl.binding.json"}
    for name, digest in receipt["artifacts"].items():
        assert hashlib.sha256((args["output"] / name).read_bytes()).hexdigest() == digest
    cache = json.loads((args["output"] / "teacher_scores.json").read_text())
    assert len(cache["rows"]) == 6
    assert {(r["image_id"], r["flipped"]) for r in cache["rows"]} == {
        (f"train-{i}", flip) for i in range(3) for flip in (False, True)}
    assert all(r["split"] == "train" for r in cache["rows"])
    teacher_calls = [row for row in captured if row[0] == "blindfold_combined"]
    assert all(not row[2] and not row[3] for row in teacher_calls)
    expected = torch.softmax(-torch.tensor([-.1, .0, .1]).sigmoid() / .05 / 2, 0)
    assert cache["rows"][0]["scores"] == pytest.approx(expected.tolist())
    rows = [json.loads(line) for line in (args["output"] / "predictions.jsonl").read_text().splitlines()]
    assert len(rows) == 3 and all(r["split"] == "validation" for r in rows)
    assert all(r["condition"] == "blindfold_student" and "label_id" not in r and "class_errors" not in r for r in rows)
    before = {p.name: p.read_bytes() for p in args["output"].iterdir()}
    monkeypatch.setattr(t, "build_blindfold_model", lambda *a, **kw: pytest.fail("complete resume loaded model"))
    t.run_student(**args, epochs=1, batch_size=2, resume=True)
    assert before == {p.name: p.read_bytes() for p in args["output"].iterdir()}


def test_flip_cache_matches_actual_existing_transform(tmp_path):
    import numpy as np
    from PIL import Image
    from experiments.leaf_reference.blindfold import prepare_image
    t = mod()
    image = Image.new("RGB", (224, 224), "black")
    image.paste("white", (0, 0, 30, 224))
    normal = prepare_image(image, seed=20260921, image_id="x", epoch=0, training=False)
    seen = set()
    for epoch in range(1, 25):
        flip = t.training_flip("x", epoch, seed=20260921); seen.add(flip)
        actual = prepare_image(image, seed=20260921, image_id="x", epoch=epoch, training=True)
        assert np.array_equal(actual, normal[:, :, ::-1] if flip else normal)
    assert seen == {False, True}


@pytest.mark.parametrize("name", ["teacher_scores.json", "predictions.jsonl", "selected.pt", "history.json"])
def test_completed_artifact_tamper_no_repair(tmp_path, monkeypatch, name):
    t, args = inputs(tmp_path, monkeypatch)
    monkeypatch.setattr(t, "build_blindfold_model", tiny([]))
    t.run_student(**args, epochs=1, batch_size=2)
    path = args["output"] / name; path.write_bytes(path.read_bytes() + b" ")
    before = {p.name: p.read_bytes() for p in args["output"].iterdir()}
    monkeypatch.setattr(t, "build_blindfold_model", lambda *a, **kw: pytest.fail("tamper loaded model"))
    with pytest.raises(ValueError): t.run_student(**args, epochs=1, batch_size=2, resume=True)
    assert before == {p.name: p.read_bytes() for p in args["output"].iterdir()}


def authenticated_inputs(root, monkeypatch):
    """Real producer/checkpoint/gate contracts; only tiny model forwards injected."""
    import torch
    from experiments.leaf_reference import blindfold_train as bt, student_evaluate as se
    source = fixture(root); doc = json.loads(source.read_text())
    doc["labels"] = ["early_blight", "late_blight", "leaf_mold"]
    source.write_text(json.dumps(doc))
    validation = root / "validation.json"
    validation.write_text(json.dumps(dict(doc, items=[r for r in doc["items"] if r["split"] == "validation"])))
    class Tiny(torch.nn.Module):
        def __init__(self, condition):
            super().__init__(); self.condition = condition
            self.bias = torch.nn.Parameter(torch.tensor([-.1, .0, .1]))
        def forward(self, rgb, *, context_shift=False):
            if self.condition == "whole_ce":
                return dict(logits=self.bias[None].expand(len(rgb), -1), class_errors=None, tile_errors=None)
            position = rgb[:, 0].mean((1, 2)) * 255 / 20 - 1
            errors = (position[:, None] - torch.arange(3)[None]).abs() / 10 + self.bias.sigmoid()[None] / 100
            tiles = errors[:, None].expand(-1, 16, -1)
            errors = tiles.mean(1)
            return dict(logits=-errors/.05, class_errors=errors, tile_errors=tiles)
    def build(condition, *, encoder_weights=None): return Tiny(condition)
    monkeypatch.setattr(bt, "build_blindfold_model", build)
    monkeypatch.setattr(mod(), "build_blindfold_model", build)
    paths = {}
    for name, condition in (("teacher", "blindfold_combined"), ("baseline", "whole_ce")):
        out = root / name
        bt.fit_blindfold(source, out, condition=condition, encoder_weights=None, epochs=1,
                        batch_size=16, threads=2, synthetic=True)
        predictions = root / (name + ".jsonl")
        bt.predict_blindfold(out / "selected.pt", validation, predictions, synthetic=True)
        paths[name + "_checkpoint"] = out / "selected.pt"
        paths[name + "_predictions"] = predictions
    gate = root / "gate.json"
    result = se.build_student_gate(manifest_path=source, prediction_manifest_path=validation,
                                  synthetic=True, **paths)
    assert result["eligible"] is True
    gate.write_text(json.dumps(result))
    return dict(manifest=source, prediction_manifest=validation, teacher=paths["teacher_checkpoint"],
                gate=gate, output=root / "student", encoder_weights=None, synthetic=True)


def test_real_gate_to_public_student_cli(tmp_path, monkeypatch, capsys):
    t = mod(); args = authenticated_inputs(tmp_path, monkeypatch)
    cli = ["run", "--synthetic", "--epochs", "1", "--batch-size", "2"]
    for name in ("manifest", "prediction_manifest", "gate", "teacher", "output"):
        cli += ["--" + name.replace("_", "-"), str(args[name])]
    assert t.main(cli) == 0
    receipt = json.loads(capsys.readouterr().out)
    assert receipt["status"] == "complete"
    monkeypatch.setattr(t, "build_blindfold_model", lambda *a, **kw: pytest.fail("resume constructed model"))
    before = {p.name: p.read_bytes() for p in args["output"].iterdir()}
    assert t.main(cli + ["--resume"]) == 0
    assert before == {p.name: p.read_bytes() for p in args["output"].iterdir()}


def test_forged_gate_refuses_before_output(tmp_path, monkeypatch):
    t = mod(); args = authenticated_inputs(tmp_path, monkeypatch)
    gate = json.loads(args["gate"].read_text()); gate["eligible"] = False
    args["gate"].write_text(json.dumps(gate))
    monkeypatch.setattr(t, "build_blindfold_model", lambda *a, **kw: pytest.fail("forged gate reached model"))
    with pytest.raises(ValueError): t.run_student(**args, epochs=1, batch_size=2)
    assert not args["output"].exists()


@pytest.mark.parametrize("defect", ["missing", "flip", "validation", "scores", "teacher", "recipe", "data", "labels"])
def test_partial_cache_identity_refusal(tmp_path, monkeypatch, defect):
    t, args = inputs(tmp_path, monkeypatch)
    monkeypatch.setattr(t, "build_blindfold_model", tiny([], interrupt=True))
    with pytest.raises(RuntimeError): t.run_student(**args, epochs=2, batch_size=2)
    path = args["output"] / "teacher_scores.json"; cache = json.loads(path.read_text())
    if defect == "missing": cache["rows"].pop()
    if defect == "flip": cache["rows"][0]["flipped"] = True
    if defect == "validation": cache["rows"][0]["split"] = "validation"
    if defect == "scores": cache["rows"][0]["scores"] = [1., 1., 1.]
    if defect == "teacher": args["teacher"].write_bytes(b"changed")
    if defect == "data":
        value = json.loads(args["manifest"].read_text()); value["note"] = "changed"
        args["manifest"].write_text(json.dumps(value))
    if defect == "labels": cache["binding"]["recipe"]["class_order"].reverse()
    cache["rows_sha256"] = hashlib.sha256(t._json_bytes(cache["rows"])).hexdigest()
    path.write_text(json.dumps(cache))
    monkeypatch.setattr(t, "build_blindfold_model", lambda *a, **kw: pytest.fail("changed cache reached model"))
    with pytest.raises(ValueError): t.run_student(**args, epochs=1 if defect == "recipe" else 2, batch_size=2, resume=True)


def test_epoch_resume_matches_uninterrupted_and_reuses_teacher_cache(tmp_path, monkeypatch):
    import torch
    t, args = inputs(tmp_path, monkeypatch); calls = []
    monkeypatch.setattr(t, "build_blindfold_model", tiny(calls, interrupt=True))
    with pytest.raises(RuntimeError): t.run_student(**args, epochs=2, batch_size=2)
    cache = (args["output"] / "teacher_scores.json").read_bytes()
    calls.clear(); monkeypatch.setattr(t, "build_blindfold_model", tiny(calls))
    t.run_student(**args, epochs=2, batch_size=2, resume=True)
    assert calls == ["whole_ce"] and (args["output"] / "teacher_scores.json").read_bytes() == cache
    other = tmp_path / "control"
    t.run_student(**dict(args, output=other), epochs=2, batch_size=2)
    left = torch.load(args["output"] / "last.pt", weights_only=True)
    right = torch.load(other / "last.pt", weights_only=True)
    assert torch.equal(left["model_state"]["bias"], right["model_state"]["bias"])
    assert left["history"] == right["history"]


def test_poisoned_unpublished_selected_refuses_before_repair(tmp_path, monkeypatch):
    t, args = inputs(tmp_path, monkeypatch)
    monkeypatch.setattr(t, "build_blindfold_model", tiny([]))
    t.run_student(**args, epochs=1, batch_size=2)
    (args["output"] / "receipt.json").unlink()  # Synthetic crash before final publication.
    path = args["output"] / "selected.pt"; path.write_bytes(b"poison")
    before = {p.name: p.read_bytes() for p in args["output"].iterdir()}
    monkeypatch.setattr(t, "build_blindfold_model", lambda *a, **kw: pytest.fail("poison reached model"))
    with pytest.raises(ValueError): t.run_student(**args, epochs=1, batch_size=2, resume=True)
    assert before == {p.name: p.read_bytes() for p in args["output"].iterdir()}


def test_invalid_completed_predictions_retained_full_denominator(tmp_path, monkeypatch):
    import torch
    t, args = inputs(tmp_path, monkeypatch)
    def create(condition, **kwargs):
        model = tiny([])(condition, **kwargs); forward = model.forward
        def conditional(rgb):
            result = forward(rgb)
            # Validation used for selection is batched2; retained predictions are1.
            if condition == "whole_ce" and not model.training and len(rgb) == 1:
                result["logits"] = torch.full((1, 3), float("nan"))
            return result
        model.forward = conditional; return model
    # Keep selection valid independently; testing completed prediction policy only.
    monkeypatch.setattr(t, "_validation", lambda *a, **kw: .2)
    monkeypatch.setattr(t, "build_blindfold_model", create)
    receipt = t.run_student(**args, epochs=1, batch_size=2)
    rows = [json.loads(line) for line in (args["output"] / "predictions.jsonl").read_text().splitlines()]
    assert receipt["status"] == "complete" and len(rows) == 3
    assert all(r["status"] == "error" and r["predicted_label"] is None and r["probabilities"] is None
               and r["reason"] == "invalid_model_output" for r in rows)
    assert "nan" not in (args["output"] / "predictions.jsonl").read_text().lower()


def test_changed_initializer_not_ignored_on_completed_resume(tmp_path, monkeypatch):
    t, args = inputs(tmp_path, monkeypatch)
    monkeypatch.setattr(t, "build_blindfold_model", tiny([]))
    t.run_student(**args, epochs=1, batch_size=2)
    bad = tmp_path / "wrong_weights.pt"; bad.write_bytes(b"not the pinned initializer")
    with pytest.raises(ValueError):
        t.run_student(**dict(args, encoder_weights=bad), epochs=1, batch_size=2, resume=True)
