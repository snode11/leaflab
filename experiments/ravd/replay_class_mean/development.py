"""Gate preflight, replay, epoch-1 native checks, paired training, freeze and evaluation."""
from __future__ import annotations

import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
import fcntl
import os
import subprocess
import sys

import numpy as np

from analysis.ravd_replay.jobs_c import _make_queue
from .. import train
from ..data import dataset as ds
from ..evaluate import write_json
from ..gcal_plan import check, read
from ..nine_development import git
from ..swint_class_mean.evaluation import l40
from ..target_audit.development import publish_gate
from . import controls, evaluation, inventory, pool
from .checks import checkpoint, compare_epoch1, epoch1_summary, history_summary, persist
from .plan import HERE, NEW_ARMS, SEEDS, STUDENTS, WORK, load, native

FREEZE = HERE / "frozen.json"


def published() -> str:
    commit = publish_gate()
    check(not git("status", "--porcelain", "--", "analysis/ravd_replay", "tools/run_replay_class_mean.sh"),
          "publish clean code and entry script first")
    return commit


def precheck(commit: str, refs: dict, *, gpus=(), replay: bool = False) -> dict:
    result = inventory.inspect_server(refs, gpus=gpus, replay=replay)
    root = HERE.parent
    code = {p.relative_to(root).as_posix(): ds.file_sha256(p) for p in sorted(root.rglob("*.py"))}
    return dict(commit=commit, code=train._json_sha256(code), **result)


def queue(refs: dict, kind: str, *, create: bool = False) -> list:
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


def _expected_inputs(refs: dict, pre: dict, student: str, c: dict) -> dict:
    out = dict(refs["inputs"][student])
    if out.get("gradient_scale_path") is None:
        out["gradient_scale_path"] = pre["scales"][student]
    if "control_targets_path" in c:
        out["control_targets_path"] = refs["targets"]["control_sha256"]
    else:
        out.pop("control_targets_path", None)
    return out


def run_anchors(refs: dict, gpu: int) -> None:
    specs = queue(refs, "anchors")
    with l40(gpu):
        uuid = os.environ["CUDA_VISIBLE_DEVICES"]
        check(uuid.startswith("GPU-"), "anchor GPU UUID required")
        env = dict(
            os.environ,
            CUDA_VISIBLE_DEVICES=uuid,
            CUBLAS_WORKSPACE_CONFIG=":4096:8",
            PYTHONHASHSEED="0",
            PYTHONDONTWRITEBYTECODE="1",
        )
        for _, _, c in specs:
            name = c["run_name"]
            cfg_path = WORK / "anchor_configs" / f"{name}.json"
            record_path = WORK / "runs" / "smoke_1" / name / "run_record.json"
            if record_path.is_file():
                rec = read(record_path)
                if rec.get("status") == "smoke_completed" and rec.get("config_sha256") == train.config_sha256(c):
                    continue
            cmd = [
                sys.executable, "-B", "-u", "-c",
                "import sys; from experiments.ravd.train import run_training; "
                "run_training(sys.argv[1], num_workers=4, device='cuda:0', stop_after=1)",
                str(cfg_path),
            ]
            subprocess.run(cmd, check=True, env=env)


