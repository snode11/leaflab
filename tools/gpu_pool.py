"""Unified multi-GPU pool scheduler for RAVD training queues.

Schedules jobs from one or more ``ravd_job_queue_v1`` queues (or explicit config
lists) through a single shared pool tuned for multi-GPU hosts (default: 4x
NVIDIA L40):

1. Single-pool LPT ordering: merges all input queues into one pool and orders
   longest/heaviest jobs first so shorter/lighter jobs backfill tail waves.
2. Dynamic per-GPU load limits & shared-GPU-aware placement: inspects live GPU
   telemetry via ``nvidia-smi``, routes heavy jobs to clean GPUs first, and
   carpools light jobs onto shared GPUs without touching external processes.
3. Full-lifetime virtual VRAM reservation & staggered launches: reserves
   ``ceil(estimate_peak_mib * reserve_factor)`` MiB minus currently observed
   process VRAM for the entire lifetime of every running job, staggers launches
   per GPU, learns real peak VRAM from telemetry, and handles OOM retries with
   cooldown and peak backoff (skipping peak inflation when external VRAM grew).
4. Adaptive DataLoader ``num_workers``: scales per-job workers against a global
   CPU worker budget so high concurrency does not oversubscribe host threads.

Policy notes:
- ``gpu_hour_budget`` is a soft admission cap: once reached, waiting jobs are
  marked ``budget_stopped`` and no new jobs start, while running jobs finish.
- Two ``nan`` outcomes for the same method mark remaining waiting jobs of that
  method ``paused_nan``; already-running jobs finish so their logs are kept.

Lives outside ``experiments/ravd/`` and ``analysis/ravd_v4/`` so frozen code
snapshots (``freeze.py`` / ``freeze_v4.py``) remain untouched.
"""
from __future__ import annotations

import argparse
from collections import Counter
from contextlib import contextmanager
import csv
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import fcntl
import hashlib
import io
import json
import math
import os
from pathlib import Path
from queue import Empty, SimpleQueue
import re
import signal
import subprocess
import sys
import threading
import time
from typing import Callable, Protocol

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from experiments.ravd import train  # noqa: E402
from experiments.ravd.evaluate import write_json  # noqa: E402


POOL_SCHEMA = "ravd_gpu_pool_state_v1"
STATUSES = (
    "pending",
    "running",
    "completed",
    "nan",
    "failed",
    "paused_nan",
    "budget_stopped",
    "interrupted",
)
_WAITING = frozenset(("pending", "interrupted", "budget_stopped"))
_TERM_TIMEOUT = 60.0

_REPLAY_METHODS = frozenset((
    "crop_replay",
    "crop_replay_vfixed",
    "ferkd_replay",
    "replay_region_rank",
    "replay_edge_rank",
    "replay_region_ret",
))

_DATASET_COST_FACTOR = {
    "cub": 1.00,
    "cars": 1.43,
    "aircraft": 0.74,
    "flowers": 0.25,
}

# (tier, load_weight, cost_multiplier, default_peak_mib) calibrated on 46 GiB NVIDIA L40.
_WORKLOAD_DEFAULTS = {
    "online_rrc": ("heavy", 1.0, 3.60, 6500),
    "replay_full": ("heavy", 1.0, 5.80, 6200),
    "replay_std": ("heavy", 1.0, 4.00, 4800),
    "replay_176": ("light", 0.5, 1.50, 3400),
    "multiview": ("heavy", 1.0, 2.50, 4200),
    "single_full": ("light", 0.5, 1.25, 3800),
    "single_std": ("light", 0.5, 1.00, 3200),
}

# Conservative (load_weight, default_peak_mib) overrides for heavier backbones on 46 GiB L40
# so the first wave avoids OOM before runtime telemetry or --memory-override refines peak VRAM.
_BACKBONE_WORKLOAD_DEFAULTS = {
    ("replay_full", "swin_t"): (2.0, 22000),
    ("single_full", "swin_t"): (1.0, 8000),
}

