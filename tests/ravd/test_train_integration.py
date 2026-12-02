from __future__ import annotations

import hashlib
from importlib.util import find_spec
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import numpy as np
from PIL import Image
import torch

from experiments.ravd import students, teacher, train, views


def make_job(root, *, n_train=5, n_val=3, n_test=2):
    """A local three-class manifest, raw feature caches and synthetic encoder weights."""
    num_classes = 3
    image_root = root / "images"
    image_root.mkdir()
    records = []
    for split, count in (("train", n_train), ("val", n_val), ("test", n_test)):
        for i in range(count):
            image_id = f"{split}-{i:02d}"
            path = image_id + ".png"
            pixels = (np.arange(24 * 24 * 3).reshape(24, 24, 3) + 37 * i) % 256
            Image.fromarray(pixels.astype(np.uint8)).save(image_root / path)
            records.append({"image_id": image_id, "path": path, "label": i % num_classes, "split": split,
                            "fold": i % 5 if split == "train" else None, "dup_group": None,
                            "file_sha256": hashlib.sha256((image_root / path).read_bytes()).hexdigest()})
    records.sort(key=lambda r: (r["split"], r["label"], r["image_id"]))
    manifest = {"schema": "ravd_split_manifest_v1", "dataset": "synthetic",
                "class_names": ["a", "b", "c"], "records": records}
    manifest_path = root / "manifest.json"
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    training = [r for r in records if r["split"] == "train"]
    rng = np.random.default_rng(839)
    head = root / "head.npz"
    np.savez(head, W=rng.normal(size=(num_classes, 4)), b=rng.normal(size=num_classes))
    meta = {"dataset": "synthetic", "split": "train", "image_ids": [r["image_id"] for r in training],
            "labels": [r["label"] for r in training], "oriented_sizes": [[24, 24]] * n_train,
            "class_order_sha256": hashlib.sha256(b"a,b,c").hexdigest(),
            "encoder_sha256": hashlib.sha256(b"synthetic teacher").hexdigest(),
            "head_sha256": hashlib.sha256(head.read_bytes()).hexdigest(),
            "split_manifest_sha256": hashlib.sha256(manifest_path.read_bytes()).hexdigest(),
            "code_sha256": {"teacher.py": hashlib.sha256(Path(teacher.__file__).read_bytes()).hexdigest()}}
    for role, shape in (("global", (n_train, 4)), ("view", (n_train, 10, 4))):
        features = rng.normal(size=shape).astype(np.float32)
        boxes = [(0, 0, 24, 24)] if role == "global" else views.grid_boxes(24, 24)
        teacher.save_cache(root / (role + ".npz"),
                           {"features": features, "logits": np.full((*shape[:-1], num_classes), -123.0)},
                           {**meta, "view_boxes": [boxes] * n_train})
    pretrained = root / "pretrained.pt"
    torch.save({"weight": torch.arange(12, dtype=torch.float32).reshape(4, 3) / 12,
                "bias": torch.zeros(4)}, pretrained)
    return {"run_name": "trial", "dataset": "synthetic", "student_backbone": "mobilenet_v3_small",
            "trainable_stages": None, "seed": 17, "method": "B", "method_params": {},
            "coef_a": 0.7, "coef_b": 0.2, "epochs": 2, "batch_size": 2, "drop_last": False,
            "lr_head": 0.002, "lr_encoder": 0.0003, "weight_decay": 0.01,
            "selection_metric": "macro_recall", "manifest_path": str(manifest_path),
            "image_root": str(image_root), "teacher_global_cache": str(root / "global.npz"),
            "teacher_view_cache": str(root / "view.npz"), "formal_head_path": str(head),
            "weight_table_path": None, "pretrained_state_path": str(pretrained), "output_dir": str(root / "out")}


class TestRealTraining(unittest.TestCase):
    def test_two_mobilenet_updates_preserve_frozen_parameters_and_bn(self):
        if find_spec("pytest") is not None:
            import pytest
            pytest.importorskip("torchvision")
        elif find_spec("torchvision") is None:
            self.skipTest("torchvision is unavailable")
        from torchvision import models

        with TemporaryDirectory() as folder:
            config = make_job(Path(folder), n_train=2, n_val=1, n_test=1)
            config.update(epochs=1, batch_size=1)
            torch.manual_seed(271)
            torch.save(models.mobilenet_v3_small(weights=None).state_dict(), config["pretrained_state_path"])
            torch.manual_seed(config["seed"])
            initial = students.ViewStudent(3, "mobilenet_v3_small", config["pretrained_state_path"])
            frozen = {n: p for n, p in initial.named_parameters() if not p.requires_grad}
            bn = {n: b for n, b in initial.named_buffers()
                  if n.endswith(("running_mean", "running_var", "num_batches_tracked"))}
            self.assertTrue(frozen and bn)
            record = train.run_training(config, device="cpu", num_workers=0)
            self.assertEqual(record["status"], "completed")
            path = Path(config["output_dir"]) / config["run_name"] / "last.pt"
            last = torch.load(path, map_location="cpu", weights_only=True)
            self.assertEqual(last["history"][0]["steps"], 2)
            steps = {int(s["step"]) for s in last["optimizer_state_dict"]["state"].values()}
            self.assertEqual(steps, {2})
            state = last["model_state_dict"]
            for name, before in {**frozen, **bn}.items():
                self.assertTrue(torch.equal(before, state[name]), name)
            for prefix in ("encoder", "overview_head", "detail_features", "detail_values", "detail_scores"):
                self.assertTrue(any(p.requires_grad and not torch.equal(p, state[n])
                                    for n, p in initial.named_parameters() if n.startswith(prefix + ".")), prefix)
