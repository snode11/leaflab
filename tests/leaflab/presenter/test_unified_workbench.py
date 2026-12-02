"""Generated one-origin source composition; never launch a real user server."""
import copy
from email.message import Message
import hashlib
import http.client
import importlib.util
import json
from pathlib import Path
import sys
import threading
from types import ModuleType, SimpleNamespace

import pytest

from test_app_server import request
from test_presenter_assets import bundle, presenter
from test_contact_static import bundle as contact_bundle


def helper():
    path = Path(__file__).resolve().parents[3] / "tools/presenter/serve_unified_workbench.py"
    assert path.exists(), "Bounded unified-workbench serving helper is missing"
    spec = importlib.util.spec_from_file_location("leaflab_unified_workbench_tool", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def fixture_roots(tmp_path, monkeypatch):
    base, _, _ = bundle(tmp_path, monkeypatch)
    source = tmp_path / "source"
    source.mkdir()
    files = {"index.html": b"<!doctype html><title>Newest unified workbench</title>",
             "app.js": b"import './workbench.mjs';", "workbench.mjs": b"export const ready=true;",
             "workbench.css": b".workbench{color:green}"}
    for name, raw in files.items(): (source / name).write_bytes(raw)
    (source / "tests").mkdir()
    (source / "tests/fixture.test.mjs").write_text("must not ship")
    (source / "assets").mkdir()
    (source / "assets/fixture.png").write_bytes(b"not a real image; never read or copy")
    contact_parent = tmp_path / "research-build"
    contact_parent.mkdir()
    contact, _ = contact_bundle(contact_parent)
    return base, source, contact, tmp_path / "composition.json", files


def prepared(tmp_path, monkeypatch):
    m = helper()
    base, source, contact, output, files = fixture_roots(tmp_path, monkeypatch)
    value = m.prepare_workbench(base, source, contact, output)
    monkeypatch.setenv("LEAFLAB_WORKBENCH_MANIFEST", str(output))
    return m, base, source, contact, output, value, files


def tree_bytes(root):
    return {str(p.relative_to(root)): p.read_bytes() for p in root.rglob("*") if p.is_file()}


def test_prepare_writes_only_small_manifest_and_reads_assets_in_place(tmp_path, monkeypatch):
    m = helper()
    base, source, contact, output, files = fixture_roots(tmp_path, monkeypatch)
    before = [tree_bytes(root) for root in (base, source, contact)]
    value = m.prepare_workbench(base, source, contact, output)
    assert before == [tree_bytes(root) for root in (base, source, contact)]
    assert output.stat().st_size < 64 * 1024 and output.stat().st_mode & 0o077 == 0
    assert value["schema"] == "leaflab_unified_workbench_v1" and value["native_commands"] is False
    assert value["presenter_root"] == str(base) and value["source_root"] == str(source)
    assert value["contact_root"] == str(contact)
    assert {row["path"] for row in value["source_files"]} == {"demo/" + name for name in files}
    assert presenter().read_workbench_manifest(output) == value


def test_source_override_retains_canonical_assets_and_no_changed_source_fallback(tmp_path, monkeypatch):
    _, base, source, _, _, _, files = prepared(tmp_path, monkeypatch)
    m = presenter()
    assert m.read_presenter_asset("/presenter/")[0] == files["index.html"]
    assert m.read_presenter_asset("/presenter/workbench.mjs")[0] == files["workbench.mjs"]
    assert m.read_presenter_asset("/presenter/source.txt")[0] == (base / "demo/source.txt").read_bytes()
    assert m.read_presenter_asset("/docs/guide.md")[0] == (base / "docs/guide.md").read_bytes()
    (source / "index.html").write_text("changed after composition freeze")
    with pytest.raises(m.PresenterAssetError): m.read_presenter_asset("/presenter/")


@pytest.mark.parametrize("fault", ["native", "base_root", "base_sha", "contact_sha", "source_root", "source_symlink", "path", "mime", "duplicate", "size", "total", "extra"])
def test_invalid_or_drifted_composition_cannot_serve_mixed_versions(tmp_path, monkeypatch, fault):
    _, base, source, _, output, value, _ = prepared(tmp_path, monkeypatch)
    value = copy.deepcopy(value)
    if fault == "native": value["native_commands"] = True
    elif fault == "base_root": value["presenter_root"] = str(tmp_path / "other")
    elif fault == "base_sha": value["presenter_manifest_sha256"] = "0" * 64
    elif fault == "contact_sha": value["contact_manifest_sha256"] = "0" * 64
    elif fault == "source_root": value["source_root"] = "relative"
    elif fault == "source_symlink":
        link = tmp_path / "source-link"; link.symlink_to(source, target_is_directory=True)
        value["source_root"] = str(link)
    elif fault == "path": value["source_files"][0]["path"] = "demo/../outside.js"
    elif fault == "mime": value["source_files"][0]["mime"] = "image/png"
    elif fault == "duplicate": value["source_files"].append(copy.deepcopy(value["source_files"][0]))
    elif fault == "size": value["source_files"][0]["bytes"] = True
    elif fault == "total": value["source_bytes"] += 1
    elif fault == "extra": value["upstream_url"] = "http://foreign.invalid"
    output.write_text(json.dumps(value))
    with pytest.raises(presenter().PresenterAssetError): presenter().read_presenter_asset("/presenter/")


def test_prepare_never_replaces_an_existing_file_or_writes_inside_original_roots(tmp_path, monkeypatch):
    m = helper()
    base, source, contact, output, _ = fixture_roots(tmp_path, monkeypatch)
    output.write_bytes(b"original marker")
    with pytest.raises(FileExistsError): m.prepare_workbench(base, source, contact, output)
    assert output.read_bytes() == b"original marker"
    for root in (base, source, contact):
        with pytest.raises(ValueError): m.prepare_workbench(base, source, contact, root / "not-allowed.json")
        assert not (root / "not-allowed.json").exists()


def test_source_symlink_is_not_followed_or_copied(tmp_path, monkeypatch):
    m = helper()
    base, source, contact, output, _ = fixture_roots(tmp_path, monkeypatch)
    (source / "workbench.mjs").unlink()
    (source / "workbench.mjs").symlink_to(source / "app.js")
    with pytest.raises((ValueError, RuntimeError)): m.prepare_workbench(base, source, contact, output)
    assert not output.exists()


@pytest.mark.parametrize("kind", ["symlink_parent", "dot_parent"])
def test_output_alias_cannot_write_into_original_bundle(tmp_path, monkeypatch, kind):
    m = helper()
    base, source, contact, _, _ = fixture_roots(tmp_path, monkeypatch)
    if kind == "symlink_parent":
        parent = tmp_path / "output-alias"; parent.symlink_to(base, target_is_directory=True)
        output = parent / "should-not-exist.json"
    else:
        parent = tmp_path / "elsewhere"; parent.mkdir()
        output = parent / ".." / base.name / "should-not-exist.json"
    with pytest.raises((ValueError, RuntimeError)): m.prepare_workbench(base, source, contact, output)
    assert not (base / "should-not-exist.json").exists(), "an output alias must be refused before writing into the original bundle"


def test_one_origin_entry_research_assets_and_auth_with_no_native_allowance_reset(tmp_path, monkeypatch):
    m, _, _, contact, output, _, files = prepared(tmp_path, monkeypatch)
    import leaflab.app.server as server_module
    monkeypatch.setattr(server_module, "CONTACT_ROOT", contact)
    server = m.make_preview_server(output, tmp_path / "new-readonly-workspace", tmp_path)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        status, headers, raw = request(server, "/presenter/")
        assert status == 200 and raw == files["index.html"]
        cookie = headers["Set-Cookie"].split(";")[0]
        assert request(server, "/contact/?workbench=1")[0] == 200
        assert request(server, "/contact/assets/main.js")[1]["Content-Type"] == "text/javascript; charset=utf-8"
        assert request(server, "/presenter/workbench.mjs")[0] == 200
        assert request(server, "/api/demo/readiness")[0] == 401
        status, _, raw = request(server, "/api/demo/readiness", cookie=cookie)
        assert status == 200 and all(not task["ready"] for task in json.loads(raw)["tasks"])
        status, _, raw = request(server, "/api/demo/flower-guides/readiness", cookie=cookie)
        assert status == 200 and json.loads(raw)["ready"] is False
        assert request(server, "/api/demo/flower-guides", "POST", {}, cookie=cookie)[0] == 503
        assert request(server, "/api/demo/tomato-experiments", "POST", {}, cookie=cookie)[0] == 503
        assert request(server, "/api/cases", "POST", {}, cookie=cookie)[0] == 405
        assert request(server, "/api/backups/import", "POST", {}, cookie=cookie)[0] == 405, "the dispatch-level import route must not bypass read-only policy"
        assert request(server, "/api/demo/flower-guides", "POST", {}, cookie=cookie, origin=False)[0] == 403
        assert request(server, "/presenter/", host="foreign.invalid")[0] == 403
        connection = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=5)
        connection.request("GET", "/api/demo/readiness", headers={"Cookie": cookie, "Origin": "https://foreign.invalid"})
        response = connection.getresponse(); response.read(); connection.close()
        assert response.status == 403, "unavailable readiness must retain the original API Origin boundary"
        assert server.demo_service is None and server.controller._process is None
    finally:
        server.shutdown(); thread.join(timeout=2); server.server_close()


