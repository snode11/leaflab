"""Generated lifecycle only: real supervisor, writer, bootstrap and subprocesses."""
import ast
from dataclasses import replace
import inspect
import json
import os
from pathlib import Path
import time
from types import SimpleNamespace

import pytest

from experiments.leaf_second_opinion import source_campaign as c
from experiments.leaf_second_opinion.contracts import CollectionError, LABELS, TIMING_FIELDS
from test_source_campaign import authority_files, FakeMonitor, writer_context


def closing_worker(sock, case, deadline, result=None):
    channel = c.Channel(sock)
    try:
        assert channel.receive(deadline, lambda: None) == {'op': 'load'}
        channel.send({'kind': 'loaded', 'observation': {'generated': True}}, deadline, lambda: None)
        if result is not None:
            assert channel.receive(deadline, lambda: None)['op'] == 'predict'
            channel.send({'kind': 'result', 'value': result}, deadline, lambda: None)
        assert channel.receive(deadline, lambda: None) == {'op': 'close'}
        if case in ('no_ack', 'cleanup_failure'):
            return
        channel.send({'kind': 'closed'}, deadline, lambda: None)
        if case == 'slow': time.sleep(2)
        if case in ('hang', 'cancel', 'stale'): time.sleep(30)
        if case == 'nonzero': os._exit(7)
    finally:
        sock.close()


@pytest.mark.parametrize('case', ['immediate', 'slow', 'hang', 'nonzero', 'no_ack',
                                  'descendant', 'cancel', 'deadline', 'stale',
                                  'attempt_ack', 'close_send', 'cleanup_failure'])
def test_real_close_boundary_and_durable_failure(authority_files, monkeypatch, case):
    _, package, mp, ap, manifest, _, save, native = authority_files
    context = c.verify_source_run(mp, ap, save(), package_root=package)
    original_deadline = context.deadline_monotonic
    first = c._campaign_sessions(native)[0]
    first = replace(first, keys=first.keys[:1] if case in ('attempt_ack', 'close_send') else ())
    result = None
    if first.keys:
        item = next(row for row in native.source_items if row.image_id == first.keys[0].image_id)
        result = dict(status='valid', error_code=None, probabilities=[.7, .2, .1],
            predicted_label=LABELS[0], raw_text=None,
            view=dict(view_id=first.keys[0].view, original_sha256=item.image_sha256,
                encoded_sha256=item.image_sha256, rgb_sha256='a'*64, width=448, height=448,
                parameters={}, pillow_version='12.2.0'),
            timing={name: .01 if name == 'total' else None for name in TIMING_FIELDS})
    def one_session(_):
        yield first
        raise CollectionError('generated end of bounded slice SECRET /private/path')
    monkeypatch.setattr(c, '_campaign_sessions', one_session)
    after_ack, checks, spawned = [], [], []
    class Monitor(FakeMonitor):
        def __init__(self, *args, **kwargs):
            super().__init__()
            self.psutil = SimpleNamespace(NoSuchProcess=ProcessLookupError)
        def sample(self, processes):
            checks.append(time.monotonic())
            if (case == 'stale' and after_ack and len(after_ack) == 1
                    and time.monotonic()-after_ack[0] > .05):
                after_ack.append('failed')
                raise CollectionError('SECRET /private/path stale monitor')
            return self.report()
        def drain(self, processes, *, deadline):
            if case == 'cleanup_failure':
                raise CollectionError('SECRET /private/cleanup')
            return super().drain(processes, deadline=deadline)
    monitor = Monitor()
    monkeypatch.setattr(c, 'CudaMonitor', lambda *a, **k: monitor)
    def spawn(bundle, index, deadline, *, startup_deadline, check, register):
        spawned.append(index)
        process, channel = c._start_worker(closing_worker, (case, deadline, result),
                                           startup_deadline, check, register)
        if case == 'descendant':
            monitor.owned['generated'] = (SimpleNamespace(is_running=lambda: True), process.pid)
        return process, channel
    monkeypatch.setattr(c, '_spawn_model', spawn)
    receive = c.Channel.receive
    send = c.Channel.send
    pending = {}
    def mark_send(channel, message, deadline, check):
        pending[id(channel)] = message.get('op')
        if case == 'close_send' and message == {'op': 'close'}:
            raise CollectionError('SECRET /private/send')
        return send(channel, message, deadline, check)
    monkeypatch.setattr(c.Channel, 'send', mark_send)
    real_clock = c.time
    def mark_ack(channel, deadline, check):
        response = receive(channel, deadline, check)
        if case == 'attempt_ack' and pending.get(id(channel)) == 'finish_attempt':
            # The durable response exists, but its ACK is unknown to the parent.
            raise CollectionError('SECRET /private/writer-ack')
        if response == {'kind': 'closed'}:
            after_ack.append(time.monotonic())
            if case == 'deadline':
                # Advance only the supervisor's clock to its original work end;
                # child/transport clocks remain real. No deadline is extended.
                monkeypatch.setattr(c, 'time', SimpleNamespace(
                    monotonic=lambda: original_deadline-10))
        return response
    monkeypatch.setattr(c.Channel, 'receive', mark_ack)
    with pytest.raises(c.CampaignFailure) as caught:
        c._run_authorized(context, cancel=lambda: case == 'cancel' and bool(after_ack)
                          and time.monotonic()-after_ack[0] > .05)
    monkeypatch.setattr(c, 'time', real_clock)
    assert context.deadline_monotonic == original_deadline
    assert spawned == [0]
    output = Path(manifest['output_root'])
    events = [json.loads(p.read_bytes()) for p in sorted((output/'collection/events').glob('*.json'))]
    successes = [e for e in events if e['kind'] == 'load_result']
    assert len(successes) == (1 if case in ('immediate', 'slow') else 0)
    if successes:
        assert successes[0]['value']['worker_reaped'] is True
    else:
        expected = {'hang': ('worker_exit', 'timeout'), 'nonzero': ('worker_exit', 'nonzero_exit'),
                    'no_ack': ('close_ack', 'unconfirmed'), 'descendant': ('descendants', 'live_descendant'),
                    'cancel': ('worker_exit', 'cancelled'), 'deadline': ('worker_exit', 'deadline'),
                    'stale': ('worker_exit', 'check_refused'),
                    'attempt_ack': ('attempt_ack', 'unconfirmed'),
                    'close_send': ('close_send', 'unconfirmed'),
                    'cleanup_failure': ('close_ack', 'unconfirmed')}[case]
        detail = caught.value.lifecycle
        assert (detail['phase'], detail['reason']) == expected
        assert detail['last_attempt_acked'] is (case == 'close_send')
        assert detail['close_sent'] is (case not in ('attempt_ack', 'close_send'))
        assert detail['close_acked'] is (case not in ('no_ack', 'attempt_ack', 'close_send', 'cleanup_failure'))
        controls = [json.loads(p.read_bytes()) for p in sorted((output/'control').glob('*.json'))]
        retained = [e['value']['failure_lifecycle'] for e in controls if e['kind'] == 'supervision']
        assert retained == ([] if case == 'cleanup_failure' else [detail])
    assert caught.value.__context__ is None and caught.value.__cause__ is None
    assert 'SECRET' not in str(caught.value)
    assert all(b'SECRET' not in p.read_bytes() for p in output.rglob('*') if p.is_file())
    assert caught.value.cleanup_stage == ('drain' if case == 'cleanup_failure' else 'none')
    if case in ('attempt_ack', 'close_send'):
        assert len([event for event in events if event['kind'] == 'attempt_result']) == 1
    if case in ('slow', 'hang'):
        during = [tick for tick in checks if after_ack[0] <= tick < after_ack[0]+1.5]
        assert len(during) >= 20, 'reaping must continue monitoring'


