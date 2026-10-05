"""No NVIDIA commands: strict CSV parsing and owned fake process tests."""
import pytest
import subprocess
import sys
import time
from types import SimpleNamespace

from experiments.leaf_second_opinion import cuda_monitor as monitor
from experiments.leaf_second_opinion.contracts import CollectionError

GPU = "GPU-11111111-2222-3333-4444-555555555555"
PCI = "00000000:01:00.0"
LINE = f"{GPU}, {PCI}, Fake GPU, 555.1, 10240, 123\n".encode()


def test_exact_gpu_sample():
    value = monitor.parse_sample(LINE, GPU, PCI)
    assert value["used_bytes"] == 123*2**20
    assert value["total_bytes"] == 10240*2**20
    assert value["driver"] == "555.1"


@pytest.mark.parametrize("raw", [b"N/A\n", LINE.replace(b"123", b"N/A"),
    LINE.replace(b"123", b"nan"), LINE.replace(b"123", b"-1"),
    LINE.replace(b"123", b"24577"), LINE.replace(b"11111111", b"00000000"),
    LINE.replace(b"01:00.0", b"02:00.0"), LINE+b"extra", b"x"*4097])
def test_gpu_sample_refuses(raw):
    with pytest.raises(CollectionError): monitor.parse_sample(raw, GPU, PCI)


def launch_fake(*args):
    script = 'import sys,time\nwhile True:\n print('+repr(LINE.decode().strip())+',flush=True)\n time.sleep(.05)'
    return subprocess.Popen([sys.executable, '-u', '-c', script], stdout=subprocess.PIPE,
                            stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL)


def test_fake_telemetry_owned_and_drained(monkeypatch):
    monkeypatch.setattr(monitor, '_launch_telemetry', launch_fake)
    check = monitor.CudaMonitor(GPU, PCI, deadline=time.monotonic()+5)
    result = check.sample(())
    assert result['gpu']['gpu_uuid'] == GPU
    assert result['samples'] >= 1
    cleanup = check.drain((), deadline=time.monotonic()+1)
    assert cleanup['ok'] and cleanup['remaining'] == 0
    assert check.telemetry.poll() is not None


def test_stale_telemetry_stops(monkeypatch):
    def once(*args):
        return subprocess.Popen([sys.executable, '-u', '-c',
            'import time;print('+repr(LINE.decode().strip())+',flush=True);time.sleep(10)'],
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL)
    monkeypatch.setattr(monitor, '_launch_telemetry', once)
    check = monitor.CudaMonitor(GPU, PCI, deadline=time.monotonic()+5)
    try:
        time.sleep(.27)
        with pytest.raises(CollectionError): check.sample(())
    finally:
        result = check.drain((), deadline=time.monotonic()+1)
    assert not result['ok'] and result['unknown'] and result['remaining'] is None


def test_lost_host_visibility_sticky_after_reap(monkeypatch):
    monkeypatch.setattr(monitor, '_launch_telemetry', launch_fake)
    check=monitor.CudaMonitor(GPU,PCI,deadline=time.monotonic()+5)
    class Lost:
        def memory_info(self):raise PermissionError('lost visibility')
    check.parent=Lost()
    with pytest.raises(CollectionError):check.sample(())
    result=check.drain((),deadline=time.monotonic()+1)
    assert not result['ok'] and result['unknown'] and result['remaining'] is None
    assert check.telemetry.poll() is not None


def test_stdout_close_failure_is_sticky(monkeypatch):
    monkeypatch.setattr(monitor, '_launch_telemetry', launch_fake)
    check=monitor.CudaMonitor(GPU,PCI,deadline=time.monotonic()+5)
    stream=check.telemetry.stdout
    class BadClose:
        def close(self):raise OSError('private close failure')
    check.telemetry.stdout=BadClose()
    try:
        result=check.drain((),deadline=time.monotonic()+1)
        assert not result['ok'] and result['unknown'] and result['remaining'] is None
    finally:stream.close()


def test_unobserved_exited_root_is_not_proof_of_no_descendants(monkeypatch):
    monkeypatch.setattr(monitor,'_launch_telemetry',launch_fake)
    check=monitor.CudaMonitor(GPU,PCI,deadline=time.monotonic()+5)
    child=subprocess.Popen([sys.executable,'-c','pass'])
    child.wait(timeout=2)
    result=check.drain((child,),deadline=time.monotonic()+1)
    assert result['unknown'] and result['remaining'] is None


