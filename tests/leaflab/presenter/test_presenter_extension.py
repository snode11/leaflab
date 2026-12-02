"""Generated-only extension admission checks, without models or photographs."""
import hashlib
import importlib.util
import json
from pathlib import Path

import pytest

from test_presenter_bundle import fixture, write


SCRIPT = Path(__file__).resolve().parents[3] / 'tools' / 'presenter' / 'stage_presenter_extension.py'


def module():
    assert SCRIPT.is_file(), 'The bounded optional-instrument staging helper is missing'
    spec = importlib.util.spec_from_file_location('presenter_extension', SCRIPT)
    value = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(value)
    return value


def extension_fixture(tmp_path, monkeypatch):
    old, source, destination = fixture(tmp_path)
    receipts = tmp_path / 'receipts'
    pins = {}
    for index, name in enumerate(('flowers-74.json', 'flowers-4-recovered.json')):
        request = str(index + 1) * 32
        image = str(index + 2) * 64
        body = json.dumps(dict(id=request, status='completed', result=dict(request_id=request, input=dict(sha256=image)))).encode()
        write(receipts, name, body)
        pins[name] = dict(sha256=hashlib.sha256(body).hexdigest(), input=image)
    value = module()
    monkeypatch.setattr(value, 'RECEIPTS', pins)
    return value, old, source, receipts, destination


def test_extension_adds_only_exact_receipts_and_recalculates_static_manifest(tmp_path, monkeypatch):
    value, old, source, receipts, destination = extension_fixture(tmp_path, monkeypatch)
    assert value.MAX_UI == 16 * 1024**2
    payloads, receipt = value.prepare_extension(old, source, receipts)
    manifest = json.loads(payloads['PRESENTER_ASSETS.json'])
    rows = {row['path']: row for row in manifest['files']}
    for name, pin in value.RECEIPTS.items():
        key = 'demo/data/ten-view/' + name
        assert rows[key]['sha256'] == pin['sha256']
        assert rows[key]['mime'] == 'application/json; charset=utf-8'
        assert payloads[key] == (receipts / name).read_bytes()
    assert manifest['total_bytes'] == sum(row['bytes'] for row in rows.values())
    assert receipt['ui_bytes'] == manifest['total_bytes']
    assert receipt['inference_or_training'] is False
    assert not destination.exists()


def test_stage_keeps_independent_native_safe_files_and_preserves_sources(tmp_path, monkeypatch):
    value, old, source, receipts, destination = extension_fixture(tmp_path, monkeypatch)
    original = (old / 'PRESENTER_ASSETS.json').read_bytes()
    result = value.stage_extension(old, source, receipts, destination)
    assert (old / 'PRESENTER_ASSETS.json').read_bytes() == original
    for name in ('demo/assets/generated.png', 'retained/evidence/report.md'):
        assert (old / name).stat().st_ino != (destination / name).stat().st_ino
        assert (old / name).stat().st_nlink == 1
        assert (destination / name).stat().st_nlink == 1
    assert (destination / 'demo/app.js').stat().st_ino != (source / 'app.js').stat().st_ino
    assert (destination / 'demo/app.js').read_bytes() == b'new verified code'
    assert (destination / 'demo/data/ten-view/flowers-74.json').stat().st_ino != (receipts / 'flowers-74.json').stat().st_ino
    assert result['cloned_files'] + result['written_files'] == result['payload_files']
    assert (destination / 'EXTENSION_STAGING_RECEIPT.json').is_file()


def test_extension_is_readable_by_the_unchanged_native_reader(tmp_path, monkeypatch):
    from leaflab.app.presenter_assets import read_presenter_asset
    value, old, source, receipts, destination = extension_fixture(tmp_path, monkeypatch)
    value.stage_extension(old, source, receipts, destination)
    monkeypatch.setenv('LEAFLAB_PRESENTER_ROOT', str(destination.resolve()))
    for route, member in [('/presenter/data/demo-data.json', 'demo/data/demo-data.json'),
                          ('/presenter/data/ten-view/flowers-74.json', 'demo/data/ten-view/flowers-74.json')]:
        body, mime, status, _ = read_presenter_asset(route)
        assert status == 200 and mime == 'application/json; charset=utf-8'
        assert body == (destination / member).read_bytes()


def test_changed_receipt_refuses_before_destination_creation(tmp_path, monkeypatch):
    value, old, source, receipts, destination = extension_fixture(tmp_path, monkeypatch)
    (receipts / 'flowers-74.json').write_bytes(b'changed bytes')
    with pytest.raises(ValueError, match='receipt'):
        value.stage_extension(old, source, receipts, destination)
    assert not destination.exists()


def test_symlinked_receipt_refuses_even_if_bytes_match(tmp_path, monkeypatch):
    value, old, source, receipts, destination = extension_fixture(tmp_path, monkeypatch)
    path = receipts / 'flowers-74.json'
    copy = tmp_path / 'same-receipt.json'
    copy.write_bytes(path.read_bytes())
    path.unlink()
    path.symlink_to(copy)
    with pytest.raises(ValueError):
        value.stage_extension(old, source, receipts, destination)
    assert not destination.exists()


def test_unchanged_bound_source_drift_is_not_accepted(tmp_path, monkeypatch):
    value, old, source, receipts, destination = extension_fixture(tmp_path, monkeypatch)
    (old / 'demo/assets/generated.png').write_bytes(b'drift')
    with pytest.raises(ValueError):
        value.stage_extension(old, source, receipts, destination)
    assert not destination.exists()


def test_total_extension_cap_includes_new_receipts(tmp_path, monkeypatch):
    value, old, source, receipts, destination = extension_fixture(tmp_path, monkeypatch)
    total = sum(len(v) for k, v in value.prepare_extension(old, source, receipts)[0].items() if k.startswith(('demo/', 'docs/')))
    monkeypatch.setattr(value, 'MAX_UI', total - 1)
    with pytest.raises(ValueError, match='allowance'):
        value.stage_extension(old, source, receipts, destination)
    assert not destination.exists()


def test_existing_bundle_and_its_user_files_are_never_overwritten(tmp_path, monkeypatch):
    value, old, source, receipts, destination = extension_fixture(tmp_path, monkeypatch)
    destination.mkdir()
    (destination / 'user-note').write_text('keep')
    with pytest.raises(FileExistsError):
        value.stage_extension(old, source, receipts, destination)
    assert (destination / 'user-note').read_text() == 'keep'
