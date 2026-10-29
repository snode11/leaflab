"""Generated presenter files and loopback requests only; no models or real images."""
import hashlib
import http.client
import importlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

from test_app_server import request, running


def presenter():
    assert importlib.util.find_spec("leaflab.app.presenter_assets"), "Optional presenter asset reader is missing"
    return importlib.import_module("leaflab.app.presenter_assets")


def bundle(tmp_path, monkeypatch):
    root = tmp_path / "presenter"
    root.mkdir()
    bodies = {"demo/index.html": b"<!doctype html><title>Generated presenter</title>",
              "demo/app.js": b"export const fixture=true;", "demo/styles.css": b"body{color:green}",
              "demo/source.txt": b"generated source", "docs/guide.md": b"# Generated guide"}
    types = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8",
             ".css": "text/css; charset=utf-8", ".txt": "text/plain", ".md": "text/plain; charset=utf-8"}
    rows = []
    for name, raw in bodies.items():
        path = root / name
        path.parent.mkdir(exist_ok=True)
        path.write_bytes(raw)
        rows.append(dict(path=name, bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest(), mime=types[path.suffix]))
    manifest = dict(schema="leaflab_presenter_static_v1", files=rows, total_bytes=sum(map(len, bodies.values())))
    save(root, manifest)
    monkeypatch.setenv("LEAFLAB_PRESENTER_ROOT", str(root))
    return root, manifest, bodies


def save(root, manifest):
    (root / "PRESENTER_ASSETS.json").write_text(json.dumps(manifest))


def test_valid_entry_static_docs_and_redirect_are_manifest_bound(tmp_path, monkeypatch):
    m = presenter()
    root, _, bodies = bundle(tmp_path, monkeypatch)
    assert m.read_presenter_asset("/presenter/") == (bodies["demo/index.html"], "text/html; charset=utf-8", 200, {})
    assert m.read_presenter_asset("/presenter/index.html")[0] == bodies["demo/index.html"]
    assert m.read_presenter_asset("/presenter/app.js")[1] == "text/javascript; charset=utf-8"
    assert m.read_presenter_asset("/docs/guide.md")[0] == bodies["docs/guide.md"]
    assert m.read_presenter_asset("/presenter")[2:] == (302, {"Location": "/presenter/"})
    assert m.read_presenter_asset("/tools/")[2:] == (302, {"Location": "/contact/#/tomato/light-table"})
    for url in ("/presenter/not-supplied.js", "/presenter/PRESENTER_ASSETS.json", "/docs/not-supplied.md", "/api/health", "/"):
        assert m.read_presenter_asset(url) is None


def test_unconfigured_mount_never_claims_existing_routes(monkeypatch):
    m = presenter()
    monkeypatch.delenv("LEAFLAB_PRESENTER_ROOT", raising=False)
    for url in ("/presenter/", "/tools/", "/docs/guide.md", "/retained/source.py", "/evidence/receipt.json", "/"):
        assert m.read_presenter_asset(url) is None


@pytest.mark.parametrize("kind", ["relative", "missing", "root_symlink", "ancestor_symlink", "file_root"])
def test_presenter_root_requires_an_existing_real_absolute_directory(tmp_path, monkeypatch, kind):
    m = presenter()
    root, _, _ = bundle(tmp_path, monkeypatch)
    if kind == "relative": configured = "presenter"
    elif kind == "missing": configured = str(tmp_path / "absent")
    elif kind == "file_root": configured = str(root / "demo/index.html")
    else:
        link = tmp_path / "root-link"
        link.symlink_to(root if kind == "root_symlink" else tmp_path, target_is_directory=True)
        configured = str(link if kind == "root_symlink" else link / "presenter")
    monkeypatch.setenv("LEAFLAB_PRESENTER_ROOT", configured)
    with pytest.raises(m.PresenterAssetError): m.read_presenter_asset("/presenter/")
    assert m.read_presenter_asset("/api/health") is None


