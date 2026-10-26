"""Inactive public runner; generated-only process lifecycle engineering seam."""
import argparse
from dataclasses import asdict
import json
import math
import multiprocessing
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time

from leaflab.inference.contracts import LABELS, canonical
from leaflab.storage.errors import StorageError
from .contracts import TASK_TEXTS, CONTRAST_TEXTS, probabilities
from .validation_inputs import DeclaredPanel, ScoreRow, LIMITS, require, sha, cached_identity
from .validation_outputs import Journal

# There is no issued native release. JSON/CLI/env cannot add one.
NATIVE_RELEASES = ("{\"artifact_kind\":\"selective-scientific-terminal-observation\",\"cleanup_confirmed\":true,\"clock\":\"same-host-monotonic\",\"exit_code\":0,\"invocation_parent_pid\":31734,\"job_pid\":31737,\"manifest_sha256\":\"69de81a85124b03c47f2124f9b3a53d6c2432e5352d69294c2f8476b6ad6fdc5\",\"observed_finished_monotonic\":118033.802676125,\"observed_started_monotonic\":115115.992069833,\"operator\":\"Main-Supervisor\",\"output_root\":\"/Users/virayatta/Atlas/projects/vlm_vs_specialized_image_classification/outputs/selective_prediction/scientific_run_20261008_sampler_repair\",\"pgid\":31737,\"preparation_root\":\"/Users/virayatta/Atlas/projects/vlm_vs_specialized_image_classification/outputs/selective_prediction/native_connection_20261008/panel-v2\",\"release_sha256\":\"6b5c0bf588008fd0b2d9fecb52f00d2db3bf977fdc768b60c3c7254c13e45429\",\"schema_version\":1}",)


def native_release(request=None, output_root=None):
    # No record traversal (including paths) is permitted under the empty gate.
    if not NATIVE_RELEASES or request is None:
        raise ValueError('native_execution_unavailable')
    from .scientific_execution import native_records
    releases,_=native_records()
    if not releases:raise ValueError('native_execution_unavailable')
    require(type(request) is Path or isinstance(request,Path),'scientific_request_path')
    for record in releases:
        if record['preparation_root']==str(request) and (
                output_root is None or record['output_root']==str(output_root)):
            return record
    raise ValueError('native_execution_unavailable')


def sample_resources(pid, root):
    """Sample this supervisor's process tree; unsupported observation is unknown."""
    rss=free=output=None
    try:
        result=subprocess.run(['ps','-axo','pid=,ppid=,rss='],capture_output=True,
                              text=True,check=True,timeout=.25)
        entries={int(p):(int(parent),int(kib)*1024) for p,parent,kib in
                 (line.split() for line in result.stdout.splitlines())}
        seen={os.getpid()}
        while True:
            found={p for p,(parent,_) in entries.items() if parent in seen}
            if found <= seen:
                break
            seen |= found
        if os.getpid() in entries and (pid is None or pid in seen):
            rss=sum(entries[p][1] for p in seen if p in entries)
    except (OSError,ValueError,subprocess.SubprocessError):
        pass
    try:
        free=shutil.disk_usage(root).free
    except (OSError,ValueError):
        pass
    try:
        output=output_census(root)
    except (OSError,ValueError,StorageError):
        pass
    return dict(rss_bytes=rss,free_bytes=free,output_bytes=output)


