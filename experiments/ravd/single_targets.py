"""Training-only targets for single-image regional distillation."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path

import numpy as np
from scipy.special import log_softmax, softmax, xlogy
import torch
from torch.utils.data import DataLoader, Dataset

from . import teacher, views, weights
from .data.dataset import file_sha256, require_development_manifest
from .evaluate import atomic_output
from .losses import N_LOCAL, TEMPERATURE
from .single_comparisons import edge_geometry


CROP_LOGIT_SOURCES = ("formal", "oof")


def lofo_local_temperatures(logits, labels, folds):
    """Fit one local temperature per scoring fold on the local logits of the other four folds."""
    if not np.array_equal(np.unique(folds), np.arange(5)):
        raise ValueError("expected five training folds")
    local_tau = np.empty(len(folds), dtype=np.float64)
    classes = logits.shape[-1]
    regions = logits.shape[1]
    for fold in range(5):
        fit = folds != fold
        local_tau[~fit] = weights.fit_temperature(
            logits[fit].reshape(-1, classes), np.repeat(labels[fit], regions)
        )
    return local_tau


def local_temperatures(logits, labels, folds, global_tau):
    """Compare out-of-fold local NLL. Each local temperature excludes its scoring fold."""
    local_tau = lofo_local_temperatures(logits, labels, folds)
    n, regions, classes = logits.shape
    repeated_labels = np.repeat(labels, regions)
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
    if data.get("dataset") == "cars":
        require_development_manifest(data)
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


def _crop_inputs(manifest, directory, fixed_tau, *, logit_source="formal", ensemble=False):
    if logit_source not in CROP_LOGIT_SOURCES:
        raise ValueError(f"unknown crop logit_source {logit_source!r}")
    if fixed_tau is not None and (type(fixed_tau) not in (int, float)
                                  or not math.isfinite(fixed_tau) or fixed_tau <= 0):
        raise ValueError("fixed_tau must be a positive finite number")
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
        logits = oof["logits"] if logit_source == "oof" or fixed_tau is None else None
        if logit_source == "oof":
            shape = (len(rows), 10, len(json.loads(manifest.read_bytes())["class_names"]))
            if logits.shape != shape or logits.dtype.kind != "f" or not np.isfinite(logits).all():
                raise ValueError(f"expected finite floating-point OOF logits with shape {shape}")
        global_tau = oof["tau_per_image"] if ensemble or fixed_tau is None else None
        if fixed_tau is None:
            tau, comparison = local_temperatures(logits[:, 1:], labels, folds, global_tau)
        else:
            tau = np.full(len(rows), float(fixed_tau), dtype=np.float64)
            comparison = {"selected": "fixed_override", "fixed_tau": float(fixed_tau)}
    if logit_source == "formal":
        with np.load(_checked_file(directory, "formal_view_logits.npz", report)) as formal:
            if not np.array_equal(formal["image_ids"], ids):
                raise ValueError("formal targets differ from the manifest")
            logits = formal["logits"]
    return ids, labels, folds, logits, global_tau, tau, comparison


def _crop_probs(logits, tau):
    return softmax(logits[:, 1:] / (TEMPERATURE * tau[:, None, None]), axis=-1)


def crop_targets(manifest, directory, out, *, fixed_tau: float | None = None, logit_source: str = "formal"):
    ids, labels, _, logits, global_tau, tau, comparison = _crop_inputs(
        manifest, directory, fixed_tau, logit_source=logit_source, ensemble=True)
    probs = _crop_probs(logits, tau)
    overview = softmax(logits[:, 0] / (TEMPERATURE * global_tau[:, None]), axis=-1)
    metadata = {"kind": "crop", "temperature_selection": comparison, "T": TEMPERATURE,
                "ensemble": "0.5 calibrated overview + 0.5 mean calibrated local",
                "teacher_report_sha256": file_sha256(directory / "teacher_report.json"),
                "manifest_sha256": file_sha256(manifest)}
    if fixed_tau is not None:
        metadata["fixed_tau"] = float(fixed_tau)
    if logit_source == "oof":
        metadata["logit_source"] = logit_source
    with atomic_output(out) as stream:
        np.savez(stream, image_ids=ids, labels=labels, tau=tau, region_targets=probs.astype("f4"),
                 ensemble_targets=((overview + probs.mean(axis=1)) * 0.5).astype("f4"),
                 metadata=json.dumps(metadata))
    print(json.dumps(metadata), flush=True)


CONFUSER_SOURCES = ("oof", "formal", "oof_frequency")
SALT_CONFUSER_FREQUENCY = "ravd-single-confuser-frequency-v1"


def _argmax_other(overview, labels):
    """First class attaining the largest logit among the classes other than the label."""
    overview = np.array(overview, dtype=np.float64, copy=True)
    overview[np.arange(len(labels)), labels] = -np.inf
    return overview.argmax(-1)


def sampled_confusers(image_ids, labels, nominations, num_classes):
    """Draw each image's confuser from the other images' nomination counts, excluding its label.

    The draw for an image depends only on its ID, its label and the counts, so it does not
    change with row order.
    """
    nominations = np.asarray(nominations)
    labels = np.asarray(labels)
    counts = np.bincount(nominations, minlength=num_classes).astype(np.float64)
    drawn = np.empty(len(image_ids), dtype=np.int64)
    for i, (image_id, label, own) in enumerate(zip(image_ids, labels, nominations)):
        pool = counts.copy()
        pool[own] -= 1
        pool[label] = 0
        if pool.sum() <= 0:
            raise ValueError(f"no other image nominates a class other than the label of {image_id}")
        digest = hashlib.sha256(f"{SALT_CONFUSER_FREQUENCY}|{image_id}".encode("utf-8")).digest()
        rng = np.random.Generator(np.random.PCG64(int.from_bytes(digest[:16], "little")))
        drawn[i] = rng.choice(num_classes, p=pool / pool.sum())
    return drawn


def _edge_inputs(manifest, directory):
    """Training rows, oriented grid edges, OOF overview nominations and raw formal view logits."""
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
        nominated = overview.argmax(-1)
    with np.load(_checked_file(directory, "formal_view_logits.npz", report), allow_pickle=False) as formal:
        if not np.array_equal(ids, formal["image_ids"]):
            raise ValueError("formal target rows differ from the manifest")
        logits = formal["logits"]
        if logits.shape != shape or logits.dtype.kind != "f" or not np.isfinite(logits).all():
            raise ValueError("invalid formal view logits")
    return {"ids": ids, "labels": labels, "folds": folds, "classes": classes, "sizes": sizes,
            "j": j.numpy(), "k": k.numpy(), "valid": valid.numpy(), "nominated": nominated,
            "formal": logits, "metadata": {"kind": "edges", "manifest_sha256": report["split_manifest_sha256"],
                                           "teacher_report_sha256": file_sha256(directory / "teacher_report.json")}}


def _edge_labels(local, labels, confusers, j, k):
    """b_jk = (1 + sign(m_j - m_k)) / 2 with m the raw local margin of the label over the confuser."""
    images = np.arange(len(labels))
    margins = local[images, :, labels].astype(np.float64) - local[images, :, confusers].astype(np.float64)
    return 0.5 * (1 + np.sign(margins[:, j] - margins[:, k]))


def _write_edges(out, inputs, confusers, targets, valid, metadata, **extra):
    with atomic_output(out) as stream:
        np.savez(stream, image_ids=inputs["ids"], labels=inputs["labels"], confusers=confusers,
                 edge_targets=targets.astype("f4"), valid_edges=valid, oriented_sizes_wh=inputs["sizes"],
                 metadata=json.dumps(metadata), **extra)
    print(json.dumps(metadata), flush=True)


def edge_targets(manifest, directory, out, confusers="oof"):
    """Write overview nominations and raw formal-head crop comparisons in training order.

    confusers selects the nomination: the OOF overview head ("oof"), the formal overview head
    ("formal"), or a draw from the other images' OOF nomination counts ("oof_frequency").
    """
    if confusers not in CONFUSER_SOURCES:
        raise ValueError(f"unknown confuser source {confusers!r}")
    inputs = _edge_inputs(manifest, directory)
    ids, labels, logits, nominated = inputs["ids"], inputs["labels"], inputs["formal"], inputs["nominated"]
    if confusers == "formal":
        nominated = _argmax_other(logits[:, 0], labels)
    elif confusers == "oof_frequency":
        nominated = sampled_confusers(ids.tolist(), labels, nominated, inputs["classes"])
    targets = _edge_labels(logits[:, 1:], labels, nominated, inputs["j"], inputs["k"])
    metadata = dict(inputs["metadata"])
    if confusers != "oof":
        metadata["confuser_source"] = confusers
    _write_edges(out, inputs, nominated, targets, inputs["valid"], metadata)


SALT_DONOR = "ravd-single-cross-image-donor-v1"
DONOR_LABEL_SOURCE = "cross_image_donor"
CLASS_MEAN_LABEL_SOURCE = "class_mean_cross_fold"


def select_donors(image_ids, labels, folds):
    """Row index of each image's donor: a training image of the same label in another fold.

    Among the candidates, the donor has the smallest SHA-256 of 'salt|receiver ID|candidate ID',
    ties broken by candidate ID. The choice depends only on the IDs, labels and folds, so it does
    not change with row order.
    """
    image_ids = [str(i) for i in image_ids]
    labels, folds = np.asarray(labels), np.asarray(folds)
    if len(set(image_ids)) != len(image_ids) or labels.shape != folds.shape or len(labels) != len(image_ids):
        raise ValueError("expected unique image IDs with one label and one fold each")
    donors = np.empty(len(image_ids), dtype=np.int64)
    for i, receiver in enumerate(image_ids):
        candidates = np.flatnonzero((labels == labels[i]) & (folds != folds[i]))
        if not len(candidates):
            raise ValueError(f"no same-class training image in another fold for {receiver}")
        donors[i] = min(candidates, key=lambda c: (
            hashlib.sha256(f"{SALT_DONOR}|{receiver}|{image_ids[c]}".encode("utf-8")).hexdigest(), image_ids[c]))
    return donors


def ret_donor_targets(manifest, directory, out):
    """Index the donor's ten formal teacher logits by receiver training row."""
    rows, report = _training_rows(manifest, directory)
    ids = [row["image_id"] for row in rows]
    labels = [row["label"] for row in rows]
    donors = select_donors(ids, labels, [row["fold"] for row in rows])
    metadata = {"kind": "ret_donor", "salt": SALT_DONOR, "manifest_sha256": report["split_manifest_sha256"],
                "teacher_report_sha256": file_sha256(directory / "teacher_report.json")}
    with atomic_output(out) as stream:
        np.savez(stream, image_ids=ids, labels=labels, donor_rows=donors, metadata=json.dumps(metadata))
    print(json.dumps(metadata), flush=True)


