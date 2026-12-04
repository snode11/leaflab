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

from . import single_region, students, views
from .data.dataset import (_ImageRows, _read_manifest, _teacher_logits, _view_target_logits,
                           epoch_order, file_sha256, make_loader)
from .evaluate import write_json
from .losses import N_LOCAL
from .objectives import build_objective
from .single_augmentation import augmented_overview, mixed_loss
from .single_comparisons import COMPARISON_METHODS, comparison_loss
from .single_ranking import RANK_METHODS, REPLAY_RANK, ranking_loss
from .single_region import MATCHED_METHOD, REPLAY_METHODS
from .single_targets import _checked_file

AUGMENTATIONS = frozenset(("mixup", "cutmix"))
SINGLE_METHODS = frozenset(RANK_METHODS) | COMPARISON_METHODS
AUXILIARY_METHODS = single_region.AUXILIARY_METHODS | SINGLE_METHODS
METHODS = AUGMENTATIONS.union(AUXILIARY_METHODS, REPLAY_RANK)
TARGET_FILES = ("region_targets_path", "gradient_scale_path", "edge_targets_path", "rank_gradient_scale_path")


def validate_settings(config):
    method, params = config["method"], config["method_params"]
    if method in SINGLE_METHODS or method in REPLAY_RANK:
        if not isinstance(params, dict) or any(type(v) not in (int, float) for v in params.values()):
            raise ValueError("regional KD weights and scale multipliers must be numbers")
    if method in AUGMENTATIONS:
        if params != {} or config["coef_a"] != 0 or config["coef_b"] != 0:
            raise ValueError("strong augmentation uses mixed hard labels without a KD term")
    elif method in REPLAY_RANK:
        if (set(params) != {"kd_weight", "scale_multiplier", "rank_scale_multiplier"}
                or params["kd_weight"] not in (0.25, 0.5) or params["scale_multiplier"] != 0.25
                or params["rank_scale_multiplier"] not in (0.25, 1.0)):
            raise ValueError("a replay combination requires the selected replay and a supported ranking multiplier")
        if any(type(config[k]) not in (int, float) or not math.isfinite(config[k]) or config[k] <= 0
               for k in ("coef_a", "coef_b")):
            raise ValueError("a replay combination requires positive replay and ranking coefficients")
    elif method in AUXILIARY_METHODS:
        if not isinstance(params, dict) or set(params) != {"kd_weight", "scale_multiplier"}:
            raise ValueError("regional KD requires kd_weight and scale_multiplier")
        if params["kd_weight"] not in (0.25, 0.5) or params["scale_multiplier"] not in (0.25, 1.0):
            raise ValueError("unsupported KD weight or auxiliary scale multiplier")
        if not math.isfinite(config["coef_a"]) or config["coef_a"] <= 0 or config["coef_b"] != 0:
            raise ValueError("regional KD requires a positive auxiliary coefficient and zero relative coefficient")
    for key in TARGET_FILES:
        required = method in REPLAY_RANK or (method in AUXILIARY_METHODS
                                             and key in ("region_targets_path", "gradient_scale_path"))
        if (key in config) != required:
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
        teacher_dir = Path(config["formal_head_path"]).parent
        with np.load(config["formal_head_path"], allow_pickle=False) as head:
            self.t_glob = _teacher_logits(config["teacher_global_cache"], config["dataset"],
                                          self.image_ids, labels, head["W"], head["b"], (len(self),))
        manifest_hash = file_sha256(config["manifest_path"])
        report_hash = file_sha256(teacher_dir / "teacher_report.json")

        def check_table(table, kind):
            meta = json.loads(str(table["metadata"]))
            if (table["image_ids"].tolist() != self.image_ids or table["labels"].tolist() != labels
                    or meta["kind"] != kind or (kind != "edges" and meta["T"] != 4)
                    or meta["manifest_sha256"] != manifest_hash or meta["teacher_report_sha256"] != report_hash):
                raise ValueError("teacher target rows or provenance differ from the training inputs")

        self.extra_targets = {}
        if self.method in RANK_METHODS or self.method in REPLAY_RANK:
            path = config["edge_targets_path"] if self.method in REPLAY_RANK else config["region_targets_path"]
            with np.load(path, allow_pickle=False) as table:
                check_table(table, "edges")
                c, edges, valid = (table[key] for key in ("confusers", "edge_targets", "valid_edges"))
                if (c.shape != (len(self),) or c.dtype.kind not in "iu" or (c == labels).any()
                        or (c < 0).any() or (c >= self.num_classes).any()
                        or edges.shape != (len(self), 12) or not np.isin(edges, (0, 0.5, 1)).all()
                        or valid.shape != edges.shape or valid.dtype != np.bool_):
                    raise ValueError("invalid confusers, edge targets or edge validity")
                self.edge_sizes = table["oriented_sizes_wh"]
                if (self.edge_sizes.shape != (len(self), 2) or self.edge_sizes.dtype.kind not in "iu"
                        or (self.edge_sizes <= 0).any()):
                    raise ValueError("invalid oriented sizes in the edge table")
                self.extra_targets.update(confusers=torch.from_numpy(c.astype(np.int64, copy=False)),
                                          edge_targets=torch.from_numpy(edges.astype(np.float32, copy=False)),
                                          valid_edges=torch.from_numpy(valid))
        if self.method not in RANK_METHODS:
            with np.load(config["region_targets_path"], allow_pickle=False) as table:
                check_table(table, "patch" if self.method == "patch_region" else "crop")
                self.target_key = "ensemble_targets" if self.method == "whole_ensemble" else "region_targets"
                shape = (len(self), self.num_classes) if self.method == "whole_ensemble" else (
                    len(self), N_LOCAL, self.num_classes)
                self.targets = _check_probs(table[self.target_key], shape)
                if self.method == "region_dkd" and "tau" in table:
                    tau = torch.from_numpy(table["tau"])
                    if tau.shape != (len(self),) or not (torch.isfinite(tau) & (tau > 0)).all():
                        raise ValueError("invalid regional temperatures in crop targets")
                    self.extra_targets["region_tau"] = tau
        if self.method in COMPARISON_METHODS:
            report = json.loads((teacher_dir / "teacher_report.json").read_bytes())
            path = _checked_file(teacher_dir, "formal_view_logits.npz", report)
            raw = _view_target_logits(path, self.image_ids, self.num_classes)
            self.extra_targets.update(teacher_overview_logits=raw[:, 0], teacher_region_logits=raw[:, 1:])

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
            if self.method in RANK_METHODS or self.method in REPLAY_RANK:
                if image.size != tuple(self.edge_sizes[index]):
                    raise ValueError("oriented image size differs from the teacher edge geometry")
            if self.method in REPLAY_METHODS or self.method in REPLAY_RANK:
                sample["crop_views"] = views.normalize(torch.stack([
                    views.direct_view(pixels, box, size) for box in boxes[1:]
                ]))
            if self.method not in REPLAY_METHODS and self.method != "whole_ensemble":
                sample["region_boxes"] = torch.tensor(boxes[1:]) / torch.tensor(list(image.size) * 2)
        sample["t_glob"] = self.t_glob[index]
        if self.method not in RANK_METHODS:
            sample[self.target_key] = self.targets[index]
        sample.update({key: values[index] for key, values in self.extra_targets.items()})
        return sample


