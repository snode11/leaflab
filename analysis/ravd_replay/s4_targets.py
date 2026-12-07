"""Step 0 (S4): Mismatch target distances and crop window IoU on training teacher caches.

Computes for each (dataset, teacher):
- KL(q_j || q_{pi(j)}), JS(q_j, q_{pi(j)}), argmax agreement, and q_j[y] - q_{pi(j)}[y]
  under E1's exact permutation pi = perms.cycle_table(image_ids, perms.SALT_VFIXED).
- The same metrics against two references:
  (1) repeated calibrated overview target q_ov = softmax(formal[:, 0] / (T * global_tau))
  (2) nine-crop mean q_bar = mean_j q_j
- Appendix table of pixel window IoU between box j and box pi(j) (and pairwise 9x9 IoU).

All divergences are in nats (natural logarithm). S4 describes mismatch strength only.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
from scipy.special import rel_entr, softmax

from experiments.ravd import perms, single_targets, views
from experiments.ravd.evaluate import atomic_output, write_json
from experiments.ravd.losses import N_LOCAL, TEMPERATURE

from . import DATASETS, TEACHERS

QUANTILES = (0.05, 0.25, 0.50, 0.75, 0.95)


def _summary(values: np.ndarray) -> dict:
    arr = np.asarray(values, dtype=np.float64).ravel()
    if arr.size == 0 or not np.isfinite(arr).all():
        raise ValueError("expected nonempty finite array for summary")
    qs = np.quantile(arr, QUANTILES, method="linear")
    return {
        "n": int(arr.size),
        "mean": float(arr.mean()),
        "std": float(arr.std(ddof=0)),
        "min": float(arr.min()),
        "p05": float(qs[0]),
        "p25": float(qs[1]),
        "p50": float(qs[2]),
        "p75": float(qs[3]),
        "p95": float(qs[4]),
        "max": float(arr.max()),
    }


def _kl_js(p: np.ndarray, q: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Vectorized KL(p || q) and JS(p, q) in nats along the last axis."""
    p = np.asarray(p, dtype=np.float64)
    q = np.asarray(q, dtype=np.float64)
    kl = np.sum(rel_entr(p, q), axis=-1)
    m = 0.5 * (p + q)
    js = 0.5 * (np.sum(rel_entr(p, m), axis=-1) + np.sum(rel_entr(q, m), axis=-1))
    # Clamp numerical noise near -1e-16 to 0.0.
    kl = np.maximum(kl, 0.0)
    js = np.maximum(js, 0.0)
    return kl, js


def _compare_distributions(q: np.ndarray, ref: np.ndarray, labels: np.ndarray) -> dict:
    """Compare crop distributions q (N, 9, C) against ref (N, 9, C)."""
    kl, js = _kl_js(q, ref)
    argmax_agree = (q.argmax(axis=-1) == ref.argmax(axis=-1)).astype(np.float64)
    rows = np.arange(len(labels))[:, None]
    y = labels[:, None]
    true_diff = q[rows, np.arange(N_LOCAL)[None, :], y] - ref[rows, np.arange(N_LOCAL)[None, :], y]
    return {
        "kl_nats": _summary(kl),
        "kl_nats_image_mean": _summary(kl.mean(axis=1)),
        "js_nats": _summary(js),
        "js_nats_image_mean": _summary(js.mean(axis=1)),
        "argmax_agreement_rate": float(argmax_agree.mean()),
        "argmax_agreement_by_image": _summary(argmax_agree.mean(axis=1)),
        "true_prob_diff": _summary(true_diff),
        "abs_true_prob_diff": _summary(np.abs(true_diff)),
        "abs_true_prob_diff_image_mean": _summary(np.abs(true_diff).mean(axis=1)),
    }


