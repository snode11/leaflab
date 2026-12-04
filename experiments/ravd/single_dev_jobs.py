"""Materialize the paired CUB development configurations from the fitted G and gradient scales."""
from __future__ import annotations

import argparse
import fcntl
import itertools
import json
from pathlib import Path
import sys

import numpy as np


def read(path):
    return json.loads(path.read_text())


def dump(path, obj):
    content = json.dumps(obj, indent=2, allow_nan=False) + "\n"
    if path.exists():
        if path.read_text() != content:
            raise ValueError(f"configuration differs from existing file: {path}")
        return
    with path.open("x") as stream:
        stream.write(content)


def macro_recall(directory):
    record = read(directory / "run_record.json")
    if record["status"] != "completed":
        raise ValueError(f"unfinished run: {directory}")
    history = read(directory / "history.json")
    if len(history) != 20 or record["selected_epoch"] != 1 + max(
        range(len(history)), key=lambda i: history[i]["val_metrics"]["macro_recall"]
    ):
        raise ValueError(f"incomplete history or different selection rule: {directory}")
    with np.load(directory / "val_predictions_selected.npz", allow_pickle=False) as table:
        ids, y, p = table["image_ids"], table["labels"], table["fused_probs"]
        if len(np.unique(ids)) != len(ids) or not np.isfinite(p).all():
            raise ValueError("invalid selected predictions")
        support = np.bincount(y, minlength=p.shape[1])
        hits = np.bincount(y[y == p.argmax(-1)], minlength=len(support))
        score = float(np.mean(hits / support))
        if not np.isclose(score, history[record["selected_epoch"]-1]["val_metrics"]["macro_recall"]):
            raise ValueError("history disagrees with predictions")
        return score, record, list(zip(ids.tolist(), y.tolist())), [e["order_sha256"] for e in history]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    parser.add_argument("group", choices=("augmentation", "regional", "patch", "mismatch", "replay_mismatch"))
    args = parser.parse_args()
    w = args.work.resolve()
    runs = w.parent.parent / "runs"
    region = runs / "single_image_region_dev"
    replay_control = args.group == "replay_mismatch"
    out = runs / "single_image_replay_control" if replay_control else region
    runner_lock = out / "_queue" / f"single_{args.group}" / "runner.lock"
    if runner_lock.exists():
        with runner_lock.open("r") as lock:
            fcntl.flock(lock, fcntl.LOCK_SH)
    old = runs / "confirmation_replication"
    base_dirs = {s: old / f"cub_mnv3l_sv_lr1e-04_s{s}" for s in (17, 29)}
    candidates = [(0.25, base_dirs), (0.50, {s: runs / "single_image_global_dev" / f"cub_mnv3l_g050_s{s}"
                                                for s in (17, 29)})]
    reference, choices = {}, []
    for weight, dirs in candidates:
        scores = []
        for s, d in dirs.items():
            score, rec, ids, orders = macro_recall(d)
            block = (rec["initial_state_sha256"], rec["input_sha256"], ids, orders)
            if reference.setdefault(s, block) != block:
                raise ValueError("G inputs, initialization or order differ within a paired seed")
            scores.append(score)
        choices.append({"kd_weight": weight, "validation_macro_recall_by_seed": scores,
                        "mean": float(np.mean(scores))})
    selected = max(choices, key=lambda c: round(c["mean"], 12))["kd_weight"]
    dump(w / "global-selection.json", {"seeds": [17, 29], "candidates": choices, "kd_weight": selected})
    if args.group == "augmentation":
        methods = ("mixup", "cutmix")
    elif args.group == "regional":
        methods = ("crop_replay", "region_uniform", "whole_ensemble")
    elif args.group == "patch":
        methods = ("patch_region",)
    elif replay_control:
        methods = ("crop_replay_vfixed",)
    else:
        methods = ("region_vfixed",)

    multipliers = (0.25, 1.)
    config_dirs = base_dirs
    if args.group == "mismatch" or replay_control:
        source_method, label = ("crop_replay", "replay") if replay_control else ("region_uniform", "uniform")
        candidates = []
        fits = {x: {s: region / f"cub_mnv3l_{source_method}_x{int(100*x)}_s{s}" for s in (17, 29)}
                for x in multipliers}
        for x, dirs in fits.items():
            scores = []
            for s, source in dirs.items():
                score, rec, ids, orders = macro_recall(source)
                if (rec["initial_state_sha256"], ids, orders) != (
                    reference[s][0], reference[s][2], reference[s][3]
                ):
                    raise ValueError(f"{label} region-fit initialization or order differs from G")
                scores.append(score)
            candidates.append({"multiplier": x, "mean": float(np.mean(scores)), "scores": scores})
        best = max(candidates, key=lambda c: round(c["mean"], 12))["multiplier"]
        dump(w / f"{label}-selection.json", {"candidates": candidates, "multiplier": best})
        multipliers = (best,)
        if replay_control:
            config_dirs = fits[best]
    files = []
    scale_batches = None
    for method in methods:
        is_aug = method in ("mixup", "cutmix")
        apply_scale = not is_aug and not replay_control
        if apply_scale:
            scaled_method = "region_uniform" if method == "region_vfixed" else method
            scale_path = w / "scales" / f"{scaled_method}.json"
            scale = read(scale_path)
            if (scale["initial_state_sha256"] != reference[17][0] or scale["kd_weight"] != selected
                    or scale["method"] != scaled_method):
                raise ValueError("scale was calculated with a different initialization, G or method")
            if scale_batches is not None and scale["image_ids"] != scale_batches:
                raise ValueError("gradient normalization minibatches differ across methods")
            scale_batches = scale["image_ids"]
        for x, s in itertools.product((0.,) if is_aug else multipliers, (17, 29)):
            cfg = read(config_dirs[s] / "config.json")
            tag = method if is_aug else f"{method}_x{int(100*x)}"
            name = f"cub_mnv3l_{tag}_s{s}"
            cfg.update(run_name=name, output_dir=str(out), method=method)
            if apply_scale:
                kind = "patch" if method == "patch_region" else "crop"
                cfg.update(coef_a=scale["ratio"] * x, method_params={"kd_weight": selected, "scale_multiplier": x},
                           gradient_scale_path=str(scale_path), region_targets_path=str(w / "targets" / f"{kind}.npz"))
            filename = name + ".json"
            dump(w / "configs" / filename, cfg)
            files.append({"config": filename})
    group = args.group
    queue = {"schema":"ravd_job_queue_v1", "queue_name":f"single_{group}", "gpus":[0,1,2,3],
             "per_gpu":2 if group == "regional" else 1, "num_workers":4,
             "gpu_hour_budget":sys.float_info.max, "jobs":files}
    dump(w / "configs" / f"{group}.queue.json", queue)
    print(group, len(files), "fits", flush=True)


if __name__ == "__main__":
    main()
