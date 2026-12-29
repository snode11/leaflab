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

from . import perms, single_diag, single_region, single_step3 as step3, single_v4 as v4, students, teacher, views
from .data.dataset import (_ImageRows, _global_teacher_logits, _read_manifest, _view_target_logits,
                           epoch_order, file_sha256, global_teacher_source, make_loader)
from .evaluate import write_json
from .losses import N_LOCAL
from .objectives import build_objective
from .single_augmentation import augmented_overview, mixed_loss
from .single_comparisons import COMPARISON_METHODS, comparison_loss
from .single_ranking import EDGE_METHODS, RANK_METHODS, REPLAY_RANK, ranking_loss
from .baselines import ferkd_plan, ferkd_scores, ferkd_stats
from .single_region import MATCHED_METHOD, REPLAY_METHODS
from . import single_flip, single_targets
from .single_targets import _checked_file

AUGMENTATIONS = frozenset(("mixup", "cutmix"))
SINGLE_METHODS = frozenset(EDGE_METHODS) | COMPARISON_METHODS
AUXILIARY_METHODS = single_region.AUXILIARY_METHODS | SINGLE_METHODS
METHODS = AUGMENTATIONS.union(AUXILIARY_METHODS, REPLAY_RANK, step3.STEP3_METHODS, v4.METHODS)
TARGET_FILES = ("region_targets_path", "gradient_scale_path", "edge_targets_path", "rank_gradient_scale_path",
                "gate_targets_path", "control_targets_path")


def _check_target_keys(config, required):
    for key in TARGET_FILES:
        if (key in config) != (key in required):
            raise ValueError(f"{key} is required only for single-image regional distillation")
        if key in config and (not isinstance(config[key], str) or not config[key] or "\x00" in config[key]):
            raise ValueError(f"invalid {key}")


def _numeric_params(params):
    if not isinstance(params, dict) or any(type(v) not in (int, float) for v in params.values()):
        raise ValueError("regional KD weights and scale multipliers must be numbers")


def _validate_step3(config):
    method, params = config["method"], config["method_params"]
    ferkd = method == step3.FERKD_REPLAY
    if not isinstance(params, dict) or set(params) != {"kd_weight", "scale_multiplier", *(("score_type",) if ferkd else ())}:
        raise ValueError(f"{method} requires kd_weight and scale_multiplier" + (" and score_type" if ferkd else ""))
    if ferkd and params["score_type"] not in step3.FERKD_SCORE_TYPES:
        raise ValueError("FerKD replay score_type must be max or true")
    _numeric_params({k: v for k, v in params.items() if k != "score_type"})
    if params["kd_weight"] not in (0.25, 0.5) or params["scale_multiplier"] not in (0.25, 1.0):
        raise ValueError("unsupported KD weight or auxiliary scale multiplier")
    if (type(config["coef_a"]) not in (int, float) or not math.isfinite(config["coef_a"]) or config["coef_a"] <= 0
            or config["coef_b"] != 0):
        raise ValueError("regional KD requires a positive auxiliary coefficient and zero relative coefficient")
    gated = ("gate_targets_path",) if method in step3.GATED else ()
    _check_target_keys(config, ("region_targets_path", "gradient_scale_path", *gated))


def _main_config(config):
    """The main-method configuration a mechanism control inherits its terms and coefficients from."""
    params = config["method_params"]
    main = {k: v for k, v in config.items() if k != "control_targets_path"}
    main.update(method=params["main"], method_params={k: v for k, v in params.items() if k != "main"})
    return main


def _validate_control(config):
    method, params = config["method"], config["method_params"]
    if not isinstance(params, dict) or params.get("main") not in step3.CONTROL_MAINS:
        raise ValueError(f"{method} requires a main method from {step3.CONTROL_MAINS}")
    if method in v4.METHODS and (params["main"] != v4.REPLAY_RANK
                                or params.get("rank_scale_multiplier") != v4.MULTIPLIER):
        raise ValueError(f"{method} requires {v4.REPLAY_RANK} with both multipliers fixed at {v4.MULTIPLIER}")
    if method in step3.RANKING_CONTROLS and params["main"] not in RANK_METHODS + tuple(REPLAY_RANK):
        raise ValueError(f"{method} requires a ranking main method")
    validate_settings(_main_config(config))
    table = method in step3.TABLE_CONTROLS or method == v4.DONOR
    if ("control_targets_path" in config) != table:
        raise ValueError("control_targets_path is required only for confuser and donor controls")
    if table and (not isinstance(config["control_targets_path"], str) or not config["control_targets_path"]
                     or "\x00" in config["control_targets_path"]):
        raise ValueError("invalid control_targets_path")