def _box_iou_matrix(boxes: np.ndarray) -> np.ndarray:
    """Pairwise IoU for (N, 9, 4) half-open pixel boxes (l, t, r, b)."""
    l1 = boxes[:, :, None, 0]
    t1 = boxes[:, :, None, 1]
    r1 = boxes[:, :, None, 2]
    b1 = boxes[:, :, None, 3]
    l2 = boxes[:, None, :, 0]
    t2 = boxes[:, None, :, 1]
    r2 = boxes[:, None, :, 2]
    b2 = boxes[:, None, :, 3]
    inter_w = np.maximum(0, np.minimum(r1, r2) - np.maximum(l1, l2)).astype(np.float64)
    inter_h = np.maximum(0, np.minimum(b1, b2) - np.maximum(t1, t2)).astype(np.float64)
    inter = inter_w * inter_h
    area1 = ((r1 - l1) * (b1 - t1)).astype(np.float64)
    area2 = ((r2 - l2) * (b2 - t2)).astype(np.float64)
    union = area1 + area2 - inter
    if not (union > 0).all():
        raise ValueError("degenerate crop box with nonpositive area")
    return inter / union


def _load_teacher_distributions(manifest: Path, teacher_dir: Path, crop_targets_path: Path | None = None) -> dict:
    """Compute (or verify against crop.npz) exact training q_j, overview target, labels, and boxes."""
    rows, report = single_targets._training_rows(manifest, teacher_dir)
    ids = np.asarray([row["image_id"] for row in rows])
    labels = np.asarray([row["label"] for row in rows], dtype=np.int64)
    folds = np.asarray([row["fold"] for row in rows], dtype=np.int64)

    train_views_meta = json.loads(
        single_targets._checked_file(teacher_dir, "train_views.json", report).read_text(encoding="utf-8")
    )["meta"]
    if train_views_meta["image_ids"] != ids.tolist() or train_views_meta["labels"] != labels.tolist():
        raise ValueError(f"{teacher_dir}: train_views.json rows differ from manifest")
    sizes = np.asarray(train_views_meta["oriented_sizes"], dtype=np.int64)
    boxes = np.asarray([views.grid_boxes(int(w), int(h)) for w, h in sizes], dtype=np.int64)
    if not np.array_equal(boxes, np.asarray(train_views_meta["view_boxes"], dtype=np.int64)):
        raise ValueError(f"{teacher_dir}: cached view_boxes differ from views.grid_boxes")

    with np.load(single_targets._checked_file(teacher_dir, "oof_view_logits.npz", report), allow_pickle=False) as oof:
        if not np.array_equal(ids, oof["image_ids"]) or not np.array_equal(folds, oof["folds"]):
            raise ValueError(f"{teacher_dir}: OOF rows differ from manifest")
        global_tau = oof["tau_per_image"].astype(np.float64)
        tau, temp_selection = single_targets.local_temperatures(oof["logits"][:, 1:], labels, folds, global_tau)

    with np.load(single_targets._checked_file(teacher_dir, "formal_view_logits.npz", report),
                 allow_pickle=False) as formal:
        if not np.array_equal(formal["image_ids"], ids):
            raise ValueError(f"{teacher_dir}: formal view logits differ from manifest")
        logits = formal["logits"].astype(np.float64)

    q = softmax(logits[:, 1:] / (TEMPERATURE * tau[:, None, None]), axis=-1)
    q_overview = softmax(logits[:, 0] / (TEMPERATURE * global_tau[:, None]), axis=-1)

    if crop_targets_path is not None:
        with np.load(crop_targets_path, allow_pickle=False) as table:
            if (not np.array_equal(table["image_ids"], ids) or not np.array_equal(table["labels"], labels)
                    or not np.allclose(table["region_targets"], q.astype(np.float32), atol=1e-6, rtol=1e-5)):
                raise ValueError(f"{crop_targets_path}: stored region_targets differ from teacher cache")

    return {
        "image_ids": ids,
        "labels": labels,
        "q": q,
        "q_overview": q_overview,
        "local_boxes": boxes[:, 1:],
        "temperature_selection": temp_selection,
    }


