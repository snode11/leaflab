"""Serial spawned worker supervision. Parent reserves, times, cancels and reaps."""
import multiprocessing
import time

from .contracts import (CollectionError, LABELS, TIMING_FIELDS, decode_json, plain, require)
from .journal import unknown_row


def _worker(pipe, spec, factory, dispatch):
    adapter = None
    try:
        start = time.monotonic()
        try:
            adapter = factory(spec)
            pipe.send(("loaded", time.monotonic()-start))
        except Exception:
            pipe.send(("load_failed", time.monotonic()-start))
            return
        while True:
            request = pipe.recv()
            if request is None:
                started = time.monotonic()
                adapter.close()
                pipe.send(("closed", time.monotonic()-started))
                return
            started = time.monotonic()
            timing = {k:None for k in TIMING_FIELDS}
            # Preparation/provenance failures are not observed model failures.
            # Closing this worker lets the parent retain its reserved unknown.
            packet = dispatch(request)
            timing["prepare"] = time.monotonic()-started
            data = packet["data"] if type(packet) is dict else packet
            view = packet.get("view") if type(packet) is dict else None
            predict_started = time.monotonic()
            try:
                output = adapter.predict(data)
            except CollectionError:
                # Adapter contract refusals remain integrity failures, not fallback.
                raise
            except Exception:
                result = dict(status="failed", error_code="prediction_failed",
                    probabilities=None, predicted_label=None, raw_text=None)
            else:
                # Neither malformed output nor send failure is terminal fallback.
                timing["predict"] = time.monotonic()-predict_started
                require(type(output) is dict and set(output) == (
                    {"raw_text"} if spec.model == "qwen" else {"probabilities", "predicted_label"}),
                    "closed worker response")
                if spec.model == "qwen":
                    raw = output["raw_text"]
                    require(type(raw) is str and len(raw.encode("utf-8")) <= 32768,
                            "Qwen raw output bound")
                    label = raw if raw in LABELS else None
                    result = dict(raw_text=raw, probabilities=None, predicted_label=label,
                                  status="valid" if label is not None else "invalid",
                                  error_code=None if label is not None else "invalid_output")
                else:
                    result = dict(output, raw_text=None, status="valid", error_code=None)
            timing["total"] = time.monotonic()-started
            pipe.send(("result", dict(result, view=view, timing=timing)))
    except Exception:
        # No raw exception text crosses the boundary. The existing EOF/reap path
        # records unknown/worker_exit and stops further dispatch; never fallback.
        pass
    finally:
        pipe.close()


def _wait(pipe, process, deadline, clock, cancel):
    while True:
        if cancel():
            return "cancelled", None
        remaining = deadline-clock()
        if remaining <= 0:
            return "timeout", None
        if pipe.poll(min(.05, remaining)):
            try:
                result = pipe.recv()
                require(type(result) is tuple and len(result) == 2, "worker message")
                return result
            except EOFError:
                return "worker_exit", None
        if not process.is_alive():
            return "worker_exit", None


def _reap(process, *, normal=False):
    if normal:
        process.join(timeout=1)
    if process.is_alive():
        process.terminate()
        process.join(timeout=1)
    if process.is_alive():
        process.kill()
        process.join(timeout=1)
    require(not process.is_alive(), "worker could not be reaped")
    process.join()


def run_session(spec, *, dispatch, process_factory, journal, clock=time.monotonic, cancel=lambda:False):
    reserve = journal.reserve_load(spec)
    ctx = multiprocessing.get_context("spawn")
    parent, child = ctx.Pipe()
    process = ctx.Process(target=_worker, args=(child, spec, process_factory, dispatch), daemon=True)
    started = clock()
    global_deadline = journal.started + journal.limits.total_seconds
    load_elapsed = cleanup = None
    load_status, error = "unknown", "worker_exit"
    active = None
    journal.unreaped = True
    try:
        process.start()
        child.close()
        kind, payload = _wait(parent, process, min(global_deadline, started+journal.limits.load_seconds), clock, cancel)
        load_elapsed = clock()-started
        if kind == "loaded":
            load_status, error = "loaded", None
            for key in spec.keys:
                if cancel() or clock() >= global_deadline:
                    load_status, error = "unknown", "cancelled" if cancel() else "timeout"
                    break
                active = journal.reserve_attempt(key, reserve.load_id)
                prediction_started = clock()
                parent.send(key)
                kind, result = _wait(parent, process,
                    min(global_deadline, prediction_started+journal.limits.prediction_seconds), clock, cancel)
                row = unknown_row(journal.admission, journal.run_id, active)
                if kind == "result":
                    require(type(result) is dict and set(result) == {
                        "status", "error_code", "probabilities", "predicted_label", "raw_text", "view", "timing"},
                        "worker result fields")
                    row.update(result)
                    row["timing"]["total"] = clock()-prediction_started
                    journal.finish_attempt(active, row)
                    active = None
                else:
                    row["error_code"] = kind if kind in ("timeout", "cancelled", "worker_exit") else "worker_exit"
                    row["timing"]["total"] = clock()-prediction_started
                    journal.finish_attempt(active, row)
                    active = None
                    load_status, error = "unknown", row["error_code"]
                    break
            if load_status == "loaded":
                parent.send(None)
                kind, payload = _wait(parent, process, min(global_deadline, clock()+1), clock, cancel)
                if kind == "closed":
                    cleanup = payload
                else:
                    load_status, error = "unknown", "worker_exit"
        elif kind == "load_failed":
            load_status, error = "failed", "load_failed"
        else:
            error = kind if kind in ("timeout", "cancelled", "worker_exit") else "worker_exit"
    except (OSError, EOFError, BrokenPipeError):
        load_status, error = "unknown", "worker_exit"
    finally:
        cleanup_started = clock()
        try:
            if process.pid is not None:
                _reap(process, normal=load_status == "loaded")
            journal.unreaped = False
            parent.close()
            child.close()
            if process.pid is not None:
                process.close()
            cleanup = (cleanup or 0) + clock()-cleanup_started
            journal.finish_load(reserve, dict(status=load_status, error_code=error,
                elapsed_seconds=load_elapsed, cleanup_seconds=cleanup, worker_reaped=True))
        except BaseException:
            # Unknown cleanup is not success; caller must not start another worker.
            if journal.unreaped:
                raise CollectionError("unreaped worker requires intervention") from None
            raise
