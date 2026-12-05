"""Student responses to pixel occlusion, confusion flows and CUB part strata."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import torch

from experiments.ravd import (diagnostics, evaluate, part_diagnostics as parts, pixel_precheck as pixel,
                              single_step3, single_step3_jobs as jobs, single_targets, teacher, teacher_pipeline,
                              train, views, weight_tables, weights)
from experiments.ravd.data.dataset import file_sha256
from . import neighbors
from .matrix import read_json


def occlusions(pixels, resolution):
    """Unmasked overview followed by the two mean-filled original-pixel strips of each valid edge."""
    _, height, width = pixels.shape
    boxes = views.grid_boxes(width, height)
    strips = pixel.exclusive_boxes(boxes)
    extents = strips[..., 2:] - strips[..., :2]
    valid = (extents > 0).all(axis=(1, 2))
    area = extents.prod(axis=-1) / (width * height)
    overviews = [views.direct_view(pixels, boxes[0], resolution)]
    pixels = pixels.contiguous()
    mean = pixels.mean(dim=(1, 2), keepdim=True)
    working = pixels.clone()
    for sides in strips[valid]:
        for left, top, right, bottom in sides:
            region = (slice(None), slice(top, bottom), slice(left, right))
            working[region] = mean
            overviews.append(views.direct_view(working, boxes[0], resolution))
            working[region] = pixels[region]
    return views.normalize(torch.stack(overviews)).unsqueeze(1), area, valid


@torch.inference_mode()
def student_drops(model, overviews, area, valid, y, confuser, batch_size):
    margins = []
    for batch in overviews.split(batch_size):
        logits = model(batch)["s_over"]
        margins.append((logits[:, y] - logits[:, confuser]).cpu().double().numpy())
    margins = np.concatenate(margins)
    if not np.isfinite(margins).all():
        raise ValueError("nonfinite student occlusion margin")
    drops = np.full(area.shape, np.nan)
    drops[valid] = (margins[0] - margins[1:].reshape(-1, 2)) / area[valid]
    return drops


def agreement(drops, teacher_signs):
    """Invalid edges stay missing. A tie in either order contributes one half."""
    student_signs = np.sign(drops[..., 0] - drops[..., 1])
    return (1 + student_signs * teacher_signs) / 2


def _summarize(values, mask, roles, seeds):
    # (model, photograph, edge). Photographs with any eligible edges each receive one vote.
    eligible = mask & np.isfinite(values[0])
    counts = eligible.sum(axis=1)
    keep = counts > 0
    means = np.where(eligible, values, 0).sum(axis=2)[:, keep] / counts[keep]
    out = {}
    for role in dict.fromkeys(roles):
        subset = means[np.asarray(roles) == role]
        per_seed = subset.mean(axis=1).tolist() if keep.any() else [None] * len(subset)
        out[role] = {"seed_ids": seeds, "per_seed": per_seed,
                     "mean": float(np.mean(per_seed)) if keep.any() else None}
    return {"n_photos": int(keep.sum()), "n_edges": int(counts.sum()), "models": out}


def _part_groups(root, rows, scores, cutoff):
    root = Path(root)
    if not (root / "images.txt").is_file():
        root = root / "CUB_200_2011"
    included, boxes = parts._training_boxes(root, rows)
    bird, locations, names = parts._annotations(root, [int(rows[i]["image_id"]) for i in included])
    coverage, _, visible = parts.crop_geometry(boxes, bird, locations)
    count = visible.sum(axis=2)
    background = (coverage < 0.05) & (count == 0)
    groups = {f"visible_parts_{i}": count == i for i in range(len(names) + 1)}
    groups.update(background=background, non_background=~background,
                  low_score_with_part=(scores[included] < cutoff) & (count > 0))
    return root, included, groups


def _teacher_inputs(inputs, run, manifest, rows, ids, labels, device, workers, batch_size, hub, encoder_weights):
    cfg = run.config
    directory = Path(cfg["formal_head_path"]).parent
    development = Path(cfg["manifest_path"])
    report_path = directory / "teacher_report.json"
    report = read_json(report_path)
    if report["split_manifest_sha256"] != file_sha256(development):
        raise ValueError(f"{report_path}: wrong training manifest")
    files = ["oof_heads.npz", "oof_view_logits.npz", "formal_view_logits.npz", "formal_head.npz"]
    if inputs.split == "val":
        files.extend(["val_views.npz", "val_views.json"])
    paths = {name: single_targets._checked_file(directory, name, report) for name in files}
    if (Path(cfg["formal_head_path"]).resolve() != paths["formal_head.npz"].resolve()
            or run.record["input_sha256"]["formal_head_path"] != report["artifact_sha256"]["formal_head.npz"]):
        raise ValueError("formal head differs from the trained student's teacher")
    training = weight_tables.load_training_inputs(directory, development)
    teacher.assert_cross_fit_disjoint(training.heads, training.folds)
    if manifest["class_names"] != training.manifest["class_names"] or set(ids).intersection(training.ids):
        raise ValueError("held-out class catalog or photo IDs conflict with the fitting data")
    if inputs.split == "val":
        features, meta = diagnostics._cache(directory, "val_views", manifest, "val", ids, labels)
        if (meta["split_manifest_sha256"] != report["split_manifest_sha256"]
                or meta["encoder_sha256"] != report["encoder_sha256"]
                or meta["class_order_sha256"] != pixel._json_sha(manifest["class_names"])
                or meta["preprocessing_id"] != views.preprocessing_id(pixel.TEACHER_SIZE)
                or meta["view_boxes"] != teacher_pipeline._view_boxes("views", meta["oriented_sizes"])):
            raise ValueError("held-out teacher features differ from the fitted teacher or the view geometry")
        sizes = meta["oriented_sizes"]
    else:
        if not hub or not encoder_weights:
            raise ValueError("test mechanism requires local DINOv2 --hub-dir and --teacher-weights")
        if file_sha256(encoder_weights) != report["encoder_sha256"]:
            raise ValueError("encoder weights differ from the fitted teacher")
        encoder = teacher.load_dinov2_vitb14(hub, encoder_weights)
        extracted, sizes = teacher_pipeline._extract(inputs.image_root(run), rows, ["views"], encoder,
                                                    device, batch_size, workers, pixel.TEACHER_SIZE)
        features = extracted["views"]
        paths.update(encoder=Path(encoder_weights), hub=Path(hub))
    with np.load(paths["oof_heads.npz"], allow_pickle=False) as folds:
        confusers, _ = pixel.nominate(features[:, 0], labels, folds["W"], folds["b"], folds["tau"])
    with np.load(paths["formal_head.npz"], allow_pickle=False) as head:
        logits = teacher.head_logits(features, head["W"], head["b"])
    if not np.isfinite(logits).all():
        raise ValueError("nonfinite held-out teacher logits")
    j, k = (pixel.EDGES - 1).T
    order = single_targets._edge_labels(logits[:, 1:], labels, confusers, j, k) * 2 - 1
    scores = weights.true_class_scores(logits[:, 1:], np.full(len(ids), training.formal_temperature), labels)
    inputs.sources.setdefault("teacher", {})[cfg["dataset"]] = [str(p.resolve()) for p in
                                                               (report_path, development, *paths.values())]
    return training, np.asarray(sizes), confusers, order, scores


def mechanism(inputs, out_dir, device, workers, batch_size, hub=None, encoder_weights=None, cub_root=None):
    matrix = inputs.matrix
    train.apply_determinism(device)
    results = {}
    for dataset in jobs.PRIMARY:
        series = {role: matrix.series(dataset, role=role) for role in ("main", "comparator", "fixed_mismatch")}
        series["G"] = matrix.series(dataset, method="A")
        first = series["main"][matrix.seeds[0]]
        manifest, rows, ids, labels = inputs.catalog(first)
        training, sizes, confusers, signs, scores = _teacher_inputs(
            inputs, first, manifest, rows, ids, labels, device, workers, batch_size, hub, encoder_weights)
        # Lock pairs using only the fitting data, before reading a held-out student's errors.
        locked = neighbors.lock_pairs(training, k=50)
        predictions = {role: {s: inputs.prediction(r) for s, r in series[role].items()}
                       for role in ("main", "comparator", "G")}
        flows = neighbors.compare_runs(locked, predictions, matrix.reg["statistics"])
        roles, models, run_names = [], [], []
        for role in ("main", "fixed_mismatch", "G"):
            for run in series[role].values():
                if any(run.config[key] != first.config[key] for key in
                       ("manifest_path", "image_root", "formal_head_path", "teacher_view_cache")):
                    raise ValueError(f"{run.name}: mechanism runs require the same teacher and images")
                roles.append(role)
                models.append(inputs.model(run, len(manifest["class_names"]), device)[0])
                run_names.append(run.name)
        drops = np.empty((len(models), len(ids), len(pixel.EDGES), 2))
        valid = np.empty(signs.shape, dtype=bool)
        root = inputs.image_root(first)
        for i, row in enumerate(rows):
            path = (root / row["path"]).resolve()
            if root not in path.parents or (row.get("file_sha256") and file_sha256(path) != row["file_sha256"]):
                raise ValueError(f"{path}: image differs from manifest")
            with views.load_oriented_rgb(path) as image:
                if tuple(sizes[i]) != image.size:
                    raise ValueError(f"{path}: image dimensions differ from teacher views")
                batch, area, valid[i] = occlusions(views.to_float_tensor(image), first.config["input_resolution"])
            batch = batch.to(device)
            for m, model in enumerate(models):
                drops[m, i] = student_drops(model, batch, area, valid[i], labels[i], confusers[i], batch_size)
        deranged, paired = single_step3.rank_vfixed(torch.from_numpy(signs), torch.from_numpy(valid), ids)
        deranged, paired = deranged.numpy(), paired.numpy()
        matched = agreement(drops, signs)
        shuffled = agreement(drops, deranged)
        raw_path = Path(out_dir) / f"occlusion-{dataset}-{inputs.split}.npz"
        arrays = {"image_ids": ids, "labels": labels, "confusers": confusers, "edge_views": pixel.EDGES,
                  "teacher_sign": signs, "valid": valid, "mismatch_sign": deranged, "mismatch_valid": paired,
                  "run_names": np.asarray(run_names), "drop_per_area": drops, "crop_scores": scores}
        result = {"occlusion": {"teacher_order": _summarize(matched, valid, roles, matrix.seeds),
                                "teacher_order_on_paired_edges": _summarize(matched, paired, roles, matrix.seeds),
                                "mismatched_order": _summarize(shuffled, paired, roles, matrix.seeds)},
                  "locked_pairs": locked, "neighbor_flow": flows, "raw": str(raw_path.resolve())}
        if dataset == "cub":
            training_scores = weights.true_class_scores(training.oof_logits[:, 1:], training.tau_per_image,
                                                        training.labels)
            cutoff = float(np.quantile(training_scores, 0.2))
            part_root, included, groups = _part_groups(cub_root or root, rows, scores, cutoff)
            inputs.sources["part_annotations"] = [str((part_root / p).resolve()) for p in
                ("images.txt", "bounding_boxes.txt", "parts/parts.txt", "parts/part_locs.txt")]
            strata = {}
            for group, membership in groups.items():
                crop_mask = np.zeros(scores.shape, dtype=bool)
                crop_mask[included] = membership
                edge_mask = crop_mask[:, pixel.EDGES - 1].any(axis=-1)
                strata[group] = {"n_crops": int(membership.sum()),
                                 **_summarize(matched, valid & edge_mask, roles, matrix.seeds)}
                arrays[group] = crop_mask
            result["parts"] = {"training_low_cutoff": cutoff, "low_quantile": 0.2, "background_max_coverage_exclusive": 0.05,
                               "excluded_orientation": len(rows) - len(included),
                               "strata": strata}
        evaluate.write_predictions(raw_path, arrays)
        result["raw_digest"] = file_sha256(raw_path)
        results[dataset] = result
    return {"datasets": results}
