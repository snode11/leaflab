"""Tiny generated boundaries only; never load a model or disease image."""
import hashlib
import importlib
import json
import subprocess
import sys
from types import SimpleNamespace

import pytest

REVISION = "0c351dd01ed87e9c1b53cbc748cba10e6187ff3b"


def snapshot(root):
    path = root / REVISION
    path.mkdir()
    raw = json.dumps(dict(model_type="qwen3_vl", text_config=dict(hidden_size=4096,
                        num_hidden_layers=36))).encode()
    (path / "config.json").write_bytes(raw)
    receipt = path / ".cache/huggingface/download/config.json.metadata"
    receipt.parent.mkdir(parents=True)
    blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
    receipt.write_text(f"{REVISION}\n{blob}\n1700000000.0\n")
    return path


def mod():
    return importlib.import_module("experiments.leaf_reference.qwen8_runtime")


def test_snapshot_pin_and_tamper(tmp_path):
    r = mod(); path = snapshot(tmp_path)
    assert len(r.validate_snapshot(path)) == 64
    (path / "config.json").write_text("{}")
    with pytest.raises(ValueError): r.validate_snapshot(path)


def test_four_b_snapshot_is_not_an_eight_b_identity(tmp_path):
    from test_qwen_runtime import snapshot as four_b_snapshot
    with pytest.raises(ValueError): mod().validate_snapshot(four_b_snapshot(tmp_path))


@pytest.mark.parametrize("text,label", [("early_blight", "early_blight"),
    ("late_blight", "late_blight"), ("leaf_mold", "leaf_mold"),
    (" early_blight", None), ("early_blight\n", None), ("Early Blight", None),
    ("early_blight late_blight", None), ("", None)])
def test_exact_parser(text, label):
    assert mod().parse_label(text) == label


def test_lazy_imports():
    code = "import sys; import experiments.leaf_reference.qwen8_runtime; assert not any(x in sys.modules for x in ['torch','transformers','peft'])"
    subprocess.run([sys.executable, "-B", "-c", code], check=True)


def test_prompt_order_and_no_truth():
    r = mod(); rows = r.messages()
    assert [x["role"] for x in rows] == ["system", "user"]
    assert [x["type"] for x in rows[1]["content"]] == ["image", "text"]
    assert rows[1]["content"][1]["text"].endswith("early_blight\nlate_blight\nleaf_mold")
    assert r.messages("leaf_mold")[-1] == {"role": "assistant", "content": "leaf_mold"}
    with pytest.raises(ValueError): r.messages("other")


def test_answer_mask_includes_only_answer_and_eos():
    import torch
    r = mod()
    ids = torch.tensor([[90, 11, 12, 99, 5]])
    mask = r.answer_labels(ids, [(0, 3), (3, 5), (5, 8), (8, 9), (9, 10)], 3, 8, 99)
    assert mask.tolist() == [[-100, 11, 12, 99, -100]]
    with pytest.raises(ValueError): r.answer_labels(ids, [(0, 4)] * 5, 3, 8, 99)


def test_adapter_freezes_base_and_rejects_other_targets(monkeypatch):
    import torch
    r = mod()
    class Fake(torch.nn.Module):
        def __init__(self):
            super().__init__(); self.base = torch.nn.Parameter(torch.ones(1))
        def named_parameters(self, **kwargs):
            return iter([("base", self.base)])
        def named_modules(self, **kwargs):
            return [(f"model.language_model.layers.{i}.self_attn.{k}_proj", None)
                    for i in range(36) for k in "qkvo"]
    model = Fake()
    seen = {}
    def wrap(m, config):
        assert not m.base.requires_grad
        seen.update(config)
        m.register_parameter("lora_A", torch.nn.Parameter(torch.zeros(1)))
        m.named_parameters = lambda: iter([("base", m.base),
            ("base_model.model.model.language_model.layers.0.self_attn.q_proj.lora_A.default.weight", m.lora_A)])
        return m
    monkeypatch.setitem(sys.modules, "peft", SimpleNamespace(LoraConfig=lambda **kw: kw, get_peft_model=wrap))
    runtime_model = r.configure_adapter(model, seed=3)
    assert runtime_model is model and seen["r"] == 8 and seen["lora_alpha"] == 16
    assert seen["lora_dropout"] == 0 and len(seen["target_modules"]) == 144
    assert not model.base.requires_grad


def test_adapter_export_only_declared_trainables():
    import torch
    r = mod()
    model = torch.nn.Module(); model.register_parameter("base", torch.nn.Parameter(torch.ones(2), requires_grad=False))
    model.register_parameter("adapter", torch.nn.Parameter(torch.ones(1)))
    runtime = r.Qwen8Runtime(model, None, device="cpu", trainable_names=("adapter",))
    assert set(runtime.adapter_state()) == {"adapter"}
    with pytest.raises(ValueError): runtime.load_adapter_state({"base": torch.ones(2)})
    runtime.load_adapter_state({"adapter": torch.tensor([2.])})
    assert model.adapter.item() == 2 and model.base.tolist() == [1., 1.]


def test_greedy_generation_preserves_decode(monkeypatch):
    import torch
    r = mod(); calls = {}
    class Model(torch.nn.Module):
        def generate(self, **kw):
            calls.update(kw); return torch.tensor([[10, 11, 20, 21]])
    processor = SimpleNamespace(batch_decode=lambda ids, **kw: [" late_blight\n"])
    runtime = r.Qwen8Runtime(Model(), processor, device="cpu")
    monkeypatch.setattr(runtime, "encode", lambda *a: {"input_ids": torch.tensor([[10, 11]])})
    assert runtime.generate(object()) == " late_blight\n"
    assert calls["do_sample"] is False and calls["num_beams"] == 1
    assert calls["max_new_tokens"] == 32 and "temperature" not in calls
    assert calls["use_cache"] is True  # Same inference cache semantics for base and LoRA.


