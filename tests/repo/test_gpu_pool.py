"""Unit and end-to-end tests for tools/gpu_pool.py (4x L40 unified LPT GPU pool)."""
from __future__ import annotations

import fcntl
import json
from pathlib import Path
import subprocess
import sys

import pytest

from tools import gpu_pool


def _make_config(
    tmp_path: Path,
    run_name: str,
    *,
    dataset: str = "cub",
    method: str = "A",
    method_params: dict | None = None,
    epochs: int = 20,
    trainable_stages: int | None = 12,
    recipe: str | None = None,
    student_backbone: str = "mobilenet_v3_large",
    input_resolution: int | None = 352,
    output_dir: Path | None = None,
) -> Path:
    cfg = {
        "run_name": run_name,
        "dataset": dataset,
        "student_backbone": student_backbone,
        "trainable_stages": trainable_stages,
        "seed": 101,
        "method": method,
        "method_params": method_params if method_params is not None else {"kd_weight": 0.25},
        "coef_a": 0.0,
        "coef_b": 0.0,
        "epochs": epochs,
        "batch_size": 12,
        "drop_last": False,
        "lr_head": 1e-3,
        "lr_encoder": 1e-4,
        "weight_decay": 1e-4,
        "selection_metric": "macro_recall",
        "manifest_path": "m.json",
        "teacher_global_cache": "g.npz",
        "teacher_view_cache": "v.npz",
        "formal_head_path": "h.npz",
        "weight_table_path": None,
        "pretrained_state_path": "p.pt",
        "image_root": "imgs",
        "output_dir": str(output_dir if output_dir is not None else tmp_path / "runs"),
    }
    if input_resolution is not None:
        cfg["input_resolution"] = input_resolution
    if recipe is not None:
        cfg["recipe"] = recipe
    path = tmp_path / "configs" / f"{run_name}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(cfg), encoding="utf-8")
    return path


def _make_queue(tmp_path: Path, name: str, config_paths: list[Path], *, per_gpu: int = 2) -> Path:
    qdir = tmp_path / "configs"
    qdir.mkdir(parents=True, exist_ok=True)
    qpath = qdir / f"{name}.queue.json"
    qpath.write_text(
        json.dumps({
            "schema": "ravd_job_queue_v1",
            "queue_name": name,
            "gpus": [0, 1, 2, 3],
            "per_gpu": per_gpu,
            "num_workers": 4,
            "gpu_hour_budget": 100.0,
            "jobs": [{"config": p.name} for p in config_paths],
        }),
        encoding="utf-8",
    )
    return qpath


class FakeProbe:
    """Deterministic in-memory GpuProbe for testing placement, VRAM reservations, and external apps."""

    def __init__(self, snapshots: dict[int, gpu_pool.GpuSnapshot]):
        self.snapshots = dict(snapshots)

    def query(self, gpu_indices: tuple[int, ...]) -> dict[int, gpu_pool.GpuSnapshot]:
        return {g: self.snapshots[g] for g in gpu_indices if g in self.snapshots}


def _snap(idx: int, free_mib: int = 44000, util: int = 0, apps: tuple[gpu_pool.ComputeApp, ...] = ()) -> gpu_pool.GpuSnapshot:
    return gpu_pool.GpuSnapshot(
        index=idx,
        uuid=f"GPU-00000000-0000-0000-0000-00000000000{idx}",
        memory_total_mib=46068,
        memory_free_mib=free_mib,
        utilization_pct=util,
        apps=apps,
    )


