"""Check the archived endpoints, compute rho, train the shrunk students and summarize validation."""
import argparse
import fcntl
import os
from pathlib import Path
import subprocess
import sys

import torch

from analysis.ravd_replay.jobs_c import _make_queue
from tools.gpu_pool import GpuLockManager, NvidiaSmiProbe
from .. import train
from ..cars_calibrated import pool
from ..cars_calibrated.checks import persist
from ..gcal_plan import check, read
from ..target_audit.development import LOCKS, publish_gate
from ..target_audit.references import order_digest
from . import controls, segment
from .plan import FIXED, PAIRS, SEEDS, WORK, endpoints

COMPARED = ("order_sha256", "steps", "samples", "loss_components", "val_metrics", "val_metrics_raw",
            "lr_head", "lr_encoder")


def mean_config(student, dataset, seed):
    row = endpoints()[student, dataset, seed, "M"]
    c = train.validate_config(Path(row["folder"]) / "config.json")
    check(train.config_sha256(c) == row["config_sha256"], row["run_name"] + " config")
    return c


def summary(path, epoch=None):
    """Selected validation metrics of one completed 60-epoch run."""
    rec, history = read(path / "run_record.json"), read(path / "history.json")
    check(rec["status"] == "completed" and not any("nonfinite" in h for h in history), f"{path} incomplete")
    best = max(history, key=lambda h: h["val_metrics"]["macro_recall"])
    check(best["epoch"] == rec["selected_epoch"] and epoch in (None, best["epoch"]), f"{path} selection")
    return dict(epoch=best["epoch"], macro_recall=best["val_metrics"]["macro_recall"], order=order_digest(history),
                initial=rec["initial_state_sha256"], code=rec["code_sha256"])


def prepare():
    """List every problem at once. Endpoints without final weights are queued for an exact repeat."""
    publish_gate()
    problems, missing = [], []
    for (student, dataset, seed, arm), row in endpoints().items():
        path = Path(row["folder"])
        try:
            c = read(path / "config.json")
            check(train.config_sha256(c) == row["config_sha256"], "config identity")
            info = summary(path, row["epoch"])
            if arm == "M":
                other = summary(Path(endpoints()[student, dataset, seed, "R"]["folder"]))
                check((info["order"], info["initial"]) == (other["order"], other["initial"]), "endpoint pairing")
                train.validate_config(controls.config(mean_config(student, dataset, seed), .5))
            if (path / "last.pt").is_file():
                segment.final_state(path)
            else:
                missing.append([student, dataset, seed, float(arm == "R")])
        except Exception as exc:
            problems.append(f"{path}: {type(exc).__name__}: {exc}")
    check(not problems, "endpoint problems:\n" + "\n".join(problems))
    persist(WORK / "missing.json", missing)
    print(f"60 endpoints verified, {len(missing)} without final weights")


def fan_out(name, argvs, gpus):
    """Run small jobs together, spread over the cards. Every job finishes before failures are reported."""
    locks = GpuLockManager(LOCKS)
    logs = WORK / "logs"
    logs.mkdir(parents=True, exist_ok=True)
    running = []
    try:
        for gpu in gpus:
            check((LOCKS / f"gpu{gpu}.lock").is_file() and locks.acquire(gpu), f"shared lock of GPU {gpu} unavailable")
        cards = NvidiaSmiProbe().query(gpus)
        for i, argv in enumerate(argvs):
            log = logs / f"{name}_{'_'.join(argv)}.log"
            env = dict(os.environ, CUDA_VISIBLE_DEVICES=cards[gpus[i % len(gpus)]].uuid,
                       CUBLAS_WORKSPACE_CONFIG=":4096:8")
            with log.open("w") as f:
                running.append((log, subprocess.Popen([sys.executable, "-B", "-u", "-m", __spec__.name, name, *argv],
                                                      env=env, stdout=f, stderr=subprocess.STDOUT)))
        failed = [str(log) for log, process in running if process.wait()]
        check(not failed, f"{name} failed, see {failed}")
    finally:
        for _, process in running:
            if process.poll() is None:
                process.terminate()
        locks.release_all()


def device():
    check(torch.cuda.device_count() == 1 and torch.cuda.get_device_name(0) == "NVIDIA L40", "one L40 required")
    train.apply_determinism("cuda:0")
    return torch.device("cuda:0")


def replay(student, dataset, rho, root, where="cuda:0"):
    """The first epoch at rho=0 or 1 must equal the archived class-mean or aligned run."""
    c = controls.config(mean_config(student, dataset, SEEDS[0]), rho)
    rec = train.run_training(c, device=where, run_root=root, stop_after=1)
    row = endpoints()[student, dataset, SEEDS[0], "R" if rho else "M"]
    path = Path(row["folder"])
    old, new = read(path / "history.json")[0], read(root / "smoke_1" / c["run_name"] / "history.json")[0]
    check(rec["initial_state_sha256"] == read(path / "run_record.json")["initial_state_sha256"], "initial weights")
    for key in COMPARED:
        check(old.get(key) == new.get(key), f"{c['run_name']} {key}: {old.get(key)!r} vs {new.get(key)!r}")


