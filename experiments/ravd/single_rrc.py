"""Paired random crops and online formal-head targets for single-image distillation."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import torch
from torch import nn

from . import teacher, views
from .data.dataset import _ImageRows, _read_manifest
from .losses import GLOBAL_COEF, TEMPERATURE
from .single_augmentation import _crop_box, _generator


def validate(params):
    spec = params["online_rrc"]
    fixed = {"scale": [0.6, 1.0], "ratio": [0.75, 4 / 3], "hflip": True,
             "teacher_backbone": "dinov2_vitb14", "teacher_resolution": 448, "temperature": TEMPERATURE}
    if (params.keys() != {"online_rrc", "kd_weight"} or params["kd_weight"] != GLOBAL_COEF
            or not isinstance(spec, dict) or spec.keys() - {"teacher_weights_path", "hub_dir"} != fixed.keys()
            or any(spec[k] != v for k, v in fixed.items()) or spec["hflip"] is not True
            or type(spec["teacher_resolution"]) is not int):
        raise ValueError("online_rrc requires the configured DINOv2 448 crop, flip and raw KD settings")
    for key in ("teacher_weights_path", "hub_dir"):
        path = spec.get(key)
        if key == "hub_dir" and path is None:
            continue
        if not isinstance(path, str) or not path.strip() or "\x00" in path:
            raise ValueError(f"online_rrc requires a valid local {key}")


class OnlineCropData(_ImageRows):
    """Sample one source rectangle and flip per image and epoch for both encoders."""

    def __init__(self, config):
        manifest = _read_manifest(config)
        if manifest.get("scope") != "development" or manifest.get("test_sealed") is not True:
            raise ValueError("online RRC training requires a sealed development manifest")
        rows = ((i, row) for i, row in enumerate(manifest["records"]) if row["split"] == "train")
        super().__init__(manifest, config["image_root"], rows, input_resolution=config["input_resolution"])
        self.teacher_resolution = config["method_params"]["online_rrc"]["teacher_resolution"]
        self.seed = config["seed"]
        self.epoch = 1

    def __getitem__(self, index):
        row_index, row = self.rows[index]
        rng = _generator("online-rrc", self.seed, self.epoch, [row["image_id"]])
        with views.load_oriented_rgb(self.image_root / row["path"]) as image:
            box = _crop_box(*image.size, rng)
            pixels = views.to_float_tensor(image)
        flip = rng.random() < 0.5

        def resized(size):
            crop = views.direct_view(pixels, box, size)
            return views.normalize(crop.flip(-1) if flip else crop)

        return {"views": resized(self.input_resolution).unsqueeze(0), "teacher_view": resized(self.teacher_resolution),
                "y": row["label"], "row_index": row_index, "image_id": row["image_id"]}


class OnlineTeacher(nn.Module):
    """Frozen normalized CLS encoder with the formal linear head at its fitted precision."""

    def __init__(self, config, num_classes, encoder_factory=teacher.load_dinov2_vitb14):
        super().__init__()
        spec = config["method_params"]["online_rrc"]
        hub = spec.get("hub_dir") or Path(torch.hub.get_dir()) / "facebookresearch_dinov2_main"
        self.encoder = encoder_factory(hub, spec["teacher_weights_path"])
        with np.load(config["formal_head_path"], allow_pickle=False) as head:
            weight, bias = (torch.as_tensor(head[k], dtype=torch.float64) for k in ("W", "b"))
        if weight.ndim != 2 or weight.shape[0] != num_classes or bias.shape != (num_classes,):
            raise ValueError("online teacher formal head dimensions differ from the class catalog")
        self.register_buffer("weight", weight)
        self.register_buffer("bias", bias)
        self.requires_grad_(False).eval()

    @torch.no_grad()
    def forward(self, pixels):
        cls = self.encoder.forward_features(pixels)["x_norm_clstoken"]
        if cls.shape != (len(pixels), self.weight.shape[1]):
            raise ValueError("online teacher CLS features differ from the formal head dimensions")
        return nn.functional.linear(cls.double(), self.weight, self.bias).float()
