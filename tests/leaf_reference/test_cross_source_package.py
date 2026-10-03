import importlib
import importlib.util
import json
from pathlib import Path
import runpy
import tarfile

import pytest


def module():
    name = 'experiments.leaf_reference.cross_source_package'
    assert importlib.util.find_spec(name), 'code-only package builder missing'
    return importlib.import_module(name)


def test_code_only_archive_exact_members_checksums_and_no_overwrite(tmp_path):
    factory = runpy.run_path(str(Path(__file__).with_name('test_challenger_run.py')))['source_fixture']
    source = factory(tmp_path/'images'); archive = tmp_path/'kit.tar.gz'
    root = Path(__file__).resolve().parents[2]
    receipt = module().build_package(root, source, archive)
    verified = module().verify_package(archive)
    assert verified['verified'] and receipt['archive_bytes'] < 2*1024**2
    with tarfile.open(archive, 'r:gz') as bundle:
        names = bundle.getnames()
        assert any(n.endswith('cross_source_train.py') for n in names)
        assert any(n.endswith('inputs/source.json') for n in names)
        assert not any(n.endswith(('.pt', '.pth', '.png', '.jpg')) or '/tests/' in n for n in names)
        assert any(n.endswith('README.md') for n in names)
    with pytest.raises(ValueError, match='fresh|exist'):
        module().build_package(root, source, archive)
    archive.write_bytes(archive.read_bytes()+b'changed')
    with pytest.raises(ValueError, match='checksum|SHA|size'):
        module().verify_package(archive)