def donor_targets(manifest, directory, out):
    """Write cross-image donor edge labels in the format of the edge table.

    Each image keeps its own label y and its OOF-nominated confuser c (the main edge table's); edge e
    takes b from the donor's raw formal-head local logits at the donor's edge e. valid_edges holds the
    edges that are valid in both the receiver and the donor; the receiver's own geometry is the one in
    oriented_sizes_wh.
    """
    inputs = _edge_inputs(manifest, directory)
    ids, labels, confusers = inputs["ids"], inputs["labels"], inputs["nominated"]
    donors = select_donors(ids.tolist(), labels, inputs["folds"])
    targets = _edge_labels(inputs["formal"][donors, 1:], labels, confusers, inputs["j"], inputs["k"])
    valid = inputs["valid"] & inputs["valid"][donors]
    metadata = {**inputs["metadata"], "label_source": DONOR_LABEL_SOURCE, "donor_salt": SALT_DONOR,
                "donor_rule": "same label, other training fold, smallest SHA-256 of salt|receiver|candidate"}
    _write_edges(out, inputs, confusers, targets, valid, metadata, donor_ids=ids[donors])


def crop_donor_targets(manifest, directory, out, *, fixed_tau: float | None = None, logit_source: str = "formal"):
    """Write cross-image donor crop region targets with the same format and temperature rule as crop_targets.

    Each training image keeps its own row identity and true label, and receives the nine calibrated
    regional probability distributions q_{d,j} of its same-class, cross-fold donor image d chosen by
    select_donors.
    """
    ids, labels, folds, logits, _, tau, comparison = _crop_inputs(
        manifest, directory, fixed_tau, logit_source=logit_source)
    donors = select_donors(ids.tolist(), labels, folds)
    probs = _crop_probs(logits, tau).astype("f4")
    metadata = {
        "kind": "crop_donor",
        "temperature_selection": comparison,
        "T": TEMPERATURE,
        "label_source": DONOR_LABEL_SOURCE,
        "donor_salt": SALT_DONOR,
        "donor_rule": "same label, other training fold, smallest SHA-256 of salt|receiver|candidate",
        "n_train": len(ids),
        "donor_match_failures": 0,
        "teacher_report_sha256": file_sha256(directory / "teacher_report.json"),
        "manifest_sha256": file_sha256(manifest),
    }
    if fixed_tau is not None:
        metadata["fixed_tau"] = float(fixed_tau)
    if logit_source == "oof":
        metadata["logit_source"] = logit_source
    with atomic_output(out) as stream:
        np.savez(
            stream,
            image_ids=ids,
            labels=labels,
            tau=tau[donors],
            region_targets=probs[donors],
            donor_ids=ids[donors],
            donor_rows=donors,
            metadata=json.dumps(metadata),
        )
    print(json.dumps(metadata), flush=True)
    return metadata


