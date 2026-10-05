"""Code-only packaging, never asset admission or native model execution."""
import importlib.util
from pathlib import Path

import pytest


def packager():
    path = Path('scripts/package_second_opinion_source.py')
    spec = importlib.util.spec_from_file_location('source_packager_test', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def fake_source(module, root):
    root.mkdir()
    for name in module.ALLOWLIST:
        path = root/name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b'# Generated code-only packaging fixture.\n')
    return root


def test_exact_code_only_package_and_inactive_template(tmp_path):
    module = packager()
    root = fake_source(module, tmp_path/'source')
    (root/'model.safetensors').write_bytes(b'forbidden asset')
    destination = tmp_path/'package'
    result = module.build_package(root, destination)
    assert result['native_execution_authorized'] is False
    assert result['file_count'] == len(module.ALLOWLIST)
    verified = module.verify_package(destination)
    assert verified == result
    assert not (destination/'code/model.safetensors').exists()
    import json
    template = json.loads((destination/'inactive-run.json').read_bytes())
    assert template['active'] is False and template['approval'] is None
    assert template['example']['run_id'] is None
    assert set(verified['code_sha256s']) == set(module.ALLOWLIST)
    before = (destination/'package.json').read_bytes()
    with pytest.raises(ValueError):
        module.build_package(root, destination)
    assert (destination/'package.json').read_bytes() == before


@pytest.mark.parametrize('defect', ['changed', 'extra', 'symlink'])
def test_package_verifier_rejects_changes(tmp_path, defect):
    module = packager()
    root = fake_source(module, tmp_path/'source')
    destination = tmp_path/'package'
    module.build_package(root, destination)
    target = destination/'code'/module.ALLOWLIST[0]
    if defect == 'changed':
        target.write_bytes(b'changed')
    elif defect == 'extra':
        (destination/'code/extra.bin').write_bytes(b'extra')
    else:
        target.unlink()
        target.symlink_to(root/module.ALLOWLIST[0])
    with pytest.raises(ValueError):
        module.verify_package(destination)


def test_source_link_and_low_space_refuse_before_output(tmp_path, monkeypatch):
    module = packager()
    root = fake_source(module, tmp_path/'source')
    first = root/module.ALLOWLIST[0]
    first.unlink()
    first.symlink_to(root/module.ALLOWLIST[1])
    destination = tmp_path/'package'
    with pytest.raises(ValueError):
        module.build_package(root, destination)
    assert not destination.exists()
    first.unlink()
    first.write_bytes(b'generated')
    monkeypatch.setattr(module, 'available_bytes', lambda path: 15*2**30)
    with pytest.raises(ValueError):
        module.build_package(root, destination)
    assert not destination.exists()


def test_real_code_closure_isolated_without_models_or_repo_fallback(tmp_path):
    import os
    import subprocess
    import sys
    module = packager()
    destination = tmp_path/'actual-code-package'
    module.build_package(Path.cwd(), destination)
    code = destination/'code'
    program = r'''
import builtins, importlib, json, pathlib, runpy, sys
root=pathlib.Path(sys.argv[1]).resolve()
original=builtins.__import__
def guarded(name,*args,**kwargs):
    if name.split('.')[0] in {'torch','torchvision','transformers','psutil','sklearn','peft'}:
        raise AssertionError('forbidden model/optional import: '+name)
    return original(name,*args,**kwargs)
builtins.__import__=guarded
from scripts.package_second_opinion_source import verify_package
manifest=verify_package(root.parent)
from experiments.leaf_second_opinion.source_campaign import _check_package
_check_package(root,manifest['code_sha256s'])
for module in ('experiments.leaf_reference.cross_source_train',
               'experiments.leaf_reference.cross_source_runtime','experiments.leaf_adaptation.train'):
    assert importlib.import_module(module).code_hashes()
for module in ('experiments.leaf_second_opinion.source_analysis',
               'experiments.leaf_second_opinion.source_export',
               'experiments.leaf_second_opinion.specialists',
               'experiments.leaf_second_opinion.qwen_native'):
    importlib.import_module(module)
from types import SimpleNamespace
from experiments.leaf_second_opinion import source_campaign as campaign, specialists, specialist_assets, qwen_native
from experiments.leaf_second_opinion.contracts import SessionSpec, historical_profile
seen=[]
def fake_assets(repository,asset_root,admission):
    seen.append('assets'); return {'local_admission_sha256':'a'*64}
def fake_specialist(model,fold,assets,*,device):
    assert device=='cpu'; seen.append((model,fold)); return object()
class FakeQwen:
    def __init__(self,root,*,profile,probe_device):
        assert profile==historical_profile() and callable(probe_device)
        seen.append('qwen')
        self.preflight=SimpleNamespace(profile_sha256='b'*64,snapshot_receipt_sha256='c'*64,software=(),device=())
specialist_assets.admit_specialist_assets=fake_assets
specialists.load_specialist=fake_specialist
qwen_native.QwenCudaAdapter=FakeQwen
bundle={'manifest':{'repository_root':'/generated','specialist_root':'/generated',
    'qwen_root':'/generated','gpu_uuid':'GPU-00000000-0000-0000-0000-000000000001'},'admission':object()}
for model in ('compact','dino'):
    for fold in range(3): campaign._native_adapter(SessionSpec('production',model,fold,()),bundle)
campaign._native_adapter(SessionSpec('production','qwen',None,()),bundle)
assert len(seen)==13 and seen[-1]=='qwen'
cli=runpy.run_path(str(root/'scripts/second_opinion_source_campaign.py'))
try: cli['main'](['--help'])
except SystemExit as error: assert error.code==0
assert cli['main'](['run','--package-root',str(root),'--run-manifest','/absent',
    '--approval','/absent','--expected-approval-sha256','0'*64])==3
for name,module in tuple(sys.modules.items()):
    if name.startswith(('experiments.','leaflab.','scripts.')) and getattr(module,'__file__',None):
        assert pathlib.Path(module.__file__).resolve().is_relative_to(root),name
print('ISOLATED_METADATA_CLOSURE_OK')
'''
    env = dict(os.environ, PYTHONPATH=os.pathsep.join((str(code),str(code/'src'))),
               PYTHONDONTWRITEBYTECODE='1', PYTHONNOUSERSITE='1')
    result = subprocess.run([sys.executable,'-c',program,str(code)],cwd=tmp_path,
                            env=env,capture_output=True,text=True,timeout=30)
    assert result.returncode == 0, result.stdout+result.stderr
    assert 'ISOLATED_METADATA_CLOSURE_OK' in result.stdout


def test_ordinary_cli_help_keeps_package_immutable_without_environment_flag(tmp_path):
    import os
    import subprocess
    import sys
    module = packager()
    destination = tmp_path/'ordinary-cli-package'
    module.build_package(Path.cwd(), destination)
    env = dict(os.environ)
    env.pop('PYTHONDONTWRITEBYTECODE', None)
    env.pop('PYTHONPATH', None)
    result = subprocess.run([sys.executable, str(destination/'code/scripts/second_opinion_source_campaign.py'),
                             '--help'], cwd=tmp_path, env=env, capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stdout+result.stderr
    assert not list(destination.rglob('__pycache__'))
    module.verify_package(destination)
