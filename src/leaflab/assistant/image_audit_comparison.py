"""Bounded experimental operator; Main alone admits real execution.

Original/default/history remain unchanged. No resume generation or alternate arm.
The text-only control is experimental, not a normal third pass or fallback.
"""
import argparse
import hashlib
import math
import multiprocessing
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
import re
import shutil
import time

from leaflab.app import launcher
from leaflab.app.assistant import execute_assistant_job
from leaflab.assistant.collections import AssistantCollections
from leaflab.assistant.records import AssistantRecords, ERRORS
from leaflab.evidence.collection import EvidenceCollection, SOURCE_PATH, SOURCE_SHA
from leaflab.storage import Store
from leaflab.storage.files import directory, read_bytes, regular, safe_path, used_bytes, write_blob
from . import understand, description_comparison as prior
from . import image_audit as native, image_audit_contract as c, image_audit_panel as panel_contract
from .statement_units import build_statement_table, validate_statement_table, StatementError

POLICY_ID = c.POLICY_ID
MIN_FREE = 15*1024**3
RECORD_LIMIT = 65536
EVIDENCE_LIMIT = 8*1024**2
PREPARATION_LIMIT = 256*1024
LIMITS = dict(cold_call_seconds=300, model_seconds=5400, orchestration_seconds=180,
    wall_seconds=5580, preparation_bytes=262144, evidence_bytes=8388608,
    record_bytes=65536, raw_bytes=32768, audit_bytes=4096, min_free_bytes=MIN_FREE,
    store_quota_bytes=2147483648, max_calls=18)
OWNED = ('statement_units','image_audit_contract','image_audit','image_audit_panel','image_audit_comparison')
POST_ASSESSMENT = {'claim-locks.json','neutral-map.json','neutral-bindings.json','audit-packet.json'} | {
    f'{kind}-a{n:02d}.json' for kind in ('claims','cues') for n in range(1,7)}


class ComparisonError(ValueError):
    def __init__(self, code):
        allowed = c.CODES | {'record_limit','low_disk','size_limit','budget_exhausted','existing_run',
            'unknown_owner','busy','lifecycle_failed','deadline_exceeded','process_interrupted',
            'cancelled','child_exit_unproven','network_denied','pass1_unavailable','unit_limit',
            'coverage_invalid','worker_failure'}
        self.code = code if type(code) is str and code in allowed else 'runtime_failure'
        super().__init__('Image audit comparison unavailable: '+self.code+'.')


def require(ok, code='identity_changed'):
    if not ok:
        raise ComparisonError(code)


def _error_code(error, default='runtime_failure'):
    code=default
    try:
        code=getattr(error,'code',default)
    except Exception:
        pass
    return ComparisonError(code).code


def _source_root():
    return Path(__file__).absolute().parents[3]


def read_record(path, expected=None):
    raw = read_bytes(path, RECORD_LIMIT, expected)
    value = c.decode_json(raw)
    require(raw==c.canonical_bytes(value)+b'\n')
    return value


def _reserved_bytes(root):
    db_path=root/'store/leaflab.sqlite3'
    if not db_path.exists(): return 0
    regular(db_path)
    import sqlite3
    db=sqlite3.connect(db_path.as_uri()+'?mode=ro',uri=True)
    try:
        reserved=0
        for table in ('jobs','evidence_runs','robust_runs','assistant_jobs'):
            if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",(table,)).fetchone():
                continue
            values=db.execute('SELECT reserved_bytes FROM '+table).fetchall()
            require(all(type(row[0]) is int and row[0]>=0 for row in values))
            reserved+=sum(row[0] for row in values)
        return reserved
    finally:
        db.close()


def check_capacity(root, additional):
    require(type(additional) is int and additional>=0, 'size_limit')
    root = directory(root)
    reserved=_reserved_bytes(root)
    size = used_bytes(root)
    require(size+reserved+additional<=EVIDENCE_LIMIT, 'size_limit')
    require(shutil.disk_usage(root).free>=MIN_FREE+reserved+additional, 'low_disk')
    return size


def write_record(root, name, value):
    panel_contract.relative_path(name)
    raw = c.canonical_bytes(value)+b'\n'
    require(len(raw)<=RECORD_LIMIT, 'record_limit')
    root = directory(root)
    check_capacity(root, len(raw))
    path = root/name
    directory(path.parent, create=True)
    write_blob(path, raw)
    require(read_bytes(path, RECORD_LIMIT)==raw, 'publication_failed')
    return hashlib.sha256(raw).hexdigest()


def _collections(legacy_root, store):
    # No classifier predictions or semantic ratings enter this mechanism.
    value = object.__new__(AssistantCollections)
    value.store = store
    value.evidence = EvidenceCollection(legacy_root, store, prediction_sources=())
    return value


def _membership(legacy_root):
    collections = _collections(legacy_root, None)
    rows = []
    for member in collections.items('source'):
        record = collections.evidence._record(member['id'])
        require(record['split']=='train' and record['eligibility']=='leaf')
        rows.append(dict(item_id=member['id'], original_sha256=member['image_sha256'],
            group_id=member['group_id'], source_image_id=record['image_id'],
            source_record_ref=SOURCE_PATH+'#/image_id/'+record['image_id'],
            original_relative_path=record['image_path'], collection_id='source',
            split='train', eligibility='leaf'))
    require(len(rows)==580 and len({r['source_image_id'] for r in rows})==580
            and len({r['original_sha256'] for r in rows})==578
            and len({r['group_id'] for r in rows})==452)
    return rows


