"""Single-attempt Gc training queue with one process per physical GPU."""
from __future__ import annotations

import argparse
from collections import deque
from datetime import datetime, timezone
import fcntl
import json
import math
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import time
import traceback

from . import train
from .evaluate import write_json
from .gcal_development import WORK, save
from .gcal_plan import PLAN, check, read


def now():
    return datetime.now(timezone.utc).isoformat()


def checked_configs():
    pre = read(WORK / "precheck.json")
    check(pre["passed"] and pre["commit"] == subprocess.check_output(
        ["git", "rev-parse", "HEAD"], text=True).strip(), "unverified HEAD")
    files = sorted((WORK / "configs").glob("*.json"))
    check(len(files) == len(pre["configs"]) == 10, "incomplete configuration set")
    for file in files:
        cfg = train.validate_config(file)
        check(file.stem == cfg["run_name"] and train.config_sha256(cfg) ==
              pre["configs"][file.stem]["config_sha256"], "unverified config")
    return files


def worker(file, root, gpu):
    import torch

    check(torch.cuda.get_device_name(0) == PLAN["hardware"]["gpu"], "GPU model")
    check(not (root / file.stem).exists(), "run already exists")

    def log(entry):
        print(json.dumps({"gpu": gpu, "time": now(), **entry}, allow_nan=False), flush=True)

    record = train.run_training(file, device="cuda:0", run_root=root, epoch_callback=log)
    print(json.dumps(record, allow_nan=False), flush=True)


def spawn(file, root, gpu, log):
    env = dict(os.environ, CUDA_DEVICE_ORDER="PCI_BUS_ID", CUDA_VISIBLE_DEVICES=str(gpu),
               CUBLAS_WORKSPACE_CONFIG=":4096:8", OMP_NUM_THREADS="2", OPENBLAS_NUM_THREADS="1",
               MKL_NUM_THREADS="2", PYTHONUNBUFFERED="1")
    cmd = [sys.executable, "-m", "experiments.ravd.gcal_launch", "worker", str(gpu),
           "--config", str(file), "--root", str(root)]
    with log.open("xb") as out:
        return subprocess.Popen(cmd, stdout=out, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                start_new_session=True, env=env)


def finite(entry):
    values = entry["loss_components"]
    return (entry["epoch"] == 1 and entry["steps"] > 0 and "nonfinite" not in entry
            and "total" in values and all(math.isfinite(x) for x in values.values()))


def smoke(files, gpu):
    file, = [f for f in files if f.stem == "gcal_val_recal_aircraft_dinov2_mnv3l_G_modern_cal_s101"]
    root = WORK / "_smoke"
    root.mkdir()
    history = root / file.stem / "history.json"
    start = time.monotonic()
    proc = spawn(file, root, gpu, WORK / "smoke_worker.log")
    print(now(), gpu, proc.pid, flush=True)
    try:
        for tick in range(1, 46):
            try:
                proc.wait(timeout=max(0, start + 60 * tick - time.monotonic()))
            except subprocess.TimeoutExpired:
                print(now(), "poll", tick, history.exists(), flush=True)
                if history.exists():
                    break
            else:
                raise RuntimeError(f"early smoke exit {proc.returncode}")
        else:
            raise TimeoutError("no epoch within 45 minutes")
    finally:
        if proc.poll() is None:
            os.killpg(proc.pid, signal.SIGTERM)
            try:
                proc.wait(timeout=15)
            except subprocess.TimeoutExpired:
                os.killpg(proc.pid, signal.SIGKILL)
                proc.wait()
    with (WORK / "smoke_history.json").open("xb") as dest:
        dest.write(history.read_bytes())
    entry = read(WORK / "smoke_history.json")[0]
    check(finite(entry), "nonfinite or incomplete smoke epoch")
    shutil.rmtree(root)
    print("smoke passed", entry["loss_components"]["total"], entry["wall_seconds"], flush=True)


def outcome(path, code):
    history = path / "history.json"
    if history.exists() and any("nonfinite" in e for e in read(history)):
        return "nan"
    record = path / "run_record.json"
    if not record.exists():
        return "failed"
    status = read(record)["status"]
    if status == "nan":
        return "nan"
    return "completed" if code == 0 and status == "completed" and len(read(history)) == 60 else "failed"


def queue(files, gpus):
    check(finite(read(WORK / "smoke_history.json")[0]) and not (WORK / "_smoke").exists(), "smoke gate")
    root, logs = WORK / "runs", WORK / "logs"
    root.mkdir()
    logs.mkdir()
    path = WORK / "queue_status.json"
    runs = {f.stem: dict(status="queued", gpu=None, pid=None, started=None, ended=None) for f in files}
    state = dict(queue_pid=os.getpid(), gpus=gpus, runs=runs, retries=0)
    save(path, state)
    pending, active = deque(files), {}
    while pending or active:
        for gpu in gpus:
            if gpu in active:
                name, proc = active[gpu]
                code = proc.poll()
                if code is None:
                    continue
                del active[gpu]
                try:
                    status = outcome(root / name, code)
                except Exception:
                    traceback.print_exc()
                    status = "failed"
                runs[name].update(ended=now(), status=status, exit_code=code)
                write_json(path, state)
            if pending:
                file = pending.popleft()
                name = file.stem
                runs[name].update(gpu=gpu, started=now())
                try:
                    proc = spawn(file, root, gpu, logs / (name + ".log"))
                except OSError as error:
                    runs[name].update(ended=now(), status="failed", error=str(error))
                else:
                    runs[name].update(status="running", pid=proc.pid)
                    active[gpu] = name, proc
                write_json(path, state)
        if pending or active:
            time.sleep(2)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("smoke", "queue", "worker"))
    parser.add_argument("gpus", nargs="+", type=int)
    parser.add_argument("--config", type=Path)
    parser.add_argument("--root", type=Path)
    parser.add_argument("--locks", type=Path)
    args = parser.parse_args()
    files = checked_configs()
    if args.action == "worker":
        check(args.config in files and args.root in (WORK / "_smoke", WORK / "runs"), "worker paths")
        worker(args.config, args.root, args.gpus[0])
        return
    check(len(set(args.gpus)) == len(args.gpus), "duplicate GPU")
    locks = []
    if args.locks:
        for gpu in sorted(args.gpus):
            handle = (args.locks / f"gpu{gpu}.lock").open("rb")
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
            locks.append(handle)
    if args.action == "smoke":
        smoke(files, args.gpus[0])
    else:
        queue(files, args.gpus)


if __name__ == "__main__":
    main()