def test_existing_workspace_is_not_reopened_as_a_replacement_native_session(tmp_path, monkeypatch):
    m, _, _, contact, output, _, _ = prepared(tmp_path, monkeypatch)
    import leaflab.app.server as server_module
    monkeypatch.setattr(server_module, "CONTACT_ROOT", contact)
    workspace = tmp_path / "old-workspace"
    workspace.mkdir(); (workspace / "keep.txt").write_text("old owner state")
    with pytest.raises(FileExistsError): m.make_preview_server(output, workspace, tmp_path)
    assert (workspace / "keep.txt").read_text() == "old owner state"


def test_saved_study_public_context_and_catalog_gets_delegate_to_original_handler(tmp_path, monkeypatch):
    m, _, _, contact, output, _, _ = prepared(tmp_path, monkeypatch)
    import leaflab.app.server as server_module
    monkeypatch.setattr(server_module, "CONTACT_ROOT", contact)
    seen = []
    def saved(self, path, query, body):
        seen.append((path, query, body)); self.send(200, {"generated_saved_route": path})
    monkeypatch.setattr(server_module.Handler, "route", saved)
    server = m.make_preview_server(output, tmp_path / "study-preview", tmp_path)
    thread = threading.Thread(target=server.serve_forever, daemon=True); thread.start()
    try:
        cookie = request(server, "/presenter/")[1]["Set-Cookie"].split(";")[0]
        for path in ("/api/studies", "/api/teaching-cases?contrast=b-a", "/api/tomato-review/public/fixture/image",
                     "/api/context-trial/images/fixture/original.png", "/api/research-catalog"):
            assert request(server, path, cookie=cookie)[0] == 200
        assert len(seen) == 5 and seen[1] == ("/api/teaching-cases", {"contrast": "b-a"}, None)
        assert server.demo_service is None
    finally:
        server.shutdown(); thread.join(timeout=2); server.server_close()


