"""Public inactive commands stay metadata-only; no model or device operations."""
import subprocess
import sys
import os
import shutil
from pathlib import Path

import pytest


def test_source_command_help_and_missing_authority(tmp_path):
    script = Path(__file__).resolve().parents[2]/'scripts/second_opinion_source_campaign.py'
    help_result = subprocess.run([sys.executable,str(script),'--help'],capture_output=True,text=True)
    assert help_result.returncode == 0
    assert 'check' in help_result.stdout and 'inspect' in help_result.stdout
    result = subprocess.run([sys.executable,str(script),'run'],capture_output=True,text=True)
    assert result.returncode == 2
    assert '--expected-approval-sha256' in result.stderr
    assert not list(tmp_path.iterdir())


def test_module_import_is_lazy():
    script = """
import sys
from experiments.leaf_second_opinion import source_campaign
assert not any(k.split('.')[0] in {'torch','transformers','sklearn','PIL','psutil'} for k in sys.modules)
"""
    result = subprocess.run([sys.executable,'-c',script],capture_output=True,text=True)
    assert result.returncode == 0, result.stderr


def test_native_entry_requires_exact_arguments(monkeypatch):
    from experiments.leaf_second_opinion import native, source_campaign
    received = []
    monkeypatch.setattr(source_campaign,'run_source_campaign',lambda *args,**kwargs:received.append((args,kwargs)))
    native.collect_native(package_root='package',run_manifest='manifest',approval_path='approval',
                          expected_approval_sha256='a'*64)
    assert received[0][0] == ('package','manifest','approval','a'*64)


def test_cli_captures_only_closed_startup_failure_stage(monkeypatch, capsys):
    from scripts import second_opinion_source_campaign as cli
    from experiments.leaf_second_opinion import source_campaign as c
    def refuse(*args, **kwargs):
        raise c.CampaignFailure('writer_start', 'writer_protocol')
    monkeypatch.setattr(c, 'run_source_campaign', refuse)
    assert cli.main(['run', '--package-root', '/generated', '--run-manifest', '/generated/m',
        '--approval', '/generated/a', '--expected-approval-sha256', 'a'*64]) == 3
    err = capsys.readouterr().err
    assert 'stage=writer_start' in err and 'cleanup=writer_protocol' in err
    assert '/generated' not in err


def test_cli_retains_closed_primary_lifecycle_separate_from_cleanup(monkeypatch, capsys):
    from scripts import second_opinion_source_campaign as cli
    from experiments.leaf_second_opinion import source_campaign as c
    def refuse(*args, **kwargs):
        raise c.CampaignFailure('collection', 'direct_drain', lifecycle=dict(
            phase='worker_exit', reason='timeout', last_attempt_acked=True,
            close_sent=True, close_acked=True, worker_reaped=False))
    monkeypatch.setattr(c, 'run_source_campaign', refuse)
    assert cli.main(['run', '--package-root', '/generated', '--run-manifest', '/generated/m',
        '--approval', '/generated/a', '--expected-approval-sha256', 'a'*64]) == 3
    err = capsys.readouterr().err
    assert 'phase=worker_exit; reason=timeout' in err
    assert 'stage=collection; cleanup=direct_drain' in err
    assert '/generated' not in err


def test_cli_revalidates_mutated_diagnostic_without_raw_output(monkeypatch, capsys):
    from scripts import second_opinion_source_campaign as cli
    from experiments.leaf_second_opinion import source_campaign as c
    def refuse(*args, **kwargs):
        error = c.CampaignFailure('collection')
        error.lifecycle = {'phase': 'SECRET /private/path'}
        raise error
    monkeypatch.setattr(c, 'run_source_campaign', refuse)
    assert cli.main(['run', '--package-root', '/generated', '--run-manifest', '/generated/m',
        '--approval', '/generated/a', '--expected-approval-sha256', 'a'*64]) == 3
    assert 'SECRET' not in capsys.readouterr().err


@pytest.mark.parametrize('command', ['help', 'check', 'run'])
def test_ordinary_cli_does_not_mutate_source_payload(tmp_path, command):
    repository = Path(__file__).resolve().parents[2]
    payload = tmp_path/'code'
    names = ['scripts/second_opinion_source_campaign.py'] + [
        f'experiments/leaf_second_opinion/{name}.py' for name in
        ('__init__','contracts','admission','source_campaign','cuda_monitor','cuda_kit')]
    for name in names:
        target = payload/name
        target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(repository/name,target)
    before = {name:(payload/name).read_bytes() for name in names}
    args = ['--help'] if command == 'help' else [command,
        '--package-root',str(payload),'--run-manifest',str(tmp_path/'missing-manifest.json'),
        '--approval',str(tmp_path/'missing-approval.json'),'--expected-approval-sha256','a'*64]
    # Deliberately no -B, inherited PYTHONPATH, or PYTHONDONTWRITEBYTECODE.
    result = subprocess.run([sys.executable,str(payload/names[0]),*args],cwd=tmp_path,
                            env={'PATH':os.defpath},capture_output=True,text=True)
    assert result.returncode == (0 if command == 'help' else 3), result.stderr
    assert not list(payload.rglob('__pycache__'))
    assert sorted(p.relative_to(payload).as_posix() for p in payload.rglob('*') if p.is_file()) == sorted(names)
    assert before == {name:(payload/name).read_bytes() for name in names}
