"""Durable generated jobs and spawn boundary; no model/image assets."""
import hashlib
import importlib
import json
from pathlib import Path
import sqlite3

import pytest


class FakeStore:
    def __init__(self,root,quota_bytes=2*1024**3,min_free_bytes=15*1024**3):
        self.root=Path(root);self.root.mkdir(exist_ok=True)
        self.db_path=self.root/'leaflab.sqlite3';self.quota_bytes=quota_bytes;self.min_free_bytes=min_free_bytes
    def connect(self):
        connection=sqlite3.connect(self.db_path,timeout=5);connection.row_factory=sqlite3.Row
        connection.execute('PRAGMA foreign_keys=ON')
        return connection
    def health(self):
        return dict(used_bytes=0,free_bytes=100*1024**3,quota_bytes=self.quota_bytes,
                    min_free_bytes=self.min_free_bytes,writable=True)
    def get_case(self,case_id):
        if case_id!='case':raise ValueError('unknown case')
        return dict(id=case_id,trashed=False,images=[
            dict(id=str(i),sha256=hashlib.sha256(str(i).encode()).hexdigest(),retained_original=True)
            for i in range(200)])
    def read_image(self,image_id):return image_id.encode()


def module():
    try:return importlib.import_module('leaflab.app.jobs')
    except ModuleNotFoundError:pytest.fail('application jobs missing')


def test_schema_is_closed_metadata_only():
    try:m=importlib.import_module('leaflab.app.schema')
    except ModuleNotFoundError:pytest.fail('job schema missing')
    assert set(m.TABLES)=={'jobs','job_items','job_attempts','analysis_runs','app_backups'}
    assert set(m.MODELS)=={'compact','dino'}
    assert {'queued','running','completed','failed','interrupted','cancelled'}<=set(m.JOB_STATES)


def test_enqueue_idempotency_bounds_and_exact_selection(tmp_path):
    m=module();store=FakeStore(tmp_path);jobs=m.JobStore(store)
    first=jobs.enqueue('command','case',['0','1'],['compact','dino'])
    assert jobs.enqueue('command','case',['0','1'],['compact','dino'])==first
    assert len(first['items'])==4 and first['reserved_bytes']==4*2**20
    assert [x['model'] for x in first['items']]==['compact','compact','dino','dino']
    with pytest.raises(m.JobError):jobs.enqueue('command','case',['0'],['compact'])
    for images,models in [(['0','0'],['compact']),(['200'],['compact']),(['0'],['other']),([],['dino'])]:
        with pytest.raises(m.JobError):jobs.enqueue('other','case',images,models)
    assert len(jobs.list())==1


def result(item):
    return dict(schema_version=1,model=item['model'],image_sha256=item['image_sha256'],
        status='success',labels=['early_blight','late_blight','leaf_mold'],
        probabilities=[.2,.7,.1],predicted_label='late_blight',error=None,
        identity={'model':item['model'],'generated':True})


def test_atomic_commit_resume_preserves_rows_and_attempts(tmp_path):
    m=module();jobs=m.JobStore(FakeStore(tmp_path));job=jobs.enqueue('one','case',['0','1'],['compact'])
    jobs.start(job['id']);first=jobs.pending(job['id'])[0];attempt=jobs.begin(first['id'],'loading')
    run=jobs.commit(first['id'],attempt,result(first))
    assert jobs.commit(first['id'],attempt,result(first))==run
    second=jobs.pending(job['id'])[0];jobs.begin(second['id'],'processing')
    jobs.recover()
    interrupted=jobs.get(job['id']);assert interrupted['status']=='interrupted'
    resumed=jobs.resume(job['id'])
    assert resumed['status']=='queued' and len(jobs.pending(job['id']))==1
    jobs.start(job['id']);attempt=jobs.begin(second['id'],'loading')
    assert attempt==2
    jobs.commit(second['id'],attempt,result(second));jobs.finish(job['id'])
    assert jobs.get(job['id'])['status']=='completed'
    with jobs.store.connect() as c:
        assert c.execute('SELECT COUNT(*) FROM analysis_runs').fetchone()[0]==2
        assert c.execute('SELECT COUNT(*) FROM job_attempts').fetchone()[0]==3


