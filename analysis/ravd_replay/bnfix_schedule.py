"""Smoke-gated, epoch-boundary scheduling of the BN matrix on four shared L40s."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from contextlib import contextmanager, suppress
from dataclasses import dataclass
import fcntl
from functools import partial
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


E4_FILES = ("last.pt", "config.json", "run_record.json", "history.json", "val_predictions_selected.npz")
REPRODUCTION_FILES = ("reproduction.json", "val_predictions_reproduced.npz")
MEMORY_MARGIN = 2 * 1024 ** 3
PER_JOB_OVERHEAD = 1024 ** 3  # CUDA context outside PyTorch's reserved peak.
MAX_RETRIES = 2


def worker(cfg_path, work, end, workers, gpu, replay_only=False):
    cfg = read(cfg_path)
    name = cfg["run_name"]
    directory = work / "runs" / name
    journal = Journal(work)

    def progress(h):
        seconds = h["wall_seconds"]
        journal.event("epoch", run=name, gpu=gpu, epoch=h["epoch"], samples=h["samples"], seconds=seconds,
                      samples_per_second=h["samples"] / seconds, peak_memory_bytes=torch.cuda.max_memory_reserved())

    try:
        bn_recal.development_images(cfg, "val")
        record_path = directory / "run_record.json"
        record = read(record_path) if replay_only and record_path.is_file() else {}
        if record.get("status") == "completed":
            if record["config_sha256"] != train.config_sha256(cfg):
                raise ValueError(f"{name}: checkpoint configuration differs")
        else:
            # At the final checkpoint run_training can also finish an interrupted run record.
            record = train.run_training(cfg, run_root=directory.parent, through_epoch=end, epoch_callback=progress,
                                        device="cuda:0", num_workers=workers)
        if record["status"] != ("completed" if end == MODERN_EPOCHS else "in_progress"):
            raise ValueError(f"{name}: {record['status']}")
        path = directory / "history.json"
        history = read(path) if path.is_file() else []
        if len(history) < end:
            # last.pt is published before history.json at an epoch boundary.
            checkpoint = torch.load(directory / "last.pt", map_location="cpu", weights_only=True)
            if checkpoint["epoch"] != end:
                raise ValueError(f"{name}: checkpoint does not reach epoch {end}")
            history = checkpoint["history"]
            del checkpoint
            check_history(history, end)
            evaluate.write_json(path, history)
        else:
            check_history(history, end)
        if end == MODERN_EPOCHS:
            save_reproduction(directory, cfg, "cuda:0", workers)
    finally:
        if torch.cuda.is_initialized():
            journal.event("worker_memory", run=name, gpu=gpu, peak_memory_bytes=torch.cuda.max_memory_reserved())


def gpu_memory(uuid):
    """Return total and other-process bytes after all workers on this card have exited."""
    command = ["nvidia-smi", f"--id={uuid}", "--query-gpu=uuid,memory.total,memory.used", "--format=csv,noheader,nounits"]
    try:
        device, = subprocess.check_output(command, text=True, timeout=10).splitlines()
        card, total, used = map(str.strip, device.split(","))
        total, used = int(total), int(used)
        if card != uuid or total <= 0 or not 0 <= used <= total:
            return None
        return total * 2**20, used * 2**20
    except (OSError, subprocess.SubprocessError, ValueError):
        return None


@dataclass
class Capacity:
    limit: int = 1
    best_rate: float = 0.
    probing: bool = True
    peak_memory_bytes: int = 0

    def memory_limit(self, uuid, *, resuming_probe=False):
        memory = gpu_memory(uuid) if self.peak_memory_bytes > 0 else None
        if memory is None:
            # A pending increase on resume has only been tested at limit - 1.
            return max(1, self.limit - 1) if resuming_probe else self.limit
        total, other = memory
        return max(1, (total - other - MEMORY_MARGIN) // (self.peak_memory_bytes + PER_JOB_OVERHEAD))

    def observe(self, count, rate, available, oom, uuid):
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
            if count + 1 > self.memory_limit(uuid):
                self.probing = False
                return "memory_hold"
            self.limit += 1
            return "increase"
        self.probing = False
        return "hold"


def launch(command, uuid, log, *, lock_fds=()):
    env = {**os.environ, "CUDA_DEVICE_ORDER": "PCI_BUS_ID", "CUDA_VISIBLE_DEVICES": uuid,
           "CUBLAS_WORKSPACE_CONFIG": ":4096:8"}
    with log.open("a") as stream:
        return subprocess.Popen([sys.executable, "-m", *command], stdout=stream, stderr=subprocess.STDOUT,
                                env=env, start_new_session=True, pass_fds=lock_fds)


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
        for filename in E4_FILES:
            with (last.parent / filename).open("rb") as source, evaluate.atomic_output(dest / filename) as target:
                shutil.copyfileobj(source, target, length=1024**2)
    evaluate.write_json(configs / "manifest.json", {"jobs": rows})


def verify_inputs(work, rows):
    smoke = work / "smoke.json"
    if smoke.is_file() and not read(smoke)["passed"]:
        raise ValueError("smoke gate failed; see smoke.json and logs/smoke.log")
    manifest = work / "configs" / "manifest.json"
    if read(manifest)["jobs"] != rows:
        raise ValueError("prepared manifest differs from requested jobs")
    for row in rows:
        reference = work / "e4" / row["original_run"]
        for filename in E4_FILES:
            path = reference / filename
            if not path.is_file() or not path.stat().st_size:
                raise ValueError(f"missing prepared E4 input: {path}")
        checked_config(manifest, row, reference)


@dataclass
class Run:
    name: str
    config: str
    kind: tuple
    epoch: int = 0
    failures: int = 0
    gpu: int | None = None
    solo: bool = False

    def record_exit(self, rc):
        if rc == 0:
            self.solo = False
        elif rc != 75:
            self.failures += 1
            self.solo = True

    def checkpoint(self, work):
        path = work / "runs" / self.name / "history.json"
        try:
            history = read(path)
            epoch = history[-1]["epoch"] if history else 0
            if type(epoch) is int and 0 <= epoch <= MODERN_EPOCHS:
                self.epoch = epoch
        except (OSError, ValueError, TypeError, KeyError, IndexError):
            # Keep the last known epoch when the worker cannot read its checkpoint metadata.
            pass

    def failure(self, gpu, rc):
        return {"run": self.name, "gpu": gpu, "epoch": self.epoch, "log": f"logs/{self.name}.log", "returncode": rc}


def record_peak(work, name):
    record = work / "runs" / name / "run_record.json"
    try:
        peak = read(record)["peak_memory_bytes"]
        return peak if type(peak) is int and peak > 0 else 0
    except (OSError, ValueError, TypeError, KeyError):
        return 0


class RunQueue:
    def __init__(self, rows, work, journal):
        self.work, self.journal = work, journal
        self.runs = {r["run_name"]: Run(r["run_name"], r["config"], (r["dataset"], r["arm"], r["group"]))
                     for r in rows}
        self.totals = Counter(run.kind for run in self.runs.values())
        self.pending = set(self.runs)
        self.capacities = defaultdict(Capacity)
        self.failed = {}
        self.waves = {}
        self.owned = set()
        self.event_offset = 0
        self.worker_peaks = {}
        self.resumed_probes = set()

    def new_events(self):
        path = self.work / "events.jsonl"
        if path.is_file():
            with path.open("rb") as stream:
                fcntl.flock(stream, fcntl.LOCK_SH)
                stream.seek(self.event_offset)
                for line in stream:
                    if not line.endswith(b"\n"):
                        break
                    yield json.loads(line)
                    self.event_offset += len(line)

    def save_failed(self):
        evaluate.write_json(self.work / "failed.json", {"failed": list(self.failed.values())})

    def restore(self):
        path = self.work / "failed.json"
        if path.is_file():
            self.failed = {f["run"]: f for f in read(path)["failed"]}
        for run in self.runs.values():
            run.checkpoint(self.work)
            directory = self.work / "runs" / run.name
            outputs = (directory / f for f in REPRODUCTION_FILES)
            if run.epoch == MODERN_EPOCHS and all(p.is_file() and p.stat().st_size for p in outputs):
                self.pending.remove(run.name)

        for event in self.new_events():
            self.restore_event(event)
        for run in self.runs.values():
            if run.gpu is not None:
                cap = self.capacities[run.gpu, run.kind]
                cap.peak_memory_bytes = max(cap.peak_memory_bytes, record_peak(self.work, run.name))
        self.resumed_probes = {key for key, cap in self.capacities.items() if cap.probing and cap.limit > 1}
        if self.failed:
            self.pending.difference_update(self.failed)
            self.save_failed()

    def restore_event(self, event):
        action = event["action"]
        if action in ("wave", "resume_capacity"):
            kind = tuple(event["kind"])
            cap = self.capacities[event["gpu"], kind]
            decision = event["decision"]
            cap.limit = event["next_limit"]
            if "probing" in event:
                cap.best_rate, cap.probing = event["best_rate"], event["probing"]
            else:
                # Wave records without snapshots encode tuning in the decision and next limit.
                full = event["concurrency"] == self.totals[kind] == cap.limit
                if decision in ("increase", "memory_hold") or (cap.probing and full and decision == "hold"):
                    cap.best_rate = max(cap.best_rate, event["samples_per_second"])
                if decision in ("rollback", "oom_rollback", "memory_hold") or (full and decision == "hold"):
                    cap.probing = False
            cap.peak_memory_bytes = max(cap.peak_memory_bytes, event.get("peak_memory_bytes", 0))
        elif action in ("start", "epoch", "worker_memory", "exit"):
            run = self.runs[event["run"]]
            run.gpu = event["gpu"]
            cap = self.capacities[run.gpu, run.kind]
            cap.peak_memory_bytes = max(cap.peak_memory_bytes, event.get("peak_memory_bytes", 0))
            if action == "exit":
                run.record_exit(event["returncode"])
                if run.failures > MAX_RETRIES:
                    self.failed.setdefault(run.name, run.failure(run.gpu, event["returncode"]))

    def finish_wave(self, gpu, uuid, kind, probing, jobs):
        for event in self.new_events():
            if event["action"] in ("epoch", "worker_memory"):
                name = event["run"]
                self.worker_peaks[name] = max(self.worker_peaks.get(name, 0), event.get("peak_memory_bytes", 0))
        rates, oom, errors = [], False, False
        cap = self.capacities[gpu, kind]
        for run, end, proc in jobs:
            self.owned.remove(proc)
            rc = proc.returncode
            peak = self.worker_peaks.pop(run.name, 0) or record_peak(self.work, run.name)
            cap.peak_memory_bytes = max(cap.peak_memory_bytes, peak)
            if rc:
                run.checkpoint(self.work)
            elif run.epoch < MODERN_EPOCHS:
                history = read(self.work / "runs" / run.name / "history.json")
                segment = history[run.epoch:end]
                if not segment:
                    raise RuntimeError(f"{run.name} produced no new epochs in history.json (expected through {end})")
                rates.append(sum(h["samples"] for h in segment) / sum(h["wall_seconds"] for h in segment))
                run.epoch = end
            self.journal.event("exit", run=run.name, gpu=gpu, through_epoch=end, epoch=run.epoch,
                               returncode=rc, peak_memory_bytes=peak)
            run.record_exit(rc)
            if rc == 75:
                oom = True
            elif rc:
                errors = True
                if run.failures > MAX_RETRIES:
                    self.failed[run.name] = run.failure(gpu, rc)
                    self.save_failed()
                    continue
            if rc or end < MODERN_EPOCHS:
                self.pending.add(run.name)
        rate = sum(rates)
        action = "hold"
        if oom or (probing and not errors):
            action = cap.observe(len(jobs), rate, self.totals[kind], oom, uuid)
        self.journal.event("wave", gpu=gpu, kind=kind, concurrency=len(jobs), runs=[r.name for r, _, _ in jobs],
                           samples_per_second=rate, job_rates=rates, decision=action, next_limit=cap.limit,
                           best_rate=cap.best_rate, probing=cap.probing, peak_memory_bytes=cap.peak_memory_bytes)

    def next_wave(self, gpu):
        groups = defaultdict(list)
        for name in sorted(self.pending, key=lambda n: (-self.runs[n].epoch, n)):
            run = self.runs[name]
            if self.capacities[gpu, run.kind].limit:
                if run.solo:
                    return [run], False
                groups[run.kind].append(run)
        if not groups:
            return [], False
        busy = Counter(kind for kind, _, _ in self.waves.values())

        def priority(kind):
            cap = self.capacities[gpu, kind]
            group = groups[kind]
            return (not busy[kind], len(group) >= cap.limit, cap.best_rate > 0,
                    min(len(group), cap.limit), group[0].epoch)

        kind = max(groups, key=priority)
        cap = self.capacities[gpu, kind]
        runs = groups[kind][:cap.limit]
        probing = cap.probing and len(runs) == cap.limit and all(r.epoch < MODERN_EPOCHS for r in runs)
        return runs, probing

    def launch_wave(self, gpu, uuid, workers, start):
        runs, probing = self.next_wave(gpu)
        if not runs:
            return
        key = gpu, runs[0].kind
        if len(runs) > 1 and key in self.resumed_probes:
            # A recorded increase may still be untested when the scheduler restarts.
            self.resumed_probes.remove(key)
            cap = self.capacities[key]
            limit = cap.memory_limit(uuid, resuming_probe=True)
            if limit < cap.limit:
                cap.limit, cap.probing = limit, False
                runs, probing = runs[:limit], False
                self.journal.event("resume_capacity", gpu=gpu, kind=runs[0].kind, decision="memory_hold",
                                   next_limit=limit, best_rate=cap.best_rate, probing=False,
                                   peak_memory_bytes=cap.peak_memory_bytes)
        jobs = []
        for run in runs:
            self.pending.remove(run.name)
            end = min(MODERN_EPOCHS, run.epoch + (1 if run.solo or probing else 5))
            if run.gpu is not None and run.gpu != gpu:
                self.journal.event("rebalance", run=run.name, previous_gpu=run.gpu, gpu=gpu, epoch=run.epoch)
            run.gpu = gpu
            replay_only = run.epoch == MODERN_EPOCHS
            cmd = ["analysis.ravd_replay.bnfix_schedule", "worker", str(self.work / "configs" / run.config),
                   str(self.work), str(end), str(workers), str(gpu)]
            if replay_only:
                cmd.append("--replay-only")
            try:
                proc = start(cmd, uuid, self.work / "logs" / (run.name + ".log"))
            except OSError as exc:
                raise RuntimeError(f"launcher failed on GPU {gpu} for {run.name}: {exc}") from exc
            self.owned.add(proc)
            jobs.append((run, end, proc))
            self.journal.event("start", run=run.name, gpu=gpu, pid=proc.pid, start_epoch=min(run.epoch + 1, end),
                               through_epoch=end, concurrency=len(runs), retry=run.failures, replay_only=replay_only)
        self.waves[gpu] = runs[0].kind, probing, jobs


def schedule(rows, work, devices, workers, journal, *, resume=False, start=None):
    queue = RunQueue(rows, work, journal)
    if resume:
        queue.restore()
    try:
        while queue.pending or queue.waves:
            for gpu, (kind, probing, jobs) in list(queue.waves.items()):
                if any(proc.poll() is None for _, _, proc in jobs):
                    continue
                queue.finish_wave(gpu, devices[gpu], kind, probing, jobs)
                del queue.waves[gpu]
            for gpu, uuid in devices.items():
                if gpu not in queue.waves and queue.pending:
                    queue.launch_wave(gpu, uuid, workers, start or launch)
            if queue.pending and not queue.waves:
                raise RuntimeError("no GPU has sufficient memory for the remaining jobs")
            if queue.waves:
                sleep(1)
    finally:
        stop_owned(queue.owned)
    return {"runs": len(rows), "completed": len(rows) - len(queue.failed), "failed": len(queue.failed)}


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
        return ("out of memory" in msg or "cudnn_status_alloc_failed" in msg or "cublas_status_alloc_failed" in msg
                or ("cublascreate" in msg and "cublas_status_not_initialized" in msg))
    return False


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ["worker"]:
        _, config, work, end, workers, gpu, *options = argv
        if options not in ([], ["--replay-only"]):
            raise ValueError(f"unknown worker options: {options}")
        try:
            worker(Path(config), Path(work), int(end), int(workers), int(gpu), replay_only=bool(options))
        except RuntimeError as exc:
            if not _is_cuda_oom(exc):
                raise
            print(exc, file=sys.stderr)
            return 75
        return 0
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("manifest", type=Path)
    p.add_argument("work", type=Path, help="output directory for smoke, runs and E4 references")
    p.add_argument("locks", type=Path, help="existing L40 allocation directory containing gpu0.lock ... gpu3.lock")
    p.add_argument("--workers", type=int, default=4)
    p.add_argument("--resume", action="store_true")
    args = p.parse_args(argv)
    work = args.work.resolve()
    work.mkdir(parents=True, exist_ok=True)
    journal = Journal(work)
    with interrupt_on_term(), (work / ".schedule.lock").open("a+") as instance:
        fcntl.flock(instance, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if not args.resume and any((work / path).exists() for path in ("events.jsonl", "runs", "complete.json", "STOP.json")):
            raise ValueError("use a fresh scheduling directory")
        try:
            if args.resume and (work / "STOP.json").exists():
                (work / "STOP.json").rename(work / f"STOP.{utc()}.json")
            rows = load_jobs(args.manifest)
            (work / "logs").mkdir(exist_ok=True)
            lock_fds = []
            with card_locks(args.locks, journal, lock_fds) as devices:
                start = partial(launch, lock_fds=tuple(lock_fds))
                if args.resume:
                    verify_inputs(work, rows)
                    if (work / "complete.json").exists():
                        return 0
                else:
                    journal.event("smoke_start", gpu=0)
                    proc = start(["analysis.ravd_replay.bnfix_smoke", str(args.manifest), str(work),
                                  "--workers", str(args.workers)], devices[0], work / "logs" / "smoke.log")
                    try:
                        rc = proc.wait()
                    finally:
                        stop_owned([proc])
                    if rc or not read(work / "smoke.json")["passed"]:
                        raise RuntimeError("smoke gate failed; see smoke.json and logs/smoke.log")
                    journal.event("smoke_passed", gpu=0)
                    prepare_inputs(args.manifest, work, rows)
                counts = schedule(rows, work, devices, args.workers, journal, resume=args.resume, start=start)
                if not counts["completed"]:
                    raise RuntimeError("all runs failed; see failed.json")
                evaluate.write_json(work / "complete.json", {"utc": utc(), **counts})
        except BaseException as exc:
            journal.stop(reason=str(exc) or type(exc).__name__)
            raise
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
