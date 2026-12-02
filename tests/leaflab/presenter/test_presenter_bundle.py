"""Generated-only private presenter bundle contracts; no image/model execution."""
import hashlib
import importlib.util
import json
from pathlib import Path

import pytest


SCRIPT = Path(__file__).resolve().parents[3] / "tools" / "presenter" / "stage_presenter_live.py"


def module():
    assert SCRIPT.is_file(), "Missing bounded presenter staging helper"
    spec = importlib.util.spec_from_file_location("presenter_bundle", SCRIPT)
    value = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(value)
    return value


def row(path, data):
    return dict(path=path, bytes=len(data), sha256=hashlib.sha256(data).hexdigest(),
                mime="text/plain")


def write(root, name, data):
    target = root / name
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)


def fixture(tmp_path):
    old, source, destination = tmp_path / "review", tmp_path / "source", tmp_path / "new"
    payloads = {
        "demo/index.html": b"old entry",
        "demo/app.js": b"old code",
        "demo/data/demo-data.json": b'{"sourceUrl":"/retained/evidence/report.md"}',
        "demo/data/demo-data.js": b"window.LEAFLAB_DATA={};",
        "demo/assets/generated.png": b"generated contract bytes, not an image",
        "docs/PRESENTER_SCRIPT.md": b"generated presenter notes",
    }
    for name, data in payloads.items():
        write(old, name, data)
    manifest = dict(schema="leaflab_presenter_static_v1",
                    files=[row(n, d) for n, d in payloads.items()],
                    total_bytes=sum(map(len, payloads.values())))
    write(old, "PRESENTER_ASSETS.json", json.dumps(manifest).encode())
    report = b"generated source report"
    write(old, "retained/evidence/report.md", report)
    write(old, "retained/MANIFEST.json", json.dumps({"files": [row("evidence/report.md", report)]}).encode())
    write(source, "index.html", b"new entry")
    write(source, "app.js", b"new verified code")
    write(source, "crop.js", b"export const minimum = 32;")
    write(source, "tests/not-shipped.test.mjs", b"throw new Error('test only')")
    return old, source, destination


def test_stages_verified_data_and_new_authored_code(tmp_path):
    old, source, destination = fixture(tmp_path)
    receipt = module().stage(old, source, destination)
    assert (destination / "demo/app.js").read_bytes() == b"new verified code"
    assert (destination / "demo/assets/generated.png").read_bytes() == (old / "demo/assets/generated.png").read_bytes()
    assert (destination / "demo/crop.js").is_file()
    assert not (destination / "demo/tests").exists()
    assert (destination / "retained/evidence/report.md").read_bytes() == b"generated source report"
    manifest = json.loads((destination / "PRESENTER_ASSETS.json").read_text())
    for item in manifest["files"]:
        raw = (destination / item["path"]).read_bytes()
        assert len(raw) == item["bytes"]
        assert hashlib.sha256(raw).hexdigest() == item["sha256"]
    assert receipt["ui_bytes"] == sum(x["bytes"] for x in manifest["files"])


def test_source_corruption_refuses_before_creating_destination(tmp_path):
    old, source, destination = fixture(tmp_path)
    (old / "demo/assets/generated.png").write_bytes(b"changed")
    with pytest.raises(ValueError):
        module().stage(old, source, destination)
    assert not destination.exists()


def test_existing_destination_is_never_overwritten(tmp_path):
    old, source, destination = fixture(tmp_path)
    destination.mkdir()
    (destination / "user-note.txt").write_text("keep")
    with pytest.raises(FileExistsError):
        module().stage(old, source, destination)
    assert (destination / "user-note.txt").read_text() == "keep"


def test_manifest_traversal_refuses_before_writing(tmp_path):
    old, source, destination = fixture(tmp_path)
    path = old / "PRESENTER_ASSETS.json"
    value = json.loads(path.read_text())
    value["files"].append(row("demo/../../outside.txt", b"secret"))
    path.write_text(json.dumps(value))
    with pytest.raises(ValueError):
        module().stage(old, source, destination)
    assert not destination.exists()


def test_symlinked_source_asset_is_refused(tmp_path):
    old, source, destination = fixture(tmp_path)
    path = old / "demo/assets/generated.png"
    raw = path.read_bytes()
    path.unlink()
    outside = tmp_path / "same-bytes.png"
    outside.write_bytes(raw)
    path.symlink_to(outside)
    with pytest.raises(ValueError):
        module().stage(old, source, destination)
    assert not destination.exists()


def test_retained_source_drift_is_refused(tmp_path):
    old, source, destination = fixture(tmp_path)
    (old / "retained/evidence/report.md").write_bytes(b"changed report")
    with pytest.raises(ValueError):
        module().stage(old, source, destination)
    assert not destination.exists()


def test_source_limit_is_enforced_before_writing(tmp_path):
    old, source, destination = fixture(tmp_path)
    with pytest.raises(ValueError):
        module().stage(old, source, destination, max_ui_bytes=32)
    assert not destination.exists()


def test_model_payload_is_not_admitted_even_when_small(tmp_path):
    old, source, destination = fixture(tmp_path)
    raw = b"not a real model"
    write(old, "demo/assets/model.safetensors", raw)
    path = old / "PRESENTER_ASSETS.json"
    value = json.loads(path.read_text())
    value["files"].append(row("demo/assets/model.safetensors", raw))
    value["total_bytes"] += len(raw)
    path.write_text(json.dumps(value))
    with pytest.raises(ValueError):
        module().stage(old, source, destination)
    assert not destination.exists()


def test_current_presenter_notes_replace_only_the_private_copy(tmp_path):
    old, source, destination = fixture(tmp_path)
    notes = tmp_path / "notes"
    write(notes, "PRESENTER_SCRIPT.md", b"current operated experiment guide")
    module().stage(old, source, destination, doc_root=notes)
    assert (destination / "docs/PRESENTER_SCRIPT.md").read_bytes() == b"current operated experiment guide"
    assert (old / "docs/PRESENTER_SCRIPT.md").read_bytes() == b"generated presenter notes"


def test_retained_declared_size_is_capped_before_payload_reads(tmp_path):
    old, source, destination = fixture(tmp_path)
    rows = [dict(path=f"evidence/large-{index}.json", bytes=12 * 1024 * 1024, sha256="0" * 64)
            for index in range(3)]
    path = old / "retained/MANIFEST.json"
    value = json.loads(path.read_text())
    value["files"].extend(rows)
    path.write_text(json.dumps(value))
    with pytest.raises(ValueError, match="allowance"):
        module().stage(old, source, destination)
    assert not destination.exists()


def test_staged_bundle_matches_native_manifest_and_mime_contract(tmp_path, monkeypatch):
    from leaflab.app.presenter_assets import read_presenter_asset
    old, source, destination = fixture(tmp_path)
    module().stage(old, source, destination)
    monkeypatch.setenv("LEAFLAB_PRESENTER_ROOT", str(destination.resolve()))
    data, content_type, status, _ = read_presenter_asset("/presenter/data/demo-data.json")
    assert status == 200 and content_type == "application/json; charset=utf-8"
    assert data == (old / "demo/data/demo-data.json").read_bytes()
    data, content_type, status, _ = read_presenter_asset("/retained/evidence/report.md")
    assert status == 200 and content_type == "text/plain; charset=utf-8"
    assert data == b"generated source report"