def output_census(root):
    """Count all files; only an exact atomic temporary can cause one rescan.

    An opened private directory pins the inode across both censuses. This is a
    bounded measurement, not permission to skip files or retry producer work.
    """
    from leaflab.storage.files import directory,regular
    root=directory(root);before=root.lstat()
    key=lambda info:(info.st_dev,info.st_ino,info.st_mode,info.st_uid)
    fd=os.open(root,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW|os.O_CLOEXEC)
    try:
        stamp=key(os.fstat(fd))
        require(stamp==key(before),'resource_root_changed')
        def check_root():
            directory(root)
            require(key(root.lstat())==stamp==key(os.fstat(fd)),'resource_root_changed')
        for attempt in range(2):
            check_root();total=0;rescan=False
            for path in root.iterdir():
                require(path.parent==root,'resource_entry_path')
                try:
                    total+=regular(path).st_size
                except FileNotFoundError:
                    check_root()
                    expected=re.fullmatch(r'\.checkpoint-[a-z0-9_]{8}|\.pending-[0-9a-f]{32}',path.name)
                    if attempt or expected is None:raise
                    rescan=True;break
            check_root()
            if not rescan:return total
        raise ValueError('resource_census_unknown')
    finally:
        os.close(fd)


def _worker(pipe, factory, spec):
    session=None
    try:
        session=factory(spec)
        session.__enter__()
        identity=session.identity() if spec['kind']=='scope' else {'generated':'compact','fold':spec['fold']}
        pipe.send(('loaded',identity))
        while True:
            kind,payload=pipe.recv()
            if kind=='close':
                session.__exit__(None,None,None);session=None
                pipe.send(('closed',None));return
            try:
                if kind=='texts':
                    output=[session.encode_text(text) for text in TASK_TEXTS+CONTRAST_TEXTS]
                elif kind=='image':
                    output=session.encode_image(payload)
                else:
                    output=session.predict(payload['record'],deadline=payload['deadline'])
                canonical(output)
                pipe.send(('result',output))
            except Exception:
                pipe.send(('failed',None))
    except (Exception, KeyboardInterrupt):
        # No third-party text/context/paths cross the process boundary.
        pass
    finally:
        if session is not None:
            try:
                session.__exit__(None,None,None)
            except Exception:
                pass
        pipe.close()


class StopCollection(Exception):
    pass


def _guard(pid, monitor, journal, deadline, clock, cancelled, limits=LIMITS):
    if cancelled():
        raise StopCollection('cancelled')
    if clock()>=deadline:
        raise StopCollection('timeout')
    sample=monitor(pid)
    require(type(sample) is dict and set(sample)=={'rss_bytes','free_bytes','output_bytes'},'resource_sample_schema')
    require(all(v is None or type(v) is int for v in sample.values()),'resource_sample_values')
    if any(type(v) is not int or v<0 for v in sample.values()):
        journal.runtime['resource_failure']=dict(source='monitor',sample=dict(sample),
            unknown_components=sorted(k for k,v in sample.items() if v is None or v<0))
        raise StopCollection('resource_unknown')
    if sample['rss_bytes']>limits['rss_bytes']:
        raise StopCollection('rss_limit')
    if sample['free_bytes']<limits['min_free_bytes']:
        raise StopCollection('storage_limit')
    try:
        actual=output_census(journal.root)
    except (OSError,ValueError,StorageError):
        journal.runtime['resource_failure']=dict(source='secondary_output_census',sample=dict(sample),
            unknown_components=['output_bytes'],actual_output_bytes=None)
        raise StopCollection('resource_unknown') from None
    if max(sample['output_bytes'],actual)>limits['output_bytes']:
        raise StopCollection('output_limit')
    peak=journal.runtime['sampled_peak_rss_bytes']
    journal.runtime['sampled_peak_rss_bytes']=max(peak or 0,sample['rss_bytes'])