def compute_crop_class_mean(probs, labels, folds):
    """Pool all nine regions of same-class images outside each receiver's fold."""
    probs, labels, folds = np.asarray(probs), np.asarray(labels), np.asarray(folds)
    if probs.ndim != 3 or probs.shape[1] != N_LOCAL or min(probs.shape) == 0:
        raise ValueError("expected nonempty crop probabilities of shape (N, 9, C)")
    if labels.shape != (len(probs),) or folds.shape != labels.shape:
        raise ValueError("expected one label and one fold per crop probability row")
    if not np.isfinite(probs).all() or np.any(probs < 0):
        raise ValueError("crop probabilities must be finite and nonnegative")

    per_image = probs.mean(axis=1, dtype=np.float64)
    means = np.empty(per_image.shape, dtype=np.float32)
    counts = np.zeros(len(probs), dtype=np.int64)
    for label in np.unique(labels):
        rows = np.flatnonzero(labels == label)
        class_folds = folds[rows]
        for fold in np.unique(class_folds):
            own_fold = class_folds == fold
            donors = rows[~own_fold]
            if not len(donors):
                raise ValueError(f"no same-class training image in another fold for class {label}, fold {fold}")
            mean = per_image[donors].mean(axis=0)
            mass = mean.sum()
            if not np.isfinite(mass) or mass <= 0:
                raise ValueError("class-mean crop probabilities must have positive finite mass")
            means[rows[own_fold]] = mean / mass
            counts[rows[own_fold]] = len(donors)
    if np.any(counts == 0):
        raise ValueError("every row needs a class and fold with a cross-fold donor")
    return np.repeat(means[:, None, :], N_LOCAL, axis=1), counts


