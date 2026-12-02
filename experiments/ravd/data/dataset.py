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


def _read_manifest(config):
    manifest = json.loads(Path(config["manifest_path"]).read_text(encoding="utf-8"))
    if manifest["schema"] != "ravd_split_manifest_v1" or manifest["dataset"] != config["dataset"]:
        raise ValueError("manifest schema or dataset does not match the job")
    return manifest


class _ImageRows(Dataset):
    def __init__(self, manifest, image_root, rows):
        self.image_root = Path(image_root)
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
            pixels = views.student_views(image)
        return {"views": pixels, "y": row["label"], "row_index": row_index,
                "image_id": row["image_id"]}


def _teacher_logits(path, dataset, image_ids, labels, W, b, leading_shape):
    arrays, meta = teacher.load_cache(path, expected_image_ids=image_ids)
    if meta["split"] != "train" or meta["dataset"] != dataset or meta["labels"] != labels:
        raise ValueError("teacher cache split, dataset or labels differ from the training manifest")
    features = arrays["features"]
    if features.shape[:-1] != leading_shape:
        raise ValueError(f"expected teacher features with leading shape {leading_shape}")
    return torch.from_numpy(teacher.head_logits(features, W, b).astype(np.float32))


class RAVDDataset(_ImageRows):
    """Train or validation images. row_index is zero-based in the full manifest."""

    def __init__(self, config: dict, split: str):
        if split not in ("train", "val"):
            raise ValueError("RAVDDataset accepts only train or val")
        manifest = _read_manifest(config)
        rows = ((i, r) for i, r in enumerate(manifest["records"]) if r["split"] == split)
        super().__init__(manifest, config["image_root"], rows)
        self.t_glob = self.t_views = self.weights = None
        if split == "val":
            return

        with np.load(config["formal_head_path"], allow_pickle=False) as head:
            W, b = head["W"], head["b"]
        if b.shape != (self.num_classes,):
            raise ValueError("formal head class count differs from the manifest")
        labels = [row["label"] for _, row in self.rows]
        args = (config["dataset"], self.image_ids, labels, W, b)
        self.t_glob = _teacher_logits(config["teacher_global_cache"], *args, (len(self),))
        self.t_views = _teacher_logits(config["teacher_view_cache"], *args, (len(self), N_VIEWS))

        if config["weight_table_path"] is not None:
            with np.load(config["weight_table_path"], allow_pickle=False) as table:
                if table["image_ids"].tolist() != self.image_ids:
                    raise ValueError("weight table image_ids differ in identity or order")
                weights = table["weights"]
            if weights.shape != (len(self), N_LOCAL):
                raise ValueError("weights must have shape (N, 9)")
            self.weights = torch.from_numpy(weights.astype(np.float32, copy=False))

    def __getitem__(self, index):
        sample = super().__getitem__(index)
        if self.t_glob is not None:
            sample.update(t_glob=self.t_glob[index], t_views=self.t_views[index])
        if self.weights is not None:
            sample["weights"] = self.weights[index]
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
