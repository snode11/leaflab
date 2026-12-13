"""Audit the sealed development pairs and freeze their selected epochs."""
from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path
from unittest.mock import patch

import numpy as np
import torch

from . import single_training, teacher, train, views
from .data import dataset as ds
from .global_teacher_view import PLANS, check, plan_for, read
from .single_stats import align, load_predictions


SOURCES = {("modern_ft_mnv3l_mech", "G_modern"): "G",
           ("modern_ft_mnv3l_bnfix", "region_uniform_val_recal"): "R"}


def controls(stage1, dataset="aircraft"):
    plan = plan_for(dataset)
    jobs = {}
    for job in stage1["preregistration"]["record"]["jobs"]:
        c = job["train_config"]
        arm = SOURCES.get((job["group"], job["arm"]))
        if not arm or c["dataset"] != dataset:
            continue
        key = arm, c["seed"]
        check(key not in jobs and train.config_sha256(c) == job["config_sha256"], "Stage 1 identity")
        check(c["student_backbone"] == plan["student"] and c["recipe"] == plan["recipe"]
              and c["val_bn_recal"] and c["selection_source"] == "recal" and c["epochs"] == 60
              and c["selection_metric"] == "macro_recall" and "global_teacher_source" not in c
              and c["method"] == {"G": "A", "R": "region_uniform"}[arm], "Stage 1 recipe")
        jobs[key] = c
    seeds = sorted(s for arm, s in jobs if arm == "G")
    check(len(seeds) == 5 and seeds == sorted(s for arm, s in jobs if arm == "R"), "Stage 1 seeds")
    if dataset == "cub":
        check(seeds == [101, 211, 307, 401, 503], "CUB seed IDs")
    return jobs, seeds


def variant(c):
    result = train.validate_config({**c, "global_teacher_source": "full_frame"})
    check(result == {**c, "global_teacher_source": "full_frame"}, "unexpected configuration diff")
    return result


def same(a, b):
    return a.shape == b.shape and a.dtype == b.dtype and a.numpy().tobytes() == b.numpy().tobytes()


def audit_teacher(g, r, dataset="aircraft"):
    check(g["dataset"] == r["dataset"] == plan_for(dataset)["dataset"], "teacher dataset")
    manifest = ds._read_manifest(g)
    ds.require_development_manifest(manifest)
    directory = Path(g["formal_head_path"]).parent
    report = read(directory / "teacher_report.json")
    check(report["split_manifest_sha256"] == ds.file_sha256(g["manifest_path"]), "head manifest")
    for name in ("formal_head.npz", "train_global.npz", "train_views.npz", "val_global.npz", "val_views.npz"):
        check(ds.file_sha256(directory / name) == report["artifact_sha256"][name], name)
    if dataset == "cub":
        for name, digest in report["artifact_sha256"].items():
            check(ds.file_sha256(directory / name) == digest, name)
    with np.load(directory / "formal_head.npz") as head:
        W, b = head["W"], head["b"]
    metrics = {}
    for split in ("train", "val"):
        rows = [row for row in manifest["records"] if row["split"] == split]
        ids, labels = [row["image_id"] for row in rows], [row["label"] for row in rows]
        x, xm = teacher.load_cache(directory / f"{split}_global.npz", ids)
        v, vm = teacher.load_cache(directory / f"{split}_views.npz", ids)
        for arrays, meta in ((x, xm), (v, vm)):
            check(meta["dataset"] == dataset and meta["split"] == split and meta["labels"] == labels
                  and meta["split_manifest_sha256"] == report["split_manifest_sha256"]
                  and meta["encoder_sha256"] == report["encoder_sha256"], "teacher provenance")
            check(arrays["features"].dtype == np.float32 and np.isfinite(arrays["features"]).all(), "features")
        check(xm["oriented_sizes"] == vm["oriented_sizes"] and len(rows) == len(vm["view_boxes"]), "sizes")
        for (w, h), boxes in zip(vm["oriented_sizes"], vm["view_boxes"], strict=True):
            check(boxes[0] == [0, 0, w, h] and boxes == list(map(list, views.grid_boxes(w, h))), "grid")
        metrics[split + "_rows"] = len(rows)
        if split == "val":
            y = np.asarray(labels)
            for key, features in (("center_crop", x["features"]), ("full_frame", v["features"][:, 0])):
                hit = teacher.head_logits(features, W, b).argmax(axis=1) == y
                metrics[key] = float(np.mean([hit[y == i].mean() for i in np.unique(y)]))
            continue
        check(all(Path(g[k]) == directory / name for k, name in (
            ("formal_head_path", "formal_head.npz"), ("teacher_global_cache", "train_global.npz"),
            ("teacher_view_cache", "train_views.npz"))), "training file identity")
        args = (dataset, ids, labels, W, b)
        raw = torch.from_numpy(teacher.head_logits(x["features"], W, b).astype(np.float32))
        full = ds._global_teacher_logits(variant(g), *args)
        expected = torch.from_numpy(teacher.head_logits(v["features"][:, 0], W, b).astype(np.float32))
        check(same(full, expected) and not same(raw, full), "view zero target")
        v["features"][:, 0] = x["features"]
        with patch.object(teacher, "load_cache", side_effect=[(v, vm), (x, xm)]):
            check(same(raw, ds._global_teacher_logits(variant(g), *args)), "center replay")
        for cfg, factory, key in ((g, lambda c: ds.RAVDDataset(c, "train"), "t_views"),
                                  (r, single_training.SingleImageTrainingData, "targets")):
            original, prime = factory(cfg), factory(variant(cfg))
            check(same(raw, original.t_glob) and same(full, prime.t_glob), "global logits")
            check(same(getattr(original, key), getattr(prime, key)), key)
    if dataset == "cub":
        for key, target in (("full_frame", 0.898), ("center_crop", 0.899)):
            check(abs(metrics[key] - target) <= 0.002, f"CUB validation MR {key}: {metrics[key]}")
    return metrics


