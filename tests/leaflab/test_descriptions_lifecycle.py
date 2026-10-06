import time
from types import SimpleNamespace
import pytest
from leaflab.storage import Store, StorageError
from leaflab.app.evidence import EvidenceController
from leaflab.descriptions.records import DescriptionRecords
from leaflab.descriptions.contracts import current_profile
from test_descriptions_records import fake_result
from test_app_storage import image_bytes


class Process:
    def __init__(self, *, stubborn=False, fail_start=False):
        self.alive = True; self.stubborn = stubborn; self.fail_start = fail_start
        self.exitcode = None; self.pid = None; self.closed = False
    def start(self):
        if self.fail_start: self.alive = False; raise RuntimeError('secret spawn')
        self.pid = 1
    def is_alive(self): return self.alive
    def terminate(self):
        if not self.stubborn: self.alive = False; self.exitcode = -15
    kill = terminate
    def join(self, timeout=None): pass
    def close(self): assert not self.alive; self.closed = True


def setup_controller(tmp_path):
    store = Store(tmp_path/'w', min_free_bytes=0)
    controller = EvidenceController(store, tmp_path)
    records = DescriptionRecords(store)
    controller.attach_descriptions(records)
    image = records.admit_upload('u', image_bytes())['image']
    return controller, records, image


def active(tmp_path, *, stubborn=False):
    controller, records, image = setup_controller(tmp_path)
    job = records.create('job', image['image_id'], profile=current_profile())
    token = records.claim(job['id'])
    process = Process(stubborn=stubborn); process.pid = 1
    controller._lens_kind = 'descriptions'; controller._lens_run_id = job['id']
    controller._lens_process = process; controller._assistant_started = time.monotonic()
    return controller, records, job, token, process


def test_stubborn_cancel_retains_slot_and_reservation(tmp_path):
    controller, records, job, token, process = active(tmp_path, stubborn=True)
    result = controller.cancel_description(job['id'])
    assert result['status'] == 'running' and result['phase'] == 'stopping'
    assert records.store.health()['reserved_bytes'] == 1024**2
    assert controller._lens_process is process
    with pytest.raises(StorageError):
        records.stage_result(job['id'], token, fake_result(records.snapshot(job['id'])))
    process.alive = False; process.exitcode = -9
    controller.tick()
    assert records.get(job['id'])['status'] == 'cancelled'
    assert records.store.health()['reserved_bytes'] == 0
    assert process.closed and controller._lens_process is None


@pytest.mark.parametrize('outcome', ['success','failure','crash','empty','timeout'])
def test_parent_finish_truth(tmp_path, outcome):
    controller, records, job, token, process = active(tmp_path)
    if outcome == 'success': records.stage_result(job['id'], token, fake_result(records.snapshot(job['id'])))
    if outcome == 'failure': records.stage_error(job['id'], token, 'unavailable')
    if outcome == 'timeout': controller._assistant_started = time.monotonic()-301
    else: process.alive = False; process.exitcode = 1 if outcome == 'crash' else 0
    controller.tick()
    done = records.get(job['id'])
    expected = {'success':'completed','failure':'failed','crash':'interrupted','empty':'interrupted','timeout':'failed'}
    assert done['status'] == expected[outcome]
    assert done['error'] == {'success':None,'failure':'unavailable','crash':'process_interrupted',
                             'empty':'process_interrupted','timeout':'timeout'}[outcome]
    assert records.store.health()['reserved_bytes'] == 0


def test_natural_exit_wins_over_new_timeout(tmp_path):
    controller, records, job, token, process = active(tmp_path)
    records.stage_result(job['id'], token, fake_result(records.snapshot(job['id'])))
    process.alive = False; process.exitcode = 0
    controller._assistant_started = time.monotonic()-301
    controller.tick()
    assert records.get(job['id'])['status'] == 'completed'


