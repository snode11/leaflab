"""Validate archived inputs and freeze only paired development selections."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess

import numpy as np
import torch

from . import single_flip, single_region, single_stats, single_training, train
from .data import dataset as ds
from .gcal_development import save
from .gcal_launch import finite
from .gcal_plan import check, read
from .global_view_development import same, selected
from .nine_plan import DATASETS, PLAN, SEEDS

WORK = Path("outputs/ravd/nine")
FROZEN = Path("experiments/ravd/nine/frozen.json")


def git(*args):
    return subprocess.check_output(["git", *args], text=True).strip()


def native_name(d, s):
    prefix = "w8_cars" if d == "cars" else f"bnfix_val_recal_{d}"
    return f"{prefix}_dinov2_mnv3l_region_uniform_s{s}"


def variant(c, arm):
    d, s = c["dataset"], c["seed"]
    check(d in DATASETS and s in SEEDS and c["run_name"] == native_name(d, s)
          and c["method"] == "region_uniform" and c["recipe"] == "modern_ft"
          and c["student_backbone"] == "mobilenet_v3_large" and c["input_resolution"] == 352
          and c["epochs"] == 60 and c["val_bn_recal"] is True and c["selection_source"] == "recal"
          and c["selection_metric"] == "macro_recall" and ds.global_teacher_source(c) == "center_crop"
          and c["method_params"] == {"kd_weight": .25, "scale_multiplier": .25}, "native RegKL required")
    check(arm == "G9" or (arm == "Rcal" and d != "cars") or (arm == "repeat" and s == 101), "arm")
    name = c["run_name"] + "_repeat" if arm == "repeat" else f"nine_{d}_{arm}_s{s}"
    changes = dict(run_name=name, output_dir=str((WORK / "runs").resolve()))
    if arm == "G9":
        changes["method"] = single_region.G9
    if arm == "Rcal":
        changes["method_params"] = dict(c["method_params"], global_target="formal_cal")
    cfg = train.validate_config({**c, **changes})
    restored = dict(cfg, run_name=c["run_name"], output_dir=c["output_dir"])
    if arm == "G9":
        check(restored["method"] == "region_uniform_global", "G9 target")
        restored["method"] = "region_uniform"
    elif arm == "Rcal":
        restored["method_params"] = restored["method_params"].copy()
        check(restored["method_params"].pop("global_target") == "formal_cal", "global target")
    check(json.dumps(restored, sort_keys=True) == json.dumps(c, sort_keys=True), "unexpected config diff")
    return cfg


def archive(path):
    c, rec = read(path / "config.json"), read(path / "run_record.json")
    check(path.name == c["run_name"] and rec["config_sha256"] == train.config_sha256(c)
          and rec["status"] == "completed" and rec["gpu_name"] == "NVIDIA L40", path.name)
    return train.validate_config(c), rec


def targets(c, gc, tau):
    raw = single_training.SingleImageTrainingData(c)
    g9 = single_training.SingleImageTrainingData(variant(c, "G9"))
    check(same(raw.t_glob, g9.t_glob) and same(raw.targets, g9.targets)
          and raw.image_ids == g9.image_ids and raw.targets.shape == (len(raw), 9, raw.num_classes)
          and torch.isfinite(g9.t_glob).all(), "G9 data")
    if gc is not None:
        rc = single_training.SingleImageTrainingData(variant(c, "Rcal"))
        reference = single_flip.training_data(gc, ds.RAVDDataset(gc, "train")).data
        folds = [r["fold"] for _, r in raw.rows]
        expected = torch.from_numpy((raw.t_glob.numpy() / np.array(tau)[folds, None]).astype("f4"))
        check(same(raw.targets, rc.targets) and reference.image_ids == rc.image_ids == raw.image_ids
              and same(rc.t_glob, reference.t_glob) and same(rc.t_glob, expected), "Rcal/Gcal targets")
    return list(raw.targets.shape)


def jobs(roots, audit_inputs=False):
    frozen = read(Path(__file__).with_name("gcal") / "frozen.json")
    jobs, shapes = {}, {}
    for d in DATASETS:
        for s in SEEDS:
            path = Path(roots[d]) / native_name(d, s)
            c, rec = archive(path)
            check(c["coef_a"] == roots["lambda"][d] and (d, s) == (c["dataset"], c["seed"]), "lambda or pair")
            if s == 101:
                ref = c
                ds.require_development_manifest(ds._read_manifest(c), c["image_root"])
                single_training.check_calibrations(c)
                inputs = train._provenance(c, torch.device("cpu"))["input_sha256"]
            check(c == dict(ref, seed=s, run_name=path.name) and inputs == rec["input_sha256"], path.name)
            gc = tau = None
            if d != "cars":
                row, = [r for r in frozen["pairs"] if (r["dataset"], r["seed"]) == (d, s)]
                gc, gr = archive(Path(roots["gcal"]) / row["run_name"])
                check(gc["method"] == "A" and gc["method_params"]["global_target"] == "formal_cal"
                      and gc["epochs"] == 60 and gr["selected_epoch"] == row["epoch"]
                      and row["native_names"]["R"] == path.name and row["coef_a"] == c["coef_a"]
                      and all(gc[k] == c[k] for k in ("manifest_path", "teacher_global_cache", "formal_head_path",
                                                       "seed", "dataset", "recipe", "student_backbone"))
                      and all(inputs[k] == v for k, v in gr["input_sha256"].items()), "Gcal source")
                tau = frozen["precheck"]["datasets"][d]["tau"]
                with np.load(Path(c["formal_head_path"]).with_name("oof_heads.npz")) as heads:
                    check(np.array_equal(heads["tau"], tau), "Gcal temperatures")
            if audit_inputs and s == 101:
                shapes[d] = targets(c, gc, tau)
            for arm in ["G9"] + (["Rcal"] if gc else []) + (["repeat"] if s == 101 else []):
                cfg = variant(c, arm)
                jobs[cfg["run_name"]] = (cfg, arm, path, rec)
    check(len(jobs) == 28, "coverage")
    return jobs, shapes


def compare(name, old, new):
    for a, b in zip(old, new, strict=True):
        for field in ("val_metrics", "val_metrics_raw"):
            for k in sorted(a[field].keys() | b[field].keys()):
                x, y = a[field].get(k), b[field].get(k)
                check(json.dumps(x) == json.dumps(y),
                      f"{name} epoch {a['epoch']} {field}.{k}: {x!r} vs {y!r}")


def audit():
    pre = read(WORK / "precheck.json")
    expected, _ = jobs(read(WORK / "sources.json"))
    pool = read(WORK / "pool/pool_state.json")["jobs"]
    check(len(pool) == 28 and {j["run_name"] for j in pool} == set(expected), "queue coverage")
    rows = []
    for job in pool:
        name = job["run_name"]
        cfg, arm, old, native = expected[name]
        p = WORK / "runs" / name
        attempt = job["attempts"][-1]
        check(attempt["gpu_uuid"] and attempt["status"] == job["status"], name)
        row = dict(dataset=cfg["dataset"], seed=cfg["seed"], arm=arm, run_name=name, native=old.name,
                   coef_a=cfg["coef_a"], status=job["status"], attempts=[
                       {k: a[k] for k in ("gpu", "gpu_uuid", "start_utc", "end_utc", "status", "failure_kind")}
                       for a in job["attempts"]])
        rows.append(row)
        if job["status"] == "nan" and arm != "repeat":
            check("nonfinite" in read(p / "history.json")[-1], name)
            continue
        check(job["status"] == "completed", name)
        meta, rec, history, pred = selected(p, cfg)
        check(rec["initial_state_sha256"] == native["initial_state_sha256"]
              and rec["input_sha256"] == native["input_sha256"], f"{name} initialization or inputs")
        archived = read(old / "history.json")
        if arm == "repeat":
            compare(name, archived, history)
            check(meta["epoch"] == native["selected_epoch"], f"{name} selected epoch")
            row["identical_epochs"] = len(history)
        for x, y in zip(archived, history, strict=True):
            for k in ("order_sha256", "lr_head", "lr_encoder", "steps", "samples"):
                check(x[k] == y[k], f"{name} epoch {x['epoch']} {k}")
        mr = single_stats.align({arm: {cfg["seed"]: pred}}, n_seeds=1).metrics[arm][cfg["seed"]].macro_recall
        check(float(mr) == meta["val_mr"], f"{name} validation MR")
        row.update(meta, seconds=rec["total_seconds"], checkpoint_blob=git("hash-object", str(p / "selected.pt")))
    for d in DATASETS:
        for arm in (["G9", "Rcal"] if d != "cars" else ["G9"]):
            check(sum(r["status"] == "completed" for r in rows if (r["dataset"], r["arm"]) == (d, arm)) >= 4,
                  f"{d} {arm} insufficient pairs")
    return dict(plan=PLAN, training_commit=pre["commit"], runs=rows)


def verify(commit):
    check(git("rev-parse", "HEAD") == git("rev-parse", "@{upstream}") == commit
          and git("log", "-1", "--format=%H", "--", str(FROZEN)) == commit
          and not git("diff", "HEAD", "--", "experiments/ravd", "tools/gpu_pool.py"), "freeze checkout")
    frozen = read(FROZEN)
    check(frozen == read(WORK / "frozen.json") == audit(), "freeze replay")
    return frozen


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["prepare", "smoke", "queue", "freeze", "verify"])
    parser.add_argument("--commit")
    args = parser.parse_args()
    if args.action == "verify":
        verify(args.commit)
        save(WORK / "verified.json", dict(commit=args.commit, utc=datetime.now(timezone.utc).isoformat()))
        return
    commit = git("rev-parse", "HEAD")
    check(commit == git("rev-parse", "@{upstream}") and not git("diff", "HEAD"), "unpublished code")
    if args.action == "freeze":
        save(WORK / "frozen.json", audit())
        return
    configs, shapes = jobs(read(WORK / "sources.json"), args.action == "prepare")
    if args.action == "prepare":
        save(WORK / "precheck.json", dict(commit=commit, shapes=shapes, plan=PLAN))
        return
    pre = read(WORK / "precheck.json")
    check(pre["commit"] == commit and pre["plan"] == PLAN, "precheck")
    if args.action == "smoke":
        import os
        uuid = os.environ["CUDA_VISIBLE_DEVICES"]
        check(uuid.startswith("GPU-") and torch.cuda.get_device_name(0) == "NVIDIA L40", "smoke GPU")
        for arm in ("G9", "Rcal"):
            name = f"nine_aircraft_{arm}_s101"
            cfg = configs[name][0]
            rec = train.run_training(cfg, run_root=WORK, stop_after=1)
            entry, = read(WORK / "smoke_1" / name / "history.json")
            check(rec["status"] == "smoke_completed" and finite(entry) and "local" in entry["loss_components"]
                  and entry["steps"] == pre["shapes"]["aircraft"][0] // cfg["batch_size"], name)
            save(WORK / f"{arm}_smoke.json", dict(gpu_uuid=uuid, coef_a=cfg["coef_a"], shape=pre["shapes"]["aircraft"],
                                                   losses=entry["loss_components"], seconds=entry["wall_seconds"]))
        return
    for arm in ("G9", "Rcal"):
        check(read(WORK / f"{arm}_smoke.json")["coef_a"] == configs[f"nine_aircraft_{arm}_s101"][0]["coef_a"],
              "smoke gate")
    (WORK / "configs").mkdir()
    queue = []
    for name, (cfg, arm, _, _) in configs.items():
        path = Path("configs") / (name + ".json")
        save(WORK / path, cfg)
        queue.append(dict(config=str(path), run_name=name, arm=arm))
    save(WORK / "queue.json", dict(schema="ravd_job_queue_v1", queue_name="nine", jobs=queue))


if __name__ == "__main__":
    main()
