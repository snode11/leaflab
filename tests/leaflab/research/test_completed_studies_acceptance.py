"""A-049 independent HTTP acceptance: saved JSON, generated faults, no ML.

The baseline is a byte-identical copy of the retained register, not fabricated
scientific data. All mutation targets and application storage live under tmp_path.
"""
from contextlib import contextmanager
import builtins
import copy
import csv
import hashlib
import http.client
import importlib
import importlib.util
import io
import json
from pathlib import Path
import socket
import subprocess
import sys
import threading
import tomllib
from unittest.mock import patch

import pytest

ROOT = Path(__file__).resolve().parents[3]
REGISTER = Path("docs/finishing/2026-10-20/evidence-register.json")
STUDIES = ("tomato_case", "flowers_fixed", "flowers_adaptive")


def retained_bytes():
    return (ROOT / REGISTER).read_bytes()


def retained_register():
    return json.loads(retained_bytes())


def study(document, name):
    return next(row for row in document["studies"] if row["id"] == name)


def encode(document):
    return json.dumps(document, allow_nan=False, ensure_ascii=False).encode()


def forbidden_predictor(*args, **kwargs):
    raise AssertionError("Saved browsing/export or rejected task must never call a predictor")


@contextmanager
def running(tmp_path, *, raw=None, inference="offline"):
    from leaflab.app.recognition import RecognitionService
    from leaflab.app.server import make_server
    from leaflab.storage import Store

    legacy = tmp_path / "legacy"
    target = legacy / REGISTER
    target.parent.mkdir(parents=True)
    target.write_bytes(retained_bytes() if raw is None else raw)
    store = Store(tmp_path / "workspace", min_free_bytes=0)
    server = make_server(store, legacy, port=0)
    state = "available" if inference == "busy" else inference
    calls = []
    def predictor(*args, **kwargs):
        calls.append((args, kwargs))
        return forbidden_predictor(*args, **kwargs)
    server.recognition_service = RecognitionService(predict=predictor, backend_status=state)
    server.recognition_service.active = inference == "busy"
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    connect = socket.socket.connect
    original_import = builtins.__import__
    def only_loopback(sock, address):
        assert address == ("127.0.0.1", server.server_port), "Unexpected external connection"
        return connect(sock, address)
    def metadata_import(name, *args, **kwargs):
        assert name.split(".")[0] not in {
            "torch", "torchvision", "transformers", "numpy", "PIL", "faiss", "open_clip"}, name
        return original_import(name, *args, **kwargs)
    try:
        with patch.object(socket.socket, "connect", only_loopback), patch.object(builtins, "__import__", metadata_import):
            yield server, target
    finally:
        server.shutdown()
        thread.join(timeout=5)
        server.server_close()
        assert not thread.is_alive()
        assert not calls, "Predictor was invoked, even if its error was caught"


def test_completed_service_import_is_metadata_only_in_fresh_process():
    code = """
import builtins, importlib.util, sys
name = 'leaflab.studies.completed'
assert importlib.util.find_spec(name) is not None, 'Completed-study service is absent'
original = builtins.__import__
def guard(name, *args, **kwargs):
    assert name.split('.')[0] not in {'torch','torchvision','transformers','numpy','PIL','faiss','open_clip'}, name
    return original(name, *args, **kwargs)
builtins.__import__ = guard
import leaflab.studies.completed
assert not {'torch','torchvision','transformers','numpy','PIL','faiss','open_clip'} & set(sys.modules)
"""
    result = subprocess.run([sys.executable, "-B", "-c", code],
                            capture_output=True, text=True, timeout=15)
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize("name,mime", [
    ("completed-studies.mjs", "text/javascript"), ("completed-studies.css", "text/css")])
def test_completed_static_assets_are_served_with_local_source_bytes(tmp_path, name, mime):
    with running(tmp_path) as (server, _):
        status, headers, raw = request(server, "/" + name, authenticated=False)
        assert status == 200, raw
        assert headers["Content-Type"].startswith(mime)
        assert raw == (ROOT / "src/leaflab/web" / name).read_bytes()


def test_offline_package_discovery_includes_new_module_and_web_assets_without_installing():
    from setuptools import Distribution, find_packages
    from setuptools.command.build_py import build_py

    metadata = tomllib.loads((ROOT / "pyproject.toml").read_text())
    assert metadata["project"]["dependencies"] == []
    assert "leaflab.studies" in find_packages(where=str(ROOT / "src"), include=["leaflab*"])
    assert (ROOT / "src/leaflab/studies/completed.py").is_file()
    # Ask the existing packager for its explicit package-data membership only.
    # No pip, dependency resolution, build tree, wheel installation or image read.
    distribution = Distribution({
        "package_data": metadata["tool"]["setuptools"]["package-data"],
        "packages": ["leaflab"], "package_dir": {"": str(ROOT / "src")},
        "include_package_data": False})
    command = build_py(distribution)
    command.finalize_options()
    included = {Path(source, name).resolve()
                for _, source, _, names in command.get_data_files_without_manifest()
                for name in names}
    for name in ("completed-studies.mjs", "completed-studies.css"):
        assert ROOT / "src/leaflab/web" / name in included


