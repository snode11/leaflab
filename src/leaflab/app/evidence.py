"""Evidence Lens routes and one explicit isolated view at a time.

Collection and human-history browsing is model-free. The existing job controller
owns the scheduling lock; a lens worker cannot compete with a library worker.
"""
import hashlib
import math
import multiprocessing
import threading
import time
from pathlib import Path
from urllib.parse import unquote

from .worker import Controller


class EvidenceError(ValueError):
    def __init__(self,message,status=400):
        super().__init__(message);self.status=status


def _run_lens(workspace,quota,min_free,legacy_root,run_id):
    from leaflab.storage import Store
    from leaflab.evidence.collection import EvidenceCollection
    from leaflab.evidence.persistence import EvidencePersistence
    store=Store(Path(workspace),quota_bytes=quota,min_free_bytes=min_free)
    collection=EvidenceCollection(Path(legacy_root),store)
    records=EvidencePersistence(store,collection)
    try:
        run=records.start_run(run_id)
        identity=collection.query_identity(run['item_id'])
        data=collection.read_image(run['item_id'])
        if hashlib.sha256(data).hexdigest()!=run['input_sha256'] or identity['input_sha256']!=run['input_sha256']:
            records.fail_run(run_id,'identity_changed');return
        from leaflab.evidence.lens import analyze_image
        result=analyze_image(data,model=run['model_id'],legacy_root=Path(legacy_root),
            crop=run['box'],query_image_id=identity['query_image_id'],query_group=identity['query_group'],
            include_references=run['box'] is None)
        if run['box'] is not None:
            original=next(r for r in records.list_runs(run['item_id'])
                if r['investigation_id']==run['investigation_id'] and r['box'] is None and r['status']=='completed')
            result['references']=dict(original['result']['references'],reference_view='original',
                origin_run_id=original['id'],original_input_sha256=original['input_sha256'])
        records.finish_run(run_id,result)
    except Exception:
        records.fail_run(run_id,'runtime_failure')


