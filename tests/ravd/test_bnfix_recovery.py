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
KIND = ("cub", "crop_replay", "val_recal")


def rows_for(names):
    dataset, arm, group = KIND
    return [{"run_name": n, "config": f"{n}.json", "dataset": dataset, "arm": arm, "group": group} for n in names]


def events(work, action):
    path = work / "events.jsonl"
    rows = map(json.loads, path.read_text().splitlines()) if path.exists() else []
    return [row for row in rows if row["action"] == action]


class Process:
    def __init__(self, rc=0, ticks=0):
        self.pid = id(self)
        self.rc, self.ticks, self.returncode = rc, ticks, None

    def poll(self):
        if self.ticks:
            self.ticks -= 1
        else:
            self.returncode = self.rc
        return self.returncode

    def wait(self, **kwargs):
        self.returncode = self.rc
        return self.rc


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
    assert scheduler.main(["worker", "cfg", "work", "4", "0", "3"]) == 75


@pytest.mark.parametrize("error", ["CUBLAS_STATUS_NOT_INITIALIZED during GEMM", "cublasCreate: invalid value"])
def test_worker_other_cublas_errors_propagate(monkeypatch, error):
    def fail(*args, **kwargs):
        raise RuntimeError(error)

    monkeypatch.setattr(scheduler, "worker", fail)
    assert not scheduler._is_cuda_oom(RuntimeError(error))
    with pytest.raises(RuntimeError, match=error):
        scheduler.main(["worker", "cfg", "work", "4", "0", "3"])


def fake_main(monkeypatch, rows, devices, launch):
    @contextmanager
    def locks(*args):
        yield devices

    monkeypatch.setattr(scheduler, "card_locks", locks)
    monkeypatch.setattr(scheduler, "load_jobs", lambda manifest: rows)
    monkeypatch.setattr(scheduler, "prepare_inputs", lambda *args: None)
    monkeypatch.setattr(scheduler, "sleep", lambda _: None)
    monkeypatch.setattr(scheduler.os, "killpg", lambda *args: pytest.fail("killed a worker"))

    def start(cmd, uuid, log, *, lock_fds):
        if cmd[0].endswith("bnfix_smoke"):
            write_json(log.parent.parent / "smoke.json", {"passed": True})
            return Process()
        return launch(cmd, uuid, log)

    monkeypatch.setattr(scheduler, "launch", start)


@pytest.mark.parametrize("last_rc", [0, 7])
def test_failure_waits_for_sibling_and_retries_alone_from_checkpoint(tmp_path, monkeypatch, last_rc):
    rows = rows_for("abcd")
    original_capacity = scheduler.Capacity
    monkeypatch.setattr(scheduler, "Capacity", lambda: original_capacity(limit=2, probing=False))
    attempts, peers = [], {}
    def launch(cmd, uuid, log):
        name, work = Path(cmd[2]).stem, Path(cmd[3])
        directory = work / "runs" / name
        directory.mkdir(parents=True, exist_ok=True)
        path = directory / "history.json"
        done = len(read(path)) if path.exists() else 0
        end, rc = int(cmd[4]), 0
        if name == "a":
            if attempts:
                assert peers["b"].returncode == 0 and peers["c"].returncode is None
                assert int((directory / "last.pt").read_text()) == done
            attempts.append(done)
            rc = [1, 3, last_rc, 0][len(attempts) - 1]
            if rc:
                end = done + 1
        assert not (work / "complete.json").exists()
        write_json(path, [{"epoch": i, "samples": 12, "wall_seconds": 1} for i in range(1, end + 1)])
        (directory / "last.pt").write_text(str(end))
        proc = Process(rc, {"b": 2, "c": 7}.get(name, 0))
        peers[name] = proc
        return proc

    fake_main(monkeypatch, rows, {0: "A", 1: "B"}, launch)
    work = tmp_path / "queue"
    monkeypatch.setattr(scheduler, "MODERN_EPOCHS", 5)
    assert scheduler.main(["manifest", str(work), "locks"]) == 0
    assert attempts == ([0, 1, 2] if last_rc else [0, 1, 2, 3])
    starts = [e for e in events(work, "start") if e["run"] == "a"]
    expected = [(0, 1, 2), (1, 2, 1), (2, 3, 1)]
    if last_rc == 0:
        expected.append((2, 4, 1))  # The successful retry covered only epoch 3.
    assert [(e["retry"], e["start_epoch"], e["concurrency"]) for e in starts] == expected
    assert all(peers[n].returncode == 0 for n in "bcd")
    assert not (work / "STOP.json").exists()
    counts = read(work / "complete.json")
    assert (counts["completed"], counts["failed"]) == ((3, 1) if last_rc else (4, 0))
    if last_rc:
        assert read(work / "failed.json") == {"failed": [
            {"run": "a", "gpu": 0, "epoch": 3, "log": "logs/a.log", "returncode": 7}]}
    else:
        assert not (work / "failed.json").exists()