@pytest.mark.parametrize("fault", ["schema", "duplicate", "traversal", "unscoped", "absolute", "backslash", "size_type", "size", "sha", "mime", "mime_header", "total", "corrupt", "missing", "symlink", "ancestor_symlink", "hardlink", "directory", "fifo", "manifest_symlink", "manifest_large", "file_large"])
def test_invalid_manifest_or_asset_is_refused_not_substituted(tmp_path, monkeypatch, fault):
    m = presenter()
    root, manifest, _ = bundle(tmp_path, monkeypatch)
    row = manifest["files"][0]
    path = root / row["path"]
    if fault == "schema": manifest["schema"] = "unknown"
    elif fault == "duplicate": manifest["files"].append(dict(row))
    elif fault == "traversal": row["path"] = "demo/../private.html"
    elif fault == "unscoped": row["path"] = "private/index.html"
    elif fault == "absolute": row["path"] = "/private/index.html"
    elif fault == "backslash": row["path"] = "demo\\index.html"
    elif fault == "size_type": row["bytes"] = True
    elif fault == "size": row["bytes"] += 1
    elif fault == "sha": row["sha256"] = "x" * 64
    elif fault == "mime": row["mime"] = "text/javascript; charset=utf-8"
    elif fault == "mime_header": row["mime"] = "text/html\r\nSet-Cookie: injected=yes"
    elif fault == "total": manifest["total_bytes"] += 1
    elif fault == "corrupt": path.write_bytes(b"x" * row["bytes"])
    elif fault == "missing": path.unlink()
    elif fault == "symlink":
        path.unlink(); path.symlink_to(root / "demo/app.js")
    elif fault == "ancestor_symlink":
        directory = root / "demo"
        directory.rename(root / "real-demo")
        directory.symlink_to(root / "real-demo", target_is_directory=True)
    elif fault == "hardlink": os.link(path, root / "second-link.html")
    elif fault == "directory": path.unlink(); path.mkdir()
    elif fault == "fifo": path.unlink(); os.mkfifo(path)
    elif fault == "manifest_symlink":
        (root / "PRESENTER_ASSETS.json").rename(root / "elsewhere.json")
        (root / "PRESENTER_ASSETS.json").symlink_to(root / "elsewhere.json")
    elif fault == "manifest_large": monkeypatch.setattr(m, "MAX_MANIFEST", 16)
    elif fault == "file_large": monkeypatch.setattr(m, "MAX_FILE", row["bytes"] - 1)
    if fault != "manifest_symlink": save(root, manifest)
    with pytest.raises(m.PresenterAssetError): m.read_presenter_asset("/presenter/")


@pytest.mark.parametrize("url", ["/presenter/../docs/guide.md", "/presenter/%2e%2e/docs/guide.md",
    "/presenter/%252e%252e/docs/guide.md", "/presenter//index.html", "/presenter/%2findex.html",
    "/presenter/a\\index.html", "/presenter/%00.html", "/retained/../PRESENTER_ASSETS.json"])
def test_traversal_encoded_alias_and_invalid_path_never_read_files(tmp_path, monkeypatch, url):
    m = presenter()
    bundle(tmp_path, monkeypatch)
    with pytest.raises(m.PresenterAssetError): m.read_presenter_asset(url)


def test_duplicate_json_keys_fail_closed(tmp_path, monkeypatch):
    m = presenter()
    root, _, _ = bundle(tmp_path, monkeypatch)
    (root / "PRESENTER_ASSETS.json").write_text('{"schema":"first","schema":"second","files":[]}')
    with pytest.raises(m.PresenterAssetError): m.read_presenter_asset("/presenter/")


def test_optional_retained_evidence_and_source_use_their_own_manifest(tmp_path, monkeypatch):
    m = presenter()
    root, _, _ = bundle(tmp_path, monkeypatch)
    assert m.read_presenter_asset("/retained/source/adapter.py") is None
    bodies = {"source/adapter.py": b"# generated source", "evidence/receipt.json": b'{"fixture":true}',
              "evidence/report.html": b"<script>not executable source</script>"}
    rows = []
    for name, raw in bodies.items():
        path = root / "retained" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
        rows.append(dict(path=name, bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest()))
    metadata = dict(schema="leaflab_final_demo_expert_pack_v1", files=rows,
                    payload_files=len(rows), payload_bytes=sum(map(len, bodies.values())))
    manifest = root / "retained/MANIFEST.json"
    manifest.write_text(json.dumps(metadata))
    assert m.read_presenter_asset("/retained/source/adapter.py") == (bodies["source/adapter.py"], "text/plain; charset=utf-8", 200, {})
    assert m.read_presenter_asset("/evidence/receipt.json")[0] == bodies["evidence/receipt.json"]
    assert m.read_presenter_asset("/retained/evidence/report.html")[1] == "text/plain; charset=utf-8"
    assert m.read_presenter_asset("/retained/MANIFEST.json") is None
    (root / "retained/evidence/receipt.json").write_bytes(b"wrong")
    with pytest.raises(m.PresenterAssetError): m.read_presenter_asset("/evidence/receipt.json")