class EvidenceController(Controller):
    """Extend the existing serial controller without changing its durable schema."""
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        self._evidence_records=None
        self._robust_records=None
        self._assistant_records=None;self._assistant_started=None;self._assistant_deadline=None
        self._curation_records=None
        self._testbench_records=None
        self._description_records=None
        self._selective_records=None
        self._lens_kind='evidence'
        self._lens_process=None;self._lens_run_id=None
        # Recovery is metadata-only and precedes optional source admission/routes.
        c=self.store.connect()
        try:
            robust=c.execute("SELECT 1 FROM sqlite_master WHERE name='robust_runs'").fetchone()
            assistant=c.execute("SELECT 1 FROM sqlite_master WHERE name='assistant_jobs'").fetchone()
            curation=c.execute("SELECT 1 FROM sqlite_master WHERE name='curation_jobs'").fetchone()
            testbench=c.execute("SELECT 1 FROM sqlite_master WHERE name='bench_runs'").fetchone()
            descriptions=c.execute("SELECT 1 FROM sqlite_master WHERE name='description_jobs'").fetchone()
            selective=c.execute("SELECT 1 FROM sqlite_master WHERE name='selective_runs'").fetchone()
        finally:c.close()
        if robust:
            from leaflab.evidence.robustness_store import interrupt_robustness
            with self.store._mutation(None) as connection:interrupt_robustness(connection)
        if assistant:
            from leaflab.assistant.records import interrupt_assistant
            with self.store._mutation(None) as connection:interrupt_assistant(connection)
        if curation:
            from leaflab.curation.records import interrupt_curation
            with self.store._mutation(None) as connection:interrupt_curation(connection)
        if testbench:
            from leaflab.testbench.records import interrupt_testbench
            with self.store._mutation(None) as connection:interrupt_testbench(connection)
        if descriptions:
            from leaflab.descriptions.records import interrupt_descriptions
            with self.store._mutation(None) as connection:interrupt_descriptions(connection)
        if selective:
            from leaflab.selective.records import interrupt_selective
            with self.store._mutation(None) as connection:interrupt_selective(connection)

    def attach_selective(self,records):
        with self._lock:
            if self._selective_records is None:
                records.interrupt_on_startup();self._selective_records=records
            elif self._selective_records is not records:raise ValueError('Selective checks already attached.')

    def submit_selective(self,command_id,image_id):
        from leaflab.selective.runtime import load_admitted_policy,run_selective_worker
        with self._lock:
            records=self._selective_records
            if records is None:raise ValueError('Selective checks unavailable.')
            prior=records.get_by_command(command_id)
            if prior is not None:return records.create(command_id,image_id,policy=prior['policy'])
            self.tick()
            if (self.error or self._stopping.is_set() or self._lens_process is not None
                    or self._process is not None or any(j['status'] in ('queued','running') for j in self.jobs.list())):
                raise EvidenceError('Another local analysis is active.',409)
            policy=load_admitted_policy(self.legacy_root)
            job=records.create(command_id,image_id,policy=policy.to_dict() if policy else None)
            if job['status']!='queued':return job
            self._lens_kind='selective';self._lens_run_id=job['id']
            self._assistant_started=time.monotonic();self._assistant_deadline=300
            try:
                self._lens_process=multiprocessing.get_context('spawn').Process(target=run_selective_worker,
                    args=(str(self.store.root),self.store.quota_bytes,self.store.min_free_bytes,
                          str(self.legacy_root),job['id']),daemon=True)
                self._lens_process.start()
            except Exception:
                process=self._lens_process
                if process is not None and process.pid is not None:
                    records.request_stop(job['id'],'process_interrupted')
                    self._terminate_aux();self._finish_selective()
                else:
                    records.finish_after_reap(job['id'],'failed','worker_failure')
                    if process is not None:self._close_aux()
                    else:self._lens_run_id=self._assistant_started=self._assistant_deadline=None
            return records.get(job['id'])

    def _finish_selective(self):
        process=self._lens_process
        if process is not None and process.is_alive():return False
        if process is not None:process.join()
        records=self._selective_records
        connection=self.store.connect()
        try:
            row=connection.execute('SELECT stop_reason,result_json,error FROM selective_runs WHERE id=?',
                                   (self._lens_run_id,)).fetchone()
        finally:connection.close()
        error=row['stop_reason']
        if error is not None:
            status={'cancelled':'cancelled','timeout':'failed','process_interrupted':'interrupted'}[error]
        elif process is not None and process.exitcode==0 and row['result_json'] is not None:
            status='completed';error=None
        elif process is not None and process.exitcode==0 and row['error'] is not None:
            status='failed';error=row['error']
        else:status='interrupted';error='process_interrupted'
        from leaflab.storage import StorageError
        try:records.finish_after_reap(self._lens_run_id,status,error)
        except StorageError:
            if status!='completed':raise
            records.finish_after_reap(self._lens_run_id,'failed','identity_changed')
        if process is not None:self._close_aux()
        return True

    def cancel_selective(self,job_id):
        with self._lock:
            if self._lens_kind=='selective' and self._lens_run_id==job_id and self._lens_process is not None:
                if self._finish_selective():return self._selective_records.get(job_id)
                self._selective_records.request_stop(job_id,'cancelled')
                self._terminate_aux();self._finish_selective()
            else:self._selective_records.request_stop(job_id,'cancelled')
            return self._selective_records.get(job_id)

    def attach_descriptions(self,records):
        with self._lock:
            if self._description_records is None:
                records.interrupt_on_startup();self._description_records=records
            elif self._description_records is not records:
                raise ValueError('Descriptions already attached.')

    def submit_description(self,command_id,image_id):
        from leaflab.descriptions.contracts import current_profile
        from .descriptions import upload_description_readiness
        with self._lock:
            records=self._description_records
            if records is None:raise ValueError('Descriptions unavailable.')
            if records.get_by_command(command_id) is not None:
                return records.create(command_id,image_id,profile=None)
            self.tick()
            if (self.error or self._stopping.is_set() or self._lens_process is not None
                    or self._process is not None or any(j['status'] in ('queued','running') for j in self.jobs.list())):
                raise EvidenceError('Another local analysis is active.',409)
            if not upload_description_readiness(self.legacy_root)['can_describe']:
                raise EvidenceError('Local image description unavailable. Saved results remain usable.',503)
            job=records.create(command_id,image_id,profile=current_profile())
            self._lens_kind='descriptions';self._lens_run_id=job['id']
            self._assistant_started=time.monotonic();self._assistant_deadline=300
            from leaflab.descriptions.runtime import run_description_worker
            try:
                self._lens_process=multiprocessing.get_context('spawn').Process(target=run_description_worker,
                    args=(str(self.store.root),self.store.quota_bytes,self.store.min_free_bytes,
                          str(self.legacy_root),job['id']),daemon=True)
                self._lens_process.start()
            except Exception:
                process=self._lens_process
                if process is not None and process.pid is not None:
                    records.request_stop(job['id'],'process_interrupted')
                    self._terminate_aux()
                    self._finish_description()
                else:
                    records.finish_after_reap(job['id'],'failed','worker_failure')
                    if process is not None:self._close_aux()
                    else:
                        self._lens_run_id=None;self._assistant_started=None;self._assistant_deadline=None
            return records.get(job['id'])

    def _finish_description(self,forced=None,error=None):
        process=self._lens_process
        if process is not None and process.is_alive():return False
        if process is not None:process.join()
        records=self._description_records
        connection=self.store.connect()
        try:
            row=connection.execute('SELECT stop_reason,result_json,error FROM description_jobs WHERE id=?',
                                   (self._lens_run_id,)).fetchone()
        finally:connection.close()
        if row['stop_reason'] is not None:
            error=row['stop_reason']
            forced='cancelled' if error=='cancelled' else 'failed' if error=='timeout' else 'interrupted'
        elif forced is None:
            if process is not None and process.exitcode==0 and row['result_json'] is not None:
                forced='completed'
            elif process is not None and process.exitcode==0 and row['error'] is not None:
                forced='failed';error=row['error']
            else:forced='interrupted';error='process_interrupted'
        from leaflab.storage import StorageError
        try:
            records.finish_after_reap(self._lens_run_id,forced,error)
        except StorageError:
            if forced!='completed':raise
            # A valid staged candidate is not success if its input/producer changed
            # during child cleanup. Preserve it privately, but release the dead slot.
            records.finish_after_reap(self._lens_run_id,'failed','identity_changed')
        if process is not None:self._close_aux()
        return True

    def cancel_description(self,job_id):
        with self._lock:
            self._description_records.request_stop(job_id,'cancelled')
            if self._lens_kind=='descriptions' and self._lens_run_id==job_id and self._lens_process is not None:
                self._terminate_aux()
                self._finish_description()
            return self._description_records.get(job_id)

    def attach_testbench(self,records):
        with self._lock:
            if self._testbench_records is None:
                records.interrupt_on_startup();self._testbench_records=records
            elif self._testbench_records is not records:
                raise ValueError('Test bench already attached.')

    def submit_testbench(self,command_id,request):
        with self._lock:
            records=self._testbench_records
            if records is None:raise ValueError('Test bench unavailable.')
            if records.get_by_command(command_id) is not None:
                return records.create(command_id,request)
            self.tick()
            if (self.error or self._stopping.is_set() or self._lens_process is not None
                    or self._process is not None or any(j['status'] in ('queued','running') for j in self.jobs.list())):
                raise EvidenceError('Another local analysis is active.',409)
            if request['kind']=='qwen':
                from leaflab.testbench.qwen import classifier_readiness
                if not classifier_readiness(self.legacy_root)['available']:
                    raise EvidenceError('Live classifier acceptance required.',503)
            run=records.create(command_id,request)
            self._lens_kind='testbench';self._lens_run_id=run['id']
            self._assistant_started=time.monotonic();self._assistant_deadline=300
            from .testbench import _run_testbench
            try:
                self._lens_process=multiprocessing.get_context('spawn').Process(target=_run_testbench,
                    args=(str(self.store.root),self.store.quota_bytes,self.store.min_free_bytes,
                          str(self.legacy_root),run['id']),daemon=True)
                self._lens_process.start()
            except Exception:
                process=self._lens_process
                if process is not None and process.pid is not None:
                    self._terminate_aux()
                    if process.is_alive():return records.get(run['id'])
                    process.join()
                records.finish_after_reap(run['id'],'failed','process_interrupted')
                if process is not None:self._close_aux()
            return records.get(run['id'])

    def _finish_testbench(self,forced=None,error=None):
        process=self._lens_process
        if process is not None and process.is_alive():return False
        if process is not None:process.join()
        run=self._testbench_records.get(self._lens_run_id)
        if forced is None:
            counts=run['counts']
            if run['cancel_requested']:forced='cancelled'
            elif process.exitcode==0 and counts['valid']+counts['failed']==counts['requested']:
                forced='completed_with_errors' if counts['failed'] else 'completed'
            else:forced='interrupted';error='process_interrupted'
        self._testbench_records.finish_after_reap(run['id'],forced,error)
        self._close_aux()
        return True

    def cancel_testbench(self,run_id):
        with self._lock:
            self._testbench_records.request_cancel(run_id)
            if self._lens_kind=='testbench' and self._lens_run_id==run_id and self._lens_process is not None:
                self._terminate_aux()
                self._finish_testbench('cancelled')
            return self._testbench_records.get(run_id)

    def attach_curation(self,records):
        with self._lock:
            if self._curation_records is None:
                records.recover_jobs();self._curation_records=records
            elif self._curation_records is not records:raise ValueError('Curation service already attached.')

    def submit_curation(self,command_id,request):
        """Explicit collections share the single existing analysis process slot."""
        with self._lock:
            records=self._curation_records
            if records is None:raise ValueError('Curation service unavailable.')
            if any(j['command_id']==command_id for j in records.list_jobs()):
                return records.enqueue(command_id,request)
            self.tick()
            if (self.error or self._stopping.is_set() or self._lens_process is not None
                    or self._process is not None or any(j['status'] in ('queued','running') for j in self.jobs.list())):
                raise EvidenceError('Another local analysis is active; wait for it to finish.',409)
            job=records.enqueue(command_id,request)
            if job['status']!='queued':return job
            self._lens_kind='curation';self._lens_run_id=job['id']
            self._assistant_started=time.monotonic();self._assistant_deadline=7200
            from .curation import _run_curation
            try:
                self._lens_process=multiprocessing.get_context('spawn').Process(target=_run_curation,
                    args=(str(self.store.root),self.store.quota_bytes,self.store.min_free_bytes,
                          str(self.legacy_root),job['id']),daemon=True)
                self._lens_process.start()
            except Exception:
                records.fail_job(job['id'],'worker_failure')
                if self._lens_process is not None:self._close_aux()
                return records.get_job(job['id'])
            return job

    def cancel_curation(self,job_id):
        with self._lock:
            job=self._curation_records.cancel_job(job_id)
            if self._lens_kind=='curation' and self._lens_run_id==job_id and self._lens_process is not None:
                self._terminate_aux();self._close_aux()
            return job

    def attach_assistant(self,records):
        with self._lock:
            if self._assistant_records is None:
                records.recover_jobs();self._assistant_records=records
            elif self._assistant_records is not records:raise ValueError('Assistant service already attached.')

    def _aux_pending(self):
        records=self._active_records()
        run=records.get_job(self._lens_run_id) if self._lens_kind in ('assistant','curation') else records.get_run(self._lens_run_id)
        return run['status'] in ('queued','running')

    def _aux_fail(self,reason):
        records=self._active_records()
        if self._aux_pending():
            if self._lens_kind in ('assistant','curation'):records.fail_job(self._lens_run_id,reason)
            else:records.fail_run(self._lens_run_id,reason)

    def _close_aux(self):
        self._lens_process.close();self._lens_process=None;self._lens_run_id=None
        self._assistant_started=None;self._assistant_deadline=None

    def _terminate_aux(self):
        process=self._lens_process
        if process.is_alive():process.terminate();process.join(timeout=2)
        if process.is_alive():process.kill();process.join(timeout=2)

    def submit_assistant(self,command_id,kind,request):
        with self._lock:
            records=self._assistant_records
            if records is None:raise ValueError('Assistant service unavailable.')
            # Consult command identity before busy checks; retry means recovery, not inference.
            if any(j['command_id']==command_id for j in records.list_jobs()):
                return records.enqueue(command_id,kind,request)
            if kind=='describe':
                from leaflab.assistant.understand import _acceptance
                if _acceptance(self.legacy_root) in ('failed','invalid'):
                    raise EvidenceError('This description profile is unavailable after local acceptance. Saved results remain usable.',503)
            self.tick()
            if (self.error or self._stopping.is_set() or self._lens_process is not None
                    or self._process is not None or any(j['status'] in ('queued','running') for j in self.jobs.list())):
                raise EvidenceError('Another local analysis is active; wait for it to finish.',409)
            job=records.enqueue(command_id,kind,request)
            if job['status']!='queued':return job
            self._lens_kind='assistant';self._lens_run_id=job['id']
            self._assistant_started=time.monotonic()
            self._assistant_deadline=300 if kind=='describe' else None
            from .assistant import _run_assistant
            try:
                self._lens_process=multiprocessing.get_context('spawn').Process(target=_run_assistant,
                    args=(str(self.store.root),self.store.quota_bytes,self.store.min_free_bytes,
                          str(self.legacy_root),job['id']),daemon=True)
                self._lens_process.start()
            except Exception:
                records.fail_job(job['id'],'worker_failure')
                if self._lens_process is not None:self._close_aux()
                return records.get_job(job['id'])
            return job

    def cancel_assistant(self,job_id):
        with self._lock:
            job=self._assistant_records.cancel_job(job_id)
            if self._lens_kind=='assistant' and self._lens_run_id==job_id and self._lens_process is not None:
                self._terminate_aux();self._close_aux()
            return job

    def attach_robustness(self,records):
        with self._lock:
            if self._robust_records is None:
                records.recover_runs();self._robust_records=records
            elif self._robust_records is not records:raise ValueError('Robustness service already attached.')

    def _active_records(self):
        if self._lens_kind=='curation':return self._curation_records
        if self._lens_kind=='assistant':return self._assistant_records
        return self._robust_records if self._lens_kind=='robustness' else self._evidence_records

    def submit_robustness(self,request):
        """Same process slot and scheduling lock as library and Evidence Lens."""
        with self._lock:
            records=self._robust_records
            if records is None:raise ValueError('Robustness service unavailable.')
            if records.find_command(request['command_id']) is not None:
                return records.create_run(**request)
            self.tick()
            if (self.error or self._stopping.is_set() or self._lens_process is not None
                    or self._process is not None or any(j['status'] in ('queued','running') for j in self.jobs.list())):
                raise EvidenceError('Another local analysis is active; wait for it to finish.',409)
            run=records.create_run(**request)
            if run['status']!='queued':return run
            self._lens_kind='robustness';self._lens_run_id=run['id']
            from .workbench import _run_robustness
            try:
                self._lens_process=multiprocessing.get_context('spawn').Process(target=_run_robustness,
                    args=(str(self.store.root),self.store.quota_bytes,self.store.min_free_bytes,
                          str(self.legacy_root),run['id']),daemon=True)
                self._lens_process.start()
            except Exception:
                records.fail_run(run['id'],'worker_failure')
                if self._lens_process is not None:self._lens_process.close()
                self._lens_process=None;self._lens_run_id=None
                return records.get_run(run['id'])
            return run

    def attach_evidence(self,records):
        with self._lock:
            if self._evidence_records is None:
                records.recover_runs();self._evidence_records=records
            elif self._evidence_records is not records:raise ValueError('Evidence service already attached.')

    def submit_lens(self,request):
        with self._lock:
            records=self._evidence_records
            if records is None:raise ValueError('Evidence service unavailable.')
            # A repeated command recovers its existing attempt, never repeats inference.
            if any(r['command_id']==request['command_id'] for r in records.list_runs()):
                return records.create_run(**request)
            self.tick()
            if (self.error or self._stopping.is_set() or self._lens_process is not None
                    or self._process is not None or any(j['status'] in ('queued','running') for j in self.jobs.list())):
                raise EvidenceError('Another local analysis is active; wait for it to finish.',409)
            run=records.create_run(**request)
            if run['status']!='queued':return run
            self._lens_run_id=run['id']
            self._lens_kind='evidence'
            try:
                self._lens_process=multiprocessing.get_context('spawn').Process(target=_run_lens,
                    args=(str(self.store.root),self.store.quota_bytes,self.store.min_free_bytes,
                          str(self.legacy_root),run['id']),daemon=True)
                self._lens_process.start()
            except Exception:
                records.fail_run(run['id'],'worker_failure')
                if self._lens_process is not None:self._lens_process.close()
                self._lens_process=None;self._lens_run_id=None
                return records.get_run(run['id'])
            return run

    def tick(self):
        with self._lock:
            if self._lens_process is not None and self._lens_kind=='selective':
                if self._lens_process.is_alive() and self._assistant_started is not None and (
                        time.monotonic()-self._assistant_started>=300):
                    self._selective_records.request_stop(self._lens_run_id,'timeout');self._terminate_aux()
                if not self._finish_selective():return
            if self._lens_process is not None and self._lens_kind=='descriptions':
                # Natural exit wins over a timeout first noticed after the child died.
                if self._lens_process.is_alive() and self._assistant_started is not None and (
                        time.monotonic()-self._assistant_started>=300):
                    self._description_records.request_stop(self._lens_run_id,'timeout')
                    self._terminate_aux()
                if not self._finish_description():return
            if self._lens_process is not None and self._lens_kind=='testbench':
                if (self._assistant_started is not None and
                        time.monotonic()-self._assistant_started>=300):
                    self._terminate_aux()
                    if not self._finish_testbench('failed','timeout'):return
                elif not self._finish_testbench():return
            if self._lens_process is not None:
                if (self._lens_kind in ('assistant','curation') and self._assistant_deadline is not None
                        and time.monotonic()-self._assistant_started>=self._assistant_deadline):
                    self._terminate_aux();self._aux_fail('deadline_exceeded');self._close_aux()
                elif self._lens_process.is_alive():return
            if self._lens_process is not None:
                self._lens_process.join()
                self._aux_fail('process_interrupted');self._close_aux()
            super().tick()

    def shutdown(self,mode='cancel',*,timeout=300):
        if mode not in ('cancel','finish_current'):raise ValueError('Invalid shutdown mode.')
        self._stopping.set()
        if self._thread is not None:self._thread.join(timeout=2)
        with self._lock:
            process=self._lens_process
            if process is not None:
                if mode=='finish_current':process.join(timeout=timeout)
                if self._lens_kind=='selective':
                    if process.is_alive():
                        self._selective_records.request_stop(self._lens_run_id,'process_interrupted')
                        self._terminate_aux()
                    if not self._finish_selective():return
                    super().shutdown(mode,timeout=timeout)
                    return
                if self._lens_kind=='descriptions':
                    # A graceful join may already have a valid result or error.
                    # Fence only cancelled shutdowns or children still alive.
                    if mode!='finish_current' or process.is_alive():
                        self._description_records.request_stop(self._lens_run_id,'process_interrupted')
                        self._terminate_aux()
                    if not self._finish_description():return
                    super().shutdown(mode,timeout=timeout)
                    return
                if self._lens_kind=='testbench':
                    # Preserve the normal row/error/cancel outcome after graceful exit.
                    if mode=='finish_current' and not process.is_alive():
                        self._finish_testbench()
                    else:
                        self._terminate_aux()
                        if not self._finish_testbench('interrupted','process_interrupted'):return
                    super().shutdown(mode,timeout=timeout)
                    return
                self._terminate_aux();self._aux_fail('process_interrupted');self._close_aux()
        super().shutdown(mode,timeout=timeout)


