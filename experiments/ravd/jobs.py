"""Validate, run and inspect a local POSIX queue of RAVD training processes."""
from __future__ import annotations

import argparse
from collections import Counter
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import fcntl
import hashlib
import json
import math
import os
from pathlib import Path
from queue import Empty, SimpleQueue
import signal
import subprocess
import sys
import threading
import time

from . import train
from .evaluate import write_json


REPO_ROOT = Path(__file__).resolve().parents[2]
STATUSES = ("pending", "running", "completed", "nan", "failed", "paused_nan",
            "budget_stopped", "interrupted")
_WAITING = {"pending", "interrupted", "budget_stopped"}
_TERM_TIMEOUT = 60.0


@dataclass
class Queue:
    queue_name: str
    queue_sha256: str
    output_dir: Path
    gpus: list[int]
    per_gpu: int
    gpu_hour_budget: float
    num_workers: int
    jobs: list[dict]

    @property
    def directory(self) -> Path:
        return self.output_dir / "_queue" / self.queue_name

    def check_jobs(self, state):
        if len(state["jobs"]) != len(self.jobs):
            raise ValueError(f"job count differs from {self.directory / 'jobs.json'}")
        for saved, job in zip(state["jobs"], self.jobs):
            if any(saved[k] != v for k, v in job.items()):
                raise ValueError(f"job identity differs from jobs.json for {job['run_name']}")
            if saved["status"] not in STATUSES:
                raise ValueError(f"unknown job status in jobs.json for {job['run_name']}")


def _fields(obj, keys, label):
    if not isinstance(obj, dict):
        raise ValueError(f"{label} must be an object")
    missing, unknown = keys - obj.keys(), obj.keys() - keys
    if missing or unknown:
        raise ValueError(f"{label} fields: missing {sorted(missing)}, unknown {sorted(unknown)}")


