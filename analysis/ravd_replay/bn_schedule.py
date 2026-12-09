"""Four locked L40 lanes for E4 validation reproduction and BN recalibration."""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack, contextmanager
from datetime import datetime, timezone
import fcntl
import json
import os
from pathlib import Path
import subprocess
import sys
import threading
from time import monotonic, sleep

import torch

from .bn_diagnostic import matrix, read, SOURCE_COMMIT
from experiments.ravd.evaluate import write_json


def utc():
    return datetime.now(timezone.utc).isoformat()


class Journal:
    def __init__(self, work):
        self.work = work
        self.lock = threading.Lock()

    def event(self, action, **information):
        line = json.dumps({"utc": utc(), "action": action, **information}) + "\n"
        with self.lock, (self.work / "events.jsonl").open("a+b") as stream:
            fcntl.flock(stream, fcntl.LOCK_EX)
            if stream.seek(0, os.SEEK_END):
                stream.seek(-1, os.SEEK_END)
                if stream.read(1) != b"\n":
                    # A killed writer can leave its final JSON record incomplete.
                    stream.seek(0)
                    prefix, newline, tail = stream.read().rpartition(b"\n")
                    try:
                        json.loads(tail)
                    except ValueError:
                        stream.truncate(len(prefix) + len(newline))
                    else:
                        stream.write(b"\n")
            stream.write(line.encode("utf-8"))
            stream.flush()

    def stop(self, **information):
        with self.lock:
            path = self.work / "STOP.json"
            if not path.exists():
                write_json(path, {"utc": utc(), **information})


@contextmanager
def card_locks(directory, journal, lock_fds=None):
    raw = subprocess.check_output(["nvidia-smi", "--query-gpu=index,uuid,name",
                                   "--format=csv,noheader"], text=True)
    devices = {}
    for row in raw.splitlines():
        index, uuid, name = row.split(", ")
        if name == "NVIDIA L40":
            devices[int(index)] = uuid
    if set(devices) != set(range(4)):
        raise ValueError("expected the four E4 NVIDIA L40 devices")
    while True:
        stack = ExitStack()
        acquired = []
        try:
            for i in sorted(devices):
                f = stack.enter_context((directory / f"gpu{i}.lock").open("rb"))
                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
                acquired.append(f.fileno())
        except BlockingIOError:
            stack.close()
            journal.event("lock_busy", gpu=i)
            sleep(10)
            continue
        except BaseException:
            stack.close()
            raise
        break
    with stack:
        if lock_fds is not None:
            # Workers inherit the locks so a replacement scheduler waits for orphaned segments.
            lock_fds.extend(acquired)
        for i, uuid in devices.items():
            journal.event("acquired", gpu=i, uuid=uuid, pid=os.getpid())
        try:
            yield devices
        finally:
            for i in devices:
                journal.event("releasing", gpu=i, uuid=devices[i])


def run_job(stage, name, gpu, args, journal):
    log = args.work / "logs" / f"{stage}_{name}.log"
    if (args.work / "STOP.json").exists():
        return False
    journal.event("start", stage=stage, run=name, gpu=gpu)
    cmd = [sys.executable, "-m", "analysis.ravd_replay.bn_diagnostic", stage, name,
           str(args.source), str(args.work), f"cuda:{gpu}", args.release]
    with log.open("x") as stream:
        rc = subprocess.run(cmd, stdout=stream, stderr=subprocess.STDOUT).returncode
    if rc:
        journal.stop(stage=stage, run=name, gpu=gpu, returncode=rc, log=str(log.relative_to(args.work)))
    journal.event("exit", stage=stage, run=name, gpu=gpu, returncode=rc)
    return rc == 0


def lane(stage, gpu, names, args, journal):
    best_rate = 0.
    limit = 1
    testing = True
    while names:
        count = min(limit, len(names))
        group, names = names[:count], names[count:]
        start = monotonic()
        with ThreadPoolExecutor(max_workers=count) as threads:
            success = list(threads.map(lambda name: run_job(stage, name, gpu, args, journal), group))
        seconds = monotonic() - start
        if not all(success) or (args.work / "STOP.json").exists():
            return False
        images = 0
        for name in group:
            result = read(args.work / "runs" / name / "metrics.json")
            images += result["validation_images"]
            if stage == "recalibrate":
                images += result["calibration"]["images"]
        rate = images / seconds
        journal.event("wave", stage=stage, gpu=gpu, concurrency=count, images=images,
                      seconds=seconds, images_per_second=rate, runs=group, tuning=testing)
        if testing and count == limit and names:
            if rate > best_rate:
                best_rate = rate
                limit += 1
            else:
                limit = max(1, limit - 1)
                testing = False
    return True


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("source", type=Path)
    p.add_argument("work", type=Path)
    p.add_argument("locks", type=Path)
    p.add_argument("release")
    args = p.parse_args()
    args.work.mkdir(parents=True, exist_ok=True)
    journal = Journal(args.work)
    (args.work / "logs").mkdir(exist_ok=True)
    with (args.work / ".schedule.lock").open("a+") as instance:
        fcntl.flock(instance, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if any((args.work / name).exists() for name in ("events.jsonl", "complete.json", "STOP.json")):
            raise RuntimeError("diagnostic output already contains scheduling records")
        with card_locks(args.locks, journal) as devices:
            write_json(args.work / "environment.json", {
                "source_release": SOURCE_COMMIT, "diagnostic_release": args.release,
                "devices": devices, "python": sys.version, "executable": sys.executable,
                "torch": str(torch.__version__), "cuda": torch.version.cuda,
                "cudnn": torch.backends.cudnn.version(),
                "CUBLAS_WORKSPACE_CONFIG": os.environ["CUBLAS_WORKSPACE_CONFIG"],
                "CUDA_DEVICE_ORDER": os.environ["CUDA_DEVICE_ORDER"], "loader_workers": 4,
                "gpu_lock_directory": str(args.locks)})
            jobs = matrix()
            lanes = {}
            for dataset, a, b in (("aircraft", 0, 1), ("cub", 2, 3)):
                names = [n for n, v in jobs.items() if v[0] == dataset]
                lanes[a], lanes[b] = names[::2], names[1::2]
            for stage in ("reproduce", "recalibrate"):
                with ThreadPoolExecutor(max_workers=4) as pool:
                    results = [pool.submit(lane, stage, i, names, args, journal) for i, names in lanes.items()]
                    ok = [r.result() for r in results]
                if not all(ok):
                    raise SystemExit(1)
                records = [read(args.work / "runs" / n / "metrics.json") for n in jobs]
                if len(records) != 40 or not all(r["reproduced"] for r in records):
                    raise ValueError("incomplete E4 reproduction matrix")
                if stage == "reproduce":
                    write_json(args.work / "reproduction_passed.json", {"utc": utc(), "runs": len(records),
                               "strict_comparison": "field set, dtype, shape, element bytes in original row order"})
                elif all("recalibrated" in r for r in records):
                    write_json(args.work / "complete.json", {"utc": utc(), "runs": len(records)})
                else:
                    raise ValueError("incomplete E4 BN calibration matrix")


if __name__ == "__main__":
    main()
