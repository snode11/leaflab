"""Byte-only synthetic transfer package; no image decoding."""
import importlib.util
import hashlib
import json
import tarfile
import pytest


def test_package_copies_only_admitted_assets_and_detects_changed_bytes(tmp_path):
    assert importlib.util.find_spec('leaflab.recognition.package'), 'Transfer packager missing'
    from leaflab.recognition.package import build_package
    repo=tmp_path/'repo';(repo/'src/leaflab').mkdir(parents=True)
    (repo/'src/leaflab/__init__.py').write_text('')
    assets=tmp_path/'assets';assets.mkdir();(assets/'image.png').write_bytes(b'generated')
    ref=dict(root='source',path='image.png',sha256=hashlib.sha256(b'generated').hexdigest())
    manifest=dict(items=[dict(image=ref,mask=None)])
    output=tmp_path/'inputs.tar.gz'
    receipt=build_package(manifest,dict(source=assets),repo,output)
    with tarfile.open(output) as archive:
        names=archive.getnames()
        assert names==['manifest.json','src/leaflab/__init__.py','assets/source/image.png','inventory.json']
    assert receipt['files']==3 and receipt['bytes']==output.stat().st_size
    (assets/'image.png').write_bytes(b'changed')
    with pytest.raises(ValueError):build_package(manifest,dict(source=assets),repo,tmp_path/'bad.tar.gz')
