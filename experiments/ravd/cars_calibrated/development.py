"""Gate replay, development repeats, calibration, training and published selections."""
import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
import fcntl
import os

import numpy as np

from analysis.ravd_replay.jobs_c import _make_queue
from .. import single_training, train
from ..data import dataset as ds
from ..evaluate import write_json
from ..gcal_plan import check, read
from ..nine_development import git
from ..swint_class_mean.evaluation import l40
from ..target_audit.development import publish_gate
from . import controls, evaluation, inventory, pool
from .checks import checkpoint, history_summary, persist
from .plan import HERE, WORK, load, native

FREEZE = HERE / "frozen.json"


def published():
    commit = publish_gate()
    check(not git("status", "--porcelain", "--", "analysis/ravd_replay", "tools/run_cars_calibrated.sh"),
          "publish the clean W8 recipe and entry script")
    return commit


def precheck(commit, refs, *, gpus=(), replay=False):
    result = inventory.inspect_server(refs, gpus=gpus, replay=replay)
    root = HERE.parent
    code = {p.relative_to(root).as_posix(): ds.file_sha256(p) for p in sorted(root.rglob("*.py"))}
    return dict(commit=commit, code=train._json_sha256(code), **result)


def queue(refs, kind, *, create=False):
    specs = list(controls.specs(refs, kind))
    jobs = _make_queue(kind, [c for _, _, c in specs], per_gpu=1)
    files = {}
    for job, (_, _, c) in zip(jobs["jobs"], specs, strict=True):
        job["config"] = ("configs/" if kind == "paired" else "anchor_configs/") + job["config"]
        files[WORK / job["config"]] = c
    files[WORK / f"{kind}.json"] = jobs
    for path, data in files.items():
        if create:
            persist(path, data)
        else:
            check(train._json_sha256(read(path)) == train._json_sha256(data), f"queue drift {path}")
    return specs


def audit(refs, pre, kind):
    specs = queue(refs, kind)
    state = read(WORK / kind / "pool_state.json")
    jobs = {j["run_name"]: j for j in state["jobs"]}
    check(not state["stop_signal"] and len(jobs) == len(state["jobs"]) == len(specs)
          and set(jobs) == {c["run_name"] for _, _, c in specs}, kind + " pool coverage")
    pairs, results = {}, []
    for student, arm, c in specs:
        name, seed, dataset = c["run_name"], c["seed"], c["dataset"]
        folder = WORK / "runs" / name
        job = jobs[name]
        check(job["config_sha256"] == train.config_sha256(c) and job["status"] == "completed"
              and job["attempts"] and job["attempts"][-1]["status"] == "completed"
              and job["attempts"][-1]["gpu_uuid"].startswith("GPU-")
              and sum(a["status"] == "nan" for a in job["attempts"]) <= 1, name + " pool attempts")
        rec = read(folder / "run_record.json")
        info = history_summary(read(folder / "history.json"), c)
        check(train._json_sha256(read(folder / "config.json")) == train._json_sha256(c)
              and rec["status"] == "completed" and rec["initial_state_sha256"]
              and rec["gpu_name"] == "NVIDIA L40" and rec["code_sha256"] == pre["code"]
              and rec["input_sha256"] == inventory.inputs(refs, c)
              and rec["config_sha256"] == train.config_sha256(c)
              and rec["selected_epoch"] == info["epoch"], name + " selection or provenance")
        info["initial"] = rec["initial_state_sha256"]
        if kind == "anchors" or student == "mnv3l":
            ref = pre["archives"][native(refs, dataset, "Rc", seed)["run_name"]]
            for k in (info if kind == "anchors" else ("initial", "order")):
                check(info[k] == ref[k], f"{name} archived {k} mismatch")
        pair = info["initial"], info["order"]
        check(pairs.setdefault((student, seed), pair) == pair, name + " unpaired initialization or order")
        if c["val_bn_recal"]:
            with np.load(folder / "val_predictions_selected.npz") as chosen, \
                    np.load(folder / "val_predictions_selected_recal.npz") as recal:
                check(set(chosen.files) == set(recal.files) and "fused_probs" in chosen
                      and all(np.array_equal(chosen[k], recal[k]) for k in chosen.files), name + " BN selection")
        results.append(dict(info, student=student, arm=arm, seed=seed, run_name=name,
                            config_sha256=rec["config_sha256"], history_sha256=ds.file_sha256(folder / "history.json"),
                            record_sha256=ds.file_sha256(folder / "run_record.json"),
                            checkpoint_sha256=checkpoint(folder / "selected.pt", info["epoch"]),
                            gpu=job["attempts"][-1]["gpu_uuid"]))
    return results


def calibration(refs):
    value = controls.swin_coefficient(refs)
    report = read(controls.scale_path())
    base = controls.swin_base(refs)
    ids = [r["image_id"] for r in ds._read_manifest(base)["records"] if r["split"] == "train"]
    order = ds.epoch_order(len(ids), 17, 1)[:8 * base["batch_size"]]
    check(report["image_ids"] == [[ids[i] for i in batch] for batch in order.reshape(8, -1)],
          "Swin-T calibration batch order")
    for student in ("mnv3l", "swint"):
        for arm in ("Rc", "Mc"):
            single_training.check_calibrations(controls.config(refs, student, arm, 101))
    inventory.targets(refs, "swint")
    return dict(coef_a=value, file=ds.file_sha256(controls.scale_path()))


