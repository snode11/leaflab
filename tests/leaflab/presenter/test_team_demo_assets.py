"""Generated transport fixtures only. No native results, models or network."""
import hashlib
import importlib.util
from pathlib import Path
import stat
import zipfile

import pytest

ROOT = Path(__file__).resolve().parents[3]


def tool():
    path = ROOT / 'tools/team_demo_assets.py'
    assert path.exists(), 'The bounded teammate evidence installer is missing'
    spec = importlib.util.spec_from_file_location('team_demo_assets', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def package(tmp_path, *, name='outputs/team_demo/fixture.json', payload=b'{"synthetic":true}\n', symlink=False, extra=False):
    archive = tmp_path / 'evidence.zip'
    with zipfile.ZipFile(archive, 'w', compression=zipfile.ZIP_DEFLATED) as out:
        info = zipfile.ZipInfo(name)
        info.create_system = 3
        info.external_attr = ((stat.S_IFLNK if symlink else stat.S_IFREG) | 0o600) << 16
        out.writestr(info, payload)
        if extra:
            out.writestr('outputs/team_demo/unlisted.json', b'{}')
    raw = archive.read_bytes()
    descriptor = dict(schema='leaflab_team_demo_assets_v1', release='generated-test-only',
        notice='Synthetic test, not scientific evidence.', archive=dict(name=archive.name,
        bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest()), files=[dict(path=name,
        bytes=len(payload), sha256=hashlib.sha256(payload).hexdigest())])
    return archive, descriptor


def test_exact_package_installs_then_verifies_identical_without_overwrite(tmp_path):
    module = tool(); archive, descriptor = package(tmp_path)
    root = tmp_path / 'clean-checkout'; root.mkdir()
    admissions = []
    first = module.install_package(root, archive, descriptor, admit=lambda r, n: admissions.append((r, n)))
    path = root / descriptor['files'][0]['path']
    assert path.read_bytes() == b'{"synthetic":true}\n'
    birth = path.stat().st_mtime_ns
    second = module.install_package(root, archive, descriptor, admit=lambda *_: None)
    assert first['installed'] == 1 and first['verified_existing'] == 0
    assert second['installed'] == 0 and second['verified_existing'] == 1
    assert path.stat().st_mtime_ns == birth
    assert admissions[0][1] >= len(path.read_bytes()) > 0


@pytest.mark.parametrize('change', ['archive-sha', 'payload-sha', 'payload-size', 'duplicate', 'unlisted', 'symlink', 'traversal', 'source', 'model'])
def test_rejects_unsafe_package_before_writing_any_payload(tmp_path, change):
    module = tool()
    name = {'traversal':'../outside.json', 'source':'src/leaflab/app/server.py',
            'model':'outputs/team_demo/model.pt'}.get(change, 'outputs/team_demo/fixture.json')
    archive, descriptor = package(tmp_path, name=name, symlink=change == 'symlink', extra=change == 'unlisted')
    if change == 'archive-sha': descriptor['archive']['sha256'] = '0' * 64
    if change == 'payload-sha': descriptor['files'][0]['sha256'] = '0' * 64
    if change == 'payload-size': descriptor['files'][0]['bytes'] += 1
    if change == 'duplicate': descriptor['files'].append(dict(descriptor['files'][0]))
    root = tmp_path / 'clean-checkout'; root.mkdir()
    with pytest.raises(module.AssetError):
        module.install_package(root, archive, descriptor, admit=lambda *_: None)
    assert list(root.iterdir()) == []


def test_existing_conflict_and_parent_symlink_are_never_overwritten(tmp_path):
    module = tool(); archive, descriptor = package(tmp_path)
    root = tmp_path / 'clean-checkout'; destination = root / descriptor['files'][0]['path']
    destination.parent.mkdir(parents=True); destination.write_bytes(b'unique user bytes')
    with pytest.raises(module.AssetError): module.install_package(root, archive, descriptor, admit=lambda *_: None)
    assert destination.read_bytes() == b'unique user bytes'
    destination.unlink(); destination.parent.rmdir()
    other = tmp_path / 'protected'; other.mkdir()
    destination.parent.symlink_to(other, target_is_directory=True)
    with pytest.raises(module.AssetError): module.install_package(root, archive, descriptor, admit=lambda *_: None)
    assert list(other.iterdir()) == []


def test_storage_refusal_precedes_payload_directories(tmp_path):
    module = tool(); archive, descriptor = package(tmp_path)
    root = tmp_path / 'clean-checkout'; root.mkdir()
    def refuse(*_): raise module.AssetError('Storage admission refused')
    with pytest.raises(module.AssetError, match='Storage admission'):
        module.install_package(root, archive, descriptor, admit=refuse)
    assert list(root.iterdir()) == []
