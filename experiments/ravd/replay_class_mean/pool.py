"""Run the unified Swin-T -> MNv3-L queue via tools.gpu_pool and CarsPool nonfinite retry rules."""
from __future__ import annotations

import subprocess

from tools import gpu_pool
from ..cars_calibrated.pool import CarsPool
from ..gcal_plan import check
from ..target_audit.development import LOCKS
from .plan import WORK

# The archived MNv3-L crop_replay records peak at 12,676 MiB of allocated memory, twice the pool default.
PEAK_MIB = {"replay_full:cub:mobilenet_v3_large": 13500}


def run(queue: str, gpus: tuple[int, ...]) -> None:
    # Preserve the registered FIFO queue order (all Swin-T jobs before MNv3-L in one shared pool).
    jobs = gpu_pool.load_pool_jobs([WORK / f"{queue}.json"], [], [], order="fifo",
                                   memory_overrides=PEAK_MIB)
    policy = gpu_pool.PoolPolicy(gpus=gpus, order="fifo")
    for gpu in gpus:
        model = subprocess.check_output(
            ["nvidia-smi", "-i", str(gpu), "--query-gpu=name", "--format=csv,noheader"],
            text=True,
        ).strip()
        check(model == "NVIDIA L40" and (LOCKS / f"gpu{gpu}.lock").is_file(),
              "NVIDIA L40 and shared lock required")
    runner = CarsPool(jobs, WORK / queue, policy, gpu_lock_dir=LOCKS)
    # Requeue infrastructure failures (OOM / crash) on resume; repeated nonfinite runs stay failed.
    for job in runner.state["jobs"]:
        if job["status"] == "failed" and job["attempts"][-1].get("failure_kind") in ("cuda_oom", "crash"):
            job["status"] = "pending"
    state = runner.run()
    failed = [j["run_name"] for j in state["jobs"] if j["status"] != "completed"]
    check(not state["stop_signal"] and not failed, f"{queue} interrupted or incomplete: {failed}")