def validate_settings(config):
    method, params = config["method"], config["method_params"]
    if "swint_class_mean_arm" in config:
        from .swint_class_mean.controls import validate
        validate(config)
    if "replay_class_mean_arm" in config:
        from .replay_class_mean.controls import validate
        validate(config)
    options = {"global_target", "replay_target", "replay_source", "deploy_crop_size"}
    if isinstance(params, dict) and options.intersection(params):
        if config.get("audit_arm") in ("Sc", "Mc"):
            from .target_audit.controls import validate
            validate(config)
        elif config.get("cars_calibrated_arm") == "Mc":
            from .cars_calibrated.controls import validate
            validate(config)
        elif config.get("replay_class_mean_arm") in ("RepR", "RepM"):
            from .replay_class_mean.controls import validate
            validate(config)
        elif config.get("swint_class_mean_arm") != "Mc":
            single_diag.validate_options(method, params)
        params = {k: v for k, v in params.items() if k not in options}
    if method in step3.INHERITED_METHODS:
        return _validate_control(config)
    if method in step3.MAIN_METHODS:
        return _validate_step3(config)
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
        required = (
            (method in REPLAY_RANK and key in TARGET_FILES[:4])
            or (method in AUXILIARY_METHODS and key in ("region_targets_path", "gradient_scale_path"))
            or ((method in (single_region.REGION_UNIFORM_DONOR, *single_region.CLASS_MEAN_KINDS)
                 or config.get("replay_class_mean_arm") == "RepM")
                and key == "control_targets_path")
        )
        if (key in config) != required:
            raise ValueError(f"{key} is required only for single-image regional distillation")
        if key in config and (not isinstance(config[key], str) or not config[key] or "\x00" in config[key]):
            raise ValueError(f"invalid {key}")


def _check_probs(array, shape):
    if (array.shape != shape or array.dtype.kind != "f" or not np.isfinite(array).all()
            or np.any(array < 0) or not np.allclose(array.sum(-1), 1, rtol=1e-5, atol=1e-6)):
        raise ValueError(f"expected finite categorical targets of shape {shape}")
    return torch.from_numpy(array.astype(np.float32, copy=False))


def checked_crop_donor(table, meta, reference, ids, labels, folds, shape):
    """Validate the donor identities and nine distributions against the receiver-indexed crop table."""
    if meta.get("label_source") != single_targets.DONOR_LABEL_SOURCE:
        raise ValueError("donor crop table label_source differs from cross_image_donor")
    donors = single_targets.select_donors(ids, labels, folds)
    indices = table["donor_rows"]
    if (indices.dtype.kind not in "iu" or not np.array_equal(indices, donors)
            or table["donor_ids"].tolist() != [ids[i] for i in donors]):
        raise ValueError("donor crop table donors differ from the same-class cross-fold selection")
    targets = _check_probs(table["region_targets"], shape)
    if not torch.allclose(targets, reference[torch.from_numpy(donors)], rtol=1e-6, atol=1e-6):
        raise ValueError("donor crop targets differ from the reference crop targets at donor rows")
    return targets


def checked_crop_class_mean(table, meta, reference, labels, folds, shape, *,
                            kind="crop_class_mean", dataset=None, seed=None):
    """Verify each control distribution and donor count against the receiver's reference crop table."""
    if meta.get("label_source") != single_targets.CLASS_MEAN_LABEL_SOURCE:
        raise ValueError("class-mean crop table has an incorrect label_source")
    if not {"donor_counts", "region_targets"} <= set(table.files):
        raise ValueError("class-mean crop table requires donor_counts and region_targets")
    expected, counts = single_targets.compute_crop_class_mean(reference, labels, folds)
    if kind != "crop_class_mean":
        expected_seed = seed if kind == "crop_class_mean_perm" else None
        if (meta.get("kind") != kind or meta.get("dataset") != dataset
                or meta.get("salt") != single_targets.CLASS_MEAN_SALT
                or "seed" not in meta or type(meta["seed"]) is not type(expected_seed)
                or meta["seed"] != expected_seed):
            raise ValueError("class-mean control kind, dataset, salt or seed mismatch")
        expected = single_targets.transform_class_mean(expected, labels, kind, dataset, expected_seed)
    donors = table["donor_counts"]
    if (donors.dtype.kind not in "iu" or not np.array_equal(donors, counts)
            or meta.get("min_donor_count") != counts.min() or meta.get("n_train") != len(counts)):
        raise ValueError("class-mean donor counts differ from the cross-fold training counts")
    targets = _check_probs(table["region_targets"], shape)
    if not torch.allclose(targets, torch.from_numpy(expected), rtol=1e-5, atol=1e-6):
        raise ValueError("class-mean targets differ from the cross-fold means of the reference crop targets")
    return targets


def _ferkd_replay_plan(local_logits, labels, score_type, report):
    """Fixed FerKD bands of the nine crops from formal-head logits at the formal raw temperature."""
    score_T = report.get("formal_raw_temperature")
    if type(score_T) not in (int, float) or not math.isfinite(score_T) or score_T <= 0:
        raise ValueError("teacher report lacks a positive formal_raw_temperature for FerKD scoring")
    scores = ferkd_scores(local_logits.double(), torch.as_tensor(labels), score_type, score_T)
    return ferkd_plan(scores, *step3.FERKD_BANDS, apply_to="all")


