"""Compare formal teacher crop ordering with whole-image responses to pixel interventions."""
from __future__ import annotations

import argparse
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import time

import numpy as np
from scipy.ndimage import gaussian_filter
from scipy.special import softmax
import torch

from . import perms, teacher, views
from .data.dataset import file_sha256
from .evaluate import write_json, write_predictions
from .train import apply_determinism


SAMPLES = {"cub": (200, 1), "aircraft": (100, 2)}
SAMPLE_SALT = "20261204"
SHUFFLE_SALT = "ravd-pixel-precheck-edges-v1"
N_BOOT = 20_000
BOOT_SEED = 20270104
TEACHER_SIZE = teacher.TEACHERS["dinov2_vitb14"].size
FILLS = ("mean", "blur")
# One-based local view IDs match the ten-view cache, whose overview is column zero.
EDGES = np.asarray([(j, j + 1) for j in (1, 2, 4, 5, 7, 8)] +
                   [(j, j + 3) for j in range(1, 7)], dtype=np.int64)


def _json_sha(value):
    data = json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(data).hexdigest()


def select_validation(manifest):
    dataset = manifest["dataset"]
    if (manifest.get("schema") != "ravd_split_manifest_v1" or dataset not in SAMPLES
            or manifest.get("scope") != "development" or manifest.get("test_sealed") is not True
            or any(row["split"] not in ("train", "val") for row in manifest["records"])):
        raise ValueError("expected a sealed CUB or Aircraft development manifest")
    classes, per_class = SAMPLES[dataset]
    if len(manifest["class_names"]) != classes:
        raise ValueError("unexpected class count in the development manifest")
    val = [row for row in manifest["records"] if row["split"] == "val"]
    groups = [[] for _ in range(classes)]
    seen = set()
    for index, row in enumerate(val):
        y, ident = row["label"], row["image_id"]
        if type(y) is not int or not 0 <= y < classes or not isinstance(ident, str) or ident in seen:
            raise ValueError("invalid or repeated validation image ID or invalid class")
        seen.add(ident)
        rank = hashlib.sha256(f"{SAMPLE_SALT}|{ident}".encode("utf-8")).hexdigest()
        groups[y].append({**row, "val_index": index, "sample_sha256": rank})
    if any(len(group) < per_class for group in groups):
        raise ValueError("insufficient validation images for the frozen per-class sample")
    selected = [row for group in groups
                for row in sorted(group, key=lambda r: (r["sample_sha256"], r["image_id"]))[:per_class]]
    return val, selected


def exclusive_boxes(boxes):
    """Return the portions exclusive to each endpoint, as half-open source rectangles."""
    strips = []
    for edge, (j, k) in enumerate(EDGES):
        left, top, right, bottom = boxes[j]
        x, y, end_x, end_y = boxes[k]
        if edge < 6:
            strips.append(((left, top, x, bottom), (right, y, end_x, end_y)))
        else:
            strips.append(((left, top, right, y), (x, bottom, end_x, end_y)))
    return np.asarray(strips, dtype=np.int64)


def mismatch_indices(image_id):
    """Source edge for each output edge, using one fixed six-cycle per orientation."""
    mapping = np.empty(len(EDGES), dtype=np.int64)
    for start, direction in ((0, "right"), (6, "down")):
        salt = f"{SHUFFLE_SALT}|{direction}"
        order = sorted(range(6), key=lambda i: (perms.sort_key(salt, image_id, i + 1), i))
        cycle = np.asarray(order) + start
        mapping[cycle] = np.roll(cycle, -1)
    return mapping


def nominate(overview, labels, fold_w, fold_b, tau):
    """Average the five separately calibrated overview probability vectors."""
    folds = [softmax(teacher.head_logits(overview, w, b) / t, axis=1)
             for w, b, t in zip(fold_w, fold_b, tau)]
    probabilities = np.stack(folds, axis=1)
    means = probabilities.mean(axis=1)
    means[np.arange(len(labels)), labels] = -np.inf
    return means.argmax(axis=1), probabilities


