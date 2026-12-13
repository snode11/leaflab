"""Validate development targets and audit paired Gc checkpoints before freezing."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import subprocess

import numpy as np
import torch

from . import single_flip, train
from .data import dataset as ds
from .gcal_plan import PLAN, check, read
from .global_view_development import SOURCES, same, selected
from .single_stats import align

WORK = Path("outputs/ravd/gcal")


def save(path, value):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, ensure_ascii=False, allow_nan=False, indent=2)
        stream.write("\n")


def native_name(d, arm, seed):
    if arm == "G":
        return f"e4_mech_val_recal_{d}_dinov2_mnv3l_G_modern_s{seed}"
    return f"bnfix_val_recal_{d}_dinov2_mnv3l_region_uniform_s{seed}"


def controls(stage1, roots=None):
    expected = {(d, a, s) for d in PLAN["datasets"] for a in ("G", "R") for s in PLAN["seeds"]}
    jobs = {}

    def register(key, cfg, digest):
        d, a, s = key
        check(key not in jobs and train.config_sha256(cfg) == digest, "native config identity")
        check(cfg["run_name"] == native_name(d, a, s) and cfg["dataset"] == d and cfg["seed"] == s
              and cfg["student_backbone"] == PLAN["student"] and cfg["recipe"] == PLAN["recipe"]
              and cfg["input_resolution"] == 352 and cfg["epochs"] == 60 and cfg["val_bn_recal"] is True
              and cfg["selection_source"] == "recal" and cfg["selection_metric"] == "macro_recall"
              and cfg["method"] == {"G": "A", "R": "region_uniform"}[a]
              and "global_teacher_source" not in cfg
              and cfg["method_params"].get("global_target", "formal_raw") == "formal_raw", str(key))
        jobs[key] = train.validate_config(cfg)

    if stage1 is not None:
        for job in stage1["preregistration"]["record"]["jobs"]:
            cfg = job["train_config"]
            arm = SOURCES.get((job["group"], job["arm"]))
            if arm and cfg["dataset"] in PLAN["datasets"]:
                register((cfg["dataset"], arm, cfg["seed"]), cfg, job["config_sha256"])
    else:
        for d, a, s in expected:
            path = roots[a] / native_name(d, a, s)
            register((d, a, s), read(path / "config.json"), read(path / "run_record.json")["config_sha256"])
    check(set(jobs) == expected, "native coverage")
    for (d, a, s), c in jobs.items():
        ref = jobs[d, a, PLAN["seeds"][0]]
        check(c == dict(ref, run_name=c["run_name"], seed=s), "native recipe differs by seed")
    return jobs


def variant(c):
    check(c["method"] == "A" and "global_teacher_source" not in c
          and c["method_params"].get("global_target", "formal_raw") == "formal_raw", "native G required")
    name = f"gcal_val_recal_{c['dataset']}_dinov2_mnv3l_G_modern_cal_s{c['seed']}"
    params = {**c["method_params"], "global_target": "formal_cal"}
    result = train.validate_config({**c, "run_name": name, "method_params": params})
    check(result == {**c, "run_name": name, "method_params": {**c["method_params"], "global_target": "formal_cal"}}
          and name != c["run_name"], "unexpected configuration diff")
    return result


def write_configs(jobs, work):
    folder = work / "configs"
    folder.mkdir(parents=True)
    for (d, arm, seed), c in sorted(jobs.items()):
        if arm == "G":
            cfg = variant(c)
            save(folder / (cfg["run_name"] + ".json"), cfg)


def _targets(c):
    directory = Path(c["formal_head_path"]).parent
    report = read(directory / "teacher_report.json")
    manifest = ds._read_manifest(c)
    ds.require_development_manifest(manifest)
    check(ds.file_sha256(c["manifest_path"]) == report["split_manifest_sha256"], "teacher manifest")
    check(all((Path(c["image_root"]) / r["path"]).is_file() for r in manifest["records"]), "missing image")
    for k, filename in (("formal_head_path", "formal_head.npz"), ("teacher_global_cache", "train_global.npz"),
                        ("teacher_view_cache", "train_views.npz")):
        check(Path(c[k]) == directory / filename and filename in report["artifact_sha256"], k)
    for name, digest in report["artifact_sha256"].items():
        check(ds.file_sha256(directory / name) == digest, f"teacher digest {directory / name}")
    with np.load(directory / "oof_heads.npz") as heads:
        tau = heads["tau"]
    check(tau.shape == (5,) and np.isfinite(tau).all() and (tau > 0).all(), "teacher tau")
    cfg = variant(c)
    data = ds.RAVDDataset(c, "train")
    cached = data.t_glob.clone()
    raw = single_flip.training_data(c, data)
    cal = single_flip.training_data(cfg, ds.RAVDDataset(cfg, "train"))
    for left, right, skip in ((raw, cal, "data"), (raw.data, cal.data, "t_glob")):
        check(vars(left).keys() == vars(right).keys(), "training fields")
        for key, value in vars(left).items():
            if key != skip:
                other = getattr(right, key)
                check(same(value, other) if torch.is_tensor(value) else value == other, key)
    x, y = raw.data.t_glob, cal.data.t_glob
    check(same(x, cached) and x.shape == y.shape, "raw targets or shape")
    folds = [row["fold"] for _, row in data.rows]
    check(same(y, torch.from_numpy((cached.numpy() / tau[folds, None]).astype(np.float32))), "fold scaling")
    check(torch.equal(x.argmax(1), y.argmax(1)), "teacher top-1 changed")
    metrics = {"tau": tau.tolist(), "shape": list(x.shape), "top1_unchanged": len(x),
               "teacher_sha256": report["artifact_sha256"], "other_fields_identical": True,
               "raw_bitwise": True, "fold_scaling_bitwise": True}
    for name, t in (("raw", x), ("cal", y)):
        check(torch.isfinite(t).all(), "nonfinite target")
        error = (t.softmax(1).sum(1) - 1).abs().max().item()
        check(error <= 1e-6, "softmax normalization")
        metrics[name + "_max_sum_error"] = error
        logp = t.double().log_softmax(1)
        metrics[name + "_entropy_nats"] = -(logp.exp() * logp).sum(1).mean().item()
    return metrics


def precheck(jobs, work):
    result = {"datasets": {}, "configs": {}, "missing_native": {}}
    for (d, a, s), c in sorted(jobs.items()):
        native = Path(c["output_dir"]) / c["run_name"]
        missing = [f for f in ("history.json", "selected.pt") if not (native / f).is_file()]
        if missing:
            result["missing_native"][c["run_name"]] = missing
        if a != "G":
            continue
        cfg = variant(c)
        name = cfg["run_name"]
        check(train.validate_config(work / "configs" / (name + ".json")) == cfg, "config replay")
        if d not in result["datasets"]:
            result["datasets"][d] = _targets(c)
            result["datasets"][d]["input_sha256"] = train._provenance(cfg, torch.device("cpu"))["input_sha256"]
        record = native / "run_record.json"
        old = read(record)["input_sha256"] if record.exists() else None
        result["configs"][name] = {"config_sha256": train.config_sha256(cfg),
                                   "input_matches_G": old == result["datasets"][d]["input_sha256"] if old else None}
    check(len(result["configs"]) == 10, "Gc coverage")
    return dict(result, passed=True)


def audit(stage1, work):
    status = read(work / "queue_status.json")
    check(len(status["runs"]) == 10 and all(v["status"] == "completed" for v in status["runs"].values()),
          "incomplete queue or failed run")
    jobs = controls(read(stage1))
    pre = read(work / "precheck.json")
    check(pre["passed"] and pre["stage1"] == ds.file_sha256(stage1), "precheck provenance")
    checks = {v["run_name"]: v for v in read(stage1)["test_checkpoints"]}
    pairs = []
    for (d, arm, s), c in sorted(jobs.items()):
        if arm != "G":
            continue
        cfg = variant(c)
        name = cfg["run_name"]
        old, new = Path(c["output_dir"]) / c["run_name"], work / "runs" / name
        check(name in status["runs"] and ds.file_sha256(old / "selected.pt") ==
              checks[c["run_name"]]["checkpoint_sha256"], "native checkpoint")
        g, gr, gh, gp = selected(old, c)
        gc, cr, ch, cp = selected(new, cfg)
        check(gr["initial_state_sha256"] == cr["initial_state_sha256"], "initialization")
        check(cr["input_sha256"] == pre["datasets"][d]["input_sha256"] and
              cr["config_sha256"] == pre["configs"][name]["config_sha256"], "precheck mismatch")
        for x, y in zip(gh, ch, strict=True):
            check(all(x[k] == y[k] for k in ("order_sha256", "lr_head", "lr_encoder", "steps", "samples")),
                  f"schedule or order {name} epoch {x['epoch']}")
        val = align({"G": {s: gp}, "Gc": {s: cp}}, n_seeds=1)
        for label, metadata in (("G", g), ("Gc", gc)):
            check(float(val.metrics[label][s].macro_recall) == metadata["val_mr"], "validation MR")
        check(gc["val_mr"] >= g["val_mr"] - 0.05, f"development drop over 5 pp {name}")
        pairs.append({"dataset": d, "seed": s, "run_name": name, **gc, "G": g,
                      "native_names": {a: jobs[d, a, s]["run_name"] for a in ("G", "R")},
                      "coef_a": jobs[d, "R", s]["coef_a"], "checkpoint_name": "selected.pt",
                      "config_sha256": cr["config_sha256"], "checkpoint_sha256": ds.file_sha256(new / "selected.pt"),
                      "input_matches_G": gr["input_sha256"] == cr["input_sha256"]})
    sources = read(Path(__file__).with_name("global_view") / "frozen.json")["source_commits"]
    return {"plan": PLAN, "seeds": PLAN["seeds"], "pairs": pairs, "precheck": pre,
            "source_commits": {**sources, "training": pre["commit"]}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "audit"))
    parser.add_argument("stage1", type=Path)
    parser.add_argument("--work", type=Path, default=WORK)
    args = parser.parse_args()
    if args.action == "prepare":
        jobs = controls(read(args.stage1))
        write_configs(jobs, args.work)
        value = precheck(jobs, args.work)
        value.update(stage1=ds.file_sha256(args.stage1),
                     commit=subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip())
        save(args.work / "precheck.json", value)
    else:
        frozen = audit(args.stage1, args.work)
        save(args.work / "frozen.json", frozen)
        path = Path(__file__).with_name("gcal") / "frozen.json"
        path.parent.mkdir(exist_ok=True)
        save(path, frozen)


if __name__ == "__main__":
    main()
