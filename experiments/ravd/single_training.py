"""Single-image training data, paired objectives and backbone gradient scaling."""
from __future__ import annotations

import argparse
from itertools import islice
import json
import math
from pathlib import Path
import random
from statistics import median

import numpy as np
import torch

from . import students, views
from .data.dataset import _ImageRows, _read_manifest, _teacher_logits, epoch_order, file_sha256, make_loader
from .evaluate import write_json
from .losses import N_LOCAL
from .objectives import build_objective
from .single_augmentation import augmented_overview, mixed_loss
from .single_region import AUXILIARY_METHODS, MATCHED_METHOD, REPLAY_METHODS, auxiliary_loss

AUGMENTATIONS = frozenset(("mixup", "cutmix"))
METHODS = AUGMENTATIONS.union(AUXILIARY_METHODS)
TARGET_FILES = ("region_targets_path", "gradient_scale_path")


def validate_settings(config):
    method, params = config["method"], config["method_params"]
    if method in AUGMENTATIONS:
        if params != {} or config["coef_a"] != 0 or config["coef_b"] != 0:
            raise ValueError("strong augmentation uses mixed hard labels without a KD term")
    elif method in AUXILIARY_METHODS:
        if not isinstance(params, dict) or set(params) != {"kd_weight", "scale_multiplier"}:
            raise ValueError("regional KD requires kd_weight and scale_multiplier")
        if params["kd_weight"] not in (0.25, 0.5) or params["scale_multiplier"] not in (0.25, 1.0):
            raise ValueError("unsupported KD weight or auxiliary scale multiplier")
        if not math.isfinite(config["coef_a"]) or config["coef_a"] <= 0 or config["coef_b"] != 0:
            raise ValueError("regional KD requires a positive auxiliary coefficient and zero relative coefficient")
    for key in TARGET_FILES:
        if (key in config) != (method in AUXILIARY_METHODS):
            raise ValueError(f"{key} is required only for single-image regional distillation")
        if key in config and (not isinstance(config[key], str) or not config[key] or "\x00" in config[key]):
            raise ValueError(f"invalid {key}")


def _check_probs(array, shape):
    if (array.shape != shape or array.dtype.kind != "f" or not np.isfinite(array).all()
            or np.any(array < 0) or not np.allclose(array.sum(-1), 1, rtol=1e-5, atol=1e-6)):
        raise ValueError(f"expected finite categorical targets of shape {shape}")
    return torch.from_numpy(array.astype(np.float32, copy=False))


class SingleImageTrainingData(_ImageRows):
    def __init__(self, config):
        manifest = _read_manifest(config)
        if manifest.get("scope") != "development" or manifest.get("test_sealed") is not True:
            raise ValueError("single-image development requires a sealed development manifest")
        rows = [(i, row) for i, row in enumerate(manifest["records"]) if row["split"] == "train"]
        super().__init__(manifest, config["image_root"], rows, input_resolution=config["input_resolution"])
        self.method = config["method"]
        self.seed = config["seed"]
        self.epoch = 1
        if self.method in AUGMENTATIONS:
            return
        labels = [row["label"] for _, row in rows]
        with np.load(config["formal_head_path"], allow_pickle=False) as head:
            self.t_glob = _teacher_logits(config["teacher_global_cache"], config["dataset"],
                                          self.image_ids, labels, head["W"], head["b"], (len(self),))
        with np.load(config["region_targets_path"], allow_pickle=False) as table:
            meta = json.loads(str(table["metadata"]))
            expected_kind = "patch" if self.method == "patch_region" else "crop"
            if (table["image_ids"].tolist() != self.image_ids or table["labels"].tolist() != labels
                    or meta["kind"] != expected_kind or meta["T"] != 4
                    or meta["manifest_sha256"] != file_sha256(config["manifest_path"])
                    or meta["teacher_report_sha256"] != file_sha256(
                        Path(config["formal_head_path"]).with_name("teacher_report.json"))):
                raise ValueError("teacher target rows or provenance differ from the training inputs")
            self.target_key = "ensemble_targets" if self.method == "whole_ensemble" else "region_targets"
            shape = (len(self), self.num_classes) if self.method == "whole_ensemble" else (
                len(self), N_LOCAL, self.num_classes)
            self.targets = _check_probs(table[self.target_key], shape)

    def __getitem__(self, index):
        row_number, row = self.rows[index]
        sample = {"row_index": row_number, "y": row["label"], "image_id": row["image_id"]}
        with views.load_oriented_rgb(self.image_root / row["path"]) as image:
            size = self.input_resolution
            if self.method in AUGMENTATIONS:
                sample["views"] = augmented_overview(image, size, self.seed, self.epoch, row["image_id"])
                return sample
            boxes = views.grid_boxes(*image.size)
            pixels = views.to_float_tensor(image)
            sample["views"] = views.normalize(views.direct_view(pixels, boxes[0], size)).unsqueeze(0)
            if self.method in REPLAY_METHODS:
                sample["crop_views"] = views.normalize(torch.stack([
                    views.direct_view(pixels, box, size) for box in boxes[1:]
                ]))
            elif self.method != "whole_ensemble":
                sample["region_boxes"] = torch.tensor(boxes[1:]) / torch.tensor(list(image.size) * 2)
        sample["t_glob"] = self.t_glob[index]
        sample[self.target_key] = self.targets[index]
        return sample


