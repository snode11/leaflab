"""Generated checks for the explicitly approved fast restart, never GPU tests."""
import importlib.util
import sys
from pathlib import Path

import pytest


def operator():
    root=Path(__file__).resolve().parents[3]/'outputs/leaf_recognition/automatic_20261013'
    path=root/'launch_fast_restart.py'
    assert path.exists(), 'Explicit fast restart operator missing'
    spec=importlib.util.spec_from_file_location('leaflab_fast_restart',path)
    module=importlib.util.module_from_spec(spec)
    sys.path.insert(0,str(root))
    try:spec.loader.exec_module(module)
    finally:sys.path.pop(0)
    return module


def stat(pid,ppid,ticks=1322505981):
    fields=['S',str(ppid),'3530','3530']+['0']*15+[str(ticks)]+['0']*10
    return f'{pid} (python) '+' '.join(fields)


def test_restart_uses_fixed_package_original_complete_baseline_and_fresh_output():
    m=operator();cmd=m.training_command()
    assert cmd[cmd.index('--manifest')+1].endswith('/package-v6/manifest.json')
    assert cmd[cmd.index('--output')+1].endswith('/run7')
    assert cmd[cmd.index('--completed-from')+1].endswith('/run4')
    assert cmd[cmd.index('--completed-receipt')+1].endswith('/completed-handoff5.json')
    assert m.RESEARCH_END==1791927534 and m.COMPUTE_END==1791928734


def test_watcher_cancellation_only_accepts_original_births_and_command():
    m=operator()
    command=(str(m.ROOT/'launch_layout_boundary.py')+'\0watch\0').encode()
    m.check_watcher(3530,stat(3530,1),command)
    m.check_watcher(3531,stat(3531,3530),command)
    for pid,raw,cmd in [(3530,stat(3530,2),command),(3531,stat(3531,3530,1),command),
                         (3531,stat(3531,3530),command.replace(b'watch',b'transition'))]:
        with pytest.raises(ValueError):m.check_watcher(pid,raw,cmd)


def test_restart_refuses_competing_or_previously_entered_releases(tmp_path):
    m=operator();m.require_unreleased(tmp_path)
    for name in ('boundary-stop5-layout.json','release6.json','launch6.json',
                 'restart-stop5.json','release7.json','launch7.json','run7.preparation.json','run7'):
        path=tmp_path/name;path.touch()
        with pytest.raises(FileExistsError):m.require_unreleased(tmp_path)
        path.unlink()


def test_runtime_comparison_accounts_for_full_restart_not_remaining_fraction():
    m=operator()
    estimate=m.compare_time({'fit_steps':748,'fit_total':1740,'train_seconds':5966.876615487039},2.580200)
    assert estimate['old_training_remaining_seconds']==pytest.approx(7913.291982)
    assert estimate['new_full_training_projection_seconds']==pytest.approx(561.1935)
    assert estimate['restart_faster'] is True
    assert m.compare_time({'fit_steps':1739,'fit_total':1740,'train_seconds':13912},2.5802)['restart_faster'] is False


def test_cancel_waits_for_watcher_absence_and_rejects_late_transition(tmp_path,monkeypatch):
    m=operator();proc=tmp_path/'proc';proc.mkdir();m.PROC=proc;m.ROOT=tmp_path
    for pid,ppid in ((3530,1),(3531,3530)):
        d=proc/str(pid);d.mkdir();(d/'stat').write_text(stat(pid,ppid))
        (d/'cmdline').write_bytes((str(tmp_path/'launch_layout_boundary.py')+'\0watch\0').encode())
    recorded=[]
    monkeypatch.setattr(m,'write',lambda name,value:recorded.append(name))
    def signal(group,sig):
        assert group==3530
        for pid in (3530,3531):
            d=proc/str(pid)
            (d/'stat').unlink();(d/'cmdline').unlink();d.rmdir()
        (tmp_path/'release6.json').write_text('{}')
    monkeypatch.setattr(m.os,'killpg',signal)
    with pytest.raises(FileExistsError):m.cancel_watcher()
    assert recorded==['watcher-cancel7.json']