def test_failure_detail_is_closed_before_cli_or_persistence():
    detail = dict(phase='worker_exit', reason='timeout', last_attempt_acked=True,
                  close_sent=True, close_acked=True, worker_reaped=False)
    assert c.CampaignFailure('collection', lifecycle=detail).lifecycle == detail
    for key, value in [('phase', '/private/SECRET'), ('reason', 'SECRET'),
                       ('close_acked', 1), ('extra', 'SECRET')]:
        with pytest.raises(CollectionError):
            c.CampaignFailure('collection', lifecycle=dict(detail, **{key: value}))


@pytest.mark.parametrize('remaining,late_exit', [(.007, False), (.071, False),
                                                (20., False), (20., True)])
def test_actual_nested_exit_clock_is_clipped_without_reserve_loss(remaining, late_exit):
    # Execute the unchanged nested production function with deterministic clocks.
    # Integration above separately covers real workers and durable writer effects.
    parent = ast.parse(inspect.getsource(c._run_authorized)).body[0]
    node = next(n for n in parent.body if isinstance(n, ast.FunctionDef) and n.name == 'exited')
    clock, joins, checks = [100.], [], []
    lifecycle = {}
    def join(process, seconds):
        joins.append(seconds)
        clock[0] += seconds
        if late_exit and clock[0] >= 105.:
            clock[0] += .01  # Observed exit after the bound, not within it.
    namespace = dict(vars(c), time=SimpleNamespace(monotonic=lambda: clock[0]),
        lifecycle=lifecycle, enter=lambda phase: lifecycle.update(phase=phase, reason='unconfirmed'),
        check=lambda: checks.append(clock[0]), work_end=100.+remaining,
        monitor=SimpleNamespace(owned={}), alive=lambda p: not (late_exit and clock[0] > 105.), join=join)
    exec(compile(ast.Module(body=[node], type_ignores=[]), c.__file__, 'exec'), namespace)
    with pytest.raises(CollectionError):
        namespace['exited'](SimpleNamespace(pid=1, exitcode=0 if late_exit else None))
    assert sum(joins) == pytest.approx(min(remaining, 5.))
    assert all(0 < value <= .02 for value in joins)
    assert clock[0] <= 100.+remaining
    assert len(checks) == len(joins)+1
    assert lifecycle['reason'] == ('deadline' if remaining <= 5 else 'timeout')


def test_writer_rejects_noncanonical_lifecycle_before_persistence(writer_context):
    _, context, writer = writer_context
    before = tuple((context.output_root/'control').glob('*.json'))
    with pytest.raises(CollectionError):
        writer.request({'op': 'supervision', 'value': {'failure_lifecycle': {'reason': 'SECRET'}}})
    assert tuple((context.output_root/'control').glob('*.json')) == before
