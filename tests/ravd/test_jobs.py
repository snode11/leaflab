from __future__ import annotations

from collections import Counter, defaultdict
from datetime import datetime, timedelta
import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

import numpy as np
import pytest

from experiments.ravd import jobs, train


def put_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")


def make_queue(root, names, *, methods=None, **settings):
    configs = root / "card" / "configs"
    configs.mkdir(parents=True)
    entries = []
    for index, name in enumerate(names):
        path = configs / f"{index}.json"
        config = {
            "run_name": name, "method": (methods or {}).get(name, "A"), "method_params": {},
            "dataset": "synthetic", "student_backbone": "mobilenet_v3_small", "trainable_stages": None,
            "seed": 17 + index, "coef_a": 0.7, "coef_b": 0.2, "epochs": 2, "batch_size": 2,
            "drop_last": False, "lr_head": 0.002, "lr_encoder": 0.0003, "weight_decay": 0.01,
            "selection_metric": "accuracy", "manifest_path": "manifest.json", "image_root": "images",
            "teacher_global_cache": "global.npz", "teacher_view_cache": "views.npz",
            "formal_head_path": "head.npz", "weight_table_path": None, "pretrained_state_path": "init.pt",
            "output_dir": str(root / "out"),
        }
        put_json(path, config)
        entries.append({"config": str(path.relative_to(configs.parent))})
    path = configs.parent / "q.json"
    put_json(path, {"schema": "ravd_job_queue_v1", "queue_name": "card", "gpus": [0],
                    "per_gpu": 1, "num_workers": 4, "gpu_hour_budget": 40.0, "jobs": entries, **settings})
    return path


_FAKE_TRAIN = '''
from __future__ import annotations
import hashlib
import json
import os
from pathlib import Path
import shutil
import signal
import sys
import time

root = Path(__file__).parent
cfg = json.loads(Path(sys.argv[1]).read_bytes())
name = cfg["run_name"]
out = Path(cfg["output_dir"])
run = out / name
run.mkdir(parents=True, exist_ok=True)
attempt = 1 + len(list(out.glob(name + ".crash*"))) + len(list(out.glob(name + ".interrupted*")))

def write(path, obj):
    path.write_text(json.dumps(obj), encoding="utf-8")

def wait_for(predicate):
    deadline = time.monotonic() + 15
    while not predicate():
        if time.monotonic() > deadline:
            raise RuntimeError("fake job timed out: " + name)
        time.sleep(0.01)

def status_of(other):
    state = json.loads((out / "_queue" / "card" / "jobs.json").read_bytes())
    return next(j["status"] for j in state["jobs"] if j["run_name"] == other)

if name == "ignores_term" and attempt == 1:
    signal.signal(signal.SIGTERM, signal.SIG_IGN)
write(run / "config.json", cfg)
write(run / "start.json", {"time": time.monotonic_ns(), "gpu": int(sys.argv[2]),
                           "workers": int(sys.argv[3]), "cwd": os.getcwd(), "pid": os.getpid(),
                           "cublas": os.environ["CUBLAS_WORKSPACE_CONFIG"],
                           "hashseed": os.environ["PYTHONHASHSEED"], "attempt": attempt})
for i in range(230):
    print(f"stdout {i}", flush=True)
print("stderr marker", file=sys.stderr, flush=True)

if name.startswith("pair"):
    partner = "pair" + str(int(name[4:]) ^ 1)
    wait_for(lambda: (out / partner / "start.json").exists())
    time.sleep(0.05)
if name == "survives_nan":
    wait_for(lambda: status_of("unstarted") == "paused_nan")
if name == "uses_budget":
    wait_for(lambda: status_of("waiting") == "budget_stopped")
if name in ("sleeper", "sleep_then_crash", "ignores_term") and attempt == 1:
    time.sleep(40)
if name == "fail" or (name == "retry" and attempt == 1) or (name == "sleep_then_crash" and attempt == 2):
    sys.exit(23)
if name == "missing_record":
    sys.exit(0)
if name == "bad_json":
    (run / "run_record.json").write_bytes(b"{")
    sys.exit(0)

status = "nan" if name.startswith("nan") else "completed"
if name == "other_record":
    status = "unrecognized"
selected = None if status == "nan" else 1
metrics = {"accuracy": 1.0, "macro_recall": 1.0, "nll": 0.0}
history = [{"epoch": 1, "steps": 1, "loss_components": {"total": 0.25, "H": 0.25},
            "val_metrics": metrics if selected else None}]
if selected:
    history.append({"epoch": 2, "steps": 1, "loss_components": {"total": 0.5, "H": 0.5},
                    "val_metrics": {"accuracy": 0.0, "macro_recall": 0.0, "nll": 1.0}})
    shutil.copyfile(root / "synthetic.npz", run / "val_predictions_selected.npz")
digest = hashlib.sha256(json.dumps({k:v for k,v in cfg.items() if k != "output_dir"},
                                   sort_keys=True, separators=(",", ":")).encode()).hexdigest()
write(run / "history.json", history)
write(run / "run_record.json", {"status": status, "selected_epoch": selected, "config_sha256": digest,
                                "fixture_provenance": {"worker_args": sys.argv[2:]}})
write(run / "end.json", time.monotonic_ns())
sys.exit(9 if name in ("nonzero_with_record", "nan_nonzero") else 0)
'''