@dataclass
class Inputs:
    dataset: str
    rows: list
    sources: dict
    raw: dict
    formal_w: np.ndarray
    formal_b: np.ndarray


def load_inputs(manifest_path, directory, encoder_sha256):
    """Verify the frozen head and validation feature artifacts before selecting targets."""
    directory = Path(directory)
    report = json.loads((directory / "teacher_report.json").read_bytes())
    sources = {"teacher_report.json": file_sha256(directory / "teacher_report.json"),
               "manifest": file_sha256(manifest_path), "encoder": encoder_sha256}
    if (sources["manifest"] != report["split_manifest_sha256"]
            or encoder_sha256 != report["encoder_sha256"]):
        raise ValueError("manifest or encoder SHA256 differs from the fitted teacher report")
    manifest = json.loads(Path(manifest_path).read_bytes())
    val, rows = select_validation(manifest)
    for name in ("formal_head.npz", "oof_heads.npz", "val_views.json"):
        sources[name] = file_sha256(directory / name)
        if sources[name] != report["artifact_sha256"][name]:
            raise ValueError(f"{name}: SHA256 differs from the fitted teacher report")
    sidecar = json.loads((directory / "val_views.json").read_bytes())
    sources["val_views.npz"] = sidecar["npz_sha256"]
    if sources["val_views.npz"] != report["artifact_sha256"]["val_views.npz"]:
        raise ValueError("val_views.npz: SHA256 differs from the fitted teacher report")
    arrays, meta = teacher.load_cache(directory / "val_views.npz", [row["image_id"] for row in val])
    expected = {"split": "val", "dataset": manifest["dataset"], "labels": [r["label"] for r in val],
                "encoder_sha256": encoder_sha256, "split_manifest_sha256": sources["manifest"],
                "class_order_sha256": _json_sha(manifest["class_names"]),
                "preprocessing_id": views.preprocessing_id(TEACHER_SIZE)}
    if any(meta[k] != value for k, value in expected.items()):
        raise ValueError("validation view cache provenance differs from the development manifest or teacher")
    indices = [row["val_index"] for row in rows]
    classes, dim = len(manifest["class_names"]), report["D"]
    features = arrays["features"]
    if (features.shape != (len(val), 10, dim) or features.dtype != np.float32
            or report["C"] != classes):
        raise ValueError("unexpected validation feature or head dimensions")
    features = features[indices]
    with np.load(directory / "formal_head.npz", allow_pickle=False) as head:
        w, b = head["W"], head["b"]
    with np.load(directory / "oof_heads.npz", allow_pickle=False) as folds:
        fold_w, fold_b, tau = folds["W"], folds["b"], folds["tau"]
    if (w.shape != (classes, dim) or b.shape != (classes,) or fold_w.shape != (5, classes, dim)
            or fold_b.shape != (5, classes) or tau.shape != (5,) or np.any(tau <= 0)
            or not all(np.isfinite(v).all() for v in (features, w, b, fold_w, fold_b, tau))):
        raise ValueError("invalid selected validation features, formal head or calibrated fold heads")
    labels = np.asarray([r["label"] for r in rows])
    confusers, probabilities = nominate(features[:, 0], labels, fold_w, fold_b, tau)
    logits = teacher.head_logits(features.reshape(-1, dim), w, b).reshape(len(rows), 10, classes)
    images = np.arange(len(rows))
    margins = logits[images, :, labels] - logits[images, :, confusers]
    sizes = [meta["oriented_sizes"][i] for i in indices]
    boxes = np.asarray([views.grid_boxes(*size) for size in sizes])
    if not np.array_equal(boxes, [meta["view_boxes"][i] for i in indices]):
        raise ValueError("validation cache boxes differ from the oriented half-open grid")
    strips = np.stack([exclusive_boxes(grid) for grid in boxes])
    areas = (strips[..., 2:] - strips[..., :2]).prod(axis=-1)
    raw = {"image_ids": np.asarray([r["image_id"] for r in rows]), "labels": labels,
           "oriented_sizes_wh": np.asarray(sizes), "view_boxes_xyxy": boxes,
           "edge_views": EDGES, "strip_boxes_xyxy": strips, "area_pixels": areas,
           "valid_edges": (areas > 0).all(axis=-1), "confusers": confusers, "fold_tau": tau,
           "fold_overview_probabilities": probabilities, "formal_view_margins": margins,
           "mismatch_edge_indices": np.stack([mismatch_indices(r["image_id"]) for r in rows])}
    return Inputs(manifest["dataset"], rows, sources, raw, w, b)


