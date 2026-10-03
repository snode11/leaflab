"""Fresh code-only deployment: no original checkout, data, model or network."""
import os
from pathlib import Path
import subprocess
import sys


def test_fresh_code_closure_imports_and_cli_help(tmp_path):
    from experiments.leaf_dino_followup.campaign import code_hashes
    root=Path(__file__).resolve().parents[2]
    files=code_hashes()
    for name in files:
        destination=tmp_path/name;destination.parent.mkdir(parents=True,exist_ok=True)
        destination.write_bytes((root/name).read_bytes())
    program="""
import importlib, pathlib, sys
root=pathlib.Path.cwd()
for name in ('admission','bundle','protocol','evaluate','train','cpu','profile','campaign','runner','operator','export','backup'):
    module=importlib.import_module('experiments.leaf_dino_followup.'+name)
    assert pathlib.Path(module.__file__).is_relative_to(root), module.__file__
for name,module in tuple(sys.modules.items()):
    if name.startswith('experiments.') and getattr(module,'__file__',None):
        assert pathlib.Path(module.__file__).is_relative_to(root), module.__file__
assert not ({'torch','PIL','numpy','transformers'} & set(sys.modules))
"""
    env=dict(os.environ,PYTHONPATH='',PYTHONDONTWRITEBYTECODE='1')
    result=subprocess.run([sys.executable,'-B','-c',program],cwd=tmp_path,env=env,capture_output=True,text=True,timeout=20)
    assert result.returncode==0,result.stderr
    for module in ('bundle','runner','operator','backup','profile','cpu'):
        result=subprocess.run([sys.executable,'-B','-m','experiments.leaf_dino_followup.'+module,'--help'],
            cwd=tmp_path,env=env,capture_output=True,text=True,timeout=20)
        assert result.returncode==0,result.stderr
        assert 'usage:' in result.stdout