class _Session:
    def __init__(self,factory,spec,*,journal,monitor,cancelled,clock,deadline,
                 worker_target=_worker,limits=LIMITS,cleanup_deadline=None):
        self.journal,self.monitor,self.cancelled=journal,monitor,cancelled
        self.clock,self.deadline=clock,deadline
        self.cleanup_deadline=cleanup_deadline
        self.limits=dict(limits)
        context=multiprocessing.get_context('spawn')
        self.parent,self.child=context.Pipe()
        self.process=context.Process(target=worker_target,args=(self.child,factory,spec),daemon=True)
        self.started=False;self.closed=False
        kind='scope_load' if spec['kind']=='scope' else 'fold_load'
        self.load_kind,self.fold=kind,spec.get('fold')
        token=journal.reserve(kind,fold=self.fold)
        self.load_attempt_id=token
        started=clock()
        try:
            self.process.start();self.started=True;self.child.close()
            result,value=self.wait()
            if result!='loaded':
                raise StopCollection('load_failed')
            self.identity=canonical(value)
            journal.finish(token,'success',clock()-started)
        except BaseException:
            self.close()
            raise

    def wait(self):
        while True:
            _guard(self.process.pid,self.monitor,self.journal,self.deadline,self.clock,self.cancelled,self.limits)
            if self.parent.poll(.05):
                try:
                    return self.parent.recv()
                except EOFError:
                    raise StopCollection('worker_exit') from None
            if not self.process.is_alive():
                raise StopCollection('worker_exit')

    def request(self,kind,payload,*,stage,sample_id=None,count=1):
        token=self.journal.reserve(stage,sample_id,count=count)
        started=self.clock()
        self.parent.send((kind,payload))
        result,value=self.wait()
        if result=='failed':
            self.journal.finish(token,'failed',self.clock()-started)
            return None
        require(result=='result','worker_message_integrity')
        try:
            if kind=='texts':
                require(type(value) is list and len(value)==10)
                for vector in value:
                    _unit(vector)
            elif kind=='image':
                _unit(value)
            else:
                require(type(value) is dict and set(value)=={'probabilities','predicted_label','identity'})
                require(canonical(value['identity'])==self.identity)
                p=probabilities(value['probabilities'])
                require(value['predicted_label']==LABELS[max(range(3),key=p.__getitem__)])
        except (ValueError,TypeError,KeyError):
            self.journal.finish(token,'invalid_score',self.clock()-started)
            raise StopCollection('invalid_score') from None
        self.journal.finish(token,'success',self.clock()-started)
        return value

    def close(self, *, normal=False, cleanup_deadline=None):
        if self.closed:
            return
        self.closed=True;known=True;acknowledged=False;pid=self.process.pid
        if cleanup_deadline is None:cleanup_deadline=getattr(self,'cleanup_deadline',None)
        def window(seconds):
            return seconds if cleanup_deadline is None else max(0.,min(seconds,cleanup_deadline-self.clock()))
        try:
            if self.started:
                if self.process.is_alive():
                    try:
                        self.parent.send(('close',None))
                        self.process.join(timeout=window(.2))
                    except (OSError,BrokenPipeError):
                        pass
                if self.process.is_alive():
                    self.process.terminate();self.process.join(timeout=window(1))
                if self.process.is_alive():
                    self.process.kill();self.process.join(timeout=window(1))
                known=not self.process.is_alive()
                if known:
                    if self.parent.poll():
                        try:
                            acknowledged=self.parent.recv()[0]=='closed'
                        except (EOFError,OSError):
                            pass
                    self.process.close()
        finally:
            self.parent.close();self.child.close()
            self.journal.runtime['cleanup_known'] &= known
            self.journal.runtime.setdefault('cleanup_events',[]).append(
                dict(pid=pid,load_attempt_id=self.load_attempt_id,kind=self.load_kind,fold=self.fold,
                     worker_reaped=known,producer_close_acknowledged=acknowledged))
            self.journal.save()
        if not known:
            raise StopCollection('cleanup_unknown')
        if normal and not acknowledged:
            raise StopCollection('producer_cleanup_unknown')


def _unit(vector):
    require(type(vector) is list and len(vector)==512 and
        all(type(x) in (float,int) and math.isfinite(x) for x in vector),'invalid_embedding')
    require(abs(sum(x*x for x in vector)-1)<1e-5,'unit_embedding_required')
    return vector


