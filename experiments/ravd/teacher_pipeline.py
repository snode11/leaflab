"""Build manifest-ordered RAVD teacher caches, fitted heads and training logits."""
from __future__ import annotations

import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import numpy as np
import torch
from torch.utils.data import DataLoader, Dataset

from . import teacher, train, views
from .data.dataset import file_sha256, require_development_manifest
from .evaluate import write_json


_KINDS = ("global", "views")
_ARCHIVES = ("formal_head.npz", "oof_heads.npz", "oof_view_logits.npz", "formal_view_logits.npz")
_REPORT = "teacher_report.json"


def _require_absent(directory, names):
    for name in names:
        if os.path.lexists(directory / name):
            raise FileExistsError(f"teacher output already exists: {directory / name}")


def _publish(staged, directory, names):
    """Publish complete files without replacement, under the cache reader's directory lock."""
    with teacher._cache_lock(directory, fcntl.LOCK_EX):
        _require_absent(directory, names)
        linked = []
        try:
            for name in names:
                path = directory / name
                path.hardlink_to(staged / name)
                linked.append(path)
        except OSError:
            for path in linked:
                path.unlink()
            raise


def _read_manifest(path, encoder_sha256, teacher_size: int = 448, *, image_root=None):
    raw = Path(path).read_bytes()
    manifest = json.loads(raw)
    if manifest["schema"] != "ravd_split_manifest_v1":
        raise ValueError("expected ravd_split_manifest_v1")
    if manifest["dataset"] == "cars":
        require_development_manifest(manifest, image_root)
        if teacher_size != teacher.TEACHERS["dinov2_vitb14"].size:
            raise ValueError("Stanford Cars requires the DINOv2-B/14 teacher")
    names = manifest["class_names"]
    class_order = json.dumps(names, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    common = {"dataset": manifest["dataset"], "encoder_sha256": encoder_sha256, "head_sha256": "none",
              "split_manifest_sha256": hashlib.sha256(raw).hexdigest(),
              "class_order_sha256": hashlib.sha256(class_order).hexdigest(),
              "preprocessing_id": views.preprocessing_id(teacher_size)}
    rows, metadata = {}, {}
    for split in ("train", "val"):
        rows[split] = [r for r in manifest["records"] if r["split"] == split]
        ids = [r["image_id"] for r in rows[split]]
        labels = [r["label"] for r in rows[split]]
        if not ids or not all(isinstance(i, str) for i in ids) or len(set(ids)) != len(ids):
            raise ValueError(f"{split} needs a nonempty sequence of unique string image_ids")
        if any(type(y) is not int or not 0 <= y < len(names) for y in labels):
            raise ValueError(f"{split} labels must index the manifest class catalog")
        metadata[split] = {**common, "split": split, "image_ids": ids, "labels": labels}
    folds = [r["fold"] for r in rows["train"]]
    if any(type(k) is not int for k in folds) or set(folds) != set(range(5)):
        raise ValueError("train folds must be integers covering 0..4")
    return rows, metadata, np.asarray(folds, dtype=np.int64), len(names)


class _TeacherImages(Dataset):
    def __init__(self, root, rows, kinds, teacher_size):
        self.paths = [root / row["path"] for row in rows]
        self.kinds = kinds
        self.teacher_size = teacher_size

    def __len__(self):
        return len(self.paths)

    def __getitem__(self, index):
        with views.load_oriented_rgb(self.paths[index]) as image:
            sample = {"size": torch.tensor(image.size)}
            if "global" in self.kinds:
                center = views.teacher_center_crop(views.to_float_tensor(image), self.teacher_size)
                sample["global"] = views.normalize(center)
            if "views" in self.kinds:
                sample["views"] = views.teacher_views(image, self.teacher_size)
        return sample


def _numpy_batch(samples):
    """Transport macOS worker batches over the loader pipe without a shared-memory server."""
    return {key: np.stack([sample[key].numpy() for sample in samples]) for key in samples[0]}


def _extract(root, rows, kinds, encoder, device, batch_size, num_workers, teacher_size):
    loader = DataLoader(_TeacherImages(root, rows, kinds, teacher_size), batch_size=batch_size, shuffle=False,
                        num_workers=num_workers, prefetch_factor=1 if num_workers else None,
                        collate_fn=_numpy_batch if num_workers and sys.platform == "darwin" else None,
                        generator=torch.Generator())
    chunks = {kind: [] for kind in kinds}
    sizes = []
    for batch in loader:
        sizes.extend(batch["size"].tolist())
        for kind in kinds:
            pixels = torch.as_tensor(batch[kind])
            inputs = pixels.flatten(0, 1) if kind == "views" else pixels
            cls = teacher.extract_cls_features(encoder, inputs.split(batch_size), device)
            chunks[kind].append(cls.reshape(*pixels.shape[:-3], -1))
    return {kind: np.concatenate(parts) for kind, parts in chunks.items()}, sizes


def _view_boxes(kind, sizes):
    if kind == "global":
        # Frozen metadata records the source extent. The teacher receives a
        # center crop after short-side resizing in _TeacherImages.__getitem__.
        return [[[0, 0, w, h]] for w, h in sizes]
    return [[list(box) for box in views.grid_boxes(w, h)] for w, h in sizes]


def _check_features(features, kind, n, dim):
    leading = (n, 10) if kind == "views" else (n,)
    if (features.shape[:-1] != leading or features.shape[-1] < 1
            or (dim is not None and features.shape[-1] != dim)):
        raise ValueError(f"incompatible {kind} teacher feature shape: {features.shape}")
    if features.dtype != np.float32 or not np.isfinite(features).all():
        raise ValueError(f"{kind} teacher features must be finite float32")
    return features.shape[-1]


def _feature_caches(directory, root, rows, metadata, encoder, device, batch_size, num_workers, teacher_size):
    features, split_sizes = {}, {}
    dim = None
    for split, meta in metadata.items():
        for kind in _KINDS:
            path = directory / f"{split}_{kind}.npz"
            if not (os.path.lexists(path) or os.path.lexists(path.with_suffix(".json"))):
                continue
            arrays, saved = teacher.load_cache(path, expected_image_ids=meta["image_ids"])
            for key, value in meta.items():
                if saved[key] != value:
                    raise ValueError(f"{path.name}: teacher cache {key} mismatch")
            sizes = saved["oriented_sizes"]
            if split in split_sizes and sizes != split_sizes[split]:
                raise ValueError(f"{path.name}: inconsistent cache oriented_sizes")
            if saved["view_boxes"] != _view_boxes(kind, sizes):
                raise ValueError(f"{path.name}: inconsistent cache view_boxes")
            split_sizes[split] = sizes
            if arrays.keys() != {"features"}:
                raise ValueError(f"{path.name}: expected only the features array")
            dim = _check_features(arrays["features"], kind, len(rows[split]), dim)
            features[split, kind] = arrays["features"]

    if len(features) == len(metadata) * len(_KINDS):
        return features
    train.apply_determinism(device)
    code_root = Path(__file__).resolve().parent
    code = {p.relative_to(code_root).as_posix(): file_sha256(p) for p in sorted(code_root.rglob("*.py"))}
    for split, meta in metadata.items():
        missing = [kind for kind in _KINDS if (split, kind) not in features]
        if not missing:
            continue
        extracted, sizes = _extract(root, rows[split], missing, encoder, device, batch_size, num_workers, teacher_size)
        if split in split_sizes and sizes != split_sizes[split]:
            raise ValueError(f"{split}: oriented image sizes differ from the existing cache")
        for kind, array in extracted.items():
            dim = _check_features(array, kind, len(rows[split]), dim)
            name = f"{split}_{kind}"
            cache_meta = {**meta, "code_sha256": code, "oriented_sizes": sizes,
                          "view_boxes": _view_boxes(kind, sizes)}
            with TemporaryDirectory(dir=directory) as tmp:
                staged = Path(tmp)
                teacher.save_cache(staged / f"{name}.npz", {"features": array}, cache_meta)
                _publish(staged, directory, (f"{name}.npz", f"{name}.json"))
            features[split, kind] = array
    return features


def _refit_info(features, labels, num_classes, lam, W, b):
    refit_W, refit_b, info = teacher.fit_linear_head(features, labels, num_classes, lam)
    if not np.array_equal(refit_W, W) or not np.array_equal(refit_b, b):
        raise AssertionError("refitted teacher head differs from the selected or cross-fitted head")
    return {key: info[key] for key in ("nit", "nfev", "continued", "first_attempt_message")}


def _fit_and_score(staged, features, metadata, folds, num_classes):
    x, val_x = features["train", "global"], features["val", "global"]
    y, val_y = (np.asarray(metadata[split]["labels"], dtype=np.int64) for split in ("train", "val"))
    lam, (W, b), table = teacher.select_lambda(x, y, val_x, val_y, num_classes)
    formal_info = _refit_info(x, y, num_classes, lam, W, b)
    np.savez(staged / "formal_head.npz", W=W, b=b, lam=np.float64(lam))

    heads = sorted(teacher.cross_fit_heads(x, y, folds, num_classes, lam), key=lambda head: head["fold"])
    teacher.assert_cross_fit_disjoint(heads, folds)
    fold_info, indices = [], {}
    for head in heads:
        rows = np.asarray(head["train_indices"], dtype=np.int64)
        indices[f"train_indices_{head['fold']}"] = rows
        fold_info.append(_refit_info(x[rows], y[rows], num_classes, lam, head["W"], head["b"]))
    tau = np.array([h["tau"] for h in heads], dtype=np.float64)
    np.savez(staged / "oof_heads.npz", W=np.stack([h["W"] for h in heads]),
             b=np.stack([h["b"] for h in heads]), tau=tau, **indices)

    train_views = features["train", "views"]
    ids = np.asarray(metadata["train"]["image_ids"], dtype=np.str_)
    logits, per_image = teacher.out_of_fold_view_logits(train_views, folds, heads)
    np.savez(staged / "oof_view_logits.npz", image_ids=ids, folds=folds, logits=logits, tau_per_image=per_image)
    np.savez(staged / "formal_view_logits.npz", image_ids=ids, logits=teacher.head_logits(train_views, W, b))

    matched = teacher.head_logits(features["val", "views"], W, b).argmax(axis=-1) == val_y[:, None]
    recalls = [matched[val_y == label].mean(axis=0) for label in np.unique(val_y)]
    selected = next(row for row in table if row["lambda"] == lam)
    return {
        "lambda_table": table, "lambda": lam, "fit_info": {"formal": formal_info, "oof": fold_info},
        "val_global": {key: selected[key] for key in ("correct", "accuracy", "macro_recall", "nll")},
        "val_view_top1": matched.mean(axis=0).tolist(), "val_view_macro_recall": np.mean(recalls, axis=0).tolist(),
        "tau": tau.tolist(), "formal_raw_temperature": teacher.formal_raw_temperature(heads),
        "fold_accuracy_gap": teacher.fold_accuracy_gap(heads, W, b, val_x, val_y).tolist(),
        "N_train": len(y), "N_val": len(val_y), "C": num_classes, "D": x.shape[1],
        "split_manifest_sha256": metadata["train"]["split_manifest_sha256"],
        "encoder_sha256": metadata["train"]["encoder_sha256"],
    }


def run_pipeline(manifest_path, image_root, out_dir, *, encoder, encoder_sha256, device, batch_size, num_workers,
                 teacher_size: int = 448):
    """Build or reuse train/val feature caches and publish a new set of heads, logits and metrics."""
    directory = Path(out_dir)
    directory.mkdir(parents=True, exist_ok=True)
    outputs = (*_ARCHIVES, _REPORT)
    _require_absent(directory, outputs)
    rows, metadata, folds, num_classes = _read_manifest(manifest_path, encoder_sha256, teacher_size,
                                                       image_root=image_root)
    features = _feature_caches(directory, Path(image_root), rows, metadata, encoder, device,
                               batch_size, num_workers, teacher_size)
    with TemporaryDirectory(dir=directory) as tmp:
        staged = Path(tmp)
        report = _fit_and_score(staged, features, metadata, folds, num_classes)
        paths = [directory / f"{split}_{kind}.{ext}" for split, kind in features for ext in ("npz", "json")]
        paths.extend(staged / name for name in _ARCHIVES)
        report["artifact_sha256"] = {p.name: file_sha256(p) for p in sorted(paths, key=lambda p: p.name)}
        write_json(staged / _REPORT, report)
        _publish(staged, directory, outputs)
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    for flag in ("manifest", "image-root", "weights", "out"):
        parser.add_argument(f"--{flag}", required=True, type=Path)
    parser.add_argument("--teacher", choices=teacher.TEACHERS, default="dinov2_vitb14")
    parser.add_argument("--hub-dir", type=Path, help="local torch.hub directory for dinov2_vitb14")
    parser.add_argument("--device", default="cuda:0")
    parser.add_argument("--batch-size", type=int, default=32)
    parser.add_argument("--num-workers", type=int, default=4)
    args = parser.parse_args(argv)
    spec = teacher.TEACHERS[args.teacher]
    if spec.requires_hub_dir and args.hub_dir is None:
        parser.error(f"--hub-dir is required for {args.teacher}")
    if not spec.requires_hub_dir and args.hub_dir is not None:
        parser.error(f"--hub-dir cannot be used with {args.teacher}")
    if torch.device(args.device).type == "cuda":
        os.environ.setdefault("CUBLAS_WORKSPACE_CONFIG", ":4096:8")
    digest = file_sha256(args.weights)
    encoder = spec.load(args.hub_dir, args.weights)
    run_pipeline(args.manifest, args.image_root, args.out, encoder=encoder, encoder_sha256=digest,
                 device=args.device, batch_size=args.batch_size, num_workers=args.num_workers, teacher_size=spec.size)
    print(args.out / _REPORT)


if __name__ == "__main__":
    main()
