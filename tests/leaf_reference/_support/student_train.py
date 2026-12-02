import importlib
import json

from .qwen_train import fixture


def mod():
    return importlib.import_module("experiments.leaf_reference.student_train")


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
