import importlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile

import pytest


def module():
    name='experiments.leaf_reference.cross_source_campaign_package'
    assert importlib.util.find_spec(name), 'complete campaign package missing'
    return importlib.import_module(name)


def test_package_both_original_authorities_and_runtime(tmp_path):
    m=module(); source=tmp_path/'source.json'; target=tmp_path/'heldout.json'
    source.write_text('{"synthetic": true}'); target.write_text('{"synthetic": true}')
    archive=tmp_path/'kit.tar.gz'
    m.build_campaign_package(Path(__file__).resolve().parents[2],source,target,archive)
    check=m.verify_campaign_package(archive)
    assert check['verified'] and check['archive_bytes']<10*1024**2
    with tarfile.open(archive) as bundle:
        names=bundle.getnames(); prefix=m.PREFIX+'/'
        assert prefix+'inputs/source.json' in names and prefix+'inputs/heldout.json' in names
        recipe=json.load(bundle.extractfile(prefix+'recipe.json'))
        assert recipe['fits']==24 and recipe['prediction_streams']==12
        assert prefix+'experiments/leaf_reference/cross_source_campaign.py' in names
        assert prefix+'experiments/leaf_reference/cross_source_runtime.py' in names
        assert not any(name.endswith(('.pt','.pth','.png','.jpg')) or '/tests/' in name for name in names)
    with pytest.raises(ValueError,match='fresh|exists'):
        m.build_campaign_package(Path(__file__).resolve().parents[2],source,target,archive)
    archive.write_bytes(archive.read_bytes()+b'bad')
    with pytest.raises(ValueError,match='size|checksum'):m.verify_campaign_package(archive)


@pytest.mark.parametrize('name',['../escape','/absolute','a/../escape','a\\b','a//b'])
def test_archive_writer_refuses_unsafe_member_names(tmp_path,name):
    m=module()
    with pytest.raises(ValueError,match='unsafe'):
        m.publish_archive(tmp_path/'a.tar.gz',{name:b'x'},kind='test',max_bytes=1024)
    assert not (tmp_path/'a.tar.gz').exists()


def test_small_archive_verifies_exact_members_without_extraction(tmp_path):
    m=module(); archive=tmp_path/'a.tar.gz'
    m.publish_archive(archive,{'record.json':b'{}'},kind='test',max_bytes=4096)
    checked=m.verify_archive(archive,kind='test',max_bytes=4096)
    assert checked['verified'] and checked['members']==2
    assert not (tmp_path/'record.json').exists()


def test_archive_wrong_kind_and_expansion_limit_refused(tmp_path):
    m=module(); archive=tmp_path/'a.tar.gz'
    m.publish_archive(archive,{'record.json':b'{}'},kind='test',max_bytes=4096)
    with pytest.raises(ValueError,match='kind'):
        m.verify_archive(archive,kind='other',max_bytes=4096)
    with pytest.raises(ValueError,match='bound|unsafe'):
        m.verify_archive(archive,kind='test',max_bytes=1)


def test_extracted_kit_imports_and_cli_without_checkout_pythonpath(tmp_path):
    m=module(); source=tmp_path/'source.json'; target=tmp_path/'heldout.json'
    source.write_text('{"synthetic": true}'); target.write_text('{"synthetic": true}')
    archive=tmp_path/'kit.tar.gz'
    m.build_campaign_package(Path(__file__).resolve().parents[2],source,target,archive)
    m.verify_campaign_package(archive)
    extracted=tmp_path/'relocated'
    with tarfile.open(archive) as bundle:
        bundle.extractall(extracted,filter='data')
    kit=extracted/m.PREFIX
    env=dict(os.environ,PYTHONPATH='',PYTHONDONTWRITEBYTECODE='1')
    command=('import importlib; from pathlib import Path; '
        'from experiments.leaf_reference.cross_source_campaign_package import source_closure; '
        '[importlib.import_module(name[:-3].replace("/", ".")) '
        'for name in source_closure(Path.cwd()) if not name.endswith("__init__.py")]; '
        'print("PORTABLE_IMPORTS_PASSED")')
    checked=subprocess.run([sys.executable,'-c',command],cwd=kit,env=env,
                           check=True,capture_output=True,text=True,timeout=45)
    assert 'PORTABLE_IMPORTS_PASSED' in checked.stdout
    for entry in m.ENTRYPOINTS:
        if entry=='cross_source_campaign_evaluate.py':
            continue  # evaluator is a callable, not an operator CLI
        cli=subprocess.run([sys.executable,'-m',
            'experiments.leaf_reference.'+entry[:-3],'--help'],cwd=kit,env=env,
            check=True,capture_output=True,text=True,timeout=20)
        assert 'usage:' in cli.stdout
