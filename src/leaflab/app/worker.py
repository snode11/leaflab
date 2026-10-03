"""One spawned CPU worker. Test factories are Python-only, never HTTP or environment."""
import hashlib
import json
import multiprocessing
from pathlib import Path
import threading

from .jobs import JobStore


def verify_previous_sources(jobs,job_id,root):
    """Check retained producer bytes before resuming a production runtime."""
    from leaflab.storage.files import read_bytes
    with jobs.db() as c:
        values=[json.loads(row[0]) for row in c.execute('SELECT result_json FROM analysis_runs WHERE job_id=?',(job_id,))]
    for value in values:
        if value['status']!='success':continue
        identity=value['identity']
        if identity.get('legacy_origin')!=str(root):raise ValueError('Source identity changed.')
        producer=identity.get('producer')
        if type(producer) is not dict or not producer:raise ValueError('Source provenance absent.')
        for relative,digest in producer.items():
            path=Path(relative)
            if path.is_absolute() or '..' in path.parts or not path.parts or path.parts[0]!='experiments':
                raise ValueError('Invalid retained producer identity.')
            read_bytes(root/path,2**20,digest)


def _run_job(store_type,root,quota,min_free,legacy_root,job_id,factory):
    store=store_type(Path(root),quota_bytes=quota,min_free_bytes=min_free)
    jobs=JobStore(store)
    try:
        jobs.start(job_id)
        if factory is None:
            verify_previous_sources(jobs,job_id,Path(legacy_root))
            from leaflab.inference import PredictionSession
            factory=PredictionSession
        for model in ('compact','dino'):
            items=[i for i in jobs.pending(job_id) if i['model']==model]
            if not items:continue
            loaded=False
            with factory(model,legacy_root=Path(legacy_root)) as session:
                for item in items:
                    if jobs.cancel_requested(job_id):
                        jobs.finish(job_id);return
                    attempt=jobs.begin(item['id'],'processing' if loaded else 'loading')
                    data=store.read_image(item['image_id'])
                    if hashlib.sha256(data).hexdigest()!=item['image_sha256']:
                        jobs.stop(job_id,'failed','input_changed');return
                    result=session.predict(data).to_dict()
                    jobs.commit(item['id'],attempt,result)
                    loaded=loaded or result['status']=='success'
        jobs.finish(job_id)
    except BaseException:
        # Keep all committed rows; no secret exception strings/body in the database.
        jobs.stop(job_id,'failed','runtime_failure')


class Controller:
    def __init__(self,store,legacy_root,*,predictor_factory=None):
        self.store=store;self.legacy_root=Path(legacy_root)
        self.jobs=JobStore(store);self.jobs.recover()
        self._factory=predictor_factory
        self.error=None
        self._process=None;self._job_id=None
        self._lock=threading.RLock();self._stopping=threading.Event();self._thread=None

    def tick(self):
        with self._lock:
            if self._process is not None:
                if self._process.is_alive():return
                self._process.join()
                # Bootstrap can exit before jobs.start; never redispatch that queued job.
                if self.jobs.get(self._job_id)['status'] in ('queued','running'):
                    self.jobs.stop(self._job_id)
                self._process.close();self._process=None;self._job_id=None
            if self._stopping.is_set():return
            queued=[j for j in self.jobs.list() if j['status']=='queued']
            if not queued:return
            self._job_id=queued[0]['id']
            try:
                self._process=multiprocessing.get_context('spawn').Process(target=_run_job,
                    args=(type(self.store),str(self.store.root),self.store.quota_bytes,self.store.min_free_bytes,
                          str(self.legacy_root),self._job_id,self._factory),daemon=True)
                self._process.start()
            except BaseException:
                self.jobs.stop(self._job_id,'failed','runtime_failure')
                if self._process is not None:self._process.close()
                self._process=None;self._job_id=None
                raise

    def start(self):
        if self._thread is not None:return
        def loop():
            while not self._stopping.wait(.1):
                try:self.tick()
                except Exception:
                    # The next health/job read remains usable; no unbounded retry of an active item.
                    self.error='controller_failure'
                    self._stopping.set()
        self._thread=threading.Thread(target=loop,name='leaflab-job-controller',daemon=True)
        self._thread.start()

    def shutdown(self,mode='cancel',*,timeout=300):
        if mode not in ('cancel','finish_current'):raise ValueError('Invalid shutdown mode.')
        self._stopping.set()
        if self._thread is not None:self._thread.join(timeout=2)
        with self._lock:
            process=self._process;job_id=self._job_id
            if process is None:return
            self.jobs.cancel(job_id)
            if mode=='finish_current':process.join(timeout=timeout)
            if process.is_alive():
                process.terminate();process.join(timeout=2)
            if process.is_alive():
                process.kill();process.join(timeout=2)
            if self.jobs.get(job_id)['status']=='running':self.jobs.stop(job_id,'cancelled','cancelled')
            process.close();self._process=None;self._job_id=None