def _stub_command(behavior_map: dict[str, str], *, peak_mib: int = 4000):
    """Build a fast Python subprocess command that simulates completed / oom / crash / nan runs."""
    def builder(config_path: Path, gpu: int, num_workers: int, gpu_uuid: str):
        cfg = json.loads(config_path.read_text(encoding="utf-8"))
        name = cfg["run_name"]
        mode = behavior_map.get(name, "ok")
        script = (
            "import json, sys\n"
            "from pathlib import Path\n"
            "cfg = json.loads(Path(sys.argv[1]).read_text(encoding='utf-8'))\n"
            "mode = sys.argv[2]\n"
            "peak_mib = int(sys.argv[3])\n"
            "run_dir = Path(cfg['output_dir']) / cfg['run_name']\n"
            "run_dir.mkdir(parents=True, exist_ok=True)\n"
            "marker = Path(cfg['output_dir']) / (cfg['run_name'] + '.calls')\n"
            "calls = int(marker.read_text()) + 1 if marker.exists() else 1\n"
            "marker.write_text(str(calls))\n"
            "if mode == 'oom_once' and calls == 1:\n"
            "    print('RuntimeError: CUDA out of memory. Tried to allocate 256.00 MiB')\n"
            "    raise SystemExit(1)\n"
            "if mode == 'oom_always':\n"
            "    print('torch.OutOfMemoryError: CUDA out of memory')\n"
            "    raise SystemExit(1)\n"
            "if mode == 'crash_once' and calls == 1:\n"
            "    print('ValueError: transient error')\n"
            "    raise SystemExit(1)\n"
            "if mode == 'crash_always':\n"
            "    print('ValueError: permanent error')\n"
            "    raise SystemExit(1)\n"
            "if mode == 'nan':\n"
            "    (run_dir / 'run_record.json').write_text(json.dumps({'status': 'nan'}))\n"
            "    raise SystemExit(1)\n"
            "from experiments.ravd.train import config_sha256\n"
            "(run_dir / 'run_record.json').write_text(json.dumps({\n"
            "    'status': 'completed',\n"
            "    'config_sha256': config_sha256(cfg),\n"
            "    'peak_memory_bytes': peak_mib * 1024 * 1024,\n"
            "}))\n"
        )
        return [sys.executable, "-B", "-c", script, str(config_path), mode, str(peak_mib)], {
            "TEST_GPU": str(gpu),
            "TEST_UUID": gpu_uuid,
            "TEST_WORKERS": str(num_workers),
        }
    return builder


def test_lpt_ordering_merges_multi_queue_version_c_style(tmp_path):
    q_r3_single = _make_queue(tmp_path, "diag_R3_single", [
        _make_config(tmp_path, "r3_ru_cub", dataset="cub", method="region_uniform", epochs=20),
        _make_config(tmp_path, "r3_ru_air", dataset="aircraft", method="region_uniform", epochs=20),
    ], per_gpu=3)
    q_r3_replay = _make_queue(tmp_path, "diag_R3_replay", [
        _make_config(tmp_path, "r3_grid_cub", dataset="cub", method="crop_replay",
                     method_params={"kd_weight": 0.25, "scale_multiplier": 0.25, "replay_source": "deploy_grid"},
                     epochs=20),
        _make_config(tmp_path, "r3_176_cub", dataset="cub", method="crop_replay",
                     method_params={"kd_weight": 0.25, "scale_multiplier": 0.25,
                                    "replay_source": "deploy_grid", "deploy_crop_size": 176},
                     epochs=20),
    ], per_gpu=2)
    q_r4_replay = _make_queue(tmp_path, "diag_R4_replay", [
        _make_config(tmp_path, "r4_cr_cub", dataset="cub", method="crop_replay",
                     epochs=60, trainable_stages=0, recipe="modern_ft"),
        _make_config(tmp_path, "r4_cr_air", dataset="aircraft", method="crop_replay",
                     epochs=60, trainable_stages=0, recipe="modern_ft"),
    ], per_gpu=2)
    q_r4_rrc = _make_queue(tmp_path, "diag_R4_rrc", [
        _make_config(tmp_path, "r4_rrc_cub", dataset="cub", method="A",
                     method_params={"kd_weight": 0.25, "online_rrc": {"teacher_resolution": 448}},
                     epochs=60, trainable_stages=0, recipe="modern_ft"),
    ], per_gpu=1)

    jobs = gpu_pool.load_pool_jobs(
        [q_r3_single, q_r3_replay, q_r4_replay, q_r4_rrc], [], [],
        validate_configs=False, order="lpt",
    )
    names = [j["run_name"] for j in jobs]
    assert names == [
        "r4_cr_cub",
        "r4_cr_air",
        "r4_rrc_cub",
        "r3_grid_cub",
        "r3_176_cub",
        "r3_ru_cub",
        "r3_ru_air",
    ]
    by_name = {j["run_name"]: j for j in jobs}
    assert by_name["r4_cr_cub"]["tier"] == "heavy" and by_name["r4_cr_cub"]["load_weight"] == 1.0
    assert by_name["r4_rrc_cub"]["tier"] == "heavy" and by_name["r4_rrc_cub"]["kind"] == "online_rrc"
    assert by_name["r3_176_cub"]["tier"] == "light" and by_name["r3_176_cub"]["load_weight"] == 0.5
    assert by_name["r3_ru_air"]["tier"] == "light"

    fifo = gpu_pool.load_pool_jobs(
        [q_r3_single, q_r4_replay], [], [], validate_configs=False, order="fifo",
    )
    assert [j["run_name"] for j in fifo] == ["r3_ru_cub", "r3_ru_air", "r4_cr_cub", "r4_cr_air"]
    # Pool digest must be independent of --queue ordering.
    fifo_reversed = gpu_pool.load_pool_jobs(
        [q_r4_replay, q_r3_single], [], [], validate_configs=False, order="fifo",
    )
    assert gpu_pool._pool_digest(fifo) == gpu_pool._pool_digest(fifo_reversed)