def _gate_table(path, check_table, rows):
    with np.load(path, allow_pickle=False) as table:
        check_table(table, "gate")
        gates = table["gate_weights"]
        mean = json.loads(str(table["metadata"]))["lambda_mean"]
    if (gates.shape != (rows, N_LOCAL) or gates.dtype.kind != "f" or not np.isfinite(gates).all()
            or (gates < 0).any() or (gates > 1).any() or mean != float(gates.astype(np.float64).mean())):
        raise ValueError("invalid entropy gate weights or training-set mean")
    return torch.from_numpy(gates.astype(np.float32, copy=False)), mean


class SingleImageTrainingData(_ImageRows):
    def __init__(self, config):
        manifest = _read_manifest(config)
        if manifest.get("scope") != "development" or manifest.get("test_sealed") is not True:
            raise ValueError("single-image development requires a sealed development manifest")
        rows = [(i, row) for i, row in enumerate(manifest["records"]) if row["split"] == "train"]
        super().__init__(manifest, config["image_root"], rows, input_resolution=config["input_resolution"])
        method = config["method"]
        # A mechanism control loads its main method's inputs and then replaces one of them.
        self.control = method if method in step3.INHERITED_METHODS else None
        self.method = config["method_params"]["main"] if self.control else method
        self.seed = config["seed"]
        self.epoch = 1
        self.replay_source = config["method_params"].get("replay_source", "native")
        self.deploy_crop_size = config["method_params"].get("deploy_crop_size")
        if self.method in AUGMENTATIONS:
            return
        labels = [row["label"] for _, row in rows]
        teacher_dir = Path(config["formal_head_path"]).parent
        with np.load(config["formal_head_path"], allow_pickle=False) as head:
            self.t_glob = _global_teacher_logits(config, config["dataset"],
                                                 self.image_ids, labels, head["W"], head["b"])
        global_target = config.get("method_params", {}).get("global_target", "formal_raw")
        if global_target != "formal_raw" and (self.method == "region_uniform" or config.get("audit_arm") in ("Sc", "Mc")
                                              or config.get("swint_class_mean_arm") == "Mc"
                                              or config.get("cars_calibrated_arm") == "Mc"
                                              or config.get("replay_class_mean_arm") in ("RepR", "RepM")):
            self.t_glob = single_diag.calibrated_global(config, self, global_target)
        manifest_hash = file_sha256(config["manifest_path"])
        report_hash = file_sha256(teacher_dir / "teacher_report.json")

        def check_table(table, kind):
            meta = json.loads(str(table["metadata"]))
            if (table["image_ids"].tolist() != self.image_ids or table["labels"].tolist() != labels
                    or meta["kind"] != kind
                    or (kind in ("crop", "crop_donor", "patch", *single_region.CLASS_MEAN_KINDS.values())
                        and meta["T"] != 4)
                    or meta["manifest_sha256"] != manifest_hash or meta["teacher_report_sha256"] != report_hash):
                raise ValueError("teacher target rows or provenance differ from the training inputs")
            return meta

        def load_edges(path, source=None, label_source=None):
            with np.load(path, allow_pickle=False) as table:
                check_table(table, "edges")
                meta = json.loads(str(table["metadata"]))
                if meta.get("confuser_source") != source:
                    raise ValueError("edge table confuser source differs from the method")
                if meta.get("label_source") != label_source:
                    raise ValueError("edge table label source differs from the method")
                c, edges, valid = (table[key] for key in ("confusers", "edge_targets", "valid_edges"))
                if (c.shape != (len(self),) or c.dtype.kind not in "iu" or (c == labels).any()
                        or (c < 0).any() or (c >= self.num_classes).any()
                        or edges.shape != (len(self), 12) or not np.isin(edges, (0, 0.5, 1)).all()
                        or valid.shape != edges.shape or valid.dtype != np.bool_):
                    raise ValueError("invalid confusers, edge targets or edge validity")
                sizes = table["oriented_sizes_wh"]
                if sizes.shape != (len(self), 2) or sizes.dtype.kind not in "iu" or (sizes <= 0).any():
                    raise ValueError("invalid oriented sizes in the edge table")
                arrays = {"confusers": torch.from_numpy(c.astype(np.int64, copy=False)),
                          "edge_targets": torch.from_numpy(edges.astype(np.float32, copy=False)),
                          "valid_edges": torch.from_numpy(valid)}
                if label_source == single_targets.DONOR_LABEL_SOURCE:
                    arrays["donor_ids"] = table["donor_ids"].tolist()
                return arrays, sizes

        self.extra_targets = {}
        self.target_key = None
        self.view_sizes = None
        if self.method in EDGE_METHODS or self.method in REPLAY_RANK:
            path = config["edge_targets_path"] if self.method in REPLAY_RANK else config["region_targets_path"]
            edge_arrays, self.edge_sizes = load_edges(path)
            self.extra_targets.update(edge_arrays)
        if self.method not in EDGE_METHODS and self.method not in (step3.ROI_ALIGN, step3.EXPLAIN_KD):
            with np.load(config["region_targets_path"], allow_pickle=False) as table:
                check_table(table, "patch" if self.method == "patch_region" else "crop")
                self.target_key = "ensemble_targets" if self.method == "whole_ensemble" else "region_targets"
                shape = (len(self), self.num_classes) if self.method == "whole_ensemble" else (
                    len(self), N_LOCAL, self.num_classes)
                replay_target = config.get("method_params", {}).get("replay_target", "region")
                if self.method == "crop_replay" and replay_target == "overview":
                    self.targets = single_diag.overview_targets(config, self)
                elif self.method == "crop_replay" and replay_target == "hard":
                    self.target_key = None
                else:
                    self.targets = _check_probs(table[self.target_key], shape)
                if self.method == single_region.REGION_UNIFORM_VFIXED:
                    # Permute in original image coordinates before any synchronized horizontal flip so
                    # each (box j, permuted target) pair moves together when mirrored.
                    mapping = perms.cycle_table(self.image_ids, perms.SALT_VFIXED)
                    index = torch.as_tensor(mapping, dtype=torch.long).unsqueeze(-1).expand_as(self.targets)
                    self.targets = self.targets.gather(1, index)
                elif self.method == single_region.REGION_UNIFORM_DONOR:
                    self._load_crop_donor(config["control_targets_path"], check_table, labels,
                                          [row["fold"] for _, row in rows], shape)
                elif (self.method in single_region.CLASS_MEAN_KINDS
                      or (self.method == "crop_replay" and replay_target == "class_mean"
                          and config.get("replay_class_mean_arm") == "RepM")):
                    self._load_crop_class_mean(config, check_table, labels, [row["fold"] for _, row in rows], shape)
                if (self.method == "region_dkd" and "tau" in table) or self.method == step3.REGION_RLD:
                    tau = torch.from_numpy(table["tau"])
                    if tau.shape != (len(self),) or not (torch.isfinite(tau) & (tau > 0)).all():
                        raise ValueError("invalid regional temperatures in crop targets")
                    self.extra_targets["region_tau"] = tau
        if (self.method in COMPARISON_METHODS or self.method in (step3.REGION_RLD, step3.FERKD_REPLAY)
                or self.control == v4.RET_CONTROL or self.control in v4.METHODS):
            report = json.loads((teacher_dir / "teacher_report.json").read_bytes())
            path = _checked_file(teacher_dir, "formal_view_logits.npz", report)
            raw = _view_target_logits(path, self.image_ids, self.num_classes)
            if self.control == v4.DONOR:
                with np.load(config["control_targets_path"], allow_pickle=False) as table:
                    check_table(table, "ret_donor")
                    donors = table["donor_rows"]
                expected = single_targets.select_donors(self.image_ids, labels, [row["fold"] for _, row in rows])
                if donors.dtype.kind not in "iu" or not np.array_equal(donors, expected):
                    raise ValueError("RET donor rows differ from the same-class cross-fold selection")
                raw = raw[torch.from_numpy(donors.astype(np.int64, copy=False))]
            if self.method == step3.FERKD_REPLAY:
                self.extra_targets["ferkd_plan"] = _ferkd_replay_plan(
                    raw[:, 1:], labels, config["method_params"]["score_type"], report)
            else:
                self.extra_targets.update(teacher_overview_logits=raw[:, 0], teacher_region_logits=raw[:, 1:])
        if "local_audit_arm" in config:
            from .local_audit.controls import substitute
            self.targets = substitute(config, self.image_ids, labels, [row["fold"] for _, row in rows], self.targets)
        if "audit_arm" in config:
            from .target_audit.controls import substitute
            self.targets = substitute(config["audit_arm"], self.seed, self.image_ids, labels,
                                      [row["fold"] for _, row in rows], self.targets)
            if self.method == "region_sdd":
                from .target_audit.controls import sdd_targets
                self.targets, overview = sdd_targets(config["audit_arm"], self.t_glob,
                                                     self.extra_targets["teacher_overview_logits"], self.targets)
                # The gate only consumes argmax. Mirror the assigned probabilities with the crop sites.
                self.extra_targets.update(teacher_overview_logits=overview, teacher_region_logits=self.targets)
        if self.method == step3.ROI_ALIGN:
            self.view_sizes = self._teacher_crop_cls(config, labels, manifest_hash)
        elif self.method == step3.EXPLAIN_KD:
            with np.load(config["region_targets_path"], allow_pickle=False) as table:
                check_table(table, "gradcam")
                classes, cams = table["classes"], table["cams"]
            if (classes.shape != (len(self),) or classes.dtype.kind not in "iu" or (classes < 0).any()
                    or (classes >= self.num_classes).any() or cams.ndim != 3 or len(cams) != len(self)
                    or cams.dtype.kind != "f" or not np.isfinite(cams).all() or (cams < 0).any()):
                raise ValueError("invalid explained classes or teacher GradCAM maps")
            self.extra_targets.update(explain_class=torch.from_numpy(classes.astype(np.int64, copy=False)),
                                      teacher_cam=torch.from_numpy(cams.astype(np.float32, copy=False)))
        elif self.method in step3.GATED:
            gates, self.gate_mean = _gate_table(config["gate_targets_path"], check_table, len(self))
            if self.method == step3.ENTROPY_GATE:
                self.extra_targets["gate_weights"] = gates
        if self.control in step3.CONFUSER_CONTROLS:
            edge_arrays, sizes = load_edges(config["control_targets_path"], step3.CONFUSER_CONTROLS[self.control])
            if (not np.array_equal(sizes, self.edge_sizes)
                    or not torch.equal(edge_arrays["valid_edges"], self.extra_targets["valid_edges"])):
                raise ValueError("control edge geometry differs from the main method's edge table")
            self.extra_targets.update(confusers=edge_arrays["confusers"], edge_targets=edge_arrays["edge_targets"])
        elif self.control == step3.DONOR_CONTROL:
            self._load_donor(load_edges(config["control_targets_path"], label_source=single_targets.DONOR_LABEL_SOURCE),
                             labels, [row["fold"] for _, row in rows])
        elif self.control == step3.RANK_VFIXED:
            targets, mask = step3.rank_vfixed(self.extra_targets["edge_targets"], self.extra_targets["valid_edges"],
                                              self.image_ids)
            self.extra_targets.update(edge_targets=targets, edge_mask=mask)

    def _load_crop_donor(self, path, check_table, labels, folds, shape):
        """Replace region_targets with validated same-class, cross-fold donor distributions."""
        with np.load(path, allow_pickle=False) as table:
            meta = check_table(table, "crop_donor")
            self.targets = checked_crop_donor(table, meta, self.targets, self.image_ids, labels, folds, shape)

    def _load_crop_class_mean(self, config, check_table, labels, folds, shape):
        kind = single_region.CLASS_MEAN_KINDS.get(self.method, "crop_class_mean")
        with np.load(config["control_targets_path"], allow_pickle=False) as table:
            meta = check_table(table, kind)
            self.targets = checked_crop_class_mean(
                table, meta, self.targets.numpy(), labels, folds, shape,
                kind=kind, dataset=config["dataset"], seed=config["seed"])

    def _load_donor(self, table, labels, folds):
        """Donor labels with the main table's confusers; edges invalid in the receiver or the donor are masked."""
        edge_arrays, sizes = table
        donors = single_targets.select_donors(self.image_ids, labels, folds)
        valid = self.extra_targets["valid_edges"]
        if (not np.array_equal(sizes, self.edge_sizes)
                or edge_arrays["donor_ids"] != [self.image_ids[i] for i in donors]
                or not torch.equal(edge_arrays["valid_edges"], valid & valid[torch.from_numpy(donors)])):
            raise ValueError("control edge geometry or donors differ from the main method's edge table")
        if not torch.equal(edge_arrays["confusers"], self.extra_targets["confusers"]):
            raise ValueError("donor table confusers differ from the main method's edge table")
        self.extra_targets.update(edge_targets=edge_arrays["edge_targets"], edge_mask=edge_arrays["valid_edges"])

    def _teacher_crop_cls(self, config, labels, manifest_hash):
        if file_sha256(config["region_targets_path"]) != file_sha256(config["teacher_view_cache"]):
            raise ValueError("ROI alignment targets must be the aligned teacher view cache")
        arrays, meta = teacher.load_cache(config["teacher_view_cache"], expected_image_ids=self.image_ids)
        if (meta["split"] != "train" or meta["dataset"] != config["dataset"] or meta["labels"] != labels
                or meta["split_manifest_sha256"] != manifest_hash):
            raise ValueError("teacher view cache split, dataset, labels or manifest differ from the training inputs")
        features, sizes = arrays["features"], np.asarray(meta["oriented_sizes"])
        if (features.ndim != 3 or features.shape[:2] != (len(self), 1 + N_LOCAL) or features.dtype.kind != "f"
                or not np.isfinite(features).all() or sizes.shape != (len(self), 2)
                or not np.array_equal(np.asarray(meta["view_boxes"]), [views.grid_boxes(*wh) for wh in sizes])):
            raise ValueError("invalid teacher crop CLS features or crop geometry")
        self.extra_targets["teacher_crop_cls"] = torch.from_numpy(features[:, 1:].astype(np.float32))
        return sizes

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
            overview = views.direct_view(pixels, boxes[0], size)
            sample["views"] = views.normalize(overview).unsqueeze(0)
            if self.method in EDGE_METHODS or self.method in REPLAY_RANK:
                if image.size != tuple(self.edge_sizes[index]):
                    raise ValueError("oriented image size differs from the teacher edge geometry")
            if self.view_sizes is not None and image.size != tuple(self.view_sizes[index]):
                raise ValueError("oriented image size differs from the teacher crop geometry")
            if self.replay_source == "deploy_grid":
                sample["crop_views"] = single_diag.deploy_grid(overview, boxes[1:], *image.size,
                                                             crop_size=self.deploy_crop_size)
            elif self.method in REPLAY_METHODS or self.method in REPLAY_RANK or self.method == step3.FERKD_REPLAY:
                sample["crop_views"] = views.normalize(torch.stack([
                    views.direct_view(pixels, box, size) for box in boxes[1:]
                ]))
            if self.method not in REPLAY_METHODS and self.method not in (
                    "whole_ensemble", step3.FERKD_REPLAY, step3.EXPLAIN_KD):
                sample["region_boxes"] = torch.tensor(boxes[1:]) / torch.tensor(list(image.size) * 2)
        sample["t_glob"] = self.t_glob[index]
        if self.target_key is not None:
            sample[self.target_key] = self.targets[index]
        sample.update({key: values[index] for key, values in self.extra_targets.items()})
        return sample