def _blur(pixels):
    sigma = 0.05 * min(pixels.shape[-2:])
    return torch.from_numpy(gaussian_filter(pixels.numpy(), sigma=(0., sigma, sigma),
                                            mode="reflect", truncate=4.0))


def _prepare_image(root, row, boxes, strips, valid):
    """Replace original-size strips before resizing each full overview for DINOv2."""
    path = (root / row["path"]).resolve()
    if root not in path.parents or file_sha256(path) != row["file_sha256"]:
        raise ValueError(f"{row['image_id']}: validation image path or SHA256 mismatch")
    with views.load_oriented_rgb(path) as image:
        if tuple(boxes[0]) != (0, 0, *image.size):
            raise ValueError(f"{row['image_id']}: oriented image dimensions differ from the cache")
        pixels = views.to_float_tensor(image).contiguous()
    mean = pixels.mean(dim=(1, 2), keepdim=True)
    blurred = _blur(pixels)
    working = pixels.clone()
    prepared = torch.empty((len(FILLS) * 2 * int(valid.sum()), 3, TEACHER_SIZE, TEACHER_SIZE),
                           dtype=torch.float32)
    index = 0
    for replacement in (mean.expand_as(pixels), blurred):
        for sides in strips[valid]:
            for left, top, right, bottom in sides:
                region = (slice(None), slice(top, bottom), slice(left, right))
                working[region] = replacement[region]
                prepared[index] = views.normalize(views.direct_view(working, boxes[0], TEACHER_SIZE))
                working[region] = pixels[region]
                index += 1
    return prepared, mean.flatten().numpy()


def _prepared_images(inputs, root, num_workers):
    def prepare(i):
        return _prepare_image(root, inputs.rows[i], inputs.raw["view_boxes_xyxy"][i],
                              inputs.raw["strip_boxes_xyxy"][i], inputs.raw["valid_edges"][i])

    indices = iter(range(len(inputs.rows)))
    if not num_workers:
        yield from map(prepare, indices)
        return
    # At most num_workers complete photographs are pending, including the next one consumed.
    with ThreadPoolExecutor(max_workers=num_workers) as pool:
        pending = deque()
        for _ in range(min(num_workers, len(inputs.rows))):
            pending.append(pool.submit(prepare, next(indices)))
        while pending:
            yield pending.popleft().result()
            i = next(indices, None)
            if i is not None:
                pending.append(pool.submit(prepare, i))