def test_duplicate_run_name_rejected(tmp_path):
    c1 = _make_config(tmp_path, "dup_run")
    q1 = _make_queue(tmp_path, "q1", [c1])
    q2 = _make_queue(tmp_path, "q2", [c1])
    with pytest.raises(ValueError, match="duplicate run_name"):
        gpu_pool.load_pool_jobs([q1, q2], [], [], validate_configs=False)


def test_choose_num_workers_scales_with_concurrency():
    assert gpu_pool.choose_num_workers(1, cpu_worker_budget=96, min_workers=2, max_workers=4) == 4
    assert gpu_pool.choose_num_workers(24, cpu_worker_budget=96, min_workers=2, max_workers=4) == 4
    assert gpu_pool.choose_num_workers(30, cpu_worker_budget=96, min_workers=2, max_workers=4) == 3
    assert gpu_pool.choose_num_workers(36, cpu_worker_budget=96, min_workers=2, max_workers=4) == 2
    assert gpu_pool.choose_num_workers(8, cpu_worker_budget=96, min_workers=0, max_workers=0) == 0


def test_select_launch_clean_heavy_and_shared_light_carpool():
    policy = gpu_pool.PoolPolicy(gpus=(0, 1), max_load_unshared=4.0, max_load_shared=4.5)
    heavy = {"run_name": "h1", "tier": "heavy", "load_weight": 1.0, "default_peak_mib": 6000, "workload_class": "h"}
    light = {"run_name": "l1", "tier": "light", "load_weight": 0.5, "default_peak_mib": 3200, "workload_class": "l"}

    states = [
        gpu_pool.GpuAvailability(0, "u0", 40000, 0.0, 0, 0, 0, 0, False, True),
        gpu_pool.GpuAvailability(1, "u1", 20000, 0.0, 0, 1, 22000, 80, False, True),
    ]
    choice = gpu_pool.select_launch([heavy, light], states, policy, lambda j: j["default_peak_mib"])
    assert choice is not None
    assert choice[0].gpu == 0 and choice[1]["run_name"] == "h1" and choice[3] == "clean_lpt"

    states_shared = [
        gpu_pool.GpuAvailability(0, "u0", 33000, 1.0, 1, 0, 0, 20, True, True),
        gpu_pool.GpuAvailability(1, "u1", 20000, 0.0, 0, 1, 22000, 80, False, True),
    ]
    choice2 = gpu_pool.select_launch([heavy, light], states_shared, policy, lambda j: j["default_peak_mib"])
    assert choice2 is not None
    assert choice2[0].gpu == 1 and choice2[1]["run_name"] == "l1" and choice2[3] == "shared_light_carpool"

    choice3 = gpu_pool.select_launch([heavy], states_shared, policy, lambda j: j["default_peak_mib"])
    assert choice3 is not None
    assert choice3[0].gpu == 1 and choice3[1]["run_name"] == "h1" and choice3[3] == "shared_fallback"

    states_frac = [gpu_pool.GpuAvailability(0, "u0", 20000, 3.5, 4, 0, 0, 85, False, True)]
    choice4 = gpu_pool.select_launch([heavy, light], states_frac, policy, lambda j: j["default_peak_mib"])
    assert choice4 is not None
    assert choice4[1]["run_name"] == "l1"

    states_tight = [gpu_pool.GpuAvailability(0, "u0", 8500, 0.0, 0, 0, 0, 0, False, True)]
    assert gpu_pool.select_launch([heavy], states_tight, policy, lambda j: j["default_peak_mib"]) is None