def fake_command(root):
    script = root / "fake_train.py"
    script.write_text(_FAKE_TRAIN, encoding="utf-8")
    scores = np.array([[1.0, 0.0]])
    np.savez(root / "synthetic.npz", image_ids=["val-fixture"], labels=[0], s_over=scores,
             pooled=scores, fused_probs=scores)
    return lambda config, gpu, workers: [sys.executable, str(script), str(config), str(gpu), str(workers)]


def read_state(root):
    return json.loads((root / "out" / "_queue" / "card" / "jobs.json").read_bytes())


def _union_seconds(state):
    events = defaultdict(list)
    for job in state["jobs"]:
        for attempt in job["attempts"]:
            start, end = (datetime.fromisoformat(attempt[k]) for k in ("start_utc", "end_utc"))
            assert start.utcoffset() == end.utcoffset() == timedelta(0)
            assert start <= end
            events[attempt["gpu"]].extend(((start, 1), (end, -1)))
    total = timedelta()
    for card in events.values():
        count = 0
        for instant, change in sorted(card):
            if count == 0:
                start = instant
            count += change
            if count == 0:
                total += instant - start
        assert count == 0
    return total.total_seconds()


def assert_gpu_hours(state):
    # Each recorded UTC boundary is rounded to the nearest microsecond.
    attempts = sum(len(job["attempts"]) for job in state["jobs"])
    assert abs(state["gpu_hours"] * 3600 - _union_seconds(state)) <= attempts * 1e-6


def test_load_check_status_are_read_only(tmp_path, monkeypatch, capsys):
    q = make_queue(tmp_path, ["one", "two"], methods={"two": "B"})
    data = json.loads(q.read_bytes())
    data["jobs"][1]["config"] = str(q.parent / data["jobs"][1]["config"])
    put_json(q, data)
    monkeypatch.chdir(tmp_path)
    for i in range(2):
        config = q.parent / "configs" / f"{i}.json"
        cfg = json.loads(config.read_bytes())
        cfg["output_dir"] = os.path.relpath(tmp_path / "out", jobs.REPO_ROOT)
        put_json(config, cfg)
    queue = jobs.load_queue(q)
    assert queue.output_dir == tmp_path / "out"
    assert queue.queue_sha256 == hashlib.sha256(q.read_bytes()).hexdigest()
    for i, row in enumerate(queue.jobs):
        path = q.parent / "configs" / f"{i}.json"
        assert row["config_path"] == str(path)
        assert row["config_sha256"] == train.config_sha256(train.validate_config(path))
    assert jobs.main(["check", "--queue", str(q)]) == 0
    assert json.loads(capsys.readouterr().out) == {"jobs": 2, "methods": {"A": 1, "B": 1}}
    assert jobs.main(["status", "--queue", str(q)]) == 0
    status = json.loads(capsys.readouterr().out)
    assert status["statuses"]["pending"] == 2 and status["gpu_hours"] == 0
    assert not queue.output_dir.exists()
    path = q.parent / "configs" / "0.json"
    assert jobs._train_command(path, 7, 3) == [
        sys.executable, "-m", "experiments.ravd.train", "--config", str(path),
        "--device", "cuda:7", "--num-workers", "3"]