def queue(name, cells):
    configs = [train.validate_config(controls.config(mean_config(s, d, seed), rho)) for s, d, seed, rho in cells]
    jobs = _make_queue(name, configs, per_gpu=1)
    for job, c in zip(jobs["jobs"], configs, strict=True):
        job["config"] = "configs/" + job["config"]
        persist(WORK / job["config"], c)
    persist(WORK / f"{name}.json", jobs)


def verify_repeats(missing):
    """A repeated endpoint must reproduce all 60 archived epochs."""
    for student, dataset, seed, rho in missing:
        old = read(Path(endpoints()[student, dataset, seed, "R" if rho else "M"]["folder"]) / "history.json")
        new = read(WORK / "runs" / controls.run_name(student, dataset, rho, seed) / "history.json")
        check([[h.get(k) for k in COMPARED] for h in old] == [[h.get(k) for k in COMPARED] for h in new],
              f"{student} {dataset} s{seed} rho={rho} differs from its archive")


def rhos():
    return {(s, d): read(WORK / "rho" / f"{s}_{d}.json") for s, d in PAIRS}


def cells(rules):
    return [(s, d, seed, rho) for s, d in PAIRS
            for rho in sorted({*FIXED, rules[s, d]["rho"]} - {0., 1.}) for seed in SEEDS]


def audit():
    """Validation table of every arm. The test set is not read."""
    rules, table, codes = rhos(), [], set()
    for student, dataset in PAIRS:
        rule = rules[student, dataset]["rho"]
        for rho in sorted({0., *FIXED, rule, 1.}):
            rows = []
            for seed in SEEDS:
                reference = summary(Path(endpoints()[student, dataset, seed, "M"]["folder"]))
                if rho in (0., 1.):
                    row = summary(Path(endpoints()[student, dataset, seed, "R" if rho else "M"]["folder"]))
                else:
                    path = WORK / "runs" / controls.run_name(student, dataset, rho, seed)
                    c = controls.config(mean_config(student, dataset, seed), rho)
                    check(read(path / "config.json") == c, f"{path} config")
                    row = summary(path)
                    codes.add(row["code"])
                check((row["order"], row["initial"]) == (reference["order"], reference["initial"]), "unpaired run")
                rows.append(row)
            values = [100 * r["macro_recall"] for r in rows]
            table.append(dict(student=student, dataset=dataset, rho=rho, rule=rho == rule, mean=sum(values) / len(values),
                              per_seed=values, epochs=[r["epoch"] for r in rows]))
            print(f"{student:6}{dataset:9} rho={rho:<6}{'*' if rho == rule else ' '} val recall {table[-1]['mean']:.2f}")
    check(len(codes) == 1, "runs used different code")
    persist(WORK / "validation.json", table)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "check", "endpoints", "rho", "train", "audit", "replay", "measure"))
    parser.add_argument("cell", nargs="*")
    args = parser.parse_args()
    if args.action == "replay":
        student, dataset, rho, root = args.cell
        device()
        return replay(student, dataset, float(rho), Path(root))
    if args.action == "measure":
        student, dataset = args.cell
        return persist(WORK / "rho" / f"{student}_{dataset}.json", segment.measure(student, dataset, device()))
    gpus = tuple(map(int, os.environ.get("GPUS", "0,1,2,3").split(",")))
    WORK.mkdir(parents=True, exist_ok=True)
    with (WORK / "workflow.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if args.action == "prepare":
            prepare()
        elif args.action == "audit":
            audit()
        else:
            root = str(WORK / "check" / publish_gate()[:12])
            missing = read(WORK / "missing.json")
            if args.action == "check":
                fan_out("replay", [[s, d, rho, root] for rho in ("0.0", "1.0") for s, d in PAIRS], gpus)
            elif args.action == "endpoints" and missing:
                queue("endpoints", missing)
                pool.run("endpoints", gpus, WORK)
                verify_repeats(missing)
            elif args.action == "rho":
                todo = [[s, d] for s, d in PAIRS if not (WORK / "rho" / f"{s}_{d}.json").is_file()]
                fan_out("measure", todo, gpus)
                for (s, d), r in rhos().items():
                    print(f"{s:6}{d:9} a0={r['a0']:+.5f} a1={r['a1']:+.5f} proposed={r['proposed']} rho={r['rho']}")
            elif args.action == "train":
                queue("train", cells(rhos()))
                pool.run("train", gpus, WORK)
    print(args.action, "passed")


if __name__ == "__main__":
    main()