def _unique_keys(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError(f"duplicate queue field {key!r}")
        obj[key] = value
    return obj


def load_queue(path) -> Queue:
    """Read the queue and its training configs without creating any artifacts."""
    path = Path(path).absolute()
    raw = path.read_bytes()
    data = json.loads(raw, object_pairs_hook=_unique_keys)
    _fields(data, {"schema", "queue_name", "gpus", "per_gpu", "gpu_hour_budget",
                   "num_workers", "jobs"}, "queue")
    if data["schema"] != "ravd_job_queue_v1":
        raise ValueError("expected schema ravd_job_queue_v1")
    name = data["queue_name"]
    if (not isinstance(name, str) or not name.strip() or Path(name).name != name
            or name in (".", "..") or "\0" in name):
        raise ValueError("queue_name must be a single directory name")
    gpus = data["gpus"]
    if (not isinstance(gpus, list) or not gpus or any(type(g) is not int or g < 0 for g in gpus)
            or len(set(gpus)) != len(gpus)):
        raise ValueError("gpus must be a nonempty list of distinct nonnegative integer IDs")
    for key, minimum in (("per_gpu", 1), ("num_workers", 0)):
        if type(data[key]) is not int or data[key] < minimum:
            raise ValueError(f"{key} must be an integer >= {minimum}")
    budget = data["gpu_hour_budget"]
    if type(budget) not in (int, float) or not math.isfinite(budget) or budget < 0:
        raise ValueError("gpu_hour_budget must be a finite nonnegative number")
    if not isinstance(data["jobs"], list) or not data["jobs"]:
        raise ValueError("jobs must be a nonempty list")

    jobs, names = [], set()
    output_dir = None
    for entry in data["jobs"]:
        _fields(entry, {"config"}, "job")
        config_path = entry["config"]
        if not isinstance(config_path, str) or not config_path.strip():
            raise ValueError("config must be a nonempty path string")
        config_path = (path.parent / config_path).resolve()
        config = train.validate_config(config_path)
        run_name = config["run_name"]
        if run_name in names or run_name == "_queue" or "\0" in run_name:
            raise ValueError(f"duplicate or reserved run_name {run_name!r}")
        names.add(run_name)
        directory = (REPO_ROOT / config["output_dir"]).resolve()
        if output_dir is not None and output_dir != directory:
            raise ValueError("all jobs must share the same output_dir")
        output_dir = directory
        digest = train.config_sha256(config)
        saved = directory / run_name / "config.json"
        if saved.exists() and train.config_sha256(json.loads(saved.read_bytes())) != digest:
            raise ValueError(f"{saved} has a different config_sha256")
        jobs.append({"run_name": run_name, "config_path": str(config_path), "config_sha256": digest,
                     "method": config["method"], "seed": config["seed"]})
    return Queue(name, hashlib.sha256(raw).hexdigest(), output_dir, sorted(gpus),
                 data["per_gpu"], budget, data["num_workers"], jobs)


def status_counts(state):
    counts = Counter(job["status"] for job in state["jobs"])
    return {status: counts[status] for status in STATUSES}


def _load_state(queue):
    settings = {"queue_name": queue.queue_name, "gpus": queue.gpus, "per_gpu": queue.per_gpu,
                "num_workers": queue.num_workers}
    path = queue.directory / "jobs.json"
    if path.exists():
        state = json.loads(path.read_bytes())
        queue.check_jobs(state)
        hours = state["gpu_hours"]
        if type(hours) not in (float, int) or not math.isfinite(hours) or hours < 0:
            raise ValueError(f"invalid cumulative gpu_hours in {path}")
        if any(state[k] != v for k, v in settings.items()):
            raise ValueError(f"queue settings differ from {path}")
    else:
        state = {**settings, "gpu_hours": 0.0,
                 "jobs": [{**job, "status": "pending", "attempts": []} for job in queue.jobs]}
    state.update(queue_sha256=queue.queue_sha256, gpu_hour_budget=queue.gpu_hour_budget)
    return state


@contextmanager
def _runner_lock(directory):
    directory.mkdir(parents=True, exist_ok=True)
    with (directory / "runner.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise RuntimeError(f"another runner holds {directory / 'runner.lock'}") from exc
        yield


def _train_command(config_path, gpu, num_workers):
    return [sys.executable, "-m", "experiments.ravd.train", "--config", str(config_path),
            "--device", f"cuda:{gpu}", "--num-workers", str(num_workers)]


def _outcome(directory, exit_code):
    if exit_code is None:
        return "crashed"
    try:
        record = json.loads((directory / "run_record.json").read_bytes())
    except (OSError, ValueError):
        return "crashed"
    if isinstance(record, dict):
        if record.get("status") == "nan":
            return "nan"
        if exit_code == 0 and record.get("status") == "completed":
            return "completed"
    return "crashed"


class _Runner:
    def __init__(self, queue, state, command, poll_seconds):
        self.queue = queue
        self.state = state
        self.command = command
        self.poll_seconds = poll_seconds
        self.env = {**os.environ, "CUBLAS_WORKSPACE_CONFIG": ":4096:8", "PYTHONHASHSEED": "0"}
        self.names = {job["run_name"] for job in queue.jobs}
        self.active = {}
        self.stop_signal = None
        self.wake = SimpleQueue()
        self.utc_origin = datetime.now(timezone.utc)
        self.origin = self.last_tick = time.monotonic()

    def occupancy(self):
        return Counter(job["attempts"][-1]["gpu"] for job, proc in self.active.values())

    def account(self):
        """Integrate occupied GPU count between dispatch and observed child exits."""
        now = time.monotonic()
        self.state["gpu_hours"] += (now - self.last_tick) * len(self.occupancy()) / 3600
        self.last_tick = now
        return (self.utc_origin + timedelta(seconds=now - self.origin)).isoformat()

    def save(self):
        write_json(self.queue.directory / "jobs.json", self.state)

    def archive(self, job, kind):
        directory = self.queue.output_dir / job["run_name"]
        if not directory.exists():
            return
        number = 1
        while True:
            target = directory.with_name(f"{directory.name}.{kind}{number}")
            if target.name not in self.names and not os.path.lexists(target):
                directory.rename(target)
                job["attempts"][-1]["renamed_dir"] = str(target)
                return
            number += 1

    def finish(self, job, exit_code, *, interrupted=False):
        end = self.account()
        name = job["run_name"]
        self.active.pop(name, None)
        result = "interrupted" if interrupted else _outcome(self.queue.output_dir / name, exit_code)
        attempts = job["attempts"]
        attempts[-1].update(end_utc=end, exit_code=exit_code, status=result)
        job["status"] = result
        if result == "crashed":
            if sum(a["status"] == "crashed" for a in attempts) == 1:
                job["status"] = "pending"
                self.archive(job, "crash")
            else:
                job["status"] = "failed"
                self.archive(job, "failed")
        self.save()

    def launch(self, job, gpu):
        config_path = Path(job["config_path"])
        config = train.validate_config(config_path)
        if (train.config_sha256(config) != job["config_sha256"]
                or (REPO_ROOT / config["output_dir"]).resolve() != self.queue.output_dir):
            raise ValueError(f"queued config changed before launch: {config_path}")
        argv = self.command(config_path, gpu, self.queue.num_workers)
        if not isinstance(argv, (list, tuple)) or not argv:
            raise ValueError("command must supply a nonempty argument list")
        if any(not isinstance(arg, (str, Path)) or "\0" in str(arg) for arg in argv):
            raise ValueError("command arguments must be paths or strings without NUL")
        attempts = job["attempts"]
        if attempts and attempts[-1]["renamed_dir"] is None:
            previous = attempts[-1]["status"]
            if previous in ("crashed", "interrupted"):
                self.archive(job, "crash" if previous == "crashed" else "interrupted")
                self.save()
        name = job["run_name"]
        log_path = self.queue.directory / "logs" / f"{name}.attempt{len(attempts) + 1}.log"
        start = self.account()
        if self.stop_signal or self.state["gpu_hours"] >= self.queue.gpu_hour_budget:
            return
        with log_path.open("xb") as log:
            attempts.append({"gpu": gpu, "start_utc": start, "end_utc": None, "exit_code": None,
                             "log_path": str(log_path), "renamed_dir": None, "status": "running"})
            job["status"] = "running"
            try:
                proc = subprocess.Popen(argv, cwd=REPO_ROOT, env=self.env, stdout=log,
                                        stderr=subprocess.STDOUT, start_new_session=True)
            except OSError as exc:
                log.write(f"Cannot start training process: {exc}\n".encode())
                self.finish(job, None)
                return
            self.active[name] = (job, proc)
        self.save()

    def next_job(self):
        nans = Counter(j["method"] for j in self.state["jobs"] if j["status"] == "nan")
        exhausted = self.state["gpu_hours"] >= self.queue.gpu_hour_budget
        candidate = None
        for job in self.state["jobs"]:
            if job["status"] not in _WAITING:
                continue
            if nans[job["method"]] >= 2:
                status = "paused_nan"
            elif exhausted:
                status = "budget_stopped"
            else:
                if candidate is None:
                    candidate = job
                continue
            if job["status"] != status:
                job["status"] = status
                self.save()
        return candidate

    def reap(self, *, interrupted=False):
        for job, proc in list(self.active.values()):
            code = proc.poll()
            if code is not None:
                self.finish(job, code, interrupted=interrupted)

    def wait(self, timeout):
        try:
            self.wake.get(timeout=timeout)
        except Empty:
            pass

    @contextmanager
    def signal_handlers(self):
        def wake(signum, frame):
            if signum != signal.SIGCHLD:
                self.stop_signal = signum
            self.wake.put(None)

        previous = {}
        try:
            if threading.current_thread() is threading.main_thread():
                for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGCHLD):
                    previous[sig] = signal.signal(sig, wake)
            yield
        finally:
            for sig, handler in previous.items():
                signal.signal(sig, handler)

    @staticmethod
    def signal_group(group, sig):
        try:
            os.killpg(group, sig)
            return True
        except ProcessLookupError:
            return False

    def shutdown(self):
        deadline = time.monotonic() + _TERM_TIMEOUT
        self.reap()
        groups = {proc.pid for _, proc in self.active.values() if self.signal_group(proc.pid, signal.SIGTERM)}
        while self.active or groups:
            self.reap(interrupted=True)
            groups = {group for group in groups if self.signal_group(group, 0)}
            if not (self.active or groups):
                break
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                for group in groups:
                    self.signal_group(group, signal.SIGKILL)
                for job, proc in list(self.active.values()):
                    self.finish(job, proc.wait(), interrupted=True)
                break
            self.wait(min(remaining, self.poll_seconds))

    def run(self):
        if any(j["status"] == "running" for j in self.state["jobs"]):
            raise RuntimeError("unclosed running attempt in jobs.json; reconcile its process and evidence")
        (self.queue.directory / "logs").mkdir(exist_ok=True)
        with self.signal_handlers():
            self.state["stop_signal"] = None
            self.save()
            try:
                while not self.stop_signal:
                    self.reap()
                    self.account()
                    candidate = self.next_job()
                    occupied = self.occupancy()
                    gpu = min(self.queue.gpus, key=lambda g: (occupied[g], g))
                    if candidate and occupied[gpu] < self.queue.per_gpu:
                        self.launch(candidate, gpu)
                        continue
                    if not self.active:
                        break
                    self.save()
                    timeout = self.poll_seconds
                    hours_left = self.queue.gpu_hour_budget - self.state["gpu_hours"]
                    if hours_left > 0:
                        timeout = min(timeout, hours_left * 3600 / len(occupied))
                    self.wait(timeout)
            finally:
                if self.active:
                    self.shutdown()
                self.state["stop_signal"] = self.stop_signal
                self.save()
        return self.state


def run_queue(queue_path, *, command=None, poll_seconds=1.0) -> dict:
    """Run or resume the queue and return the final persisted jobs.json content."""
    if not math.isfinite(poll_seconds) or poll_seconds < 0:
        raise ValueError("poll_seconds must be finite and nonnegative")
    queue = load_queue(queue_path)
    with _runner_lock(queue.directory):
        state = _load_state(queue)
        return _Runner(queue, state, _train_command if command is None else command, poll_seconds).run()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("run", "check", "status"))
    parser.add_argument("--queue", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        if args.action == "run":
            state = run_queue(args.queue)
        else:
            queue = load_queue(args.queue)
            if args.action == "check":
                print(json.dumps({"jobs": len(queue.jobs),
                                  "methods": Counter(j["method"] for j in queue.jobs)}))
                return 0
            state = _load_state(queue)
        print(json.dumps({"statuses": status_counts(state), "gpu_hours": state["gpu_hours"]}))
        if args.action == "run" and state["stop_signal"]:
            return 128 + state["stop_signal"]
        return 0
    except (OSError, ValueError, RuntimeError) as exc:
        parser.exit(1, f"{exc}\n")


if __name__ == "__main__":
    raise SystemExit(main())