def training_objective(config):
    method = config["method"]
    if method in AUGMENTATIONS:
        def augmented(model, batch, epoch):
            loss = mixed_loss(model, batch, method, config["seed"], epoch)
            return loss, {"H": loss.detach().item()}
        return augmented

    params = config["method_params"]
    report = json.loads(Path(config["gradient_scale_path"]).read_text())
    matched = MATCHED_METHOD.get(method, method)
    if (report["method"] != matched or report["kd_weight"] != params["kd_weight"]
            or report["target_sha256"] != file_sha256(config["region_targets_path"])
            or report["scale_inputs"] != _scale_inputs(config)
            or config["coef_a"] != report["ratio"] * params["scale_multiplier"]):
        raise ValueError("requested auxiliary coefficient differs from its calibration")
    base = build_objective("A", {"kd_weight": params["kd_weight"]}, 0, 0)

    def regional(model, batch, epoch):
        out, aux = auxiliary_loss(model, batch, method)
        glob, components = base(out, batch, epoch)
        return glob + config["coef_a"] * aux, {**components, "local": aux.detach().item()}

    return regional


def _scale_inputs(config):
    keys = ("dataset", "student_backbone", "trainable_stages", "input_resolution", "batch_size")
    files = ("pretrained_state_path", "manifest_path", "formal_head_path", "teacher_global_cache")
    return {**{key: config[key] for key in keys}, **{key: file_sha256(config[key]) for key in files}}


def _norm(loss, parameters, retain_graph=False):
    gradients = torch.autograd.grad(loss, parameters, retain_graph=retain_graph)
    return float(torch.linalg.vector_norm(torch.stack([torch.linalg.vector_norm(g) for g in gradients])))


def calibrate(base_path, method, targets_path, out, device, workers):
    from . import train
    base_config = train.validate_config(base_path)
    if base_config["method"] != "A" or base_config["seed"] != 17:
        raise ValueError("calibration uses the development G configuration with shared seed 17")
    kd_weight = base_config["method_params"].get("kd_weight", 0.25)
    base = build_objective("A", {"kd_weight": kd_weight}, 0, 0)
    seed = base_config["seed"]
    train.apply_determinism(device)
    data = SingleImageTrainingData({**base_config, "method": method, "region_targets_path": str(targets_path)})
    order = epoch_order(len(data), seed, 1)
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    model = students.build_student(data.num_classes, base_config["student_backbone"],
                                   base_config["pretrained_state_path"],
                                   trainable_stages=base_config["trainable_stages"]).float()
    initial = train._state_sha256(model)
    model.to(device).train()
    parameters = [p for p in model.encoder.parameters() if p.requires_grad]
    loader = make_loader(data, base_config["batch_size"], order=order, num_workers=workers)
    glob_norms, aux_norms, image_ids = [], [], []
    for batch in islice(loader, 8):
        batch = {k: v.to(device) if isinstance(v, torch.Tensor) else v for k, v in batch.items()}
        result, aux = auxiliary_loss(model, batch, method)
        glob, _ = base(result, batch, 1)
        glob_norms.append(_norm(glob, parameters, retain_graph=True))
        aux_norms.append(_norm(aux, parameters))
        image_ids.append(batch["image_ids"])
    if (len(image_ids) != 8 or any(len(ids) != base_config["batch_size"] for ids in image_ids)
            or any(not math.isfinite(x) or x <= 0 for x in glob_norms + aux_norms)):
        raise ValueError("expected eight full batches with positive finite backbone gradient norms")
    ratio = median(glob_norms) / median(aux_norms)
    write_json(out, {"method": method, "kd_weight": kd_weight, "seed": seed,
                     "initial_state_sha256": initial, "image_ids": image_ids, "global_norms": glob_norms,
                     "auxiliary_norms": aux_norms, "ratio": ratio, "scale_inputs": _scale_inputs(base_config),
                     "target_sha256": file_sha256(targets_path)})
    print(f"{method}: ratio={ratio}", flush=True)


def main():
    parser = argparse.ArgumentParser(description="Calibrate auxiliary losses on paired training minibatches.")
    parser.add_argument("--base", type=Path, required=True)
    parser.add_argument("--method", required=True, choices=sorted(set(AUXILIARY_METHODS) - MATCHED_METHOD.keys()))
    parser.add_argument("--targets", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--device", default="cuda:0")
    parser.add_argument("--num-workers", type=int, default=4)
    args = parser.parse_args()
    if args.out.exists():
        parser.error(f"output exists: {args.out}")
    calibrate(args.base, args.method, args.targets, args.out, args.device, args.num_workers)


if __name__ == "__main__":
    main()
