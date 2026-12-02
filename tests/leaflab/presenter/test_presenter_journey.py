"""Generated static-release tests: no model, photo, job, or browser operations."""
import hashlib
import importlib.util
import json
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[3] / 'tools/presenter/stage_presenter_journey.py'


def module():
    assert SCRIPT.is_file(), 'The non-restarting journey release helper is missing'
    spec = importlib.util.spec_from_file_location('presenter_journey', SCRIPT)
    value = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(value)
    return value


def fixture(tmp_path):
    root, source = tmp_path / 'bundle', tmp_path / 'source'
    (root / 'demo').mkdir(parents=True)
    source.mkdir()
    original = b'Generated old entry'
    (root / 'demo/index.html').write_bytes(original)
    rows = [dict(path='demo/index.html', bytes=len(original), sha256=hashlib.sha256(original).hexdigest(), mime='text/html; charset=utf-8')]
    manifest = json.dumps(dict(schema='leaflab_presenter_static_v1', files=rows, total_bytes=len(original))).encode()
    (root / 'PRESENTER_ASSETS.json').write_bytes(manifest)
    imports = ['presenter-session.mjs', 'native-client.js', 'crop-geometry.mjs', 'ten-view-data.mjs']
    (source / 'app.js').write_text('\n'.join("import './" + name + "';" for name in imports))
    for name in ['presenter-view.mjs', 'ten-view.mjs', 'journey.mjs', 'journey.css']:
        (source / name).write_text('/* generated source */')
    (source / 'index.html').write_text('<link rel="stylesheet" href="journey.css"><script type="module" src="app.js"></script>')
    return root, source, manifest


def test_preparation_is_inert_and_keeps_all_original_rows(tmp_path):
    root, source, before = fixture(tmp_path)
    payloads, manifest, _ = module().prepare_journey(root, source, 'connected-v1')
    assert len(payloads) == 6
    assert json.loads(manifest)['files'][0] == json.loads(before)['files'][0]
    assert (root / 'PRESENTER_ASSETS.json').read_bytes() == before
    assert not (root / 'demo/connected-v1').exists()
    assert b"import '../native-client.js'" in payloads['demo/connected-v1/app.js']
    assert b'src="connected-v1/app.js"' in payloads['demo/connected-v1.html']


def test_publish_is_native_readable_without_modifying_old_assets_or_jobs(tmp_path, monkeypatch):
    from leaflab.app.presenter_assets import read_presenter_asset
    root, source, before = fixture(tmp_path)
    jobs = root / 'workspace'
    jobs.mkdir()
    (jobs / 'generated-user-result').write_bytes(b'keep exact bytes')
    record = module().publish_journey(root, source, 'connected-v1')
    assert record['state'] == 'published'
    assert record['new_files'] == 6
    assert record['previous_manifest_sha256'] == hashlib.sha256(before).hexdigest()
    assert (root / 'demo/index.html').read_bytes() == b'Generated old entry'
    assert (jobs / 'generated-user-result').read_bytes() == b'keep exact bytes'
    monkeypatch.setenv('LEAFLAB_PRESENTER_ROOT', str(root.resolve()))
    for route in ['/presenter/', '/presenter/connected-v1.html', '/presenter/connected-v1/app.js']:
        body, mime, status, _ = read_presenter_asset(route)
        assert body and status == 200
    with pytest.raises(FileExistsError):
        module().publish_journey(root, source, 'connected-v1')


@pytest.mark.parametrize('release', ['../escape', '/absolute', 'UPPER', 'a/b', ''])
def test_unsafe_release_names_refuse_before_writing(tmp_path, release):
    root, source, before = fixture(tmp_path)
    with pytest.raises(ValueError):
        module().publish_journey(root, source, release)
    assert (root / 'PRESENTER_ASSETS.json').read_bytes() == before


def test_changed_source_contract_and_symlink_refuse_before_writing(tmp_path):
    root, source, before = fixture(tmp_path)
    (source / 'app.js').write_text('unexpected imports')
    with pytest.raises(ValueError):
        module().publish_journey(root, source, 'connected-v1')
    assert (root / 'PRESENTER_ASSETS.json').read_bytes() == before
    (source / 'journey.mjs').unlink()
    (source / 'journey.mjs').symlink_to(source / 'ten-view.mjs')
    with pytest.raises(ValueError):
        module().prepare_journey(root, source, 'connected-v1')


def test_existing_unmarked_release_is_never_overwritten(tmp_path):
    root, source, before = fixture(tmp_path)
    (root / 'demo/connected-v1').mkdir()
    (root / 'demo/connected-v1/user-note').write_text('preserve')
    with pytest.raises(FileExistsError):
        module().publish_journey(root, source, 'connected-v1')
    assert (root / 'demo/connected-v1/user-note').read_text() == 'preserve'
    assert (root / 'PRESENTER_ASSETS.json').read_bytes() == before


def test_symlinked_destination_parent_refuses_before_any_intent_or_payload(tmp_path):
    root, source, before = fixture(tmp_path)
    original_demo = tmp_path / 'original-demo'
    (root / 'demo').rename(original_demo)
    (root / 'demo').symlink_to(original_demo, target_is_directory=True)
    with pytest.raises(ValueError):
        module().publish_journey(root, source, 'connected-v1')
    assert not (root / 'JOURNEY_RELEASE_connected-v1.json').exists()
    assert not (original_demo / 'connected-v1').exists()
    assert (root / 'PRESENTER_ASSETS.json').read_bytes() == before