def test_only_explicit_contact_workbench_entry_allows_same_origin_framing(tmp_path, monkeypatch):
    m, _, _, contact, output, _, _ = prepared(tmp_path, monkeypatch)
    import leaflab.app.server as server_module
    monkeypatch.setattr(server_module, "CONTACT_ROOT", contact)
    server = m.make_preview_server(output, tmp_path / "embedded-preview", tmp_path)
    thread = threading.Thread(target=server.serve_forever, daemon=True); thread.start()
    try:
        ordinary = request(server, "/contact/")[1]["Content-Security-Policy"]
        assert "frame-ancestors 'none'" in ordinary
        expected = ordinary.replace("frame-ancestors 'none'", "frame-ancestors 'self'")
        for path in ("/contact/?workbench=1", "/contact/index.html?workbench=1"):
            status, headers, _ = request(server, path)
            assert status == 200 and headers["Content-Security-Policy"] == expected
            assert headers["X-Content-Type-Options"] == "nosniff"
        for path in ("/presenter/?workbench=1", "/?workbench=1", "/contact/?workbench=0",
                     "/contact/?workbench=1&workbench=1", "/contact/?workbench=1&extra=yes",
                     "/contact/assets/main.js?workbench=1"):
            assert "frame-ancestors 'none'" in request(server, path)[1]["Content-Security-Policy"]
        connection = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=5)
        connection.request("GET", "/contact/?workbench=1", headers={"Origin": "https://foreign.invalid"})
        response = connection.getresponse(); response.read(); connection.close()
        assert "frame-ancestors 'none'" in response.getheader("Content-Security-Policy")
    finally:
        server.shutdown(); thread.join(timeout=2); server.server_close()


