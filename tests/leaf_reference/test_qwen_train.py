"""Tiny CPU adapter tests; synthetic source images, no Qwen execution."""
import hashlib
import importlib
import json

import pytest
from PIL import Image

from test_qwen_runtime import snapshot

LABELS = ("early_blight", "late_blight", "leaf_mold")


def fixture(root):
    items = []
    for split in ("train", "validation"):
        for n, label in enumerate(LABELS):
            key = f"{split}-{n}"; path = root / (key + ".png")
            Image.new("RGB", (8, 8), (20 + n * 20, 30, 40 + (split == "validation"))).save(path)
            items.append(dict(image_id=key, dataset_id="plantvillage", group_id=key,
                image_path=path.name, image_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                label_id=label, split=split, eligibility="leaf"))
    path = root / "manifest.json"
    path.write_text(json.dumps(dict(schema_version=1, synthetic=True,
        workflow="automatic_leaf_whole_image_v1", input_kind="whole_image", image_root=str(root), items=items)))
    return path


def mod():
    return importlib.import_module("experiments.leaf_reference.qwen_train")


def factory(calls):
    import torch
    from experiments.leaf_reference.qwen_runtime import QwenRuntime
    def create(snapshot, *, trainable, seed):
        calls.append(trainable)
        model = torch.nn.Module()
        model.register_parameter("base", torch.nn.Parameter(torch.ones(2), requires_grad=False))
        model.register_parameter("adapter", torch.nn.Parameter(torch.zeros(3), requires_grad=trainable))
        runtime = QwenRuntime(model, None, trainable_names=("adapter",) if trainable else ())
        runtime.loss = lambda image, answer: torch.nn.functional.cross_entropy(model.adapter[None],
                                                             torch.tensor([LABELS.index(answer)]))
        runtime.generate = lambda image: LABELS[max(0, min(2, image.getpixel((0, 0))[0] // 20 - 1))]
        return runtime
    return create


def test_fit_selected_adapter_and_no_runtime_complete_resume(tmp_path):
    import torch
    t = mod(); manifest = fixture(tmp_path); snap = snapshot(tmp_path); calls = []
    out = tmp_path / "fit"
    summary = t.fit_qwen(manifest, out, snapshot=snap, epochs=2, synthetic=True, runtime_factory=factory(calls))
    assert summary["epochs_done"] == 2 and summary["best_validation_macro_f1"] == 1.
    saved = torch.load(out / "selected.pt", weights_only=True)
    assert saved["selected_epoch"] == 1  # Earliest tie; no validation re-tuning.
    assert set(saved["weights"]) == {"adapter"} and "model_state" not in saved
    assert set(p.name for p in out.iterdir()) == {"last.pt", "selected.pt", "history.json"}
    before = {p.name: p.read_bytes() for p in out.iterdir()}
    def forbidden(*a, **kw): pytest.fail("completed resume created model")
    t.fit_qwen(manifest, out, snapshot=snap, epochs=2, synthetic=True, resume=True, runtime_factory=forbidden)
    assert before == {p.name: p.read_bytes() for p in out.iterdir()}
    assert calls == [True]


@pytest.mark.parametrize("condition", ["qwen_pretrained", "qwen_lora"])
def test_prediction_truth_free_binding_and_completed_resume(tmp_path, condition):
    t = mod(); manifest = fixture(tmp_path); snap = snapshot(tmp_path); calls = []
    checkpoint = None
    if condition == "qwen_lora":
        t.fit_qwen(manifest, tmp_path / "fit", snapshot=snap, epochs=1, synthetic=True, runtime_factory=factory(calls))
        checkpoint = tmp_path / "fit/selected.pt"
    output = tmp_path / "predictions.jsonl"
    t.predict_qwen(manifest, output, snapshot=snap, condition=condition, checkpoint=checkpoint,
                   synthetic=True, runtime_factory=factory(calls))
    rows = [json.loads(line) for line in output.read_text().splitlines()]
    assert len(rows) == 3 and all(r["split"] == "validation" for r in rows)
    assert all(not {"label_id", "true_label", "true_label_id"} & r.keys() for r in rows)
    assert all(r["predicted_label"] == r["raw_text"] and r["status"] == "valid" for r in rows)
    binding = json.loads(output.with_suffix(".jsonl.binding.json").read_text())
    assert binding["output_sha256"] == hashlib.sha256(output.read_bytes()).hexdigest()
    assert (binding["adapter_sha256"] is None) == (condition == "qwen_pretrained")
    before = output.read_bytes()
    t.predict_qwen(manifest, output, snapshot=snap, condition=condition, checkpoint=checkpoint,
        synthetic=True, runtime_factory=lambda *a, **kw: pytest.fail("complete prediction constructed runtime"))
    assert output.read_bytes() == before


@pytest.mark.parametrize("defect", ["heldout", "image_hash", "manifest", "snapshot"])
def test_invalid_preflight_before_factory_or_output(tmp_path, defect):
    t = mod(); manifest = fixture(tmp_path); snap = snapshot(tmp_path)
    value = json.loads(manifest.read_text())
    if defect == "heldout": value["items"][0]["split"] = "external"
    if defect == "image_hash": value["items"][0]["image_sha256"] = "0" * 64
    if defect == "manifest": value["synthetic"] = False
    if defect == "snapshot": (snap / "config.json").write_text("{}")
    manifest.write_text(json.dumps(value))
    with pytest.raises(ValueError):
        t.fit_qwen(manifest, tmp_path / "out", snapshot=snap, synthetic=True,
            runtime_factory=lambda *a, **kw: pytest.fail("invalid input reached model"))
    assert not (tmp_path / "out").exists()


def test_partial_prediction_resume_and_tamper_refusal(tmp_path):
    t = mod(); manifest = fixture(tmp_path); snap = snapshot(tmp_path); calls = []
    output = tmp_path / "predictions.jsonl"
    kwargs = dict(snapshot=snap, condition="qwen_pretrained", synthetic=True)
    count = []
    def interrupted(*a, **kw):
        runtime = factory(calls)(*a, **kw); generate = runtime.generate
        def once(image):
            count.append(1)
            if len(count) == 2: raise RuntimeError("synthetic interruption")
            return generate(image)
        runtime.generate = once
        return runtime
    with pytest.raises(RuntimeError): t.predict_qwen(manifest, output, **kwargs, runtime_factory=interrupted)
    assert len(output.read_text().splitlines()) == 1
    seen = []
    def continuing(*a, **kw):
        runtime = factory(calls)(*a, **kw); generate = runtime.generate
        def track(image): seen.append(1); return generate(image)
        runtime.generate = track; return runtime
    t.predict_qwen(manifest, output, **kwargs, runtime_factory=continuing)
    assert len(seen) == 2
    output.write_bytes(output.read_bytes() + b"\n")
    with pytest.raises(ValueError):
        t.predict_qwen(manifest, output, **kwargs, runtime_factory=lambda *a, **kw: pytest.fail("tamper constructed runtime"))


def test_training_interruption_epoch_resume_matches_uninterrupted(tmp_path):
    import torch
    t = mod(); manifest = fixture(tmp_path); snap = snapshot(tmp_path)
    calls = []
    def interrupt(*a, **kw):
        runtime = factory(calls)(*a, **kw); loss = runtime.loss; steps = []
        def fail_second_epoch(image, answer):
            steps.append(1)
            if len(steps) == 4: raise RuntimeError("interrupt")
            return loss(image, answer)
        runtime.loss = fail_second_epoch; return runtime
    args = dict(snapshot=snap, epochs=2, synthetic=True)
    with pytest.raises(RuntimeError): t.fit_qwen(manifest, tmp_path / "interrupted", **args, runtime_factory=interrupt)
    t.fit_qwen(manifest, tmp_path / "interrupted", **args, runtime_factory=factory(calls), resume=True)
    t.fit_qwen(manifest, tmp_path / "control", **args, runtime_factory=factory(calls))
    left = torch.load(tmp_path / "interrupted/last.pt", weights_only=True)
    right = torch.load(tmp_path / "control/last.pt", weights_only=True)
    assert torch.equal(left["weights"]["adapter"], right["weights"]["adapter"])
    assert left["history"] == right["history"]


def test_full_prefix_finalizes_without_runtime(tmp_path):
    t = mod(); manifest = fixture(tmp_path); snap = snapshot(tmp_path)
    output = tmp_path / "p.jsonl"; kwargs = dict(snapshot=snap, condition="qwen_pretrained", synthetic=True)
    t.predict_qwen(manifest, output, **kwargs, runtime_factory=factory([]))
    side = output.with_suffix(".jsonl.binding.json")
    value = json.loads(side.read_text()); value.pop("output_sha256"); side.write_text(json.dumps(value))
    raw = output.read_bytes()
    t.predict_qwen(manifest, output, **kwargs,
        runtime_factory=lambda *a, **kw: pytest.fail("full prefix requires no generation"))
    assert output.read_bytes() == raw and json.loads(side.read_text())["output_sha256"] == hashlib.sha256(raw).hexdigest()


def test_tiny_producer_to_evaluation_and_public_cli(tmp_path, monkeypatch, capsys):
    t = mod(); manifest = fixture(tmp_path); snap = snapshot(tmp_path)
    from experiments.leaf_reference.qwen_evaluate import evaluate_qwen
    monkeypatch.setattr(t.QwenRuntime, "from_local", factory([]))
    output = tmp_path / "p.jsonl"
    t.main(["predict", "--manifest", str(manifest), "--snapshot", str(snap), "--output", str(output),
            "--condition", "qwen_pretrained", "--synthetic"])
    assert json.loads(capsys.readouterr().out)["count"] == 3
    rows = [json.loads(line) for line in output.read_text().splitlines()]
    items = [r for r in json.loads(manifest.read_text())["items"] if r["split"] == "validation"]
    assert evaluate_qwen(items, rows)["sources"]["plantvillage"]["validation"]["macro_f1"] == 1.


def test_partial_accumulation_and_frozen_base(tmp_path):
    import torch
    t = mod(); manifest = fixture(tmp_path); snap = snapshot(tmp_path); captured = []
    def create(*a, **kw):
        runtime = factory([])(*a, **kw); captured.append(runtime)
        runtime.loss = lambda image, answer: (runtime.model.adapter - 1).square().mean()
        return runtime
    t.fit_qwen(manifest, tmp_path / "fit", snapshot=snap, epochs=1, synthetic=True, runtime_factory=create)
    runtime = captured[0]
    assert torch.equal(runtime.model.base, torch.ones(2))
    assert torch.all(runtime.model.adapter > 0)
    assert runtime.model.base.grad is None