def uses_replay_loss(config):
    method = config["method"]
    if method in step3.INHERITED_METHODS:
        method = config["method_params"].get("main")
    return method in REPLAY_METHODS or method in REPLAY_RANK


def auxiliary_loss(model, batch, method, state=None, *, hard_replay=False, crop_bn_mode="frozen"):
    """state carries the training-only ROI projection; other methods have no training-only modules."""
    if hard_replay:
        return single_region.replay_loss(model, batch, hard=True, crop_bn_mode=crop_bn_mode)
    if method in step3.MAIN_METHODS:
        return step3.auxiliary_loss(model, batch, method, state)
    if method not in SINGLE_METHODS:
        return single_region.auxiliary_loss(model, batch, method, crop_bn_mode=crop_bn_mode)
    out, features = model.forward_with_features(batch["views"])
    if method in EDGE_METHODS:
        return out, ranking_loss(method, model.overview_head, features, out["s_over"], batch)
    logits = model.overview_head(single_region.pool_regions(features, batch["region_boxes"]))
    return out, comparison_loss(method, logits, batch)


def training_objective(config):
    method = config["method"]
    crop_bn_mode = config.get("crop_bn_mode", "frozen")
    if method in AUGMENTATIONS:
        def augmented(model, batch, epoch):
            loss = mixed_loss(model, batch, method, config["seed"], epoch)
            return loss, {"H": loss.detach().item()}
        return augmented

    if method in step3.INHERITED_METHODS:
        main = _main_config(config)
        check_calibrations(config)
        return _control_objective(method, main["method"], main["method_params"]["kd_weight"],
                                  config["coef_a"], config["coef_b"], crop_bn_mode=crop_bn_mode)
    check_calibrations(config)
    params = config["method_params"]
    if method in step3.MAIN_METHODS:
        state = None
        if method == step3.ROI_ALIGN:
            state = step3.RoiProjection(config["seed"], config["lr_head"], config["weight_decay"])
        return _step3_objective(method, params["kd_weight"], config["coef_a"], state)
    return _regional_objective(method, params["kd_weight"], config["coef_a"], config["coef_b"],
                               hard_replay=params.get("replay_target") == "hard", crop_bn_mode=crop_bn_mode)