@pytest.mark.parametrize("state", ["fresh", "legacy_failure", "legacy_success"])
def test_one_epoch_retry_rejoins_same_group(tmp_path, monkeypatch, state):
    journal = Journal(tmp_path)
    monkeypatch.setattr(scheduler, "MODERN_EPOCHS", 8)
    monkeypatch.setattr(scheduler, "sleep", lambda _: None)

    def save_history(name, end):
        directory = tmp_path / "runs" / name
        directory.mkdir(parents=True, exist_ok=True)
        write_json(directory / "history.json", [{"epoch": i, "samples": 12, "wall_seconds": 1}
                                                for i in range(1, end + 1)])

    if state == "fresh":
        capacity = scheduler.Capacity
        monkeypatch.setattr(scheduler, "Capacity", lambda: capacity(limit=2, probing=False))
    else:
        # Older journals have neither retry counts nor probing snapshots.
        journal.event("wave", gpu=0, kind=KIND, concurrency=2, decision="hold", next_limit=2, samples_per_second=24)
        journal.event("exit", run="a", gpu=0, returncode=1)
        if state == "legacy_success":
            journal.event("exit", run="a", gpu=0, returncode=0)
        save_history("a", 3 if state == "legacy_success" else 2)
        save_history("b", 5)

    def launch(cmd, uuid, log):
        name = Path(cmd[2]).stem
        if name == "a" and not (tmp_path / "runs" / name / "history.json").exists():
            save_history(name, 2)
            return Process(1)
        save_history(name, int(cmd[4]))
        return Process()

    counts = scheduler.schedule(rows_for("ab"), tmp_path, {0: "A"}, 0, journal, resume=state != "fresh", start=launch)
    assert counts == {"runs": 2, "completed": 2, "failed": 0}
    starts = [e for e in events(tmp_path, "start") if e["run"] == "a"]
    expected = [(1, 5, 2, 0)] if state == "fresh" else []
    if state != "legacy_success":
        expected.append((3, 3, 1, 1))
    assert [(e["start_epoch"], e["through_epoch"], e["concurrency"], e["retry"]) for e in starts] == [
        *expected, (4, 8, 2, 1)]
    assert set(events(tmp_path, "wave")[-1]["runs"]) == {"a", "b"}


def test_all_failed_stops_after_two_retries_and_resume_preserves_budget(tmp_path, monkeypatch):
    calls = []
    def fail(cmd, uuid, log):
        calls.append(cmd)
        return Process(9)

    fake_main(monkeypatch, rows_for("a"), {0: "A"}, fail)
    args = ["manifest", str(tmp_path), "locks"]
    with pytest.raises(RuntimeError, match="all runs failed"):
        scheduler.main(args)
    assert len(calls) == 3
    assert "all runs failed" in read(tmp_path / "STOP.json")["reason"]
    assert not (tmp_path / "complete.json").exists()
    (tmp_path / "failed.json").unlink()  # Interruption between the exit event and publishing failed.json.
    monkeypatch.setattr(scheduler, "verify_inputs", lambda *args: None)
    with pytest.raises(RuntimeError, match="all runs failed"):
        scheduler.main([*args, "--resume"])
    assert len(calls) == 3 and read(tmp_path / "failed.json")["failed"][0]["returncode"] == 9


@pytest.mark.parametrize(("reading", "used"), [
    ("GPU-A, 45363, 3072\n", 3072), ("GPU-A, 45363, 0", 0),
    ("GPU-B, 45363, 3072", None), ("GPU-A, 45363, [N/A]", None),
    (subprocess.CalledProcessError(1, "nvidia-smi"), None), (subprocess.TimeoutExpired("nvidia-smi", 10), None),
    (FileNotFoundError(), None),
])
def test_gpu_memory_reads_card_totals_by_uuid(monkeypatch, reading, used):
    def query(command, **kwargs):
        assert command == ["nvidia-smi", "--id=GPU-A", "--query-gpu=uuid,memory.total,memory.used",
                           "--format=csv,noheader,nounits"]
        if isinstance(reading, Exception):
            raise reading
        return reading

    monkeypatch.setattr(scheduler.subprocess, "check_output", query)
    assert scheduler.gpu_memory("GPU-A") == (None if used is None else (45363 * 2**20, used * 2**20))