def selected(path, config):
    check(read(path / "config.json") == config, f"{path.name} config diff")
    record, history = read(path / "run_record.json"), read(path / "history.json")
    check(record["config_sha256"] == train.config_sha256(config) and record["status"] == "completed"
          and record["gpu_name"] == "NVIDIA L40", path.name)
    check([x["epoch"] for x in history] == list(range(1, config["epochs"] + 1))
          and all("nonfinite" not in x for x in history), "incomplete or nonfinite training")
    json.dumps(history, allow_nan=False)
    best = max(history, key=lambda h: h["val_metrics"]["macro_recall"])
    model = torch.load(path / "selected.pt", map_location="cpu", weights_only=True)
    check(best["epoch"] == record["selected_epoch"] == model["epoch"], "selection mismatch")
    check(all(torch.isfinite(t).all() for t in model["model_state_dict"].values()), "nonfinite checkpoint")
    plain = path / "val_predictions_selected.npz"
    with np.load(plain) as a, np.load(path / "val_predictions_selected_recal.npz") as b:
        check(set(a.files) == set(b.files), "prediction fields")
        for k in a.files:
            x, y = a[k], b[k]
            check(x.shape == y.shape and x.dtype == y.dtype and x.tobytes() == y.tobytes(), k)
            if x.dtype.kind == "f":
                check(np.isfinite(x).all(), k)
    return ({"epoch": best["epoch"], "val_mr": best["val_metrics"]["macro_recall"]},
            record, history, load_predictions(plain))