def test_queue_requires_exact_fields_and_types(tmp_path):
    q = make_queue(tmp_path, ["one"])
    good = json.loads(q.read_bytes())
    for key in good:
        put_json(q, {k: v for k, v in good.items() if k != key})
        with pytest.raises(ValueError, match=key):
            jobs.load_queue(q)
    for changes in [
        {"extra": 1}, {"schema": "other"}, {"queue_name": "../bad"}, {"queue_name": 2},
        {"gpus": 0}, {"gpus": []}, {"gpus": [2, 2]}, {"gpus": [True]}, {"gpus": [-1]},
        {"per_gpu": 0}, {"per_gpu": 2.0}, {"num_workers": False}, {"num_workers": -1},
        {"gpu_hour_budget": "1"}, {"gpu_hour_budget": False}, {"gpu_hour_budget": -1},
        {"gpu_hour_budget": float("nan")}, {"gpu_hour_budget": float("inf")},
        {"jobs": {}}, {"jobs": []}, {"jobs": [{}]}, {"jobs": [{"config": None}]},
        {"jobs": [{"config": "x", "extra": 1}]},
    ]:
        put_json(q, {**good, **changes})
        with pytest.raises(ValueError):
            jobs.load_queue(q)
    assert not (tmp_path / "out").exists()


def test_job_identity_training_schema_and_existing_claim(tmp_path):
    q = make_queue(tmp_path, ["one", "two"])
    path = q.parent / "configs" / "1.json"
    cfg = json.loads(path.read_bytes())
    for changes, error in [({"run_name": "one"}, "run_name"), ({"output_dir": "different"}, "output_dir"),
                           ({"method": "unknown"}, "method")]:
        put_json(path, {**cfg, **changes})
        with pytest.raises(ValueError, match=error):
            jobs.load_queue(q)
    put_json(path, cfg)
    saved = tmp_path / "out" / "two" / "config.json"
    saved.parent.mkdir(parents=True)
    put_json(saved, {**cfg, "output_dir": "/different/mount"})
    jobs.load_queue(q)
    put_json(saved, {**cfg, "seed": 74})
    original = saved.read_bytes()
    with pytest.raises(ValueError, match="config_sha256"):
        jobs.load_queue(q)
    assert original == saved.read_bytes()
    assert not (tmp_path / "out" / "_queue").exists()


def test_crash_archive_retry_failure_and_process_contract(tmp_path, monkeypatch):
    q = make_queue(tmp_path, ["retry", "fail", "one"], gpus=[7], num_workers=3)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("CUBLAS_WORKSPACE_CONFIG", ":16:8")
    monkeypatch.setenv("PYTHONHASHSEED", "123")
    command = fake_command(tmp_path)
    state = jobs.run_queue(q, command=command, poll_seconds=0.01)
    assert state == read_state(tmp_path)
    assert state["queue_sha256"] == hashlib.sha256(q.read_bytes()).hexdigest()
    assert [(j["status"], len(j["attempts"])) for j in state["jobs"]] == [
        ("completed", 2), ("failed", 2), ("completed", 1)]
    for job in state["jobs"]:
        run = tmp_path / "out" / job["run_name"]
        event = json.loads((run / "start.json").read_bytes())
        assert (event["gpu"], event["workers"], Path(event["cwd"])) == (7, 3, jobs.REPO_ROOT)
        assert (event["cublas"], event["hashseed"]) == (":4096:8", "0")
        for i, attempt in enumerate(job["attempts"], 1):
            log = Path(attempt["log_path"])
            assert log.name == f"{run.name}.attempt{i}.log"
            assert log.read_bytes().endswith(b"stdout 229\nstderr marker\n")
        first = job["attempts"][0]
        if run.name in ("retry", "fail"):
            archive = run.with_name(run.name + ".crash1")
            assert first["renamed_dir"] == str(archive) and first["exit_code"] == 23
            assert json.loads((archive / "start.json").read_bytes())["attempt"] == 1
            assert event["attempt"] == 2
        assert job["attempts"][-1]["exit_code"] == (23 if run.name == "fail" else 0)
        assert job["attempts"][-1]["renamed_dir"] is None
    assert jobs.run_queue(q, command=command) == state
    assert_gpu_hours(state)


