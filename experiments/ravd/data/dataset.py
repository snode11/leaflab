"""Manifest-ordered student views and fixed training targets."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
import torch
from torch.utils.data import DataLoader, Dataset, default_collate

from .. import teacher, views
from ..losses import N_LOCAL, N_VIEWS
from ..students import SINGLE_VIEW_BLOCKS
from . import stanford_cars


def _file_digest(stream, digest):
    """Streaming digest of a binary file for the teacher cache reader on Python 3.9."""
    result = hashlib.new(digest) if isinstance(digest, str) else digest()
    for chunk in iter(lambda: stream.read(1024 * 1024), b""):
        result.update(chunk)
    return result


if not hasattr(hashlib, "file_digest"):
    hashlib.file_digest = _file_digest


def file_sha256(path: str | Path) -> str:
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def require_development_manifest(manifest, image_root=None):
    if manifest.get("scope") != "development" or manifest.get("test_sealed") is not True:
        raise ValueError("expected a sealed development manifest")
    if {row["split"] for row in manifest["records"]} != {"train", "val"}:
        raise ValueError("expected only training and validation records")
    if manifest.get("dataset") == "cars":
        root = Path(image_root) if image_root is not None else None
        for row in manifest["records"]:
            stanford_cars.check_image_path(row["path"], "train", root)


def _read_manifest(config):
    manifest = json.loads(Path(config["manifest_path"]).read_text(encoding="utf-8"))
    if manifest["schema"] != "ravd_split_manifest_v1" or manifest["dataset"] != config["dataset"]:
        raise ValueError("manifest schema or dataset does not match the job")
    if config.get("development_only") or config["dataset"] == "cars":
        require_development_manifest(manifest, config.get("image_root"))
    return manifest


def student_input_resolution(config: dict) -> int | None:
    """Return the single-view side length or None for the fixed ten-view geometry."""
    backbone = config.get("student_backbone")
    if isinstance(backbone, str) and backbone in SINGLE_VIEW_BLOCKS:
        size = config.get("input_resolution")
        if type(size) is not int or size < 1:
            raise ValueError("input_resolution must be a positive integer for a single-view student")
        return size
    if "input_resolution" in config:
        raise ValueError("input_resolution is only valid for a single-view student")
    return None


class _ImageRows(Dataset):
    def __init__(self, manifest, image_root, rows, *, input_resolution=None):
        self.image_root = Path(image_root)
        self.input_resolution = input_resolution
        self.num_classes = len(manifest["class_names"])
        self.rows = list(rows)
        self.image_ids = [row["image_id"] for _, row in self.rows]
        if len(self.image_ids) != len(set(self.image_ids)):
            raise ValueError("manifest image_ids must be unique within a split")
        if not self.rows:
            raise ValueError("requested split has no images")
        for _, row in self.rows:
            if not 0 <= row["label"] < self.num_classes:
                raise ValueError("label outside the manifest class catalog")

    def __len__(self):
        return len(self.rows)

    def __getitem__(self, index):
        row_index, row = self.rows[index]
        with views.load_oriented_rgb(self.image_root / row["path"]) as image:
            if self.input_resolution is None:
                pixels = views.student_views(image)
            else:
                box = (0, 0, image.width, image.height)
                overview = views.direct_view(views.to_float_tensor(image), box, self.input_resolution)
                pixels = views.normalize(overview).unsqueeze(0)
        return {"views": pixels, "y": row["label"], "row_index": row_index,
                "image_id": row["image_id"]}


GLOBAL_TEACHER_SOURCES = ("center_crop", "full_frame")


def global_teacher_source(config: dict) -> str:
    source = config.get("global_teacher_source", "center_crop")
    if not isinstance(source, str) or source not in GLOBAL_TEACHER_SOURCES:
        raise ValueError(f"global_teacher_source must be one of {GLOBAL_TEACHER_SOURCES}")
    return source


def _teacher_logits_from_features(features, W, b):
    return torch.from_numpy(teacher.head_logits(features, W, b).astype(np.float32))


def _teacher_logits(path, dataset, image_ids, labels, W, b, leading_shape):
    arrays, meta = teacher.load_cache(path, expected_image_ids=image_ids)
    if meta["split"] != "train" or meta["dataset"] != dataset or meta["labels"] != labels:
        raise ValueError("teacher cache split, dataset or labels differ from the training manifest")
    features = arrays["features"]
    if features.shape[:-1] != leading_shape:
        raise ValueError(f"expected teacher features with leading shape {leading_shape}")
    return _teacher_logits_from_features(features, W, b)


def _check_full_frame_view_boxes(meta, count):
    sizes = meta.get("oriented_sizes")
    boxes_list = meta.get("view_boxes")
    if (not isinstance(sizes, list) or not isinstance(boxes_list, list)
            or len(sizes) != count or len(boxes_list) != count):
        raise ValueError("teacher view cache must provide aligned oriented_sizes and view_boxes")
    for size, boxes in zip(sizes, boxes_list):
        if len(size) != 2:
            raise ValueError("invalid oriented_sizes entry in teacher view cache")
        w, h = int(size[0]), int(size[1])
        if not boxes or [int(x) for x in boxes[0]] != [0, 0, w, h]:
            raise ValueError("teacher view cache view_boxes[0] does not match full frame [0, 0, w, h]")
        expected = [list(box) for box in views.grid_boxes(w, h)]
        if [[int(x) for x in box] for box in boxes] != expected:
            raise ValueError("teacher view cache view_boxes differ from views.grid_boxes")


def _global_teacher_logits(config, dataset, image_ids, labels, W, b):
    source = global_teacher_source(config)
    if source == "center_crop":
        return _teacher_logits(config["teacher_global_cache"], dataset, image_ids, labels, W, b, (len(image_ids),))
    arrays, meta = teacher.load_cache(config["teacher_view_cache"], expected_image_ids=image_ids)
    if meta["split"] != "train" or meta["dataset"] != dataset or meta["labels"] != labels:
        raise ValueError("teacher view cache split, dataset or labels differ from the training manifest")
    features = arrays["features"]
    if features.shape[:-1] != (len(image_ids), N_VIEWS):
        raise ValueError(f"expected teacher view features with leading shape {(len(image_ids), N_VIEWS)}")
    _check_full_frame_view_boxes(meta, len(image_ids))
    _, global_meta = teacher.load_cache(config["teacher_global_cache"], expected_image_ids=image_ids)
    if global_meta["split"] != "train" or global_meta["dataset"] != dataset or global_meta["labels"] != labels:
        raise ValueError("teacher global cache split, dataset or labels differ from the training manifest")
    return _teacher_logits_from_features(features[:, 0], W, b)


def _view_target_logits(path, image_ids, num_classes):
    with np.load(path, allow_pickle=False) as archive:
        missing = {"image_ids", "logits"}.difference(archive.files)
        if missing:
            raise ValueError(f"{path}: missing view target arrays {sorted(missing)}")
        if archive["image_ids"].tolist() != image_ids:
            raise ValueError(f"{path}: view target image_ids differ in identity or order")
        logits = archive["logits"]
    shape = (len(image_ids), N_VIEWS, num_classes)
    if logits.shape != shape or logits.dtype.kind not in "fiu":
        raise ValueError(f"{path}: expected real view target logits of shape {shape}")
    with np.errstate(over="ignore"):
        logits = logits.astype(np.float32, copy=False)
    if not np.isfinite(logits).all():
        raise ValueError(f"{path}: view target logits must be finite at float32 precision")
    return torch.from_numpy(logits)


def _load_weights(path, image_ids):
    with np.load(path, allow_pickle=False) as table:
        if table["image_ids"].tolist() != image_ids:
            raise ValueError("weight table image_ids differ in identity or order")
        weights = table["weights"]
    if weights.shape != (len(image_ids), N_LOCAL):
        raise ValueError("weights must have shape (N, 9)")
    return torch.from_numpy(weights.astype(np.float32, copy=False))


class RAVDDataset(_ImageRows):
    """Train or validation images. row_index is zero-based in the full manifest."""

    def __init__(self, config: dict, split: str):
        if split not in ("train", "val"):
            raise ValueError("RAVDDataset accepts only train or val")
        manifest = _read_manifest(config)
        rows = ((i, r) for i, r in enumerate(manifest["records"]) if r["split"] == split)
        super().__init__(manifest, config["image_root"], rows, input_resolution=student_input_resolution(config))
        self.t_glob = self.t_views = self.weights = self.weights_nc = None
        if split == "val":
            return

        with np.load(config["formal_head_path"], allow_pickle=False) as head:
            W, b = head["W"], head["b"]
        if b.shape != (self.num_classes,):
            raise ValueError("formal head class count differs from the manifest")
        labels = [row["label"] for _, row in self.rows]
        args = (config["dataset"], self.image_ids, labels, W, b)
        self.t_glob = _global_teacher_logits(config, *args)
        if "view_target_logits_path" in config:
            self.t_views = _view_target_logits(config["view_target_logits_path"], self.image_ids, self.num_classes)
        else:
            self.t_views = _teacher_logits(config["teacher_view_cache"], *args, (len(self), N_VIEWS))

        if config["weight_table_path"] is not None:
            self.weights = _load_weights(config["weight_table_path"], self.image_ids)
        if "weight_table_nc_path" in config:
            self.weights_nc = _load_weights(config["weight_table_nc_path"], self.image_ids)

    def __getitem__(self, index):
        sample = super().__getitem__(index)
        if self.t_glob is not None:
            sample.update(t_glob=self.t_glob[index], t_views=self.t_views[index])
        if self.weights is not None:
            sample["weights"] = self.weights[index]
        if self.weights_nc is not None:
            sample["weights_nc"] = self.weights_nc[index]
        return sample


def epoch_order(size: int, seed: int, epoch: int) -> np.ndarray:
    """Permutation of the training split's positions before batch truncation."""
    if epoch < 1:
        raise ValueError("epoch numbering starts at 1")
    generator = np.random.Generator(np.random.PCG64(np.random.SeedSequence([seed, epoch])))
    return generator.permutation(size).astype(np.int64, copy=False)


def order_sha256(order: np.ndarray) -> str:
    return hashlib.sha256(np.asarray(order, dtype="<i8").tobytes()).hexdigest()


def _collate(samples):
    batch = default_collate(samples)
    batch["image_ids"] = batch.pop("image_id")
    return batch


def make_loader(dataset, batch_size: int, *, order=None, drop_last: bool = False,
                num_workers: int = 4) -> DataLoader:
    sampler = None if order is None else order.tolist()
    return DataLoader(dataset, batch_size=batch_size, shuffle=False, sampler=sampler,
                      drop_last=drop_last, num_workers=num_workers, collate_fn=_collate,
                      generator=torch.Generator())
