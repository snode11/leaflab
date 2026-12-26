"""Resume the shared pool with a per-job nonfinite retry limit."""
import subprocess

from tools import gpu_pool
from ..gcal_plan import check
from ..target_audit.development import LOCKS
from .plan import WORK


class CarsPool(gpu_pool.PoolRunner):
    def _waiting_jobs(self):
        # A terminal nonfinite run must not pause unrelated jobs of the same method.
        for job in self.state["jobs"]:
            if job["status"] != "nan":
                continue
            count = sum(a["status"] == "nan" for a in job["attempts"])
            check(count in (1, 2), "nonfinite attempt count")
            if count == 1:
                self._archive_run_dir(job, "nan")
                job["status"] = "pending"
            else:
                job["status"] = "failed"
            self._log_event("nonfinite", run_name=job["run_name"], count=count, status=job["status"])
            self.save()
        return super()._waiting_jobs()


def run(queue, gpus, work=None):
    work = work or WORK
    jobs = gpu_pool.load_pool_jobs([work / f"{queue}.json"], [], [])
    policy = gpu_pool.PoolPolicy(gpus=gpus)
    for gpu in gpus:
        model = subprocess.check_output(["nvidia-smi", "-i", str(gpu), "--query-gpu=name",
                                         "--format=csv,noheader"], text=True).strip()
        check(model == "NVIDIA L40" and (LOCKS / f"gpu{gpu}.lock").is_file(), "L40 and shared lock required")
    runner = CarsPool(jobs, work / queue, policy, gpu_lock_dir=LOCKS)
    # A rerun requeues infrastructure failures. Repeated nonfinite runs have no failure kind and stay failed.
    for job in runner.state["jobs"]:
        if job["status"] == "failed" and job["attempts"][-1].get("failure_kind") in ("cuda_oom", "crash"):
            job["status"] = "pending"
    state = runner.run()
    failed = [j["run_name"] for j in state["jobs"] if j["status"] != "completed"]
    check(not state["stop_signal"] and not failed, f"{queue} interrupted or incomplete: {failed}")