def audit(stage1, original_dirs, work, dataset="aircraft"):
    jobs, seeds = controls(stage1, dataset)
    checks = {v["run_name"]: v for v in stage1["test_checkpoints"]}
    teacher_mr = audit_teacher(jobs["G", seeds[0]], jobs["R", seeds[0]], dataset)
    rows = []
    val = {k: {} for k in ("G", "R", "G_prime", "R_prime")}
    for (arm, seed), c in sorted(jobs.items()):
        check({**c, "seed": 0, "run_name": ""} == {**jobs[arm, seeds[0]], "seed": 0, "run_name": ""},
              "recipe differs across seeds")
        name = c["run_name"]
        old, new = original_dirs[arm] / name, work / "runs" / name
        check(ds.file_sha256(old / "selected.pt") == checks[name]["checkpoint_sha256"], "Stage 1 selection")
        a, ar, ah, val[arm][seed] = selected(old, c)
        b, br, bh, val[arm + "_prime"][seed] = selected(new, variant(c))
        check(ar["input_sha256"] == br["input_sha256"] == train._provenance(c, torch.device("cpu"))["input_sha256"],
              "input provenance")
        check(ar["initial_state_sha256"] == br["initial_state_sha256"], "student initialization")
        for x, y in zip(ah, bh, strict=True):
            check(all(x[k] == y[k] for k in ("order_sha256", "lr_head", "lr_encoder", "steps", "samples")),
                  "schedule or order mismatch")
        rows.append({"arm": arm, "seed": seed, "run_name": name, "center_crop": a, "full_frame": b})
    data = align(val)
    for row in rows:
        for key, suffix in (("center_crop", ""), ("full_frame", "_prime")):
            score = data.metrics[row["arm"] + suffix][row["seed"]].macro_recall
            check(float(score) == row[key]["val_mr"], "selected validation MR mismatch")
    return {"plan": plan_for(dataset), "seeds": seeds, "teacher_validation_mr": teacher_mr, "pairs": rows,
            "config_diff": {"global_teacher_source": {"default": "center_crop", "explicit": "full_frame"}},
            "region_coefficient": jobs["R", seeds[0]]["coef_a"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", choices=PLANS, default="aircraft")
    parser.add_argument("--stage1-evaluation-commit")
    for key in ("stage1", "g_runs", "r_runs", "work", "output"):
        parser.add_argument(key, type=Path)
    args = parser.parse_args()
    if args.dataset == "cub":
        check(args.output.resolve() == (args.work / "frozen.json").resolve()
              and not args.output.resolve().is_relative_to(Path(__file__).resolve().parents[2]),
              "CUB audit output must be outside the repository in WORK/frozen.json")
    result = audit(read(args.stage1), {"G": args.g_runs, "R": args.r_runs}, args.work, args.dataset)
    for row in result["pairs"]:
        check(row["center_crop"]["val_mr"] - row["full_frame"]["val_mr"] <= 0.05,
              f"review development drop before freezing {row['run_name']}")
    if args.dataset == "cub":
        commits = {"training": subprocess.check_output(["git", "rev-parse", "HEAD"], text=True,
                                                        cwd=Path(__file__).parent).strip(),
                   "stage1_evaluation": args.stage1_evaluation_commit}
        for arm, folder in (("G", args.g_runs), ("R", args.r_runs)):
            ids = {read(folder / p["run_name"] / "run_record.json").get("commit")
                   for p in result["pairs"] if p["arm"] == arm}
            commits[arm] = ids.pop() if len(ids) == 1 else None
        result["source_commits"] = commits
    else:
        result["source_commits"] = {
            "training": "6bc383da8fa1cb37fbd34896a0a8446777343f10",
            "G": "d47eedbe7b476da7db5f17c917931a7bff3f4159",
            "R": "7398375883656908cc14daefb7f8b04a5a942e5d",
            "stage1_evaluation": "1bf7bfdfe2064f7e8ee9c28f96a82a5a91b52036",
        }
    label = {"aircraft": "Aircraft", "cub": "CUB"}[args.dataset]
    result["head"] = {
        "development": f"Stage 1 {label} formal_head.npz fitted on the sealed development training rows.",
        "evaluation": "Stage 1 formal training head provenance only. Evaluate frozen students without a teacher.",
    }
    entries = []
    for pair in result["pairs"]:
        name = pair["run_name"]
        root = args.work / "runs" / name
        entries.append({"run_name": name, "checkpoint_name": "selected.pt",
                        "checkpoint_sha256": ds.file_sha256(root / "selected.pt"),
                        "config_sha256": train.config_sha256(read(root / "config.json"))})
    with args.output.open("x", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, allow_nan=False, indent=2)
        f.write("\n")
    with (args.work / "verification_inputs.json").open("x", encoding="utf-8") as f:
        json.dump({"stage1": ds.file_sha256(args.stage1), "freeze": ds.file_sha256(args.output),
                   "checkpoints": entries}, f)


if __name__ == "__main__":
    main()