def audit_anchors(refs: dict, pre: dict) -> list[dict]:
    specs = queue(refs, "anchors")
    results = []
    for student, _, c in specs:
        name = c["run_name"]
        folder = WORK / "runs" / "smoke_1" / name
        rec = read(folder / "run_record.json")
        history = read(folder / "history.json")
        check(len(history) == 1, f"{name} expected 1-epoch anchor history")
        ep1 = epoch1_summary(history, c)
        expected_in = _expected_inputs(refs, pre, student, c)
        check(train._json_sha256(read(folder / "config.json")) == train._json_sha256(c)
              and rec.get("status") == "smoke_completed"
              and rec.get("stopped_epoch") == 1
              and rec.get("selected_epoch") == 1
              and rec.get("gpu_name") == "NVIDIA L40"
              and str(rec.get("gpu_uuid", "")).startswith("GPU-")
              and rec.get("code_sha256") == pre["code"]
              and rec.get("input_sha256") == expected_in
              and rec.get("config_sha256") == train.config_sha256(c),
              name + " epoch-1 provenance")
        ref_name = native(refs, student, 101)["run_name"]
        ref = pre["archives"][ref_name]
        comparison = compare_epoch1(name, c, rec["initial_state_sha256"], ep1, ref["initial"], ref["epoch1"])
        results.append(dict(
            student=student,
            arm="anchor",
            seed=101,
            run_name=name,
            initial=rec["initial_state_sha256"],
            epoch1=ep1,
            checked_fields=comparison["checked_fields"],
            skipped_fields=comparison["skipped_fields"],
            config_sha256=rec["config_sha256"],
            history_sha256=ds.file_sha256(folder / "history.json"),
            record_sha256=ds.file_sha256(folder / "run_record.json"),
            checkpoint_sha256=checkpoint(folder / "selected.pt", 1),
            gpu=rec["gpu_uuid"],
        ))
    return results


def audit_paired(refs: dict, pre: dict) -> list[dict]:
    specs = queue(refs, "paired")
    check([s for s, _, _ in specs] == ["swint"] * 10 + ["mnv3l"] * 10,
          "Swin-T must precede MNv3-L in the single paired queue")
    state = read(WORK / "paired" / "pool_state.json")
    jobs = {j["run_name"]: j for j in state["jobs"]}
    check(not state["stop_signal"] and len(jobs) == len(state["jobs"]) == len(specs) == 20
          and set(jobs) == {c["run_name"] for _, _, c in specs}, "paired pool coverage")
    by_cell, results = {}, []
    for student, arm, c in specs:
        name, seed = c["run_name"], c["seed"]
        folder = WORK / "runs" / name
        job = jobs[name]
        check(job["config_sha256"] == train.config_sha256(c)
              and job["status"] == "completed"
              and job["attempts"] and job["attempts"][-1]["status"] == "completed"
              and str(job["attempts"][-1].get("gpu_uuid", "")).startswith("GPU-")
              and sum(a["status"] == "nan" for a in job["attempts"]) <= 1,
              name + " pool attempts")
        rec = read(folder / "run_record.json")
        info = history_summary(read(folder / "history.json"), c)
        expected_in = _expected_inputs(refs, pre, student, c)
        check(train._json_sha256(read(folder / "config.json")) == train._json_sha256(c)
              and rec.get("status") == "completed"
              and rec.get("initial_state_sha256")
              and rec.get("gpu_name") == "NVIDIA L40"
              and rec.get("code_sha256") == pre["code"]
              and rec.get("input_sha256") == expected_in
              and rec.get("config_sha256") == train.config_sha256(c)
              and rec.get("selected_epoch") == info["epoch"],
              name + " selection or provenance")
        info["initial"] = rec["initial_state_sha256"]

        # Check pairing against archived native crop_replay AND archived Gc / Gcal
        ref_native = pre["archives"][native(refs, student, seed)["run_name"]]
        ref_gc = refs["pairing"][student][str(seed)]
        check(info["initial"] == ref_native["initial"] == ref_gc["initial"]
              and info["order"] == ref_native["order"] == ref_gc["order"],
              name + " unpaired with archived crop_replay or Gc")

        if c["val_bn_recal"]:
            with np.load(folder / "val_predictions_selected.npz") as chosen, \
                    np.load(folder / "val_predictions_selected_recal.npz") as recal:
                check(set(chosen.files) == set(recal.files) and "fused_probs" in chosen
                      and all(np.array_equal(chosen[k], recal[k]) for k in chosen.files),
                      name + " BN recalibrated selection")
        else:
            check(not (folder / "val_predictions_selected_recal.npz").exists(),
                  name + " unexpected BN recalibration file")

        by_cell[student, seed, arm] = (c, rec, info)
        results.append(dict(
            info,
            student=student,
            arm=arm,
            seed=seed,
            run_name=name,
            config_sha256=rec["config_sha256"],
            history_sha256=ds.file_sha256(folder / "history.json"),
            record_sha256=ds.file_sha256(folder / "run_record.json"),
            checkpoint_sha256=checkpoint(folder / "selected.pt", info["epoch"]),
            gpu=job["attempts"][-1]["gpu_uuid"],
        ))

    # Verify RepR and RepM within each (student, seed) share initialization/order and differ ONLY in targets
    for student in STUDENTS:
        for seed in SEEDS:
            cr, rr, ir = by_cell[student, seed, "RepR"]
            cm, rm, im = by_cell[student, seed, "RepM"]
            check((ir["initial"], ir["order"]) == (im["initial"], im["order"]),
                  f"{student} s{seed} RepR/RepM pairing")
            diff_keys = {k for k in cr.keys() | cm.keys() if cr.get(k) != cm.get(k)}
            check(diff_keys == {"run_name", "method_params", "control_targets_path", "replay_class_mean_arm"}
                  and cm["method_params"] == dict(cr["method_params"], replay_target="class_mean")
                  and rm["input_sha256"] == dict(rr["input_sha256"],
                                                 control_targets_path=refs["targets"]["control_sha256"]),
                  f"{student} s{seed} RepR and RepM differ beyond regional target")
    return results