def _verify_panel(legacy_root, panel):
    for authority in panel['authority_records']:
        # B does not interpret/reconstruct historical exposure documents: Main
        # freezes the closed join map, retaining each documentary source digest.
        path = panel_contract.relative_path(authority['path'])
        read_bytes(Path(legacy_root)/path, 8*1024**2, authority['sha256'])
    panel_contract.validate_panel(panel, membership=_membership(legacy_root))
    require(panel['membership_binding']['source_sha256']==SOURCE_SHA or
            panel['membership_binding']['source_count']!=580)


def _verify_original(legacy_root):
    require(understand._acceptance(legacy_root)=='passed')
    return hashlib.sha256(read_bytes(Path(legacy_root)/understand.RECEIPT, 16384)).hexdigest()


def _sources():
    root = _source_root()
    # Freeze the whole small local LeafLab package, including restoration imports.
    # This is code, not an asset scan or full historical archive extraction.
    paths = sorted((root/'src/leaflab').rglob('*.py'))
    paths += [root/f'tests/leaflab/assistant/test_{name}.py' for name in OWNED]
    return {str(path.relative_to(root)):hashlib.sha256(read_bytes(path, 1024**2)).hexdigest()
            for path in paths}


def verify_sources(manifest):
    require(type(manifest.get('source_sha256s')) is dict and bool(manifest['source_sha256s']))
    for name, digest in manifest['source_sha256s'].items():
        panel_contract.relative_path(name); c.sha(digest)
        read_bytes(_source_root()/name, 1024**2, digest)


def planned_rows(panel):
    rows = []
    require(type(panel) is dict and len(panel['selected_cases'])==6)
    for n, case in enumerate(panel['selected_cases']):
        original_slot = len(rows)+1
        order = ['original']+(['image_audit','text_audit'] if n%2==0 else ['text_audit','image_audit'])
        for condition in order:
            rows.append(dict(slot=len(rows)+1, case_id=case['case_id'], item_id=case['item_id'],
                condition=condition, parent_slot=None if condition=='original' else original_slot,
                status='pending', error=None, job_id=None, job_sha256=None,
                request_sha256=None, ledger_sha256=None))
    return rows


def freeze_manifest(*, legacy_root, panel, reference_sha256s):
    _verify_panel(legacy_root, panel)
    require(set(reference_sha256s)=={r['case_id'] for r in panel['selected_cases']})
    for digest in reference_sha256s.values(): c.sha(digest)
    baseline = dict(c.PROFILE, max_new_tokens=128)
    baseline['prompt_sha256'] = hashlib.sha256((understand.SYSTEM+'\n'+understand.PROMPT).encode()).hexdigest()
    value = dict(schema_version=1, policy_id=POLICY_ID, selection_sha256=c.digest(panel),
        reference_sha256s=reference_sha256s, source_sha256s=_sources(),
        original_acceptance_sha256=_verify_original(legacy_root),
        model=dict(model_id=understand.MODEL,model_revision=understand.REVISION,
                   weights_sha256={k:v[1] for k,v in understand.SHARDS.items()}),
        profile_baseline=baseline, profile_audit=dict(c.PROFILE), limits=dict(LIMITS),
        planned_rows=planned_rows(panel))
    return dict(value, run_id=c.digest(value))


def _reference_bindings(selection_path, references_root, panel):
    selection_sha = hashlib.sha256(read_bytes(selection_path,RECORD_LIMIT)).hexdigest()
    result = {}
    keys = {'schema_version','case_id','item_id','group_id','original_sha256','selection_manifest_ref',
            'digest','reference_policy_id','observer','inspected_original','created_at','lock_status',
            'meanings','ambiguity_notes','limitations'}
    for case in panel['selected_cases']:
        path = references_root/('reference-'+case['case_id']+'.json')
        value = read_record(path)
        require(type(value) is dict and set(value)==keys and type(value['schema_version']) is int
                and value['schema_version']==1 and value['lock_status']=='locked')
        require(all(value[k]==case[k] for k in ('case_id','item_id','group_id','original_sha256')))
        require(value['digest']==selection_sha and value['selection_manifest_ref']=='preparation/selection.json')
        require(type(value['observer']) is dict and bool(value['observer'])
                and type(value['created_at']) is str and bool(value['created_at'])
                and type(value['meanings']) is list and type(value['ambiguity_notes']) is list
                and type(value['limitations']) is list)
        require(type(value['inspected_original']) is dict
                and value['inspected_original'].get('sha256')==case['original_sha256'])
        require(_utc(value['created_at'])<=datetime.now(timezone.utc))
        result[case['case_id']] = hashlib.sha256(read_bytes(path, RECORD_LIMIT)).hexdigest()
    return result