_OOM_PATTERN = re.compile(
    r"cuda\s+out\s+of\s+memory|outofmemoryerror|cublas_status_alloc_failed|"
    r"cudnn_status_alloc_failed|cuda\s+error:\s*out\s+of\s+memory",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class JobProfile:
    kind: str
    workload_class: str
    tier: str
    load_weight: float
    cost_score: float
    default_peak_mib: int


@dataclass(frozen=True)
class ComputeApp:
    pid: int
    used_memory_mib: int


@dataclass(frozen=True)
class GpuSnapshot:
    index: int
    uuid: str
    memory_total_mib: int
    memory_free_mib: int
    utilization_pct: int
    apps: tuple[ComputeApp, ...] = ()


@dataclass(frozen=True)
class PoolPolicy:
    gpus: tuple[int, ...] = (0, 1, 2, 3)
    order: str = "lpt"
    max_load_unshared: float = 4.0
    max_load_shared: float = 4.5
    max_jobs_per_gpu: int = 6
    prefer_light_on_shared: bool = True
    reserve_factor: float = 1.15
    min_free_mib: int = 2048
    stagger_seconds: float = 12.0
    oom_cooldown_seconds: float = 30.0
    oom_bump_factor: float = 1.25
    external_oom_growth_mib: int = 512
    oom_retries: int = 2
    crash_retries: int = 1
    external_min_mib: int = 100
    pid_visibility_warn_seconds: float = 30.0
    cpu_worker_budget: int = 96
    min_workers: int = 2
    max_workers: int = 4
    gpu_hour_budget: float = math.inf
    poll_seconds: float = 2.0
    validate_configs: bool = True
    resume_completed: bool = True

    def validate(self) -> None:
        if not self.gpus or any(type(g) is not int or g < 0 for g in self.gpus) or len(set(self.gpus)) != len(self.gpus):
            raise ValueError("gpus must be a nonempty sequence of distinct nonnegative integers")
        if self.order not in ("lpt", "fifo"):
            raise ValueError("order must be 'lpt' or 'fifo'")
        for name in ("max_load_unshared", "max_load_shared", "reserve_factor", "oom_bump_factor"):
            val = getattr(self, name)
            if not math.isfinite(val) or val <= 0:
                raise ValueError(f"{name} must be finite and > 0")
        if self.reserve_factor < 1.0 or self.oom_bump_factor < 1.0:
            raise ValueError("reserve_factor and oom_bump_factor must be >= 1.0")
        if self.max_jobs_per_gpu < 1:
            raise ValueError("max_jobs_per_gpu must be >= 1")
        for name in (
            "min_free_mib",
            "external_oom_growth_mib",
            "oom_retries",
            "crash_retries",
            "external_min_mib",
            "min_workers",
            "max_workers",
        ):
            if getattr(self, name) < 0:
                raise ValueError(f"{name} must be >= 0")
        if self.max_workers > 0 and self.min_workers > self.max_workers:
            raise ValueError("min_workers cannot exceed max_workers")
        if self.cpu_worker_budget < 0:
            raise ValueError("cpu_worker_budget must be >= 0")
        for name in ("stagger_seconds", "oom_cooldown_seconds", "pid_visibility_warn_seconds", "poll_seconds"):
            val = getattr(self, name)
            if not math.isfinite(val) or val < 0:
                raise ValueError(f"{name} must be finite and >= 0")
        if not (self.gpu_hour_budget == math.inf or (math.isfinite(self.gpu_hour_budget) and self.gpu_hour_budget >= 0)):
            raise ValueError("gpu_hour_budget must be >= 0 or inf")


class GpuProbe(Protocol):
    def query(self, gpu_indices: tuple[int, ...]) -> dict[int, GpuSnapshot]:
        ...


def _parse_nonneg_int(raw: str) -> int:
    text = raw.strip()
    if not text or text in ("[N/A]", "N/A"):
        raise ValueError(f"missing numeric field: {raw!r}")
    val = float(text)
    if not math.isfinite(val) or val < 0:
        raise ValueError(f"invalid numeric field: {raw!r}")
    return int(val)


class NvidiaSmiProbe:
    """Read-only GPU telemetry via ``nvidia-smi``, isolating faulty/Xid GPU rows."""

    def __init__(self, *, timeout: float = 8.0):
        self.timeout = timeout

    def _run_csv(self, mode: str, fields: str) -> list[list[str]]:
        out = subprocess.check_output(
            ["nvidia-smi", f"--query-{mode}={fields}", "--format=csv,noheader,nounits"],
            text=True,
            timeout=self.timeout,
        )
        return [row for row in csv.reader(io.StringIO(out), skipinitialspace=True) if row]

    def query(self, gpu_indices: tuple[int, ...]) -> dict[int, GpuSnapshot]:
        wanted = set(gpu_indices)
        raw_gpus: dict[int, tuple[str, int, int, int]] = {}
        uuid_to_idx: dict[str, int] = {}
        for row in self._run_csv("gpu", "index,uuid,memory.total,memory.free,utilization.gpu"):
            if len(row) < 5:
                continue
            try:
                idx = _parse_nonneg_int(row[0])
                if idx not in wanted:
                    continue
                uuid = row[1].strip()
                if not uuid or uuid in ("[N/A]", "N/A"):
                    continue
                total_mib = _parse_nonneg_int(row[2])
                free_mib = _parse_nonneg_int(row[3])
            except ValueError:
                # Skip cards reporting [N/A] / corrupt metrics (e.g. Xid error) without stalling healthy cards.
                continue
            try:
                util_pct = _parse_nonneg_int(row[4])
            except ValueError:
                util_pct = 0
            raw_gpus[idx] = (uuid, total_mib, free_mib, util_pct)
            uuid_to_idx[uuid] = idx

        apps_by_idx: dict[int, list[ComputeApp]] = {idx: [] for idx in raw_gpus}
        for row in self._run_csv("compute-apps", "gpu_uuid,pid,used_memory"):
            if len(row) < 3:
                continue
            uuid = row[0].strip()
            idx = uuid_to_idx.get(uuid)
            if idx is None:
                continue
            try:
                pid = _parse_nonneg_int(row[1])
            except ValueError:
                continue
            try:
                used_mib = _parse_nonneg_int(row[2])
            except ValueError:
                used_mib = 0
            apps_by_idx[idx].append(ComputeApp(pid=pid, used_memory_mib=used_mib))

        return {
            idx: GpuSnapshot(
                index=idx,
                uuid=uuid,
                memory_total_mib=total_mib,
                memory_free_mib=free_mib,
                utilization_pct=util_pct,
                apps=tuple(apps_by_idx[idx]),
            )
            for idx, (uuid, total_mib, free_mib, util_pct) in raw_gpus.items()
        }


def classify_job(
    config: dict,
    *,
    cost_overrides: dict[str, float] | None = None,
    memory_overrides: dict[str, int] | None = None,
) -> JobProfile:
    """Classify a RAVD job config into workload kind, tier, LPT cost, and default peak VRAM."""
    method = str(config.get("method", ""))
    params = config.get("method_params") or {}
    main_method = str(params.get("main", method))
    dataset = str(config.get("dataset", "unknown"))
    backbone = str(config.get("student_backbone", "unknown"))
    epochs = max(1, int(config.get("epochs", 20)))
    full_backbone = config.get("recipe") == "modern_ft" or config.get("trainable_stages") == 0
    is_replay = (
        method in _REPLAY_METHODS
        or main_method in _REPLAY_METHODS
        or method.startswith("replay_")
        or main_method.startswith("replay_")
    )
    deploy_crop_size = params.get("deploy_crop_size")

    if "online_rrc" in params:
        kind = "online_rrc"
    elif config.get("input_resolution") is None and backbone == "mobilenet_v3_small":
        kind = "multiview"
    elif is_replay:
        if isinstance(deploy_crop_size, int) and deploy_crop_size <= 192:
            kind = "replay_176"
        elif full_backbone:
            kind = "replay_full"
        else:
            kind = "replay_std"
    elif config.get("input_resolution") is None:
        kind = "multiview"
    elif full_backbone:
        kind = "single_full"
    else:
        kind = "single_std"

    tier, load_weight, cost_mult, default_peak = _WORKLOAD_DEFAULTS[kind]
    if (kind, backbone) in _BACKBONE_WORKLOAD_DEFAULTS:
        load_weight, default_peak = _BACKBONE_WORKLOAD_DEFAULTS[(kind, backbone)]
    workload_class = f"{kind}:{dataset}:{backbone}"
    ds_factor = _DATASET_COST_FACTOR.get(dataset, 1.0)
    cost_score = round(cost_mult * ds_factor * (epochs / 20.0), 4)

    run_name = str(config.get("run_name", ""))
    if cost_overrides:
        for key in (run_name, workload_class, kind):
            if key in cost_overrides:
                cost_score = float(cost_overrides[key])
                break
    if memory_overrides:
        for key in (run_name, workload_class, kind):
            if key in memory_overrides:
                default_peak = int(memory_overrides[key])
                break

    return JobProfile(
        kind=kind,
        workload_class=workload_class,
        tier=tier,
        load_weight=load_weight,
        cost_score=cost_score,
        default_peak_mib=default_peak,
    )


def choose_num_workers(
    projected_active: int,
    *,
    cpu_worker_budget: int,
    min_workers: int,
    max_workers: int,
) -> int:
    """Adapt per-job DataLoader worker count to keep total workers within the host CPU budget."""
    if max_workers == 0:
        return 0
    active = max(1, projected_active)
    budgeted = cpu_worker_budget // active
    return max(min_workers, min(max_workers, budgeted))


def detect_oom_in_log(log_path: Path, *, tail_bytes: int = 65536) -> bool:
    """Return True if the tail of a training log contains a CUDA/cuBLAS/cuDNN OOM signature."""
    try:
        size = log_path.stat().st_size
        with log_path.open("rb") as fh:
            if size > tail_bytes:
                fh.seek(size - tail_bytes)
            text = fh.read().decode("utf-8", errors="ignore")
    except OSError:
        return False
    return bool(_OOM_PATTERN.search(text))


def _pid_is_alive(pid: int | None) -> bool:
    """Return True when ``pid`` refers to a live (non-zombie) process."""
    if not isinstance(pid, int) or pid <= 0:
        return False
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    stat_path = Path(f"/proc/{pid}/stat")
    if stat_path.exists():
        try:
            fields = stat_path.read_text(encoding="utf-8", errors="ignore").rsplit(")", 1)[1].split()
            if fields and fields[0] == "Z":
                return False
        except (OSError, IndexError):
            pass
    return True


def _open_unique_log(logs_dir: Path, run_name: str, start_attempt: int):
    """Create a fresh log file without colliding with orphan logs from prior crashes."""
    logs_dir.mkdir(parents=True, exist_ok=True)
    number = max(1, start_attempt)
    while True:
        candidate = logs_dir / f"{run_name}.attempt{number}.log"
        try:
            return candidate, candidate.open("xb")
        except FileExistsError:
            number += 1


def _config_sha256(config: dict) -> str:
    return train.config_sha256(config)


def _resolve_config_paths(
    queues: list[Path],
    configs: list[Path],
    config_indices: list[Path],
) -> list[tuple[Path, str]]:
    """Collect ``(resolved_config_path, source_label)`` from queues, config paths, and index JSONs."""
    entries: list[tuple[Path, str]] = []
    for queue_path in queues:
        qpath = queue_path.resolve()
        raw = json.loads(qpath.read_text(encoding="utf-8"))
        if not isinstance(raw, dict) or raw.get("schema") != "ravd_job_queue_v1":
            raise ValueError(f"{qpath}: expected ravd_job_queue_v1 JSON")
        qname = str(raw.get("queue_name", qpath.stem))
        jobs = raw.get("jobs")
        if not isinstance(jobs, list) or not jobs:
            raise ValueError(f"{qpath}: queue has no jobs")
        for item in jobs:
            if not isinstance(item, dict) or not isinstance(item.get("config"), str):
                raise ValueError(f"{qpath}: invalid job entry {item!r}")
            entries.append(((qpath.parent / item["config"]).resolve(), qname))

    for index_path in config_indices:
        ipath = index_path.resolve()
        raw = json.loads(ipath.read_text(encoding="utf-8"))
        paths: list[str] = []
        if isinstance(raw, list):
            paths.extend(raw)
        elif isinstance(raw, dict):
            for vals in raw.values():
                if isinstance(vals, list):
                    paths.extend(vals)
        else:
            raise ValueError(f"{ipath}: expected a JSON list or dict of lists")
        for p in paths:
            if not isinstance(p, str) or not p.strip():
                raise ValueError(f"{ipath}: invalid config path {p!r}")
            entries.append(((ipath.parent / p).resolve(), ipath.stem))

    for cfg_path in configs:
        cpath = cfg_path.resolve()
        entries.append((cpath, "direct"))

    if not entries:
        raise ValueError("at least one --queue, --config, or --config-index is required")
    return entries


def load_pool_jobs(
    queues: list[Path],
    configs: list[Path],
    config_indices: list[Path],
    *,
    repo_root: Path = REPO_ROOT,
    validate_configs: bool = True,
    order: str = "lpt",
    cost_overrides: dict[str, float] | None = None,
    memory_overrides: dict[str, int] | None = None,
) -> list[dict]:
    """Load, validate, classify, and order all jobs into a unified pool list."""
    raw_entries = _resolve_config_paths(queues, configs, config_indices)
    seen_names: set[str] = set()
    jobs: list[dict] = []
    for idx, (cfg_path, source) in enumerate(raw_entries):
        if validate_configs:
            cfg = train.validate_config(cfg_path)
        else:
            cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
            if not isinstance(cfg, dict):
                raise ValueError(f"{cfg_path}: config must be a JSON object")
        run_name = cfg.get("run_name")
        if not isinstance(run_name, str) or not run_name.strip() or Path(run_name).name != run_name:
            raise ValueError(f"{cfg_path}: invalid run_name {run_name!r}")
        if run_name in seen_names:
            raise ValueError(f"duplicate run_name across pool inputs: {run_name!r}")
        seen_names.add(run_name)

        out_dir = Path(cfg["output_dir"])
        resolved_out = str(out_dir.resolve() if out_dir.is_absolute() else (repo_root / out_dir).resolve())
        profile = classify_job(cfg, cost_overrides=cost_overrides, memory_overrides=memory_overrides)
        jobs.append({
            "run_name": run_name,
            "source_queue": source,
            "config_path": str(cfg_path),
            "config_sha256": _config_sha256(cfg),
            "output_dir": resolved_out,
            "dataset": str(cfg.get("dataset", "")),
            "method": str(cfg.get("method", "")),
            "seed": cfg.get("seed"),
            "epochs": int(cfg.get("epochs", 20)),
            "kind": profile.kind,
            "workload_class": profile.workload_class,
            "tier": profile.tier,
            "load_weight": profile.load_weight,
            "cost_score": profile.cost_score,
            "default_peak_mib": profile.default_peak_mib,
            "input_index": idx,
            "status": "pending",
            "attempts": [],
        })

    if order == "lpt":
        jobs.sort(key=lambda j: (-j["cost_score"], j["input_index"]))
    elif order != "fifo":
        raise ValueError(f"unsupported order {order!r}")
    return jobs


@dataclass(frozen=True)
class GpuAvailability:
    gpu: int
    uuid: str
    effective_free_mib: int
    current_load: float
    active_count: int
    external_count: int
    external_mem_mib: int
    utilization_pct: int
    cooling_down: bool
    locked: bool


def select_launch(
    waiting_jobs: list[dict],
    gpu_states: list[GpuAvailability],
    policy: PoolPolicy,
    estimate_peak_mib: Callable[[dict], int],
) -> tuple[GpuAvailability, dict, int, str] | None:
    """Choose the next ``(gpu_state, job, reserved_mib, reason)`` to launch.

    Placement rules:
    1. Prefer clean GPUs (``external_count == 0``) for highest-priority LPT jobs
       (naturally placing heavy/long jobs on dedicated cards first).
    2. On shared GPUs (``external_count > 0``), prefer light jobs to carpool with
       external workloads and minimize OOM risk; fall back to any fitting job if
       no light job fits so shared GPUs do not sit idle.
    """
    if not waiting_jobs:
        return None

    def reserved(job: dict) -> int:
        return int(math.ceil(estimate_peak_mib(job) * policy.reserve_factor))

    eligible = [
        g for g in gpu_states
        if g.locked and not g.cooling_down and g.active_count < policy.max_jobs_per_gpu
    ]
    clean = [g for g in eligible if g.external_count == 0 and g.current_load < policy.max_load_unshared - 1e-9]
    shared = [g for g in eligible if g.external_count > 0 and g.current_load < policy.max_load_shared - 1e-9]

    clean.sort(key=lambda g: (g.current_load, g.active_count, -g.effective_free_mib, g.gpu))
    shared.sort(key=lambda g: (g.external_count, g.current_load, g.active_count, -g.effective_free_mib, g.gpu))

    for g in clean:
        for job in waiting_jobs:
            res = reserved(job)
            if (g.current_load + job["load_weight"] <= policy.max_load_unshared + 1e-9
                    and g.effective_free_mib >= res + policy.min_free_mib):
                return g, job, res, "clean_lpt"

    for g in shared:
        if policy.prefer_light_on_shared:
            for job in waiting_jobs:
                if job["tier"] != "light":
                    continue
                res = reserved(job)
                if (g.current_load + job["load_weight"] <= policy.max_load_shared + 1e-9
                        and g.effective_free_mib >= res + policy.min_free_mib):
                    return g, job, res, "shared_light_carpool"
        for job in waiting_jobs:
            res = reserved(job)
            if (g.current_load + job["load_weight"] <= policy.max_load_shared + 1e-9
                    and g.effective_free_mib >= res + policy.min_free_mib):
                return g, job, res, "shared_fallback"

    return None


class GpuLockManager:
    """Optional non-blocking per-GPU ``flock`` coordinator (e.g. shared with sibling projects)."""

    def __init__(self, lock_dir: Path | None):
        self.lock_dir = lock_dir
        self._handles: dict[int, object] = {}

    def acquire(self, gpu: int) -> bool:
        if self.lock_dir is None:
            return True
        if gpu in self._handles:
            return True
        self.lock_dir.mkdir(parents=True, exist_ok=True)
        path = self.lock_dir / f"gpu{gpu}.lock"
        fh = path.open("a+b")
        try:
            fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            fh.close()
            return False
        self._handles[gpu] = fh
        return True

    def release_all(self) -> None:
        for fh in list(self._handles.values()):
            try:
                fcntl.flock(fh.fileno(), fcntl.LOCK_UN)
            except OSError:
                pass
            try:
                fh.close()
            except OSError:
                pass
        self._handles.clear()


@contextmanager
def _pool_lock(state_dir: Path):
    state_dir.mkdir(parents=True, exist_ok=True)
    with (state_dir / "pool.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise RuntimeError(f"another pool runner holds {state_dir / 'pool.lock'}") from exc
        yield


def _outcome(run_dir: Path, exit_code: int | None) -> str:
    if exit_code is None:
        return "crashed"
    try:
        record = json.loads((run_dir / "run_record.json").read_bytes())
    except (OSError, ValueError):
        return "crashed"
    if isinstance(record, dict):
        if record.get("status") == "nan":
            return "nan"
        if exit_code == 0 and record.get("status") == "completed":
            return "completed"
    return "crashed"


def _already_completed(job: dict) -> bool:
    run_dir = Path(job["output_dir"]) / job["run_name"]
    try:
        record = json.loads((run_dir / "run_record.json").read_bytes())
    except (OSError, ValueError):
        return False
    return (
        isinstance(record, dict)
        and record.get("status") == "completed"
        and record.get("config_sha256") == job["config_sha256"]
    )


def default_train_command(config_path: Path, gpu: int, num_workers: int, gpu_uuid: str) -> tuple[list[str], dict[str, str]]:
    """Build deterministic ``experiments.ravd.train`` command pinned to a single physical GPU."""
    visible = gpu_uuid if gpu_uuid else str(gpu)
    argv = [
        sys.executable,
        "-B",
        "-u",
        "-m",
        "experiments.ravd.train",
        "--config",
        str(config_path),
        "--device",
        "cuda:0",
        "--num-workers",
        str(num_workers),
    ]
    env_overrides = {
        "CUDA_VISIBLE_DEVICES": visible,
        "CUBLAS_WORKSPACE_CONFIG": ":4096:8",
        "PYTHONHASHSEED": "0",
        "PYTHONDONTWRITEBYTECODE": "1",
    }
    return argv, env_overrides


def status_counts(state: dict) -> dict[str, int]:
    counts = Counter(job["status"] for job in state["jobs"])
    return {status: counts[status] for status in STATUSES}


def _pool_digest(jobs: list[dict]) -> str:
    """Order-independent digest of the pool's job set so queue flag ordering cannot break resume."""
    payload = sorted((j["run_name"], j["config_sha256"], j["output_dir"]) for j in jobs)
    return hashlib.sha256(json.dumps(payload, separators=(",", ":")).encode("utf-8")).hexdigest()


@dataclass
class _ActiveProcess:
    job: dict
    proc: subprocess.Popen
    gpu: int
    gpu_uuid: str
    reserved_mib: int
    launch_external_mem_mib: int
    launched_mono: float
    log_path: Path


class PoolRunner:
    """Executes a unified pool of RAVD training jobs across shared GPUs."""

    def __init__(
        self,
        jobs: list[dict],
        state_dir: Path,
        policy: PoolPolicy,
        *,
        probe: GpuProbe | None = None,
        command_builder: Callable[[Path, int, int, str], tuple[list[str], dict[str, str]]] | None = None,
        gpu_lock_dir: Path | None = None,
        repo_root: Path = REPO_ROOT,
        ignore_pids: frozenset[int] = frozenset(),
        clock: Callable[[], float] = time.monotonic,
        pid_alive_fn: Callable[[int | None], bool] = _pid_is_alive,
    ):
        policy.validate()
        self.state_dir = state_dir.resolve()
        self.policy = policy
        self.probe: GpuProbe = probe if probe is not None else NvidiaSmiProbe()
        self.command_builder = command_builder if command_builder is not None else default_train_command
        self.gpu_locks = GpuLockManager(gpu_lock_dir)
        self.repo_root = repo_root.resolve()
        self.ignore_pids = ignore_pids
        self.clock = clock
        self.pid_alive_fn = pid_alive_fn

        self.utc_origin = datetime.now(timezone.utc)
        self.origin = self.last_tick = self.clock()
        self.digest = _pool_digest(jobs)
        self.state = self._load_or_init_state(jobs)
        self.all_names = {j["run_name"] for j in self.state["jobs"]}
        self.active: dict[str, _ActiveProcess] = {}
        self.last_launch_mono: dict[int, float] = {}
        self.last_oom_mono: dict[int, float] = {}
        self._last_external_mem_mib: dict[int, int] = {}
        self._lock_state: dict[int, bool] = {}
        self._seen_in_smi: set[str] = set()
        self._pid_warned: set[str] = set()
        self.stop_signal: int | None = None
        self.wake: SimpleQueue = SimpleQueue()

    def _state_path(self) -> Path:
        return self.state_dir / "pool_state.json"

    def _events_path(self) -> Path:
        return self.state_dir / "events.jsonl"

    def _reconcile_running(self, state: dict) -> bool:
        reconciled = False
        now_iso = self._now_iso(self.clock())
        for job in state["jobs"]:
            if job["status"] != "running":
                continue
            attempts = job.get("attempts") or []
            last = attempts[-1] if attempts else None
            pid = last.get("pid") if isinstance(last, dict) else None
            if self.pid_alive_fn(pid):
                raise RuntimeError(
                    f"running job {job['run_name']!r} still has live pid {pid}; wait for or stop it before resuming"
                )
            run_dir = Path(job["output_dir"]) / job["run_name"]
            if _already_completed(job):
                new_status = "completed"
            elif _outcome(run_dir, 1) == "nan":
                new_status = "nan"
            else:
                new_status = "interrupted"
            job["status"] = new_status
            if isinstance(last, dict):
                last.update(status=new_status, end_utc=now_iso, reconciled=True)
            self._log_event("reconciled_running", run_name=job["run_name"], pid=pid, new_status=new_status)
            reconciled = True
        return reconciled

    def _load_or_init_state(self, jobs: list[dict]) -> dict:
        path = self._state_path()
        if path.exists():
            state = json.loads(path.read_bytes())
            if state.get("schema") != POOL_SCHEMA:
                raise ValueError(f"{path}: unexpected schema {state.get('schema')!r}")
            if state.get("pool_sha256") != self.digest:
                raise ValueError(f"{path}: pool job set differs from saved state")
            if self._reconcile_running(state):
                write_json(path, state)
            return state

        learned = {}
        for job in jobs:
            wc = job["workload_class"]
            learned[wc] = max(learned.get(wc, 0), int(job["default_peak_mib"]))
            if self.policy.resume_completed and _already_completed(job):
                job["status"] = "completed"
        return {
            "schema": POOL_SCHEMA,
            "pool_sha256": self.digest,
            "gpus": list(self.policy.gpus),
            "order": self.policy.order,
            "gpu_hours": 0.0,
            "stop_signal": None,
            "learned_peak_mib": learned,
            "jobs": jobs,
        }

    def _now_iso(self, now: float) -> str:
        return (self.utc_origin + timedelta(seconds=now - self.origin)).isoformat()

    def _log_event(self, event_type: str, **fields) -> None:
        self.state_dir.mkdir(parents=True, exist_ok=True)
        row = {"time_utc": self._now_iso(self.clock()), "event": event_type, **fields}
        with self._events_path().open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(row, sort_keys=True) + "\n")

    def save(self) -> None:
        self.state_dir.mkdir(parents=True, exist_ok=True)
        write_json(self._state_path(), self.state)

    def account(self) -> str:
        now = self.clock()
        occupied_gpus = {a.gpu for a in self.active.values()}
        self.state["gpu_hours"] += (now - self.last_tick) * len(occupied_gpus) / 3600.0
        self.last_tick = now
        return self._now_iso(now)

    def estimate_peak_mib(self, job: dict) -> int:
        wc = job["workload_class"]
        return int(max(job["default_peak_mib"], self.state["learned_peak_mib"].get(wc, 0)))

    def _current_external_mem_mib(self, gpu: int, fallback: int) -> int:
        try:
            snaps = self.probe.query((gpu,))
        except Exception:
            return self._last_external_mem_mib.get(gpu, fallback)
        snap = snaps.get(gpu)
        if snap is None:
            return self._last_external_mem_mib.get(gpu, fallback)
        managed_pids = {a.proc.pid for a in self.active.values() if a.proc is not None}
        ext_mem = sum(
            app.used_memory_mib
            for app in snap.apps
            if app.pid not in managed_pids
            and app.pid not in self.ignore_pids
            and app.used_memory_mib >= self.policy.external_min_mib
        )
        self._last_external_mem_mib[gpu] = ext_mem
        return ext_mem

    def _archive_run_dir(self, job: dict, kind: str) -> None:
        run_dir = Path(job["output_dir"]) / job["run_name"]
        if not run_dir.exists():
            return
        number = 1
        while True:
            target = run_dir.with_name(f"{run_dir.name}.{kind}{number}")
            if target.name not in self.all_names and not os.path.lexists(target):
                run_dir.rename(target)
                job["attempts"][-1]["renamed_dir"] = str(target)
                return
            number += 1

    def _finish(self, active: _ActiveProcess, exit_code: int | None, *, interrupted: bool = False) -> None:
        end_iso = self.account()
        job = active.job
        name = job["run_name"]
        self.active.pop(name, None)
        self._seen_in_smi.discard(name)
        self._pid_warned.discard(name)

        run_dir = Path(job["output_dir"]) / name
        result = "interrupted" if interrupted else _outcome(run_dir, exit_code)
        failure_kind = None
        if result == "crashed":
            if detect_oom_in_log(active.log_path):
                failure_kind = "cuda_oom"
            else:
                failure_kind = "crash"

        attempt = job["attempts"][-1]
        attempt.update(end_utc=end_iso, exit_code=exit_code, status=result, failure_kind=failure_kind)

        if result == "completed":
            job["status"] = "completed"
            self._update_peak_from_record(job, run_dir)
        elif result == "nan":
            job["status"] = "nan"
        elif result == "interrupted":
            job["status"] = "interrupted"
        else:
            if failure_kind == "cuda_oom":
                now = self.clock()
                self.last_oom_mono[active.gpu] = now
                wc = job["workload_class"]
                cur_ext = self._current_external_mem_mib(active.gpu, active.launch_external_mem_mib)
                ext_growth = cur_ext - active.launch_external_mem_mib
                if ext_growth >= self.policy.external_oom_growth_mib:
                    self._log_event(
                        "oom_detected",
                        run_name=name,
                        gpu=active.gpu,
                        workload_class=wc,
                        attributed="external_memory_growth",
                        external_growth_mib=ext_growth,
                        bumped_peak_mib=None,
                    )
                else:
                    bumped = int(math.ceil(self.estimate_peak_mib(job) * self.policy.oom_bump_factor))
                    self.state["learned_peak_mib"][wc] = bumped
                    self._log_event(
                        "oom_detected",
                        run_name=name,
                        gpu=active.gpu,
                        workload_class=wc,
                        attributed="workload_peak",
                        external_growth_mib=ext_growth,
                        bumped_peak_mib=bumped,
                    )
                oom_count = sum(a.get("failure_kind") == "cuda_oom" for a in job["attempts"])
                retryable = oom_count <= self.policy.oom_retries
            else:
                crash_count = sum(a.get("status") == "crashed" and a.get("failure_kind") != "cuda_oom"
                                  for a in job["attempts"])
                retryable = crash_count <= self.policy.crash_retries

            if retryable:
                job["status"] = "pending"
                self._archive_run_dir(job, "oom" if failure_kind == "cuda_oom" else "crash")
            else:
                job["status"] = "failed"
                self._archive_run_dir(job, "failed")

        self._log_event(
            "finish",
            run_name=name,
            gpu=active.gpu,
            status=job["status"],
            attempt_status=result,
            failure_kind=failure_kind,
            exit_code=exit_code,
        )
        self.save()

    def _update_peak_from_record(self, job: dict, run_dir: Path) -> None:
        try:
            rec = json.loads((run_dir / "run_record.json").read_bytes())
        except (OSError, ValueError):
            return
        peak_bytes = rec.get("peak_memory_bytes")
        if isinstance(peak_bytes, (int, float)) and peak_bytes > 0:
            peak_mib = int(math.ceil(peak_bytes / (1024 * 1024)))
            wc = job["workload_class"]
            if peak_mib > self.state["learned_peak_mib"].get(wc, 0):
                self.state["learned_peak_mib"][wc] = peak_mib

    def _waiting_jobs(self) -> list[dict]:
        nans = Counter(j["method"] for j in self.state["jobs"] if j["status"] == "nan")
        exhausted = self.state["gpu_hours"] >= self.policy.gpu_hour_budget
        waiting: list[dict] = []
        changed = False
        for job in self.state["jobs"]:
            if job["status"] not in _WAITING:
                continue
            if nans[job["method"]] >= 2:
                if job["status"] != "paused_nan":
                    job["status"] = "paused_nan"
                    changed = True
                continue
            if exhausted:
                if job["status"] != "budget_stopped":
                    job["status"] = "budget_stopped"
                    changed = True
                continue
            waiting.append(job)
        if changed:
            self.save()
        return waiting

    def _collect_gpu_states(self) -> list[GpuAvailability]:
        try:
            snapshots = self.probe.query(self.policy.gpus)
        except Exception as exc:
            self._log_event("probe_error", error=repr(exc))
            return []

        now = self.clock()
        managed_pids = {a.proc.pid for a in self.active.values()}
        states: list[GpuAvailability] = []
        peak_changed = False

        for gpu in self.policy.gpus:
            snap = snapshots.get(gpu)
            if snap is None:
                continue
            locked = self.gpu_locks.acquire(gpu)
            if self.gpu_locks.lock_dir is not None and self._lock_state.get(gpu) is not locked:
                self._lock_state[gpu] = locked
                self._log_event(
                    "lock_acquired" if locked else "lock_unavailable",
                    gpu=gpu,
                    gpu_uuid=snap.uuid,
                    pid=os.getpid(),
                )
            actual_by_pid = {app.pid: app.used_memory_mib for app in snap.apps}

            gpu_active = [a for a in self.active.values() if a.gpu == gpu]
            in_flight_extra = 0
            current_load = 0.0
            for a in gpu_active:
                current_load += float(a.job["load_weight"])
                run_name = a.job["run_name"]
                observed = actual_by_pid.get(a.proc.pid, 0)
                wc = a.job["workload_class"]
                if a.proc.pid in actual_by_pid:
                    self._seen_in_smi.add(run_name)
                    if observed > self.state["learned_peak_mib"].get(wc, 0):
                        self.state["learned_peak_mib"][wc] = observed
                        peak_changed = True
                elif (
                    run_name not in self._seen_in_smi
                    and run_name not in self._pid_warned
                    and (now - a.launched_mono) >= self.policy.pid_visibility_warn_seconds
                ):
                    self._pid_warned.add(run_name)
                    self._log_event(
                        "pid_not_visible_in_smi",
                        run_name=run_name,
                        gpu=gpu,
                        pid=a.proc.pid,
                        elapsed_seconds=round(now - a.launched_mono, 1),
                        gpu_apps_count=len(snap.apps),
                    )
                # Keep reserving remaining expected peak VRAM throughout the job's lifetime.
                target_reserve = int(math.ceil(self.estimate_peak_mib(a.job) * self.policy.reserve_factor))
                in_flight_extra += max(0, target_reserve - observed)

            external_apps = [
                app for app in snap.apps
                if app.pid not in managed_pids
                and app.pid not in self.ignore_pids
                and app.used_memory_mib >= self.policy.external_min_mib
            ]
            external_count = len(external_apps)
            external_mem_mib = sum(app.used_memory_mib for app in external_apps)
            self._last_external_mem_mib[gpu] = external_mem_mib

            stagger_cool = (gpu in self.last_launch_mono
                            and (now - self.last_launch_mono[gpu]) < self.policy.stagger_seconds)
            oom_cool = (gpu in self.last_oom_mono
                        and (now - self.last_oom_mono[gpu]) < self.policy.oom_cooldown_seconds)

            states.append(GpuAvailability(
                gpu=gpu,
                uuid=snap.uuid,
                effective_free_mib=max(0, snap.memory_free_mib - in_flight_extra),
                current_load=current_load,
                active_count=len(gpu_active),
                external_count=external_count,
                external_mem_mib=external_mem_mib,
                utilization_pct=snap.utilization_pct,
                cooling_down=stagger_cool or oom_cool,
                locked=locked,
            ))

        if peak_changed:
            self.save()
        return states

    def _launch(self, gpu_state: GpuAvailability, job: dict, reserved_mib: int, reason: str) -> None:
        config_path = Path(job["config_path"])
        if self.policy.validate_configs:
            cfg = train.validate_config(config_path)
        else:
            cfg = json.loads(config_path.read_text(encoding="utf-8"))
        if _config_sha256(cfg) != job["config_sha256"]:
            raise ValueError(f"queued config changed before launch: {config_path}")

        attempts = job["attempts"]
        if attempts and attempts[-1].get("renamed_dir") is None:
            previous = attempts[-1].get("status")
            if previous in ("crashed", "interrupted"):
                self._archive_run_dir(job, "crash" if previous == "crashed" else "interrupted")
                self.save()

        num_workers = choose_num_workers(
            len(self.active) + 1,
            cpu_worker_budget=self.policy.cpu_worker_budget,
            min_workers=self.policy.min_workers,
            max_workers=self.policy.max_workers,
        )
        argv, env_overrides = self.command_builder(config_path, gpu_state.gpu, num_workers, gpu_state.uuid)
        env = {**os.environ, **env_overrides}

        name = job["run_name"]
        start_iso = self.account()
        if self.stop_signal or self.state["gpu_hours"] >= self.policy.gpu_hour_budget:
            return

        now = self.clock()
        log_path, log = _open_unique_log(self.state_dir / "logs", name, len(attempts) + 1)
        with log:
            attempt_entry = {
                "gpu": gpu_state.gpu,
                "gpu_uuid": gpu_state.uuid,
                "pid": None,
                "num_workers": num_workers,
                "reserved_mib": reserved_mib,
                "placement_reason": reason,
                "start_utc": start_iso,
                "end_utc": None,
                "exit_code": None,
                "log_path": str(log_path),
                "renamed_dir": None,
                "status": "running",
                "failure_kind": None,
            }
            attempts.append(attempt_entry)
            job["status"] = "running"
            try:
                proc = subprocess.Popen(
                    argv,
                    cwd=self.repo_root,
                    env=env,
                    stdout=log,
                    stderr=subprocess.STDOUT,
                    start_new_session=True,
                )
            except OSError as exc:
                log.write(f"Cannot start training process: {exc}\n".encode())
                dummy = _ActiveProcess(
                    job, None, gpu_state.gpu, gpu_state.uuid, reserved_mib,  # type: ignore[arg-type]
                    gpu_state.external_mem_mib, now, log_path,
                )
                self._finish(dummy, None)
                return

            attempt_entry["pid"] = proc.pid
            self.active[name] = _ActiveProcess(
                job=job,
                proc=proc,
                gpu=gpu_state.gpu,
                gpu_uuid=gpu_state.uuid,
                reserved_mib=reserved_mib,
                launch_external_mem_mib=gpu_state.external_mem_mib,
                launched_mono=now,
                log_path=log_path,
            )
            self.last_launch_mono[gpu_state.gpu] = now

        self._log_event(
            "launch",
            run_name=name,
            gpu=gpu_state.gpu,
            gpu_uuid=gpu_state.uuid,
            pid=proc.pid,
            num_workers=num_workers,
            reserved_mib=reserved_mib,
            effective_free_mib=gpu_state.effective_free_mib,
            external_count=gpu_state.external_count,
            reason=reason,
            cost_score=job["cost_score"],
            tier=job["tier"],
        )
        self.save()

    def _reap(self, *, interrupted: bool = False) -> None:
        for active in list(self.active.values()):
            code = active.proc.poll()
            if code is not None:
                self._finish(active, code, interrupted=interrupted)

    def _wait(self, timeout: float) -> None:
        try:
            self.wake.get(timeout=max(0.0, timeout))
        except Empty:
            pass

    @contextmanager
    def _signal_handlers(self):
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
    def _signal_group(group: int, sig: int) -> bool:
        try:
            os.killpg(group, sig)
            return True
        except ProcessLookupError:
            return False

    def _shutdown(self) -> None:
        deadline = self.clock() + _TERM_TIMEOUT
        self._reap()
        groups = {a.proc.pid for a in self.active.values() if self._signal_group(a.proc.pid, signal.SIGTERM)}
        while self.active or groups:
            self._reap(interrupted=True)
            groups = {g for g in groups if self._signal_group(g, 0)}
            if not (self.active or groups):
                break
            remaining = deadline - self.clock()
            if remaining <= 0:
                for g in groups:
                    self._signal_group(g, signal.SIGKILL)
                for active in list(self.active.values()):
                    self._finish(active, active.proc.wait(), interrupted=True)
                break
            self._wait(min(remaining, self.policy.poll_seconds))

    def run(self) -> dict:
        self.state_dir.mkdir(parents=True, exist_ok=True)
        with _pool_lock(self.state_dir), self._signal_handlers():
            self.state["stop_signal"] = None
            self.save()
            self._log_event("pool_start", total_jobs=len(self.state["jobs"]), gpus=list(self.policy.gpus))
            try:
                while not self.stop_signal:
                    self._reap()
                    self.account()
                    waiting = self._waiting_jobs()
                    if not waiting and not self.active:
                        break
                    launched = False
                    if waiting:
                        gpu_states = self._collect_gpu_states()
                        choice = select_launch(waiting, gpu_states, self.policy, self.estimate_peak_mib)
                        if choice is not None:
                            gpu_state, job, reserved_mib, reason = choice
                            self._launch(gpu_state, job, reserved_mib, reason)
                            launched = True
                    if launched:
                        # Check if another GPU (not cooling down) can also launch immediately.
                        continue
                    if not self.active and not waiting:
                        break
                    self.save()
                    self._wait(self.policy.poll_seconds)
            finally:
                if self.active:
                    self._shutdown()
                if self.gpu_locks.lock_dir is not None:
                    for gpu, held in sorted(self._lock_state.items()):
                        if held:
                            self._log_event("lock_released", gpu=gpu, pid=os.getpid())
                self.gpu_locks.release_all()
                self.state["stop_signal"] = self.stop_signal
                self.save()
                self._log_event("pool_stop", statuses=status_counts(self.state), gpu_hours=self.state["gpu_hours"])
        return self.state


def _parse_gpus(spec: str) -> tuple[int, ...]:
    items = [part.strip() for part in spec.split(",") if part.strip()]
    return tuple(int(part) for part in items)


def _read_override_json(path: Path | None) -> dict | None:
    if path is None:
        return None
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{path}: expected a JSON object")
    return data


def _add_common_input_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--queue", dest="queues", action="append", type=Path, default=[],
                        help="Path to a ravd_job_queue_v1 JSON file (repeatable)")
    parser.add_argument("--config", dest="configs", action="append", type=Path, default=[],
                        help="Path to a single job config JSON file (repeatable)")
    parser.add_argument("--config-index", dest="config_indices", action="append", type=Path, default=[],
                        help="Path to a JSON list or dict-of-lists of config paths (repeatable)")
    parser.add_argument("--order", choices=("lpt", "fifo"), default="lpt")
    parser.add_argument("--cost-overrides", type=Path, default=None)
    parser.add_argument("--memory-overrides", type=Path, default=None)
    parser.add_argument("--no-validate-configs", action="store_true",
                        help="Skip train.validate_config (useful when planning across branches)")
    parser.add_argument("--repo-root", type=Path, default=REPO_ROOT)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Unified LPT multi-GPU pool scheduler for RAVD training queues.")
    sub = parser.add_subparsers(dest="action", required=True)

    plan_p = sub.add_parser("plan", help="Inspect merged LPT job order, tiers, and VRAM reservations without running.")
    _add_common_input_args(plan_p)
    plan_p.add_argument("--reserve-factor", type=float, default=1.15)

    run_p = sub.add_parser("run", help="Run or resume a unified GPU pool across shared GPUs.")
    _add_common_input_args(run_p)
    run_p.add_argument("--state-dir", type=Path, required=True, help="Directory for pool_state.json, logs, and lock")
    run_p.add_argument("--gpus", default="0,1,2,3", help="Comma-separated GPU indices (default: 0,1,2,3)")
    run_p.add_argument("--gpu-lock-dir", type=Path, default=None,
                       help="Optional directory holding per-GPU flock files gpu<id>.lock")
    run_p.add_argument("--max-load-unshared", type=float, default=4.0)
    run_p.add_argument("--max-load-shared", type=float, default=4.5)
    run_p.add_argument("--max-jobs-per-gpu", type=int, default=6)
    run_p.add_argument("--no-prefer-light-on-shared", action="store_true")
    run_p.add_argument("--reserve-factor", type=float, default=1.15)
    run_p.add_argument("--min-free-mib", type=int, default=2048)
    run_p.add_argument("--stagger-seconds", type=float, default=12.0)
    run_p.add_argument("--oom-cooldown-seconds", type=float, default=30.0)
    run_p.add_argument("--oom-bump-factor", type=float, default=1.25)
    run_p.add_argument("--external-oom-growth-mib", type=int, default=512,
                       help="Skip workload peak inflation on OOM if external GPU memory grew by at least this many MiB")
    run_p.add_argument("--oom-retries", type=int, default=2)
    run_p.add_argument("--crash-retries", type=int, default=1)
    run_p.add_argument("--external-min-mib", type=int, default=100)
    run_p.add_argument("--pid-visibility-warn-seconds", type=float, default=30.0,
                       help="Warn once if a running job PID has not appeared in nvidia-smi after this many seconds")
    run_p.add_argument("--cpu-worker-budget", type=int, default=96)
    run_p.add_argument("--min-workers", type=int, default=2)
    run_p.add_argument("--max-workers", type=int, default=4)
    run_p.add_argument("--gpu-hour-budget", type=float, default=math.inf,
                       help="Soft admission cap in GPU hours: stops launching new jobs once reached; running jobs finish")
    run_p.add_argument("--poll-seconds", type=float, default=2.0)
    run_p.add_argument("--ignore-pid", dest="ignore_pids", action="append", type=int, default=[])
    run_p.add_argument("--no-resume-completed", action="store_true")

    status_p = sub.add_parser("status", help="Inspect an existing pool_state.json.")
    status_p.add_argument("--state-dir", type=Path, required=True)

    args = parser.parse_args(argv)
    try:
        if args.action == "status":
            state = json.loads((args.state_dir / "pool_state.json").read_bytes())
            print(json.dumps({
                "statuses": status_counts(state),
                "gpu_hours": state["gpu_hours"],
                "learned_peak_mib": state.get("learned_peak_mib", {}),
                "stop_signal": state.get("stop_signal"),
            }, indent=2, sort_keys=True))
            return 0

        cost_ov = _read_override_json(args.cost_overrides)
        mem_ov = _read_override_json(args.memory_overrides)
        jobs = load_pool_jobs(
            args.queues,
            args.configs,
            args.config_indices,
            repo_root=args.repo_root,
            validate_configs=not args.no_validate_configs,
            order=args.order,
            cost_overrides=cost_ov,
            memory_overrides=mem_ov,
        )

        if args.action == "plan":
            summary = [
                {
                    "rank": i + 1,
                    "run_name": j["run_name"],
                    "source_queue": j["source_queue"],
                    "kind": j["kind"],
                    "tier": j["tier"],
                    "load_weight": j["load_weight"],
                    "cost_score": j["cost_score"],
                    "reserved_mib": int(math.ceil(j["default_peak_mib"] * args.reserve_factor)),
                }
                for i, j in enumerate(jobs)
            ]
            print(json.dumps({
                "total_jobs": len(jobs),
                "by_tier": Counter(j["tier"] for j in jobs),
                "by_kind": Counter(j["kind"] for j in jobs),
                "order": args.order,
                "plan": summary,
            }, indent=2, ensure_ascii=False))
            return 0

        policy = PoolPolicy(
            gpus=_parse_gpus(args.gpus),
            order=args.order,
            max_load_unshared=args.max_load_unshared,
            max_load_shared=args.max_load_shared,
            max_jobs_per_gpu=args.max_jobs_per_gpu,
            prefer_light_on_shared=not args.no_prefer_light_on_shared,
            reserve_factor=args.reserve_factor,
            min_free_mib=args.min_free_mib,
            stagger_seconds=args.stagger_seconds,
            oom_cooldown_seconds=args.oom_cooldown_seconds,
            oom_bump_factor=args.oom_bump_factor,
            external_oom_growth_mib=args.external_oom_growth_mib,
            oom_retries=args.oom_retries,
            crash_retries=args.crash_retries,
            external_min_mib=args.external_min_mib,
            pid_visibility_warn_seconds=args.pid_visibility_warn_seconds,
            cpu_worker_budget=args.cpu_worker_budget,
            min_workers=args.min_workers,
            max_workers=args.max_workers,
            gpu_hour_budget=args.gpu_hour_budget,
            poll_seconds=args.poll_seconds,
            validate_configs=not args.no_validate_configs,
            resume_completed=not args.no_resume_completed,
        )
        runner = PoolRunner(
            jobs,
            args.state_dir,
            policy,
            gpu_lock_dir=args.gpu_lock_dir,
            repo_root=args.repo_root,
            ignore_pids=frozenset(args.ignore_pids),
        )
        state = runner.run()
        print(json.dumps({"statuses": status_counts(state), "gpu_hours": state["gpu_hours"]}, sort_keys=True))
        if state.get("stop_signal"):
            return 128 + int(state["stop_signal"])
        return 0
    except (OSError, ValueError, RuntimeError) as exc:
        parser.exit(1, f"{exc}\n")


if __name__ == "__main__":
    raise SystemExit(main())