CLASS_MEAN_SALT = "ravd-class-mean-perm-v1"


def class_mean_permutation(classes, dataset, seed, y):
    """Return source-to-destination indices with only the true class fixed."""
    if classes < 3 or not 0 <= y < classes or type(seed) is not int or not dataset:
        raise ValueError("a non-target derangement needs a dataset, seed, valid label and at least 3 classes")
    key = f"{CLASS_MEAN_SALT}|{dataset}|{seed}|{y}".encode()
    rng = np.random.default_rng(int.from_bytes(hashlib.sha256(key).digest(), "big"))
    dest = np.arange(classes)
    other = np.delete(dest, y)
    while True:
        dest[other] = rng.permutation(other)
        if np.all(dest[other] != other):
            return dest


def transform_class_mean(means, labels, kind, dataset, seed=None):
    """Transform the shared distribution once per row, then broadcast to all regions."""
    labels = np.asarray(labels)
    q = means[:, 0]
    classes = q.shape[1]
    if labels.shape != (len(q),) or np.any((labels < 0) | (labels >= classes)) or classes < 2:
        raise ValueError("invalid class-mean labels or class count")
    if kind == "crop_class_mean_perm":
        result = np.empty_like(q)
        for y in np.unique(labels):
            dest = class_mean_permutation(classes, dataset, seed, y)
            rows = np.flatnonzero(labels == y)
            result[np.ix_(rows, dest)] = q[rows]
    elif kind == "crop_class_mean_flat" and seed is None:
        rows = np.arange(len(q))
        true = q[rows, labels]
        result = np.empty_like(q)
        result[:] = ((1.0 - true.astype(np.float64)) / (classes - 1))[:, None]
        result[rows, labels] = true
    else:
        raise ValueError("expected seeded perm or seed-independent flat")
    return np.repeat(result[:, None], N_LOCAL, axis=1)