def _inventory(root):
    result = {}
    for path in sorted(root.rglob('*')):
        require(not path.is_symlink())
        if not path.is_file(): continue
        name = str(path.relative_to(root))
        if name=='receipt.json' or (path.parent==root/'assessment' and path.name in POST_ASSESSMENT) \
                or re.fullmatch(r'assessment/neutral/a0[1-6]-n[12]\.json',name):
            continue
        limit = EVIDENCE_LIMIT if name.startswith('store/') else RECORD_LIMIT
        result[name] = hashlib.sha256(read_bytes(path, limit)).hexdigest()
    return result


def reconcile_existing(root, manifest):
    if not root.exists(): return None
    directory(root)
    if (root/'receipt.json').exists():
        receipt = read_record(root/'receipt.json')
        require(type(receipt) is dict and receipt.get('run_id')==manifest['run_id'])
        require(c.canonical_bytes(read_record(root/'preparation/manifest.json'))==c.canonical_bytes(manifest))
        require(receipt.get('output_sha256s')==_inventory(root))
        _validate_retained(root, manifest)
        return receipt
    # A preparation-only root is not a previously started model run.
    allowed = {'preparation/selection.json','preparation/manifest.json'} | {
        f'assessment/reference-a{n:02d}.json' for n in range(1,7)}
    actual = {str(p.relative_to(root)) for p in root.rglob('*') if p.is_file()}
    require(actual and actual<=allowed, 'existing_run')
    return None


def _validate_retained(root, manifest):
    rows = read_record(root/'rows.json')
    require(type(rows) is list and len(rows)==18)
    for row, planned in zip(rows,manifest['planned_rows']):
        require(set(row)==set(planned) and all(row[k]==planned[k] for k in
                ('slot','case_id','item_id','condition','parent_slot')))
        require(row['status'] in ('completed','failed','unattempted','interrupted'))
        if row['job_id'] is None: continue
        job = read_record(root/f"jobs/slot-{row['slot']:02d}.json")
        require(job['id']==row['job_id'] and c.digest(job)==row['job_sha256'])
        if row['status']!='completed': continue
        case = next(v for v in read_record(root/'preparation/selection.json')['selected_cases']
                    if v['case_id']==row['case_id'])
        if row['condition']=='original':
            c.validate_job(job,item_id=case['item_id'],original_sha256=case['original_sha256'])
        else:
            table=read_record(root/f"units/{row['case_id']}.json")
            request=read_record(root/f"requests/{row['case_id']}-{row['condition']}.json")
            original=read_record(root/f"jobs/slot-{row['parent_slot']:02d}.json")
            ledger=read_record(root/f"ledgers/{row['case_id']}-{row['condition']}.json")
            c.validate_ledger(ledger,pass1_job=original,audit_job=job,table=table,request=request)
            require(request['request_sha256']==row['request_sha256'] and c.digest(ledger)==row['ledger_sha256'])


def _finalize(root, receipt, manifest, rows):
    pending = [row for row in rows if row['status']=='pending']
    if pending:
        reason = receipt.get('error') or next((r['error'] for r in rows if r['error']), 'process_interrupted')
        for row in pending:
            row.update(status='unattempted', error=reason)
    write_record(root,'rows.json',rows)
    if not (root/'assessment/baseline-packet.json').exists():
        _baseline_packet(root,manifest,rows)
    # Checkpoint/close before immutable whole-file inventory. No repair on resume.
    if (root/'store/leaflab.sqlite3').exists():
        import sqlite3
        db=sqlite3.connect(root/'store/leaflab.sqlite3')
        try:
            checkpoint=db.execute('PRAGMA wal_checkpoint(TRUNCATE)').fetchone()
            require(checkpoint[0]==0,'publication_failed')
            # Finalized experiment Store is read-only on resume. Let SQLite
            # remove its own drained runtime sidecars before immutable inventory.
            require(db.execute('PRAGMA journal_mode=DELETE').fetchone()[0]=='delete','publication_failed')
        finally:
            db.close()
    lifecycle = {k:v for k,v in receipt.items() if k not in ('calls_started','model_seconds','started')}
    life_sha = write_record(root,'lifecycle.json',lifecycle)
    wall = max(0.,time.monotonic()-receipt['started'])
    model = receipt['model_seconds']
    overhead = max(0.,wall-model)
    error = receipt.get('error')
    if wall>5580 or model>5400 or overhead>180: error=error or 'budget_exhausted'
    status = 'failed' if error else 'completed' if all(r['status']=='completed' for r in rows) else 'incomplete'
    value = dict(schema_version=1,policy_id=POLICY_ID,run_id=manifest['run_id'],status=status,error=error,
        model_seconds=model,orchestration_seconds=overhead,wall_seconds=wall,calls_started=receipt['calls_started'],
        rows_sha256=hashlib.sha256(read_bytes(root/'rows.json',RECORD_LIMIT)).hexdigest(),
        lifecycle_sha256=life_sha,output_sha256s=_inventory(root),
        limitations=['Development panel only; model opinions are not verified visual truth.',
                     'Procedural blinding is imperfect; no automatic adoption.'])
    write_record(root,'receipt.json',value)


