import pytest

from leaflab.storage import Store
from leaflab.app.evidence import EvidenceController
from test_testbench_records import request, publish, valid_step


class Process:
    def __init__(self, stubborn=False):
        self.alive=True; self.stubborn=stubborn; self.exitcode=None; self.closed=False
    def is_alive(self): return self.alive
    def terminate(self):
        if not self.stubborn: self.alive=False; self.exitcode=-15
    kill=terminate
    def join(self, timeout=None): pass
    def close(self): assert not self.alive; self.closed=True


def setup(tmp_path):
    from leaflab.testbench.records import TestBenchRecords
    store=Store(tmp_path/'workspace', min_free_bytes=0)
    controller=EvidenceController(store,tmp_path)
    records=TestBenchRecords(store)
    controller.attach_testbench(records)
    run=records.create('run', request(records))
    records.claim(run['id'])
    controller._lens_kind='testbench';controller._lens_run_id=run['id']
    return store,controller,records,run


def test_cancel_reaps_before_reservation_release(tmp_path):
    store,controller,records,run=setup(tmp_path)
    process=Process();controller._lens_process=process
    result=controller.cancel_testbench(run['id'])
    assert not process.is_alive() and controller._lens_process is None
    assert result['status']=='cancelled' and store.health()['reserved_bytes']==0


def test_failed_reap_keeps_slot_and_reservation(tmp_path):
    store,controller,records,run=setup(tmp_path)
    process=Process(stubborn=True);controller._lens_process=process
    result=controller.cancel_testbench(run['id'])
    assert controller._lens_process is process and result['status']=='running'
    assert store.health()['reserved_bytes']==8*1024**2


def test_dead_worker_interrupted_once_and_slot_freed(tmp_path):
    store,controller,records,run=setup(tmp_path)
    process=Process();process.alive=False;process.exitcode=1
    controller._lens_process=process
    controller.tick()
    assert records.get(run['id'])['status']=='interrupted'
    assert store.health()['reserved_bytes']==0 and controller._lens_process is None


def test_busy_legacy_slot_refuses_new_test(tmp_path):
    import pytest
    store,controller,records,run=setup(tmp_path)
    controller._lens_process=Process()
    with pytest.raises(ValueError):
        controller.submit_testbench('other',request(records))
    assert records.get_by_command('other') is None


def test_timeout_keeps_pending_truth_and_no_resend(tmp_path):
    import time
    store,controller,records,run=setup(tmp_path)
    controller._lens_process=Process()
    controller._assistant_started=time.monotonic()-301
    controller.tick()
    result=records.get(run['id'])
    assert result['status']=='failed' and result['error']=='timeout'
    assert result['counts']['unattempted']==5
    assert controller.submit_testbench('run',request(records))==result


@pytest.mark.parametrize('when', ['before_shutdown', 'during_join'])
@pytest.mark.parametrize('outcome', ['success', 'row_error', 'crash', 'incomplete', 'cancelled'])
def test_finish_current_keeps_natural_testbench_outcome(tmp_path, monkeypatch, when, outcome):
    store, controller, records, run = setup(tmp_path)
    with store.connect() as db:
        token = db.execute('SELECT token FROM bench_runs WHERE id=?', (run['id'],)).fetchone()[0]
    process = Process()
    controller._lens_process = process

    def exit_child(timeout=None):
        if not process.alive:
            return
        count = 1 if outcome in ('incomplete', 'cancelled') else 5
        for index in range(count):
            step = valid_step(run, index)
            if outcome == 'row_error' and index == 1:
                step.update(status='failed', prediction=None, error='prediction_failed')
            publish(records, run, token, step)
        if outcome == 'cancelled':
            records.request_cancel(run['id'])
        assert store.health()['reserved_bytes'] == 8*1024**2
        assert records.get(run['id'])['status'] == 'running'
        process.alive = False
        process.exitcode = 1 if outcome == 'crash' else 0

    monkeypatch.setattr(process, 'join', exit_child)
    monkeypatch.setattr(process, 'terminate', lambda: pytest.fail('dead child terminated'))
    monkeypatch.setattr(process, 'kill', lambda: pytest.fail('dead child killed'))
    if when == 'before_shutdown':
        exit_child()
    controller.shutdown(mode='finish_current', timeout=1)
    result = records.get(run['id'])
    expected = {'success': ('completed', None), 'row_error': ('completed_with_errors', None),
                'crash': ('interrupted', 'process_interrupted'),
                'incomplete': ('interrupted', 'process_interrupted'),
                'cancelled': ('cancelled', None)}
    assert (result['status'], result['error']) == expected[outcome]
    expected_valid = 1 if outcome in ('incomplete', 'cancelled') else 4 if outcome == 'row_error' else 5
    assert result['counts']['valid'] == expected_valid
    assert result['counts']['failed'] == (1 if outcome == 'row_error' else 0)
    assert result['counts']['unattempted'] == (4 if outcome in ('incomplete', 'cancelled') else 0)
    assert result['cancel_requested'] == (outcome == 'cancelled')
    assert records.get_by_command('run') == result
    assert store.health()['reserved_bytes'] == 0
    assert controller._lens_process is None and process.closed


@pytest.mark.parametrize('mode', ['finish_current', 'cancel'])
@pytest.mark.parametrize('stubborn', [False, True])
def test_shutdown_live_testbench_keeps_reservation_until_reaped(tmp_path, mode, stubborn):
    store, controller, records, run = setup(tmp_path)
    process = Process(stubborn=stubborn)
    controller._lens_process = process
    controller.shutdown(mode=mode, timeout=0)
    if stubborn:
        assert records.get(run['id'])['status'] == 'running'
        assert controller._lens_process is process and not process.closed
        assert store.health()['reserved_bytes'] == 8*1024**2
        process.alive = False
        process.exitcode = -9
        controller.tick()
    result = records.get(run['id'])
    assert result['status'] == 'interrupted' and result['error'] == 'process_interrupted'
    assert result['counts']['valid'] == result['counts']['failed'] == 0
    assert result['counts']['unattempted'] == 5
    assert controller._lens_process is None and process.closed
    assert store.health()['reserved_bytes'] == 0