def gate_mean(path):
    """Training-set mean of the stored entropy gates, checked against the table's own record."""
    with np.load(path, allow_pickle=False) as table:
        mean = json.loads(str(table["metadata"]))["lambda_mean"]
        if mean != float(table["gate_weights"].astype(np.float64).mean()):
            raise ValueError("entropy gate table mean differs from its weights")
    return mean


def check_calibrations(config):
    """Raise unless every auxiliary coefficient equals its calibrated ratio times the configured factors.

    The budget-matched uniform term multiplies (ratio * scale_multiplier) by the training-set mean gate.
    A mechanism control is checked as its main method, except that a readout control's ranking
    coefficient uses the calibration of its own readout: the replay combination's coef_b, or the
    single ranking method's coef_a.
    """
    readout = step3.READOUT_CONTROLS.get(config["method"])
    if config["method"] in step3.INHERITED_METHODS:
        config = _main_config(config)
    method = config["method"]
    params = config["method_params"]
    inputs = _scale_inputs(config)

    def check_scale(scale_path, expected, target_path, coefficient, multiplier, factor=None):
        report = json.loads(Path(scale_path).read_bytes())
        allowed = report["ratio"] * multiplier
        if factor is not None:
            allowed *= factor
        if (report["method"] != expected or report["kd_weight"] != params["kd_weight"]
                or (expected == step3.FERKD_REPLAY and report.get("score_type") != params["score_type"])
                or report["target_sha256"] != file_sha256(target_path) or report["scale_inputs"] != inputs
                or ((method in SINGLE_METHODS or method in REPLAY_RANK or method in step3.MAIN_METHODS)
                    and report["seed"] != 17)
                or coefficient != allowed):
            raise ValueError(f"requested auxiliary coefficient differs from its calibration for {expected}")
        return report

    if method in REPLAY_RANK:
        source = "crop_replay"
    else:
        source = readout or step3.SCALE_SOURCE.get(method, MATCHED_METHOD.get(method, method))
    factor = gate_mean(config["gate_targets_path"]) if method == step3.BUDGET_UNIFORM else None
    target_path = config["region_targets_path"]
    if "audit_arm" in config:
        from .target_audit.controls import calibration_target
        target_path = calibration_target(config)
    if "local_audit_arm" in config:
        from .local_audit.controls import calibration_factor
        factor = calibration_factor(config)
    if "replay_class_mean_arm" in config:
        from .replay_class_mean.controls import validate
        validate(config)
    primary = check_scale(config["gradient_scale_path"], source, target_path,
                          config["coef_a"], params["scale_multiplier"], factor)
    if source == "crop_replay":
        variant = ("crop_replay" if config.get("replay_class_mean_arm") == "RepM"
                   else single_diag.replay_variant(params))
        if (single_diag.replay_variant(primary) != variant
                or primary.get("deploy_crop_size", config["input_resolution"])
                != params.get("deploy_crop_size", config["input_resolution"])):
            raise ValueError("replay target or source differs from its calibration")
        if variant != "crop_replay":
            single_diag.validate_options(method, params)
            if (primary["seed"] != 17 or len(primary["image_ids"]) != 8
                    or any(len(batch) != config["batch_size"] for batch in primary["image_ids"])):
                raise ValueError("diagnostic replay requires eight full calibration batches at seed 17")
    if method in REPLAY_RANK:
        ranking = check_scale(config["rank_gradient_scale_path"], readout or REPLAY_RANK[method], config["edge_targets_path"],
                              config["coef_b"], params["rank_scale_multiplier"])
        if (params["scale_multiplier"] != 0.25
                or any(primary[key] != ranking[key] for key in ("image_ids", "initial_state_sha256"))):
            raise ValueError("replay and ranking require paired calibrations and the selected replay scale")