@contextmanager
def exclusive_run_lifecycle(app_workspace, legacy_root, owned_app, receipt, root, manifest, rows):
    """New finalizer; read-only reuse of owned drain/restore primitives only."""
    code = None
    quiesced = False
    receipt.update(exclusive=False, restoration='not_required', overrun=False)
    workspace = directory(app_workspace)
    with launcher.locked(workspace/'.app-launch.lock',blocking=False):
        try:
            instance=launcher.read_instance(workspace)
            if instance is not None:
                expected=prior._owned_identity(owned_app,instance,workspace,legacy_root)
                require(owned_app is not None,'unknown_owner')
                for name,digest in manifest['source_sha256s'].items():
                    read_bytes(owned_app.package_root/name,1024**2,digest)
                prior._assert_idle(workspace,instance)
                require(prior._observe_owner(owned_app.pid)==expected,'unknown_owner')
                require(launcher.read_instance(workspace)==instance,'unknown_owner')
                shutdown_error=False
                try:
                    prior._app_request(instance,'/api/shutdown',body={'mode':'finish_current'})
                except Exception:
                    shutdown_error=True
                except (KeyboardInterrupt,SystemExit) as exc:
                    prior._defer_control(receipt,type(exc)); shutdown_error=True
                receipt['shutdown_response']='unknown' if shutdown_error else 'accepted'
                require(prior._wait_app_exit(owned_app,expected,receipt,receipt['started']),'unknown_owner')
                quiesced=True
                require(not shutdown_error and not receipt.get('pending_control'),'lifecycle_failed')
                require(not receipt.get('overrun'),'budget_exhausted')
            elif owned_app is not None:
                require(prior._observe_owner(owned_app.pid) is None,'unknown_owner')
            with launcher.locked(workspace/'.app-server.lock',blocking=False):
                require(launcher.read_instance(workspace)==instance,'unknown_owner')
                receipt['exclusive']=True
                yield
        except (KeyboardInterrupt,SystemExit) as exc:
            prior._defer_control(receipt,type(exc))
        except Exception as exc:
            code=_error_code(exc,'lifecycle_failed')
            receipt['error']=code
        finally:
            if quiesced: prior._restore_app(owned_app,workspace,legacy_root,receipt)
            if receipt.get('restoration')=='failed': receipt['error']='lifecycle_failed'
            while True:
                try:
                    _finalize(root,receipt,manifest,rows)
                    break
                except (KeyboardInterrupt,SystemExit) as exc:
                    prior._defer_control(receipt,type(exc))
                except Exception:
                    code=code or 'publication_failed'
                    break
    if receipt.get('pending_control'):
        control=KeyboardInterrupt if receipt['pending_control']=='KeyboardInterrupt' else SystemExit
        raise control() from None
    if code: raise ComparisonError(code) from None


@contextmanager
def offline_child():
    # Child-local Python client/DNS denial, not a claim of OS native sandboxing.
    import os
    import socket
    from unittest.mock import patch
    def deny(*args,**kw): raise ComparisonError('network_denied')
    with patch.dict(os.environ,{'HF_HUB_OFFLINE':'1','TRANSFORMERS_OFFLINE':'1'}), \
         patch.object(socket.socket,'connect',deny), patch.object(socket.socket,'connect_ex',deny), \
         patch.object(socket,'create_connection',deny), patch.object(socket,'getaddrinfo',deny), \
         patch.object(socket,'gethostbyname',deny), patch.object(socket,'gethostbyname_ex',deny):
        yield


def run_slot_child(store_root, legacy_root, job_id, slot_number, manifest_path):
    require(type(slot_number) is int and 1<=slot_number<=18)
    root=Path(store_root).parent
    legacy_root=Path(legacy_root)
    manifest=read_record(Path(manifest_path))
    verify_sources(manifest)
    selection=read_record(root/'preparation/selection.json')
    references=_reference_bindings(root/'preparation/selection.json',root/'assessment',selection)
    expected=freeze_manifest(legacy_root=legacy_root,panel=selection,reference_sha256s=references)
    require(c.canonical_bytes(manifest)==c.canonical_bytes(expected))
    require(read_record(root/'execution-started.json')=={'schema_version':1,'run_id':manifest['run_id']})
    row=manifest['planned_rows'][slot_number-1]
    store=Store(Path(store_root))
    collections=_collections(legacy_root,store)
    records=AssistantRecords(store,collections)
    job=records.get_job(job_id)
    require(job['command_id']==manifest['run_id'][:32]+f"_slot_{slot_number:02d}"
            and job['request']=={'item_id':row['item_id']} and job['status']=='queued')
    error=None
    with offline_child():
        if row['condition']=='original':
            execute_assistant_job(records,collections,legacy_root,job_id,captioner=understand.describe_image)
            return
        try:
            table=read_record(root/f"units/{row['case_id']}.json")
            request=read_record(root/f"requests/{row['case_id']}-{row['condition']}.json")
            original=read_record(root/f"jobs/slot-{row['parent_slot']:02d}.json")
            case=next(v for v in selection['selected_cases'] if v['case_id']==row['case_id'])
            result=c.validate_job(original,item_id=case['item_id'],original_sha256=case['original_sha256'])
            require(c.canonical_bytes(records.get_job(original['id']))==c.canonical_bytes(original))
            require(original['command_id']==manifest['run_id'][:32]+f"_slot_{row['parent_slot']:02d}")
            require(result['completion_reason']=='eos' and result['identity']['output_tokens']<128,
                    'pass1_unavailable')
            try:
                validate_statement_table(table,result['text'])
            except StatementError:
                raise ComparisonError('identity_changed') from None
            c.validate_request(request,table=table)
            expected_request=c.render_request(condition=row['condition'],case_id=row['case_id'],
                item_id=case['item_id'],original_sha256=case['original_sha256'],
                pass1_job_id=original['id'],pass1_job_sha256=c.digest(original),table=table)
            require(c.canonical_bytes(request)==c.canonical_bytes(expected_request))
            records.start_job(job_id); records.progress(job_id,0,1,'describing')
            data=collections.read_image(row['item_id']) if row['condition']=='image_audit' else None
            result=native.audit_description(data,legacy_root=legacy_root,request=request,table=table,
                producer_sha256=manifest['source_sha256s']['src/leaflab/assistant/image_audit.py'],
                parser_sha256=manifest['source_sha256s']['src/leaflab/assistant/image_audit_contract.py'])
            require(len(c.canonical_bytes(result))<=RECORD_LIMIT,'record_limit')
            records.finish_job(job_id,result)
        except Exception as exc:
            error=_error_code(exc)
    if error:
        write_record(root,f'failures/slot-{slot_number:02d}.json',dict(slot=slot_number,error=error))
        if records.get_job(job_id)['status'] in ('queued','running'):
            records.fail_job(job_id,error if error in ERRORS else 'runtime_failure')


