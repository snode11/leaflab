"""Local fake/dummy-process launcher checks, never a scientific campaign."""
import importlib
import json
import subprocess
import sys
import time

import pytest


def module():
    return importlib.import_module('experiments.leaf_reference.cross_source_campaign_launch')


def test_supervisor_reports_success_without_terminal_input(tmp_path):
    result = module().supervise([sys.executable, '-B', '-c', 'print("generated worker")'],
        deadline=time.time()+10, status_path=tmp_path/'supervisor.json')
    assert result['status'] == 'complete' and result['returncode'] == 0
    assert json.loads((tmp_path/'supervisor.json').read_text()) == result


def test_process_group_timeout_stops_worker_and_descendant(tmp_path):
    sentinel = tmp_path/'escaped.txt'
    child = f"import time,pathlib; time.sleep(2); pathlib.Path({str(sentinel)!r}).write_text('escaped')"
    parent = f"import subprocess,sys,time; subprocess.Popen([sys.executable,'-B','-c',{child!r}]); time.sleep(20)"
    result = module().supervise([sys.executable, '-B', '-c', parent],
        deadline=time.time()+.3, status_path=tmp_path/'supervisor.json')
    assert result['status'] == 'timed_out' and result['returncode'] != 0
    time.sleep(2)
    assert not sentinel.exists()


def test_detach_flags_and_handoff(tmp_path, monkeypatch):
    m = module(); config = tmp_path/'config.json'
    config.write_text(json.dumps({'output_dir': str(tmp_path/'campaign'), 'source_manifest': str(tmp_path/'source'),
                                 'heldout_manifest': str(tmp_path/'held'), 'encoder_weights': None}))
    monkeypatch.setattr(m, 'prepare_launch', lambda *a, **k: dict(
        deadline_utc=m._utc(time.time()+20), output_dir=str(tmp_path/'campaign')))
    seen = {}
    class Child:
        pid = 12345
    def popen(argv, **kwargs):
        seen.update(argv=argv, **kwargs); return Child()
    monkeypatch.setattr(m.subprocess, 'Popen', popen)
    result = m.launch_campaign(config)
    assert result['pid'] == 12345 and result['session_id'] == 12345
    assert seen['start_new_session'] and seen['stdin'] == subprocess.DEVNULL
    assert seen['stderr'] == subprocess.STDOUT and seen['pass_fds']
    assert '--supervise' in seen['argv']
    assert 'log' in result and 'output_dir' in result


def test_cli_help_does_not_import_ml():
    script = "import sys; from experiments.leaf_reference.cross_source_campaign_launch import main; "
    script += "\ntry: main(['--help'])\nexcept SystemExit as e: assert e.code==0\n"
    script += "assert not any(k in sys.modules for k in ('torch','torchvision','PIL'))"
    subprocess.run([sys.executable, '-B', '-c', script], check=True)


def test_inherited_lock_survives_launcher_descriptor_close(tmp_path):
    from experiments.leaf_reference.cross_source_campaign import campaign_lock
    out = tmp_path/'campaign'
    with campaign_lock(out, suffix='launch') as fd:
        child = subprocess.Popen([sys.executable, '-B', '-c', 'import time; time.sleep(.5)'],
            pass_fds=(fd,), start_new_session=True, stdin=subprocess.DEVNULL)
    try:
        with pytest.raises(ValueError, match='active'):
            with campaign_lock(out, suffix='launch'): pytest.fail('detached lock released')
    finally:
        child.wait(timeout=5)
    with campaign_lock(out, suffix='launch'): pass
