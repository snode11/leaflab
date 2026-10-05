"""Actual spawned children/channels/writer, generated metadata and telemetry only."""
import json
import multiprocessing
import subprocess
import sys
import time
from pathlib import Path

import pytest

from experiments.leaf_second_opinion import source_campaign as campaign
from experiments.leaf_second_opinion import cuda_monitor
from experiments.leaf_second_opinion.contracts import CollectionError
from test_source_campaign import authority_files


def slow_value():
    time.sleep(.4)
    return 'generated startup pause'


class SlowUnpickle:
    def __reduce__(self):
        return slow_value, ()


class SlowPickle:
    def __reduce__(self):
        time.sleep(.3)
        return str, ('generated slow parent serialization',)


def generated_telemetry(gpu):
    line = f'{gpu}, 00000000:01:00.0, GENERATED, 0, 24564, 1'
    return subprocess.Popen([sys.executable, '-B', '-u', '-c',
        f'import time\nwhile True:\n print({line!r}, flush=True)\n time.sleep(.03)'],
        stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)


@pytest.fixture
def real_monitor(monkeypatch):
    monkeypatch.setattr(cuda_monitor, '_launch_telemetry', generated_telemetry)


def test_delayed_full_bundle_writer_start_keeps_real_monitor_live(authority_files, monkeypatch, real_monitor):
    c, package, mp, ap, manifest, _, save, _ = authority_files
    original = c._bundle
    monkeypatch.setattr(c, '_bundle', lambda context: dict(
        startup_probe=SlowUnpickle(), **original(context), generated_padding=b'x'*1_000_000))
    calls = []

    def stop_at_model(*args, **kwargs):
        calls.append(1)
        raise CollectionError('generated model boundary; no model')

    monkeypatch.setattr(c, '_spawn_model', stop_at_model)
    with pytest.raises(CollectionError):
        c.run_source_campaign(package, mp, ap, save())
    assert calls == [1], 'startup monitor failed before the first reserved model boundary'
    candidate = json.loads((Path(manifest['output_root'])/'campaign.json').read_bytes())
    assert candidate['counts'] == dict(loads=1, attempts=0, fits=0)
    assert candidate['computation_status'] == 'partial'
    assert candidate['writer_completion_confirmed'] is False


def startup_target(sock, kind, probe, padding):
    from experiments.leaf_second_opinion.cuda_kit import Channel
    try:
        Channel(sock).send({'kind':'generated_target', 'role':kind}, time.monotonic()+3, lambda:None)
    finally:
        sock.close()


def mark_target(sock, marker, probe, padding):
    Path(marker).write_text('generated target entered')
    sock.close()


@pytest.mark.parametrize('kind', ['writer', 'model', 'analysis'])
def test_shared_startup_transfer_polls_until_child_activation(monkeypatch, real_monitor, kind):
    monitor = cuda_monitor.CudaMonitor('GPU-00000000-0000-0000-0000-000000000001',
        '00000000:01:00.0', deadline=time.monotonic()+8)
    owned, channels = [], []
    def register(process, channel):
        owned.append(process); channels.append(channel)
    def check():
        monitor.sample(tuple(owned))
    try:
        process, channel = campaign._start_worker(startup_target,
            (kind, SlowUnpickle(), b'x'*1_000_000), time.monotonic()+4, check, register)
        assert channel.receive(time.monotonic()+2, check) == {'kind':'generated_target', 'role':kind}
        process.join(timeout=1)
        assert process.exitcode == 0
        assert monitor.samples > 3 and monitor.max_gap <= cuda_monitor.STALE
    finally:
        monitor.drain(tuple(owned), deadline=time.monotonic()+2)
        for channel in channels: channel.sock.close()