@torch.inference_mode()
def _score_interventions(inputs, root, encoder, device, batch_size, num_workers):
    raw = inputs.raw
    encoder = encoder.to(device=device, dtype=torch.float32).eval().requires_grad_(False)
    masked = np.full((len(inputs.rows), len(FILLS), len(EDGES), 2), np.nan)
    means = np.empty((len(inputs.rows), 3), dtype=np.float32)
    start, encoded, calls = time.monotonic(), 0, 0
    images = _prepared_images(inputs, Path(root).resolve(), num_workers)
    for i, (pixels, mean) in enumerate(images):
        means[i] = mean
        valid = raw["valid_edges"][i]
        classes = [raw["labels"][i], raw["confusers"][i]]
        logits = []
        for batch in pixels.split(batch_size) if len(pixels) else ():
            cls = encoder.forward_features(batch.to(device))["x_norm_clstoken"]
            if cls.shape != (len(batch), inputs.formal_w.shape[1]) or cls.dtype != torch.float32:
                raise ValueError("DINOv2 must return one FP32 CLS token per intervention")
            logits.append(teacher.head_logits(cls.cpu().numpy(), inputs.formal_w[classes],
                                              inputs.formal_b[classes]))
            encoded += len(batch)
            calls += 1
        if logits:
            two = np.concatenate(logits)
            if not np.isfinite(two).all():
                raise FloatingPointError(f"{inputs.rows[i]['image_id']}: nonfinite intervention logits")
            masked[i][:, valid, :] = (two[:, 0] - two[:, 1]).reshape(len(FILLS), -1, 2)
        if i == 0 or (i + 1) % 10 == 0 or i + 1 == len(inputs.rows):
            print(f"{inputs.dataset}: {i + 1}/{len(inputs.rows)} validation images, "
                  f"{encoded} masked overviews, {calls} encoder batches, {time.monotonic()-start:.1f}s",
                  flush=True)
    raw.update(masked_margins=masked, image_mean_rgb01=means)
    return {"masked_overviews": encoded, "encoder_batches": calls, "wall_seconds": time.monotonic() - start}


def score_agreements(raw):
    """Calculate area-normalized drops and paired signed agreement for each valid edge."""
    valid = raw["valid_edges"]
    areas = raw["area_pixels"] / raw["oriented_sizes_wh"].prod(axis=1)[:, None, None]
    margins = raw["formal_view_margins"]
    original_sign = np.sign(margins[:, EDGES[:, 0]] - margins[:, EDGES[:, 1]])
    mismatch = np.take_along_axis(original_sign, raw["mismatch_edge_indices"], axis=1)
    drops = np.full_like(raw["masked_margins"], np.nan)
    np.divide(margins[:, 0, None, None, None] - raw["masked_margins"], areas[:, None],
              out=drops, where=valid[:, None, :, None])
    response_sign = np.sign(drops[..., 0] - drops[..., 1])
    raw.update(drop_per_area_fraction=drops, original_edge_signs=original_sign,
               intervention_edge_signs=response_sign,
               matched_agreement=(1. + response_sign * original_sign[:, None]) / 2.,
               deranged_agreement=(1. + response_sign * mismatch[:, None]) / 2.)


def summarize(raw, dataset):
    valid = raw["valid_edges"]
    n = valid.sum(axis=1)
    keep = n > 0
    scores = np.stack((raw["matched_agreement"], raw["deranged_agreement"]), axis=-1)
    per_image = np.nansum(scores[keep], axis=2) / n[keep, None, None]
    # Both fills use the same photograph draws for their matched-minus-deranged comparisons.
    delta = per_image[..., 0] - per_image[..., 1]
    interval = np.full((2, len(FILLS)), np.nan)
    if len(delta):
        rng = np.random.Generator(np.random.PCG64(BOOT_SEED))
        draws = np.empty((N_BOOT, len(FILLS)))
        for start in range(0, N_BOOT, 256):
            chunk = draws[start:start + 256]
            idx = rng.integers(len(delta), size=(len(chunk), len(delta)))
            chunk[:] = delta[idx].mean(axis=1)
        interval = np.quantile(draws, [.025, .975], axis=0)
    summary = {}
    for fill, name in enumerate(FILLS):
        results = {}
        for pairing, label in enumerate(("matched", "deranged")):
            edge_scores = scores[:, fill, :, pairing][valid]
            results[label] = {"wins": int((edge_scores == 1).sum()), "ties": int((edge_scores == .5).sum()),
                              "losses": int((edge_scores == 0).sum()), "numerator": float(edge_scores.sum()),
                              "denominator": len(edge_scores),
                              "mean_image_agreement": float(per_image[:, fill, pairing].mean()) if len(delta) else None}
        results["mean_image_paired_difference"] = float(delta[:, fill].mean()) if len(delta) else None
        results["paired_difference_ci95"] = interval[:, fill].tolist() if len(delta) else None
        summary[name] = results
    return {"sampled_images": len(n), "scored_images": int(keep.sum()), "valid_edges": int(n.sum()),
            "excluded_edge_indices_by_image": {str(i): np.flatnonzero(~v).tolist()
                                               for i, v in zip(raw["image_ids"], valid) if not v.all()},
            "fills": summary, "decision_dataset": dataset == "cub",
            "cub_gate_passed": (bool(interval[0, 0] > 0 and delta[:, 1].mean() > 0)
                                if dataset == "cub" and len(delta) else None)}


