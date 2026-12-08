"""Run the E4 BN scheduler and resume interrupted work after a one-minute delay."""
from __future__ import annotations

import argparse
from pathlib import Path
import signal
import subprocess
import sys
from time import sleep

from .bn_schedule import Journal


STOP_WAIT_SECONDS = 90


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("work", type=Path)
    parser.add_argument("locks", type=Path)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--eval-workers", type=int, default=8)
    parser.add_argument("--max-per-card", type=int, default=2)
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args(argv)
    work = args.work.resolve()
    work.mkdir(parents=True, exist_ok=True)
    complete = work / "complete.json"
    journal = Journal(work)
    command = [sys.executable, "-m", "analysis.ravd_replay.bnfix_schedule",
               str(args.manifest), str(work), str(args.locks), "--workers", str(args.workers),
               "--eval-workers", str(args.eval_workers), "--max-per-card", str(args.max_per_card)]
    resume = args.resume or any((work / f).exists() for f in ("events.jsonl", "STOP.json", "runs"))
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
            child = subprocess.Popen(command + (["--resume"] if resume or attempt else []))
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


if __name__ == "__main__":
    raise SystemExit(main())