def test_local_loader_no_quantization_or_download(tmp_path, monkeypatch):
    import torch
    r = mod(); path = snapshot(tmp_path); calls = []
    class Model(torch.nn.Module):
        config = SimpleNamespace(_commit_hash=None)
    model = Model()
    def processor_load(path, **kw):
        calls.append(("processor", path, kw)); return SimpleNamespace(tokenizer=SimpleNamespace(is_fast=True))
    def model_load(path, **kw):
        calls.append(("model", path, kw)); return model
    monkeypatch.setattr(torch.cuda, "is_available", lambda: True)
    monkeypatch.setattr(torch.cuda, "is_bf16_supported", lambda: True)
    monkeypatch.setitem(sys.modules, "transformers", SimpleNamespace(
        AutoProcessor=SimpleNamespace(from_pretrained=processor_load),
        Qwen3VLForConditionalGeneration=SimpleNamespace(from_pretrained=model_load)))
    runtime = r.Qwen8Runtime.from_local(path, trainable=False)
    assert runtime.model is model and [c[0] for c in calls] == ["processor", "model"]
    assert all(c[1] == str(path) and c[2]["local_files_only"] is True for c in calls)
    assert calls[1][2]["dtype"] == torch.bfloat16
    assert "quantization_config" not in calls[1][2]
    model.config._commit_hash = "0" * 40
    with pytest.raises(ValueError): r.Qwen8Runtime.from_local(path, trainable=False)


def test_actual_encode_joint_offsets_image_and_answer_loss():
    import torch
    from PIL import Image
    r = mod(); seen = {}
    class Processor:
        image_token = "[IMG]"; image_token_id = 200
        tokenizer = SimpleNamespace(eos_token_id=201)
        def apply_chat_template(self, rows, **kwargs):
            prompt = rows[0]["content"] + "[IMG]" + rows[1]["content"][1]["text"] + "\nASSISTANT\n"
            return prompt if len(rows) == 2 else prompt + rows[2]["content"] + "[EOS]"
        def __call__(self, **kwargs):
            seen.update(kwargs)
            text = kwargs["text"][0].replace("[IMG]", "[IMG]" * 144)
            tokens, offsets, i = [], [], 0
            while i < len(text):
                if text[i:].startswith("[IMG]"): token, width = 200, 5
                elif text[i:].startswith("[EOS]"): token, width = 201, 5
                else: token, width = ord(text[i]), 1
                tokens.append(token); offsets.append([i, i + width]); i += width
            result = dict(input_ids=torch.tensor([tokens]), image_grid_thw=torch.tensor([[1, 24, 24]]))
            if kwargs["return_offsets_mapping"]: result["offset_mapping"] = torch.tensor([offsets])
            return result
    class Model(torch.nn.Module):
        def forward(self, **kwargs):
            seen["forward"] = kwargs
            logits = torch.zeros((*kwargs["input_ids"].shape, 256), requires_grad=True)
            return SimpleNamespace(loss=torch.nn.functional.cross_entropy(
                logits[:, :-1].reshape(-1, 256), kwargs["labels"][:, 1:].reshape(-1)))
    runtime = r.Qwen8Runtime(Model(), Processor())
    loss = runtime.loss(Image.new("RGB", (20, 40), "red"), "late_blight")
    assert loss.item() == pytest.approx(5.545177, abs=1e-5)
    assert len(seen["images"]) == 1 and seen["images"][0].size == (384, 384)
    assert seen["images"][0].getpixel((0, 0)) == (0, 0, 0)
    assert seen["do_resize"] is False and seen["truncation"] is False
    labels = seen["forward"]["labels"]
    assert labels[labels != -100].tolist() == [*map(ord, "late_blight"), 201]
    assert (labels == 200).sum() == 0 and seen["forward"]["use_cache"] is False


def test_nonfinite_adapter_cannot_be_exported():
    import torch
    r = mod(); model = torch.nn.Module()
    model.register_parameter("adapter", torch.nn.Parameter(torch.tensor([float("nan")])))
    runtime = r.Qwen8Runtime(model, None, trainable_names=("adapter",))
    with pytest.raises(ValueError): runtime.adapter_state()


def test_bf16_stop_before_processor(tmp_path, monkeypatch):
    import torch
    r = mod(); path = snapshot(tmp_path)
    monkeypatch.setattr(torch.cuda, "is_available", lambda: True)
    monkeypatch.setattr(torch.cuda, "is_bf16_supported", lambda: False)
    monkeypatch.setitem(sys.modules, "transformers", None)
    with pytest.raises(ValueError, match="BF16"): r.Qwen8Runtime.from_local(path)


def test_incomplete_language_adapter_coverage_refuses_before_peft(monkeypatch):
    import torch
    r = mod()
    class Incomplete(torch.nn.Module):
        def parameters(self):
            return iter(())
        def named_modules(self):
            return [(f"model.language_model.layers.0.self_attn.{k}_proj", None) for k in "qkvo"]
    monkeypatch.setitem(sys.modules, "peft", SimpleNamespace(
        LoraConfig=lambda **kw: kw, get_peft_model=lambda *a: pytest.fail("partial coverage accepted")))
    with pytest.raises(ValueError): r.configure_adapter(Incomplete(), seed=3)
