"""Frozen linear classifiers, out-of-fold teacher scores and feature caches for RAVD."""
from __future__ import annotations

from collections.abc import Callable, Iterable, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
import fcntl
import hashlib
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from scipy.optimize import minimize
from scipy.special import log_softmax
import torch

from . import weights
from .views import PREPROCESSING_ID, preprocessing_id


LAMBDA_GRID = (1e-6, 1e-5, 1e-4, 1e-3, 1e-2, 1e-1, 1.0)
_LBFGS_OPTIONS = {"maxiter": 2000, "maxfun": 10000, "ftol": 1e-12, "gtol": 1e-7, "maxls": 50}
_FOLDS = range(5)


def _labeled_features(features, labels, num_classes):
    features = np.asarray(features, dtype=np.float64)
    labels = np.asarray(labels)
    if features.ndim != 2 or not all(features.shape) or not np.isfinite(features).all():
        raise ValueError("features must be a nonempty, finite (N, D) matrix")
    if labels.shape != (len(features),) or labels.dtype.kind not in "iu":
        raise ValueError("labels must contain one integer class index per feature row")
    if num_classes < 1 or np.any(labels < 0) or np.any(labels >= num_classes):
        raise ValueError("labels must be in [0, num_classes)")
    return features, labels.astype(np.intp, copy=False)


def fit_linear_head(features, labels, num_classes: int, lam: float) -> tuple[np.ndarray, np.ndarray, dict]:
    """Fit the zero-start penalized softmax head. Only W is regularized."""
    features, labels = _labeled_features(features, labels, num_classes)
    if not np.isfinite(lam) or lam < 0:
        raise ValueError("lam must be finite and nonnegative")
    n, dim = features.shape
    n_weights = num_classes * dim
    rows = np.arange(n)

    def objective(params):
        W = params[:n_weights].reshape(num_classes, dim)
        b = params[n_weights:]
        log_p = log_softmax(features @ W.T + b, axis=1)
        loss = -log_p[rows, labels].mean() + (lam / 2) * np.sum(W * W)
        residual = np.exp(log_p)
        residual[rows, labels] -= 1
        residual /= n
        grad_W = residual.T @ features + lam * W
        grad_b = residual.sum(axis=0)
        return loss, np.concatenate((grad_W.ravel(), grad_b))

    def run(start):
        return minimize(objective, start, method="L-BFGS-B", jac=True, options=_LBFGS_OPTIONS)

    # Frozen Flowers rule: a fit stopped by the iteration/evaluation limit (L-BFGS-B
    # status 1) receives exactly one same-budget continuation from its last point;
    # any other failure, or a second failure, is an error.
    result = run(np.zeros(n_weights + num_classes, dtype=np.float64))
    first_message = None
    if not result.success and getattr(result, "status", None) == 1:
        first_message = str(result.message)
        result = run(result.x)
    if not result.success:
        raise RuntimeError(f"linear head fit failed: {result.message}")
    info = {"nit": int(result.nit), "nfev": int(result.nfev),
            "objective": float(result.fun), "message": str(result.message),
            "continued": first_message is not None, "first_attempt_message": first_message}
    return result.x[:n_weights].reshape(num_classes, dim), result.x[n_weights:], info


def head_logits(features, W, b) -> np.ndarray:
    """Apply the float64 head along the final feature axis."""
    features = np.asarray(features, dtype=np.float64)
    W = np.asarray(W, dtype=np.float64)
    b = np.asarray(b, dtype=np.float64)
    if W.ndim != 2 or b.shape != (W.shape[0],) or features.shape[-1:] != W.shape[1:]:
        raise ValueError("expected features (..., D), W (C, D) and b (C,)")
    return features @ W.T + b


