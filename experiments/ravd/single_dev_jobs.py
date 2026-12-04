"""Materialize the paired CUB development configurations from the fitted G and gradient scales."""
from __future__ import annotations

import argparse
import fcntl
from fractions import Fraction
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
FERKD_RULES = {"ferkd_replay_max": "max", "ferkd_replay_true": "true"}
BASELINE_VARIANTS = (*FERKD_RULES, "roi_align", "explain_kd")
BASELINE_QUEUES = ("baseline_dev_ferkd", "baseline_dev_other")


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


def macro_recall(directory, *, with_fraction=False):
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
        result = score, record, list(zip(ids.tolist(), y.tolist())), [e["order_sha256"] for e in history]
        if with_fraction:
            exact = sum(Fraction(int(h), int(n)) for h, n in zip(hits, support)) / len(support)
            return (*result, exact)
        return result


def scale_target(work, method, g):
    """ROI uses G's aligned view cache. For GradCAM pass $WORK/targets/gradcam.npz to single_targets gradcam --out."""
    if method == "roi_align":
        return Path(g["teacher_view_cache"])
    kind = {"region_rank": "edges", "edge_rank": "edges", "patch_region": "patch",
            "explain_kd": "gradcam"}.get(method, "crop")
    return work / "targets" / f"{kind}.npz"


def step2_scales(work, methods, g, train_rows, initial):
    """Read each variant's gradient ratio after checking its norms, G inputs, minibatches and target."""
    from experiments.ravd.data.dataset import epoch_order, file_sha256
    from experiments.ravd.single_training import _scale_inputs

    batch_size = g["batch_size"]
    inputs = _scale_inputs(g)
    order = epoch_order(len(train_rows), 17, 1)[:8 * batch_size]
    ids = [train_rows[i]["image_id"] for i in order]
    batches = [ids[i:i + batch_size] for i in range(0, len(ids), batch_size)]
    if len(ids) != 8 * batch_size:
        raise ValueError("gradient calibration requires eight full G minibatches")
    targets = {m: scale_target(work, m, g) for m in methods}
    digests = {path: file_sha256(path) for path in set(targets.values())}
    scales = {}
    for method in methods:
        scale = read(work / "scales" / f"{method}.json")
        glob, aux = scale["global_norms"], scale["auxiliary_norms"]
        expected_method = "ferkd_replay" if method in FERKD_RULES else method
        if (len(glob) != 8 or len(aux) != 8 or not all(np.isfinite(n) and n > 0 for n in glob + aux)
                or scale["ratio"] != median(glob) / median(aux) or scale["method"] != expected_method
                or scale.get("score_type") != FERKD_RULES.get(method)
                or scale["kd_weight"] != g["method_params"].get("kd_weight", 0.25) or scale["seed"] != 17
                or scale["initial_state_sha256"] != initial or scale["image_ids"] != batches
                or scale["scale_inputs"] != inputs or scale["target_sha256"] != digests[targets[method]]):
            raise ValueError(f"gradient calibration differs from G or its target for {method}")
        scales[method] = scale["ratio"]
    return scales


def step2_config(work, out, source, method, multiplier, ratio):
    """Build a candidate from its seed's G or selected crop replay configuration."""
    name = f"cub_mnv3l_{method}_x{int(100 * multiplier)}_s{source['seed']}"
    cfg = {**source, "method": "ferkd_replay" if method in FERKD_RULES else method,
           "run_name": name, "output_dir": str(out)}
    ranked = method.removeprefix("replay_")
    scale = str(work / "scales" / f"{ranked}.json")
    target = str(scale_target(work, ranked, source))
    if method in STEP2_COMBO:
        cfg.update(coef_b=ratio * multiplier, rank_gradient_scale_path=scale, edge_targets_path=target,
                   method_params={**source["method_params"], "rank_scale_multiplier": multiplier})
    else:
        cfg.update(coef_a=ratio * multiplier, gradient_scale_path=scale, region_targets_path=target,
                   method_params={"kd_weight": source["method_params"].get("kd_weight", 0.25),
                                  "scale_multiplier": multiplier})
        if method in FERKD_RULES:
            cfg["method_params"]["score_type"] = FERKD_RULES[method]
    return cfg


def _paired_configs(work, out, group, g_dirs, source_dirs, reference, selected_kd):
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
    methods = {"step2_combo": STEP2_COMBO, "step2_single": STEP2_SINGLE, "baseline_dev": BASELINE_VARIANTS}[group]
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
    return [validate_config(step2_config(work, out, sources[s], m, x, ratios[m.removeprefix("replay_")]))
            for m, x, s in itertools.product(methods, MULTIPLIERS, (17, 29))]


