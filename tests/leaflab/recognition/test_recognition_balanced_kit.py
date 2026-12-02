"""Source-only package integrity; generated file bytes, no scientific payloads."""
import importlib.util
import io
import tarfile
import os
from pathlib import Path
import subprocess
import sys
import pytest


def kit():
    assert importlib.util.find_spec('leaflab.recognition.balanced_kit'), 'v2 source kit missing'
    from leaflab.recognition import balanced_kit
    return balanced_kit


def test_kit_is_source_only_and_independent_readback_checks_every_member(tmp_path):
    k=kit();repo=tmp_path/'repo'
    for name in k.SOURCE_FILES:
        path=repo/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_text('generated source '+name)
    (repo/'unwanted.pt').write_bytes(b'not a model, must still be excluded')
    result=k.build_kit(repo,tmp_path/'kit.tar.gz')
    assert result==k.verify_kit(tmp_path/'kit.tar.gz')
    with tarfile.open(tmp_path/'kit.tar.gz') as archive:
        assert set(archive.getnames())==set(k.SOURCE_FILES)|{'kit-inventory.json'}
        assert not any(name.endswith(('.pt','.png','.jpg','.safetensors')) for name in archive.getnames())
    with pytest.raises(FileExistsError):k.build_kit(repo,tmp_path/'kit.tar.gz')


def test_kit_rejects_modified_or_extra_member(tmp_path):
    k=kit();repo=tmp_path/'repo'
    for name in k.SOURCE_FILES:
        path=repo/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_text('generated')
    k.build_kit(repo,tmp_path/'kit.tar.gz')
    with tarfile.open(tmp_path/'kit.tar.gz') as source,tarfile.open(tmp_path/'bad.tar','w') as target:
        for i,member in enumerate(source.getmembers()):
            raw=source.extractfile(member).read()
            if i==0:raw=b'changed';member.size=len(raw)
            target.addfile(member,io.BytesIO(raw))
    with pytest.raises(ValueError,match='checksum'):k.verify_kit(tmp_path/'bad.tar')


def test_actual_source_kit_imports_offline_outside_the_repository(tmp_path):
    k=kit();repo=Path(__file__).resolve().parents[3]
    k.build_kit(repo,tmp_path/'source.tar.gz')
    target=tmp_path/'isolated';target.mkdir()
    with tarfile.open(tmp_path/'source.tar.gz') as archive:
        archive.extractall(target,filter='data')
    result=subprocess.run([sys.executable,'-B','-m','leaflab.recognition.balanced_run','--help'],
        cwd=target,env=dict(os.environ,PYTHONPATH=str(target/'src')+os.pathsep+str(target),HF_HUB_OFFLINE='1'),
        text=True,capture_output=True,timeout=30)
    assert result.returncode==0,result.stderr
    assert '--request' in result.stdout
    assert 'tests/leaflab/recognition/test_recognition_balanced.py' in k.SOURCE_FILES