def test_http_entry_sets_only_original_private_cookie_and_default_stays_available(tmp_path, monkeypatch):
    presenter()
    _, _, bodies = bundle(tmp_path, monkeypatch)
    with running(tmp_path) as (server, _):
        status, headers, raw = request(server, "/presenter/")
        assert status == 200 and raw == bodies["demo/index.html"]
        cookie = headers["Set-Cookie"]
        assert cookie.startswith(f"leaflab_session_{server.server_port}=")
        assert all(flag in cookie for flag in ("Path=/", "HttpOnly", "SameSite=Strict"))
        assert "script-src 'self'" in headers["Content-Security-Policy"]
        assert headers["X-Content-Type-Options"] == "nosniff"
        assert request(server, "/api/demo/readiness")[0] == 401
        assert request(server, "/api/demo/readiness", cookie=cookie.split(";")[0])[0] == 200
        for url in ("/presenter", "/presenter/app.js", "/docs/guide.md", "/tools/"):
            assert "Set-Cookie" not in request(server, url)[1]
        assert "Set-Cookie" in request(server, "/presenter/index.html")[1]
        assert request(server, "/")[0] == request(server, "/legacy")[0] == 200
        assert request(server, "/presenter/not-supplied.js")[0] == 404


def test_host_origin_methods_and_get_body_cannot_bypass_existing_boundary(tmp_path, monkeypatch):
    presenter()
    bundle(tmp_path, monkeypatch)
    with running(tmp_path) as (server, _):
        assert request(server, "/presenter/", host="evil.example")[0] == 403
        connection = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=5)
        connection.request("GET", "/presenter/", headers={"Origin": "https://foreign.invalid"})
        response = connection.getresponse(); response.read(); connection.close()
        assert response.status == 403
        assert request(server, "/presenter/", origin=False)[0] == 200
        for method in ("POST", "PATCH"):
            status, headers, _ = request(server, "/presenter/", method, {})
            assert status == 405 and "Set-Cookie" not in headers
        assert request(server, "/presenter/", body={})[0] == 400
        assert request(server, "/presenter/?path=private")[0] == 400
        assert request(server, "/api/demo/jobs", "POST", {}, origin=False)[0] == 403


def test_unavailable_mount_is_explicit_without_shadowing_existing_static(tmp_path, monkeypatch):
    presenter()
    monkeypatch.delenv("LEAFLAB_PRESENTER_ROOT", raising=False)
    with running(tmp_path) as (server, _):
        status, headers, raw = request(server, "/presenter/")
        assert status == 503 and b"presenter" in raw.lower() and "Set-Cookie" not in headers
        assert request(server, "/")[0] == 200
        root, _, _ = bundle(tmp_path, monkeypatch)
        import leaflab.app.server as server_module
        monkeypatch.setitem(server_module.STATIC, "/docs/existing.mjs", "api.mjs")
        assert request(server, "/docs/existing.mjs")[0] == 200
        (root / "demo/index.html").write_bytes(b"tampered")
        status, headers, _ = request(server, "/presenter/")
        assert status == 503 and "Set-Cookie" not in headers


def test_presenter_import_and_generated_read_do_not_import_native_runtime(tmp_path, monkeypatch):
    presenter()
    bundle(tmp_path, monkeypatch)
    code = """import builtins,sys
original=builtins.__import__
def guarded(name,*args,**kwargs):
 if name.split('.')[0] in {'torch','torchvision','PIL','numpy','experiments','transformers'}: raise AssertionError(name)
 return original(name,*args,**kwargs)
builtins.__import__=guarded
from leaflab.app.presenter_assets import read_presenter_asset
assert read_presenter_asset('/presenter/')[2]==200
assert not {'torch','PIL','numpy','experiments'} & set(sys.modules)
"""
    subprocess.run([sys.executable, "-B", "-c", code], check=True,
                   env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"))
