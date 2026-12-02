"""Generated identity and command checks for Main's single completed-arm switch."""
import importlib.util
import sys
from pathlib import Path

import pytest


def operator(name='launch_remaining.py'):
    root=Path(__file__).resolve().parents[3]/'outputs/leaf_recognition/automatic_20261013'
    path=root/name
    assert path.exists(),'Completed-arm operator missing'
    spec=importlib.util.spec_from_file_location('leaflab_remaining_operator',path)
    value=importlib.util.module_from_spec(spec)
    sys.path.insert(0,str(root))
    try:spec.loader.exec_module(value)
    finally:sys.path.pop(0)
    return value


def stat(pid=1358,ppid=1357,group=1357,session=1357,ticks=1321617246,state='R'):
    fields=[state,str(ppid),str(group),str(session)]+['0']*15+[str(ticks)]+['0']*10
    return f'{pid} (python) '+ ' '.join(fields)


def test_transition_only_targets_the_exact_current_worker():
    value=operator()
    command=b'python\0-m\0experiments.leaf_evidence_guided\0--output\0/workspace/leaflab_recognition_20261013_1418/run4\0'
    value.check_worker(stat(),command)
    for bad in (stat(pid=1359),stat(ppid=1),stat(group=77),stat(session=77),stat(ticks=1),stat(state='Z')):
        with pytest.raises(ValueError):value.check_worker(bad,command)
    with pytest.raises(ValueError):value.check_worker(stat(),command.replace(b'run4',b'run3'))


def test_remaining_command_reuses_only_a_sealed_complete_source_in_fresh_output():
    value=operator();command=value.training_command()
    assert command[command.index('--output')+1].endswith('/run5')
    assert command[command.index('--completed-from')+1].endswith('/run4')
    assert command[command.index('--completed-receipt')+1].endswith('/completed-handoff5.json')
    assert command[command.index('--source-root')+1].endswith('/package-v4/assets/source')
    assert command[command.index('--native-root')+1].endswith('/package-v4/assets/native')
    assert value.RESEARCH_END==1791913134


def test_explicit_eight_hour_operator_preserves_original_start_and_backup_reserve():
    value=operator('launch_remaining_8h.py')
    assert value.COMPUTE_END==1791928734
    assert value.RESEARCH_END==1791927534
    assert value.COMPUTE_END-1791899934==8*3600
    assert value.COMPUTE_END-value.RESEARCH_END==20*60
    assert value.training_command()[-1].endswith('/completed-handoff5.json')


def test_layout_transition_preserves_the_current_guided_arm_before_signalling():
    value=operator('launch_layout_boundary.py')
    command=b'python\0-m\0experiments.leaf_evidence_guided\0--output\0/workspace/leaflab_recognition_20261013_1418/run5\0'
    current=stat(pid=1947,ppid=1946,group=1946,session=1946,ticks=1322138150)
    value.check_worker(current,command)
    for bad in (stat(pid=1947,ppid=1,group=1946,session=1946,ticks=1322138150),current.replace('1322138150','1')):
        with pytest.raises(ValueError):value.check_worker(bad,command)
    with pytest.raises(ValueError):value.require_boundary(['whole_lora'])
    value.require_boundary(['whole_lora','region_lora'])
    command=value.training_command()
    assert command[command.index('--output')+1].endswith('/run6')
    assert command[command.index('--completed-from')+1].endswith('/run5')
    assert value.RESEARCH_END==1791927534 and value.COMPUTE_END==1791928734


def test_layout_boundary_watcher_expires_before_native_work_reserve():
    value=operator('launch_layout_boundary.py')
    assert hasattr(value,'watch_command'), 'Bounded boundary watcher missing'
    command=value.watch_command(value.RESEARCH_END-5000)
    assert command[:3]==['timeout','--signal=INT','--kill-after=5']
    assert int(command[3][:-1])<5000-1800
    assert command[-1]=='watch'
    with pytest.raises(ValueError):value.watch_command(value.RESEARCH_END-1800)