def auxiliary_loss(model, batch, method):
    if method not in SINGLE_METHODS:
        return single_region.auxiliary_loss(model, batch, method)
    out, features = model.forward_with_features(batch["views"])
    if method in RANK_METHODS:
        return out, ranking_loss(method, model.overview_head, features, out["s_over"], batch)
    logits = model.overview_head(single_region.pool_regions(features, batch["region_boxes"]))
    return out, comparison_loss(method, logits, batch)


def training_objective(config):
    method = config["method"]
    if method in AUGMENTATIONS:
        def augmented(model, batch, epoch):
            loss = mixed_loss(model, batch, method, config["seed"], epoch)
            return loss, {"H": loss.detach().item()}
        return augmented

    params = config["method_params"]
    inputs = _scale_inputs(config)

    def check_scale(scale_path, expected, target_path, coefficient, multiplier):
        report = json.loads(Path(scale_path).read_bytes())
        if (report["method"] != expected or report["kd_weight"] != params["kd_weight"]
                or report["target_sha256"] != file_sha256(target_path) or report["scale_inputs"] != inputs
                or ((method in SINGLE_METHODS or method in REPLAY_RANK) and report["seed"] != 17)
                or coefficient != report["ratio"] * multiplier):
            raise ValueError(f"requested auxiliary coefficient differs from its calibration for {expected}")
        return report

    source = "crop_replay" if method in REPLAY_RANK else MATCHED_METHOD.get(method, method)
    primary = check_scale(config["gradient_scale_path"], source, config["region_targets_path"],
                          config["coef_a"], params["scale_multiplier"])
    if method in REPLAY_RANK:
        ranking = check_scale(config["rank_gradient_scale_path"], REPLAY_RANK[method], config["edge_targets_path"],
                              config["coef_b"], params["rank_scale_multiplier"])
        if (params["scale_multiplier"] != 0.25
                or any(primary[key] != ranking[key] for key in ("image_ids", "initial_state_sha256"))):
            raise ValueError("replay and ranking require paired calibrations and the selected replay scale")
    return _regional_objective(method, params["kd_weight"], config["coef_a"], config["coef_b"])


def _regional_objective(method, kd_weight, coef_a, coef_b):
    base = build_objective("A", {"kd_weight": kd_weight}, 0, 0)

    def regional(model, batch, epoch):
        out, aux = auxiliary_loss(model, batch, REPLAY_RANK.get(method, method))
        glob, components = base(out, batch, epoch)
        if method in REPLAY_RANK:
            _, replay = single_region.replay_loss(model, batch, overview=out)
            return glob + coef_a * replay + coef_b * aux, {
                **components, "G": glob.item(), "replay": replay.item(), "ranking": aux.item()}
        if method in SINGLE_METHODS:
            key = "ranking" if method in RANK_METHODS else method
            return glob + coef_a * aux, {**components, "G": glob.item(), key: aux.item()}
        return glob + coef_a * aux, {**components, "local": aux.detach().item()}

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
    if method in REPLAY_RANK:
        raise ValueError("replay combinations reuse the replay and standalone ranking calibrations")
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