def test_cancel_and_bad_result_do_not_publish(tmp_path):
    m=module();jobs=m.JobStore(FakeStore(tmp_path));job=jobs.enqueue('one','case',['0'],['compact'])
    jobs.start(job['id']);item=jobs.pending(job['id'])[0];attempt=jobs.begin(item['id'],'loading')
    bad=result(item);bad['image_sha256']='0'*64
    with pytest.raises(m.JobError):jobs.commit(item['id'],attempt,bad)
    jobs.cancel(job['id']);assert jobs.cancel_requested(job['id'])
    jobs.finish(job['id'])
    assert jobs.get(job['id'])['status']=='cancelled'
    with jobs.store.connect() as c:assert c.execute('SELECT COUNT(*) FROM analysis_runs').fetchone()[0]==0


def test_queue_and_reserved_quota_limit(tmp_path):
    m=module();jobs=m.JobStore(FakeStore(tmp_path,quota_bytes=2*2**20))
    jobs.enqueue('one','case',['0','1'],['compact'])
    with pytest.raises(m.JobError):jobs.enqueue('two','case',['0'],['compact'])


def test_malformed_image_list_is_typed(tmp_path):
    m=module();jobs=m.JobStore(FakeStore(tmp_path))
    with pytest.raises(m.JobError):jobs.enqueue('malformed','case',[[]],['compact'])


def test_resume_obeys_queue_limit(tmp_path):
    m=module();jobs=m.JobStore(FakeStore(tmp_path))
    job=jobs.enqueue('prior','case',['0'],['compact']);jobs.start(job['id']);jobs.stop(job['id'])
    for number in range(20):jobs.enqueue(f'queued{number}','case',['0'],['compact'])
    with pytest.raises(m.JobError,match='Queue'):jobs.resume(job['id'])


def test_invalid_image_is_completed_with_errors_without_label(tmp_path):
    m=module();jobs=m.JobStore(FakeStore(tmp_path))
    job=jobs.enqueue('invalid','case',['0'],['compact']);jobs.start(job['id'])
    item=jobs.pending(job['id'])[0];attempt=jobs.begin(item['id'],'loading')
    value=result(item)
    value.update(status='invalid_image',probabilities=None,predicted_label=None,
                 identity=None,error='invalid_image')
    jobs.commit(item['id'],attempt,value);jobs.finish(job['id'])
    done=jobs.get(job['id'])
    assert done['status']=='completed_with_errors'
    assert done['items'][0]['status']=='completed'
    with jobs.store.connect() as c:
        assert json.loads(c.execute('SELECT result_json FROM analysis_runs').fetchone()[0])==value


@pytest.mark.parametrize('operation',['enqueue','resume'])
@pytest.mark.parametrize('mutation',['trash','remove','original'])
def test_case_authority_rechecked_after_writer_acquisition(tmp_path,monkeypatch,operation,mutation):
    m=module();store=FakeStore(tmp_path);jobs=m.JobStore(store)
    if operation=='resume':
        job=jobs.enqueue('old','case',['0'],['compact'])
        jobs.start(job['id']);jobs.stop(job['id'])
    original_get=store.get_case
    def get_case(case_id):
        probe=sqlite3.connect(store.db_path,timeout=0)
        try:
            with pytest.raises(sqlite3.OperationalError,match='locked'):
                probe.execute('BEGIN IMMEDIATE')
        finally:probe.close()
        case=original_get(case_id)
        if mutation=='trash':case['trashed']=True
        elif mutation=='remove':case['images']=[]
        else:case['images'][0]['retained_original']=False
        return case
    monkeypatch.setattr(store,'get_case',get_case)
    with pytest.raises(m.JobError):
        if operation=='enqueue':jobs.enqueue('new','case',['0'],['compact'])
        else:jobs.resume(job['id'])
    with store.connect() as c:
        assert c.execute("SELECT COUNT(*) FROM jobs WHERE status='queued'").fetchone()[0]==0

class GeneratedSession:
    def __init__(self,model,*,legacy_root):
        import os
        self.model=model;self.root=Path(legacy_root)
        with (self.root/'loads.txt').open('a') as f:f.write(f'{model}:{os.getpid()}\n')
    def __enter__(self):return self
    def __exit__(self,*args):pass
    def predict(self,data):
        from types import SimpleNamespace
        item=dict(model=self.model,image_sha256=hashlib.sha256(data).hexdigest())
        return SimpleNamespace(to_dict=lambda:result(item))


@pytest.mark.parametrize('running',[False,True])
def test_cancel_accounts_for_unstarted_items(tmp_path,running):
    jobs=module().JobStore(FakeStore(tmp_path))
    job=jobs.enqueue('cancel','case',['0','1'],['compact'])
    if running:
        jobs.start(job['id'])
        item=jobs.pending(job['id'])[0];attempt=jobs.begin(item['id'],'loading')
        jobs.commit(item['id'],attempt,result(item))
    jobs.cancel(job['id'])
    if running:jobs.finish(job['id'])
    done=jobs.get(job['id'])
    assert done['status']=='cancelled' and done['reserved_bytes']==0
    assert [i['status'] for i in done['items']]==(['completed','cancelled'] if running else ['cancelled','cancelled'])