def request(server, path, *, method="GET", body=None, authenticated=True,
            host=None, origin=None):
    connection = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=5)
    headers = {}
    if authenticated:
        headers["Cookie"] = f"leaflab_session_{server.server_port}={server.cookie_token}"
    if host:
        headers["Host"] = host
    headers["Origin"] = origin or f"http://127.0.0.1:{server.server_port}"
    if body is not None:
        headers["Content-Type"] = "application/json"
        body = encode(body)
    try:
        connection.request(method, path, body=body, headers=headers)
        response = connection.getresponse()
        return response.status, dict(response.getheaders()), response.read()
    finally:
        connection.close()


def assert_unavailable(result):
    status, _, raw = result
    assert status in (400, 503), (status, raw)
    value = json.loads(raw)
    assert value.get("status") != "complete"
    assert "register" not in value, "Corrupt evidence must not become a fallback register"


@pytest.mark.parametrize("inference", ["offline", "busy", "inference_failed"])
def test_saved_panels_preserve_exact_register_while_inference_unavailable(tmp_path, inference):
    with running(tmp_path, inference=inference) as (server, target):
        original = target.read_bytes()
        status, headers, raw = request(server, "/api/completed-studies")
        assert status == 200, raw
        envelope = json.loads(raw)
        assert envelope["schema"] == "leaflab_completed_studies_v1"
        assert envelope["status"] == "complete" and envelope["evidence_kind"] == "retained"
        assert envelope["live_inference"] is False and envelope["pooled_leaderboard"] is False
        assert envelope["source"] == {
            "path": REGISTER.as_posix(), "bytes": len(original),
            "sha256": hashlib.sha256(original).hexdigest()}
        assert envelope["register"] == retained_register()
        assert envelope["register"]["app_imported"] is False
        assert headers["Cache-Control"] == "no-store"
        assert target.read_bytes() == original


@pytest.mark.parametrize("selected", ["all", *STUDIES])
def test_json_exports_are_exact_separate_source_preserving_views(tmp_path, selected):
    with running(tmp_path, inference="busy") as (server, target):
        status, headers, raw = request(
            server, f"/api/completed-studies/export?format=json&study={selected}")
        assert status == 200, raw
        value = json.loads(raw)
        source = retained_register()
        expected = source["studies"] if selected == "all" else [study(source, selected)]
        assert value["register"]["studies"] == expected
        assert {k: v for k, v in value["register"].items() if k != "studies"} == {
            k: v for k, v in source.items() if k != "studies"}
        assert value["source"]["sha256"] == hashlib.sha256(target.read_bytes()).hexdigest()
        assert value["live_inference"] is False
        assert value["export_selection"] == {"study": selected, "format": "json"}
        assert "attachment" in headers["Content-Disposition"]
        assert headers["Content-Type"].startswith("application/json")


def column(names, *alternatives):
    found = set(names) & set(alternatives)
    assert len(found) == 1, f"Need one labeled {alternatives} column, got {names}"
    return found.pop()


@pytest.mark.parametrize("selected", ["all", *STUDIES])
def test_csv_exports_label_populations_tasks_and_source_without_pooling(tmp_path, selected):
    with running(tmp_path, inference="inference_failed") as (server, target):
        status, headers, raw = request(
            server, f"/api/completed-studies/export?format=csv&study={selected}")
        assert status == 200, raw
        reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))
        rows = list(reader)
        names = reader.fieldnames
        assert names and len(names) == len(set(names)) and rows
        assert all(None not in row and all(value is not None for value in row.values()) for row in rows)
        sid = column(names, "study", "study_id")
        task = column(names, "task", "task_id")
        population = column(names, "population", "population_id")
        kind = column(names, "row_type", "type")
        study_rows = [row for row in rows if row[sid]]
        assert {row[sid] for row in study_rows} == (set(STUDIES) if selected == "all" else {selected})
        assert all(row[kind] == "provenance" for row in rows if not row[sid])
        assert all(row[kind] for row in rows)
        assert all(row[task] == ("tomato_three_disease" if row[sid] == "tomato_case" else "flowers102") for row in study_rows)
        if selected in ("all", "flowers_fixed"):
            assert {"canonical", "exact_sensitivity", "candidate_sensitivity"} <= {
                row[population] for row in rows if row[sid] == "flowers_fixed"}
        assert hashlib.sha256(target.read_bytes()).hexdigest() in raw.decode()
        assert "attachment" in headers["Content-Disposition"]
        assert headers["Content-Type"].startswith("text/csv")