@pytest.mark.parametrize(("peak", "memory", "limit", "decision"), [
    (int(15.5 * GIB), (int(44.3 * GIB), 0), 2, "memory_hold"),
    # Three 10 GiB workers need three 1 GiB contexts and 2 GiB of card-wide margin.
    (10 * GIB, (44 * GIB, 9 * GIB), 3, "increase"),
    (10 * GIB, (44 * GIB, 9 * GIB + 1), 2, "memory_hold"),
    (10 * GIB, (44 * GIB, 12 * GIB), 2, "memory_hold"),
    (10 * GIB, (44 * GIB, 12 * GIB + 1), 2, "memory_hold"),
    (10 * GIB, None, 2, "memory_hold"),
    (0, (44 * GIB, 0), 2, "memory_hold"),
])
def test_capacity_requires_peak_external_usage_and_two_gib_margin(monkeypatch, peak, memory, limit, decision):
    monkeypatch.setattr(scheduler, "gpu_memory", lambda uuid: memory)
    cap = scheduler.Capacity(limit=2, best_rate=5, peak_memory_bytes=peak)
    assert cap.memory_limit("GPU-A") == limit
    assert cap.observe(2, 10, 5, False, "GPU-A") == decision
    if decision == "memory_hold":
        assert (cap.limit, cap.best_rate, cap.probing) == (2, 10, False)
        monkeypatch.setattr(scheduler, "gpu_memory", lambda uuid: pytest.fail("probed after memory_hold"))
        assert cap.observe(2, 20, 5, False, "GPU-A") == "hold"
    else:
        assert (cap.limit, cap.probing) == (3, True)