def test_pending_ready_on_monitor_failure_finalizes_zero_load_without_resuming(
        authority_files, monkeypatch, real_monitor):
    c, package, mp, ap, manifest, _, save, _ = authority_files
    output = Path(manifest['output_root'])
    activation_consumed = []
    original_start = c._start_worker
    def start(*args):
        result = original_start(*args)
        activation_consumed.append(True)
        return result
    monkeypatch.setattr(c, '_start_worker', start)
    class FailureBeforeReady(cuda_monitor.CudaMonitor):
        triggered = False
        def sample(self, processes):
            if (activation_consumed and not self.closed and not self.triggered
                    and (output/'collection/run.json').exists()):
                self.triggered = True
                self.failed = True
                raise CollectionError('generated SECRET/path/key must not persist')
            return super().sample(processes)
    monkeypatch.setattr(c, 'CudaMonitor', FailureBeforeReady)
    monkeypatch.setattr(c, '_spawn_model', lambda *a, **k: pytest.fail('science resumed'))
    with pytest.raises(CollectionError) as caught:
        c.run_source_campaign(package, mp, ap, save())
    candidate = json.loads((output/'campaign.json').read_bytes())
    assert candidate['counts'] == dict(loads=0, attempts=0, fits=0)
    assert candidate['cleanup']['unknown'] is True
    events = [json.loads(p.read_bytes()) for p in sorted((output/'control').glob('*.json'))]
    failures = [e['value']['failure_stage'] for e in events if e['kind']=='supervision']
    assert failures == ['writer_ready']
    assert getattr(caught.value, 'stage', None) == 'writer_ready'
    assert 'SECRET' not in str(caught.value)
    assert all(b'SECRET' not in p.read_bytes() for p in output.rglob('*') if p.is_file())


def test_lost_activation_ack_is_not_read_as_ready(authority_files, monkeypatch, real_monitor):
    c, package, mp, ap, manifest, _, save, _ = authority_files
    receive = c.Channel.receive
    def lose_ack(channel, deadline, check):
        result = receive(channel, deadline, check)
        if result == {'kind':'activated'}:
            raise CollectionError('generated SECRET activation loss')
        return result
    monkeypatch.setattr(c.Channel, 'receive', lose_ack)
    monkeypatch.setattr(c, '_spawn_model', lambda *a, **k: pytest.fail('science resumed'))
    with pytest.raises(CollectionError) as caught:
        c.run_source_campaign(package, mp, ap, save())
    assert caught.value.stage == 'writer_start'
    assert caught.value.cleanup_stage == 'writer_protocol'
    assert not (Path(manifest['output_root'])/'campaign.json').exists()
    assert 'SECRET' not in str(caught.value)


def ready_then_load(sock):
    channel = campaign.Channel(sock)
    end = time.monotonic()+4
    try:
        channel.send({'kind':'ready'}, end, lambda:None)
        assert channel.receive(end, lambda:None) == {'op':'load'}
        channel.send({'kind':'loaded'}, end, lambda:None)
    finally:
        sock.close()


def test_activation_ack_and_target_ready_coalesce_without_losing_target_frame(monkeypatch, real_monitor):
    monitor = cuda_monitor.CudaMonitor('GPU-00000000-0000-0000-0000-000000000001',
        '00000000:01:00.0', deadline=time.monotonic()+8)
    owned, channels = [], []
    original_receive = campaign.Channel.receive
    def delay_activation_read(channel, deadline, check):
        if getattr(channel, '_test_bootstrapped', False):
            channel._test_bootstrapped = False
            time.sleep(.08)  # Let activated and target READY queue on the real socket.
        result = original_receive(channel, deadline, check)
        if result == {'kind':'bootstrapped'}: channel._test_bootstrapped = True
        return result
    monkeypatch.setattr(campaign.Channel, 'receive', delay_activation_read)
    def register(process, channel): owned.append(process); channels.append(channel)
    def check(): monitor.sample(tuple(owned))
    try:
        process, channel = campaign._start_worker(ready_then_load, (), time.monotonic()+4, check, register)
        assert channel.buffer, 'test must actually coalesce activated and READY frames'
        assert channel.receive(time.monotonic()+1, check) == {'kind':'ready'}
        channel.send({'op':'load'}, time.monotonic()+1, check)
        assert channel.receive(time.monotonic()+1, check) == {'kind':'loaded'}
        process.join(timeout=1)
        assert process.exitcode == 0
    finally:
        monitor.drain(tuple(owned), deadline=time.monotonic()+2)
        for channel in channels: channel.sock.close()


def malformed_writer(sock, bundle):
    writer = campaign._CampaignWriter(campaign._child_context(bundle))
    channel = campaign.Channel(sock)
    try:
        channel.send({'kind':'ready', 'extra':'SECRET'}, bundle['deadline'], writer.check_budget)
        channel.receive(bundle['deadline'], writer.check_budget)
    finally:
        writer.close(); sock.close()


def test_malformed_ready_refuses_without_cleanup_rpc_or_dispatch(authority_files, monkeypatch, real_monitor):
    c, package, mp, ap, manifest, _, save, _ = authority_files
    monkeypatch.setattr(c, '_writer_worker', malformed_writer)
    monkeypatch.setattr(c, '_spawn_model', lambda *a, **k: pytest.fail('science dispatched'))
    with pytest.raises(CollectionError) as caught:
        c.run_source_campaign(package, mp, ap, save())
    assert getattr(caught.value, 'stage', None) == 'writer_ready'
    assert getattr(caught.value, 'cleanup_stage', None) == 'writer_protocol'
    assert not list((Path(manifest['output_root'])/'control').glob('*.json'))
    assert 'SECRET' not in str(caught.value)