def _counts(events):
    def count(kind,status=None):
        return sum(e['count'] for e in events if e['kind']==kind and (status is None or e['status']==status))
    return dict(scope_load_attempts=count('scope_load'),scope_loads=count('scope_load','success'),
        fold_load_attempts=count('fold_load'),fold_loads=count('fold_load','success'),
        text_attempts=count('scope_text'),text_encodes=count('scope_text','success'),
        image_attempts=count('scope_image'),image_completed=count('scope_image','success'),
        specialist_attempts=count('specialist'),specialist_completed=count('specialist','success'),
        specialist_views=10*count('specialist','success'),specialist_views_reserved=10*count('specialist'),
        specialist_views_unknown_upper_bound=10*count('specialist','reserved'),
        image_failed=count('scope_image','failed')+count('scope_image','invalid_score'),
        specialist_failed=count('specialist','failed')+count('specialist','invalid_score'),
        supported_fresh_forwards=0,
        unknown_attempts=sum(e['count'] for e in events if e['status']=='reserved'))


def collect_generated(panel, *, scope_factory, fold_factory, read_image, monitor, cancelled,
                      output_root, clock=time.monotonic):
    require(type(panel) is DeclaredPanel and panel.generated,'generated_programmatic_seam_only')
    root=Path(output_root)
    if (root/'manifest.json').exists():
        from .validation_outputs import reuse_validation,checked_read,decode
        reuse_validation(root,expected_inputs=json.loads(panel.input_json))
        return dict(reused=True,complete=True,
            scores=[decode(line) for line in checked_read(root/'scores.jsonl',LIMITS['output_bytes']).splitlines()],
            arrivals=[decode(line) for line in checked_read(root/'arrivals.jsonl',LIMITS['output_bytes']).splitlines()],
            runtime=decode(checked_read(root/'runtime.json',LIMITS['output_bytes'])))
    specs=dict(scope={'kind':'scope'},folds={f:{'kind':'fold','fold':f} for f in range(3)})
    return _collect(panel,scope_factory=scope_factory,fold_factory=fold_factory,read_image=read_image,
        monitor=monitor,cancelled=cancelled,output_root=output_root,clock=clock,
        deadline=clock()+LIMITS['total_seconds'],producer_specs=specs,
        record_path=lambda row:'generated:boundary',worker_target=_worker)