def test_submit_once_recovery_precedes_readiness_and_busy(tmp_path, monkeypatch):
    controller, records, image = setup_controller(tmp_path)
    from leaflab.app import descriptions
    monkeypatch.setattr(descriptions, 'upload_description_readiness', lambda *a, **k: {'can_describe':True})
    starts = []
    def factory(**kwargs):
        starts.append(kwargs); return Process()
    monkeypatch.setattr('leaflab.app.evidence.multiprocessing.get_context',
                        lambda _: SimpleNamespace(Process=factory))
    job = controller.submit_description('once', image['image_id'])
    assert len(starts) == 1
    monkeypatch.setattr(descriptions, 'upload_description_readiness', lambda *a, **k: pytest.fail('readiness'))
    assert controller.submit_description('once', image['image_id']) == job
    assert len(starts) == 1
    with pytest.raises(ValueError): controller.submit_description('new', image['image_id'])
    assert records.get_by_command('new') is None
    controller.cancel_description(job['id'])
    assert controller.submit_description('once', image['image_id'])['status'] == 'cancelled'


def test_legacy_and_testbench_workers_block_new_description(tmp_path):
    controller, records, image = setup_controller(tmp_path)
    for slot in ('_process','_lens_process'):
        process = Process()
        setattr(controller, slot, process)
        with pytest.raises(ValueError): controller.submit_description('new', image['image_id'])
        assert records.get_by_command('new') is None
        setattr(controller, slot, None)


def test_spawn_failure_is_terminal_without_resend(tmp_path, monkeypatch):
    controller, records, image = setup_controller(tmp_path)
    monkeypatch.setattr('leaflab.app.descriptions.upload_description_readiness',
                        lambda *a, **k: {'can_describe':True})
    monkeypatch.setattr('leaflab.app.evidence.multiprocessing.get_context',
                        lambda _: SimpleNamespace(Process=lambda **k: Process(fail_start=True)))
    job = controller.submit_description('spawn', image['image_id'])
    assert job['status'] == 'failed' and job['error'] == 'worker_failure'
    assert records.store.health()['reserved_bytes'] == 0
    assert controller.submit_description('spawn', image['image_id']) == job


def test_restart_interrupts_and_shutdown_stubborn_preserves_slot(tmp_path):
    controller, records, job, _, process = active(tmp_path, stubborn=True)
    controller.shutdown()
    assert controller._lens_process is process
    assert records.store.health()['reserved_bytes'] == 1024**2
    process.alive = False; process.exitcode = -9
    controller.tick()
    assert records.get(job['id'])['status'] == 'interrupted'
    another = records.create('queued', job['image']['image_id'], profile=current_profile())
    fresh = EvidenceController(records.store, tmp_path)
    assert records.get(another['id'])['status'] == 'interrupted'
    assert fresh._lens_process is None and records.store.health()['reserved_bytes'] == 0


def test_parent_refuses_changed_input_after_candidate_without_wedging_slot(tmp_path):
    controller, records, job, token, process = active(tmp_path)
    records.stage_result(job['id'], token, fake_result(records.snapshot(job['id'])))
    image = job['image']
    (records.store.root/'blobs'/(image['input_sha256']+'.bin')).write_bytes(b'changed')
    process.alive = False; process.exitcode = 0
    controller.tick()
    done = records.get(job['id'])
    assert done['status'] == 'failed' and done['error'] == 'identity_changed'
    assert done['result'] is None and controller._lens_process is None
    assert records.store.health()['reserved_bytes'] == 0


def test_description_slot_blocks_testbench_and_legacy_dispatch(tmp_path):
    from leaflab.testbench.records import TestBenchRecords
    from test_testbench_records import request
    controller, records, job, _, process = active(tmp_path)
    bench = TestBenchRecords(records.store); controller.attach_testbench(bench)
    with pytest.raises(ValueError): controller.submit_testbench('bench', request(bench))
    assert bench.get_by_command('bench') is None
    with records.store.connect() as db:
        case = db.execute('SELECT case_id FROM description_images').fetchone()[0]
    queued = controller.jobs.enqueue('legacy', case, [job['image']['image_id']], ['compact'])
    controller.tick()
    assert controller._lens_process is process and controller._process is None
    assert controller.jobs.get(queued['id'])['status'] == 'queued'