def _fields(value,allowed,required=()):
    if type(value) is not dict or not set(value)<=set(allowed) or not set(required)<=set(value):
        raise ValueError('Invalid evidence request fields.')


def _integer(value,minimum,maximum):
    if type(value) is not str or not value.isascii() or not value.isdigit():raise ValueError('Invalid page bounds.')
    result=int(value)
    if not minimum<=result<=maximum:raise ValueError('Invalid page bounds.')
    return result


def _current_prediction(run,item):
    """Admit only successful exact-input outputs of the currently pinned models."""
    from leaflab.models.legacy import CHECKPOINTS
    from leaflab.inference.contracts import PredictionResult,LABELS,canonical
    try:
        result=run['result'];pred=result['prediction'];model=run['model_id'];view=result['view']
        if (run['status']!='completed' or run['item_id']!=item['id']
                or run['input_sha256']!=item['image_sha256'] or result['input_sha256']!=item['image_sha256']
                or result['model']!=model or pred['model']!=model or pred['status']!='success'
                or pred['identity']['backend']['checkpoint_sha256']!=CHECKPOINTS[model]
                or pred['labels']!=list(LABELS) or pred['image_sha256']!=view['encoded_sha256']
                or view['kind']!=('original' if run['box'] is None else 'crop')
                or (run['box'] is None and pred['image_sha256']!=item['image_sha256'])):
            return None
        PredictionResult(model,pred['image_sha256'],'success',tuple(pred['probabilities']),
                         pred['predicted_label'],canonical(pred['identity']))
        return pred
    except (KeyError,TypeError,ValueError,RuntimeError):return None