def test_missing_corrupt_unrecognized_and_nonzero_records_crash(tmp_path):
    q = make_queue(tmp_path, ["missing_record", "bad_json", "other_record", "nonzero_with_record"])
    state = jobs.run_queue(q, command=fake_command(tmp_path), poll_seconds=0.01)
    for job in state["jobs"]:
        assert job["status"] == "failed" and len(job["attempts"]) == 2
        assert [a["exit_code"] for a in job["attempts"]] == (
            [9, 9] if job["run_name"] == "nonzero_with_record" else [0, 0])


def test_invalid_command_cannot_leave_a_phantom_attempt(tmp_path):
    q = make_queue(tmp_path, ["ok"])
    with pytest.raises(ValueError, match="argument list"):
        jobs.run_queue(q, command=lambda path, gpu, workers: [])
    job, = read_state(tmp_path)["jobs"]
    assert job["status"] == "pending" and not job["attempts"]
    state = jobs.run_queue(q, command=fake_command(tmp_path), poll_seconds=0.01)
    assert state["jobs"][0]["status"] == "completed" and len(state["jobs"][0]["attempts"]) == 1


def test_two_nan_pause_only_waiting_jobs_of_the_same_method(tmp_path):
    q = make_queue(tmp_path, ["survives_nan", "nan1", "nan2", "unstarted", "other"],
                   methods={"other": "B"}, per_gpu=2)
    command = fake_command(tmp_path)
    state = jobs.run_queue(q, command=command, poll_seconds=0.01)
    assert [(j["status"], len(j["attempts"])) for j in state["jobs"]] == [
        ("completed", 1), ("nan", 1), ("nan", 1), ("paused_nan", 0), ("completed", 1)]
    assert not (tmp_path / "out" / "unstarted").exists()
    assert jobs.run_queue(q, command=command) == state


def test_explicit_nan_record_suppresses_retry_after_nonzero_exit(tmp_path):
    q = make_queue(tmp_path, ["nan_nonzero", "nan", "unstarted"])
    state = jobs.run_queue(q, command=fake_command(tmp_path), poll_seconds=0.01)
    first, second, waiting = state["jobs"]
    assert first["status"] == second["status"] == "nan"
    attempt, = first["attempts"]
    assert attempt["exit_code"] == 9 and attempt["renamed_dir"] is None
    assert waiting["status"] == "paused_nan" and waiting["attempts"] == []


@pytest.mark.parametrize(("gpus", "per_gpu"), [([4, 1], 1), ([4], 2)])
def test_concurrency_gpu_choice_and_interval_union(tmp_path, gpus, per_gpu):
    names = [f"pair{i}" for i in range(4)]
    q = make_queue(tmp_path, names, gpus=gpus, per_gpu=per_gpu)
    state = jobs.run_queue(q, command=fake_command(tmp_path), poll_seconds=0.02)
    events, dispatched = [], []
    for name, job in zip(names, state["jobs"], strict=True):
        assert job["status"] == "completed" and len(job["attempts"]) == 1
        attempt, = job["attempts"]
        run = tmp_path / "out" / name
        start = json.loads((run / "start.json").read_bytes())
        end = json.loads((run / "end.json").read_bytes())
        assert start["gpu"] == attempt["gpu"]
        events.extend([(start["time"], 1, start["gpu"]), (end, -1, start["gpu"])])
        dispatched.extend([(attempt["start_utc"], 1, name, attempt["gpu"]),
                           (attempt["end_utc"], -1, name, attempt["gpu"])])
    occupied = Counter()
    peak = 0
    for instant, change, gpu in sorted(events):
        occupied[gpu] += change
        peak = max(peak, occupied.total())
        assert 0 <= occupied[gpu] <= per_gpu and occupied.total() <= 2
    assert peak == 2 and occupied.total() == 0
    order = []
    for instant, change, name, gpu in sorted(dispatched):
        if change == 1:
            order.append(name)
            assert gpu == min(gpus, key=lambda g: (occupied[g], g))
        occupied[gpu] += change
    assert order == names
    assert_gpu_hours(state)
    if len(gpus) == 1:
        seconds = sum((datetime.fromisoformat(j["attempts"][0]["end_utc"])
                       - datetime.fromisoformat(j["attempts"][0]["start_utc"])).total_seconds()
                      for j in state["jobs"])
        assert state["gpu_hours"] * 3600 < seconds


