"""Saved Context Trial admission and HTTP behavior; never execute a model."""
import builtins
import hashlib
import http.client
import importlib
import importlib.util
import json
import os
from pathlib import Path
import struct
import zlib

import pytest

ROOT = Path(__file__).resolve().parents[3]
RUN = ROOT / "outputs/context_trial/20261023/run12"


def api():
    name = "leaflab.app.context_demo"
    assert importlib.util.find_spec(name), "Saved Context Trial service is missing"
    return importlib.import_module(name)


def test_exact_saved_cases_class_scores_and_no_new_inference(monkeypatch):
    original = builtins.__import__
    def guarded(name, *args, **kwargs):
        assert name.split(".")[0] not in {"torch", "torchvision", "transformers", "numpy"}
        return original(name, *args, **kwargs)
    monkeypatch.setattr(builtins, "__import__", guarded)
    value = api().ContextTrialService(ROOT).read()
    assert value["schema"] == "leaflab_context_demo_v1"
    assert value["origin"] == "saved" and value["live_inference"] is False
    assert value["default_case_id"] == "05"
    assert [r["id"] for r in value["cases"]] == [f"{i:02}" for i in range(1, 13)]
    assert len({r["image_id"] for r in value["cases"]}) == len({r["group_id"] for r in value["cases"]}) == 12
    rows = [json.loads(line) for line in (RUN / "scores.jsonl").read_text().splitlines()]
    index = {(r["image_id"], r["condition"]): r for r in rows}
    for case in value["cases"]:
        for condition, item in case["conditions"].items():
            row = index[case["image_id"], condition]
            assert item["probabilities"] == row["probabilities"]
            assert item["predicted_label"] == row["predicted_label"]
            assert item["input_sha256"] == row["input_sha256"]
            assert item["image_url"] == f"/api/context-trial/images/{case['id']}/{condition}.png"
    assert value["summary"]["correct_by_condition"] == dict(original=12, light=12, dark=12)
    assert value["summary"]["label_flips"] == 0
    assert value["model"]["id"] == "tomato_compact:cross_source:20260926"


def test_all_thirty_six_displayed_pngs_match_actual_scored_inputs():
    service = api().ContextTrialService(ROOT)
    for case in service.read()["cases"]:
        for condition, item in case["conditions"].items():
            status, raw, mime, _ = service.handle("GET", item["image_url"], {}, None)
            assert status == 200 and mime == "image/png"
            assert hashlib.sha256(raw).hexdigest() == item["input_sha256"]


@pytest.mark.parametrize("name", ["cohort.json", "outlines.json", "summary.json", "scores.jsonl", "scores.csv"])
def test_missing_or_changed_saved_source_fails_closed(tmp_path, name):
    module = api()
    for file, digest in module.PINS.items():
        target = tmp_path / module.RESULT_PATH / file
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((RUN / file).read_bytes())
    path = tmp_path / module.RESULT_PATH / name
    path.write_bytes(path.read_bytes() + b"changed")
    with pytest.raises(module.ContextTrialError) as caught:
        module.ContextTrialService(tmp_path).read()
    assert caught.value.status == 503


@pytest.mark.parametrize("method,path,query,body,status", [
    ("POST", "/api/context-trial", {}, {}, 405),
    ("GET", "/api/context-trial", {"path": "/private"}, None, 400),
    ("GET", "/api/context-trial", {}, {}, 400),
    ("GET", "/api/context-trial/images/../dark.png", {}, None, 404),
    ("GET", "/api/context-trial/images/13/dark.png", {}, None, 404),
    ("GET", "/api/context-trial/images/05/other.png", {}, None, 404),
    ("GET", "/api/context-trial/export", {"format": "html"}, None, 400),
])
def test_closed_read_only_interface(method, path, query, body, status):
    module = api()
    with pytest.raises(module.ContextTrialError) as caught:
        module.ContextTrialService(ROOT).handle(method, path, query, body)
    assert caught.value.status == status


def test_exports_retain_original_exact_csv_and_json_records():
    service = api().ContextTrialService(ROOT)
    status, raw, mime, extra = service.handle("GET", "/api/context-trial/export", {"format": "csv"}, None)
    assert status == 200 and raw == (RUN / "scores.csv").read_bytes()
    assert mime.startswith("text/csv") and "attachment" in extra["Content-Disposition"]
    status, value, mime, _ = service.handle("GET", "/api/context-trial/export", {"format": "json"}, None)
    assert status == 200 and len(value["records"]) == 36
    assert value["summary"] == json.loads((RUN / "summary.json").read_text())
    assert mime == "application/json" and value["live_inference"] is False


def test_image_original_missing_is_unavailable_not_a_replacement(tmp_path):
    module = api()
    for name in module.PINS:
        target = tmp_path / module.RESULT_PATH / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((RUN / name).read_bytes())
    with pytest.raises(module.ContextTrialError) as caught:
        module.ContextTrialService(tmp_path).handle("GET", "/api/context-trial/images/05/dark.png", {}, None)
    assert caught.value.status == 503


