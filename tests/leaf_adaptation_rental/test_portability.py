"""Fresh code-only checkout imports: no hidden worktree or model dependency."""
import os
from pathlib import Path
import shutil
import subprocess
import sys


def test_selected_code_imports_in_empty_checkout_without_heavy_or_network_modules(tmp_path):
    from experiments.leaf_adaptation.campaign import code_hashes
    root = Path(__file__).resolve().parents[2]
    names = set(code_hashes())
    names.update('experiments/leaf_adaptation_rental/'+n+'.py' for n in
                 ('__init__','bundle','profile','operator','backup'))
    for name in names:
        target = tmp_path/name; target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(root/name, target)
    code = '''
import builtins
original = builtins.__import__
def guarded(name, *args, **kwargs):
    if name.split('.')[0] in {'torch','torchvision','PIL','numpy','transformers','socket','requests'}:
        raise AssertionError('unexpected runtime/network import: '+name)
    return original(name, *args, **kwargs)
builtins.__import__ = guarded
from experiments.leaf_adaptation_rental import bundle, profile, operator, backup
from experiments.leaf_adaptation.campaign import code_hashes
assert len(code_hashes()) == 15
assert bundle.disabled_resource_template()['execution_authorized'] is False
print('isolated imports; 15 science files; no models/network')
'''
    env = dict(os.environ, PYTHONPATH='', PYTHONDONTWRITEBYTECODE='1')
    result = subprocess.run([sys.executable, '-B', '-c', code], cwd=tmp_path,
                            env=env, text=True, capture_output=True, timeout=20)
    assert result.returncode == 0, result.stderr
    assert 'isolated imports' in result.stdout