def test_spawn_failure_is_visible_and_releases_reservation(tmp_path,monkeypatch):
    from leaflab.app.worker import Controller
    from types import SimpleNamespace
    controller=Controller(FakeStore(tmp_path),tmp_path,predictor_factory=GeneratedSession)
    job=controller.jobs.enqueue('spawnfailure','case',['0'],['compact'])
    class BrokenProcess:
        def start(self):raise OSError('private operating system detail')
        def close(self):pass
    monkeypatch.setattr('leaflab.app.worker.multiprocessing.get_context',
        lambda method:SimpleNamespace(Process=lambda **kwargs:BrokenProcess()))
    with pytest.raises(OSError):controller.tick()
    done=controller.jobs.get(job['id'])
    assert done['status']=='failed' and done['error']=='runtime_failure'
    assert done['reserved_bytes']==0
    assert 'private' not in json.dumps(done)


@pytest.mark.parametrize('resumed',[False,True])
def test_child_exit_before_start_requires_explicit_resume(tmp_path,monkeypatch,resumed):
    from leaflab.app.worker import Controller
    from types import SimpleNamespace
    store=FakeStore(tmp_path)
    controller=Controller(store,tmp_path,predictor_factory=GeneratedSession)
    job=controller.jobs.enqueue('bootstrap','case',['0','1'],['compact'])
    if resumed:
        controller.jobs.start(job['id'])
        item=controller.jobs.pending(job['id'])[0]
        attempt=controller.jobs.begin(item['id'],'loading')
        controller.jobs.commit(item['id'],attempt,result(item))
        controller.jobs.stop(job['id'])
        controller.jobs.resume(job['id'])
    with store.connect() as c:
        before=[tuple(row) for row in c.execute('SELECT * FROM analysis_runs ORDER BY id')]
        attempts=[tuple(row) for row in c.execute('SELECT * FROM job_attempts ORDER BY item_id,attempt')]
    launches=[]
    class BootstrapExit:
        # Spawn succeeds, but the child exits before Store/JobStore initialization.
        def start(self):launches.append(True)
        def is_alive(self):return False
        def join(self):pass
        def close(self):pass
    monkeypatch.setattr('leaflab.app.worker.multiprocessing.get_context',
        lambda method:SimpleNamespace(Process=lambda **kwargs:BootstrapExit()))
    controller.tick()
    assert controller.jobs.get(job['id'])['status']=='queued'
    controller.tick()
    stopped=controller.jobs.get(job['id'])
    assert stopped['status']=='interrupted'
    assert stopped['error']=='process_interrupted' and stopped['reserved_bytes']==0
    assert all(i['status']=='interrupted' for i in stopped['items'] if i['result_id'] is None)
    for _ in range(3):controller.tick()
    assert len(launches)==1
    with store.connect() as c:
        assert [tuple(row) for row in c.execute('SELECT * FROM analysis_runs ORDER BY id')]==before
        assert [tuple(row) for row in c.execute('SELECT * FROM job_attempts ORDER BY item_id,attempt')]==attempts
    controller.jobs.resume(job['id'])
    controller.tick()
    assert len(launches)==2
    controller.tick()  # Reap the second generated early exit as well.
    controller.shutdown('cancel',timeout=1)


def test_background_controller_failure_is_visible(tmp_path,monkeypatch):
    import time
    from leaflab.app.worker import Controller
    controller=Controller(FakeStore(tmp_path),tmp_path,predictor_factory=GeneratedSession)
    def broken():raise OSError('private details')
    monkeypatch.setattr(controller,'tick',broken)
    controller.start()
    try:
        deadline=time.monotonic()+2
        while not controller._stopping.is_set() and time.monotonic()<deadline:time.sleep(.01)
        assert controller.error=='controller_failure'
    finally:controller.shutdown('cancel',timeout=1)