def joined_item(item,runs):
    from leaflab.storage.exports import private_free
    predictions={p['model_id']:p for p in item.get('predictions',[]) if p.get('model_id') in ('compact','dino')}
    ordered=sorted((r for r in runs if r['item_id']==item['id']),key=lambda r:(r.get('created_at',''),r['id']))
    originals={r['investigation_id']:r for r in ordered if r['box'] is None and _current_prediction(r,item) is not None}
    for run in ordered:
        if run['box'] is not None:continue
        pred=_current_prediction(run,item)
        if pred is None:continue
        model=run['model_id']
        predictions[model]=dict(model_id=model,model_name='Compact' if model=='compact' else 'DINO B',
            predicted_label=pred['predicted_label'],probabilities=pred['probabilities'],labels=pred['labels'],
            provenance=dict(kind='retained_explicit_original',run_id=run['id'],investigation_id=run['investigation_id'],
                input_sha256=run['input_sha256'],identity=private_free(pred['identity'])))
    sensitive=False
    for run in ordered:
        original=originals.get(run['investigation_id'])
        pred=_current_prediction(run,item)
        if (run['box'] is not None and original is not None and pred is not None
                and original['model_id']==run['model_id']
                and pred['predicted_label']!=original['result']['prediction']['predicted_label']):sensitive=True
    outputs=[predictions[m] for m in ('compact','dino') if m in predictions]
    disagreement=outputs[0]['predicted_label']!=outputs[1]['predicted_label'] if len(outputs)==2 else None
    reasons=[r for r in item.get('reasons',[]) if r not in ('missing_model_evidence','model_disagreement','crop_sensitive')]
    if disagreement is None:reasons.append('missing_model_evidence')
    elif disagreement:reasons.append('model_disagreement')
    if sensitive:reasons.append('crop_sensitive')
    return dict(item,predictions=outputs,disagreement=disagreement,crop_sensitive=sensitive,reasons=reasons)