def crop_class_mean_targets(manifest, directory, out, *, kind="crop_class_mean", seed=None):
    """Write cross-fold class means and each source image's temperature in training-row order."""
    return write_class_mean(out, class_mean_inputs(manifest, directory), kind, seed)


def class_mean_inputs(manifest, directory):
    """Compute the common cross-fold means once for a family of paired controls."""
    ids, labels, folds, logits, _, tau, comparison = _crop_inputs(manifest, directory, None, logit_source="formal")
    targets, counts = compute_crop_class_mean(_crop_probs(logits, tau), labels, folds)
    metadata = {
        "T": TEMPERATURE, "label_source": CLASS_MEAN_LABEL_SOURCE,
        "temperature_selection": comparison, "n_train": len(ids), "min_donor_count": int(counts.min()),
        "teacher_report_sha256": file_sha256(directory / "teacher_report.json"),
        "manifest_sha256": file_sha256(manifest),
    }
    return json.loads(manifest.read_bytes())["dataset"], ids, labels, tau, targets, counts, metadata


def write_class_mean(out, inputs, kind, seed=None):
    dataset, ids, labels, tau, targets, counts, common = inputs
    metadata = dict(common, kind=kind)
    if kind != "crop_class_mean":
        targets = transform_class_mean(targets, labels, kind, dataset, seed)
        metadata.update(dataset=dataset, salt=CLASS_MEAN_SALT, seed=seed)
    with atomic_output(out) as stream:
        np.savez(stream, image_ids=ids, labels=labels, tau=tau, region_targets=targets,
                 donor_counts=counts, metadata=json.dumps(metadata))
    print(json.dumps(metadata), flush=True)
    return metadata


def entropy_gate(probs, labels):
    """lambda = (1 - H(q)/log C) * min(1, exp(H(q)) q_y) per region, without renormalization."""
    probs = np.asarray(probs, dtype=np.float64)
    classes = probs.shape[-1]
    if classes < 2:
        raise ValueError("the entropy gate requires at least two classes")
    entropy = -xlogy(probs, probs).sum(-1)
    true = np.take_along_axis(probs, np.asarray(labels)[:, None, None], axis=-1)[..., 0]
    return (1 - entropy / np.log(classes)) * np.minimum(1.0, np.exp(entropy) * true)


