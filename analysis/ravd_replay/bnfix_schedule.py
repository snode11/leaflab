"""Smoke-gated, continuous scheduling of the BN matrix on four shared L40s.

Each job runs in one worker process from its checkpoint to the final epoch. A card admits the next job
as soon as one of its jobs exits and the job's estimated GPU memory fits; there is no barrier between jobs.
Admission order prefers the most remaining work, pairs validation-heavy jobs with training-heavy ones, and
staggers jobs of the same kind on one card so their CPU-bound validation phases do not coincide.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
from contextlib import contextmanager, suppress
from dataclasses import dataclass, field
import fcntl
from functools import partial
import json
import os
from pathlib import Path
import shutil
import signal
from statistics import median
import subprocess
import sys
from time import monotonic, sleep

import torch

from experiments.ravd import bn_recal, evaluate, train
from .bn_diagnostic import read
from .bn_schedule import Journal, card_locks, utc
from .bnfix_checks import check_history, save_reproduction
from .bnfix_jobs import checked_config, load_jobs
from .jobs_c import MODERN_EPOCHS


E4_FILES = ("last.pt", "config.json", "run_record.json", "history.json", "val_predictions_selected.npz")
REPRODUCTION_FILES = ("reproduction.json", "val_predictions_reproduced.npz")
MIB = 1024 ** 2
GIB = 1024 ** 3
MEMORY_MARGIN = 2 * GIB
PER_JOB_OVERHEAD = GIB  # CUDA context outside PyTorch's reserved peak.
DEFAULT_FOOTPRINT = 16 * GIB  # Used only before any job of any kind has reported its memory.
DEFAULT_STAGGER_SECONDS = 60.
VAL_HEAVY = .25  # Validation plus BN recalibration share of an epoch's wall time.
PAIRING_WINDOW = .6  # A complementary job may be chosen if it has this share of the top job's remaining work.
SAMPLE_SECONDS = 10.
APPS_FALLBACK_SECONDS = 60.  # Grace period before falling back when nvidia-smi omits worker PIDs.
OOM_COOLDOWN_SECONDS = 1800.  # A card's job limit stays lowered this long after an OOM.
OOM_BACKOFF_SECONDS = 60.  # Pause a card briefly after a solo OOM to avoid tight retry loops.
MAX_RETRIES = 2


def worker(cfg_path, work, workers, eval_workers, gpu):
    cfg = read(cfg_path)
    name = cfg["run_name"]
    directory = work / "runs" / name
    journal = Journal(work)

    def progress(h):
        journal.event("epoch", run=name, gpu=gpu, epoch=h["epoch"], samples=h["samples"],
                      seconds=h["wall_seconds"], train_seconds=h["train_seconds"], val_seconds=h["val_seconds"],
                      samples_per_second=h["samples"] / h["wall_seconds"],
                      peak_memory_bytes=torch.cuda.max_memory_reserved())

    try:
        bn_recal.development_images(cfg, "val")
        # A completed run record returns at once, after its configuration digest is checked.
        record = train.run_training(cfg, run_root=directory.parent, through_epoch=MODERN_EPOCHS,
                                    epoch_callback=progress, device="cuda:0", num_workers=workers,
                                    eval_num_workers=eval_workers)
        if record["status"] != "completed":
            raise ValueError(f"{name}: {record['status']}")
        path = directory / "history.json"
        history = read(path) if path.is_file() else []
        if len(history) < MODERN_EPOCHS:
            # last.pt is published before history.json at an epoch boundary.
            checkpoint = torch.load(directory / "last.pt", map_location="cpu", weights_only=True)
            if checkpoint["epoch"] != MODERN_EPOCHS:
                raise ValueError(f"{name}: checkpoint does not reach epoch {MODERN_EPOCHS}")
            history = checkpoint["history"]
            del checkpoint
            check_history(history, MODERN_EPOCHS)
            evaluate.write_json(path, history)
        else:
            check_history(history, MODERN_EPOCHS)
        save_reproduction(directory, cfg, "cuda:0", eval_workers)
    finally:
        if torch.cuda.is_initialized():
            journal.event("worker_memory", run=name, gpu=gpu, peak_memory_bytes=torch.cuda.max_memory_reserved())


def sample_gpus():
    """Return ({uuid: (total, used)}, {pid: used}) in bytes, or None when nvidia-smi cannot be run.

    Cards and processes whose memory nvidia-smi cannot report are left out.
    """
    def query(fields):
        return subprocess.check_output(["nvidia-smi", fields, "--format=csv,noheader,nounits"],
                                       text=True, timeout=10).splitlines()

    try:
        lines = query("--query-gpu=uuid,memory.total,memory.used")
    except (OSError, subprocess.SubprocessError):
        return None
    cards = {}
    for line in lines:
        # A card without a valid reading is left out and treated as unmeasured.
        with suppress(ValueError):
            uuid, total, used = map(str.strip, line.split(","))
            total, used = int(total), int(used)
            if total > 0 and 0 <= used <= total:
                cards[uuid] = total * MIB, used * MIB
    apps = {}
    with suppress(OSError, subprocess.SubprocessError):
        for line in query("--query-compute-apps=pid,used_gpu_memory"):
            with suppress(ValueError):
                pid, used = map(str.strip, line.split(","))
                apps[int(pid)] = int(used) * MIB
    return cards, apps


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
    proc: object = None
    started: float = 0.

    def checkpoint(self, work):
        path = work / "runs" / self.name / "history.json"
        try:
            history = read(path)
            epoch = history[-1]["epoch"] if history else 0
            if type(epoch) is int and 0 <= epoch <= MODERN_EPOCHS:
                self.epoch = epoch
        except (OSError, ValueError, TypeError, KeyError, IndexError):
            # Keep the last known epoch when the checkpoint metadata cannot be read.
            pass

    def reproduced(self, work):
        directory = work / "runs" / self.name
        return self.epoch == MODERN_EPOCHS and all(
            (directory / f).is_file() and (directory / f).stat().st_size for f in REPRODUCTION_FILES)

    def failure(self, rc):
        return {"run": self.name, "gpu": self.gpu, "epoch": self.epoch, "log": f"logs/{self.name}.log",
                "returncode": rc}


@dataclass
class Kinds:
    """Per-kind timing and GPU memory observed from epochs, worker reports and nvidia-smi."""
    walls: dict = field(default_factory=lambda: defaultdict(list))
    vals: dict = field(default_factory=lambda: defaultdict(list))
    shares: dict = field(default_factory=lambda: defaultdict(list))
    reserved: dict = field(default_factory=lambda: defaultdict(int))
    observed: dict = field(default_factory=lambda: defaultdict(int))
    confirmed: set = field(default_factory=set)

    def epoch(self, kind, wall, train_seconds=None, val_seconds=None):
        if not wall or wall <= 0:
            return
        self.walls[kind].append(wall)
        if val_seconds is not None and train_seconds is not None:
            self.vals[kind].append(val_seconds)
            self.shares[kind].append(val_seconds / wall)

    def memory(self, kind, reserved=0, observed=0, *, confirmed=True):
        self.reserved[kind] = max(self.reserved[kind], reserved or 0)
        self.observed[kind] = max(self.observed[kind], observed or 0)
        if confirmed and reserved:
            self.confirmed.add(kind)

    def _known(self, kind):
        reserved = self.reserved.get(kind, 0)
        return max(reserved + PER_JOB_OVERHEAD if reserved else 0, self.observed.get(kind, 0))

    def footprint(self, kind):
        known = self._known(kind)
        if kind in self.confirmed:
            return known
        others = [self._known(k) for k in self.confirmed]
        fallback = max(others, default=0) or DEFAULT_FOOTPRINT
        return max(known, fallback)

    def wall(self, kind):
        if self.walls.get(kind):
            return median(self.walls[kind])
        everything = [w for ws in self.walls.values() for w in ws]
        return median(everything) if everything else 1.

    def val_share(self, kind):
        return median(self.shares[kind]) if self.shares.get(kind) else None

    def val_seconds(self, kind):
        return median(self.vals[kind]) if self.vals.get(kind) else DEFAULT_STAGGER_SECONDS


class Scheduler:
    def __init__(self, rows, work, devices, workers, eval_workers, journal, *, max_per_card=2,
                 start=launch, sample=None, clock=monotonic):
        self.work, self.devices, self.journal = work, devices, journal
        self.workers, self.eval_workers = workers, eval_workers
        self.start_process, self.sample, self.clock = start, sample or sample_gpus, clock
        self.runs = {r["run_name"]: Run(r["run_name"], r["config"], (r["dataset"], r["arm"], r["group"]))
                     for r in rows}
        self.pending = set(self.runs)
        self.done, self.failed = set(), {}
        self.max_per_card = max_per_card
        self.lowered = {}  # gpu -> (limit, until)
        self.oom_backoff = {}  # gpu -> until
        self.running = {gpu: [] for gpu in devices}
        self.hold = {}
        self.apps_warned = set()
        self.kinds = Kinds()
        self.snapshot, self.sampled = None, None
        self.event_offset = 0

    # Journal ---------------------------------------------------------------------------------------
    def read_events(self):
        path = self.work / "events.jsonl"
        if not path.is_file():
            return
        with path.open("rb") as stream:
            fcntl.flock(stream, fcntl.LOCK_SH)
            stream.seek(self.event_offset)
            for line in stream:
                if not line.endswith(b"\n"):
                    break
                self.event_offset += len(line)
                yield json.loads(line)

    def ingest(self):
        """Fold worker reports into the per-kind estimates and job progress."""
        for event in self.read_events():
            run = self.runs.get(event.get("run"))
            if run is None:
                continue
            if event["action"] == "epoch":
                run.epoch = max(run.epoch, event["epoch"])
                self.kinds.epoch(run.kind, event.get("seconds"), event.get("train_seconds"), event.get("val_seconds"))
                self.kinds.memory(run.kind, reserved=event.get("peak_memory_bytes", 0), confirmed=True)
            elif event["action"] == "worker_memory":
                self.kinds.memory(run.kind, reserved=event.get("peak_memory_bytes", 0), confirmed=False)

    def restore(self):
        """Rebuild progress from checkpoints, retry counts and memory reports of earlier schedulers."""
        path = self.work / "failed.json"
        if path.is_file():
            self.failed = {f["run"]: f for f in read(path)["failed"]}
        for run in self.runs.values():
            run.checkpoint(self.work)
            history_path = self.work / "runs" / run.name / "history.json"
            if history_path.is_file():
                for h in read(history_path):
                    self.kinds.epoch(run.kind, h.get("wall_seconds"), h.get("train_seconds"), h.get("val_seconds"))
            if run.reproduced(self.work):
                self.pending.discard(run.name)
                self.done.add(run.name)
        for event in self.read_events():
            run = self.runs.get(event.get("run"))
            action = event["action"]
            if action == "footprint":
                self.kinds.memory(tuple(event["kind"]), observed=event["bytes"])
            if run is None:
                continue
            if action == "epoch":
                # Older epoch records carry no peak; run_record.json holds only the allocated peak and is not used.
                self.kinds.memory(run.kind, reserved=event.get("peak_memory_bytes", 0), confirmed=True)
            elif action == "worker_memory":
                self.kinds.memory(run.kind, reserved=event.get("peak_memory_bytes", 0), confirmed=False)
            elif action == "exit" and event["returncode"] not in (0, 75):
                run.failures += 1
                if run.failures > MAX_RETRIES:
                    self.failed.setdefault(run.name, {**run.failure(event["returncode"]), "gpu": event["gpu"]})
        self.pending.difference_update(self.failed)
        if self.failed:
            self.save_failed()

    def save_failed(self):
        evaluate.write_json(self.work / "failed.json", {"failed": list(self.failed.values())})

    # Cards -----------------------------------------------------------------------------------------
    def limit(self, gpu):
        limit, until = self.lowered.get(gpu, (self.max_per_card, None))
        if until is not None and self.clock() >= until:
            del self.lowered[gpu]
            return self.max_per_card
        return limit

    def active(self):
        return [run for jobs in self.running.values() for run in jobs]

    def observe(self, force=False):
        now = self.clock()
        if not force and self.sampled is not None and now - self.sampled < SAMPLE_SECONDS:
            return
        self.snapshot, self.sampled = self.sample(), now
        if self.snapshot is None:
            return
        cards, apps = self.snapshot
        for run in self.active():
            pid = run.proc.pid
            used = apps.get(pid, 0)
            if used > self.kinds.observed.get(run.kind, 0):
                self.kinds.memory(run.kind, observed=used)
                self.journal.event("footprint", run=run.name, gpu=run.gpu, kind=run.kind, bytes=used)
            elif (pid not in apps and now - run.started >= APPS_FALLBACK_SECONDS
                  and cards.get(self.devices[run.gpu], (0, 0))[1] > 0
                  and (run.gpu, pid) not in self.apps_warned):
                self.apps_warned.add((run.gpu, pid))
                attributed = self.kinds.reserved[run.kind] if run.kind in self.kinds.confirmed else 0
                self.journal.event("apps_unreported", run=run.name, gpu=run.gpu, pid=pid,
                                   attributed_bytes=attributed)

    def _attributed_memory(self, run, apps, now):
        pid = run.proc.pid
        if pid in apps:
            return apps[pid]
        if now - run.started >= APPS_FALLBACK_SECONDS and run.kind in self.kinds.confirmed:
            return self.kinds.reserved[run.kind]
        return 0

    def free_memory(self, gpu):
        """Bytes a new job may use on this card, or None when the card cannot be measured."""
        if self.snapshot is None or self.devices[gpu] not in self.snapshot[0]:
            return None
        cards, apps = self.snapshot
        total, used = cards[self.devices[gpu]]
        jobs = self.running[gpu]
        now = self.clock()
        # Own processes without a reading stay inside `other` while starting; once past
        # APPS_FALLBACK_SECONDS, attribute their confirmed reserved peak so missing PIDs do not
        # permanently double-count them and collapse concurrency to 1.
        other = max(0, used - sum(self._attributed_memory(run, apps, now) for run in jobs))
        return total - other - sum(self.kinds.footprint(run.kind) for run in jobs) - MEMORY_MARGIN

    def remaining(self, run):
        return (MODERN_EPOCHS - run.epoch) * self.kinds.wall(run.kind)

    def _val_heavy(self, kind):
        share = self.kinds.val_share(kind)
        return None if share is None else share >= VAL_HEAVY

    def candidates(self, gpu):
        order = sorted((self.runs[n] for n in self.pending), key=lambda r: (-self.remaining(r), r.name))
        jobs = self.running[gpu]
        if not order or not jobs:
            return order
        has_heavy = any(self._val_heavy(r.kind) is True for r in jobs)
        has_light = any(self._val_heavy(r.kind) is False for r in jobs)
        if has_heavy == has_light:
            return order
        want_heavy = has_light
        floor = PAIRING_WINDOW * self.remaining(order[0])
        paired = [r for r in order if self.remaining(r) >= floor and self._val_heavy(r.kind) is want_heavy]
        return paired + [r for r in order if r not in paired]

    def admit(self, gpu):
        while self.pending:
            now = self.clock()
            if now < self.oom_backoff.get(gpu, now):
                return
            jobs = self.running[gpu]
            if not jobs:
                self.hold.pop(gpu, None)
            if len(jobs) >= self.limit(gpu):
                return
            free = self.free_memory(gpu)
            choice = None
            for run in self.candidates(gpu):
                if (free is None and not jobs) or (free is not None and self.kinds.footprint(run.kind) <= free):
                    choice = run
                    break
            if choice is None:
                return
            ready = max((other.started + self.kinds.val_seconds(other.kind) for other in jobs
                         if other.kind[:2] == choice.kind[:2]), default=now)
            if now < ready:
                if self.hold.get(gpu) != (ready, choice.name):
                    self.hold[gpu] = ready, choice.name
                    self.journal.event("stagger", gpu=gpu, run=choice.name, kind=choice.kind, wait_seconds=ready - now)
                return
            self.hold.pop(gpu, None)
            self.launch(gpu, choice, free)

    def launch(self, gpu, run, free):
        cmd = ["analysis.ravd_replay.bnfix_schedule", "worker", str(self.work / "configs" / run.config),
               str(self.work), str(self.workers), str(self.eval_workers), str(gpu)]
        try:
            proc = self.start_process(cmd, self.devices[gpu], self.work / "logs" / (run.name + ".log"))
        except OSError as exc:
            raise RuntimeError(f"launcher failed on GPU {gpu} for {run.name}: {exc}") from exc
        run.proc, run.gpu, run.started = proc, gpu, self.clock()
        self.pending.remove(run.name)
        self.running[gpu].append(run)
        self.journal.event("start", run=run.name, gpu=gpu, pid=proc.pid, start_epoch=min(run.epoch + 1, MODERN_EPOCHS),
                           through_epoch=MODERN_EPOCHS, concurrency=len(self.running[gpu]), retry=run.failures,
                           footprint_bytes=self.kinds.footprint(run.kind), free_bytes=free)

    def reap(self):
        exited = False
        for gpu, jobs in self.running.items():
            for run in list(jobs):
                rc = run.proc.poll()
                if rc is None:
                    continue
                exited = True
                jobs.remove(run)
                self.hold.pop(gpu, None)
                self.apps_warned.discard((gpu, run.proc.pid))
                run.checkpoint(self.work)
                self.journal.event("exit", run=run.name, gpu=gpu, epoch=run.epoch, returncode=rc)
                if rc == 0 and run.reproduced(self.work):
                    self.done.add(run.name)
                elif rc == 75:
                    # Admission already checks memory; the lower limit only absorbs a transient surge.
                    cap = max(1, len(jobs))
                    now = self.clock()
                    if cap < self.limit(gpu):
                        self.lowered[gpu] = cap, now + OOM_COOLDOWN_SECONDS
                        self.journal.event("oom_cap", gpu=gpu, run=run.name, max_per_card=cap,
                                           seconds=OOM_COOLDOWN_SECONDS)
                    elif gpu in self.lowered:
                        self.lowered[gpu] = cap, now + OOM_COOLDOWN_SECONDS
                    if not jobs:
                        self.oom_backoff[gpu] = now + OOM_BACKOFF_SECONDS
                        self.journal.event("oom_backoff", gpu=gpu, run=run.name, seconds=OOM_BACKOFF_SECONDS)
                    self.pending.add(run.name)
                else:
                    run.failures += 1
                    if run.failures > MAX_RETRIES:
                        self.failed[run.name] = run.failure(rc)
                        self.save_failed()
                    else:
                        self.pending.add(run.name)
        if exited:
            # Exited workers still appear in the last sample's card usage.
            self.observe(force=True)

    def run(self):
        waiting = None
        try:
            while self.pending or self.active():
                self.ingest()
                self.reap()
                self.observe()
                for gpu in self.devices:
                    self.admit(gpu)
                if self.pending and not self.active():
                    now = self.clock()
                    if waiting is None or now - waiting >= 60:
                        waiting = now
                        self.journal.event("waiting_memory", pending=len(self.pending))
                sleep(1)
        finally:
            stop_owned([run.proc for run in self.active()])
        return {"runs": len(self.runs), "completed": len(self.done), "failed": len(self.failed)}


def schedule(rows, work, devices, workers, journal, *, eval_workers=None, max_per_card=2, resume=False,
             start=None, sample=None, clock=monotonic):
    queue = Scheduler(rows, work, devices, workers, workers if eval_workers is None else eval_workers, journal,
                      max_per_card=max_per_card, start=start or launch, sample=sample, clock=clock)
    if resume:
        queue.restore()
    else:
        # Smoke and earlier events belong to this run but carry no per-job progress yet.
        queue.ingest()
    return queue.run()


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
        _, config, work, workers, eval_workers, gpu = argv
        try:
            worker(Path(config), Path(work), int(workers), int(eval_workers), int(gpu))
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
    p.add_argument("--workers", type=int, default=4, help="DataLoader workers for training")
    p.add_argument("--eval-workers", type=int, default=8,
                   help="DataLoader workers for validation, BN recalibration and the final reproduction")
    p.add_argument("--max-per-card", type=int, default=2)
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
                journal.event("scheduler", workers=args.workers, eval_workers=args.eval_workers,
                              max_per_card=args.max_per_card, resume=args.resume)
                counts = schedule(rows, work, devices, args.workers, journal, eval_workers=args.eval_workers,
                                  max_per_card=args.max_per_card, resume=args.resume, start=start)
                if not counts["completed"]:
                    raise RuntimeError("all runs failed; see failed.json")
                evaluate.write_json(work / "complete.json", {"utc": utc(), **counts})
        except BaseException as exc:
            journal.stop(reason=str(exc) or type(exc).__name__)
            raise
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