class EvidenceService:
    def __init__(self,store,legacy_root,controller,*,collection=None,persistence=None):
        if collection is None:
            from leaflab.evidence.collection import EvidenceCollection
            collection=EvidenceCollection(Path(legacy_root),store)
        if persistence is None:
            from leaflab.evidence.persistence import EvidencePersistence
            persistence=EvidencePersistence(store,collection)
        self.collection=collection;self.records=persistence
        self.controller=controller;self.legacy_root=Path(legacy_root)
        self._reference_lock=threading.Lock()
        controller.attach_evidence(persistence)

    def collection_page(self,query):
        _fields(query,{'q','source','split','disagreement','offset','limit','missing_predictions','review_status','crop_sensitive'})
        disagreement=query.get('disagreement');missing=query.get('missing_predictions');review=query.get('review_status')
        crop=query.get('crop_sensitive')
        if disagreement not in (None,'0','1') or missing not in (None,'0','1') or crop not in (None,'0','1'):
            raise ValueError('Invalid evidence filter.')
        if review not in (None,'pending','reviewed','needs_expert'):raise ValueError('Invalid review filter.')
        offset=_integer(query.get('offset','0'),0,100000);limit=_integer(query.get('limit','30'),1,100)
        options=dict(query=query.get('q',''),source=query.get('source'),split=query.get('split'),
                     disagreement=None)
        rows=[];page=None
        while page is None or len(rows)<page['total']:
            page=self.collection.list_items(**options,offset=len(rows),limit=100)
            rows.extend(page['items'])
            if not page['items']:break
        statuses=self.records.review_statuses()
        runs=self.records.list_runs()
        rows=[dict(joined_item(item,runs),review_status=statuses.get(item['id'],'pending')) for item in rows]
        summary=dict(total=len(rows),model_disagreement=sum(r.get('disagreement') is True for r in rows),
                     reviewed=sum(r['review_status']=='reviewed' for r in rows),
                     missing_model_evidence=sum(len(r.get('predictions',[]))<2 for r in rows),
                     crop_sensitive=sum(r['crop_sensitive'] for r in rows))
        filtered=[r for r in rows if (review is None or r['review_status']==review)
                  and (missing is None or (len(r.get('predictions',[]))<2)==(missing=='1'))
                  and (disagreement is None or r['disagreement'] is (disagreement=='1'))
                  and (crop is None or r['crop_sensitive']==(crop=='1'))]
        availability=dict(page['availability'])
        availability.setdefault('status',availability.get('collection','available'))
        return dict(items=filtered[offset:offset+limit],total=len(filtered),offset=offset,limit=limit,
                    summary=summary,availability=availability)

    def handle(self,method,path,query,body):
        parts=path.strip('/').split('/')
        if method=='GET' and path=='/api/evidence/collection':
            return 200,self.collection_page(query),'application/json'
        if query:raise ValueError('Unknown evidence query.')
        if len(parts)>=4 and parts[:3]==['api','evidence','items'] and method=='GET':
            item_id=unquote(parts[3]);self.collection.get_item(item_id)
            if len(parts)==4:
                runs=self.records.list_runs(item_id)
                value=dict(joined_item(self.collection.get_item(item_id),runs),**self.records.history(item_id))
                value['runs']=runs
                return 200,value,'application/json'
            if len(parts)==5 and parts[4]=='preview':return 200,self.collection.preview(item_id),'image/jpeg'
            if len(parts)==5 and parts[4]=='export':
                from leaflab.storage.exports import private_free,MAX_EXPORT
                import json
                detail=dict(joined_item(self.collection.get_item(item_id),self.records.list_runs(item_id)),**self.records.history(item_id))
                value=dict(schema_version=1,notice='Dataset annotations and human notes are separate. Uncalibrated model scores are not a diagnosis.',
                           item=private_free(detail))
                if len(json.dumps(value,allow_nan=False).encode())>MAX_EXPORT:raise ValueError('Export exceeds its local limit.')
                return 200,value,'application/json'
            if len(parts)==5 and parts[4]=='references':
                runs=[r for r in self.records.list_runs(item_id) if r['status']=='completed' and r['box'] is None]
                value=max(runs,key=lambda r:(r.get('created_at',''),r['id']))['result']['references'] if runs else dict(status='unavailable',cards=[],
                    limitations=['No retained reference analysis. Request an original view explicitly.'])
                return 200,value,'application/json'
        if len(parts)==5 and parts[:3]==['api','evidence','references'] and parts[4]=='preview' and method=='GET':
            from leaflab.evidence.lens import resolve_reference
            from leaflab.storage.images import inspect_image
            # Reference membership is checked by A; strip metadata before browser delivery.
            with self._reference_lock:
                data=resolve_reference(unquote(parts[3]),legacy_root=self.legacy_root)
            return 200,inspect_image(data)[3],'image/jpeg'
        if path in ('/api/evidence/notes','/api/evidence/reviews') and method=='POST':
            key='note' if path.endswith('notes') else 'status'
            _fields(body,{'item_id',key},{'item_id',key});self.collection.get_item(body['item_id'])
            action=self.records.add_note if key=='note' else self.records.add_review
            return 201,action(body['item_id'],body[key]),'application/json'
        if path=='/api/evidence/practice':
            if method=='POST':
                _fields(body,{'item_id'})
                value=self.records.create_practice(**body)
                item_id=value['item_id']
                return 201,dict(value,item={'id':item_id},preview_url=f'/api/evidence/items/{item_id}/preview'),'application/json'
            if method=='GET':return 200,{'attempts':self.records.practice_history()},'application/json'
        if len(parts)==5 and parts[:3]==['api','evidence','practice'] and parts[4]=='answer' and method=='POST':
            _fields(body,{'answer'},{'answer'})
            answer=body['answer']
            if answer not in ('early_blight','late_blight','leaf_mold','unsure'):raise ValueError('Invalid practice answer.')
            value=self.records.answer_practice(parts[3],guess=None if answer=='unsure' else answer,unsure=answer=='unsure')
            item=dict(value['reveal']);item.setdefault('dataset_label',item.get('label_id'))
            item.setdefault('id',value.get('item_id'))
            return 200,dict(value,answer=answer,item=item),'application/json'
        if path=='/api/evidence/runs' and method=='POST':
            _fields(body,{'command_id','item_id','model_id','box','investigation_id'},
                    {'command_id','item_id','model_id','box'})
            if body['model_id'] not in ('compact','dino'):raise ValueError('Invalid model.')
            box=body['box']
            if box is not None:
                if (type(box) is not list or len(box)!=4 or any(type(x) not in (int,float) or not math.isfinite(x) for x in box)
                        or not 0<=box[0]<box[2]<=1 or not 0<=box[1]<box[3]<=1 or not body.get('investigation_id')):
                    raise ValueError('A normalized crop and original investigation are required.')
            elif body.get('investigation_id') is not None:raise ValueError('An original starts a new investigation.')
            self.collection.get_item(body['item_id'])
            run=self.controller.submit_lens(dict(body,include_references=True))
            return 202,run,'application/json'
        if len(parts)==4 and parts[:3]==['api','evidence','runs'] and method=='GET':
            return 200,self.records.get_run(parts[3]),'application/json'
        raise ValueError('Unknown evidence route.')