def gate_targets(manifest, directory, out):
    """Write per-region entropy gates from OOF local logits at leave-one-fold-out local temperatures."""
    rows, report = _training_rows(manifest, directory)
    ids = np.asarray([row["image_id"] for row in rows])
    labels = np.asarray([row["label"] for row in rows])
    folds = np.asarray([row["fold"] for row in rows])
    metadata = json.loads(_checked_file(directory, "train_views.json", report).read_text())["meta"]
    if metadata["image_ids"] != ids.tolist() or metadata["labels"] != labels.tolist():
        raise ValueError("teacher cache and training rows differ")
    with np.load(_checked_file(directory, "oof_view_logits.npz", report), allow_pickle=False) as oof:
        if not np.array_equal(ids, oof["image_ids"]) or not np.array_equal(folds, oof["folds"]):
            raise ValueError("OOF rows differ from the manifest")
        local = oof["logits"][:, 1:].astype(np.float64)
    if local.ndim != 3 or local.shape[:2] != (len(rows), 9) or not np.isfinite(local).all():
        raise ValueError("invalid OOF local logits")
    tau = lofo_local_temperatures(local, labels, folds)
    gates = entropy_gate(softmax(local / tau[:, None, None], axis=-1), labels).astype("f4")
    metadata = {"kind": "gate", "manifest_sha256": file_sha256(manifest),
                "teacher_report_sha256": file_sha256(directory / "teacher_report.json"),
                "distribution": "OOF local logits / leave-one-fold-out local temperature, T = 1",
                "local_by_fold": [float(tau[folds == k][0]) for k in range(5)],
                "lambda_mean": float(gates.astype(np.float64).mean())}
    with atomic_output(out) as stream:
        np.savez(stream, image_ids=ids, labels=labels, gate_weights=gates, metadata=json.dumps(metadata))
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


def _last_block_input(encoder):
    """The module whose output enters the attention of the encoder's final transformer block."""
    blocks = [block for block in encoder.blocks.modules() if hasattr(block, "norm1")]
    if not blocks:
        raise ValueError("expected transformer blocks with norm1")
    return blocks[-1].norm1


def teacher_gradcam(encoder, pixels, weight, bias, classes, grid):
    """GradCAM of fixed classes of the linear head on CLS, at the input tokens of the final block.

    Channel weights are the patch-averaged gradients; the map is ReLU of their weighted sum over
    the last grid*grid tokens, returned with its CLS feature as (cams, cls).
    """
    store = {}
    handle = _last_block_input(encoder).register_forward_hook(lambda _m, _i, out: store.__setitem__("tokens", out))
    try:
        with torch.enable_grad():
            features = encoder.forward_features(pixels)
            cls = features["x_norm_clstoken"]
            logits = cls.to(weight.dtype) @ weight.T + bias
            score = logits.gather(1, classes[:, None]).sum()
            tokens = store["tokens"]
            gradient, = torch.autograd.grad(score, tokens)
    finally:
        handle.remove()
    patches, gradient = tokens[:, -grid * grid:].detach(), gradient[:, -grid * grid:]
    cams = (gradient.mean(1, keepdim=True) * patches).sum(-1).clamp_min(0)
    return cams.reshape(len(pixels), grid, grid), cls.detach()