def test_fixed_relative_c_and_adaptive_cubic_c_never_collide(tmp_path):
    with running(tmp_path) as (server, _):
        status, _, raw = request(server, "/api/completed-studies")
        assert status == 200, raw
        register = json.loads(raw)["register"]
        fixed, adaptive = (study(register, key) for key in STUDIES[1:])
        assert fixed["arms"]["C"] == {"id": "flowers_fixed:C", "condition": "relative"}
        assert adaptive["arms"]["C"] == {"id": "flowers_adaptive:C", "condition": "cubic"}
        assert {key: row["images"] for key, row in fixed["populations"].items()} == {
            "canonical": 6149, "exact_sensitivity": 6145, "candidate_sensitivity": 6111}
        assert adaptive["population"]["images"] == 1020
        assert adaptive["population"]["classes"] == 102
        assert study(register, "tomato_case")["population"]["classes"] == 3
        assert adaptive["gates"]["all_hurdles_passed"] is False
        assert adaptive["gates"]["selection"]["contrasts"]["additive"]["passed"] is True
        assert fixed["decisions"]["C-D"]["directionally_supported"] is False
        assert fixed["populations"]["canonical"]["contrasts"]["C-B"]["macro_interval"]["confidence"] == .9875


@pytest.mark.parametrize("suffix", [
    "?study=flowers_fixed", "?path=/etc/passwd", "?source=generated",
    "/export?format=zip&study=all", "/export?format=json&study=C",
    "/export?format=json&study=all&study=flowers_fixed",
    "/export?format=json&format=csv&study=all",
    "/export?format=json&study=all&path=other.json",
    "/export?format=json&study=", "/export?format=&study=all",
])
def test_unknown_duplicate_and_browser_source_queries_refuse(tmp_path, suffix):
    with running(tmp_path) as (server, _):
        assert request(server, "/api/completed-studies" + suffix)[0] == 400


@pytest.mark.parametrize("path", ["/api/completed-studies", "/api/completed-studies/export?format=json&study=all"])
def test_completed_endpoints_require_session_and_exact_host(tmp_path, path):
    with running(tmp_path) as (server, _):
        assert request(server, path, authenticated=False)[0] == 401
        assert request(server, path, host="evil.example")[0] == 403
        assert request(server, path, method="POST", body={})[0] == 405
        assert request(server, path, method="POST", body={}, origin="https://evil.example")[0] == 403


@pytest.mark.parametrize("raw", [b'{"schema":1,"schema":2}', b'{"x":NaN}',
    b'{"x":Infinity}', b'{"x":1e999}', b'not JSON', b'\xff'])
def test_corrupt_or_nonfinite_source_cannot_be_presented_as_complete(tmp_path, raw):
    with running(tmp_path, raw=raw) as (server, _):
        assert_unavailable(request(server, "/api/completed-studies"))


@pytest.mark.parametrize("fault", ["changed", "missing", "symlink", "parent-symlink"])
def test_pinned_source_is_rechecked_after_success_not_served_from_stale_cache(tmp_path, fault):
    with running(tmp_path) as (server, target):
        assert request(server, "/api/completed-studies")[0] == 200
        if fault == "changed":
            target.write_bytes(target.read_bytes() + b" ")
        elif fault == "missing":
            target.unlink()
        elif fault == "symlink":
            other = target.with_name("other-register.json")
            target.rename(other)
            target.symlink_to(other)
        else:
            parent = target.parent
            moved = parent.with_name("retained-register-dir")
            parent.rename(moved)
            parent.symlink_to(moved, target_is_directory=True)
        assert_unavailable(request(server, "/api/completed-studies"))
        assert_unavailable(request(server, "/api/completed-studies/export?format=json&study=all"))


@pytest.mark.parametrize("fault", [
    "tomato-dimension", "flowers-dimension", "wrong-task", "c-collision",
    "checkpoint-condition", "checkpoint-seed", "negative-size", "source-pin",
])
def test_unpinned_semantic_source_mutations_are_never_silently_imported(tmp_path, fault):
    with running(tmp_path, raw=encode(mutated_register(fault))) as (server, _):
        assert_unavailable(request(server, "/api/completed-studies"))