def test_job_refuses_changed_model_identity_without_losing_prior_row(tmp_path):
    m=module();jobs=m.JobStore(FakeStore(tmp_path));job=jobs.enqueue('identity','case',['0','1'],['compact'])
    jobs.start(job['id'])
    first,second=jobs.pending(job['id'])
    jobs.commit(first['id'],jobs.begin(first['id'],'loading'),result(first))
    value=result(second);value['identity']['generated']=False
    attempt=jobs.begin(second['id'],'processing')
    with pytest.raises(m.JobError,match='identity'):jobs.commit(second['id'],attempt,value)
    with jobs.store.connect() as c:assert c.execute('SELECT COUNT(*) FROM analysis_runs').fetchone()[0]==1


def test_production_resume_checks_previous_source_before_runtime(tmp_path,monkeypatch):
    from leaflab.app import worker
    m=module();jobs=m.JobStore(FakeStore(tmp_path));job=jobs.enqueue('source','case',['0','1'],['compact'])
    jobs.start(job['id']);item=jobs.pending(job['id'])[0]
    source=tmp_path/'experiments/source.py';source.parent.mkdir();source.write_text('original=1\n')
    value=result(item)
    value['identity']=dict(model='compact',legacy_origin=str(tmp_path),
        producer={'experiments/source.py':hashlib.sha256(source.read_bytes()).hexdigest()})
    jobs.commit(item['id'],jobs.begin(item['id'],'loading'),value)
    jobs.stop(job['id']);jobs.resume(job['id'])
    source.write_text('changed=2\n')
    calls=[]
    def forbidden(*args,**kwargs):
        calls.append(True)
        raise RuntimeError('runtime constructed after source changed')
    monkeypatch.setattr('leaflab.inference.PredictionSession',forbidden)
    worker._run_job(FakeStore,str(tmp_path),jobs.store.quota_bytes,jobs.store.min_free_bytes,
                    str(tmp_path),job['id'],None)
    assert jobs.get(job['id'])['status']=='failed'
    assert calls==[]
    with jobs.store.connect() as c:assert c.execute('SELECT COUNT(*) FROM analysis_runs').fetchone()[0]==1


class CrashingSession(GeneratedSession):
    def predict(self,data):
        if data==b'1':
            import os
            os._exit(70)
        return super().predict(data)


def wait_job(controller,job_id,statuses):
    import time
    deadline=time.monotonic()+15
    while time.monotonic()<deadline:
        controller.tick()
        job=controller.jobs.get(job_id)
        if job['status'] in statuses:return job
        time.sleep(.03)
    pytest.fail('generated worker timed out')


def test_spawned_worker_serial_models_and_committed_restart(tmp_path):
    from leaflab.app.worker import Controller
    store=FakeStore(tmp_path);controller=Controller(store,tmp_path,predictor_factory=GeneratedSession)
    job=controller.jobs.enqueue('spawn','case',['0','1','2'],['compact','dino'])
    try:
        done=wait_job(controller,job['id'],{'completed','failed','interrupted'})
        assert done['status']=='completed' and len(done['items'])==6
        loads=(tmp_path/'loads.txt').read_text().splitlines()
        assert [x.split(':')[0] for x in loads]==['compact','dino']
        import os
        assert all(int(x.split(':')[1])!=os.getpid() for x in loads)
        assert len({x.split(':')[1] for x in loads})==1
    finally:controller.shutdown('cancel',timeout=2)
    again=Controller(store,tmp_path,predictor_factory=GeneratedSession)
    try:
        again.tick()
        assert again.jobs.get(job['id'])['status']=='completed'
        assert (tmp_path/'loads.txt').read_text().splitlines()==loads
    finally:again.shutdown('cancel',timeout=2)


def test_spawned_crash_and_explicit_resume_only_missing_items(tmp_path):
    from leaflab.app.worker import Controller
    store=FakeStore(tmp_path);first=Controller(store,tmp_path,predictor_factory=CrashingSession)
    job=first.jobs.enqueue('crash','case',['0','1','2'],['compact'])
    try:
        stopped=wait_job(first,job['id'],{'interrupted'})
        assert stopped['items'][0]['result_id']
        with store.connect() as c:before=tuple(c.execute('SELECT * FROM analysis_runs').fetchone())
    finally:first.shutdown('cancel',timeout=2)
    resumed=Controller(store,tmp_path,predictor_factory=GeneratedSession)
    try:
        resumed.jobs.resume(job['id'])
        assert wait_job(resumed,job['id'],{'completed','failed'})['status']=='completed'
        with store.connect() as c:
            assert tuple(c.execute('SELECT * FROM analysis_runs WHERE id=?',(before[0],)).fetchone())==before
            assert c.execute('SELECT COUNT(*) FROM analysis_runs').fetchone()[0]==3
    finally:resumed.shutdown('cancel',timeout=2)