@pytest.mark.parametrize("name,url,mime", [
    ("index.html", "/contact/?workbench=1", "text/html; charset=utf-8"),
    ("assets/main.js", "/contact/assets/main.js", "text/javascript; charset=utf-8"),
])
def test_contact_response_refuses_index_or_js_after_frozen_manifest_drift_without_socket(tmp_path, monkeypatch, name, url, mime):
    m, _, _, contact, output, _, _ = prepared(tmp_path, monkeypatch)
    import leaflab.app.server as app
    import leaflab.storage as storage
    from leaflab.app.contact import read_asset
    monkeypatch.setattr(app, "CONTACT_ROOT", contact)
    # Exercise the actual response hook with generated bytes, without binding
    # a socket, starting a controller, or touching a real preview workspace.
    fake_server = SimpleNamespace(server_port=12345)
    monkeypatch.setattr(app, "make_server", lambda *args, **kwargs: fake_server)
    monkeypatch.setattr(storage, "Store", lambda *args: object())
    sent = []
    monkeypatch.setattr(app.Handler, "send", lambda self, status, data, content_type="application/json", extra=None:
                        sent.append((status, data, content_type, extra)))
    server = m.make_preview_server(output, tmp_path / "no-socket-workspace", tmp_path)
    handler = object.__new__(server.RequestHandlerClass)
    handler.server, handler.command, handler.path, handler.headers = server, "GET", url, Message()
    handler.send(200, (contact / name).read_bytes(), mime)
    assert sent[-1][0] == 200
    changed = b"changed-but-self-consistent-contact-build"
    (contact / name).write_bytes(changed)
    manifest_path = contact / "static-manifest.json"
    manifest = json.loads(manifest_path.read_text())
    row = next(row for row in manifest["assets"] if row["path"] == name)
    row.update(bytes=len(changed), sha256=hashlib.sha256(changed).hexdigest())
    manifest["total_bytes"] = sum(row["bytes"] for row in manifest["assets"])
    manifest_path.write_text(json.dumps(manifest))
    # The normal Contact reader accepts these new internally matching bytes;
    # the composition must still refuse its changed frozen manifest identity.
    raw, actual_mime = read_asset(contact, "/contact/" if name == "index.html" else "/contact/" + name)
    assert raw == changed
    handler.send(200, raw, actual_mime, {"Set-Cookie": "generated-not-a-real-cookie"})
    status, data, content_type, extra = sent[-1]
    assert status == 503, "Contact HTML and static responses must recheck the frozen composition pin"
    assert content_type == "application/json" and isinstance(data, dict) and extra is None
    assert changed not in repr(data).encode() and "Set-Cookie" not in (extra or {})


@pytest.mark.parametrize("path", ["/api/demo/not-a-route", "/api/recognition/jobs/" + "a" * 32])
def test_unexpected_native_get_refuses_before_service_construction_without_socket(tmp_path, monkeypatch, path):
    m, _, _, contact, output, _, _ = prepared(tmp_path, monkeypatch)
    import leaflab.app.server as app
    import leaflab.storage as storage
    monkeypatch.setattr(app, "CONTACT_ROOT", contact)
    server = SimpleNamespace(server_port=12345, legacy_root=tmp_path, store=object(), demo_service=None, recognition_service=None,
                             controller=SimpleNamespace(jobs=object(), _lock=threading.RLock()))
    monkeypatch.setattr(app, "make_server", lambda *args, **kwargs: server)
    monkeypatch.setattr(storage, "Store", lambda *args: object())
    constructed = []
    def forbidden(*args, **kwargs):
        constructed.append(True)
        raise AssertionError("A native service constructor must not be reached")
    for name, constructor in (("leaflab.app.demo", "DemoRecognitionService"),
                              ("leaflab.app.recognition", "RecognitionService")):
        module = ModuleType(name)
        setattr(module, constructor, forbidden)
        monkeypatch.setitem(sys.modules, name, module)
    m.make_preview_server(output, tmp_path / "no-native-workspace", tmp_path)
    handler = object.__new__(server.RequestHandlerClass)
    handler.server, handler.command, handler.headers = server, "GET", Message()
    with pytest.raises(app.RequestError) as caught:
        handler.route(path, {}, None)
    assert caught.value.status == 503 and constructed == []


def test_explicit_saved_demo_and_comparison_gets_still_delegate_without_socket(tmp_path, monkeypatch):
    m, _, _, contact, output, _, _ = prepared(tmp_path, monkeypatch)
    import leaflab.app.server as app
    import leaflab.storage as storage
    monkeypatch.setattr(app, "CONTACT_ROOT", contact)
    server = SimpleNamespace(server_port=12345)
    monkeypatch.setattr(app, "make_server", lambda *args, **kwargs: server)
    monkeypatch.setattr(storage, "Store", lambda *args: object())
    seen = []
    monkeypatch.setattr(app.Handler, "route", lambda self, path, query, body: seen.append(path))
    m.make_preview_server(output, tmp_path / "saved-only-workspace", tmp_path)
    handler = object.__new__(server.RequestHandlerClass)
    handler.server, handler.command, handler.headers = server, "GET", Message()
    paths = ("/api/demo/cases", "/api/demo/cases/fixture", "/api/demo/field-guide/catalog",
             "/api/demo/field-guide/images/fixture", "/api/recognition/comparison")
    for path in paths: handler.route(path, {}, None)
    assert seen == list(paths)