def analyze_cell(manifest: Path, teacher_dir: Path, crop_targets_path: Path | None = None) -> dict:
    """Compute S4 mismatch diagnostics and window IoU table for one (dataset, teacher) cell."""
    bundle = _load_teacher_distributions(manifest, teacher_dir, crop_targets_path)
    ids = bundle["image_ids"]
    labels = bundle["labels"]
    q = bundle["q"]
    q_overview = np.broadcast_to(bundle["q_overview"][:, None, :], q.shape)
    q_mean = np.broadcast_to(q.mean(axis=1, keepdims=True), q.shape)

    mapping = perms.cycle_table(ids.tolist(), perms.SALT_VFIXED)
    if not all(perms.is_single_nine_cycle(row) for row in mapping):
        raise ValueError("expected every row of SALT_VFIXED mapping to be a single 9-cycle")
    row_idx = np.arange(len(ids))[:, None]
    q_mismatched = q[row_idx, mapping]

    iou_matrix = _box_iou_matrix(bundle["local_boxes"])
    mapped_iou = iou_matrix[row_idx, np.arange(N_LOCAL)[None, :], mapping]
    center_mapped_iou = mapped_iou[:, 4]
    non_center_idx = [j for j in range(N_LOCAL) if j != 4]
    non_center_mapped_iou = mapped_iou[:, non_center_idx]
    mean_pairwise_iou = iou_matrix.mean(axis=0)
    off_diag = ~np.eye(N_LOCAL, dtype=bool)

    return {
        "n_images": int(len(ids)),
        "n_crops_per_image": N_LOCAL,
        "n_classes": int(q.shape[-1]),
        "salt": perms.SALT_VFIXED,
        "temperature_selection": bundle["temperature_selection"]["selected"],
        "comparisons": {
            "mismatched_vfixed": _compare_distributions(q, q_mismatched, labels),
            "repeated_overview": _compare_distributions(q, q_overview, labels),
            "nine_crop_mean": _compare_distributions(q, q_mean, labels),
        },
        "window_iou": {
            "mapped_vfixed": _summary(mapped_iou),
            "mapped_vfixed_zero_overlap_rate": float((mapped_iou == 0).mean()),
            "mapped_vfixed_center_crop": _summary(center_mapped_iou),
            "mapped_vfixed_non_center_crops": _summary(non_center_mapped_iou),
            "all_off_diagonal_pairs": _summary(iou_matrix[:, off_diag]),
            "mean_pairwise_matrix": [[float(x) for x in row] for row in mean_pairwise_iou],
        },
    }


def analyze_spec(spec_path: Path) -> dict:
    """Run S4 across all (dataset, teacher) entries listed in a spec JSON.

    Spec schema::

        {
          "manifests": {"cub": "...", "aircraft": "..."},
          "teachers": {
            "dinov2": {"cub": "...", "aircraft": "..."},
            "vitb16": {"cub": "...", "aircraft": "..."}
          },
          "crop_targets": {  // optional verification against crop.npz
            "dinov2": {"cub": "...", "aircraft": "..."},
            "vitb16": {"cub": "...", "aircraft": "..."}
          }
        }
    """
    spec_path = Path(spec_path).resolve()
    base = spec_path.parent
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    manifests = {d: (base / spec["manifests"][d]).resolve() for d in DATASETS}
    crop_targets = spec.get("crop_targets", {})
    cells = {}
    for teacher in TEACHERS:
        for dataset in DATASETS:
            t_dir = (base / spec["teachers"][teacher][dataset]).resolve()
            ct_rel = crop_targets.get(teacher, {}).get(dataset)
            ct_path = (base / ct_rel).resolve() if ct_rel else None
            cells[f"{dataset}/{teacher}"] = analyze_cell(manifests[dataset], t_dir, ct_path)
    return {
        "step": "S4",
        "salt": perms.SALT_VFIXED,
        "divergence_unit": "nat",
        "note": "S4 只描述错配强度，不用于推断 E1 效应偏差的方向。",
        "cells": cells,
    }


