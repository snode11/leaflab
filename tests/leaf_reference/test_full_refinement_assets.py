import json
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest

from tests.leaf_reference._support.full_refinement_assets import fixture


def test_exact_asset_verification_and_unchanged_cached_receipt(tmp_path, monkeypatch):
    m, snapshot, pins = fixture(tmp_path)
    first = m.verify_snapshot(snapshot, pins)
    assert first['verified'] is True
    assert first['files'] == json.loads(pins.read_text())['files']
    original = m.digest
    def small_only(path):
        assert Path(path).suffix != '.safetensors', 'unchanged weights were rehashed'
        return original(path)
    monkeypatch.setattr(m, 'digest', small_only)
    assert m.verify_snapshot(snapshot, pins) == first


@pytest.mark.parametrize('fault', ['bytes','missing','link','receipt','pin_revision','pin_path'])
def test_refuse_corrupt_or_wrong_asset_identity(tmp_path, fault):
    m, snapshot, pins = fixture(tmp_path)
    path = snapshot/'model-00001-of-00004.safetensors'
    if fault == 'bytes': path.write_bytes(b'wrong')
    elif fault == 'missing': path.unlink()
    elif fault == 'link':
        other = tmp_path/'other'; other.write_bytes(path.read_bytes())
        path.unlink(); path.symlink_to(other)
    elif fault == 'receipt':
        (snapshot/'.cache/huggingface/download/config.json.metadata').write_text('wrong\n')
    else:
        doc = json.loads(pins.read_text())
        if fault == 'pin_revision': doc['revision'] = 'bad'
        else: doc['files']['../secret'] = dict(bytes=1,sha256='0'*64)
        pins.write_text(json.dumps(doc))
    with pytest.raises(ValueError): m.verify_snapshot(snapshot, pins)


def test_changed_cached_weight_does_not_use_stale_verification(tmp_path):
    m, snapshot, pins = fixture(tmp_path)
    m.verify_snapshot(snapshot, pins)
    path = snapshot/'model-00001-of-00004.safetensors'
    path.write_bytes(b'x'*path.stat().st_size)
    with pytest.raises(ValueError, match='integrity'): m.verify_snapshot(snapshot, pins)


def test_fetch_is_explicit_public_pinned_and_checks_downloaded_bytes(tmp_path, monkeypatch):
    m, snapshot, pins = fixture(tmp_path)
    calls = []
    def download(**kwargs):
        calls.append(kwargs)
        return str(snapshot)
    monkeypatch.setitem(sys.modules, 'huggingface_hub', SimpleNamespace(snapshot_download=download))
    assert m.fetch_snapshot(snapshot, pins)['verified'] is True
    assert calls[0]['repo_id'] == m.MODEL_ID
    assert calls[0]['revision'] == m.REVISION
    assert calls[0]['token'] is False
    assert set(calls[0]['allow_patterns']) == set(m.REQUIRED_FILES)


def test_fetch_refuses_low_free_space_before_network(tmp_path, monkeypatch):
    m, snapshot, pins = fixture(tmp_path)
    monkeypatch.setattr(m.shutil, 'disk_usage', lambda p: SimpleNamespace(free=1))
    monkeypatch.setitem(sys.modules, 'huggingface_hub', SimpleNamespace(
        snapshot_download=lambda **kw: pytest.fail('network before disk check')))
    with pytest.raises(ValueError, match='free'): m.fetch_snapshot(snapshot, pins)