def _process(**kwargs):
    return multiprocessing.get_context('spawn').Process(**kwargs)


class _ObservedChild:
    """Observe exit before close/publication without changing the drain primitive."""
    def __init__(self, child):
        self.child=child
        self.proven_exit=None
        self.control=None
    def _call(self, function, **kw):
        try:
            return function(**kw)
        except (KeyboardInterrupt,SystemExit) as exc:
            self.control=type(exc)
            raise
    @property
    def exitcode(self):
        return self._call(lambda:self.child.exitcode)
    def is_alive(self):
        alive=self._call(self.child.is_alive)
        if alive is False and type(self.exitcode) is int and self.proven_exit is None:
            self.proven_exit=time.monotonic()
        return alive
    def join(self, **kw):
        return self._call(self.child.join,**kw)
    def terminate(self):
        return self._call(self.child.terminate)
    def kill(self):
        return self._call(self.child.kill)
    def close(self):
        return self._call(self.child.close)


def _execute_slot(records, collections, row, manifest, root, receipt):
    started=time.monotonic(); child=job=None; error=control=None
    cold_started=cold_seconds=None
    drain_seconds=0.
    preparation_end=started
    try:
        verify_sources(manifest)
        require(time.monotonic()-receipt['started']+300<=5580 and receipt['model_seconds']+300<=5400,
                'budget_exhausted')
        require(time.monotonic()-receipt['started']-receipt['model_seconds']<=180,'budget_exhausted')
        check_capacity(root,2*1024**2)
        require(not any(j['command_id']==manifest['run_id'][:32]+f"_slot_{row['slot']:02d}"
                        for j in records.list_jobs()),'existing_run')
        job=records.enqueue(manifest['run_id'][:32]+f"_slot_{row['slot']:02d}",'describe',{'item_id':row['item_id']})
        row['job_id']=job['id']
        write_record(root,f"dispatch/slot-{row['slot']:02d}.json",dict(slot=row['slot'],job_id=job['id'],
            run_id=manifest['run_id'],status='intent_recorded'))
        # Recheck after parent preparation/publication, not merely at slot entry.
        require(time.monotonic()-receipt['started']-receipt['model_seconds']<=180,'budget_exhausted')
        require(time.monotonic()-receipt['started']+300<=5580,'budget_exhausted')
        process=_process(target=run_slot_child,args=(str(records.store.root),str(collections.root)
            if hasattr(collections,'root') else str(collections.evidence.legacy_root),job['id'],row['slot'],
            str(root/'preparation/manifest.json')),daemon=False)
        child=_ObservedChild(process)
        require(time.monotonic()-receipt['started']-receipt['model_seconds']<=180,'budget_exhausted')
        receipt['calls_started']+=1
        preparation_end=cold_started=time.monotonic()
        process.start()
        child.join(timeout=max(0.,300-(time.monotonic()-cold_started)))
        if child.is_alive() or time.monotonic()-cold_started>300: error='deadline_exceeded'
    except (KeyboardInterrupt,SystemExit) as exc:
        control=type(exc); error='cancelled'
    except Exception as exc:
        error=_error_code(exc)
    finally:
        if child is not None:
            drain_started=time.monotonic()
            drained={}
            prior._drain_owned(child,drained,evidence_root=None)
            drain_seconds=max(0.,time.monotonic()-drain_started)
            if child.control is not None:
                control=child.control
                error='cancelled'
            if drained.get('error') or drained.get('cleanup_errors'):
                error=drained.get('error') or 'worker_failure'
            if drained.get('child_exitcode')!=0: error=error or 'worker_failure'
            if cold_started is not None:
                # Unknown exit remains a fail-closed intervention, not a latency claim.
                require(child.proven_exit is not None,'child_exit_unproven')
                cold_seconds=max(0.,child.proven_exit-cold_started)
                receipt['model_seconds']+=cold_seconds
                if cold_seconds>300: error=error or 'deadline_exceeded'
            write_record(root,f"drain/slot-{row['slot']:02d}.json",drained)
        if cold_started is None: preparation_end=time.monotonic()
    publication_started=time.monotonic()
    if job is not None:
        job=records.get_job(job['id'])
        if job['status'] in ('queued','running'):
            records.fail_job(job['id'],'deadline_exceeded' if error=='deadline_exceeded' else 'process_interrupted')
            job=records.get_job(job['id'])
        write_record(root,f"jobs/slot-{row['slot']:02d}.json",job)
        require(read_record(root/f"jobs/slot-{row['slot']:02d}.json")==records.get_job(job['id']), 'publication_failed')
        row['job_sha256']=c.digest(job)
        error=error or (job['error'] if job['status']!='completed' else None)
    if error:
        row.update(status='failed' if job is not None else 'unattempted',error=error)
    else:
        row['status']='completed'
    adapter=None
    if job is not None and job['result'] is not None:
        adapter=job['result']['elapsed_seconds']
    write_record(root,f"timing/slot-{row['slot']:02d}.json",dict(schema_version=1,slot=row['slot'],
        preparation_seconds=max(0.,preparation_end-started),cold_seconds=cold_seconds,
        adapter_seconds=adapter,publication_seconds=max(0.,time.monotonic()-publication_started),
        drain_seconds=drain_seconds,wall_seconds=max(0.,time.monotonic()-started),
        attempted=cold_started is not None))
    if control: raise control() from None
    return job


