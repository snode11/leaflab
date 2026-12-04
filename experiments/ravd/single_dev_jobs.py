"""Materialize the paired CUB development configurations from the fitted G and gradient scales."""
from __future__ import annotations

import argparse
import fcntl
import itertools
import json
from pathlib import Path
from statistics import median
import sys

import numpy as np

if __name__ == "__main__" and not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))


STEP2_SINGLE = ("region_rank", "edge_rank", "region_sdd", "region_ckd", "region_dkd")
STEP2_COMBO = ("replay_region_rank", "replay_edge_rank")
MULTIPLIERS = (0.25, 1.0)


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


def target_kind(method):
    return "edges" if method in ("region_rank", "edge_rank") else "crop"


def step2_scales(work, methods, g, train_rows, initial):
    from experiments.ravd.data.dataset import epoch_order, file_sha256
    from experiments.ravd.single_training import _scale_inputs

    batch_size = g["batch_size"]
    inputs = _scale_inputs(g)
    order = epoch_order(len(train_rows), 17, 1)[:8 * batch_size]
    ids = [train_rows[i]["image_id"] for i in order]
    batches = [ids[i:i + batch_size] for i in range(0, len(ids), batch_size)]
    if len(ids) != 8 * batch_size:
        raise ValueError("gradient calibration requires eight full G minibatches")
    digests = {kind: file_sha256(work / "targets" / f"{kind}.npz") for kind in {target_kind(m) for m in methods}}
    scales = {}
    for method in methods:
        scale = read(work / "scales" / f"{method}.json")
        glob, aux = scale["global_norms"], scale["auxiliary_norms"]
        if (len(glob) != 8 or len(aux) != 8 or not all(np.isfinite(n) and n > 0 for n in glob + aux)
                or scale["ratio"] != median(glob) / median(aux) or scale["method"] != method
                or scale["kd_weight"] != g["method_params"].get("kd_weight", 0.25) or scale["seed"] != 17
                or scale["initial_state_sha256"] != initial or scale["image_ids"] != batches
                or scale["scale_inputs"] != inputs or scale["target_sha256"] != digests[target_kind(method)]):
            raise ValueError(f"gradient calibration differs from G or its target for {method}")
        scales[method] = scale["ratio"]
    return scales


def step2_config(work, out, source, method, multiplier, ratio):
    """Build a candidate from its seed's G or selected crop replay configuration."""
    name = f"cub_mnv3l_{method}_x{int(100 * multiplier)}_s{source['seed']}"
    cfg = {**source, "method": method, "run_name": name, "output_dir": str(out)}
    ranked = method.removeprefix("replay_")
    scale = str(work / "scales" / f"{ranked}.json")
    target = str(work / "targets" / f"{target_kind(ranked)}.npz")
    if method in STEP2_COMBO:
        cfg.update(coef_b=ratio * multiplier, rank_gradient_scale_path=scale, edge_targets_path=target,
                   method_params={**source["method_params"], "rank_scale_multiplier": multiplier})
    else:
        cfg.update(coef_a=ratio * multiplier, gradient_scale_path=scale, region_targets_path=target,
                   method_params={"kd_weight": source["method_params"].get("kd_weight", 0.25),
                                  "scale_multiplier": multiplier})
    return cfg


def _step2_jobs(work, out, group, g_dirs, source_dirs, reference, selected_kd):
    from experiments.ravd.data.dataset import epoch_order, order_sha256
    from experiments.ravd.train import config_sha256, validate_config

    gs = {s: validate_config(d / "config.json") for s, d in g_dirs.items()}
    rows = [r for r in read(Path(gs[17]["manifest_path"]))["records"] if r["split"] == "train"]
    common = {k: v for k, v in gs[17].items() if k not in ("seed", "run_name")}
    for seed, cfg in gs.items():
        if (cfg["method"] != "A" or cfg["seed"] != seed or cfg["run_name"] != g_dirs[seed].name
                or cfg["selection_metric"] != "macro_recall" or cfg["method_params"].get("kd_weight", 0.25) != selected_kd
                or read(g_dirs[seed] / "run_record.json")["config_sha256"] != config_sha256(cfg)
                or {k: v for k, v in cfg.items() if k not in ("seed", "run_name")} != common
                or reference[seed][3] != [order_sha256(epoch_order(len(rows), seed, e))
                                           for e in range(1, cfg["epochs"] + 1)]):
            raise ValueError("G configurations or epoch orders differ from the paired protocol")
    combo = group == "step2_combo"
    methods = STEP2_COMBO if combo else STEP2_SINGLE
    scale_methods = ("crop_replay", "region_rank", "edge_rank") if combo else methods
    ratios = step2_scales(work, scale_methods, gs[17], rows, reference[17][0])
    sources = gs.copy()
    if combo:
        for seed, directory in source_dirs.items():
            cfg = read(directory / "config.json")
            expected = {**gs[seed], "run_name": f"cub_mnv3l_crop_replay_x25_s{seed}", "output_dir": str(directory.parent),
                        "method": "crop_replay", "coef_a": ratios["crop_replay"] * 0.25,
                        "region_targets_path": str(work / "targets/crop.npz"),
                        "gradient_scale_path": str(work / "scales/crop_replay.json"),
                        "method_params": {"kd_weight": gs[seed]["method_params"].get("kd_weight", 0.25),
                                          "scale_multiplier": 0.25}}
            if cfg != expected:
                raise ValueError("selected replay configuration differs from G or its frozen calibration")
            sources[seed] = cfg
    configs = [validate_config(step2_config(work, out, sources[s], m, x, ratios[m.removeprefix("replay_")]))
               for m, x, s in itertools.product(methods, MULTIPLIERS, (17, 29))]
    for cfg in configs:
        dump(work / "configs" / (cfg["run_name"] + ".json"), cfg)
    return [{"config": cfg["run_name"] + ".json"} for cfg in configs]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    parser.add_argument("group", choices=("augmentation", "regional", "patch", "mismatch", "replay_mismatch",
                                         "step2_single", "step2_combo"))
    args = parser.parse_args()
    w = args.work.resolve()
    runs = w.parent.parent / "runs"
    region = runs / "single_image_region_dev"
    replay_control = args.group == "replay_mismatch"
    step2 = args.group in ("step2_single", "step2_combo")
    combo = args.group == "step2_combo"
    out = runs / "single_image_replay_control" if replay_control else region
    if step2:
        out = runs / "single_image_step2"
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
    g_dirs = dict(candidates)[selected]
    dump(w / "global-selection.json", {"seeds": [17, 29], "candidates": choices, "kd_weight": selected})
    if step2:
        methods = ()
    elif args.group == "augmentation":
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
    if args.group == "mismatch" or replay_control or combo:
        source_method, label = ("crop_replay", "replay") if replay_control or combo else ("region_uniform", "uniform")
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
        if combo and best != 0.25:
            raise ValueError("selected replay multiplier differs from the frozen 0.25")
        dump(w / f"{label}-selection.json", {"candidates": candidates, "multiplier": best})
        multipliers = (best,)
        if replay_control or combo:
            config_dirs = fits[best]
    files = _step2_jobs(w, out, args.group, g_dirs, config_dirs, reference, selected) if step2 else []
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
             "per_gpu":{"regional": 2, "step2_single": 3, "step2_combo": 2}.get(group, 1), "num_workers":4,
             "gpu_hour_budget":sys.float_info.max, "jobs":files}
    dump(w / "configs" / f"{group}.queue.json", queue)
    print(group, len(files), "fits", flush=True)


if __name__ == "__main__":
    main()