def test_full_lifetime_vram_reservation_stagger_and_pid_warning(tmp_path):
    now = [100.0]
    cfg1 = _make_config(tmp_path, "h1", method="crop_replay", epochs=60, trainable_stages=0, recipe="modern_ft")
    cfg2 = _make_config(tmp_path, "h2", method="crop_replay", epochs=60, trainable_stages=0, recipe="modern_ft")
    jobs = gpu_pool.load_pool_jobs([], [cfg1, cfg2], [], validate_configs=False)

    # Single GPU with 12,000 MiB free. Reserved per job = ceil(6200 * 1.15) = 7130 MiB.
    # Launching 1 job leaves effective_free = 12000 - 7130 = 4870 MiB (< 7130 + 2048), blocking h2.
    probe = FakeProbe({0: _snap(0, free_mib=12000)})
    policy = gpu_pool.PoolPolicy(
        gpus=(0,), stagger_seconds=10.0, min_free_mib=2048, pid_visibility_warn_seconds=30.0,
        validate_configs=False, poll_seconds=0.05,
    )
    runner = gpu_pool.PoolRunner(jobs, tmp_path / "state", policy, probe=probe, clock=lambda: now[0])

    class DummyProc:
        pid = 99999

    runner.active["h1"] = gpu_pool._ActiveProcess(
        job=runner.state["jobs"][0],
        proc=DummyProc(),  # type: ignore[arg-type]
        gpu=0,
        gpu_uuid="u0",
        reserved_mib=7130,
        launch_external_mem_mib=0,
        launched_mono=100.0,
        log_path=tmp_path / "h1.log",
    )
    runner.last_launch_mono[0] = 100.0

    # At t=105: cooling down (stagger) AND virtual reservation active.
    now[0] = 105.0
    st = runner._collect_gpu_states()
    assert st[0].cooling_down is True
    assert st[0].effective_free_mib == 12000 - 7130

    # At t=500 (well past 30s!): stagger elapsed, PID still unseen -> reservation MUST remain active AND warn once!
    now[0] = 500.0
    st_late = runner._collect_gpu_states()
    assert st_late[0].cooling_down is False
    assert st_late[0].effective_free_mib == 4870
    assert gpu_pool.select_launch([runner.state["jobs"][1]], st_late, policy, runner.estimate_peak_mib) is None

    # Repeat poll at t=510 -> warning must NOT duplicate.
    now[0] = 510.0
    runner._collect_gpu_states()
    events = [json.loads(line) for line in (tmp_path / "state/events.jsonl").read_text().splitlines()]
    warns = [e for e in events if e["event"] == "pid_not_visible_in_smi"]
    assert len(warns) == 1 and warns[0]["pid"] == 99999

    # Once nvidia-smi reports PID 99999 using 6400 MiB, learned peak updates to 6400 and target_reserve = ceil(6400*1.15)=7360.
    probe.snapshots[0] = _snap(0, free_mib=12000, apps=(gpu_pool.ComputeApp(99999, 6400),))
    st2 = runner._collect_gpu_states()
    assert runner.state["learned_peak_mib"][runner.state["jobs"][0]["workload_class"]] == 6400
    assert st2[0].effective_free_mib == 12000 - (7360 - 6400)


