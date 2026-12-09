"""Smoke-gated continuous 4x L40 scheduler (with supervisor mode) for EfficientNet-B0 E4."""
from __future__ import annotations

import argparse
import fcntl
from functools import partial
from pathlib import Path
import signal
import subprocess
import sys
from time import sleep

from experiments.ravd import evaluate
from .bn_diagnostic import read
from .bn_schedule import Journal, card_locks, utc
from .bnfix_schedule import interrupt_on_term, launch, schedule, stop_owned
from .effb0_e4_jobs import checked_config, load_jobs

STOP_WAIT_SECONDS = 90


def prepare_inputs(manifest: Path, work: Path, rows: list[dict]) -> None:
    configs = work / "configs"
    configs.mkdir(exist_ok=True)
    for row in rows:
        cfg = checked_config(manifest, row)
        evaluate.write_json(configs / row["config"], cfg)
    evaluate.write_json(configs / "manifest.json", {**read(manifest), "jobs": rows})


def verify_inputs(work: Path, rows: list[dict]) -> None:
    smoke = work / "smoke.json"
    if smoke.is_file() and not read(smoke)["passed"]:
        raise ValueError("smoke gate failed; see smoke.json and logs/smoke.log")
    manifest = work / "configs" / "manifest.json"
    if read(manifest)["jobs"] != rows:
        raise ValueError("prepared manifest differs from requested EffB0 E4 jobs")
    for row in rows:
        checked_config(manifest, row)


def run_scheduler(manifest: Path, work: Path, locks: Path, *,
                  workers: int = 4, eval_workers: int = 8, max_per_card: int = 2,
                  resume: bool = False) -> int:
    work = work.resolve()
    work.mkdir(parents=True, exist_ok=True)
    journal = Journal(work)
    with interrupt_on_term(), (work / ".schedule.lock").open("a+") as instance:
        fcntl.flock(instance, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if not resume and any((work / path).exists() for path in ("events.jsonl", "runs", "complete.json", "STOP.json")):
            raise ValueError("use a fresh scheduling directory")
        try:
            if resume and (work / "STOP.json").exists():
                (work / "STOP.json").rename(work / f"STOP.{utc()}.json")
            rows = load_jobs(manifest)
            (work / "logs").mkdir(exist_ok=True)
            lock_fds: list[int] = []
            with card_locks(locks, journal, lock_fds) as devices:
                start = partial(launch, lock_fds=tuple(lock_fds))
                if resume:
                    verify_inputs(work, rows)
                    if (work / "complete.json").exists():
                        return 0
                else:
                    journal.event("smoke_start", gpu=0)
                    proc = start(["analysis.ravd_replay.effb0_e4_smoke", str(manifest), str(work),
                                  "--workers", str(workers)], devices[0], work / "logs" / "smoke.log")
                    try:
                        rc = proc.wait()
                    finally:
                        stop_owned([proc])
                    if rc or not read(work / "smoke.json")["passed"]:
                        raise RuntimeError("smoke gate failed; see smoke.json and logs/smoke.log")
                    journal.event("smoke_passed", gpu=0)
                    prepare_inputs(manifest, work, rows)
                journal.event("scheduler", workers=workers, eval_workers=eval_workers,
                              max_per_card=max_per_card, resume=resume, matrix="effb0_e4")
                counts = schedule(rows, work, devices, workers, journal, eval_workers=eval_workers,
                                  max_per_card=max_per_card, resume=resume, start=start)
                if not counts["completed"]:
                    raise RuntimeError("all runs failed; see failed.json")
                evaluate.write_json(work / "complete.json", {"utc": utc(), **counts})
        except BaseException as exc:
            journal.stop(reason=str(exc) or type(exc).__name__)
            raise
    return 0


def supervise(manifest: Path, work: Path, locks: Path, *,
              workers: int = 4, eval_workers: int = 8, max_per_card: int = 2,
              resume: bool = False) -> int:
    work = work.resolve()
    work.mkdir(parents=True, exist_ok=True)
    complete = work / "complete.json"
    journal = Journal(work)
    command = [
        sys.executable, "-m", "analysis.ravd_replay.effb0_e4_schedule",
        str(manifest), str(work), str(locks),
        "--workers", str(workers), "--eval-workers", str(eval_workers),
        "--max-per-card", str(max_per_card),
    ]
    resume_flag = resume or any((work / f).exists() for f in ("events.jsonl", "STOP.json", "runs"))
    stopping = False
    child = None
    forwarded = False

    def forward_term():
        nonlocal forwarded
        if child is not None and not forwarded:
            forwarded = True
            child.terminate()

    def terminate(signum, frame):
        nonlocal stopping
        stopping = True
        forward_term()

    previous = signal.signal(signal.SIGTERM, terminate)
    rc = 1
    try:
        for attempt in range(6):
            if complete.is_file():
                return 0
            if attempt:
                for _ in range(60):
                    sleep(1)
                    if stopping:
                        return 128 + signal.SIGTERM
                    if complete.is_file():
                        return 0
                journal.event("supervisor_restart", attempt=attempt, returncode=rc)
            if stopping:
                return 128 + signal.SIGTERM
            forwarded = False
            child = subprocess.Popen(command + (["--resume"] if resume_flag or attempt else []))
            if stopping:
                forward_term()
            stop_waited = 0
            while True:
                try:
                    rc = child.wait(timeout=1)
                    break
                except subprocess.TimeoutExpired:
                    if stopping:
                        forward_term()
                        stop_waited += 1
                        if stop_waited >= STOP_WAIT_SECONDS:
                            return 128 + signal.SIGTERM
            child = None
            if stopping:
                return 128 + signal.SIGTERM
        return 0 if complete.is_file() else (rc if rc > 0 else 1)
    finally:
        signal.signal(signal.SIGTERM, previous)


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("manifest", type=Path)
    p.add_argument("work", type=Path, help="output directory for smoke, configs, runs and logs")
    p.add_argument("locks", type=Path, help="existing L40 allocation directory containing gpu0.lock ... gpu3.lock")
    p.add_argument("--workers", type=int, default=4)
    p.add_argument("--eval-workers", type=int, default=8)
    p.add_argument("--max-per-card", type=int, default=2)
    p.add_argument("--resume", action="store_true")
    p.add_argument("--supervise", action="store_true", help="auto-restart interrupted scheduler up to 6 attempts")
    args = p.parse_args(argv)
    fn = supervise if args.supervise else run_scheduler
    return fn(args.manifest, args.work, args.locks, workers=args.workers,
              eval_workers=args.eval_workers, max_per_card=args.max_per_card, resume=args.resume)


if __name__ == "__main__":
    raise SystemExit(main())