def markdown(report: dict) -> str:
    lines = [
        "# 第 0 步 S4：错配目标与原目标的差异及窗口 IoU",
        "",
        f"置换盐值：`{report['salt']}`（固定单环置换）。散度单位：nat（自然对数）。",
        "",
        "## 分布差异汇总（全部训练集图像 × 9 个裁剪）",
        "",
        "| 数据集 / 教师 | 比较对象 | KL 均值（中位数）[p25, p75] | JS 均值（中位数）[p25, p75] | argmax 一致率 | $|q_j[y]-r_j[y]|$ 均值（中位数） | $q_j[y]-r_j[y]$ [p05, p50, p95] |",
        "|---|---|---:|---:|---:|---:|---:|",
    ]
    labels_zh = {
        "mismatched_vfixed": "固定错配 $q_{\\pi(j)}$",
        "repeated_overview": "重复整图目标 $q_{\\rm ov}$",
        "nine_crop_mean": "九窗均值 $\\bar q$",
    }
    for key, cell in report["cells"].items():
        for comp_key, comp_label in labels_zh.items():
            c = cell["comparisons"][comp_key]
            kl, js = c["kl_nats"], c["js_nats"]
            ad, td = c["abs_true_prob_diff"], c["true_prob_diff"]
            lines.append(
                f"| {key} | {comp_label} | "
                f"{kl['mean']:.4f} ({kl['p50']:.4f}) [{kl['p25']:.4f}, {kl['p75']:.4f}] | "
                f"{js['mean']:.4f} ({js['p50']:.4f}) [{js['p25']:.4f}, {js['p75']:.4f}] | "
                f"{100 * c['argmax_agreement_rate']:.2f}% | "
                f"{ad['mean']:.4f} ({ad['p50']:.4f}) | "
                f"[{td['p05']:.4f}, {td['p50']:.4f}, {td['p95']:.4f}] |"
            )
    lines += [
        "",
        "## 附表：窗口 IoU 分布（`views.grid_boxes` 下 $j$ 与 $\\pi(j)$）",
        "",
        "| 数据集 / 教师 | 映射对 IoU 均值（中位数）[p25, p75] | 零交叠比例 | 中心窗映射 IoU 均值（最小） | 非中心窗映射 IoU 均值 |",
        "|---|---:|---:|---:|---:|",
    ]
    for key, cell in report["cells"].items():
        w = cell["window_iou"]
        m = w["mapped_vfixed"]
        center = w["mapped_vfixed_center_crop"]
        non_c = w["mapped_vfixed_non_center_crops"]
        lines.append(
            f"| {key} | {m['mean']:.4f} ({m['p50']:.4f}) [{m['p25']:.4f}, {m['p75']:.4f}] | "
            f"{100 * w['mapped_vfixed_zero_overlap_rate']:.2f}% | "
            f"{center['mean']:.4f} ({center['min']:.4f}) | {non_c['mean']:.4f} |"
        )
    lines += ["", report["note"]]
    return "\n".join(lines) + "\n"


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("spec", type=Path, help="JSON spec listing manifests and teacher cache directories")
    parser.add_argument("--json", required=True, type=Path)
    parser.add_argument("--markdown", required=True, type=Path)
    args = parser.parse_args(argv)
    if args.json.resolve() == args.markdown.resolve():
        parser.error("JSON and Markdown need different output paths")
    report = analyze_spec(args.spec)
    for path in (args.json, args.markdown):
        path.parent.mkdir(parents=True, exist_ok=True)
    write_json(args.json, report)
    with atomic_output(args.markdown) as stream:
        stream.write(markdown(report).encode("utf-8"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