@pytest.mark.parametrize('failure', ['terminate','kill','wait','pid_reused'])
def test_descendant_errors_never_skip_direct_reap(monkeypatch,failure):
    monkeypatch.setattr(monitor,'_launch_telemetry',launch_fake)
    check=monitor.CudaMonitor(GPU,PCI,deadline=time.monotonic()+5)
    signals=[]
    class Child:
        pid=999999
        def is_running(self):return failure!='pid_reused'
        def terminate(self):
            signals.append('terminate')
            if failure=='terminate':raise PermissionError('generated')
        def kill(self):
            signals.append('kill')
            if failure=='kill':raise PermissionError('generated')
    child=Child()
    check.owned[(child.pid,1)]=(child,check.telemetry.pid)
    def waiting(children,timeout):
        if failure=='wait':raise PermissionError('generated')
        return [],list(children)
    monkeypatch.setattr(check.psutil,'wait_procs',waiting)
    result=check.drain((),deadline=time.monotonic()+1)
    assert check.telemetry.poll() is not None
    if failure=='pid_reused':assert not signals
    else:assert result['unknown'] and result['remaining'] is None


def test_host_cap_refuses_with_retained_uncertainty(monkeypatch):
    monkeypatch.setattr(monitor,'_launch_telemetry',launch_fake)
    check=monitor.CudaMonitor(GPU,PCI,deadline=time.monotonic()+5)
    check.parent=SimpleNamespace(memory_info=lambda:SimpleNamespace(rss=monitor.HOST_CAP+1))
    with pytest.raises(CollectionError):check.sample(())
    assert check.drain((),deadline=time.monotonic()+1)['unknown']


def test_interrupt_after_telemetry_creation_reaps_and_preserves_interrupt(monkeypatch):
    children=[]
    def launch(*args):
        child=launch_fake();children.append(child);return child
    monkeypatch.setattr(monitor,'_launch_telemetry',launch)
    interrupt=KeyboardInterrupt('generated constructor interrupt')
    def interrupted(*args):raise interrupt
    monkeypatch.setattr(monitor.os,'set_blocking',interrupted)
    try:
        with pytest.raises(KeyboardInterrupt) as caught:
            monitor.CudaMonitor(GPU,PCI,deadline=time.monotonic()+5)
        assert caught.value is interrupt
        assert children and all(child.poll() is not None for child in children)
        assert caught.value.cleanup==dict(ok=False,unknown=True,remaining=None)
    finally:
        for child in children:
            if child.poll() is None:child.kill()
            child.wait(timeout=2)
            child.stdout.close()


def test_interrupt_during_drain_still_reaps_all_direct_children(monkeypatch):
    monkeypatch.setattr(monitor,'_launch_telemetry',launch_fake)
    check=monitor.CudaMonitor(GPU,PCI,deadline=time.monotonic()+5)
    child=subprocess.Popen([sys.executable,'-c','import time;time.sleep(10)'])
    check.sample((child,))
    interrupt=KeyboardInterrupt('generated wait interruption')
    def interrupted(*args,**kwargs):raise interrupt
    monkeypatch.setattr(check.psutil,'wait_procs',interrupted)
    try:
        with pytest.raises(KeyboardInterrupt) as caught:
            check.drain((child,),deadline=time.monotonic()+1)
        assert caught.value is interrupt
        assert child.poll() is not None and check.telemetry.poll() is not None
        assert check.failed and caught.value.cleanup['unknown']
    finally:
        for process in (child,check.telemetry):
            if process.poll() is None:process.kill()
            process.wait(timeout=2)
        check.telemetry.stdout.close()


@pytest.mark.parametrize('case',['accounted','cap','visibility','identity'])
def test_shared_tracker_is_accounted_but_never_signalled(monkeypatch,case):
    monkeypatch.setattr(monitor,'_launch_telemetry',launch_fake)
    monkeypatch.setattr(monitor,'_tracker_pid',lambda:None,raising=False)
    check=monitor.CudaMonitor(GPU,PCI,deadline=time.monotonic()+5)
    process_factory=check.psutil.Process
    class Tracker:
        pid=999998
        created=1.
        def create_time(self):return self.created
        def is_running(self):return True
        def memory_info(self):
            if case=='visibility':raise PermissionError('generated tracker visibility')
            return SimpleNamespace(rss=monitor.HOST_CAP+1 if case=='cap' else 7*2**20)
        def kill(self):pytest.fail('shared interpreter tracker signalled')
        def terminate(self):pytest.fail('shared interpreter tracker signalled')
    tracker=Tracker()
    check.psutil=SimpleNamespace(Process=lambda pid:tracker if pid==tracker.pid else process_factory(pid),
        NoSuchProcess=check.psutil.NoSuchProcess,wait_procs=check.psutil.wait_procs)
    monkeypatch.setattr(monitor,'_tracker_pid',lambda:tracker.pid)
    try:
        if case in ('cap','visibility'):
            with pytest.raises(CollectionError):check.sample(())
        else:
            report=check.sample(())
            assert report['shared_interpreter_tracker_rss_bytes']==7*2**20
            assert report['peak_observed_host_rss_bytes']>=check.parent.memory_info().rss+7*2**20
            if case=='identity':
                tracker.created=2.
                with pytest.raises(CollectionError):check.sample(())
        assert all(child.pid!=tracker.pid for child,owner in check.owned.values())
    finally:
        result=check.drain((),deadline=time.monotonic()+1)
    assert result['ok']==(case=='accounted')