def test_budget_stops_new_launches_and_persists_across_restart(tmp_path):
    q = make_queue(tmp_path, ["uses_budget", "waiting"], gpu_hour_budget=0.08 / 3600)
    command = fake_command(tmp_path)
    state = jobs.run_queue(q, command=command, poll_seconds=0.01)
    done, waiting = state["jobs"]
    assert done["status"] == "completed" and waiting["status"] == "budget_stopped"
    assert state["gpu_hours"] >= state["gpu_hour_budget"] and waiting["attempts"] == []
    assert jobs.run_queue(q, command=command) == state
    data = json.loads(q.read_bytes())
    put_json(q, {**data, "gpu_hour_budget": 40})
    resumed = jobs.run_queue(q, command=command)
    assert resumed["jobs"][0] == done and resumed["jobs"][1]["status"] == "completed"
    assert resumed["gpu_hours"] > state["gpu_hours"]
    assert resumed["queue_sha256"] == hashlib.sha256(q.read_bytes()).hexdigest()
    assert_gpu_hours(resumed)
    put_json(q, {**data, "gpus": [1]})
    with pytest.raises(ValueError, match="settings"):
        jobs.run_queue(q, command=command)
    assert read_state(tmp_path) == resumed


@pytest.mark.parametrize(("name", "stop", "exit_signal"), [
    ("sleeper", signal.SIGTERM, signal.SIGTERM),
    ("sleep_then_crash", signal.SIGTERM, signal.SIGTERM),
    ("ignores_term", signal.SIGINT, signal.SIGKILL),
])
def test_exclusive_runner_signal_cleanup_and_resume(tmp_path, name, stop, exit_signal):
    q = make_queue(tmp_path, ["done", name, "pending"])
    command = fake_command(tmp_path)
    driver = """
from experiments.ravd import jobs
import sys
jobs._TERM_TIMEOUT = 0.25 if sys.argv[3] == "ignores_term" else 60
jobs._train_command = lambda path, gpu, n: [sys.executable, sys.argv[2], str(path), str(gpu), str(n)]
raise SystemExit(jobs.main(["run", "--queue", sys.argv[1]]))
"""
    proc = subprocess.Popen([sys.executable, "-c", driver, str(q), str(tmp_path / "fake_train.py"), name],
                            cwd=jobs.REPO_ROOT, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    try:
        deadline = time.monotonic() + 20
        while True:
            if ((tmp_path / "out" / name / "start.json").exists()
                    and read_state(tmp_path)["jobs"][1]["status"] == "running"):
                break
            assert proc.poll() is None, proc.stderr.read()
            assert time.monotonic() < deadline
            time.sleep(0.01)
        done, running, pending = read_state(tmp_path)["jobs"]
        assert (done["status"], running["status"], pending["status"]) == ("completed", "running", "pending")
        with pytest.raises(RuntimeError, match="runner.lock"):
            jobs.run_queue(q, command=command)
        proc.send_signal(stop)
        stdout, stderr = proc.communicate(timeout=10)
        assert proc.returncode == 128 + stop, stderr
        assert json.loads(stdout)["statuses"]["interrupted"] == 1
    finally:
        if proc.poll() is None:
            proc.terminate()
            proc.wait(timeout=10)
    state = read_state(tmp_path)
    assert state["stop_signal"] == stop
    complete, interrupted, pending = state["jobs"]
    first, = interrupted["attempts"]
    assert first["exit_code"] == -exit_signal and interrupted["status"] == "interrupted"
    assert first["renamed_dir"] is None
    assert pending["attempts"] == [] and pending["status"] == "pending"
    assert_gpu_hours(state)
    resumed = jobs.run_queue(q, command=command, poll_seconds=0.01)
    assert resumed["jobs"][0] == complete == done
    assert [j["status"] for j in resumed["jobs"]] == ["completed"] * 3
    attempts = resumed["jobs"][1]["attempts"]
    archive = tmp_path / "out" / (name + ".interrupted1")
    assert attempts[0] == {**first, "renamed_dir": str(archive)}
    assert (archive / "start.json").is_file()
    expected = ["interrupted", "crashed", "completed"] if name == "sleep_then_crash" else [
        "interrupted", "completed"]
    assert [a["status"] for a in attempts] == expected
    assert_gpu_hours(resumed)