def test_runner_oom_retry_single_factor_bump_crash_and_nan_pause_deterministic(tmp_path):
    """Single-GPU sequential execution eliminates race conditions on 2-NaN pausing."""
    c_ok = _make_config(tmp_path, "job_ok", method="crop_replay")
    c_oom = _make_config(tmp_path, "job_oom_once", method="crop_replay")
    c_crash = _make_config(tmp_path, "job_crash_always", method="region_uniform")
    c_nan1 = _make_config(tmp_path, "job_nan1", method="region_sdd")
    c_nan2 = _make_config(tmp_path, "job_nan2", method="region_sdd")
    c_nan3 = _make_config(tmp_path, "job_nan3", method="region_sdd")

    jobs = gpu_pool.load_pool_jobs(
        [], [c_ok, c_oom, c_crash, c_nan1, c_nan2, c_nan3], [],
        validate_configs=False, order="fifo",
    )
    probe = FakeProbe({0: _snap(0)})
    policy = gpu_pool.PoolPolicy(
        gpus=(0,),
        order="fifo",
        max_jobs_per_gpu=1,
        stagger_seconds=0.0,
        oom_cooldown_seconds=0.0,
        oom_retries=2,
        crash_retries=1,
        poll_seconds=0.02,
        validate_configs=False,
        max_workers=2,
        min_workers=2,
    )
    behaviors = {
        "job_ok": "ok",
        "job_oom_once": "oom_once",
        "job_crash_always": "crash_always",
        "job_nan1": "nan",
        "job_nan2": "nan",
        "job_nan3": "ok",
    }
    runner = gpu_pool.PoolRunner(
        jobs, tmp_path / "pool", policy, probe=probe,
        command_builder=_stub_command(behaviors, peak_mib=4000),
    )
    state = runner.run()
    by_name = {j["run_name"]: j for j in state["jobs"]}

    assert by_name["job_ok"]["status"] == "completed"
    assert by_name["job_oom_once"]["status"] == "completed"
    assert len(by_name["job_oom_once"]["attempts"]) == 2
    assert by_name["job_oom_once"]["attempts"][0]["failure_kind"] == "cuda_oom"
    assert isinstance(by_name["job_oom_once"]["attempts"][0]["pid"], int)
    # Exact single-factor OOM bump: ceil(4800 * 1.25) = 6000 (not 4800 * 1.15 * 1.25 = 6900).
    wc = by_name["job_oom_once"]["workload_class"]
    assert state["learned_peak_mib"][wc] == 6000
    assert by_name["job_crash_always"]["status"] == "failed"
    assert len(by_name["job_crash_always"]["attempts"]) == 2
    assert by_name["job_nan1"]["status"] == "nan"
    assert by_name["job_nan2"]["status"] == "nan"
    assert by_name["job_nan3"]["status"] == "paused_nan"
    assert by_name["job_nan3"]["attempts"] == []


def test_oom_skips_peak_bump_when_external_memory_grew(tmp_path):
    c_oom = _make_config(tmp_path, "ext_oom_job", method="crop_replay")
    jobs = gpu_pool.load_pool_jobs([], [c_oom], [], validate_configs=False)

    class GrowingExternalProbe:
        def __init__(self):
            self.calls = 0

        def query(self, gpu_indices):
            self.calls += 1
            # First call (before launch): external app uses 1000 MiB.
            # Later calls (on OOM finish): external app spiked to 12000 MiB (+11000 MiB growth).
            ext_mem = 1000 if self.calls == 1 else 12000
            return {0: _snap(0, free_mib=30000, apps=(gpu_pool.ComputeApp(77777, ext_mem),))}

    policy = gpu_pool.PoolPolicy(
        gpus=(0,), stagger_seconds=0.0, oom_cooldown_seconds=0.0,
        external_oom_growth_mib=512, oom_retries=1, validate_configs=False, poll_seconds=0.02,
    )
    runner = gpu_pool.PoolRunner(
        jobs, tmp_path / "pool", policy, probe=GrowingExternalProbe(),
        command_builder=_stub_command({"ext_oom_job": "oom_once"}, peak_mib=4000),
    )
    state = runner.run()
    wc = state["jobs"][0]["workload_class"]
    assert state["jobs"][0]["status"] == "completed"
    # Peak estimate must remain at default 4800 because external VRAM spike caused the OOM.
    assert state["learned_peak_mib"][wc] == 4800
    events = [json.loads(l) for l in (tmp_path / "pool/events.jsonl").read_text().splitlines()]
    oom_ev = [e for e in events if e["event"] == "oom_detected"][0]
    assert oom_ev["attributed"] == "external_memory_growth"
    assert oom_ev["bumped_peak_mib"] is None