def select_lambda(train_feats, train_labels, val_feats, val_labels,
                  num_classes: int, grid=LAMBDA_GRID) -> tuple[float, tuple[np.ndarray, np.ndarray], list[dict]]:
    """Return (lambda, (W, b), rows in grid order). Macro recall uses supported classes."""
    val_feats, val_labels = _labeled_features(val_feats, val_labels, num_classes)
    val_rows = np.arange(len(val_labels))
    support = np.bincount(val_labels, minlength=num_classes)
    present = support > 0
    table = []
    best_key = None
    for lam in grid:
        lam = float(lam)
        W, b, _ = fit_linear_head(train_feats, train_labels, num_classes, lam)
        logits = head_logits(val_feats, W, b)
        matched = logits.argmax(axis=1) == val_labels
        correct = int(matched.sum())
        hits = np.bincount(val_labels[matched], minlength=num_classes)
        nll = float(-log_softmax(logits, axis=1)[val_rows, val_labels].mean())
        table.append({"lambda": lam, "correct": correct, "accuracy": correct / len(val_labels),
                      "macro_recall": float((hits[present] / support[present]).mean()), "nll": nll})
        key = (correct, -nll, lam)
        if best_key is None or key > best_key:
            best_key, best_head = key, (W, b)
    if best_key is None:
        raise ValueError("lambda grid must contain at least one candidate")
    return best_key[2], best_head, table


def _fold_vector(folds):
    folds = np.asarray(folds)
    if (folds.ndim != 1 or folds.dtype.kind not in "iu"
            or not np.array_equal(np.unique(folds), _FOLDS)):
        raise ValueError("folds must be an integer vector containing all five folds 0..4")
    return folds


def _ordered_heads(heads, folds=None):
    """Return one head per scoring fold, checking its training rows when folds are supplied."""
    ordered = sorted(heads, key=lambda head: head["fold"])
    if [head["fold"] for head in ordered] != list(_FOLDS):
        raise AssertionError("each scoring fold 0..4 must have exactly one head")
    if folds is not None:
        for k, head in enumerate(ordered):
            indices = np.asarray(sorted(head["train_indices"]))
            if indices.dtype.kind not in "iu" or not np.array_equal(indices, np.flatnonzero(folds != k)):
                raise AssertionError(f"training indices must be the complement of scoring fold {k}")
    return ordered


def cross_fit_heads(features, labels, folds, num_classes: int, lam: float) -> list[dict]:
    """Fit on the other four folds and calibrate on this fold's global center crops."""
    features, labels = _labeled_features(features, labels, num_classes)
    folds = _fold_vector(folds)
    if len(folds) != len(features):
        raise ValueError("folds and features must have the same number of rows")
    heads = []
    for k in _FOLDS:
        held_out = folds == k
        train_indices = np.flatnonzero(~held_out)
        W, b, _ = fit_linear_head(features[train_indices], labels[train_indices], num_classes, lam)
        tau = weights.fit_temperature(head_logits(features[held_out], W, b), labels[held_out])
        heads.append({"fold": k, "train_indices": train_indices, "W": W, "b": b, "tau": tau})
    assert_cross_fit_disjoint(heads, folds)
    return heads


def assert_cross_fit_disjoint(heads, folds) -> None:
    """Verify five nonempty scoring folds and their exact complementary training row sets."""
    _ordered_heads(heads, _fold_vector(folds))


def _temperatures(ordered_heads):
    tau = np.asarray([head["tau"] for head in ordered_heads], dtype=np.float64)
    if tau.shape != (len(_FOLDS),) or not np.isfinite(tau).all() or np.any(tau <= 0):
        raise ValueError("each head must have one positive finite temperature")
    return tau


def out_of_fold_view_logits(view_features, folds, heads) -> tuple[np.ndarray, np.ndarray]:
    """Score the complete training manifest in input order. Return raw logits and per-image tau."""
    folds = _fold_vector(folds)
    features = np.asarray(view_features)
    if features.ndim != 3 or features.shape[:2] != (len(folds), 10):
        raise ValueError("view_features must have shape (N, 10, D) aligned with folds")
    ordered = _ordered_heads(heads, folds)
    classes = len(ordered[0]["b"])
    logits = np.empty((len(folds), 10, classes), dtype=np.float64)
    for k, head in enumerate(ordered):
        if len(head["b"]) != classes:
            raise ValueError("all scoring heads must have the same class count")
        held_out = folds == k
        logits[held_out] = head_logits(features[held_out], head["W"], head["b"])
    return logits, _temperatures(ordered)[folds]


def formal_raw_temperature(heads) -> float:
    """Arithmetic mean of the five fold temperatures used for Wraw."""
    return float(_temperatures(_ordered_heads(heads)).mean())