def _queue(group, configs):
    occupancy = {"regional": 2, "step2_single": 3, "step2_combo": 2, "baseline_dev_ferkd": 2, "baseline_dev_other": 3}
    return {"schema": "ravd_job_queue_v1", "queue_name": f"single_{group}", "gpus": [0, 1, 2, 3],
            "per_gpu": occupancy.get(group, 1), "num_workers": 4, "gpu_hour_budget": sys.float_info.max,
            "jobs": [{"config": cfg["run_name"] + ".json"} for cfg in configs]}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    parser.add_argument("group", choices=("augmentation", "regional", "patch", "mismatch", "replay_mismatch",
                                         "step2_single", "step2_combo", "baseline_dev"))
    args = parser.parse_args(argv)
    w = args.work.resolve()
    runs = w.parent.parent / "runs"
    region = runs / "single_image_region_dev"
    replay_control = args.group == "replay_mismatch"
    baseline = args.group == "baseline_dev"
    paired_group = baseline or args.group in ("step2_single", "step2_combo")
    combo = args.group == "step2_combo"
    out = runs / "single_image_replay_control" if replay_control else region
    if paired_group:
        out = runs / ("single_image_baseline_dev" if baseline else "single_image_step2")
    for group in BASELINE_QUEUES if baseline else (args.group,):
        runner_lock = out / "_queue" / f"single_{group}" / "runner.lock"
        if runner_lock.exists():
            with runner_lock.open("r") as lock:
                fcntl.flock(lock, fcntl.LOCK_SH)
    old = runs / "confirmation_replication"
    base_dirs = {s: old / f"cub_mnv3l_sv_lr1e-04_s{s}" for s in (17, 29)}
    candidates = [(0.25, base_dirs), (0.50, {s: runs / "single_image_global_dev" / f"cub_mnv3l_g050_s{s}"
                                                for s in (17, 29)})]
    reference, choices, g_means = {}, [], {}
    for weight, dirs in candidates:
        scores, fractions = [], []
        for s, d in dirs.items():
            score, rec, ids, orders, exact = macro_recall(d, with_fraction=True)
            block = (rec["initial_state_sha256"], rec["input_sha256"], ids, orders)
            if reference.setdefault(s, block) != block:
                raise ValueError("G inputs, initialization or order differ within a paired seed")
            scores.append(score)
            fractions.append(exact)
        g_means[weight] = sum(fractions) / len(fractions)
        choices.append({"kd_weight": weight, "validation_macro_recall_by_seed": scores,
                        "mean": float(np.mean(scores))})
    selected = max(g_means, key=g_means.get)
    g_dirs = dict(candidates)[selected]
    artifacts = {w / "global-selection.json": {"seeds": [17, 29], "candidates": choices, "kd_weight": selected}}
    if paired_group:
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
        candidates, region_means = [], {}
        fits = {x: {s: region / f"cub_mnv3l_{source_method}_x{int(100*x)}_s{s}" for s in (17, 29)}
                for x in multipliers}
        for x, dirs in fits.items():
            scores, fractions = [], []
            for s, source in dirs.items():
                score, rec, ids, orders, exact = macro_recall(source, with_fraction=True)
                if (rec["initial_state_sha256"], ids, orders) != (
                    reference[s][0], reference[s][2], reference[s][3]
                ):
                    raise ValueError(f"{label} region-fit initialization or order differs from G")
                scores.append(score)
                fractions.append(exact)
            region_means[x] = sum(fractions) / len(fractions)
            candidates.append({"multiplier": x, "mean": float(np.mean(scores)), "scores": scores})
        best = max(region_means, key=region_means.get)
        if combo and best != 0.25:
            raise ValueError("selected replay multiplier differs from the frozen 0.25")
        artifacts[w / f"{label}-selection.json"] = {"candidates": candidates, "multiplier": best}
        multipliers = (best,)
        if replay_control or combo:
            config_dirs = fits[best]
    configs = _paired_configs(w, out, args.group, g_dirs, config_dirs, reference, selected) if paired_group else []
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
            configs.append(cfg)
    queues = {args.group: configs}
    if baseline:
        queues = {BASELINE_QUEUES[0]: [c for c in configs if c["method"] == "ferkd_replay"],
                  BASELINE_QUEUES[1]: [c for c in configs if c["method"] != "ferkd_replay"]}
    config_dir = w / "configs"
    artifacts.update({config_dir / (c["run_name"] + ".json"): c for c in configs})
    artifacts.update({config_dir / (name + ".queue.json"): _queue(name, members) for name, members in queues.items()})
    # Check existing artifacts before publishing any missing configs or queues.
    for path in sorted(artifacts, key=lambda p: not p.exists()):
        dump(path, artifacts[path])
    print(args.group, len(configs), "fits", flush=True)


if __name__ == "__main__":
    main()
