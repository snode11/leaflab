"""Sequential, pinned A17/B17 Flowers recognition; no teacher or saved fallback.

Readiness/validation are metadata-only. Only the existing owned child invokes
predict_flower_guide, which reuses the original single-forward implementation.
"""
import hashlib
import math
import time

from . import assets, runtime


def flower_guide_readiness(root):
    models = {arm: assets.model_identity("flowers", flower_arm=arm) for arm in ("A", "B")}
    try:
        for arm in models:
            assets.admit(root, "flowers", verify_weights=False, flower_arm=arm)
        ready = True
    except assets.DemoError:
        ready = False
    return dict(schema="leaflab_flower_guide_readiness_v1", ready=ready, models=models,
        reason="Pinned A17/B17 presence/source checked; weight admission and CPU inference not run."
               if ready else "Both pinned local Flowers A17/B17 assets are required; no substitution.")


def predict_flower_guide(root, raw: bytes, request_id: str) -> dict:
    assets.require(type(raw) is bytes and 0 < len(raw) <= runtime.MAX_INPUT
                   and type(request_id) is str and runtime.REQUEST.fullmatch(request_id),
                   "Invalid paired Flowers input/request.")
    started = time.perf_counter()
    # Identical immutable bytes and request identity; no shared mutable model,
    # controller, inference cache or teacher. Each arm performs its own forward.
    a = runtime.predict_demo(root, "flowers", raw, request_id, flower_arm="A")
    after_a = time.perf_counter()
    b = runtime.predict_demo(root, "flowers", raw, request_id, flower_arm="B")
    after_b = time.perf_counter()
    value = dict(schema="leaflab_flower_guide_v1", origin="live_inference",
        request_id=request_id, task_id="flowers", input=dict(a["input"]), models=dict(A=a, B=b),
        execution=dict(student_forward_calls=2, teacher_forward_calls=0, controller_calls=0),
        timing=dict(total_seconds=after_b - started, a_seconds=after_a - started,
                    b_seconds=after_b - after_a,
                    scope="Sequential pinned A/B admission, decode, model load, preprocessing, forward and rendering; excludes pair validation, worker startup and HTTP/UI."))
    validate_flower_guide(value, request_id, hashlib.sha256(raw).hexdigest())
    return value


def validate_flower_guide(result, request_id, input_sha256) -> None:
    """Closed parent-side identity/output checks, without any ML/image imports."""
    require = assets.require
    try:
        require(type(result) is dict and set(result) == {"schema", "origin", "request_id", "task_id",
                "input", "models", "execution", "timing"}
                and result["schema"] == "leaflab_flower_guide_v1" and result["origin"] == "live_inference"
                and result["request_id"] == request_id and result["task_id"] == "flowers",
                "Closed live Flowers guide required.")
        models = result["models"]
        require(type(models) is dict and set(models) == {"A", "B"}, "Both exact Flowers arms required.")
        for arm in ("A", "B"):
            runtime.validate_demo_result(models[arm], "flowers", request_id, input_sha256, flower_arm=arm)
        require(result["input"] == models["A"]["input"] == models["B"]["input"],
                "Paired input bytes/geometry differ.")
        require(models["A"]["views"] == models["B"]["views"], "Paired original preprocessing captures differ.")
        require(result["execution"] == dict(student_forward_calls=2, teacher_forward_calls=0, controller_calls=0)
                and all(type(n) is int for n in result["execution"].values()), "Paired execution differs.")
        timing = result["timing"]
        require(type(timing) is dict and set(timing) == {"total_seconds", "a_seconds", "b_seconds", "scope"}
                and type(timing["scope"]) is str and 0 < len(timing["scope"]) <= 300
                and all(type(timing[k]) in (int, float) and math.isfinite(timing[k]) and timing[k] >= 0
                        for k in ("total_seconds", "a_seconds", "b_seconds"))
                and timing["total_seconds"] + 1e-9 >= timing["a_seconds"] + timing["b_seconds"],
                "Measured sequential timing required.")
    except assets.DemoError:
        raise
    except (ValueError, TypeError, KeyError, AttributeError, OverflowError) as error:
        raise assets.DemoError("Invalid or mismatched paired Flowers result.") from error