def fold_accuracy_gap(heads, formal_W, formal_b, val_feats, val_labels) -> np.ndarray:
    """Top-1 accuracy of head k minus formal accuracy, in fractions, indexed by k."""
    val_feats, val_labels = _labeled_features(val_feats, val_labels, len(formal_b))

    def accuracy(W, b):
        if len(b) != len(formal_b):
            raise ValueError("validation heads must share the formal class count")
        return (head_logits(val_feats, W, b).argmax(axis=1) == val_labels).mean()

    formal = accuracy(formal_W, formal_b)
    return np.array([accuracy(h["W"], h["b"]) - formal for h in _ordered_heads(heads)])


@torch.inference_mode()
def extract_cls_features(encoder: torch.nn.Module, batches: Iterable[torch.Tensor],
                         device: str | torch.device) -> np.ndarray:
    """Extract ordered, unscaled CLS rows from batches of input tensors."""
    encoder.to(device).eval()
    chunks = []
    for x in batches:
        if not isinstance(x, torch.Tensor):
            raise TypeError("each batch must be an input tensor")
        cls = encoder.forward_features(x.to(device))["x_norm_clstoken"]
        if cls.ndim != 2 or cls.shape[0] != x.shape[0]:
            raise ValueError("x_norm_clstoken must have shape (batch_size, D)")
        chunks.append(cls.to(device="cpu", dtype=torch.float32, copy=True).numpy())
    if not chunks:
        raise ValueError("cannot determine CLS dimension from an empty batch iterable")
    return np.concatenate(chunks, axis=0)


def load_dinov2_vitb14(hub_dir: str | Path, weights_path: str | Path) -> torch.nn.Module:
    encoder = torch.hub.load(os.fspath(hub_dir), "dinov2_vitb14", source="local", pretrained=False)
    encoder.load_state_dict(torch.load(weights_path, map_location="cpu"), strict=True)
    return encoder


class TorchvisionViTCLS(torch.nn.Module):
    """Expose the torchvision encoder's final class token for feature extraction."""

    def __init__(self, model: torch.nn.Module):
        super().__init__()
        self.model = model

    def forward_features(self, x: torch.Tensor) -> dict[str, torch.Tensor]:
        patches = self.model._process_input(x)
        cls = self.model.class_token.expand(patches.shape[0], -1, -1)
        encoded = self.model.encoder(torch.cat((cls, patches), dim=1))
        return {"x_norm_clstoken": encoded[:, 0]}


def load_tv_vit_b16(weights_path: str | Path) -> TorchvisionViTCLS:
    """Load the local IMAGENET1K_V1 state dict, vit_b_16-c867db91.pth."""
    try:
        import torchvision
    except ImportError as exc:
        raise ImportError("tv_vit_b16 requires torchvision with models.vit_b_16") from exc

    model = torchvision.models.vit_b_16(weights=None)
    model.load_state_dict(torch.load(weights_path, map_location="cpu"), strict=True)
    assert model.image_size == 224, f"tv_vit_b16 requires image_size 224, got {model.image_size}"
    return TorchvisionViTCLS(model)


@dataclass(frozen=True)
class TeacherSpec:
    size: int
    requires_hub_dir: bool
    load: Callable[[Path | None, Path], torch.nn.Module]


TEACHERS = {
    "dinov2_vitb14": TeacherSpec(448, requires_hub_dir=True,
                                 load=lambda hub_dir, weights_path: load_dinov2_vitb14(hub_dir, weights_path)),
    "tv_vit_b16": TeacherSpec(224, requires_hub_dir=False,
                              load=lambda _hub_dir, weights_path: load_tv_vit_b16(weights_path)),
}


_CACHE_FIELDS = {
    "dataset", "image_ids", "labels", "class_order_sha256", "preprocessing_id", "view_boxes",
    "oriented_sizes", "encoder_sha256", "head_sha256", "split_manifest_sha256", "code_sha256",
}


def _check_cache_meta(meta):
    if meta.get("split") not in ("train", "val"):
        raise ValueError("teacher cache split must be train or val")
    missing = _CACHE_FIELDS.difference(meta)
    if missing:
        raise ValueError(f"missing teacher cache metadata: {', '.join(sorted(missing))}")
    ids = meta["image_ids"]
    if isinstance(ids, (str, bytes)) or len(set(ids)) != len(ids):
        raise ValueError("image_ids must be a sequence of unique image IDs")
    for key in ("labels", "view_boxes", "oriented_sizes"):
        if len(meta[key]) != len(ids):
            raise ValueError(f"{key} must contain one entry per image ID")