def _baseline_packet(root, manifest, rows):
    cases=[]
    for row in rows:
        if row['condition']!='original': continue
        item=dict(case_id=row['case_id'],item_id=row['item_id'],status=row['status'],
            job_record=f"jobs/slot-{row['slot']:02d}.json" if row['job_id'] else None,
            job_sha256=row['job_sha256'],table_record=None,table_sha256=None)
        path=root/f"units/{row['case_id']}.json"
        if path.exists():
            item.update(table_record=str(path.relative_to(root)),table_sha256=c.digest(read_record(path)))
        cases.append(item)
    write_record(root,'assessment/baseline-packet.json',dict(schema_version=1,
        run_id=manifest['run_id'],kind='description_baseline_packet',cases=cases))


def run_comparison(*, app_workspace, legacy_root, evidence_root, selection_path,
                   references_root, owned_app=None):
    app_workspace,legacy_root,evidence_root,selection_path,references_root=[safe_path(Path(p)) for p in
        (app_workspace,legacy_root,evidence_root,selection_path,references_root)]
    require(selection_path==evidence_root/'preparation/selection.json'
            and references_root==evidence_root/'assessment')
    require(evidence_root==legacy_root/'outputs/visual_assistant/image_audit_20261002')
    panel=read_record(selection_path)
    references=_reference_bindings(selection_path,references_root,panel)
    manifest=freeze_manifest(legacy_root=legacy_root,panel=panel,reference_sha256s=references)
    existing=reconcile_existing(evidence_root,manifest)
    if existing is not None: return existing
    directory(evidence_root)
    check_capacity(evidence_root,2*1024**2)
    require(used_bytes(evidence_root)<=PREPARATION_LIMIT,'size_limit')
    write_record(evidence_root,'preparation/manifest.json',manifest)
    verify_sources(manifest)
    rows=planned_rows(panel)
    receipt=dict(started=time.monotonic(),model_seconds=0.,calls_started=0,error=None)
    with exclusive_run_lifecycle(app_workspace,legacy_root,owned_app,receipt,evidence_root,manifest,rows):
        write_record(evidence_root,'execution-started.json',dict(schema_version=1,run_id=manifest['run_id']))
        store=Store(evidence_root/'store')
        collections=_collections(legacy_root,store)
        records=AssistantRecords(store,collections)
        for case in panel['selected_cases']:
            slots=[r for r in rows if r['case_id']==case['case_id']]
            original=_execute_slot(records,collections,slots[0],manifest,evidence_root,receipt)
            reason='pass1_unavailable'
            table=None
            if slots[0]['status']=='completed':
                try:
                    result=c.validate_job(original,item_id=case['item_id'],original_sha256=case['original_sha256'])
                    require(result['completion_reason']=='eos' and result['identity']['output_tokens']<128,'pass1_unavailable')
                    table=build_statement_table(result['text'])
                except (c.AuditError,StatementError,ComparisonError) as exc:
                    reason=getattr(exc,'code','pass1_unavailable')
            if table is None:
                for row in slots[1:]: row.update(status='unattempted',error=reason)
                continue
            write_record(evidence_root,f"units/{case['case_id']}.json",table)
            requests={}
            for row in slots[1:]:
                request=c.render_request(condition=row['condition'],case_id=case['case_id'],item_id=case['item_id'],
                    original_sha256=case['original_sha256'],pass1_job_id=original['id'],
                    pass1_job_sha256=c.digest(original),table=table)
                requests[row['condition']]=request
                row['request_sha256']=request['request_sha256']
                write_record(evidence_root,f"requests/{case['case_id']}-{row['condition']}.json",request)
            for row in slots[1:]:
                audit=_execute_slot(records,collections,row,manifest,evidence_root,receipt)
                if row['status']!='completed': continue
                try:
                    ledger=c.build_ledger(run_id=manifest['run_id'],case=case,pass1_job=original,
                        table=table,request=requests[row['condition']],audit_job=audit)
                    write_record(evidence_root,f"ledgers/{case['case_id']}-{row['condition']}.json",ledger)
                    row['ledger_sha256']=c.digest(ledger)
                    if ledger['status']!='valid': row.update(status='failed',error=ledger['error'])
                except c.AuditError as exc:
                    row.update(status='failed',error=exc.code)
        _baseline_packet(evidence_root,manifest,rows)
    return read_record(evidence_root/'receipt.json')


