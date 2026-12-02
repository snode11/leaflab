"""Application assets install offline without model/dependency duplication."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tomllib

ROOT=Path(__file__).resolve().parents[3]


def test_mac_gui_launcher_compiles_without_terminal_or_downloads(tmp_path):
    source=ROOT/'apps'/'leaflab'/'Launch LeafLab.applescript'
    assert source.is_file()
    text=source.read_text()
    assert 'path to me' in text and 'quoted form of' in text
    assert 'Terminal' not in text and 'curl ' not in text
    if sys.platform!='darwin':return
    result=subprocess.run(['osacompile','-o',str(tmp_path/'LeafLab.app'),str(source)],capture_output=True,text=True)
    assert result.returncode==0,result.stderr


def test_package_declares_entrypoint_and_offline_assets():
    metadata=tomllib.loads((ROOT/'pyproject.toml').read_text())
    assert metadata['project'].get('scripts',{}).get('leaflab')=='leaflab.app.launcher:main'
    assert set(metadata['tool']['setuptools'].get('package-data',{}).get('leaflab',[]))=={'web/*.html','web/*.mjs','web/*.css'}
    assert metadata['project']['dependencies']==[]


def test_offline_install_contains_every_served_asset_and_cli(tmp_path):
    build=tmp_path/'build';build.mkdir()
    shutil.copytree(ROOT/'src'/'leaflab',build/'src'/'leaflab')
    shutil.copy2(ROOT/'pyproject.toml',build/'pyproject.toml')
    target=tmp_path/'installed'
    env=os.environ.copy();env.pop('PYTHONPATH',None);env['PYTHONDONTWRITEBYTECODE']='1'
    process=subprocess.run([sys.executable,'-B','-m','pip','--isolated','--disable-pip-version-check','install',
        '--no-index','--no-deps','--no-build-isolation','--no-compile','--target',str(target),str(build)],
        env=env,cwd=tmp_path,capture_output=True,text=True)
    assert process.returncode==0,process.stdout+process.stderr
    for name in ('index.html','styles.css','app.mjs','view.mjs','api.mjs'):
        assert (target/'leaflab'/'web'/name).read_bytes()==(ROOT/'src'/'leaflab'/'web'/name).read_bytes()
    command="import sys; sys.path.insert(0,sys.argv[1]); from leaflab.app.launcher import main; main(['--help'])"
    process=subprocess.run([sys.executable,'-I','-B','-c',command,str(target)],cwd=tmp_path,env=env,capture_output=True,text=True)
    assert process.returncode==0,process.stderr
    assert '--workspace' in process.stdout and '--legacy-root' in process.stdout