def test_context_http_auth_and_read_only(tmp_path):
    from test_app_server import running, request, login
    with running(tmp_path) as (server, _):
        server.context_trial_service = api().ContextTrialService(ROOT)
        assert request(server, "/api/context-trial")[0] == 401
        cookie = login(server)
        status, _, raw = request(server, "/api/context-trial", cookie=cookie)
        assert status == 200 and json.loads(raw)["origin"] == "saved"
        assert request(server, "/api/context-trial?format=csv", cookie=cookie)[0] == 400
        assert request(server, "/api/context-trial", "POST", {}, cookie=cookie)[0] == 405
        assert request(server, "/api/context-trial/images/05/dark.png", cookie=cookie)[0] == 200
        assert request(server, "/api/context-trial", cookie=cookie, host="evil.example")[0] == 403


def test_contact_launcher_does_not_reuse_the_previous_backend_session():
    script = (ROOT / "apps/contact/Launch CONTACT.command").read_text()
    assert 'export LEAF_WORKSPACE="${CONTACT_WORKSPACE:-$HOME/.local/share/leaflab/contact-team-demo}"' in script
    assert 'export LEAF_PYTHON="${LEAF_PYTHON:-$CONTACT_ROOT/.venv/bin/python}"' in script
    assert 'export LEAFLAB_CONTACT_BUILD_ROOT="${LEAFLAB_CONTACT_BUILD_ROOT:-$CONTACT_ROOT/src/leaflab/web/contact}"' in script
    assert 'LeafLab-Pinned-Original-A078-20261024' not in script
    assert 'LeafLab-Experiment-Studio-A075-20261024' not in script
    assert 'Application Support/LeafLab-CONTACT-20261024}' not in script
    assert all(command not in script for command in ('kill ', 'rm -', '--restore'))


def test_context_http_rejects_foreign_origin_and_get_body(tmp_path):
    from test_app_server import running, login
    with running(tmp_path) as (server, _):
        server.context_trial_service = api().ContextTrialService(ROOT)
        cookie = login(server)
        for origin, body, expected in [("http://evil.example", None, 403),
                                       (f"http://127.0.0.1:{server.server_port}", "{}", 400)]:
            connection = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=5)
            connection.request("GET", "/api/context-trial", body=body,
                               headers={"Cookie": cookie, "Origin": origin})
            response = connection.getresponse()
            assert response.status == expected
            response.read()
            connection.close()


def generated_context_png(width=256, height=256):
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    pixels = (b"\0" + b"\0\x80\0" * width) * height
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", zlib.compress(pixels)) + chunk(b"IEND", b"")


