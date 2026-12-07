"""Smoke-gated, epoch-boundary scheduling of the BN matrix on four shared L40s."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from contextlib import contextmanager, suppress
from dataclasses import dataclass
import fcntl
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
from time import sleep

import torch

from experiments.ravd import bn_recal, evaluate, train
from .bn_diagnostic import read
from .bn_schedule import Journal, card_locks, utc
from .bnfix_checks import check_history, save_reproduction
from .bnfix_jobs import checked_config, load_jobs
from .jobs_c import MODERN_EPOCHS


def worker(cfg_path, work, end, workers, gpu):
    cfg = read(cfg_path)
    name = cfg["run_name"]
    bn_recal.development_images(cfg, "val")
    root = work / "runs"
    directory = root / name

    def progress(h):
        seconds = h["wall_seconds"]
        event = {"utc": utc(), "action": "epoch", "run": name, "gpu": gpu, "epoch": h["epoch"],
                 "samples": h["samples"], "seconds": seconds, "samples_per_second": h["samples"] / seconds}
        line = json.dumps(event) + "\n"
        with (work / "events.jsonl").open("a", encoding="utf-8") as stream:
            fcntl.flock(stream, fcntl.LOCK_EX)
            stream.seek(0, os.SEEK_END)
            stream.write(line)
            stream.flush()

    record = train.run_training(cfg, run_root=root, through_epoch=end, epoch_callback=progress,
                                device="cuda:0", num_workers=workers)
    if record["status"] != ("completed" if end == MODERN_EPOCHS else "in_progress"):
        raise ValueError(f"{name}: {record['status']}")
    check_history(read(directory / "history.json"), end)
    if end == MODERN_EPOCHS:
        # Replay on the training backend; the returned arrays can be checked on a CPU-only host.
        save_reproduction(directory, cfg, "cuda:0", workers)


@dataclass
class Capacity:
    limit: int = 1
    best_rate: float = 0.
    probing: bool = True

    def observe(self, count, rate, available, oom):
        if oom:
            self.limit, self.probing = count - 1, False
            return "oom_rollback"
        if not self.probing or count != self.limit:
            return "hold"
        if rate <= self.best_rate:
            self.limit = max(1, count - 1)
            self.probing = False
            return "rollback"
        self.best_rate = rate
        if count < available:
            self.limit += 1
            return "increase"
        self.probing = False
        return "hold"


def launch(command, uuid, log):
    env = {**os.environ, "CUDA_DEVICE_ORDER": "PCI_BUS_ID", "CUDA_VISIBLE_DEVICES": uuid,
           "CUBLAS_WORKSPACE_CONFIG": ":4096:8"}
    with log.open("a") as stream:
        return subprocess.Popen([sys.executable, "-m", *command], stdout=stream, stderr=subprocess.STDOUT,
                                env=env, start_new_session=True)


def stop_owned(processes):
    # The process group includes only the launched worker and its DataLoader children.
    for proc in processes:
        if proc.poll() is None:
            with suppress(ProcessLookupError):
                os.killpg(proc.pid, signal.SIGTERM)
    for proc in processes:
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            with suppress(ProcessLookupError):
                os.killpg(proc.pid, signal.SIGKILL)
            proc.wait()


def prepare_inputs(manifest, work, rows):
    configs = work / "configs"
    configs.mkdir(exist_ok=True)
    seen = set()
    for row in rows:
        last = Path(row["original_last"])
        cfg = checked_config(manifest, row, last.parent)
        evaluate.write_json(configs / row["config"], cfg)
        if row["original_run"] in seen:
            continue
        seen.add(row["original_run"])
        dest = work / "e4" / row["original_run"]
        dest.mkdir(parents=True, exist_ok=True)
        for path in (last, *(last.parent / f for f in (
                "config.json", "run_record.json", "history.json", "val_predictions_selected.npz"))):
            shutil.copyfile(path, dest / path.name)
    evaluate.write_json(configs / "manifest.json", {"jobs": rows})


def schedule(rows, work, devices, workers, journal):
    by_name = {row["run_name"]: row for row in rows}
    kinds = {name: (r["dataset"], r["arm"], r["group"]) for name, r in by_name.items()}
    totals = Counter(kinds.values())
    pending = set(by_name)
    epochs = dict.fromkeys(by_name, 0)
    replay_only = set()
    last_gpu = {}
    capacities = defaultdict(Capacity)
    waves = {}
    owned = set()
    try:
        while pending or waves:
            for gpu, (kind, probing_wave, jobs) in list(waves.items()):
                for name, end, proc in jobs:
                    rc = proc.poll()
                    if rc is not None and rc not in (0, 75):
                        owned.discard(proc)
                        journal.event("exit", run=name, gpu=gpu, through_epoch=end, returncode=rc)
                        raise RuntimeError(f"{name} failed on GPU {gpu}; see logs/{name}.log")
                if any(p.poll() is None for _, _, p in jobs):
                    continue
                rates, oom = [], False
                for name, end, proc in jobs:
                    owned.discard(proc)
                    journal.event("exit", run=name, gpu=gpu, through_epoch=end, returncode=proc.returncode)
                    if proc.returncode == 75:
                        oom = True
                        path = work / "runs" / name / "history.json"
                        if path.exists():
                            hist = read(path)
                            if hist:
                                done = hist[-1]["epoch"]
                                if done >= MODERN_EPOCHS:
                                    # A full checkpoint can still need its independent inference replay.
                                    replay_only.add(name)
                                    epochs[name] = MODERN_EPOCHS - 1
                                else:
                                    epochs[name] = done
                        pending.add(name)
                        continue
                    if proc.returncode:
                        raise RuntimeError(f"{name} failed on GPU {gpu}; see logs/{name}.log")
                    history = read(work / "runs" / name / "history.json")
                    if name in replay_only:
                        replay_only.discard(name)
                    else:
                        segment = history[epochs[name]:end]
                        if not segment:
                            raise RuntimeError(f"{name} produced no new epochs in history.json (expected through {end})")
                        rates.append(sum(h["samples"] for h in segment) / sum(h["wall_seconds"] for h in segment))
                    epochs[name] = end
                    if end < MODERN_EPOCHS:
                        pending.add(name)
                cap = capacities[gpu, kind]
                rate = sum(rates)
                action = cap.observe(len(jobs), rate, totals[kind], oom) if (oom or probing_wave) else "hold"
                journal.event("wave", gpu=gpu, kind=kind, concurrency=len(jobs), runs=[j[0] for j in jobs],
                              samples_per_second=rate, job_rates=rates, decision=action, next_limit=cap.limit)
                del waves[gpu]

            for gpu, uuid in devices.items():
                if gpu in waves or not pending:
                    continue
                groups = defaultdict(list)
                for name in sorted(pending, key=lambda n: (-epochs[n], n)):
                    if capacities[gpu, kinds[name]].limit:
                        groups[kinds[name]].append(name)
                if not groups:
                    continue
                busy = Counter(kind for kind, _, _ in waves.values())
                # Prefer a whole matching cohort and retain measured GPU-specific capacities.
                def priority(k):
                    cap = capacities[gpu, k]
                    return (not busy[k], len(groups[k]) >= cap.limit, cap.best_rate > 0,
                            min(len(groups[k]), cap.limit), max(epochs[n] for n in groups[k]))
                kind = max(groups, key=priority)
                cap = capacities[gpu, kind]
                names = groups[kind][:cap.limit]
                probing_wave = cap.probing and len(names) == cap.limit and not any(n in replay_only for n in names)
                stride = 1 if probing_wave else 5
                jobs = []
                for name in names:
                    pending.remove(name)
                    end = min(MODERN_EPOCHS, epochs[name] + stride)
                    if name in last_gpu and last_gpu[name] != gpu:
                        journal.event("rebalance", run=name, previous_gpu=last_gpu[name], gpu=gpu, epoch=epochs[name])
                    last_gpu[name] = gpu
                    cmd = ["analysis.ravd_replay.bnfix_schedule", "worker", str(work / "configs" / by_name[name]["config"]),
                           str(work), str(end), str(workers), str(gpu)]
                    proc = launch(cmd, uuid, work / "logs" / (name + ".log"))
                    owned.add(proc)
                    jobs.append((name, end, proc))
                    journal.event("start", run=name, gpu=gpu, pid=proc.pid, start_epoch=epochs[name] + 1,
                                  through_epoch=end, concurrency=len(names))
                waves[gpu] = kind, probing_wave, jobs
            if pending and not waves:
                raise RuntimeError("no GPU has sufficient memory for the remaining jobs")
            if waves:
                sleep(1)
    finally:
        stop_owned(owned)


@contextmanager
def interrupt_on_term():
    def interrupt(signum, frame):
        raise KeyboardInterrupt
    previous = signal.signal(signal.SIGTERM, interrupt)
    try:
        yield
    finally:
        signal.signal(signal.SIGTERM, previous)


def _is_cuda_oom(exc):
    if isinstance(exc, torch.cuda.OutOfMemoryError):
        return True
    if isinstance(exc, RuntimeError):
        msg = str(exc).lower()
        return "out of memory" in msg or "cudnn_status_alloc_failed" in msg
    return False


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ["worker"]:
        _, config, work, end, workers, gpu = argv
        try:
            worker(Path(config), Path(work), int(end), int(workers), int(gpu))
        except RuntimeError as exc:
            if not _is_cuda_oom(exc):
                raise
            print(exc, file=sys.stderr)
            return 75
        return 0
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("manifest", type=Path)
    p.add_argument("work", type=Path, help="fresh output directory for smoke, runs and E4 references")
    p.add_argument("locks", type=Path, help="existing L40 allocation directory containing gpu0.lock ... gpu3.lock")
    p.add_argument("--workers", type=int, default=4)
    args = p.parse_args(argv)
    work = args.work.resolve()
    work.mkdir(parents=True, exist_ok=True)
    journal = Journal(work)
    rows = load_jobs(args.manifest)
    with interrupt_on_term(), (work / ".schedule.lock").open("a+") as instance:
        fcntl.flock(instance, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if any((work / path).exists() for path in ("events.jsonl", "runs", "complete.json", "STOP.json")):
            raise ValueError("use a fresh scheduling directory")
        (work / "logs").mkdir(exist_ok=True)
        with card_locks(args.locks, journal) as devices:
            try:
                journal.event("smoke_start", gpu=0)
                proc = launch(["analysis.ravd_replay.bnfix_smoke", str(args.manifest), str(work),
                               "--workers", str(args.workers)], devices[0], work / "logs" / "smoke.log")
                try:
                    rc = proc.wait()
                finally:
                    stop_owned([proc])
                if rc or not read(work / "smoke.json")["passed"]:
                    raise RuntimeError("smoke gate failed; see smoke.json and logs/smoke.log")
                journal.event("smoke_passed", gpu=0)
                prepare_inputs(args.manifest, work, rows)
                schedule(rows, work, devices, args.workers, journal)
                evaluate.write_json(work / "complete.json", {"utc": utc(), "runs": len(rows)})
            except BaseException as exc:
                journal.stop(reason=str(exc))
                raise
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