def mutated_register(fault):
    register = copy.deepcopy(retained_register())
    tomato = study(register, "tomato_case")
    fixed = study(register, "flowers_fixed")
    adaptive = study(register, "flowers_adaptive")
    if fault == "tomato-dimension": tomato["population"]["classes"] = 102
    elif fault == "flowers-dimension": adaptive["population"]["classes"] = 3
    elif fault == "wrong-task": fixed["task"] = "tomato_three_disease"
    elif fault == "c-collision": fixed["arms"]["C"]["id"] = "flowers_adaptive:C"
    elif fault == "checkpoint-condition": fixed["checkpoints"][0]["condition"] = "cubic"
    elif fault == "checkpoint-seed": fixed["checkpoints"][0]["seed"] = 29
    elif fault == "negative-size": fixed["checkpoints"][0]["bytes"] = -1
    elif fault == "source-pin": next(iter(register["sources"].values()))["sha256"] = "not-a-digest"
    elif fault == "duplicate-study": register["studies"].append(copy.deepcopy(tomato))
    elif fault == "bool-count": adaptive["population"]["classes"] = True
    elif fault == "wrong-denominator": adaptive["runs"][0]["metrics"]["images"] = 138
    elif fault == "accuracy-equation": tomato["runs"][0]["metrics"]["accuracy"] = .5
    elif fault == "negative-nll": adaptive["runs"][0]["metrics"]["nll"] = -1
    elif fault == "absolute-checkpoint": fixed["checkpoints"][0]["path"] = "/private/model.pt"
    elif fault == "missing-population": fixed["populations"].pop("exact_sensitivity")
    elif fault == "primary-confidence": fixed["populations"]["canonical"]["contrasts"]["C-B"]["macro_interval"]["confidence"] = .95
    elif fault == "wrong-budget": adaptive["training_budget"]["epochs"] = 20
    elif fault == "cost-bracket":
        matched = adaptive["continuations"][0]["matched"]["nested"]
        matched["next_cost"] = matched["budget"]
    elif fault == "missing-hurdle": adaptive["gates"].pop("measurement")
    elif fault == "false-success": adaptive["gates"]["all_hurdles_passed"] = True
    else: raise AssertionError(f"Unknown generated fault {fault}")
    return register


def completed_api():
    name = "leaflab.studies.completed"
    assert importlib.util.find_spec(name), "Completed-study service is absent"
    return importlib.import_module(name)


def pinned_test_service(tmp_path, raw):
    target = tmp_path / REGISTER
    target.parent.mkdir(parents=True)
    target.write_bytes(raw)
    return completed_api().CompletedStudiesService(
        tmp_path, test_pin=hashlib.sha256(raw).hexdigest())


def test_explicit_matching_test_pin_never_claims_retained_evidence(tmp_path):
    value = pinned_test_service(tmp_path, encode(retained_register())).read()
    assert value["evidence_kind"] == "generated"
    assert value["register"] == retained_register()


@pytest.mark.parametrize("fault", [
    "tomato-dimension", "flowers-dimension", "wrong-task", "c-collision",
    "checkpoint-condition", "checkpoint-seed", "negative-size", "source-pin",
    "duplicate-study", "bool-count", "wrong-denominator", "accuracy-equation",
    "negative-nll", "absolute-checkpoint", "missing-population", "primary-confidence",
    "wrong-budget", "cost-bracket", "missing-hurdle", "false-success",
])
def test_matching_test_pin_does_not_bypass_semantic_authority(tmp_path, fault):
    service = pinned_test_service(tmp_path, encode(mutated_register(fault)))
    with pytest.raises(completed_api().CompletedStudiesError) as caught:
        service.read()
    assert caught.value.status == 503


@pytest.mark.parametrize("raw", [
    b'{"schema":1,"schema":2}', b'{"x":NaN}', b'{"x":Infinity}', b'{"x":1e999}',
    b'{"x":' + b'9' * 5000 + b'}', b'[]', b'null', b'\xff',
])
def test_matching_test_pin_cannot_bypass_strict_json(tmp_path, raw):
    service = pinned_test_service(tmp_path, raw)
    with pytest.raises(completed_api().CompletedStudiesError) as caught:
        service.read()
    assert caught.value.status == 503


@pytest.mark.parametrize("field,value", [
    ("task", "flowers102"), ("task_id", "flowers102"),
    ("checkpoint", "relative-43"), ("checkpoint_path", "/private/model.pt"),
    ("label_ids", list(range(102))), ("model", "flowers_fixed:C"),
])
def test_tomato_api_refuses_task_and_checkpoint_overrides_before_predictor(tmp_path, field, value):
    with running(tmp_path, inference="available") as (server, _):
        body = {"command_id": "a" * 32, "data_base64": "bm90LWFuLWltYWdl", field: value}
        assert request(server, "/api/recognition/jobs", method="POST", body=body)[0] == 400


@pytest.mark.parametrize("inference", ["offline", "inference_failed"])
def test_new_upload_never_substitutes_a_saved_result_when_inference_unavailable(tmp_path, inference):
    with running(tmp_path, inference=inference) as (server, _):
        status, _, raw = request(server, "/api/recognition/jobs", method="POST", body={
            "command_id": "b" * 32, "data_base64": "bm90LWFuLWltYWdl"})
        assert status == 503 and "result" not in json.loads(raw)
        assert server.recognition_service.jobs == {}