def _numpy_json(value):
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, np.generic):
        return value.item()
    raise TypeError(f"{type(value).__name__} is not JSON serializable")


def _array_spec(array):
    return {"shape": list(array.shape), "dtype": str(array.dtype)}


@contextmanager
def _cache_lock(directory, mode):
    """Coordinate publication and opening of the NPZ/JSON pair in this directory."""
    fd = os.open(directory, os.O_RDONLY)
    try:
        fcntl.flock(fd, mode)
        yield
    finally:
        os.close(fd)


def save_cache(path_npz: str | Path, arrays: dict, meta: dict) -> None:
    """Write an uncompressed NPZ and a UTF-8 JSON sidecar (npz_sha256, arrays, meta).

    Supply dataset, split, ordered image_ids, labels, view_boxes and oriented_sizes (W, H),
    class_order_sha256, encoder_sha256, head_sha256, split_manifest_sha256 and code_sha256
    (file-to-digest mapping). The preprocessing_id field identifies the views recipe.
    """
    meta = {"preprocessing_id": PREPROCESSING_ID, **meta}
    _check_cache_meta(meta)
    recipe = meta["preprocessing_id"]
    if not isinstance(recipe, str) or recipe not in (preprocessing_id(spec.size) for spec in TEACHERS.values()):
        raise ValueError("preprocessing_id does not match the teacher view recipe")
    path = Path(path_npz)
    if path.suffix != ".npz":
        raise ValueError("cache path must end in .npz")
    sidecar = path.with_suffix(".json")
    arrays = {name: np.asarray(array) for name, array in arrays.items()}
    if any(array.dtype.hasobject for array in arrays.values()):
        raise ValueError("object arrays cannot be stored in a teacher cache")

    path.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=path.parent) as directory:
        staged_npz = Path(directory) / "arrays.npz"
        staged_json = Path(directory) / "meta.json"
        np.savez(staged_npz, **arrays)
        with staged_npz.open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
        manifest = {"npz_sha256": digest, "arrays": {k: _array_spec(v) for k, v in arrays.items()},
                    "meta": meta}
        staged_json.write_text(json.dumps(manifest, default=_numpy_json, ensure_ascii=False,
                                          allow_nan=False, sort_keys=True), encoding="utf-8")
        with _cache_lock(path.parent, fcntl.LOCK_EX):
            previous_json = Path(directory) / "previous.json"
            if sidecar.exists():
                previous_json.hardlink_to(sidecar)
            staged_json.replace(sidecar)
            try:
                staged_npz.replace(path)
            except OSError:
                if previous_json.exists():
                    previous_json.replace(sidecar)
                else:
                    sidecar.unlink()
                raise


def load_cache(path_npz: str | Path, expected_image_ids: Sequence | None = None) -> tuple[dict, dict]:
    """Verify the archive and its exact array inventory. Return (arrays, caller metadata)."""
    path = Path(path_npz)
    with _cache_lock(path.parent, fcntl.LOCK_SH):
        manifest = json.loads(path.with_suffix(".json").read_text(encoding="utf-8"))
        stream = path.open("rb")
    with stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != manifest["npz_sha256"]:
            raise ValueError("teacher cache NPZ SHA256 mismatch")
        meta = manifest["meta"]
        _check_cache_meta(meta)
        if expected_image_ids is not None and list(expected_image_ids) != meta["image_ids"]:
            raise ValueError("teacher cache image_ids differ in identity or order")
        stream.seek(0)
        with np.load(stream, allow_pickle=False) as archive:
            specs = manifest["arrays"]
            if sorted(archive.files) != sorted(specs):
                raise ValueError("teacher cache array names differ from the manifest")
            arrays = {}
            for name in archive.files:
                array = archive[name]
                if _array_spec(array) != specs[name]:
                    raise ValueError(f"teacher cache shape or dtype mismatch for {name}")
                arrays[name] = array
    return arrays, meta
