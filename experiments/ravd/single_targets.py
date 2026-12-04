"""Training-only targets for single-image regional distillation."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
from scipy.special import log_softmax, softmax
import torch
from torch.utils.data import DataLoader, Dataset

from . import teacher, views, weights
from .data.dataset import file_sha256
from .evaluate import atomic_output
from .losses import TEMPERATURE
from .single_comparisons import edge_geometry


def local_temperatures(logits, labels, folds, global_tau):
    """Compare out-of-fold local NLL. Each local temperature excludes its scoring fold."""
    if not np.array_equal(np.unique(folds), np.arange(5)):
        raise ValueError("expected five training folds")
    local_tau = np.empty_like(global_tau, dtype=np.float64)
    n, regions, classes = logits.shape
    repeated_labels = np.repeat(labels, regions)
    for fold in range(5):
        fit = folds != fold
        local_tau[~fit] = weights.fit_temperature(
            logits[fit].reshape(-1, classes), np.repeat(labels[fit], regions)
        )
    scores = {}
    for name, tau in (("global", global_tau), ("local_lofo", local_tau)):
        lp = log_softmax(logits / tau[:, None, None], axis=-1).reshape(n * regions, classes)
        scores[name] = float(-lp[np.arange(n * regions), repeated_labels].mean())
    selected = min(scores, key=scores.get)
    return (local_tau if selected == "local_lofo" else global_tau), {
        "criterion": "minimum pooled out-of-fold local NLL; tie selects global",
        "nll": scores, "selected": selected,
        "global_by_fold": [float(global_tau[folds == k][0]) for k in range(5)],
        "local_by_fold": [float(local_tau[folds == k][0]) for k in range(5)],
    }


def _training_rows(manifest, teacher_dir):
    data = json.loads(manifest.read_text())
    report = json.loads((teacher_dir / "teacher_report.json").read_text())
    if (data.get("scope") != "development" or data.get("test_sealed") is not True
            or file_sha256(manifest) != report["split_manifest_sha256"]):
        raise ValueError("expected the teacher's sealed development manifest")
    rows = [r for r in data["records"] if r["split"] == "train"]
    return rows, report


def _checked_file(directory, name, report):
    path = directory / name
    if file_sha256(path) != report["artifact_sha256"][name]:
        raise ValueError(f"teacher artifact digest differs: {name}")
    return path


def crop_targets(manifest, directory, out):
    rows, report = _training_rows(manifest, directory)
    ids = np.asarray([row["image_id"] for row in rows])
    labels = np.asarray([row["label"] for row in rows])
    folds = np.asarray([row["fold"] for row in rows])
    metadata = json.loads(_checked_file(directory, "train_views.json", report).read_text())["meta"]
    if metadata["image_ids"] != ids.tolist() or metadata["labels"] != labels.tolist():
        raise ValueError("teacher cache and training rows differ")
    with np.load(_checked_file(directory, "oof_view_logits.npz", report)) as oof:
        if not np.array_equal(ids, oof["image_ids"]) or not np.array_equal(folds, oof["folds"]):
            raise ValueError("OOF rows differ from the manifest")
        global_tau = oof["tau_per_image"]
        tau, comparison = local_temperatures(oof["logits"][:, 1:], labels, folds, global_tau)
    with np.load(_checked_file(directory, "formal_view_logits.npz", report)) as formal:
        if not np.array_equal(formal["image_ids"], ids):
            raise ValueError("formal targets differ from the manifest")
        logits = formal["logits"]
    probs = softmax(logits[:, 1:] / (TEMPERATURE * tau[:, None, None]), axis=-1)
    overview = softmax(logits[:, 0] / (TEMPERATURE * global_tau[:, None]), axis=-1)
    metadata = {"kind": "crop", "temperature_selection": comparison, "T": TEMPERATURE,
                "ensemble": "0.5 calibrated overview + 0.5 mean calibrated local",
                "teacher_report_sha256": file_sha256(directory / "teacher_report.json"),
                "manifest_sha256": file_sha256(manifest)}
    with atomic_output(out) as stream:
        np.savez(stream, image_ids=ids, labels=labels, tau=tau, region_targets=probs.astype("f4"),
                 ensemble_targets=((overview + probs.mean(axis=1)) * 0.5).astype("f4"),
                 metadata=json.dumps(metadata))
    print(json.dumps(metadata), flush=True)


def edge_targets(manifest, directory, out):
    """Write OOF overview nominations and raw formal-head crop comparisons in training order."""
    rows, report = _training_rows(manifest, directory)
    catalog = json.loads(manifest.read_bytes())
    ids = np.asarray([row["image_id"] for row in rows])
    labels = np.asarray([row["label"] for row in rows])
    folds = np.asarray([row["fold"] for row in rows])
    classes = len(catalog["class_names"])
    if (not len(rows) or len(np.unique(ids)) != len(rows) or classes < 2 or labels.dtype.kind not in "iu"
            or ((labels < 0) | (labels >= classes)).any()):
        raise ValueError("invalid training identities or class labels for the edge table")
    meta = json.loads(_checked_file(directory, "train_views.json", report).read_bytes())["meta"]
    if (meta["image_ids"] != ids.tolist() or meta["labels"] != labels.tolist()
            or meta["split"] != "train" or meta["dataset"] != catalog["dataset"]
            or meta["split_manifest_sha256"] != report["split_manifest_sha256"]):
        raise ValueError("teacher cache rows or provenance differ from the manifest")
    sizes = np.asarray(meta["oriented_sizes"])
    if sizes.shape != (len(rows), 2) or sizes.dtype.kind not in "iu" or (sizes <= 0).any():
        raise ValueError("invalid oriented training image sizes")
    boxes = np.asarray([views.grid_boxes(w, h) for w, h in sizes])
    if not np.array_equal(boxes, meta["view_boxes"]):
        raise ValueError("cached training boxes differ from the oriented grid")
    normalized = boxes[:, 1:] / np.tile(sizes, (1, 2))[:, None, :]
    j, k, _, _, valid = edge_geometry(torch.from_numpy(normalized))

    shape = (len(rows), 10, classes)
    with np.load(_checked_file(directory, "oof_view_logits.npz", report), allow_pickle=False) as oof:
        if not np.array_equal(ids, oof["image_ids"]) or not np.array_equal(folds, oof["folds"]):
            raise ValueError("OOF rows differ from the manifest")
        logits = oof["logits"]
        if logits.shape != shape or logits.dtype.kind != "f" or not np.isfinite(logits[:, 0]).all():
            raise ValueError("invalid OOF overview logits")
        overview = logits[:, 0]
        overview[np.arange(len(rows)), labels] = -np.inf
        confusers = overview.argmax(-1)
    with np.load(_checked_file(directory, "formal_view_logits.npz", report), allow_pickle=False) as formal:
        if not np.array_equal(ids, formal["image_ids"]):
            raise ValueError("formal target rows differ from the manifest")
        logits = formal["logits"]
        if logits.shape != shape or logits.dtype.kind != "f" or not np.isfinite(logits).all():
            raise ValueError("invalid formal view logits")
        local = logits[:, 1:]
        images = np.arange(len(rows))
        margins = local[images, :, labels].astype(np.float64) - local[images, :, confusers].astype(np.float64)
    targets = 0.5 * (1 + np.sign(margins[:, j.numpy()] - margins[:, k.numpy()]))
    metadata = {"kind": "edges", "manifest_sha256": report["split_manifest_sha256"],
                "teacher_report_sha256": file_sha256(directory / "teacher_report.json")}
    with atomic_output(out) as stream:
        np.savez(stream, image_ids=ids, labels=labels, confusers=confusers, edge_targets=targets.astype("f4"),
                 valid_edges=valid.numpy(), oriented_sizes_wh=sizes, metadata=json.dumps(metadata))
    print(json.dumps(metadata), flush=True)


class _OverviewDataset(Dataset):
    def __init__(self, rows, root):
        self.rows = rows
        self.root = root

    def __len__(self):
        return len(self.rows)

    def __getitem__(self, i):
        with views.load_oriented_rgb(self.root / self.rows[i]["path"]) as image:
            width, height = image.size
            boxes = views.grid_boxes(width, height)
            pixels = views.normalize(views.direct_view(views.to_float_tensor(image), boxes[0], 448))
            coordinates = torch.tensor(boxes[1:]) / torch.tensor([width, height, width, height])
        return pixels, coordinates


@torch.inference_mode()
def patch_targets(args):
    from .single_region import pool_regions
    from .train import apply_determinism

    rows, report = _training_rows(args.manifest, args.teacher_dir)
    ids = np.array([r["image_id"] for r in rows])
    with np.load(args.crop_targets) as crop:
        metadata = json.loads(str(crop["metadata"]))
        if (not np.array_equal(crop["image_ids"], ids) or metadata["kind"] != "crop"
                or metadata["teacher_report_sha256"] != file_sha256(args.teacher_dir / "teacher_report.json")):
            raise ValueError("patch and crop teacher provenance differ")
        tau, labels = crop["tau"], crop["labels"]
    if file_sha256(args.weights) != report["encoder_sha256"]:
        raise ValueError("DINOv2 checkpoint differs from the frozen teacher")
    with np.load(_checked_file(args.teacher_dir, "formal_head.npz", report)) as head:
        weight, bias = head["W"], head["b"]
    cache, _ = teacher.load_cache(_checked_file(args.teacher_dir, "train_views.npz", report), ids.tolist())
    overview_cls = cache["features"][:, 0]
    apply_determinism(args.device)
    encoder = teacher.load_dinov2_vitb14(args.hub_dir, args.weights).to(args.device).eval()
    loader = DataLoader(_OverviewDataset(rows, args.image_root), batch_size=args.batch_size,
                        num_workers=args.num_workers, shuffle=False)
    chunks = []
    offset = 0
    max_cls_error = 0.
    for pixels, boxes in loader:
        features = encoder.forward_features(pixels.to(args.device))
        cls = features["x_norm_clstoken"].cpu().numpy()
        reference = overview_cls[offset:offset+len(cls)]
        max_cls_error = max(max_cls_error, float(np.abs(cls - reference).max()))
        if not np.allclose(cls, reference, rtol=1e-3, atol=3e-4):
            raise ValueError(f"overview CLS differs from the frozen aligned cache (max {max_cls_error})")
        tokens = features["x_norm_patchtokens"]
        if tokens.shape[1:] != (32 * 32, weight.shape[1]):
            raise ValueError("expected a 32-by-32 DINOv2-B/14 patch map")
        fmap = tokens.transpose(1, 2).reshape(len(cls), -1, 32, 32)
        local = pool_regions(fmap, boxes.to(args.device)).cpu().numpy()
        chunks.append(teacher.head_logits(local, weight, bias))
        offset += len(cls)
        if len(chunks) % 40 == 0:
            print(f"{offset}/{len(rows)}", flush=True)
    logits = np.concatenate(chunks)
    probs = softmax(logits / (TEMPERATURE * tau[:, None, None]), axis=-1)
    metadata.update(kind="patch", encoder_sha256=report["encoder_sha256"],
                    max_abs_overview_cls_error=max_cls_error, crop_targets_sha256=file_sha256(args.crop_targets))
    with atomic_output(args.out) as stream:
        np.savez(stream, image_ids=ids, labels=labels, region_targets=probs.astype("f4"),
                 metadata=json.dumps(metadata))
    print(json.dumps(metadata), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="kind", required=True)
    crop, patch, edges = (commands.add_parser(name) for name in ("crop", "patch", "edges"))
    for cmd in (crop, patch, edges):
        for key in ("manifest", "teacher-dir", "out"):
            cmd.add_argument("--" + key, type=Path, required=True)
    for key in ("image-root", "hub-dir", "weights", "crop-targets"):
        patch.add_argument("--" + key, type=Path, required=True)
    patch.add_argument("--batch-size", type=int, default=12)
    patch.add_argument("--num-workers", type=int, default=4)
    patch.add_argument("--device", default="cuda:0")
    args = parser.parse_args()
    if args.out.exists():
        parser.error(f"output exists: {args.out}")
    if args.kind == "crop":
        crop_targets(args.manifest, args.teacher_dir, args.out)
    elif args.kind == "edges":
        edge_targets(args.manifest, args.teacher_dir, args.out)
    else:
        patch_targets(args)


if __name__ == "__main__":
    main()