def _utc(value):
    require(type(value) is str and re.fullmatch(
        r'[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]{1,6})?Z',value) is not None)
    parsed=None
    try:
        parsed=datetime.fromisoformat(value.replace('Z','+00:00'))
    except ValueError:
        pass
    require(parsed is not None)
    return parsed


def release_audit_packet(root, *, claim_locks_path, neutral_map_path):
    root=directory(root)
    manifest=read_record(root/'preparation/manifest.json')
    reconcile_existing(root,manifest)
    packet=read_record(root/'assessment/baseline-packet.json')
    rows=read_record(root/'rows.json')
    selection=read_record(root/'preparation/selection.json')
    require(type(packet) is dict and packet.get('run_id')==manifest['run_id']
            and type(packet.get('cases')) is list and len(packet['cases'])==6)
    packet_sha=hashlib.sha256(read_bytes(root/'assessment/baseline-packet.json',RECORD_LIMIT)).hexdigest()
    rows_sha=hashlib.sha256(read_bytes(root/'rows.json',RECORD_LIMIT)).hexdigest()
    locks=read_record(claim_locks_path)
    require(type(locks) is dict and set(locks)=={'schema_version','locks'}
            and type(locks['schema_version']) is int and locks['schema_version']==1
            and type(locks['locks']) is list and len(locks['locks'])==6)
    require(claim_locks_path==root/'assessment/claim-locks.json'
            and neutral_map_path==root/'assessment/neutral-map.json')
    prior_packet_path=root/'assessment/audit-packet.json'
    disclosed_at=(read_record(prior_packet_path)['disclosed_at'] if prior_packet_path.exists() else
                  datetime.now(timezone.utc).isoformat().replace('+00:00','Z'))
    disclosure=_utc(disclosed_at)
    require(disclosure<=datetime.now(timezone.utc))
    entries=[]
    for case,item,lock in zip(selection['selected_cases'],packet['cases'],locks['locks']):
        row=next(r for r in rows if r['case_id']==case['case_id'] and r['condition']=='original')
        job_path=root/f"jobs/slot-{row['slot']:02d}.json"
        table_path=root/f"units/{case['case_id']}.json"
        original=read_record(job_path) if row['job_id'] is not None else None
        require(original is not None or (not job_path.exists() and row['job_sha256'] is None
                and row['status']!='completed'))
        if original is not None:
            require(original['id']==row['job_id'] and c.digest(original)==row['job_sha256'])
        table=read_record(table_path) if table_path.exists() else None
        require(original is not None or table is None)
        expected_item=dict(case_id=case['case_id'],item_id=case['item_id'],status=row['status'],
            job_record=str(job_path.relative_to(root)) if original is not None else None,
            job_sha256=row['job_sha256'],table_record=str(table_path.relative_to(root)) if table is not None else None,
            table_sha256=c.digest(table) if table is not None else None)
        require(c.canonical_bytes(item)==c.canonical_bytes(expected_item))
        require(type(lock) is dict and set(lock)=={'schema_version','case_id','pass1_job_sha256','statement_table_sha256',
                            'lock_status','created_at','assessment_sha256'})
        require(type(lock['schema_version']) is int and lock['schema_version']==1
                and type(lock['case_id']) is str and lock['case_id']==item['case_id']
                and type(lock['lock_status']) is str and lock['lock_status']=='locked'
                and lock['pass1_job_sha256']==item['job_sha256']
                and lock['statement_table_sha256']==item['table_sha256'])
        for key in ('pass1_job_sha256','statement_table_sha256','assessment_sha256'):
            if lock[key] is not None: c.sha(lock[key])
        require(lock['assessment_sha256'] is not None)
        claims=read_record(root/f"assessment/claims-{item['case_id']}.json",lock['assessment_sha256'])
        require(type(claims) is dict and all(k in claims for k in lock if k!='assessment_sha256'))
        require(c.canonical_bytes({k:claims[k] for k in lock if k!='assessment_sha256'})==
                c.canonical_bytes({k:lock[k] for k in lock if k!='assessment_sha256'}))
        require(_utc(lock['created_at'])<=disclosure)
        if original is not None:
            require(_utc(original['updated_at'])<=_utc(lock['created_at']))
        else:
            # No fictional job clock: use the genuine finalized packet's local
            # publication observation, not an invented baseline updated_at.
            published=datetime.fromtimestamp(regular(root/'assessment/baseline-packet.json').st_mtime,
                                             timezone.utc)
            require(published<=_utc(lock['created_at']))
        if table is None:
            dependency=next(r for r in rows if r['case_id']==case['case_id'] and r['condition']!='original')
            reason=row['error'] or dependency['error']
            require(type(reason) is str and ComparisonError(reason).code==reason)
            expected_claim=dict(**{k:case[k] for k in ('item_id','group_id','original_sha256')},
                baseline_packet_record='assessment/baseline-packet.json',baseline_packet_sha256=packet_sha,
                finalized_rows_record='rows.json',finalized_rows_sha256=rows_sha,
                baseline_slot=row['slot'],baseline_row=row,assessment_status='unavailable',
                unavailable_reason=reason,propositions=[],qualifier_relations=[],unit_judgments=[],
                reference_detail_status=None,baseline_chronology='applicable' if original is not None else 'not_applicable',
                baseline_updated_at=original['updated_at'] if original is not None else None)
            require(all(k in claims for k in expected_claim))
            require(c.canonical_bytes({k:claims[k] for k in expected_claim})==c.canonical_bytes(expected_claim))
        entries.append(dict(case_id=item['case_id'],assessment_sha256=lock['assessment_sha256']))
    neutral=read_record(neutral_map_path)
    require(neutral=={'schema_version':1,'conditions':{'n1':'image_audit','n2':'text_audit'}} or
            neutral=={'schema_version':1,'conditions':{'n1':'text_audit','n2':'image_audit'}})
    visible_cases, bindings = [], []
    for item in packet['cases']:
        audits={}
        for neutral_id, condition in neutral['conditions'].items():
            row=next(r for r in rows if r['case_id']==item['case_id'] and r['condition']==condition)
            job_path=f"jobs/slot-{row['slot']:02d}.json" if row['job_id'] else None
            job=read_record(root/job_path) if job_path else None
            raw=job['result'] if job and job['result'] is not None else None
            ledger_path=f"ledgers/{item['case_id']}-{condition}.json"
            ledger=read_record(root/ledger_path) if (root/ledger_path).exists() else None
            projection=dict(schema_version=1,case_id=item['case_id'],neutral_id=neutral_id,
                status=ledger['status'] if ledger else 'unavailable',error=ledger['error'] if ledger else row['error'],
                raw_text=raw['text'] if raw else None,completion_reason=raw['completion_reason'] if raw else None,
                output_tokens=raw['identity']['output_tokens'] if raw else None,
                assessments=ledger['assessments'] if ledger else [],visual_support='unknown',
                independent_verification='not_assessed')
            name=f"assessment/neutral/{item['case_id']}-{neutral_id}.json"
            projection_sha=write_record(root,name,projection)
            audits[neutral_id]=name
            bindings.append(dict(case_id=item['case_id'],neutral_id=neutral_id,condition=condition,
                projection_record=name,projection_sha256=projection_sha,job_record=job_path,
                job_sha256=row['job_sha256'],ledger_record=ledger_path if ledger else None,
                ledger_sha256=row['ledger_sha256']))
        visible_cases.append(dict(case_id=item['case_id'],audits=audits))
    # Never export condition-bearing paths/identities or the two-choice map digest
    # to C's visible packet. Original producer records remain untouched.
    write_record(root,'assessment/neutral-bindings.json',dict(schema_version=1,run_id=manifest['run_id'],
        neutral_map_sha256=hashlib.sha256(read_bytes(neutral_map_path,RECORD_LIMIT)).hexdigest(),bindings=bindings))
    result=dict(schema_version=1,run_id=manifest['run_id'],claim_locks=entries,disclosed_at=disclosed_at,
        cases=visible_cases,
        limitations=['Main must attest no earlier disclosure; structural blinding is imperfect.'])
    write_record(root,'assessment/audit-packet.json',result)
    return result


def main(argv=None):
    parser=argparse.ArgumentParser(description='Private bounded image-audit development operator.')
    for name in ('legacy-root','app-workspace','evidence-root','selection','references-root'):
        parser.add_argument('--'+name,type=Path,required=True)
    parser.add_argument('--dry-run',action='store_true')
    args=parser.parse_args(argv)
    values={name.replace('-','_'):getattr(args,name.replace('-','_')) for name in
            ('legacy-root','app-workspace','evidence-root','selection','references-root')}
    if not all(p.is_absolute() and '..' not in p.parts for p in values.values()):
        parser.error('Absolute local paths required.')
    if args.dry_run:
        print('cases=6 max_cold_calls=18 model_seconds=5400 orchestration_seconds=180 wall_seconds=5580 native=0 provider=0 outputs=no')
        return 0
    code=None
    try:
        run_comparison(**values)
    except Exception as exc:
        code=_error_code(exc)
    if code:
        print('Image audit unavailable: '+ComparisonError(code).code)
        return 2
    return 0


if __name__=='__main__':
    raise SystemExit(main())