def receipt(name: str, expected) -> None:
    check(train._json_sha256(read(WORK / name)) == train._json_sha256(expected), name + " drift")


def snapshot(refs: dict, pre: dict, anchors: list[dict]) -> dict:
    runs = audit_paired(refs, pre)
    receipt("paired_audit.json", runs)
    return dict(precheck=pre, anchors=anchors, runs=runs)


def develop(action: str, gpus: tuple[int, ...], gpu: int) -> None:
    refs = load()
    check(not FREEZE.exists(), "already published")
    if action != "prepare":
        check((WORK / "precheck.json").is_file(), "prepare required")
    if action == "prepare":
        pre = precheck(git("rev-parse", "HEAD"), refs, gpus=gpus, replay=True)
        check(published() == pre["commit"], "checkout drift")
        queue(refs, "anchors", create=True)
        queue(refs, "paired", create=True)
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
        run_anchors(refs, gpu)
        persist(WORK / "anchor_audit.json", audit_anchors(refs, pre))
        return
    anchors = audit_anchors(refs, pre)
    receipt("anchor_audit.json", anchors)
    if action == "paired":
        queue(refs, "paired")
        pool.run("paired", gpus)
        persist(WORK / "paired_audit.json", audit_paired(refs, pre))
        return
    check(action == "freeze", "unknown action")
    frozen = snapshot(refs, pre, anchors)
    check(published() == commit, "checkout drift")
    persist(WORK / "frozen.json", frozen)


def verify() -> tuple[str, dict]:
    check(FREEZE.is_file() and (WORK / "frozen.json").is_file(), "published freeze required")
    commit = published()
    path = "experiments/ravd/replay_class_mean/frozen.json"
    parent = git("rev-parse", "HEAD^")
    check(git("diff", "--name-status", "HEAD^", "HEAD") == "A\t" + path
          and git("rev-list", "--parents", "-n", "1", "HEAD").split() == [commit, parent]
          and FREEZE.read_bytes() == (WORK / "frozen.json").read_bytes(),
          "selection-only commit required")
    refs = load()
    pre = precheck(parent, refs)
    receipt("precheck.json", pre)
    evaluation.require_replay(parent, refs)
    anchors = audit_anchors(refs, pre)
    receipt("anchor_audit.json", anchors)
    frozen = snapshot(refs, pre, anchors)
    receipt("frozen.json", frozen)
    return commit, frozen


@contextmanager
def attempt(action: str):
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
    parser.add_argument("action", choices=("prepare", "replay", "anchors", "paired",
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
            check(gpu in gpus and set(gpus) <= {0, 1, 2, 3} and len(gpus) == len(set(gpus)),
                  "GPU selection")
            develop(action, gpus, gpu)
    print(action, "passed")


if __name__ == "__main__":
    main()
