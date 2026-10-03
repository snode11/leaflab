import os
import subprocess
import sys
import socket

import pytest


def test_incumbent_help_is_lazy():
    code = '''import runpy, sys
sys.argv=['incumbent_launch','--help']
try: runpy.run_module('experiments.leaf_interactive.incumbent_launch',run_name='__main__')
except SystemExit as error: assert error.code == 0
assert not any(n in sys.modules for n in ('torch','torchvision','numpy'))
'''
    result=subprocess.run([sys.executable,'-c',code],capture_output=True,text=True,
                          env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1'))
    assert result.returncode==0,result.stderr
    assert '--manifest-sha256' in result.stdout


def test_occupied_port_before_runtime(monkeypatch):
    import experiments.leaf_interactive.incumbent_launch as launch
    monkeypatch.setattr(launch,'load_runtime',lambda *a,**kw:pytest.fail('occupied port reached runtime'))
    with socket.socket() as port:
        port.bind(('127.0.0.1',0))
        port.listen()
        with pytest.raises(ValueError,match='port'):
            launch.build_server('/missing','a'*64,port=port.getsockname()[1])


def test_invalid_manifest_never_loads_model(tmp_path,monkeypatch):
    import builtins
    from experiments.leaf_interactive.incumbent_launch import load_runtime
    original=builtins.__import__
    def guard(name,*a,**kw):
        if name in ('torch','experiments.leaf_reference.cross_source_train'):
            pytest.fail('invalid manifest reached model')
        return original(name,*a,**kw)
    monkeypatch.setattr(builtins,'__import__',guard)
    path=tmp_path/'manifest.json'
    path.write_text('{}')
    with pytest.raises(ValueError):
        load_runtime(path,expected_sha256='f'*64)
