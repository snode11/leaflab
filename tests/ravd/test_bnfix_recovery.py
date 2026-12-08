from contextlib import contextmanager
import json
import os
from pathlib import Path
import signal
import subprocess

import pytest
import torch

from analysis.ravd_replay import bnfix_schedule as scheduler, bnfix_supervise as supervisor
from analysis.ravd_replay.bn_diagnostic import read
from analysis.ravd_replay.bn_schedule import Journal
from experiments.ravd.evaluate import write_json


GIB = 1024**3
CUB = ("cub", "crop_replay", "val_recal")
AIRCRAFT = ("aircraft", "crop_replay", "val_recal")
EPOCHS = 3


def rows_for(names, kind=CUB):
    dataset, arm, group = kind
    return [{"run_name": n, "config": f"{n}.json", "dataset": dataset, "arm": arm, "group": group} for n in names]


def events(work, action):
    path = work / "events.jsonl"
    rows = map(json.loads, path.read_text().splitlines()) if path.exists() else []
    return [row for row in rows if row["action"] == action]


def save_history(work, name, end, wall=1., val=None):
    directory = work / "runs" / name
    directory.mkdir(parents=True, exist_ok=True)
    val = wall * .1 if val is None else val
    write_json(directory / "history.json", [
        {"epoch": i, "samples": 12, "wall_seconds": wall, "train_seconds": wall - val, "val_seconds": val}
        for i in range(1, end + 1)])


def save_reproduction(work, name):
    for filename in scheduler.REPRODUCTION_FILES:
        (work / "runs" / name / filename).write_bytes(b"replayed")


class Clock:
    def __init__(self):
        self.now = 0.

    def __call__(self):
        return self.now

    def sleep(self, seconds):
        self.now += seconds


class Process:
    _pid = 1000

    def __init__(self, rc=0, ticks=0, on_exit=None):
        Process._pid += 1
        self.pid = Process._pid
        self.rc, self.ticks, self.on_exit, self.returncode = rc, ticks, on_exit, None

    def poll(self):
        if self.returncode is None:
            if self.ticks:
                self.ticks -= 1
                return None
            if self.on_exit:
                self.on_exit()
            self.returncode = self.rc
        return self.returncode

    def wait(self, **kwargs):
        while self.poll() is None:
            pass
        return self.returncode


class Workers:
    """Fake worker launcher: each job trains for `ticks` scheduler polls, then exits as scripted."""

    def __init__(self, work, ticks=None, script=None):
        self.work, self.ticks, self.script = work, ticks or {}, script or {}
        self.starts, self.procs = [], {}

    def __call__(self, cmd, uuid, log):
        assert cmd[:2] == ["analysis.ravd_replay.bnfix_schedule", "worker"]
        name = Path(cmd[2]).stem
        self.starts.append(name)
        attempt = self.starts.count(name)
        rc, end = self.script.get((name, attempt), (0, EPOCHS))

        def finish():
            save_history(self.work, name, end)
            if rc == 0:
                save_reproduction(self.work, name)

        proc = Process(rc, self.ticks.get(name, 0), finish)
        self.procs.setdefault(name, []).append(proc)
        return proc


@pytest.fixture
def clock(monkeypatch):
    clock = Clock()
    monkeypatch.setattr(scheduler, "sleep", clock.sleep)
    monkeypatch.setattr(scheduler, "MODERN_EPOCHS", EPOCHS)
    return clock


