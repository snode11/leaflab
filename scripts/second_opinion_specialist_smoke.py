"""Explicit generated-only CPU interface smoke; not a collection/accuracy run.

Invocation requires Main's separate post-review execution release. Importing this
module does not read assets, import ML libraries, recover files or start a child.
"""
import argparse
import io
import math
import multiprocessing
import os
from pathlib import Path
import platform
import time

from experiments.leaf_second_opinion.contracts import CollectionError, LABELS, canonical_bytes, require, sha

POLL_SECONDS = .05
MAX_REPORT = 2**20


def _generated_image():
    from PIL import Image
    stream = io.BytesIO()
    Image.new("RGB", (448,448), (13,81,142)).save(stream, format="JPEG", quality=95)
    return stream.getvalue()


def _admitted(repository_root, asset_root):
    from experiments.leaf_second_opinion.specialist_assets import _metadata, admit_specialist_assets
    root = Path(repository_root).absolute()
    return admit_specialist_assets(root, asset_root, _metadata(root))


def _child(pipe, model, fold, assets, image):
    adapter = None
    try:
        require(pipe.recv() == "load", "explicit load dispatch required")
        start = time.monotonic()
        from experiments.leaf_second_opinion.specialists import load_specialist
        adapter = load_specialist(model,fold,assets,device="cpu")
        import torch
        pipe.send(("loaded", dict(seconds=time.monotonic()-start, python=platform.python_version(),
            torch=str(torch.__version__), device="cpu", dtype="float32", threads=torch.get_num_threads())))
        require(pipe.recv() == "predict", "single prediction dispatch required")
        start = time.monotonic()
        output = adapter.predict(image)
        pipe.send(("result", dict(output,seconds=time.monotonic()-start)))
        require(pipe.recv() == "close", "explicit close required")
        adapter.close()
        adapter = None
        pipe.send(("closed", {}))
    except Exception:
        # No raw errors or paths are persisted as scientific results. No retry,
        # including a second adapter.close after a failed cleanup.
        try:
            pipe.send(("failed", {}))
        except (OSError, EOFError):
            pass
    finally:
        pipe.close()


class _Monitor:
    """Sample only the parent and owned child tree; retain process identities."""
    def __init__(self):
        try:
            import psutil
            self.psutil = psutil
            self.parent = psutil.Process(os.getpid())
            self.owned = {}
            self.peak_child = self.peak_parent = 0
            self.preflight()
        except Exception as exc:
            raise CollectionError("process/RSS supervision unavailable; no load allowed") from exc

    def preflight(self):
        rss = self.parent.memory_info().rss
        self.peak_parent = max(self.peak_parent,rss)
        require(rss <= 2**30, "parent RSS ceiling")

    def sample(self, process):
        self.preflight()
        try:
            root = self.psutil.Process(process.pid)
            for child in [root,*root.children(recursive=True)]:
                self.owned[(child.pid,child.create_time())] = child
            rss = 0
            for child in self.owned.values():
                try:
                    if child.is_running():
                        rss += child.memory_info().rss
                except self.psutil.NoSuchProcess:
                    pass
            self.peak_child = max(self.peak_child,rss)
            require(rss <= 4*2**30, "child-tree RSS ceiling")
        except self.psutil.NoSuchProcess:
            require(not process.is_alive(), "lost live child supervision")
        except self.psutil.Error as exc:
            raise CollectionError("child-tree supervision failed") from exc

    def cleanup(self, process, *, normal):
        started = time.monotonic()
        deadline = started+5
        failed = False
        remaining = []
        direct_alive = True

        def budget(cap=5, reserve=0):
            return min(cap,max(0,deadline-time.monotonic()-reserve))

        def signal(child, method):
            nonlocal failed
            try:
                # Retain the sampled psutil Process, whose signal methods check
                # PID/creation identity; never reconstruct or signal a raw PID.
                getattr(child,method)()
            except self.psutil.NoSuchProcess:
                pass
            except Exception:
                failed = True

        def wait_descendants(children, timeout):
            nonlocal failed
            try:
                return self.psutil.wait_procs(children,timeout=timeout)[1]
            except Exception:
                failed = True
                return children  # Unknown, not evidence of zero survivors.

        try:
            if normal:
                try:
                    process.join(timeout=budget(1))
                except Exception:
                    failed = True
            owned = []
            for child in self.owned.values():
                try:
                    running = child.is_running()
                except self.psutil.NoSuchProcess:
                    continue
                except Exception:
                    failed = True
                    running = True  # Still attempt identity-safe termination.
                if running:
                    owned.append(child)
            for child in owned:
                signal(child,"terminate")
            # Only multiprocessing reaps its direct child. A descendant error
            # cannot bypass the independent direct-worker finalization below.
            descendants = [p for p in owned if p.pid != process.pid]
            remaining = wait_descendants(descendants,budget(1,reserve=1))
            for child in remaining:
                signal(child,"kill")
            remaining = wait_descendants(remaining,budget(reserve=1))
        except Exception:
            failed = True
        finally:
            # Even psutil inspection/wait/kill failures cannot skip this path.
            # Reserve time above for the direct child's sole kill/reap owner.
            try:
                direct_alive = process.is_alive()
            except Exception:
                failed = True
            if direct_alive:
                try:
                    process.kill()
                except Exception:
                    failed = True
            try:
                process.join(timeout=budget())
            except Exception:
                failed = True
            try:
                direct_alive = process.is_alive()
            except Exception:
                failed = True
        seconds = time.monotonic()-started
        return dict(ok=not failed and not remaining and not direct_alive and seconds <= 5,
                    seconds=seconds,remaining=None if failed else len(remaining)+int(direct_alive),
                    unknown=failed)