def _collect(panel, *, scope_factory, fold_factory, read_image, monitor, cancelled,
             output_root, clock, deadline, producer_specs, record_path, worker_target,
             execution_record=None, execution_reservation=None):
    journal=Journal(Path(output_root),panel,execution_reservation=execution_reservation)
    if execution_record is not None:
        journal.runtime['scientific_release']=execution_record
        journal.save()
    session=None
    held={r['image_id']:r for r in json.loads(panel.input_json)['held_rows']}
    scores={r.sample_id:dict(sample_id=r.sample_id,scope_status='not_attempted',
        specialist_status='success' if r.scope=='S' else 'not_attempted',cosines=None,
        probabilities=tuple(held[r.sample_id]['probabilities']) if r.scope=='S' else None,
        predicted_label=held[r.sample_id]['predicted_label'] if r.scope=='S' else None,
        scope_identity_json=None,specialist_identity_json=cached_identity(panel,r)
        if r.scope=='S' else None) for r in panel.rows}
    try:
        _guard(None,monitor,journal,deadline,clock,cancelled)
        session=_Session(scope_factory,dict(producer_specs['scope'],journal_root=str(journal.root)),
            journal=journal,monitor=monitor,cancelled=cancelled,clock=clock,deadline=deadline,
            worker_target=worker_target,cleanup_deadline=deadline+5 if execution_record is not None else None)
        vectors=session.request('texts',None,stage='scope_text',count=10)
        require(type(vectors) is list and len(vectors)==10,'ten_ordered_text_vectors_required')
        vectors=[_unit(v) for v in vectors]
        for row in panel.rows:
            _guard(session.process.pid,monitor,journal,deadline,clock,cancelled)
            # File/path/digest authority is not a model decoding outcome. A
            # contradiction stops this collection, even if the reader wraps it.
            data=read_image(row)
            require(type(data) is bytes and sha(data)==row.image_sha256,'image_identity_changed')
            vector=session.request('image',data,stage='scope_image',sample_id=row.sample_id)
            score=scores[row.sample_id]
            if vector is None:
                score['scope_status']='failed'
                continue
            _unit(vector)
            score.update(scope_status='success',cosines=tuple(sum(a*b for a,b in zip(vector,v)) for v in vectors),
                         scope_identity_json=session.identity)
        session.close(normal=True);session=None
        for fold in sorted({r.fold for r in panel.rows if r.scope=='U'}):
            session=_Session(fold_factory,dict(producer_specs['folds'][fold],journal_root=str(journal.root)),
                journal=journal,monitor=monitor,cancelled=cancelled,clock=clock,deadline=deadline,
                worker_target=worker_target,cleanup_deadline=deadline+5 if execution_record is not None else None)
            for row in panel.rows:
                if row.scope!='U' or row.fold!=fold:
                    continue
                record=dict(item=json.loads(row.original_item_json),scope='U',path=record_path(row))
                value=session.request('predict',{'record':record,'deadline':deadline},stage='specialist',sample_id=row.sample_id)
                score=scores[row.sample_id]
                if value is None:
                    score['specialist_status']='failed'
                    continue
                require(canonical(value['identity'])==session.identity,'fold_identity_changed')
                score.update(specialist_status='success',probabilities=tuple(value['probabilities']),
                    predicted_label=value['predicted_label'],specialist_identity_json=canonical(value['identity']))
                ScoreRow(**score)
            session.close(normal=True);session=None
        journal.runtime['complete']=True
    except (StopCollection,ValueError,OSError,EOFError,StorageError) as error:
        reason=str(error) if isinstance(error,StopCollection) else 'integrity_or_worker_failure'
        journal.runtime['stop_reason']=reason
    finally:
        if session is not None:
            session.close()
        for identity,row in journal.arrivals.items():
            for stage in ('scope_status','specialist_status'):
                if row[stage] not in ('success','not_attempted'):
                    scores[identity][stage]=row[stage]
        journal.runtime['counts']=_counts(journal.runtime['events'])
        journal.runtime['elapsed_seconds']=clock()-journal.runtime['started_monotonic']
        journal.save()
    validated=tuple(ScoreRow(**score) for score in scores.values())
    return dict(complete=journal.runtime['complete'],scores=[asdict(r) for r in validated],
                arrivals=list(journal.arrivals.values()),runtime=journal.runtime)


def main(argv=None):
    started=time.monotonic()  # Before parsing and admission, not merely before inference.
    parser=argparse.ArgumentParser(description='Inactive finite selective validation; no native release.')
    commands=parser.add_subparsers(dest='command',required=True)
    for command in ('check','run','verify'):
        sub=commands.add_parser(command);sub.add_argument('--request',required=True)
        if command in ('run','verify'):
            sub.add_argument('--output',required=True)
    try:
        args=parser.parse_args(argv)
    except SystemExit as error:
        return error.code
    try:
        if args.command=='verify':
            from .scientific_execution import verify_scientific
            result=verify_scientific(Path(args.request),Path(args.output))
            print(canonical(result))
            return 0 if result['bounded_scientific_completion'] is True else 4
        record=native_release(Path(args.request),Path(args.output) if args.command=='run' else None)
        from .scientific_execution import load_scientific_inputs,dispatch_scientific
        if args.command=='check':
            load_scientific_inputs(record)
            print(canonical(dict(release_id=record['release_id'],workload=record['workload'],models_loaded=False)))
            return 0
        result=dispatch_scientific(record,started_monotonic=started)
        print(canonical(result))
        return 0 if (result.get('invocation_success') is True or
                     result.get('bounded_scientific_completion') is True) else 4
    except (ValueError,OSError,KeyError,TypeError,StorageError):
        print('native_execution_unavailable' if not NATIVE_RELEASES else 'scientific_integrity_refusal',file=sys.stderr)
        return 3


if __name__=='__main__':
    raise SystemExit(main())