def _step3_objective(method, kd_weight, coef_a, state):
    base = build_objective("A", {"kd_weight": kd_weight}, 0, 0)

    def step3_objective(model, batch, epoch):
        out, aux = auxiliary_loss(model, batch, method, state)
        glob, components = base(out, batch, epoch)
        components = {**components, "G": glob.item(), method: aux.item()}
        if method == step3.FERKD_REPLAY:
            components.update({k: float(v) for k, v in ferkd_stats(batch["ferkd_plan"]).items()})
        return glob + coef_a * aux, components

    return step3_objective


def _control_objective(control, main, kd_weight, coef_a, coef_b, *, crop_bn_mode="frozen"):
    """Keep the main method's terms, coefficients and inputs, and replace its regional or ranking term."""
    if control in step3.LABEL_CONTROLS:
        # The confusers, edge targets and edge mask in the batch already come from the control.
        return _regional_objective(main, kd_weight, coef_a, coef_b, crop_bn_mode=crop_bn_mode)
    base = build_objective("A", {"kd_weight": kd_weight}, 0, 0)
    term = v4.RET_CONTROL if control in v4.METHODS else control

    def controlled(model, batch, epoch):
        out, features = model.forward_with_features(batch["views"])
        aux = step3.control_term(control, model.overview_head, features, out["s_over"], batch)
        glob, components = base(out, batch, epoch)
        components = {**components, "G": glob.item(), term: aux.item()}
        if main in REPLAY_RANK:
            _, replay = single_region.replay_loss(model, batch, overview=out, crop_bn_mode=crop_bn_mode)
            return glob + coef_a * replay + coef_b * aux, {**components, "replay": replay.item()}
        return glob + coef_a * aux, components

    return controlled