def _wait(pipe, process, monitor, deadline, cancel):
    while True:
        require(not cancel() and time.monotonic() < deadline, "smoke cancelled/deadline reached")
        monitor.sample(process)
        if pipe.poll(min(POLL_SECONDS,max(0,deadline-time.monotonic()))):
            value = pipe.recv()
            require(type(value) is tuple and len(value) == 2, "closed smoke message required")
            return value
        require(process.is_alive(), "smoke child exited without result")


def _scores(value):
    require(type(value) is dict and set(value) == {"probabilities","predicted_label","seconds"}, "closed smoke result")
    scores = value["probabilities"]
    require(type(scores) is list and len(scores) == 3
            and all(type(v) in (int,float) and math.isfinite(v) and 0 <= v <= 1 for v in scores)
            and abs(sum(scores)-1) <= 1e-5
            and value["predicted_label"] == LABELS[max(range(3),key=scores.__getitem__)], "invalid smoke scores")
    require(type(value["seconds"]) in (int,float) and math.isfinite(value["seconds"])
            and 0 <= value["seconds"] <= 60, "invalid prediction timing")


def _run_one(model, fold, assets, image, monitor, *, deadline, cancel):
    context = multiprocessing.get_context("spawn")
    pipe, child_pipe = context.Pipe()
    process = context.Process(target=_child,args=(child_pipe,model,fold,assets,image))
    record = dict(model=model,fold=fold,complete=False,load_attempts=0,predict_attempts=0,
                  load_seconds=None,predict_seconds=None,peak_child_rss_bytes=0,peak_parent_rss_bytes=0)
    started = False
    got_result = False
    try:
        require(not cancel() and time.monotonic() < deadline,"smoke cancelled/deadline reached")
        process.start(); started = True
        child_pipe.close()
        monitor.sample(process)
        record["load_attempts"] = 1
        pipe.send("load")
        kind, value = _wait(pipe,process,monitor,min(deadline,time.monotonic()+180),cancel)
        require(kind == "loaded" and type(value) is dict
                and set(value) == {"seconds","python","torch","device","dtype","threads"}
                and value["device"] == "cpu" and value["dtype"] == "float32" and value["threads"] == 2
                and type(value["seconds"]) in (int,float) and math.isfinite(value["seconds"])
                and 0 <= value["seconds"] <= 180, "load failed or runtime recipe mismatch")
        record["load_seconds"] = value["seconds"]
        record["runtime"] = value
        require(not cancel() and time.monotonic() < deadline,"smoke cancelled/deadline reached")
        record["predict_attempts"] = 1
        pipe.send("predict")
        kind, value = _wait(pipe,process,monitor,min(deadline,time.monotonic()+60),cancel)
        require(kind == "result", "prediction failed")
        _scores(value)
        record["predict_seconds"] = value["seconds"]
        record["normalized_output"] = True
        record["predicted_label"] = value["predicted_label"]
        got_result = True
        pipe.send("close")
    except Exception:
        record["error"] = "unknown_or_refused_stop_no_retry"
    finally:
        record["cleanup"] = monitor.cleanup(process,normal=got_result) if started else dict(ok=True,seconds=0.,remaining=0)
        closed = False
        if got_result and record["cleanup"]["ok"]:
            try:
                closed = pipe.poll(0) and pipe.recv() == ("closed", {}) and process.exitcode == 0
            except (EOFError,OSError):
                pass
        record["complete"] = bool(got_result and closed and record["cleanup"]["ok"])
        record["peak_child_rss_bytes"] = monitor.peak_child
        record["peak_parent_rss_bytes"] = monitor.peak_parent
        pipe.close(); child_pipe.close()
        if started and not process.is_alive():
            process.close()
    return record


