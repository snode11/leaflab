"""Offline temporary-target install: no shared environment or real assets."""
import os
from pathlib import Path
import shutil
import subprocess
import sys

from test_prediction_session import SOURCE

ROOT=Path(__file__).resolve().parents[3]


def test_offline_installed_origin_and_generated_prediction(tmp_path):
    metadata=ROOT/'pyproject.toml'
    assert metadata.is_file(),'minimal package metadata missing'
    build=tmp_path/'build';build.mkdir()
    shutil.copytree(ROOT/'src',build/'src')
    shutil.copy2(metadata,build/'pyproject.toml')
    target=tmp_path/'installed'
    environment=os.environ.copy()
    environment.pop('PYTHONPATH',None);environment['PYTHONDONTWRITEBYTECODE']='1'
    command=[sys.executable,'-B','-m','pip','--isolated','--disable-pip-version-check',
        'install','--no-index','--no-deps','--no-build-isolation','--no-compile',
        '--target',str(target),str(build)]
    installed=subprocess.run(command,cwd=tmp_path,env=environment,capture_output=True,text=True)
    assert installed.returncode==0,installed.stdout+installed.stderr
    legacy=tmp_path/'legacy';backend=legacy/'experiments/leaf_inference';backend.mkdir(parents=True)
    (backend/'__init__.py').write_text('')
    (backend/'backends.py').write_text(SOURCE)
    recipe=legacy/'experiments/leaf_interactive';recipe.mkdir()
    (recipe/'incumbent.py').write_text("RECIPE={'recipe':'generated_original','views':[1,2]}\n")
    script="""
import builtins,pathlib,socket,sys
from types import SimpleNamespace
target,legacy=map(pathlib.Path,sys.argv[1:])
sys.path.insert(0,str(target))
original=builtins.__import__
def guard(name,*a,**kw):
    if name.split('.')[0] in {'PIL','numpy','torchvision','transformers','requests','httpx'}:
        raise AssertionError('unexpected optional import '+name)
    if name=='torch' and 'torch' not in sys.modules:raise AssertionError('real torch')
    return original(name,*a,**kw)
builtins.__import__=guard
socket.socket=lambda *a,**kw:(_ for _ in ()).throw(AssertionError('network'))
import leaflab
from leaflab.inference import PredictionSession
assert pathlib.Path(leaflab.__file__).resolve().is_relative_to(target)
assert 'torch' not in sys.modules and 'experiments' not in sys.modules
state={'threads':9}
sys.modules['torch']=SimpleNamespace(__version__='generated',get_num_threads=lambda:state['threads'],
    set_num_threads=lambda n:state.update(threads=n))
with PredictionSession('compact',legacy_root=legacy) as session:
    result=session.predict(b'generated image')
    assert result.predicted_label=='late_blight'
    assert result.to_dict()['identity']['legacy_origin']==str(legacy)
    assert pathlib.Path(sys.modules['experiments.leaf_inference.backends'].__file__).is_relative_to(legacy)
assert state['threads']==9
print('installed leaflab + explicit generated legacy origin PASS')
"""
    result=subprocess.run([sys.executable,'-I','-B','-c',script,str(target),str(legacy)],
        cwd=tmp_path,env=environment,capture_output=True,text=True)
    assert result.returncode==0,result.stderr
    assert result.stdout.strip()=='installed leaflab + explicit generated legacy origin PASS'
