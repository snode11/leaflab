import importlib.util
import json
import sys
import time
from pathlib import Path

import pytest


def module():
    assert importlib.util.find_spec('experiments.leaf_reference.launch') is not None, 'detached launcher missing'
    from experiments.leaf_reference import launch
    return launch


def test_detach_survives_caller_and_has_no_terminal_input(tmp_path):
    launch = module()
    marker = tmp_path / 'done.json'
    code = ('import os,sys,time,json;from pathlib import Path;time.sleep(.1);'
            'Path('+repr(str(marker))+').write_text(json.dumps({"session":os.getsid(0),"pid":os.getpid(),"stdin":sys.stdin.read()}))')
    process = launch.detach([sys.executable, '-c', code], tmp_path / 'run.log')
    process.wait(timeout=5)
    value=json.loads(marker.read_text())
    assert value['session'] == value['pid']
    assert value['stdin'] == ''


def test_refuses_to_overwrite_existing_launch_log(tmp_path):
    launch=module()
    log=tmp_path/'run.log'; log.write_text('keep')
    with pytest.raises(FileExistsError):
        launch.detach([sys.executable,'-c','pass'], log)
    assert log.read_text()=='keep'
