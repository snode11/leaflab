from leaflab.storage import Store
from leaflab.app.evidence import EvidenceController
from test_testbench_records import request


class Process:
    def __init__(self, stubborn=False): self.alive=True; self.stubborn=stubborn; self.exitcode=None
    def is_alive(self): return self.alive
    def terminate(self):
        if not self.stubborn: self.alive=False; self.exitcode=-15
    kill=terminate
    def join(self, timeout=None): pass
    def close(self): assert not self.alive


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