def test_startup_deadline_cannot_activate_target(monkeypatch, real_monitor, tmp_path):
    monitor = cuda_monitor.CudaMonitor('GPU-00000000-0000-0000-0000-000000000001',
        '00000000:01:00.0', deadline=time.monotonic()+5)
    owned, channels = [], []
    before = {p.pid for p in multiprocessing.active_children()}
    marker = tmp_path/'target-entered'
    def register(process, channel): owned.append(process); channels.append(channel)
    try:
        with pytest.raises(CollectionError):
            campaign._start_worker(mark_target, (str(marker), SlowUnpickle(), b'x'*1_000_000),
                time.monotonic()+.15, lambda:monitor.sample(tuple(owned)), register)
    finally:
        monitor.drain(tuple(owned), deadline=time.monotonic()+2)
        for channel in channels: channel.sock.close()
    assert {p.pid for p in multiprocessing.active_children()} == before
    assert not marker.exists()


def test_model_bootstrap_deadline_is_not_worker_lifetime(monkeypatch):
    observed = []
    monkeypatch.setattr(campaign, '_start_worker', lambda *args: observed.append(args))
    campaign._spawn_model({'generated':True}, 0, 14400., startup_deadline=600.,
        check=lambda:None, register=lambda *args:None)
    target, args, bootstrap_deadline, _, _ = observed[0]
    assert target is campaign._model_worker
    assert args[2] == 14400.
    assert bootstrap_deadline == 600.


@pytest.mark.parametrize('case', ['oversize', 'cancel', 'parent_gap'])
def test_bootstrap_refusals_before_spawn_do_not_reset_monitor(monkeypatch, real_monitor, case):
    monitor = cuda_monitor.CudaMonitor('GPU-00000000-0000-0000-0000-000000000001',
        '00000000:01:00.0', deadline=time.monotonic()+5)
    owned = []
    def check():
        if case == 'cancel': raise CollectionError('generated cancellation')
        monitor.sample(())
    args = (b'x'*(campaign.BOOTSTRAP_BYTES+1),) if case == 'oversize' else (SlowPickle(),)
    try:
        with pytest.raises(CollectionError):
            campaign._start_worker(startup_target,args,time.monotonic()+3,check,
                                   lambda *pair:owned.append(pair))
        assert owned == []
        if case == 'parent_gap':
            assert monitor.failed and monitor.max_gap > cuda_monitor.STALE
    finally:
        monitor.drain((), deadline=time.monotonic()+1)


def test_transfer_cancel_cleans_registered_child_without_target(monkeypatch, real_monitor, tmp_path):
    monitor = cuda_monitor.CudaMonitor('GPU-00000000-0000-0000-0000-000000000001',
        '00000000:01:00.0', deadline=time.monotonic()+5)
    owned, channels = [], []
    calls = 0
    marker = tmp_path/'target-entered'
    def register(process, channel): owned.append(process); channels.append(channel)
    def check():
        nonlocal calls
        monitor.sample(tuple(owned))
        if owned:
            calls += 1
            if calls >= 4: raise CollectionError('generated mid-transfer cancellation')
    try:
        with pytest.raises(CollectionError):
            campaign._start_worker(mark_target,(str(marker), SlowUnpickle(), b'x'*1_000_000),
                time.monotonic()+3, check, register)
        assert len(owned) == 1 and calls >= 4
    finally:
        monitor.drain(tuple(owned), deadline=time.monotonic()+2)
        for channel in channels: channel.sock.close()
    assert all(not child.is_alive() for child in owned)
    assert not marker.exists()


def test_expired_campaign_preserves_no_dispatch_and_bounded_cleanup(authority_files, monkeypatch, real_monitor):
    c, package, mp, ap, _, _, save, _ = authority_files
    context = c.verify_source_run(mp,ap,save(),package_root=package)
    c._state(context)['deadline'] = time.monotonic()+.15
    monkeypatch.setattr(c, '_spawn_model', lambda *a, **k: pytest.fail('late science dispatch'))
    started = time.monotonic()
    with pytest.raises(CollectionError):
        c._run_authorized(context,cancel=lambda:False)
    assert time.monotonic()-started < 2
