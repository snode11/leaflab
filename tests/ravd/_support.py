"""Shared synthetic job/spec builders for retained RAVD tests."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

import numpy as np
from PIL import Image
import torch

from experiments.ravd import teacher, views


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


def _family(size):
    return [{"name": f"contrast-{i}", "a": "candidate", "b": f"baseline-{i}"} for i in range(size)]


def write_spec(root, config, checkpoint, *, label="v2"):
    (root / "job.json").write_text(json.dumps(config), encoding="utf-8")
    spec = {
        "label": label,
        "manifests": {config["dataset"]: os.path.relpath(config["manifest_path"], root)},
        "job_configs": ["job.json"],
        "selection_rules": {"选择": ["甲", None, {"tie": True}]},
        "primary_family": _family(4) if label == "v2" else [],
        "statistics": {"n_boot": 10000, "rng_seed": 0, "alpha": 0.05, "tost_margin_pp": 0.5,
                       "mean_threshold_pp": 0.5, "required_positive": 4},
        "test_checkpoints": [{"config": "job.json", "checkpoint": os.path.relpath(checkpoint, root)}]
                            if label == "v2" else [],
    }
    path = root / "spec.json"
    path.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")
    return path