def test_resume_reconciles_dead_running_jobs_and_orphan_logs(tmp_path):
    out_dir = tmp_path / "runs"
    c1 = _make_config(tmp_path, "killed_job", method="A", output_dir=out_dir)
    c2 = _make_config(tmp_path, "finished_before_kill", method="A", output_dir=out_dir)
    q1 = _make_queue(tmp_path, "q1", [c1])
    q2 = _make_queue(tmp_path, "q2", [c2])
    jobs = gpu_pool.load_pool_jobs([q1, q2], [], [], validate_configs=False, order="fifo")

    # Simulate finished_before_kill actually finishing on disk before scheduler SIGKILL.
    cfg2 = json.loads(c2.read_text(encoding="utf-8"))
    run_dir2 = out_dir / "finished_before_kill"
    run_dir2.mkdir(parents=True)
    (run_dir2 / "run_record.json").write_text(json.dumps({
        "status": "completed",
        "config_sha256": gpu_pool._config_sha256(cfg2),
    }))
    # Simulate an orphan log left behind from a crash before save().
    state_dir = tmp_path / "pool"
    (state_dir / "logs").mkdir(parents=True)
    (state_dir / "logs" / "killed_job.attempt1.log").write_text("orphan\n")
    (state_dir / "logs" / "killed_job.attempt2.log").write_text("orphan2\n")

    # Persist stale state with both jobs stuck in "running" with dead PIDs.
    jobs[0]["status"] = "running"
    jobs[0]["attempts"] = [{"gpu": 0, "pid": 999999, "status": "running", "renamed_dir": None}]
    jobs[1]["status"] = "running"
    jobs[1]["attempts"] = [{"gpu": 1, "pid": 999998, "status": "running", "renamed_dir": None}]
    (state_dir / "pool_state.json").write_text(json.dumps({
        "schema": gpu_pool.POOL_SCHEMA,
        "pool_sha256": gpu_pool._pool_digest(jobs),
        "gpus": [0],
        "order": "fifo",
        "gpu_hours": 0.5,
        "stop_signal": None,
        "learned_peak_mib": {jobs[0]["workload_class"]: 3200},
        "jobs": jobs,
    }))

    # Reload passing queues in REVERSED order: digest still matches, dead running jobs reconcile,
    # and orphan logs attempt1/attempt2 are skipped cleanly without FileExistsError!
    jobs_reordered = gpu_pool.load_pool_jobs([q2, q1], [], [], validate_configs=False, order="fifo")
    policy = gpu_pool.PoolPolicy(gpus=(0,), stagger_seconds=0.0, validate_configs=False, poll_seconds=0.02)

    # First verify a live PID is still refused safely.
    with pytest.raises(RuntimeError, match="still has live pid"):
        gpu_pool.PoolRunner(jobs_reordered, state_dir, policy, probe=FakeProbe({0: _snap(0)}),
                            pid_alive_fn=lambda pid: pid == 999999)

    # With dead PIDs, resume succeeds cleanly.
    runner = gpu_pool.PoolRunner(
        jobs_reordered, state_dir, policy, probe=FakeProbe({0: _snap(0)}),
        command_builder=_stub_command({"killed_job": "ok"}),
        pid_alive_fn=lambda pid: False,
    )
    state = runner.run()
    by_name = {j["run_name"]: j for j in state["jobs"]}
    assert by_name["finished_before_kill"]["status"] == "completed"
    assert by_name["finished_before_kill"]["attempts"][0]["reconciled"] is True
    assert by_name["killed_job"]["status"] == "completed"
    assert by_name["killed_job"]["attempts"][0]["status"] == "interrupted"
    assert by_name["killed_job"]["attempts"][1]["log_path"].endswith("killed_job.attempt3.log")


