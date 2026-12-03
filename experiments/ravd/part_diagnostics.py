"""Relate the nine local CUB scores from each training image to its bird annotations.

The low-score cutoff uses every training score. Composition, correlations and
paired differences use images whose annotation and view coordinates agree.
Undefined statistics have JSON value null.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
from pathlib import Path
import struct

import numpy as np
from PIL import Image

from . import diagnostics, views, weight_tables, weights
from .data.development_catalog import _indexed
from .evaluate import write_json


N_BOOT = 10_000
RNG_SEED = 20261210


def _image_header(path):
    with path.open("rb") as stream, Image.open(stream) as image:
        if image.format != "PNG" or "exif" in image.info:
            return image.size, image.getexif().get(274, 1)
        # PNG's getexif() decodes pixels when eXIf is absent from the header.
        # A trailing eXIf can be read by seeking over compressed pixel chunks.
        stream.seek(8)
        while True:
            header = stream.read(8)
            if len(header) != 8:
                raise ValueError(f"{path}: incomplete PNG chunk header")
            length, kind = struct.unpack(">I4s", header)
            if kind == b"IEND":
                return image.size, Image.Image.getexif(image).get(274, 1)
            if kind == b"eXIf":
                exif = Image.Exif()
                exif.load(stream.read(length))
                return image.size, exif.get(274, 1)
            stream.seek(length + 4, 1)


def _training_boxes(root, rows):
    ids_by_path = defaultdict(list)
    for image_id, path in _indexed((root / "images.txt").read_bytes()).items():
        ids_by_path[path].append(str(image_id))

    included, boxes = [], []
    for i, row in enumerate(rows):
        path = Path(row["path"])
        if path.parts[:1] == ("CUB_200_2011",):
            path = path.relative_to("CUB_200_2011")
        relative = path.relative_to("images")
        candidates = ids_by_path.get(relative.as_posix(), [])
        if ".." in relative.parts or candidates != [row["image_id"]]:
            raise ValueError(f"CUB ID mismatch for {row['path']}: manifest {row['image_id']}, "
                             f"images.txt IDs {candidates}")
        size, orientation = _image_header(root / path)
        if orientation == 1:
            included.append(i)
            boxes.append(views.grid_boxes(*size)[1:])
    return (np.asarray(included, dtype=np.intp),
            np.asarray(boxes, dtype=np.float64).reshape(-1, weights.N_LOCAL, 4))


def _annotations(root, ids):
    names = _indexed((root / "parts/parts.txt").read_bytes())
    if sorted(names) != list(range(1, 16)) or len(set(names.values())) != len(names):
        raise ValueError("parts.txt must define 15 distinct names with IDs 1..15")
    bird_boxes = _indexed((root / "bounding_boxes.txt").read_bytes(), set(ids))
    bboxes = np.asarray([list(map(float, bird_boxes[i].split())) for i in ids],
                        dtype=np.float64).reshape(len(ids), 4)
    if not np.isfinite(bboxes).all() or np.any(bboxes[:, 2:] <= 0):
        raise ValueError("bounding_boxes.txt requires finite xywh with positive width and height")

    index = {image_id: i for i, image_id in enumerate(ids)}
    locations = np.full((len(ids), len(names), 3), np.nan)
    with (root / "parts/part_locs.txt").open(encoding="utf-8") as stream:
        for line in stream:
            fields = line.split()
            if not fields or int(fields[0]) not in index:
                continue
            image_id, part_id, x, y, visible = fields
            i, p = index[int(image_id)], int(part_id)
            if p not in names or visible not in ("0", "1") or not np.isnan(locations[i, p - 1, 2]):
                raise ValueError(f"part_locs.txt: invalid or repeated part {p} for image {image_id}")
            locations[i, p - 1] = float(x), float(y), int(visible)
    if not np.isfinite(locations).all():
        i, p, _ = np.argwhere(~np.isfinite(locations))[0]
        raise ValueError(f"part_locs.txt: missing or non-finite part {p + 1} for image {ids[i]}")
    return bboxes, locations, [names[p] for p in sorted(names)]


def crop_geometry(boxes, bboxes, locations):
    """Return coverage, bird-box fraction and a visible-part mask for each (image, crop).

    boxes is (N, 9, 4) in xyxy, bboxes is (N, 4) in xywh, and locations is
    (N, 15, 3) in (x, y, visible), ordered by CUB part ID.
    """
    left_top, right_bottom = boxes[:, :, :2], boxes[:, :, 2:]
    bird_start, bird_size = bboxes[:, None, :2], bboxes[:, None, 2:]
    overlap = np.minimum(right_bottom, bird_start + bird_size) - np.maximum(left_top, bird_start)
    intersection = np.maximum(overlap, 0).prod(axis=-1)
    coverage = intersection / (right_bottom - left_top).prod(axis=-1)
    fraction = intersection / bird_size.prod(axis=-1)

    xy = locations[:, None, :, :2]
    inside = ((left_top[:, :, None] <= xy) & (xy < right_bottom[:, :, None])).all(axis=-1)
    return coverage, fraction, inside & (locations[:, None, :, 2] == 1)


def _image_differences(scores, present, absent):
    paired = present.any(axis=1) & absent.any(axis=1)
    values, present, absent = scores[paired], present[paired], absent[paired]
    # A common origin cancels in the contrast and keeps identical crop scores exactly tied.
    origin = np.min(values, axis=1, where=present | absent, initial=np.inf, keepdims=True)
    centered = values - origin
    return centered.mean(axis=1, where=present) - centered.mean(axis=1, where=absent)


def _summary(values):
    values = np.asarray(values, dtype=np.float64)
    levels = (0.05, 0.25, 0.75, 0.95)
    quantiles = np.quantile(values, levels).tolist() if values.size else [None] * len(levels)
    return {
        "n_images": int(values.size),
        "mean": float(values.mean()) if values.size else None,
        "median": float(np.median(values)) if values.size else None,
        "quantiles": dict(zip(map(str, levels), quantiles)),
        "fraction_positive": float(np.mean(values > 0)) if values.size else None,
    }


def _matched_summary(differences):
    summary = _summary(differences)
    interval = None
    if differences.size:
        rng = np.random.default_rng(RNG_SEED)
        means = [rng.choice(differences, size=differences.size).mean() for _ in range(N_BOOT)]
        interval = np.quantile(means, [0.025, 0.975]).tolist()
    return {**summary, "bootstrap_ci95": interval, "n_boot": N_BOOT, "rng_seed": RNG_SEED}


def _composition(groups, selected):
    total = int(selected.sum())
    result = {}
    for name, group in groups.items():
        count = int(np.count_nonzero(group & selected))
        result[name] = {"count": count, "proportion": count / total if total else None}
    return {"n_crops": total, "groups": result}


def _analyze(scores, coverage, visible_parts, names, threshold):
    n_parts = visible_parts.sum(axis=2)
    part = n_parts >= 1
    background = (coverage < 0.05) & ~part
    groups = {"background": background, "part": part, "box_no_part": ~(background | part)}
    low = scores < threshold
    composition = {"all": _composition(groups, np.ones_like(low)),
                   "low_score": _composition(groups, low)}

    correlations = {}
    for name, feature in (("box_coverage", coverage), ("n_parts", n_parts)):
        coefficients = (diagnostics._spearman(r, x)["coefficient"] for r, x in zip(scores, feature))
        correlations[name] = _summary([c for c in coefficients if c is not None])

    per_part, low_score_by_part = {}, {}
    n_low = composition["low_score"]["n_crops"]
    for j, name in enumerate(names):
        present = visible_parts[:, :, j]
        differences = _image_differences(scores, present, ~present)
        per_part[name] = {
            "part_id": j + 1, "n_crops": int(present.sum()),
            "n_images": int(present.any(axis=1).sum()),
            "mean_r": float(scores[present].mean()) if present.any() else None,
            "n_matched_images": int(differences.size),
            "mean_with_minus_without": float(differences.mean()) if differences.size else None,
        }
        low_score_by_part[name] = int(np.count_nonzero(low & present)) / n_low if n_low else None
    return {
        "composition": composition, "within_image_spearman": correlations,
        "matched_images": _matched_summary(_image_differences(scores, part, background)),
        "per_part": per_part, "low_score_by_part": low_score_by_part,
    }


def part_diagnostics(teacher_dir, manifest, cub_root):
    data = weight_tables.load_training_inputs(teacher_dir, manifest)
    if data.manifest["dataset"] != "cub":
        raise ValueError("CUB part diagnostics require a CUB training manifest")
    r = weights.true_class_scores(data.oof_logits[:, 1:], data.tau_per_image, data.labels)
    threshold = float(np.quantile(r, 0.2))
    rows, _, _ = weight_tables.split_arrays(data.manifest, "train")
    root = Path(cub_root)
    if not (root / "images.txt").is_file():
        root = root / "CUB_200_2011"
    included, boxes = _training_boxes(root, rows)
    bboxes, parts, names = _annotations(root, [int(rows[i]["image_id"]) for i in included])
    coverage, _, visible = crop_geometry(boxes, bboxes, parts)
    report = _analyze(r[included], coverage, visible, names, threshold)
    all_crops = report["composition"]["all"]
    excluded = len(rows) - len(included)
    counts = {
        "training_images": len(rows), "training_crops": int(r.size),
        "analyzed_images": len(included), "analyzed_crops": all_crops["n_crops"],
        "excluded_images": excluded, "excluded_orientation": excluded,
        "groups": {name: group["count"] for name, group in all_crops["groups"].items()},
    }
    return {"low_score_threshold": threshold, "counts": counts, **report}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--teacher-dir", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--cub-root", type=Path, required=True,
                        help="directory containing images.txt or a CUB_200_2011 subdirectory")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    result = part_diagnostics(args.teacher_dir, args.manifest, args.cub_root)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    write_json(args.out, result)


if __name__ == "__main__":
    main()