def _regional_objective(method, kd_weight, coef_a, coef_b, *, hard_replay=False, crop_bn_mode="frozen"):
    base = build_objective("A", {"kd_weight": kd_weight}, 0, 0)

    def regional(model, batch, epoch):
        out, aux = auxiliary_loss(model, batch, REPLAY_RANK.get(method, method), hard_replay=hard_replay,
                                  crop_bn_mode=crop_bn_mode)
        glob, components = base(out, batch, epoch)
        if method in REPLAY_RANK:
            _, replay = single_region.replay_loss(model, batch, overview=out, crop_bn_mode=crop_bn_mode)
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
    if config.get("recipe") == single_flip.MODERN:
        keys += ("recipe",)
    return {**{key: config[key] for key in keys}, **{key: file_sha256(config[key]) for key in files}}


def _norm(loss, parameters, retain_graph=False):
    gradients = torch.autograd.grad(loss, parameters, retain_graph=retain_graph)
    return float(torch.linalg.vector_norm(torch.stack([torch.linalg.vector_norm(g) for g in gradients])))


def calibrate(base_path, method, targets_path, out, device, workers, *, score_type=None,
              replay_target=None, replay_source=None, deploy_crop_size=None):
    from . import train
    if method in REPLAY_RANK:
        raise ValueError("replay combinations reuse the replay and standalone ranking calibrations")
    if method in step3.SCALE_SOURCE or method in step3.INHERITED_METHODS or method in MATCHED_METHOD:
        raise ValueError(f"{method} reuses the calibration of the term it modifies or inherits")
    if method == step3.FERKD_REPLAY:
        if score_type not in step3.FERKD_SCORE_TYPES:
            raise ValueError("FerKD replay calibration requires score_type max or true")
    elif score_type is not None:
        raise ValueError("score_type applies only to FerKD replay calibration")
    base_config = train.validate_config(base_path)
    if base_config["method"] != "A" or base_config["seed"] != 17:
        raise ValueError("calibration uses the development G configuration with shared seed 17")
    kd_weight = base_config["method_params"].get("kd_weight", 0.25)
    base = build_objective("A", {"kd_weight": kd_weight}, 0, 0)
    seed = base_config["seed"]
    train.apply_determinism(device)
    rule = {"score_type": score_type} if score_type is not None else {}
    rule.update({k: v for k, v in (("replay_target", replay_target), ("replay_source", replay_source),
                                    ("deploy_crop_size", deploy_crop_size))
                 if v is not None})
    single_diag.validate_options(method, rule)
    if base_config["method_params"].get("global_target", "formal_raw") != "formal_raw":
        raise ValueError("calibration requires the raw development G target")
    if global_teacher_source(base_config) != "center_crop":
        raise ValueError("calibration requires the center_crop global teacher source")
    modern = base_config.get("recipe") == single_flip.MODERN
    if modern and (method not in ("crop_replay", "region_uniform", "region_sdd")
                   or "online_rrc" in base_config["method_params"]):
        raise ValueError("modern_ft calibration requires the ordinary G base and a regional method")
    data_config = {**base_config, "method": method, "region_targets_path": str(targets_path),
                   "method_params": {**base_config["method_params"], **rule}}
    data = SingleImageTrainingData(data_config)
    if modern:
        data = single_flip.training_data(data_config, data)
    order = epoch_order(len(data), seed, 1)
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    model = students.build_student(data.num_classes, base_config["student_backbone"],
                                   base_config["pretrained_state_path"],
                                   **single_flip.student_options(base_config)).float()
    initial = train._state_sha256(model)
    model.to(device).train()
    parameters = [p for p in model.encoder.parameters() if p.requires_grad]
    loader = make_loader(data, base_config["batch_size"], order=order, drop_last=modern, num_workers=workers)
    glob_norms, aux_norms, image_ids = [], [], []
    state = step3.RoiProjection(seed) if method == step3.ROI_ALIGN else None
    for batch in islice(loader, 8):
        batch = {k: v.to(device) if isinstance(v, torch.Tensor) else v for k, v in batch.items()}
        result, aux = auxiliary_loss(model, batch, method, state, hard_replay=replay_target == "hard")
        glob, _ = base(result, batch, 1)
        glob_norms.append(_norm(glob, parameters, retain_graph=True))
        aux_norms.append(_norm(aux, parameters))
        image_ids.append(batch["image_ids"])
    if (len(image_ids) != 8 or any(len(ids) != base_config["batch_size"] for ids in image_ids)
            or any(not math.isfinite(x) or x <= 0 for x in glob_norms + aux_norms)):
        raise ValueError("expected eight full batches with positive finite backbone gradient norms")
    ratio = median(glob_norms) / median(aux_norms)
    write_json(out, {"method": method, **rule, "kd_weight": kd_weight, "seed": seed,
                     "initial_state_sha256": initial, "image_ids": image_ids, "global_norms": glob_norms,
                     "auxiliary_norms": aux_norms, "ratio": ratio, "scale_inputs": _scale_inputs(base_config),
                     "target_sha256": file_sha256(targets_path)})
    print(f"{method}: ratio={ratio}", flush=True)


def main():
    parser = argparse.ArgumentParser(description="Calibrate auxiliary losses on paired training minibatches.")
    parser.add_argument("--base", type=Path, required=True)
    parser.add_argument("--method", required=True, choices=sorted((set(AUXILIARY_METHODS) - MATCHED_METHOD.keys()) | step3.CALIBRATED))
    parser.add_argument("--score-type", choices=step3.FERKD_SCORE_TYPES, help="required for ferkd_replay")
    parser.add_argument("--replay-target", choices=("region", "overview", "hard"))
    parser.add_argument("--deploy-crop-size", type=int)
    parser.add_argument("--replay-source", choices=("native", "deploy_grid"))
    parser.add_argument("--targets", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--device", default="cuda:0")
    parser.add_argument("--num-workers", type=int, default=4)
    args = parser.parse_args()
    if args.out.exists():
        parser.error(f"output exists: {args.out}")
    calibrate(args.base, args.method, args.targets, args.out, args.device, args.num_workers, score_type=args.score_type,
              replay_target=args.replay_target, replay_source=args.replay_source, deploy_crop_size=args.deploy_crop_size)


if __name__ == "__main__":
    main()