def test_gpu_lock_manager_skips_externally_locked_gpu(tmp_path):
    lock_dir = tmp_path / "locks"
    lock_dir.mkdir()
    c1 = _make_config(tmp_path, "locked_test_job", method="A")
    jobs = gpu_pool.load_pool_jobs([], [c1], [], validate_configs=False)

    ext = (lock_dir / "gpu0.lock").open("a+b")
    fcntl.flock(ext.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    try:
        probe = FakeProbe({0: _snap(0), 1: _snap(1)})
        policy = gpu_pool.PoolPolicy(
            gpus=(0, 1), stagger_seconds=0.0, poll_seconds=0.02, validate_configs=False,
        )
        runner = gpu_pool.PoolRunner(
            jobs, tmp_path / "pool", policy, probe=probe,
            command_builder=_stub_command({"locked_test_job": "ok"}),
            gpu_lock_dir=lock_dir,
        )
        state = runner.run()
        assert state["jobs"][0]["status"] == "completed"
        assert state["jobs"][0]["attempts"][0]["gpu"] == 1
        events = [json.loads(l) for l in (tmp_path / "pool/events.jsonl").read_text().splitlines()]
        assert any(e["event"] == "lock_unavailable" and e["gpu"] == 0 for e in events)
        assert any(e["event"] == "lock_acquired" and e["gpu"] == 1 for e in events)
        assert any(e["event"] == "lock_released" and e["gpu"] == 1 for e in events)
    finally:
        fcntl.flock(ext.fileno(), fcntl.LOCK_UN)
        ext.close()


def test_resume_skips_already_completed_jobs(tmp_path):
    out_dir = tmp_path / "runs"
    c1 = _make_config(tmp_path, "already_done", output_dir=out_dir)
    cfg = json.loads(c1.read_text(encoding="utf-8"))
    run_dir = out_dir / "already_done"
    run_dir.mkdir(parents=True)
    (run_dir / "run_record.json").write_text(json.dumps({
        "status": "completed",
        "config_sha256": gpu_pool._config_sha256(cfg),
    }))
    jobs = gpu_pool.load_pool_jobs([], [c1], [], validate_configs=False)
    policy = gpu_pool.PoolPolicy(gpus=(0,), validate_configs=False, poll_seconds=0.02, resume_completed=True)
    runner = gpu_pool.PoolRunner(jobs, tmp_path / "pool", policy, probe=FakeProbe({0: _snap(0)}))
    state = runner.run()
    assert state["jobs"][0]["status"] == "completed"
    assert state["jobs"][0]["attempts"] == []


def test_nvidia_smi_probe_parses_csv_and_skips_faulty_gpu(monkeypatch):
    gpu_csv = (
        "0, GPU-xid, [N/A], [N/A], [N/A]\n"
        "1, GPU-aaa, 46068, 42000, 12\n"
        "2, GPU-bbb, 46068, 20000, [N/A]\n"
    )
    apps_csv = (
        "GPU-xid, 11111, [N/A]\n"
        "GPU-bbb, 12345, 24000\n"
        "GPU-aaa, 54321, [N/A]\n"
        "GPU-aaa, badpid, 1000\n"
    )

    def fake_check_output(cmd, text, timeout):
        if any("query-gpu" in c for c in cmd):
            return gpu_csv
        return apps_csv

    monkeypatch.setattr(subprocess, "check_output", fake_check_output)
    probe = gpu_pool.NvidiaSmiProbe()
    snaps = probe.query((0, 1, 2))
    assert 0 not in snaps  # Faulty Xid GPU skipped without stalling healthy GPUs.
    assert snaps[1].memory_free_mib == 42000 and snaps[1].utilization_pct == 12
    assert snaps[1].apps == (gpu_pool.ComputeApp(54321, 0),)
    assert snaps[2].memory_free_mib == 20000 and snaps[2].utilization_pct == 0
    assert snaps[2].apps == (gpu_pool.ComputeApp(12345, 24000),)


def test_cli_plan_and_status(tmp_path, capsys):
    c1 = _make_config(tmp_path, "short_job", method="A", epochs=20)
    c2 = _make_config(tmp_path, "long_job", method="crop_replay", epochs=60, trainable_stages=0, recipe="modern_ft")
    q = _make_queue(tmp_path, "mixed", [c1, c2])

    assert gpu_pool.main(["plan", "--queue", str(q), "--no-validate-configs"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["total_jobs"] == 2
    assert [row["run_name"] for row in out["plan"]] == ["long_job", "short_job"]

    state_dir = tmp_path / "state"
    state_dir.mkdir()
    (state_dir / "pool_state.json").write_text(json.dumps({
        "schema": gpu_pool.POOL_SCHEMA,
        "gpu_hours": 1.25,
        "stop_signal": None,
        "learned_peak_mib": {"replay_full:cub:mobilenet_v3_large": 6200},
        "jobs": [{"run_name": "long_job", "status": "completed"}],
    }))
    assert gpu_pool.main(["status", "--state-dir", str(state_dir)]) == 0
    st = json.loads(capsys.readouterr().out)
    assert st["statuses"]["completed"] == 1
    assert st["gpu_hours"] == 1.25


def test_default_train_command_pins_uuid_and_determinism(tmp_path):
    cfg_path = tmp_path / "cfg.json"
    argv, env = gpu_pool.default_train_command(cfg_path, 2, 3, "GPU-1234-abcd")
    assert argv[-6:] == ["--config", str(cfg_path), "--device", "cuda:0", "--num-workers", "3"]
    assert env["CUDA_VISIBLE_DEVICES"] == "GPU-1234-abcd"
    assert env["CUBLAS_WORKSPACE_CONFIG"] == ":4096:8"
    assert env["PYTHONHASHSEED"] == "0"


def test_oom_retries_exhausted_marks_failed(tmp_path):
    c_oom = _make_config(tmp_path, "always_oom", method="crop_replay")
    jobs = gpu_pool.load_pool_jobs([], [c_oom], [], validate_configs=False)
    policy = gpu_pool.PoolPolicy(
        gpus=(0,), stagger_seconds=0.0, oom_cooldown_seconds=0.0,
        oom_retries=1, min_free_mib=0, validate_configs=False, poll_seconds=0.02,
    )
    runner = gpu_pool.PoolRunner(
        jobs, tmp_path / "pool", policy, probe=FakeProbe({0: _snap(0, free_mib=44000)}),
        command_builder=_stub_command({"always_oom": "oom_always"}),
    )
    state = runner.run()
    assert state["jobs"][0]["status"] == "failed"
    assert len(state["jobs"][0]["attempts"]) == 2
    assert all(a["failure_kind"] == "cuda_oom" for a in state["jobs"][0]["attempts"])


def test_swint_backbone_defaults_and_memory_override(tmp_path):
    c_single = _make_config(
        tmp_path, "swint_single", method="A", epochs=60, trainable_stages=0,
        recipe="modern_ft", student_backbone="swin_t", input_resolution=224,
    )
    c_replay = _make_config(
        tmp_path, "swint_replay", method="crop_replay", epochs=60, trainable_stages=0,
        recipe="modern_ft", student_backbone="swin_t", input_resolution=224,
    )
    p_single = gpu_pool.classify_job(json.loads(c_single.read_text()))
    p_replay = gpu_pool.classify_job(json.loads(c_replay.read_text()))
    assert (p_single.kind, p_single.load_weight, p_single.default_peak_mib) == ("single_full", 1.0, 8000)
    assert (p_replay.kind, p_replay.load_weight, p_replay.default_peak_mib) == ("replay_full", 2.0, 22000)
    p_override = gpu_pool.classify_job(
        json.loads(c_replay.read_text()),
        memory_overrides={"replay_full:cub:swin_t": 18500},
    )
    assert p_override.default_peak_mib == 18500