def run(inputs, image_root, out, *, encoder, device, batch_size, num_workers):
    if batch_size <= 0 or num_workers < 0:
        raise ValueError("batch size must be positive and worker count nonnegative")
    apply_determinism(device)
    out = Path(out)
    out.mkdir(parents=True, exist_ok=False)
    raw = inputs.raw
    selection = {"dataset": inputs.dataset, "split": "val", "sample_salt": SAMPLE_SALT,
                 "rank_rule": "ascending SHA256(UTF-8('20261204|' + image_id)), then image_id, within class",
                 "image_ids_sha256": _json_sha(raw["image_ids"].tolist()),
                 "sources_sha256": inputs.sources, "rows": inputs.rows}
    write_json(out / "selection.json", selection)
    print(f"{inputs.dataset}: frozen {len(inputs.rows)} validation images, "
          f"ordered IDs SHA256 {selection['image_ids_sha256']}, batch {batch_size}, "
          f"CPU preparation workers {num_workers}, encoder {device}", flush=True)
    counts = _score_interventions(inputs, image_root, encoder, device, batch_size, num_workers)
    score_agreements(raw)
    results = summarize(raw, inputs.dataset)
    write_predictions(out / "raw.npz", raw)
    summary = {"dataset": inputs.dataset, "split": "val", **results, "execution": counts,
               "device": str(device), "batch_size": batch_size, "num_workers": num_workers,
               "encoder_dtype": "float32", "head_dtype": "float64", "teacher_size": TEACHER_SIZE,
               "preprocessing_id": views.preprocessing_id(TEACHER_SIZE), "fill_order": list(FILLS),
               "blur": "spatial Gaussian on oriented RGB [0,1], sigma=0.05*min(H,W), reflect, truncate=4; paste strip only",
               "shuffle_salt": SHUFFLE_SALT, "edge_order": "six right then six down, row-major; 1-based view IDs",
               "masked_margins_axes": ["image", "fill", "edge", "side (A=Rj-Rk, B=Rk-Rj)"],
               "bootstrap": {"unit": "original image", "paired": True, "draws": N_BOOT, "rng": "PCG64",
                             "seed": BOOT_SEED, "interval": "two-sided 95% percentile, linear quantiles"},
               "selection_sha256": file_sha256(out / "selection.json"), "raw_sha256": file_sha256(out / "raw.npz"),
               "precheck_code_sha256": file_sha256(__file__)}
    write_json(out / "summary.json", summary)
    return summary


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("manifest", "image-root", "teacher-dir", "hub-dir", "weights", "out"):
        parser.add_argument(f"--{name}", required=True, type=Path)
    parser.add_argument("--device", default="cuda:0")
    parser.add_argument("--batch-size", type=int, default=16)
    parser.add_argument("--num-workers", type=int, default=2, help="CPU image preparation threads (0 for inline)")
    args = parser.parse_args(argv)
    if torch.device(args.device).type == "cuda":
        os.environ.setdefault("CUBLAS_WORKSPACE_CONFIG", ":4096:8")
    print("Verifying development manifest, frozen heads, validation view cache and encoder weights", flush=True)
    inputs = load_inputs(args.manifest, args.teacher_dir, file_sha256(args.weights))
    encoder = teacher.load_dinov2_vitb14(args.hub_dir, args.weights)
    run(inputs, args.image_root, args.out, encoder=encoder, device=args.device,
        batch_size=args.batch_size, num_workers=args.num_workers)
    print(args.out / "summary.json", flush=True)


if __name__ == "__main__":
    main()