def card(total=int(44.3 * GIB), used=GIB // 2, apps=None):
    return lambda: ({"GPU-A": (total, used)}, dict(apps or {}))


def run_queue(tmp_path, rows, workers, clock, *, devices=None, resume=False, **options):
    options.setdefault("sample", card())
    return scheduler.schedule(rows, tmp_path, devices or {0: "GPU-A"}, 4, Journal(tmp_path), eval_workers=8,
                              resume=resume, start=workers, clock=clock, **options)


# Worker -------------------------------------------------------------------------------------------

@pytest.mark.parametrize("error", [
    torch.cuda.OutOfMemoryError("allocator"),
    RuntimeError("CUDA out of memory"),
    RuntimeError("CUDA ERROR: OUT OF MEMORY"),
    RuntimeError("CUDA error: CUBLAS_STATUS_ALLOC_FAILED when calling cublasCreate(handle)"),
    RuntimeError("cUbLaS_StAtUs_NoT_InItIaLiZeD when calling CUBLASCREATE(handle)"),
    RuntimeError("cudnn_status_ALLOC_FAILED"),
])
def test_worker_allocator_exit_is_75(monkeypatch, error):
    def fail(*args, **kwargs):
        raise error

    monkeypatch.setattr(scheduler, "worker", fail)
    assert scheduler._is_cuda_oom(error)
    assert scheduler.main(["worker", "cfg", "work", "4", "8", "3"]) == 75


@pytest.mark.parametrize("error", ["CUBLAS_STATUS_NOT_INITIALIZED during GEMM", "cublasCreate: invalid value"])
def test_worker_other_cublas_errors_propagate(monkeypatch, error):
    def fail(*args, **kwargs):
        raise RuntimeError(error)

    monkeypatch.setattr(scheduler, "worker", fail)
    assert not scheduler._is_cuda_oom(RuntimeError(error))
    with pytest.raises(RuntimeError, match=error):
        scheduler.main(["worker", "cfg", "work", "4", "8", "3"])


def worker_setup(tmp_path, monkeypatch, run_training):
    cfg = {"run_name": "job"}
    config = tmp_path / "job.json"
    write_json(config, cfg)
    monkeypatch.setattr(scheduler, "MODERN_EPOCHS", 2)
    monkeypatch.setattr(scheduler.bn_recal, "development_images", lambda *a: None)
    monkeypatch.setattr(scheduler.train, "run_training", run_training)
    calls = []
    monkeypatch.setattr(scheduler, "save_reproduction", lambda *args: calls.append(args))
    return config, cfg, tmp_path / "runs" / "job", calls


def test_worker_runs_to_final_epoch_with_eval_workers_and_reports_phases(tmp_path, monkeypatch):
    monkeypatch.setattr(scheduler.torch.cuda, "is_initialized", lambda: True)
    peaks = iter([15 * GIB, 15 * GIB, 16 * GIB])
    monkeypatch.setattr(scheduler.torch.cuda, "max_memory_reserved", lambda: next(peaks))
    entries = [{"epoch": i, "samples": 12, "wall_seconds": 4., "train_seconds": 3., "val_seconds": 1.,
                "loss_components": {"total": 1}, "val_metrics": {"nll": 1}} for i in (1, 2)]
    seen = {}

    def run_training(cfg, *, run_root, through_epoch, epoch_callback, num_workers, eval_num_workers, **kwargs):
        seen.update(through_epoch=through_epoch, num_workers=num_workers, eval_num_workers=eval_num_workers)
        directory = run_root / cfg["run_name"]
        directory.mkdir(parents=True)
        write_json(directory / "history.json", entries)
        for entry in entries:
            epoch_callback(entry)
        return {"status": "completed"}

    config, cfg, directory, calls = worker_setup(tmp_path, monkeypatch, run_training)
    assert scheduler.main(["worker", str(config), str(tmp_path), "4", "8", "3"]) == 0
    assert seen == {"through_epoch": 2, "num_workers": 4, "eval_num_workers": 8}
    assert calls == [(directory, cfg, "cuda:0", 8)]
    epoch, _ = events(tmp_path, "epoch")
    assert (epoch["train_seconds"], epoch["val_seconds"], epoch["seconds"], epoch["peak_memory_bytes"]) == (
        3., 1., 4., 15 * GIB)
    assert events(tmp_path, "worker_memory")[0]["peak_memory_bytes"] == 16 * GIB


def test_worker_rejects_unfinished_record(tmp_path, monkeypatch):
    config, *_ , calls = worker_setup(tmp_path, monkeypatch, lambda *a, **kw: {"status": "in_progress"})
    with pytest.raises(ValueError, match="in_progress"):
        scheduler.main(["worker", str(config), str(tmp_path), "4", "8", "0"])
    assert not calls


def test_worker_recovers_history_published_after_last_checkpoint(tmp_path, monkeypatch):
    entries = [{"epoch": i, "samples": 12, "wall_seconds": 1, "loss_components": {"total": 1},
                "val_metrics": {"nll": 1}} for i in (1, 2)]
    config, _, directory, calls = worker_setup(tmp_path, monkeypatch, lambda *a, **kw: {"status": "completed"})
    directory.mkdir(parents=True)
    write_json(directory / "history.json", entries[:1])
    torch.save({"epoch": 2, "history": entries}, directory / "last.pt")
    assert scheduler.main(["worker", str(config), str(tmp_path), "4", "8", "0"]) == 0
    assert read(directory / "history.json") == entries and len(calls) == 1


# GPU sampling --------------------------------------------------------------------------------------

def test_sample_gpus_reads_cards_and_skips_unreported_processes(monkeypatch):
    def query(command, **kwargs):
        if "--query-gpu=uuid,memory.total,memory.used" in command:
            return "GPU-A, 45363, 3072\nGPU-B, 45363, [N/A]\nGPU-C, 0, 0\n"
        assert "--query-compute-apps=pid,used_gpu_memory" in command
        return "101, 15840\n102, [N/A]\n"

    monkeypatch.setattr(scheduler.subprocess, "check_output", query)
    assert scheduler.sample_gpus() == ({"GPU-A": (45363 * 2**20, 3072 * 2**20)}, {101: 15840 * 2**20})


@pytest.mark.parametrize("error", [subprocess.CalledProcessError(1, "nvidia-smi"),
                                   subprocess.TimeoutExpired("nvidia-smi", 10), FileNotFoundError()])
def test_sample_gpus_fails_closed(monkeypatch, error):
    def query(command, **kwargs):
        raise error

    monkeypatch.setattr(scheduler.subprocess, "check_output", query)
    assert scheduler.sample_gpus() is None


# Admission ------------------------------------------------------------------------------------------

def make(tmp_path, rows, clock, **options):
    options.setdefault("sample", card())
    return scheduler.Scheduler(rows, tmp_path, {0: "GPU-A"}, 4, 8, Journal(tmp_path), clock=clock,
                               start=lambda *a: Process(ticks=10**9), **options)


def test_memory_admits_two_observed_cub_jobs_but_not_a_third(tmp_path, clock):
    queue = make(tmp_path, rows_for("abc"), clock, max_per_card=3)
    queue.kinds.memory(CUB, reserved=int(14.5 * GIB))  # 15.5 GiB per job with its CUDA context.
    for _ in range(3):
        queue.observe(force=True)
        queue.admit(0)
        clock.sleep(61)
    assert [r.name for r in queue.running[0]] == ["a", "b"]
    # A worker that has not reached its peak still counts at its kind's estimate.
    a, b = queue.running[0]
    queue.sample = card(used=GIB // 2 + 2 * GIB, apps={a.proc.pid: GIB, b.proc.pid: GIB})
    queue.observe(force=True)
    queue.admit(0)
    assert len(queue.running[0]) == 2
    assert queue.free_memory(0) == int(44.3 * GIB) - GIB // 2 - 2 * int(15.5 * GIB) - 2 * GIB


def test_nvidia_smi_process_reading_raises_the_estimate(tmp_path, clock):
    queue = make(tmp_path, rows_for("ab"), clock)
    queue.kinds.memory(CUB, reserved=10 * GIB)
    queue.observe(force=True)
    queue.admit(0)
    a, = queue.running[0]
    queue.sample = card(used=GIB // 2 + 15 * GIB, apps={a.proc.pid: 15 * GIB})
    queue.observe(force=True)
    assert queue.kinds.footprint(CUB) == 15 * GIB
    assert events(tmp_path, "footprint")[0]["bytes"] == 15 * GIB


def test_unknown_kind_uses_largest_known_footprint_or_default(tmp_path, clock):
    queue = make(tmp_path, rows_for("a"), clock)
    assert queue.kinds.footprint(CUB) == scheduler.DEFAULT_FOOTPRINT
    # Partial startup observation or unconfirmed worker_memory must not lower the fallback.
    queue.kinds.memory(CUB, observed=GIB // 2)
    queue.kinds.memory(CUB, reserved=4 * GIB, confirmed=False)
    assert queue.kinds.footprint(CUB) == scheduler.DEFAULT_FOOTPRINT
    queue.kinds.memory(CUB, observed=22 * GIB)
    assert queue.kinds.footprint(CUB) == 22 * GIB
    queue.kinds.memory(AIRCRAFT, reserved=12 * GIB)
    assert queue.kinds.footprint(("cub", "region_uniform", "val_recal")) == 13 * GIB


def test_unreported_apps_falls_back_after_grace_and_guards_external_usage(tmp_path, clock):
    queue = make(tmp_path, rows_for("abc"), clock, max_per_card=3)
    queue.kinds.memory(CUB, reserved=int(14.9 * GIB))
    queue.observe(force=True)
    queue.admit(0)
    queue.sample = card(used=int(16.0 * GIB), apps={})
    clock.sleep(20)
    queue.observe(force=True)
    queue.admit(0)
    assert len(queue.running[0]) == 1 and not events(tmp_path, "apps_unreported")
    clock.sleep(scheduler.APPS_FALLBACK_SECONDS)
    queue.observe(force=True)
    queue.admit(0)
    assert len(queue.running[0]) == 2 and len(events(tmp_path, "apps_unreported")) == 1
    queue.sample = card(used=int(36.0 * GIB), apps={})  # External user holds ~20 GiB.
    queue.observe(force=True)
    assert queue.free_memory(0) < queue.kinds.footprint(CUB)


@pytest.mark.parametrize("max_per_card", [1, 2])
def test_failed_card_query_admits_only_on_an_empty_card(tmp_path, clock, max_per_card):
    queue = make(tmp_path, rows_for("ab"), clock, max_per_card=max_per_card, sample=lambda: None)
    for _ in range(3):
        queue.observe(force=True)
        queue.admit(0)
        clock.sleep(61)
    assert len(queue.running[0]) == 1


def test_pairs_validation_heavy_job_with_training_heavy_job(tmp_path, clock):
    rows = rows_for(["air1", "air2"], AIRCRAFT) + rows_for(["cub1", "cub2"], CUB)
    queue = make(tmp_path, rows, clock)
    for _ in range(5):
        queue.kinds.epoch(AIRCRAFT, 210., 148., 62.)  # 30% validation and BN recalibration.
        queue.kinds.epoch(CUB, 250., 232., 18.)  # 7%.
    queue.runs["cub2"].epoch = 1  # 2 x 250 s >= 60% of 3 x 210 s.
    queue.runs["cub1"].epoch = 2  # 1 x 250 s is below it.
    queue.pending.discard("air1")
    assert [r.name for r in queue.candidates(0)] == ["air2", "cub2", "cub1"]
    air1 = queue.runs["air1"]
    air1.proc, air1.gpu = Process(ticks=10**9), 0
    queue.running[0].append(air1)
    assert [r.name for r in queue.candidates(0)] == ["cub2", "air2", "cub1"]
    queue.runs["cub2"].epoch = 2
    assert [r.name for r in queue.candidates(0)] == ["air2", "cub1", "cub2"]
    # Symmetric: a training-heavy job on the card prefers an eligible validation-heavy job over a longer CUB.
    queue.runs["cub2"].epoch = 0  # 3 x 250 s > 3 x 210 s, yet air2 (630 s >= 60% of 750 s) is paired first.
    queue.running[0] = [queue.runs["cub1"]]
    queue.pending.discard("cub1")
    assert [r.name for r in queue.candidates(0)] == ["air2", "cub2"]


def test_same_kind_jobs_start_one_validation_phase_apart(tmp_path, clock):
    batch_cub = ("cub", "crop_replay", "crop_bn_batch")
    queue = make(tmp_path, rows_for(["a"], CUB) + rows_for(["b"], batch_cub), clock)
    for kind in (CUB, batch_cub):
        queue.kinds.memory(kind, reserved=10 * GIB)
        queue.kinds.epoch(kind, 100., 60., 40.)
    queue.observe(force=True)
    queue.admit(0)
    assert [r.name for r in queue.running[0]] == ["a"]
    stagger, = events(tmp_path, "stagger")
    assert (stagger["run"], stagger["wait_seconds"]) == ("b", 40.)
    clock.sleep(39)
    queue.admit(0)
    assert len(queue.running[0]) == 1 and len(events(tmp_path, "stagger")) == 1
    clock.sleep(1)
    queue.admit(0)
    assert [r.name for r in queue.running[0]] == ["a", "b"]
    # Exiting clears any active stagger hold so an empty card admits at once.
    queue.hold[0] = (clock() + 40., "b")
    for run in queue.running[0]:
        run.proc = Process(0)
    save_history(tmp_path, "a", EPOCHS)
    save_reproduction(tmp_path, "a")
    queue.reap()
    assert 0 not in queue.hold


# Scheduling loop ------------------------------------------------------------------------------------

def test_card_refills_as_soon_as_one_job_exits(tmp_path, clock):
    workers = Workers(tmp_path, ticks={"a": 400, "b": 5, "c": 5})
    counts = run_queue(tmp_path, rows_for("abc"), workers, clock)
    assert counts == {"runs": 3, "completed": 3, "failed": 0}
    assert workers.starts == ["a", "b", "c"]
    starts = {e["run"]: e for e in events(tmp_path, "start")}
    exits = {e["run"]: e for e in events(tmp_path, "exit")}
    # c takes b's slot while a is still training; every job runs once through the final epoch.
    assert starts["c"]["utc"] < exits["a"]["utc"]
    assert all(e["through_epoch"] == EPOCHS and e["start_epoch"] == 1 for e in starts.values())


def test_oom_requeues_only_that_job_and_caps_the_card(tmp_path, clock):
    workers = Workers(tmp_path, ticks={"a": 200, "b": 70}, script={("b", 1): (75, 1)})
    counts = run_queue(tmp_path, rows_for("abc"), workers, clock)
    assert counts == {"runs": 3, "completed": 3, "failed": 0}
    cap, = events(tmp_path, "oom_cap")
    assert (cap["run"], cap["max_per_card"]) == ("b", 1)
    assert workers.procs["a"][0].returncode == 0 and len(workers.procs["a"]) == 1
    retry, = [e for e in events(tmp_path, "start") if e["run"] == "b"][1:]
    assert (retry["start_epoch"], retry["retry"], retry["concurrency"]) == (2, 0, 1)


def test_oom_limit_expires_after_cooldown(tmp_path, clock):
    queue = make(tmp_path, rows_for("abc"), clock)
    queue.kinds.memory(CUB, reserved=10 * GIB)
    queue.observe(force=True)
    queue.admit(0)
    clock.sleep(61)
    queue.admit(0)
    a, b = queue.running[0]
    b.proc = Process(75)
    queue.reap()
    assert queue.limit(0) == 1 and [r.name for r in queue.running[0]] == ["a"]
    clock.sleep(61)
    queue.admit(0)
    assert len(queue.running[0]) == 1
    clock.sleep(scheduler.OOM_COOLDOWN_SECONDS)
    queue.admit(0)
    assert queue.limit(0) == 2 and len(queue.running[0]) == 2


def test_solo_oom_backs_off_card_without_blocking_other_cards(tmp_path, clock):
    queue = scheduler.Scheduler(rows_for("a"), tmp_path, {0: "GPU-A", 1: "GPU-B"}, 4, 8, Journal(tmp_path),
                                clock=clock, start=lambda *a: Process(ticks=10**9), sample=lambda: None)
    queue.observe(force=True)
    queue.admit(0)
    queue.running[0][0].proc = Process(75)
    queue.reap()
    queue.admit(0)
    assert not queue.running[0] and len(events(tmp_path, "oom_backoff")) == 1
    queue.admit(1)
    assert [r.name for r in queue.running[1]] == ["a"]


def test_failure_retries_from_checkpoint_then_records_failed_json(tmp_path, clock):
    script = {("a", i): (3, i) for i in (1, 2, 3)}
    workers = Workers(tmp_path, ticks={"b": 300}, script=script)
    counts = run_queue(tmp_path, rows_for("ab"), workers, clock)
    assert counts == {"runs": 2, "completed": 1, "failed": 1}
    assert workers.starts.count("a") == 3 and workers.starts.count("b") == 1
    assert [e["start_epoch"] for e in events(tmp_path, "start") if e["run"] == "a"] == [1, 2, 3]
    assert read(tmp_path / "failed.json") == {"failed": [
        {"run": "a", "gpu": 0, "epoch": 3, "log": "logs/a.log", "returncode": 3}]}


def test_launch_error_stops_owned_workers(tmp_path, clock, monkeypatch):
    stopped = []
    monkeypatch.setattr(scheduler, "stop_owned", lambda procs: stopped.append(list(procs)))
    launched = []

    def start(cmd, uuid, log):
        if launched:
            raise OSError("process limit reached")
        launched.append(Process(ticks=10**9))
        return launched[0]

    with pytest.raises(RuntimeError, match="launcher failed on GPU 1"):
        run_queue(tmp_path, rows_for("ab"), start, clock, devices={0: "GPU-A", 1: "GPU-A"})
    assert stopped == [launched]


def test_resume_continues_a_wave_journal_as_whole_jobs(tmp_path, clock):
    journal = Journal(tmp_path)
    # Records written by the wave scheduler: probing decisions, segment starts and a misclassified OOM.
    journal.event("wave", gpu=3, kind=CUB, concurrency=3, samples_per_second=46., decision="increase", next_limit=4)
    journal.event("start", run="a", gpu=3, pid=1, start_epoch=1, through_epoch=1, concurrency=4, retry=0)
    journal.event("epoch", run="a", gpu=3, epoch=1, samples=12, seconds=4., samples_per_second=3.,
                  peak_memory_bytes=int(14.5 * GIB))
    journal.event("exit", run="a", gpu=3, through_epoch=2, returncode=1)
    journal.event("resume_capacity", gpu=3, kind=CUB, decision="memory_hold", next_limit=3)
    save_history(tmp_path, "a", 1)
    save_history(tmp_path, "b", EPOCHS)
    save_reproduction(tmp_path, "b")
    save_history(tmp_path, "c", EPOCHS)  # Final epoch trained, reproduction still missing.
    write_json(tmp_path / "runs" / "c" / "run_record.json", {"peak_memory_bytes": GIB})
    workers = Workers(tmp_path)
    counts = run_queue(tmp_path, rows_for("abcd"), workers, clock, resume=True)
    assert counts == {"runs": 4, "completed": 4, "failed": 0}
    starts = {e["run"]: e for e in events(tmp_path, "start") if "footprint_bytes" in e}
    assert sorted(starts) == ["a", "c", "d"]
    assert (starts["a"]["start_epoch"], starts["a"]["retry"]) == (2, 1)
    assert starts["c"]["start_epoch"] == EPOCHS and starts["d"]["start_epoch"] == 1
    # The allocated peak in run_record.json is ignored; the reserved epoch peak sets the estimate.
    assert {e["footprint_bytes"] for e in starts.values()} == {int(15.5 * GIB)}


def test_resume_counts_earlier_failures_toward_the_retry_budget(tmp_path, clock):
    journal = Journal(tmp_path)
    for rc in (1, 75, 9, 4):
        journal.event("exit", run="a", gpu=1, returncode=rc)
    save_history(tmp_path, "a", 1)
    workers = Workers(tmp_path)
    counts = run_queue(tmp_path, rows_for("ab"), workers, clock, resume=True)
    assert counts == {"runs": 2, "completed": 1, "failed": 1}
    assert workers.starts == ["b"]
    assert read(tmp_path / "failed.json")["failed"] == [
        {"run": "a", "gpu": 1, "epoch": 1, "log": "logs/a.log", "returncode": 4}]


@pytest.mark.parametrize("tail", [b'{"act', b'{"action": "interrupted"}'])
def test_resume_preserves_complete_events_after_interrupted_append(tmp_path, clock, tail):
    journal = Journal(tmp_path)
    journal.event("exit", run="a", gpu=0, returncode=1)
    with (tmp_path / "events.jsonl").open("ab") as stream:
        stream.write(tail)
    journal.event("supervisor_restart", attempt=1, returncode=1)
    queue = make(tmp_path, rows_for("ab"), clock)
    queue.restore()
    assert queue.runs["a"].failures == 1
    assert len(events(tmp_path, "interrupted")) == int(tail.endswith(b"}"))
    assert len(events(tmp_path, "supervisor_restart")) == 1


# main ----------------------------------------------------------------------------------------------

def fake_main(monkeypatch, rows, devices, launch):
    @contextmanager
    def locks(*args):
        yield devices

    monkeypatch.setattr(scheduler, "card_locks", locks)
    monkeypatch.setattr(scheduler, "load_jobs", lambda manifest: rows)
    monkeypatch.setattr(scheduler, "prepare_inputs", lambda *args: None)
    monkeypatch.setattr(scheduler, "sample_gpus", card())
    monkeypatch.setattr(scheduler.os, "killpg", lambda *args: pytest.fail("killed a worker"))

    def start(cmd, uuid, log, *, lock_fds):
        if cmd[0].endswith("bnfix_smoke"):
            write_json(log.parent.parent / "smoke.json", {"passed": True})
            return Process()
        return launch(cmd, uuid, log)

    monkeypatch.setattr(scheduler, "launch", start)


def test_all_failed_stops_after_two_retries_and_resume_preserves_budget(tmp_path, clock, monkeypatch):
    calls = []

    def fail(cmd, uuid, log):
        calls.append(cmd)
        return Process(9)

    fake_main(monkeypatch, rows_for("a"), {0: "GPU-A"}, fail)
    args = ["manifest", str(tmp_path), "locks"]
    with pytest.raises(RuntimeError, match="all runs failed"):
        scheduler.main(args)
    assert len(calls) == 3
    assert calls[0][4:] == ["4", "8", "0"]
    assert "all runs failed" in read(tmp_path / "STOP.json")["reason"]
    assert not (tmp_path / "complete.json").exists()
    (tmp_path / "failed.json").unlink()  # Interruption between the exit event and publishing failed.json.
    monkeypatch.setattr(scheduler, "verify_inputs", lambda *args: None)
    with pytest.raises(RuntimeError, match="all runs failed"):
        scheduler.main([*args, "--resume", "--eval-workers", "6"])
    assert len(calls) == 3 and read(tmp_path / "failed.json")["failed"][0]["returncode"] == 9
    configured = events(tmp_path, "scheduler")
    assert [(e["eval_workers"], e["max_per_card"], e["resume"]) for e in configured] == [(8, 2, False), (6, 2, True)]


# Supervisor ----------------------------------------------------------------------------------------

@pytest.mark.parametrize(("finish_at", "expected_calls"), [(None, 6), (2, 2), (1, 1), (0, 0)])
def test_supervisor_waits_sixty_seconds_restarts_five_times_and_stops_on_complete(
        tmp_path, monkeypatch, finish_at, expected_calls):
    calls, delays = [], []
    complete = tmp_path / "complete.json"
    if finish_at == 0:
        write_json(complete, {"completed": 1})

    def start(cmd):
        calls.append(cmd)
        assert sum(delays) == (len(calls) - 1) * 60
        if finish_at == len(calls):
            write_json(complete, {"completed": 1})
        return Process(0)  # A zero return code without a completion marker also needs a restart.

    monkeypatch.setattr(supervisor, "sleep", delays.append)
    monkeypatch.setattr(supervisor.subprocess, "Popen", start)
    rc = supervisor.main(["manifest", str(tmp_path), "locks", "--workers", "3", "--eval-workers", "6"])
    assert rc == (1 if finish_at is None else 0) and len(calls) == expected_calls
    base = [supervisor.sys.executable, "-m", "analysis.ravd_replay.bnfix_schedule", "manifest", str(tmp_path),
            "locks", "--workers", "3", "--eval-workers", "6", "--max-per-card", "2"]
    assert calls == [base + (["--resume"] if i else []) for i in range(expected_calls)]
    restarts = events(tmp_path, "supervisor_restart")
    assert [e["attempt"] for e in restarts] == list(range(1, expected_calls))
    assert all(e["returncode"] == 0 for e in restarts)


@pytest.mark.parametrize("when", ["spawn", "running", "backoff", "complete_during_backoff"])
def test_supervisor_forwards_sigterm_only_to_active_child_and_cancels_restart(tmp_path, monkeypatch, when):
    write_json(tmp_path / "STOP.json", {"reason": "interruption"})
    launches, terms = [], []

    class Child:
        waits = 0

        def terminate(self):
            terms.append(self)

        def wait(self, timeout):
            self.waits += 1
            if when == "running" and self.waits == 1:
                signal.raise_signal(signal.SIGTERM)
                raise subprocess.TimeoutExpired("child", timeout)
            return 1

    children = []

    def start(cmd):
        launches.append(cmd)
        assert cmd[-1] == "--resume"
        if when == "spawn":
            signal.raise_signal(signal.SIGTERM)
        child = Child()
        children.append(child)
        return child

    def pause(seconds):
        if when == "complete_during_backoff":
            (tmp_path / "complete.json").touch()
        else:
            assert when == "backoff"
            signal.raise_signal(signal.SIGTERM)

    before = signal.getsignal(signal.SIGTERM)
    monkeypatch.setattr(supervisor.subprocess, "Popen", start)
    monkeypatch.setattr(supervisor, "sleep", pause)
    rc = supervisor.main(["manifest", str(tmp_path), "locks"])
    assert rc == (0 if when == "complete_during_backoff" else 128 + signal.SIGTERM)
    assert len(launches) == 1 and len(terms) == int(when in ("spawn", "running"))
    assert children[0].waits == (2 if when == "running" else 1)
    assert not events(tmp_path, "supervisor_restart")
    assert signal.getsignal(signal.SIGTERM) == before