def receipt(name, expected):
    check(train._json_sha256(read(WORK / name)) == train._json_sha256(expected), name + " drift")


def develop(action, gpus, gpu):
    refs = load()
    check(not FREEZE.exists(), "already published")
    if action != "prepare":
        check((WORK / "precheck.json").is_file(), "prepare required")
    if action == "prepare":
        pre = precheck(git("rev-parse", "HEAD"), refs, gpus=gpus, replay=True)
        check(published() == pre["commit"], "checkout drift")
        queue(refs, "anchors", create=True)
        persist(WORK / "precheck.json", pre)
        return
    commit = published()
    pre = precheck(commit, refs, gpus=gpus, replay=action == "replay")
    receipt("precheck.json", pre)
    if action == "replay":
        with l40(gpu) as device:
            persist(WORK / "replay.json", evaluation.replay(commit, refs, device))
        return
    evaluation.require_replay(commit, refs)
    if action == "anchors":
        queue(refs, "anchors")
        pool.run("anchors", gpus)
        persist(WORK / "anchor_audit.json", audit(refs, pre, "anchors"))
        return
    anchors = audit(refs, pre, "anchors")
    receipt("anchor_audit.json", anchors)
    if action == "calibrate":
        path = controls.scale_path()
        if not path.exists():
            check(not (WORK / "scale.json").exists(), "missing registered calibration")
            path.parent.mkdir(exist_ok=True, parents=True)
            with l40(gpu) as device:
                single_training.calibrate(controls.swin_base(refs), "region_uniform",
                                          refs["templates"]["cars"]["region_targets_path"], path, device, 4)
        persist(WORK / "scale.json", calibration(refs))
        queue(refs, "paired", create=True)
        return
    scale = calibration(refs)
    receipt("scale.json", scale)
    if action == "paired":
        queue(refs, "paired")
        pool.run("paired", gpus)
        persist(WORK / "paired_audit.json", audit(refs, pre, "paired"))
        return
    check(action == "freeze", "unknown action")
    frozen = snapshot(refs, pre, anchors, scale)
    check(published() == commit, "checkout drift")
    persist(WORK / "frozen.json", frozen)


def snapshot(refs, pre, anchors, scale):
    runs = audit(refs, pre, "paired")
    receipt("paired_audit.json", runs)
    return dict(precheck=pre, anchors=anchors, scale=scale, runs=runs)


def verify():
    check(FREEZE.is_file() and (WORK / "frozen.json").is_file(), "published freeze required")
    commit = published()
    path = "experiments/ravd/cars_calibrated/frozen.json"
    parent = git("rev-parse", "HEAD^")
    check(git("diff", "--name-status", "HEAD^", "HEAD") == "A\t" + path
          and git("rev-list", "--parents", "-n", "1", "HEAD").split() == [commit, parent]
          and FREEZE.read_bytes() == (WORK / "frozen.json").read_bytes(), "selection-only commit required")
    refs = load()
    pre = precheck(parent, refs)
    receipt("precheck.json", pre)
    evaluation.require_replay(parent, refs)
    anchors = audit(refs, pre, "anchors")
    receipt("anchor_audit.json", anchors)
    scale = calibration(refs)
    receipt("scale.json", scale)
    frozen = snapshot(refs, pre, anchors, scale)
    receipt("frozen.json", frozen)
    return commit, frozen


@contextmanager
def attempt(action):
    """Preserve failures and interrupted invocations independently of pool job logs."""
    if action == "analyze":
        yield
        return
    directory = WORK / "attempts"
    directory.mkdir(exist_ok=True)
    start = datetime.now(timezone.utc).isoformat()
    path = directory / f"{action}-{start}.json"
    entry = dict(action=action, start=start, status="started")
    write_json(path, entry)
    try:
        yield
    except BaseException as exc:
        entry.update(status="failed", reason=f"{type(exc).__name__}: {exc}")
        raise
    else:
        entry.update(status="completed")
    finally:
        write_json(path, dict(entry, end=datetime.now(timezone.utc).isoformat()))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "replay", "anchors", "calibrate", "paired",
                                           "freeze", "verify", "infer", "export", "analyze"))
    action = parser.parse_args().action
    WORK.mkdir(parents=True, exist_ok=True)
    with (WORK / "workflow.lock").open("a") as lock, attempt(action):
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if action == "analyze":
            from .analysis import analyze
            persist(WORK / "analysis.json", analyze(read(WORK / "outcomes.json")))
        elif action == "verify":
            commit, _ = verify()
            persist(WORK / "verified.json", dict(commit=commit))
        elif action == "infer":
            evaluation.collect(int(os.environ.get("GPU", "0")))
        elif action == "export":
            persist(WORK / "outcomes.json", evaluation.collect())
        else:
            gpus = tuple(map(int, os.environ.get("GPUS", "0,1,2,3").split(",")))
            gpu = int(os.environ.get("GPU", gpus[0]))
            check(gpu in gpus and set(gpus) <= {0, 1, 2, 3} and len(gpus) == len(set(gpus)), "GPU selection")
            develop(action, gpus, gpu)
    print(action, "passed")


if __name__ == "__main__":
    main()