@pytest.fixture
def context_sidecar_fixture(tmp_path, monkeypatch):
    """Complete generated admission records; no canonical photograph is read."""
    module = api()
    payload = generated_context_png()
    digest = hashlib.sha256(payload).hexdigest()
    cohort, outlines, rows = [], [], []
    model = dict(id="tomato_compact:cross_source:20260926")
    runtime = dict(device="generated-test-only")
    for n in range(12):
        label = module.LABELS[n // 4]
        case = dict(image_id=f"generated-{n}", group_id=f"group-{n}", label_id=label, split="generated",
                    original=dict(path=f"generated/{n}.jpg", sha256="a" * 64, width=256, height=256))
        cohort.append(case)
        outlines.append(dict(image_id=case["image_id"], original_sha256="a" * 64, reviewed=True,
                             polygon=[[0, 0], [255, 0], [255, 255]]))
        for condition in module.CONDITIONS:
            rows.append(dict(image_id=case["image_id"], group_id=case["group_id"], label_id=label, split="generated",
                             condition=condition, model=model, runtime=runtime, correct=True, predicted_label=label,
                             execution=dict(student_forward_calls=1, teacher_forward_calls=0, controller_calls=0),
                             probabilities=[int(x == label) for x in module.LABELS], input_sha256=digest,
                             foreground_rgb_sha256="b" * 64, mask_sha256="c" * 64, rgb_sha256="d" * 64,
                             total_pixels=256 * 256, foreground_pixels=256 * 256, request_id=f"generated-{n}-{condition}", seconds=0))
    raw = {"cohort.json": json.dumps(dict(records=cohort)).encode(), "outlines.json": json.dumps(dict(records=outlines)).encode(),
           "scores.jsonl": b"\n".join(json.dumps(row).encode() for row in rows), "scores.csv": b"generated fixture only\n"}
    summary = dict(actual=True, complete=True, model_calls=36, student_forward_calls=36, teacher_forward_calls=0,
                   controller_calls=0, training=False, gpu_rental=False, model=model, runtime=runtime,
                   cohort_sha256=hashlib.sha256(raw["cohort.json"]).hexdigest(),
                   outlines_sha256=hashlib.sha256(raw["outlines.json"]).hexdigest(), elapsed_seconds=0,
                   conditions={c: dict(correct=12) for c in module.CONDITIONS}, limitations=["Generated fixture, not research evidence."])
    raw["summary.json"] = json.dumps(summary).encode()
    for name, data in raw.items():
        path = tmp_path / module.RESULT_PATH / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    monkeypatch.setattr(module, "PINS", {name: hashlib.sha256(data).hexdigest() for name, data in raw.items()})
    service = module.ContextTrialService(tmp_path)
    assert service.read()["status"] == "complete", "Generated source admission must succeed before testing sidecar failures"
    return module, service, payload, rows


def block_context_image_imports(monkeypatch):
    original = builtins.__import__
    def guarded(name, *args, **kwargs):
        assert name.split(".")[0] not in {"PIL", "torch", "torchvision", "transformers", "numpy"}, "A preferred saved PNG must not invoke an image/model runtime"
        return original(name, *args, **kwargs)
    monkeypatch.setattr(builtins, "__import__", guarded)


def test_context_sidecar_all_thirty_six_inputs_work_without_pillow(context_sidecar_fixture, tmp_path, monkeypatch):
    module, service, payload, _ = context_sidecar_fixture
    block_context_image_imports(monkeypatch)
    for n in range(1, 13):
        for condition in module.CONDITIONS:
            path = tmp_path / "outputs/team_demo/context_inputs" / f"{n:02}-{condition}.png"
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(payload)
            status, raw, mime, _ = service.handle("GET", f"/api/context-trial/images/{n:02}/{condition}.png", {}, None)
            assert (status, raw, mime) == (200, payload, "image/png")


def test_context_sidecar_absent_reaches_existing_reconstruction(context_sidecar_fixture, monkeypatch):
    module, service, _, _ = context_sidecar_fixture
    imported = []
    original = builtins.__import__
    def missing_pillow(name, *args, **kwargs):
        if name == "PIL":
            imported.append(name)
            raise ImportError("Generated test: Pillow unavailable")
        return original(name, *args, **kwargs)
    monkeypatch.setattr(builtins, "__import__", missing_pillow)
    with pytest.raises(module.ContextTrialError) as caught:
        service.handle("GET", "/api/context-trial/images/01/original.png", {}, None)
    assert imported == ["PIL"] and caught.value.status == 503


@pytest.mark.parametrize("kind", ["corrupt", "oversized", "symlink", "dangling", "directory", "fifo"])
def test_context_sidecar_present_invalid_never_reconstructs(context_sidecar_fixture, tmp_path, monkeypatch, kind):
    module, service, payload, _ = context_sidecar_fixture
    path = tmp_path / "outputs/team_demo/context_inputs/01-original.png"
    path.parent.mkdir(parents=True, exist_ok=True)
    if kind == "corrupt":
        path.write_bytes(payload[:-1] + b"X")
    elif kind == "oversized":
        # Sparse generated file; the bounded reader must reject before reading it.
        with path.open("wb") as stream:
            stream.truncate(1024 * 1024 + 1)
    elif kind in ("symlink", "dangling"):
        target = tmp_path / "linked.png"
        if kind == "symlink":
            target.write_bytes(payload)
        path.symlink_to(target)
    elif kind == "directory":
        path.mkdir()
    else:
        os.mkfifo(path)
    block_context_image_imports(monkeypatch)
    with pytest.raises(module.ContextTrialError) as caught:
        service.handle("GET", "/api/context-trial/images/01/original.png", {}, None)
    assert caught.value.status == 503


@pytest.mark.parametrize("payload", [b"not a PNG", generated_context_png(1, 256)])
def test_context_sidecar_requires_png_geometry_even_with_matching_saved_digest(context_sidecar_fixture, tmp_path, monkeypatch, payload):
    module, service, _, _ = context_sidecar_fixture
    path = tmp_path / "outputs/team_demo/context_inputs/01-original.png"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(payload)
    scores = tmp_path / module.RESULT_PATH / "scores.jsonl"
    rows = [json.loads(line) for line in scores.read_bytes().splitlines()]
    rows[0]["input_sha256"] = hashlib.sha256(payload).hexdigest()
    scores.write_bytes(b"\n".join(json.dumps(row).encode() for row in rows))
    monkeypatch.setitem(module.PINS, "scores.jsonl", hashlib.sha256(scores.read_bytes()).hexdigest())
    block_context_image_imports(monkeypatch)
    with pytest.raises(module.ContextTrialError):
        service.handle("GET", "/api/context-trial/images/01/original.png", {}, None)


def test_context_sidecar_never_bypasses_pinned_metadata(context_sidecar_fixture, tmp_path, monkeypatch):
    module, service, payload, _ = context_sidecar_fixture
    path = tmp_path / "outputs/team_demo/context_inputs/01-original.png"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(payload)
    (tmp_path / module.RESULT_PATH / "summary.json").write_bytes(b"{}")
    block_context_image_imports(monkeypatch)
    with pytest.raises(module.ContextTrialError):
        service.handle("GET", "/api/context-trial/images/01/original.png", {}, None)