def test_observed_13_5_gib_peak_allows_two_workers(monkeypatch):
    monkeypatch.setattr(scheduler, "gpu_memory", lambda uuid: (int(44.3 * GIB), GIB // 2))
    cap = scheduler.Capacity(limit=2, peak_memory_bytes=int(13.5 * GIB))
    assert cap.memory_limit("GPU-A") == 2
    assert cap.observe(2, 10, 5, False, "GPU-A") == "memory_hold"


def test_worker_reserved_peak_reaches_epoch_exit_and_wave(tmp_path, monkeypatch):
    rows = rows_for(["job"])
    cfg = tmp_path / "configs" / "job.json"
    cfg.parent.mkdir()
    (tmp_path / "logs").mkdir()
    write_json(cfg, {"run_name": "job"})
    monkeypatch.setattr(scheduler, "MODERN_EPOCHS", 1)
    monkeypatch.setattr(scheduler, "sleep", lambda _: None)
    monkeypatch.setattr(scheduler.bn_recal, "development_images", lambda *args: None)
    monkeypatch.setattr(scheduler.torch.cuda, "is_initialized", lambda: True)
    peaks = iter([15 * GIB, 16 * GIB])
    monkeypatch.setattr(scheduler.torch.cuda, "max_memory_reserved", lambda: next(peaks))
    entry = {"epoch": 1, "samples": 12, "wall_seconds": 1, "loss_components": {"total": 1}, "val_metrics": {"nll": 1}}
    def train(cfg, *, run_root, through_epoch, epoch_callback, **kwargs):
        directory = run_root / cfg["run_name"]
        directory.mkdir(parents=True)
        write_json(directory / "history.json", [entry])
        epoch_callback(entry)
        return {"status": "completed"}

    monkeypatch.setattr(scheduler.train, "run_training", train)
    monkeypatch.setattr(scheduler, "save_reproduction", lambda *args: None)
    def start(cmd, uuid, log):
        proc = Process(scheduler.main(cmd[1:]))
        proc.pid = os.getpid()
        return proc

    scheduler.schedule(rows, tmp_path, {0: "A"}, 0, Journal(tmp_path), start=start)
    assert events(tmp_path, "epoch")[0]["peak_memory_bytes"] == 15 * GIB
    for action in ("exit", "wave"):
        assert events(tmp_path, action)[0]["peak_memory_bytes"] == 16 * GIB


@pytest.mark.parametrize("decision", ["oom_rollback", "rollback", "memory_hold", "increase"])
def test_restore_wave_capacity_and_partial_retry_budget(tmp_path, decision):
    rows = rows_for("abcde")
    journal = Journal(tmp_path)
    journal.event("wave", gpu=1, kind=KIND, concurrency=1, decision="increase", next_limit=2, samples_per_second=12)
    journal.event("wave", gpu=1, kind=KIND, concurrency=2, decision=decision, next_limit=1 if "rollback" in decision else 2,
                  samples_per_second=10, best_rate=12, probing=decision == "increase", peak_memory_bytes=13 * GIB)
    journal.event("wave", gpu=0, kind=KIND, concurrency=1, decision="increase", next_limit=2, samples_per_second=5)
    journal.event("wave", gpu=0, kind=KIND, concurrency=2, decision="rollback", next_limit=1, samples_per_second=4)
    for rc in (1, 75, 9):
        journal.event("exit", run="b", gpu=1, returncode=rc, peak_memory_bytes=16 * GIB)
    queue = scheduler.RunQueue(rows, tmp_path, journal)
    queue.restore()
    expected_limit = 1 if "rollback" in decision else 2
    assert queue.capacities[1, KIND] == scheduler.Capacity(expected_limit, 12, decision == "increase", 16 * GIB)
    assert queue.capacities[0, KIND] == scheduler.Capacity(1, 5, False)
    assert queue.runs["b"].failures == 2
    assert queue.next_wave(1) == ([queue.runs["b"]], False)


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
    rc = supervisor.main(["manifest", str(tmp_path), "locks", "--workers", "3"])
    assert rc == (1 if finish_at is None else 0) and len(calls) == expected_calls
    base = [supervisor.sys.executable, "-m", "analysis.ravd_replay.bnfix_schedule", "manifest", str(tmp_path),
            "locks", "--workers", "3"]
    assert calls == [base + (["--resume"] if i else []) for i in range(expected_calls)]
    restarts = events(tmp_path, "supervisor_restart")
    assert [e["attempt"] for e in restarts] == list(range(1, expected_calls))
    assert all(e["returncode"] == 0 for e in restarts)


@pytest.mark.parametrize("when", ["spawn", "running", "backoff", "complete_during_backoff"])
def test_supervisor_forwards_sigterm_only_to_active_child_and_cancels_restart(tmp_path, monkeypatch, when):
    write_json(tmp_path / "STOP.json", {"reason": "interruption"})
    launches, terms = [], []
    class Child:
        def terminate(self):
            terms.append(self)

        def wait(self, timeout):
            if when == "running":
                signal.raise_signal(signal.SIGTERM)
            return 1

    def start(cmd):
        launches.append(cmd)
        assert cmd[-1] == "--resume"
        if when == "spawn":
            signal.raise_signal(signal.SIGTERM)
        return Child()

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
    assert not events(tmp_path, "supervisor_restart")
    assert signal.getsignal(signal.SIGTERM) == before


def test_replay_only_uses_completed_record_without_training(tmp_path, monkeypatch):
    cfg = {"run_name": "job"}
    config = tmp_path / "job.json"
    write_json(config, cfg)
    directory = tmp_path / "runs" / "job"
    directory.mkdir(parents=True)
    write_json(directory / "run_record.json", {"status": "completed", "config_sha256": scheduler.train.config_sha256(cfg)})
    write_json(directory / "history.json", [{"epoch": i, "loss_components": {"total": 1}, "val_metrics": {"nll": 1}}
                                            for i in range(1, 61)])
    monkeypatch.setattr(scheduler.train, "run_training", lambda *a, **kw: pytest.fail("retrained completed run"))
    monkeypatch.setattr(scheduler.bn_recal, "development_images", lambda *a: None)
    calls = []
    monkeypatch.setattr(scheduler, "save_reproduction", lambda *args: calls.append(args))
    assert scheduler.main(["worker", str(config), str(tmp_path), "60", "0", "3", "--replay-only"]) == 0
    assert calls == [(directory, cfg, "cuda:0", 0)]


@pytest.mark.parametrize(("memory", "limit"), [((int(44.3 * GIB), 0), 2), (None, 3)])
def test_resume_rechecks_unfinished_four_way_probe_with_recorded_peak(tmp_path, monkeypatch, memory, limit):
    rows = rows_for("abcd")
    journal = Journal(tmp_path)
    for name in "abcd":
        directory = tmp_path / "runs" / name
        directory.mkdir(parents=True)
        write_json(directory / "run_record.json", {"peak_memory_bytes": int(15.5 * GIB)})
        journal.event("start", run=name, gpu=3)
    journal.event("wave", gpu=3, kind=KIND, concurrency=3, samples_per_second=30, decision="increase", next_limit=4)
    monkeypatch.setattr(scheduler, "gpu_memory", lambda uuid: memory)
    queue = scheduler.RunQueue(rows, tmp_path, journal)
    queue.restore()
    assert queue.capacities[3, KIND].limit == 4
    queue.launch_wave(3, "L40", 0, lambda *args: Process())
    starts = events(tmp_path, "start")[len(rows):]
    assert [e["concurrency"] for e in starts] == [limit] * limit
    assert queue.capacities[3, KIND] == scheduler.Capacity(limit, 30, False, int(15.5 * GIB))
    decision, = events(tmp_path, "resume_capacity")
    assert (decision["decision"], decision["next_limit"]) == ("memory_hold", limit)
    restored = scheduler.RunQueue(rows, tmp_path, journal)
    restored.restore()
    assert restored.capacities[3, KIND] == queue.capacities[3, KIND]


def test_oom_requeues_final_checkpoint_for_replay_after_rollback(tmp_path, monkeypatch):
    rows = rows_for("abc")
    original = scheduler.Capacity
    monkeypatch.setattr(scheduler, "Capacity", lambda: original(limit=2, probing=False))
    monkeypatch.setattr(scheduler, "MODERN_EPOCHS", 2)
    monkeypatch.setattr(scheduler, "sleep", lambda _: None)
    def launch(cmd, uuid, log):
        name = Path(cmd[2]).stem
        directory = tmp_path / "runs" / name
        if directory.exists():
            assert name == "a" and cmd[-1] == "--replay-only"
            return Process()
        directory.mkdir(parents=True)
        write_json(directory / "history.json", [{"epoch": i, "samples": 5, "wall_seconds": 1} for i in (1, 2)])
        return Process(75 if name == "a" else 0)

    counts = scheduler.schedule(rows, tmp_path, {0: "A"}, 0, Journal(tmp_path), start=launch)
    assert counts == {"runs": 3, "completed": 3, "failed": 0}
    waves = events(tmp_path, "wave")
    assert [(w["decision"], w["next_limit"], w["probing"]) for w in waves] == [
        ("oom_rollback", 1, False), ("hold", 1, False), ("hold", 1, False)]
    replay, = [s for s in events(tmp_path, "start") if s["replay_only"]]
    assert (replay["run"], replay["retry"], replay["through_epoch"]) == ("a", 0, 2)


def test_worker_recovers_history_published_after_last_checkpoint(tmp_path, monkeypatch):
    name = "job"
    cfg = tmp_path / "job.json"
    write_json(cfg, {"run_name": name})
    directory = tmp_path / "runs" / name
    directory.mkdir(parents=True)
    entry = {"epoch": 1, "samples": 12, "wall_seconds": 1, "loss_components": {"total": 1}, "val_metrics": {"nll": 1}}
    torch.save({"epoch": 1, "history": [entry]}, directory / "last.pt")
    monkeypatch.setattr(scheduler.bn_recal, "development_images", lambda *a: None)
    monkeypatch.setattr(scheduler.train, "run_training", lambda *a, **kw: {"status": "in_progress"})
    assert scheduler.main(["worker", str(cfg), str(tmp_path), "1", "0", "0"]) == 0
    assert read(directory / "history.json") == [entry]


@pytest.mark.parametrize("tail", [b'{"act', b'{"action": "interrupted"}'])
def test_resume_preserves_complete_events_after_interrupted_append(tmp_path, tail):
    journal = Journal(tmp_path)
    journal.event("wave", gpu=0, kind=KIND, concurrency=1, decision="memory_hold",
                  next_limit=1, samples_per_second=25)
    with (tmp_path / "events.jsonl").open("ab") as stream:
        stream.write(tail)
    journal.event("supervisor_restart", attempt=1, returncode=1)
    queue = scheduler.RunQueue(rows_for("ab"), tmp_path, journal)
    queue.restore()
    assert queue.capacities[0, KIND] == scheduler.Capacity(1, 25, False)
    assert len(events(tmp_path, "interrupted")) == int(tail.endswith(b"}"))
    assert len(events(tmp_path, "supervisor_restart")) == 1
