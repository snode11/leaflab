"""Generated process ownership/recovery only; no real inference or HTTP provider."""
import base64
import copy
import json
import os
import time

import pytest

from test_demo_service import generated_readiness, generated_validate
from test_flower_guide import generated_pair, guide, runtime

PREFIX = "/api/demo/flower-guides"


def ready(root):
    return dict(schema="leaflab_flower_guide_readiness_v1", ready=True,
                reason="Generated metadata only; native inference not run",
                models={arm: runtime().assets.model_identity("flowers", flower_arm=arm) for arm in ("A", "B")})


def paired(root, raw, request_id):
    value = generated_pair(raw, request_id)
    for result in value["models"].values(): result["runtime"]["worker_pid"] = os.getpid()
    return value


def slow(root, raw, request_id):
    time.sleep(20)
    return paired(root, raw, request_id)


def bad(root, raw, request_id):
    value = paired(root, raw, request_id)
    value["models"]["A"]["request_id"] = "f" * 32
    return value


def fail(root, raw, request_id):
    raise RuntimeError("/private/model/credential-details must never leak")


def service(root, predictor=paired, **kwargs):
    guide()
    from leaflab.app.demo import DemoRecognitionService
    return DemoRecognitionService(root, readiness_provider=generated_readiness,
        validator=generated_validate, flower_guide_predictor=predictor,
        flower_guide_readiness_provider=ready, **kwargs)


def body(identifier="a" * 32, raw=b"generated input"):
    return dict(command_id=identifier, data_base64=base64.b64encode(raw).decode())


def terminal(s, identifier="a" * 32):
    until = time.monotonic() + 8
    while time.monotonic() < until:
        value = s.handle("GET", PREFIX + "/" + identifier, {}, None)[1]
        if value["status"] in ("completed", "failed"): return value
        time.sleep(.01)
    pytest.fail("Generated paired worker did not reach bounded closure")


def test_readiness_and_idempotent_recovery_share_one_owned_child(tmp_path):
    s = service(tmp_path)
    try:
        status, value, _, _ = s.handle("GET", PREFIX + "/readiness", {}, None)
        assert status == 200 and value["ready"] is True and s.jobs == {} and s._process is None
        status, queued, _, _ = s.handle("POST", PREFIX, {}, body())
        assert status == 202 and queued == dict(id="a" * 32, task_id="flowers", status="queued")
        completed = terminal(s)
        assert completed["status"] == "completed"
        assert all(value["runtime"]["worker_pid"] != os.getpid() for value in completed["result"]["models"].values())
        assert s.handle("POST", PREFIX, {}, body())[1] == completed
        assert s.handle("GET", PREFIX + "/" + "a" * 32, {}, None)[1] == completed
        assert len(s.jobs) == 1 and "_flower_guide" not in completed and "input_sha256" not in completed
        copy_of_result = copy.deepcopy(completed)
        completed["result"]["models"]["A"]["model"]["id"] = "changed caller copy"
        assert s.handle("GET", PREFIX + "/" + "a" * 32, {}, None)[1] == copy_of_result
    finally: assert s.shutdown() is True


@pytest.mark.parametrize("extra", [{"task_id": "flowers"}, {"model": "/tmp/x"}, {"truth": 1}, {"seed": 17}])
def test_paired_post_is_closed_photo_and_command_only(tmp_path, extra):
    from leaflab.app.server import RequestError
    s = service(tmp_path)
    try:
        with pytest.raises(RequestError): s.handle("POST", PREFIX, {}, dict(body(), **extra))
        assert s.jobs == {} and s._process is None
    finally: s.shutdown()


def test_pair_identifier_is_bound_to_photo_and_route_and_not_visible_as_old_job(tmp_path):
    from leaflab.app.server import RequestError
    s = service(tmp_path)
    try:
        s.handle("POST", PREFIX, {}, body())
        terminal(s)
        attempts = [("POST", PREFIX, body(raw=b"other")),
                    ("POST", "/api/demo/jobs", dict(body(), task_id="flowers")),
                    ("POST", "/api/demo/tomato-experiments", dict(body(), region=None))]
        for method, path, data in attempts:
            with pytest.raises(RequestError) as caught: s.handle(method, path, {}, data)
            assert caught.value.status == 409
        with pytest.raises(RequestError) as caught: s.handle("GET", "/api/demo/jobs/" + "a" * 32, {}, None)
        assert caught.value.status == 404
    finally: s.shutdown()


def test_active_pair_blocks_old_flows_and_shutdown_reaps_it(tmp_path):
    from leaflab.app.server import RequestError
    s = service(tmp_path, slow)
    s.handle("POST", PREFIX, {}, body())
    for path, data in [("/api/demo/jobs", dict(body("b" * 32), task_id="tomato")),
                       ("/api/demo/tomato-experiments", dict(body("c" * 32), region=None))]:
        with pytest.raises(RequestError) as caught: s.handle("POST", path, {}, data)
        assert caught.value.status == 409
    assert s.shutdown() is True and s._process is None
    assert terminal(s)["status"] == "failed"


@pytest.mark.parametrize("predictor", [bad, fail, slow])
def test_bad_failed_or_timed_out_pair_never_falls_back_or_resends(tmp_path, predictor):
    s = service(tmp_path, predictor, worker_timeout=.3 if predictor is slow else 5)
    try:
        s.handle("POST", PREFIX, {}, body())
        value = terminal(s)
        assert value["status"] == "failed" and "result" not in value and not s._active
        assert "private" not in json.dumps(value) and "credential" not in json.dumps(value)
        assert s.handle("POST", PREFIX, {}, body())[1] == value and len(s.jobs) == 1
    finally: assert s.shutdown() is True


def test_unavailable_pair_or_full_shared_session_never_launches(tmp_path):
    from leaflab.app.server import RequestError
    s = service(tmp_path)
    try:
        s._flower_guide_readiness_provider = lambda root: dict(ready(root), ready=False)
        with pytest.raises(RequestError) as caught: s.handle("POST", PREFIX, {}, body())
        assert caught.value.status == 503 and s.jobs == {}
        s._flower_guide_readiness_provider = ready
        s.jobs.update({f"{i:032x}": {"status": "failed"} for i in range(16)})
        with pytest.raises(RequestError) as caught: s.handle("POST", PREFIX, {}, body())
        assert caught.value.status == 409 and s._process is None
    finally: s.shutdown()