def _append(stream, value):
    raw = canonical_bytes(value)
    require(stream.tell()+len(raw) <= MAX_REPORT,"smoke report size ceiling")
    stream.write(raw); stream.flush(); os.fsync(stream.fileno())


def run_smoke(repository_root, asset_root, report_path, *, cancel=lambda: False):
    """Six serial attempts on one generated image; first failure stops all work."""
    monitor = _Monitor()
    monitor.preflight()
    started = time.monotonic()
    assets = _admitted(repository_root,asset_root)
    output = Path(report_path).absolute()
    require(output.resolve() == output and output.parent.is_dir() and not output.exists(), "fresh canonical smoke report required")
    image = _generated_image()
    metadata = assets["metadata_admission"]
    report = dict(schema_version=1,complete=False,scope="generated_CPU_interface_only_not_accuracy",
        generated_input_sha256=sha(image),labels=list(LABELS),admission_sha256=metadata.admission_sha256,
        original_admission_sha256=assets["plan"]["original_admission_sha256"],
        local_admission_sha256=assets["local_admission_sha256"],
        identities=[dict(model=s.model,fold=s.fold,seed=s.seed,checkpoint_sha256=s.checkpoint_sha256,
            receipt_sha256=s.receipt_sha256,producer_sha256s=dict(s.producer_sha256s)) for s in metadata.fold_states],
        limits=dict(total_seconds=1800,load_seconds=180,predict_seconds=60,cleanup_seconds=5,
            child_tree_rss=4*2**30,parent_rss=2**30,poll_seconds=POLL_SECONDS),
        limitation="RSS is sampled; instantaneous overshoot is not excluded. No scientific or CUDA readiness claim.",
        attempts=[])
    try:
        fd = os.open(output,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW|os.O_CLOEXEC,0o600)
        with os.fdopen(fd,"wb") as stream:
            _append(stream,dict(event="start",**report))
            for model in ("compact","dino"):
                for fold in range(3):
                    attempt = _run_one(model,fold,assets,image,monitor,deadline=started+1800,cancel=cancel)
                    report["attempts"].append(attempt)
                    _append(stream,dict(event="attempt",**attempt))
                    if not attempt["complete"]:
                        report["elapsed_seconds"] = time.monotonic()-started
                        _append(stream,dict(event="stop",**report))
                        return report
            report["complete"] = True
            report["elapsed_seconds"] = time.monotonic()-started
            report["encoder_views"] = dict(compact=30,dino=3)
            _append(stream,dict(event="complete",**report))
            return report
    except OSError as exc:
        raise CollectionError("smoke report failed; do not retry loads") from exc


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository-root",required=True)
    parser.add_argument("--asset-root",required=True)
    parser.add_argument("--report",required=True)
    args = parser.parse_args()
    result = run_smoke(args.repository_root,args.asset_root,args.report)
    print("complete" if result["complete"] else "stopped: preserve report, no retry")
    return 0 if result["complete"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