def gradcam_targets(args):
    """One teacher pass over each training overview at 448 for explanation distillation targets."""
    from .train import apply_determinism

    rows, report = _training_rows(args.manifest, args.teacher_dir)
    ids = np.array([r["image_id"] for r in rows])
    labels = np.array([r["label"] for r in rows])
    if file_sha256(args.weights) != report["encoder_sha256"]:
        raise ValueError("DINOv2 checkpoint differs from the frozen teacher")
    with np.load(_checked_file(args.teacher_dir, "formal_head.npz", report)) as head:
        weight, bias = head["W"], head["b"]
    with np.load(_checked_file(args.teacher_dir, "formal_view_logits.npz", report), allow_pickle=False) as formal:
        if not np.array_equal(formal["image_ids"], ids):
            raise ValueError("formal target rows differ from the manifest")
        classes = formal["logits"][:, 0].argmax(-1)
    cache, _ = teacher.load_cache(_checked_file(args.teacher_dir, "train_views.npz", report), ids.tolist())
    overview_cls = cache["features"][:, 0]
    apply_determinism(args.device)
    encoder = teacher.load_dinov2_vitb14(args.hub_dir, args.weights).to(args.device).eval()
    head_w = torch.as_tensor(weight, dtype=torch.float64, device=args.device)
    head_b = torch.as_tensor(bias, dtype=torch.float64, device=args.device)
    loader = DataLoader(_OverviewDataset(rows, args.image_root), batch_size=args.batch_size,
                        num_workers=args.num_workers, shuffle=False)
    chunks = []
    offset = 0
    max_cls_error = 0.
    for pixels, _ in loader:
        batch_classes = torch.as_tensor(classes[offset:offset + len(pixels)], device=args.device)
        cams, cls = teacher_gradcam(encoder, pixels.to(args.device), head_w, head_b, batch_classes, 32)
        cls = cls.cpu().numpy()
        reference = overview_cls[offset:offset + len(cls)]
        max_cls_error = max(max_cls_error, float(np.abs(cls - reference).max()))
        if not np.allclose(cls, reference, rtol=1e-3, atol=3e-4):
            raise ValueError(f"overview CLS differs from the frozen aligned cache (max {max_cls_error})")
        chunks.append(cams.cpu().numpy().astype("f4"))
        offset += len(cls)
        if len(chunks) % 40 == 0:
            print(f"{offset}/{len(rows)}", flush=True)
    metadata = {"kind": "gradcam", "manifest_sha256": file_sha256(args.manifest),
                "teacher_report_sha256": file_sha256(args.teacher_dir / "teacher_report.json"),
                "encoder_sha256": report["encoder_sha256"], "max_abs_overview_cls_error": max_cls_error,
                "explained_class": "argmax of the formal overview logits",
                "layer": "input tokens of the final block, 32 x 32 patch grid"}
    with atomic_output(args.out) as stream:
        np.savez(stream, image_ids=ids, labels=labels, classes=classes.astype(np.int64),
                 cams=np.concatenate(chunks), metadata=json.dumps(metadata))
    print(json.dumps(metadata), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="kind", required=True)
    parsers = {name: commands.add_parser(name) for name in
               ("crop", "crop_donor", "crop_class_mean", "crop_class_mean_perm", "crop_class_mean_flat",
                "patch", "edges", "donor", "gate", "gradcam", "ret_donor")}
    for cmd in parsers.values():
        for key in ("manifest", "teacher-dir", "out"):
            cmd.add_argument("--" + key, type=Path, required=True)
    for cmd in (parsers["crop"], parsers["crop_donor"]):
        cmd.add_argument("--fixed-tau", type=float, default=None)
        cmd.add_argument("--logit-source", choices=CROP_LOGIT_SOURCES, default="formal")
    parsers["crop_class_mean_perm"].add_argument("--seed", type=int, required=True)
    parsers["edges"].add_argument("--confusers", choices=CONFUSER_SOURCES, default="oof")
    patch, gradcam = parsers["patch"], parsers["gradcam"]
    for key in ("image-root", "hub-dir", "weights", "crop-targets"):
        patch.add_argument("--" + key, type=Path, required=True)
    for key in ("image-root", "hub-dir", "weights"):
        gradcam.add_argument("--" + key, type=Path, required=True)
    for cmd in (patch, gradcam):
        cmd.add_argument("--batch-size", type=int, default=12)
        cmd.add_argument("--num-workers", type=int, default=4)
        cmd.add_argument("--device", default="cuda:0")
    args = parser.parse_args()
    if args.out.exists():
        parser.error(f"output exists: {args.out}")
    if args.kind == "crop":
        crop_targets(args.manifest, args.teacher_dir, args.out, fixed_tau=args.fixed_tau,
                     logit_source=args.logit_source)
    elif args.kind == "crop_donor":
        crop_donor_targets(args.manifest, args.teacher_dir, args.out, fixed_tau=args.fixed_tau,
                           logit_source=args.logit_source)
    elif args.kind in ("crop_class_mean", "crop_class_mean_perm", "crop_class_mean_flat"):
        crop_class_mean_targets(args.manifest, args.teacher_dir, args.out, kind=args.kind,
                                seed=getattr(args, "seed", None))
    elif args.kind == "edges":
        edge_targets(args.manifest, args.teacher_dir, args.out, args.confusers)
    elif args.kind == "donor":
        donor_targets(args.manifest, args.teacher_dir, args.out)
    elif args.kind == "ret_donor":
        ret_donor_targets(args.manifest, args.teacher_dir, args.out)
    elif args.kind == "gate":
        gate_targets(args.manifest, args.teacher_dir, args.out)
    elif args.kind == "gradcam":
        gradcam_targets(args)
    else:
        patch_targets(args)


if __name__ == "__main__":
    main()
