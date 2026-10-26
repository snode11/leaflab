"""One-shot local scientific orchestration; preparation alone grants no execution."""
import ast
from contextlib import contextmanager
import math
import multiprocessing
import os
from pathlib import Path
import re
import signal
import subprocess
import threading
import time

from leaflab.inference.contracts import canonical
from leaflab.storage.files import directory, safe_path, write_blob
from .native_inputs import (NativePreparation, CODE_FILES, prepare_native_inputs,
                            _read)
from .validation_inputs import LIMITS, decode, require, sha
from .validation_outputs import (_panel, encoded, checkpoint, checked_read, NAMES,
    _validate_collection, _score, publish_validation, reuse_validation, jsonl)
from .native_compatibility import ScopeCompatibilitySession, FoldCompatibilitySession, compatibility_worker
from .native_inputs import _path

RELEASE_FIELDS = frozenset(('schema_version','release_id','operator','preparation_root','legacy_root',
    'output_root','preparation_input_sha256','preparation_files','small_input_sha256s',
    'producer_source_sha256s','held_stream_sha256s','fold_receipt_sha256s','fold_checkpoint_pins',
    'scope_pins','fold_bindings','runtime','bank','panel_sha256','selection_sha256',
    'execution_source_sha256s','source_identity_schemes','limits','workload'))
WORKLOAD = dict(scope_loads=1,text_encodes=10,image_calls=640,fold_loads=3,
                specialist_calls=60,specialist_views=600,supported_fresh_forwards=0)
REQUIRED_CODE = (
    'src/leaflab/selective/scientific_execution.py', 'src/leaflab/selective/validation_runner.py',
    'src/leaflab/selective/validation_outputs.py', 'src/leaflab/selective/evaluation.py',
    'src/leaflab/selective/native_inputs.py', 'src/leaflab/selective/native_compatibility.py',
    'src/leaflab/selective/validation_inputs.py', 'src/leaflab/selective/fold_adapter.py',
    'src/leaflab/selective/contracts.py', 'src/leaflab/inference/contracts.py',
    'src/leaflab/storage/files.py', 'src/leaflab/storage/errors.py',
    'src/leaflab/assistant/retrieval.py', 'src/leaflab/assistant/retrieval_assets.py')
ORIGINAL_CODE = CODE_FILES + ('models.py','regions.py','transforms.py','automatic_train.py','investigator_train.py','automatic.py')
RUNNER_SCHEME = 'single-literal-native-releases-empty-v1'
OBSERVATION_KIND = 'selective-scientific-terminal-observation'
OBSERVATION_FIELDS = frozenset(('schema_version','artifact_kind','operator','release_sha256',
    'preparation_root','output_root','manifest_sha256','invocation_parent_pid','job_pid','pgid',
    'clock','observed_started_monotonic','observed_finished_monotonic','exit_code','cleanup_confirmed'))


def normalized_scientific_runner_sha256(raw):
    """Only one simple literal issuance is masked; all other code remains bound."""
    try:
        tree=ast.parse(raw)
    except (SyntaxError,UnicodeError):
        raise ValueError('scientific_source_shape') from None
    assignments=[n for n in tree.body if isinstance(n,ast.Assign) and
                 any(isinstance(t,ast.Name) and t.id=='NATIVE_RELEASES' for t in n.targets)]
    stores=[n for n in ast.walk(tree) if isinstance(n,ast.Name) and n.id=='NATIVE_RELEASES'
            and isinstance(n.ctx,ast.Store)]
    require(len(assignments)==len(stores)==1,'scientific_source_shape')
    node=assignments[0]
    require(len(node.targets)==1 and isinstance(node.value,ast.Tuple),'scientific_source_shape')
    for element in node.value.elts:
        require(isinstance(element,ast.Constant) and type(element.value) is str,'literal_release_required')
        value=decode(element.value)
        require(type(value) is dict and canonical(value)==element.value,'canonical_release_required')
    lines=raw.splitlines(keepends=True)
    start=sum(map(len,lines[:node.lineno-1]))+node.col_offset
    end=sum(map(len,lines[:node.end_lineno-1]))+node.end_col_offset
    return sha(raw[:start]+b'NATIVE_RELEASES=()'+raw[end:])


def source_identity_schemes():
    result={name:'raw-sha256' for name in REQUIRED_CODE}
    result['src/leaflab/selective/validation_runner.py']=RUNNER_SCHEME
    result.update({'legacy/experiments/leaf_reference/'+name:'raw-sha256' for name in ORIGINAL_CODE})
    return result


def execution_source_sha256s(legacy_root):
    """Required allowlist, never a record-chosen subset. Small source bytes only."""
    root=Path(__file__).resolve().parents[3]
    result={}
    for name in REQUIRED_CODE:
        raw=_read(root/name)
        if name.endswith('/validation_runner.py'):
            digest=normalized_scientific_runner_sha256(raw)
        else:
            digest=sha(raw)
        result[name]=digest
    result.update({'legacy/experiments/leaf_reference/'+name:
                   sha(_read(Path(legacy_root)/'experiments/leaf_reference'/name)) for name in ORIGINAL_CODE})
    return result


def _digest(value):
    require(type(value) is str and re.fullmatch('[0-9a-f]{64}',value),'scientific_digest')


def validate_release(record):
    """Structural contract only; this function does not grant permission."""
    require(type(record) is dict and set(record)==RELEASE_FIELDS,'scientific_release_shape')
    require(type(record['schema_version']) is int and record['schema_version']==1,'scientific_release_version')
    for key in ('operator','release_id'):
        value=record[key]
        require(type(value) is str and value.strip()==value and 0<len(value)<=128
                and value.isascii() and all(ord(c)>=32 and ord(c)!=127 for c in value),'scientific_operator')
    for key in ('preparation_root','legacy_root','output_root'):
        value=record[key]
        require(type(value) is str and Path(value).is_absolute() and str(Path(value))==value
                and '..' not in Path(value).parts,'scientific_roots')
    require(len({record[k] for k in ('preparation_root','legacy_root','output_root')})==3,'scientific_roots')
    for key in ('preparation_input_sha256','panel_sha256','selection_sha256'):_digest(record[key])
    files=record['preparation_files']
    require(type(files) is dict and set(files)=={'inputs.json','bindings.json','manifest.json'},'scientific_preparation_files')
    for value in files.values():
        require(type(value) is dict and set(value)=={'sha256','bytes'} and type(value['bytes']) is int
                and 0<value['bytes']<=8*2**20,'scientific_preparation_file')
        _digest(value['sha256'])
    for key in ('small_input_sha256s','producer_source_sha256s','held_stream_sha256s',
                'fold_receipt_sha256s','fold_checkpoint_pins','execution_source_sha256s'):
        require(type(record[key]) is dict and record[key],'scientific_pin_map')
        for name,value in record[key].items():
            require(type(name) is str and name,'scientific_pin_name');_digest(value)
    require(set(record['execution_source_sha256s'])==set(source_identity_schemes())
            and canonical(record['source_identity_schemes'])==canonical(source_identity_schemes()),
            'scientific_required_code_map')
    for key in ('scope_pins','runtime','bank'):require(type(record[key]) is dict and record[key],'scientific_binding')
    require(type(record['fold_bindings']) is list and len(record['fold_bindings'])==3,'scientific_folds')
    require(canonical(record['limits'])==canonical(LIMITS)
            and canonical(record['workload'])==canonical(WORKLOAD),'scientific_fixed_plan')
    return record


def validate_terminal_observation(record):
    """Closed external Main observation; never an execution authorization."""
    require(type(record) is dict and set(record)==OBSERVATION_FIELDS,'scientific_observation_shape')
    require(type(record['schema_version']) is int and record['schema_version']==1
        and record['artifact_kind']==OBSERVATION_KIND
        and record['clock']=='same-host-monotonic','scientific_observation_version')
    operator=record['operator']
    require(type(operator) is str and operator.strip()==operator and 0<len(operator)<=128
        and operator.isascii() and all(32<=ord(c)<127 for c in operator),'scientific_observation_operator')
    for name in ('preparation_root','output_root'):
        value=record[name]
        require(type(value) is str and Path(value).is_absolute() and str(Path(value))==value
                and '..' not in Path(value).parts,'scientific_observation_roots')
    require(record['preparation_root']!=record['output_root'],'scientific_observation_roots')
    for name in ('release_sha256','manifest_sha256'):_digest(record[name])
    for name in ('invocation_parent_pid','job_pid','pgid'):
        require(type(record[name]) is int and record[name]>0,'scientific_observation_process')
    require(record['job_pid']==record['pgid'],'scientific_observation_process')
    require(type(record['exit_code']) is int and type(record['cleanup_confirmed']) is bool,
            'scientific_observation_outcome')
    for name in ('observed_started_monotonic','observed_finished_monotonic'):
        require(type(record[name]) in (int,float) and math.isfinite(record[name]) and record[name]>=0,
                'scientific_observation_clock')
    require(0<=record['observed_finished_monotonic']-record['observed_started_monotonic']<=LIMITS['total_seconds'],
            'scientific_observation_interval')
    return record


def native_records():
    """Only the existing code literal is authoritative; parse all entries first.

    Duplicate/conflicting observations refuse instead of a first-match positive
    masking another terminal outcome. No paths/assets are traversed here.
    """
    from .validation_runner import NATIVE_RELEASES
    require(type(NATIVE_RELEASES) is tuple,'scientific_registry_shape')
    releases=[];observations=[];seen=set()
    for raw in NATIVE_RELEASES:
        require(type(raw) is str,'literal_release_required')
        record=decode(raw)
        require(type(record) is dict and canonical(record)==raw,'canonical_release_required')
        if record.get('artifact_kind')==OBSERVATION_KIND:
            validate_terminal_observation(record);observations.append(record)
            keys=((OBSERVATION_KIND,record['release_sha256']),
                  (OBSERVATION_KIND,record['preparation_root'],record['output_root']))
        else:
            validate_release(record);releases.append(record)
            keys=(('execution',record['preparation_root'],record['output_root']),)
        require(all(key not in seen for key in keys),'scientific_registry_conflict');seen.update(keys)
    return releases,observations


def _read_frozen(record):
    validate_release(record)
    root=directory(Path(record['preparation_root']))
    require({p.name for p in root.iterdir()}==set(record['preparation_files']),'scientific_preparation_set')
    raw={}
    for name,pin in record['preparation_files'].items():
        raw[name]=_read(root/name,8*2**20,pin['sha256'])
        require(len(raw[name])==pin['bytes'],'scientific_preparation_size')
    inputs=decode(raw['inputs.json']);bindings=decode(raw['bindings.json']);manifest=decode(raw['manifest.json'])
    require(raw['inputs.json']==encoded(inputs) and raw['bindings.json']==encoded(bindings)
            and raw['manifest.json']==encoded(manifest),'scientific_preparation_canonical')
    digest=sha((canonical(inputs)+'\n'+canonical(bindings)).encode())
    require(digest==record['preparation_input_sha256']==manifest['input_sha256']
            and manifest['artifact_kind']=='selective-native-preparation'
            and manifest['scientific_execution'] is False,'scientific_preparation_identity')
    require(manifest['output_hashes']=={n:sha(raw[n]) for n in ('inputs.json','bindings.json')}
            and manifest['output_bytes']=={n:len(raw[n]) for n in ('inputs.json','bindings.json')})
    panel=_panel(inputs)
    require(not panel.generated and len(panel.rows)==640 and sum(r.scope=='S' for r in panel.rows)==580
            and sum(r.scope=='U' for r in panel.rows)==60,'scientific_full_panel')
    frozen=NativePreparation(panel,canonical(bindings),bindings['image_root'],
                             tuple(bindings['compatibility_ids']),digest)
    return frozen,inputs,bindings


def _execution_inputs(inputs,record):
    execution=dict(inputs,input_sha256s=dict(inputs['input_sha256s']),
                   runner_source_sha256s=dict(record['execution_source_sha256s']))
    execution['input_sha256s'].update({'frozen_'+name:pin['sha256'] for name,pin in record['preparation_files'].items()})
    execution['input_sha256s']['scientific_release']=sha(canonical(record).encode())
    _panel(execution)
    return execution


def load_scientific_inputs(record):
    """Frozen preparation plus current execution; no relabelled historical bytes."""
    frozen,inputs,bindings=_read_frozen(record)
    current=prepare_native_inputs(safe_path(Path(record['legacy_root'])))
    historical=dict(inputs);present=decode(current.panel.input_json)
    historical.pop('runner_source_sha256s');present.pop('runner_source_sha256s')
    require(canonical(historical)==canonical(present) and canonical(bindings)==current.bindings_json,
            'scientific_original_authority_changed')
    for key,expected in (
        ('small_input_sha256s',inputs['input_sha256s']),('producer_source_sha256s',inputs['producer_source_sha256s']),
        ('held_stream_sha256s',inputs['held_stream_sha256s']),('fold_receipt_sha256s',inputs['fold_receipt_sha256s']),
        ('fold_checkpoint_pins',inputs['fold_checkpoint_pins']),('scope_pins',bindings['scope']),
        ('fold_bindings',bindings['folds']),('runtime',bindings['runtime']),('bank',inputs['bank'])):
        require(canonical(record[key])==canonical(expected),'scientific_release_binding_changed')
    require(record['panel_sha256']==sha(canonical(inputs['panel']).encode())
            and record['selection_sha256']==sha(canonical(inputs['selection']).encode()),'scientific_selection_changed')
    require(canonical(execution_source_sha256s(record['legacy_root']))==canonical(record['execution_source_sha256s']),
            'scientific_execution_code_changed')
    return frozen,_execution_inputs(inputs,record)


def producer_specs(record,journal_root):
    base=dict(legacy_root=record['legacy_root'],runtime=record['runtime'],scope=record['scope_pins'],
              input_sha256=record['preparation_input_sha256'],release=record,journal_root=str(journal_root))
    return dict(scope=dict(base,kind='scope'),folds={b['fold']:dict(base,kind='fold',fold=b['fold'],binding=b)
                                                  for b in record['fold_bindings']})


def _issued_spec(spec):
    from .validation_runner import native_release
    record=spec['release']
    issued=native_release(Path(record['preparation_root']),Path(record['output_root']))
    require(canonical(record)==canonical(issued),'scientific_constructor_release')
    require(spec['journal_root']==record['output_root'],'scientific_constructor_output_root')
    expected=producer_specs(record,spec['journal_root'])
    expected=expected['scope'] if spec['kind']=='scope' else expected['folds'][spec['fold']]
    require(canonical(spec)==canonical(expected),'scientific_constructor_binding')


class ScopeScientificSession(ScopeCompatibilitySession):
    """Same owning methods, a distinct scientific constructor/gate."""
    def __init__(self,spec):
        _issued_spec(spec)
        self.spec=spec;self.session=None


class FoldScientificSession(FoldCompatibilitySession):
    def __init__(self,spec):
        _issued_spec(spec)
        self.spec=spec;self.adapter=None;self.torch=None;self.previous_threads=None


def collect_scientific(preparation,execution_inputs,record,*,scope_factory,fold_factory,read_image,
                       monitor,cancelled,clock,deadline,execution_reservation=None):
    """Full faithful collector. Tests replace heavy factories with scalar sessions."""
    from .validation_runner import _collect
    require(type(preparation) is NativePreparation and not preparation.panel.generated,'scientific_preparation')
    panel=_panel(execution_inputs)
    require(panel.rows==preparation.panel.rows,'scientific_panel_changed')
    return _collect(panel,scope_factory=scope_factory,fold_factory=fold_factory,read_image=read_image,
        monitor=monitor,cancelled=cancelled,output_root=record['output_root'],clock=clock,deadline=deadline,
        producer_specs=producer_specs(record,record['output_root']),
        record_path=lambda row:str(_path(Path(preparation.image_root),decode(row.original_item_json)['image_path'])),
        worker_target=compatibility_worker,execution_record=record,execution_reservation=execution_reservation)


def establish_job(pipe,reservation):
    """First child operation. No model descendant exists before parent adoption."""
    os.setsid()
    identity=dict(pid=os.getpid(),pgid=os.getpgrp())
    require(identity['pid']==identity['pgid'],'job_group_identity')
    pipe.send(('group',identity))
    kind,value=pipe.recv()
    require(kind=='adopt' and canonical(value)==canonical(reservation),'job_reservation_adoption')


def scientific_job(pipe,record,started,work_deadline,reservation,*,factories=None):
    """Non-daemon job owns serial model workers, both analysis passes and writes."""
    establish_job(pipe,reservation)
    try:
        from .validation_runner import sample_resources, StopCollection
        from .evaluation import evaluate_panel
        if time.monotonic()>=work_deadline:raise StopCollection('timeout')
        preparation,inputs=load_scientific_inputs(record)
        root=Path(record['output_root'])
        boundary=factories or dict(scope=ScopeScientificSession,fold=FoldScientificSession,
            read_image=lambda row:_read(_path(Path(preparation.image_root),row.image_relative_path),32*2**20,
                                       row.image_sha256),monitor=lambda pid:sample_resources(pid,root))
        collection=collect_scientific(preparation,inputs,record,
            scope_factory=boundary['scope'],fold_factory=boundary['fold'],read_image=boundary['read_image'],
            monitor=boundary['monitor'],cancelled=lambda:False,clock=time.monotonic,
            deadline=work_deadline,execution_reservation=reservation)
        if time.monotonic()>=work_deadline:raise StopCollection('timeout')
        begin=time.monotonic()
        evaluation=evaluate_panel(_panel(inputs),tuple(_score(r) for r in collection['scores'])) if collection['complete'] else None
        evaluation_seconds=time.monotonic()-begin
        if time.monotonic()>=work_deadline:raise StopCollection('timeout')
        begin=time.monotonic()
        draft=publish_validation(root,inputs=inputs,collection=collection,evaluation=evaluation,defer_manifest=True)
        collection['runtime']['analysis_timing']=dict(evaluation_seconds=evaluation_seconds,
            reconstruction_and_writes_seconds=time.monotonic()-begin)
        checkpoint(root,'runtime.json',encoded(collection['runtime']))
        raw=checked_read(root/'runtime.json',LIMITS['output_bytes'])
        draft['output_hashes']['runtime.json']=sha(raw);draft['output_bytes']['runtime.json']=len(raw)
        if time.monotonic()>=work_deadline:raise StopCollection('timeout')
        pipe.send(('draft',draft))
    except (Exception,KeyboardInterrupt):
        # No external exception text, traceback, path or model values escape.
        try:pipe.send(('failed',None))
        except (OSError,EOFError):pass
    finally:
        pipe.close()


def _process_table():
    result=subprocess.run(['ps','-axo','pid=,ppid=,pgid='],capture_output=True,
                          text=True,check=True,timeout=.25)
    return {int(pid):(int(ppid),int(pgid)) for pid,ppid,pgid in
            (line.split() for line in result.stdout.splitlines())}


def _group_observation(pid,pgid):
    table=_process_table()
    seen={pid}
    while True:
        found={p for p,(parent,_) in table.items() if parent in seen}
        if found<=seen:break
        seen|=found
    require(all(table[p][1]==pgid for p in seen if p in table),'escaped_job_group')
    return {p for p,(_,group) in table.items() if group==pgid}


def _cleanup_job(process,pgid,deadline,clock):
    """Signal only the admitted, identity-bound group; require terminal observation."""
    def remaining(seconds):return max(0.,min(seconds,deadline-clock()))
    observed=True
    if pgid is not None:
        try:
            if _group_observation(process.pid,pgid):os.killpg(pgid,signal.SIGTERM)
        except ProcessLookupError:pass
        except (OSError,ValueError,subprocess.SubprocessError):
            observed=False
            # An unknown/escaped census is not completion. Still stop the live
            # identity-bound leader/group, rather than abandon our non-daemon job.
            if process.is_alive():
                try:
                    if os.getpgid(process.pid)==pgid:os.killpg(pgid,signal.SIGTERM)
                except OSError:pass
    elif process.is_alive():
        process.terminate()
    process.join(timeout=remaining(.2))
    if pgid is not None:
        try:
            if _group_observation(process.pid,pgid):os.killpg(pgid,signal.SIGKILL)
        except ProcessLookupError:pass
        except (OSError,ValueError,subprocess.SubprocessError):
            observed=False
            if process.is_alive():process.kill()
    elif process.is_alive():process.kill()
    process.join(timeout=remaining(1.))
    if process.is_alive() or not observed:return False
    if pgid is not None:
        while clock()<deadline:
            try:
                if not _group_observation(process.pid,pgid):return True
            except (OSError,ValueError,subprocess.SubprocessError):return False
            time.sleep(min(.02,max(0.,deadline-clock())))
        return False
    return True


def _validate_native_scores(preparation,collection):
    from types import SimpleNamespace
    from .native_compatibility import validate_loaded_identity
    from .validation_inputs import cached_identity
    inputs=decode(preparation.panel.input_json);bindings=decode(preparation.bindings_json)
    scores={s['sample_id']:s for s in collection['scores']}
    held={r['image_id']:r for r in inputs['held_rows']}
    for row in preparation.panel.rows:
        value=scores[row.sample_id]
        if value['scope_status']=='success':
            validate_loaded_identity(dict(kind='scope',scope=bindings['scope'],runtime=bindings['runtime']),
                                     decode(value['scope_identity_json']))
        if row.scope=='S':
            expected=held[row.sample_id]
            # The shared identity helper consumes only this row and these pins.
            # Do not decode the entire 1MiB panel 580 times in the final 5s window.
            identity_inputs={key:inputs[key] for key in
                ('held_stream_sha256s','fold_checkpoint_pins','producer_source_sha256s')}
            identity_inputs['held_rows']=[expected]
            expected_identity=cached_identity(SimpleNamespace(input_json=canonical(identity_inputs)),row)
            require(value['specialist_status']=='success' and value['probabilities']==expected['probabilities']
                and value['predicted_label']==expected['predicted_label']
                and value['specialist_identity_json']==expected_identity,'scientific_cached_S_changed')
        elif value['specialist_status']=='success':
            binding=next(b for b in bindings['folds'] if b['fold']==row.fold)
            validate_loaded_identity(dict(kind='fold',binding=binding),decode(value['specialist_identity_json']))


def _produced_evidence(record,root):
    """Byte/provenance audit only: data cannot attest its own final write/exit."""
    preparation,inputs=load_scientific_inputs(record)
    manifest=reuse_validation(root,expected_inputs=inputs)
    runtime=decode(checked_read(root/'runtime.json',LIMITS['output_bytes']))
    release_sha=sha(canonical(record).encode())
    require(manifest.get('scientific_execution') is True
        and manifest.get('execution_verification')=='native-produced-unadmitted'
        and manifest.get('scientific_release_sha256')==release_sha,'scientific_completed_manifest')
    require(canonical(runtime.get('scientific_release'))==canonical(record)
        and runtime['execution_reservation']['release_sha256']==release_sha
        and runtime['execution_reservation']['status']=='produced','scientific_completed_release')
    terminal=runtime['supervision']
    require(terminal['group_cleanup_confirmed'] is True and type(terminal['job_exitcode']) is int
        and terminal['job_exitcode']==0
        and type(terminal['job_pid']) is int and terminal['job_pid']>0
        and type(terminal['pgid']) is int and terminal['pgid']==terminal['job_pid']
        and type(terminal['wall_seconds']) in (int,float) and math.isfinite(terminal['wall_seconds'])
        and 0<=terminal['wall_seconds']<LIMITS['total_seconds'],
        'scientific_completed_supervision')
    collection=dict(scores=[decode(line) for line in checked_read(root/'scores.jsonl',LIMITS['output_bytes']).splitlines()])
    _validate_native_scores(preparation,collection)
    return manifest


def _terminal_admitted(record,root):
    """Main's external same-host interval encloses CLI start through actual exit.

    Trust originates only in the code-owned literal, not a caller record or data
    flag. This audit never installs an observation or releases execution.
    """
    _,observations=native_records()
    release_sha=sha(canonical(record).encode())
    matches=[o for o in observations if o['release_sha256']==release_sha]
    if not matches:return False
    observation=matches[0]
    runtime=decode(checked_read(root/'runtime.json',LIMITS['output_bytes']))
    reservation=runtime['execution_reservation'];terminal=runtime['supervision']
    started=reservation['started_monotonic']
    require(type(started) in (int,float) and math.isfinite(started) and started>=0
        and type(reservation['parent_pid']) is int and reservation['parent_pid']>0,
        'scientific_observation_reservation')
    require(observation['operator']==record['operator']
        and observation['preparation_root']==record['preparation_root']
        and observation['output_root']==str(root)
        and observation['manifest_sha256']==sha(checked_read(root/'manifest.json',LIMITS['output_bytes']))
        and observation['invocation_parent_pid']==reservation['parent_pid']
        and observation['job_pid']==terminal['job_pid'] and observation['pgid']==terminal['pgid']
        and observation['observed_started_monotonic']<=started
        and observation['observed_finished_monotonic']>=started+terminal['wall_seconds'],
        'scientific_observation_binding')
    return observation['exit_code']==0 and observation['cleanup_confirmed'] is True


def _completed_evidence(record,root):
    manifest=_produced_evidence(record,root)
    require(_terminal_admitted(record,root),'scientific_terminal_observation_required')
    return dict(manifest,byte_provenance_valid=True,data_complete=True,
                bounded_scientific_completion=True,terminal_observation_required=False)


def verify_scientific(request,root):
    """Retained byte/provenance audit after retirement is not execution permission."""
    root=directory(root)
    runtime=decode(checked_read(root/'runtime.json',LIMITS['output_bytes']))
    record=runtime['scientific_release']
    require(record['preparation_root']==str(request) and record['output_root']==str(root),'scientific_audit_roots')
    manifest=_produced_evidence(record,root)
    admitted=_terminal_admitted(record,root)
    return dict(manifest,byte_provenance_valid=True,data_complete=True,
        bounded_scientific_completion=admitted,terminal_observation_required=not admitted,
        execution_permission=False)


@contextmanager
def publication_budget(deadline):
    """Interruptible POSIX main-thread finalization, within the same outer limit.

    Kernel-uninterruptible I/O cannot be certified by Python. Never claim an
    over-deadline write passed; unsupported timer/observation refuses publication.
    """
    require(threading.current_thread() is threading.main_thread() and hasattr(signal,'setitimer'),
            'publication_timer_unavailable')
    remaining=deadline-time.monotonic()
    require(remaining>0,'scientific_publication_deadline')
    previous=signal.getsignal(signal.SIGALRM)
    old_timer=signal.getitimer(signal.ITIMER_REAL)
    require(old_timer==(0.,0.),'publication_timer_in_use')
    def expired(signum,frame):raise TimeoutError('scientific_publication_deadline')
    signal.signal(signal.SIGALRM,expired)
    signal.setitimer(signal.ITIMER_REAL,remaining)
    try:
        yield
    finally:
        signal.setitimer(signal.ITIMER_REAL,0.)
        signal.signal(signal.SIGALRM,previous)


def finalize_scientific_publication(record,draft,terminal,deadline,clock):
    """Parent only, after terminal job/group observation; never repairs partials."""
    root=directory(Path(record['output_root']))
    from .validation_runner import native_release
    require(canonical(native_release(Path(record['preparation_root']),root))==canonical(record),
            'scientific_finalization_release')
    require(clock()<deadline and terminal['group_cleanup_confirmed'] is True
            and terminal['job_exitcode']==0,'scientific_terminal_required')
    require(type(draft) is dict and set(draft)=={'schema_version','artifact_kind','complete','verification',
        'input_sha256','output_hashes','output_bytes','policy_activation'},'scientific_draft_shape')
    require(set(p.name for p in root.iterdir())==set(NAMES[:-1]),'scientific_draft_projection_set')
    preparation,inputs,_=_read_frozen(record);execution=_execution_inputs(inputs,record)
    require(canonical(execution_source_sha256s(record['legacy_root']))==canonical(record['execution_source_sha256s']),
            'scientific_execution_code_changed')
    require(draft['schema_version']==1 and draft['artifact_kind']=='transductive-selective-diagnostic'
        and type(draft['complete']) is bool and draft['policy_activation'] is False
        and draft['verification']==execution['verification']
        and draft['input_sha256']==sha(encoded(execution)),'scientific_draft_identity')
    require(set(draft['output_hashes'])==set(draft['output_bytes'])==set(NAMES[:-1]))
    raw={name:checked_read(root/name,LIMITS['output_bytes'],draft['output_hashes'][name]) for name in NAMES[:-1]}
    require(raw['inputs.json']==encoded(execution) and
        all(type(draft['output_bytes'][n]) is int and len(raw[n])==draft['output_bytes'][n] for n in raw),
        'scientific_draft_hashes')
    runtime=decode(raw['runtime.json'])
    require(canonical(runtime['scientific_release'])==canonical(record)
        and runtime['execution_reservation']['status']=='reserved'
        and runtime['execution_reservation']['parent_pid']==os.getpid(),'scientific_draft_reservation')
    collection=dict(complete=draft['complete'],runtime=runtime,
        arrivals=[decode(line) for line in raw['arrivals.jsonl'].splitlines()],
        scores=[decode(line) for line in raw['scores.jsonl'].splitlines()])
    _validate_collection(_panel(execution),collection);_validate_native_scores(preparation,collection)
    require(raw['arrivals.jsonl']==jsonl(collection['arrivals']) and raw['scores.jsonl']==jsonl(collection['scores'])
            and raw['runtime.json']==encoded(runtime),'scientific_draft_canonical')
    require(clock()<deadline,'scientific_publication_deadline')
    runtime['execution_reservation']['status']='produced' if draft['complete'] else 'partial'
    terminal['wall_seconds']=clock()-runtime['execution_reservation']['started_monotonic']
    terminal['wall_measurement']='through-terminal-checkpoint-before-final-manifest'
    runtime['supervision']=terminal
    checkpoint(root,'runtime.json',encoded(runtime))
    raw['runtime.json']=checked_read(root/'runtime.json',LIMITS['output_bytes'])
    manifest=dict(draft,output_hashes={n:sha(v) for n,v in raw.items()},output_bytes={n:len(v) for n,v in raw.items()},
        scientific_execution=True,execution_verification='native-produced-unadmitted' if draft['complete'] else 'native-issued-partial',
        scientific_release_sha256=sha(canonical(record).encode()))
    require(sum(map(len,raw.values()))+len(encoded(manifest))<=LIMITS['output_bytes'],'output_limit')
    require(clock()<deadline,'scientific_publication_deadline')
    write_blob(root/'manifest.json',encoded(manifest))
    require(clock()<deadline,'scientific_publication_deadline')
    return manifest


def dispatch_scientific(record,*,job_target=scientific_job,clock=time.monotonic,cancelled=lambda:False,
                        monitor=None,started_monotonic=None):
    """One finite invocation. The outer clock includes admission through final fsync."""
    from .validation_runner import native_release, _guard, StopCollection, sample_resources
    started=clock() if started_monotonic is None else started_monotonic
    issued=native_release(Path(record['preparation_root']),Path(record['output_root']))
    require(canonical(issued)==canonical(record),'scientific_dispatch_release')
    root=safe_path(Path(record['output_root']))
    if (root/'manifest.json').exists():return dict(_completed_evidence(record,root),reused=True)
    require(not root.exists(),'scientific_fresh_job_required')
    deadline=started+LIMITS['total_seconds'];work_deadline=deadline-5
    require(type(started) in (int,float) and 0<=clock()-started<LIMITS['total_seconds'],'scientific_start')
    directory(root,create=True)
    reservation=dict(parent_pid=os.getpid(),started_monotonic=started,deadline=deadline,work_deadline=work_deadline,
                     release_sha256=sha(canonical(record).encode()),status='reserved')
    write_blob(root/'runtime.json',encoded(dict(execution_reservation=reservation)))
    context=multiprocessing.get_context('spawn');parent,child=context.Pipe()
    process=context.Process(target=job_target,args=(child,record,started,work_deadline,reservation),daemon=False)
    pgid=None;draft=None;reason=None;started_process=False
    from types import SimpleNamespace
    guard_journal=SimpleNamespace(root=root,runtime={'sampled_peak_rss_bytes':None})
    monitor=monitor or (lambda pid:sample_resources(pid,root))
    try:
        _guard(None,monitor,guard_journal,work_deadline,clock,cancelled)
        process.start();started_process=True;child.close()
        while True:
            _guard(process.pid,monitor,guard_journal,work_deadline,clock,cancelled)
            if pgid is not None:_group_observation(process.pid,pgid)
            if parent.poll(.025):
                kind,value=parent.recv()
                if pgid is None:
                    require(kind=='group' and type(value) is dict and set(value)=={'pid','pgid'}
                        and type(value['pid']) is int and type(value['pgid']) is int
                        and value['pid']==value['pgid']==process.pid
                        and os.getpgid(process.pid)==process.pid,'job_group_identity')
                    pgid=process.pid
                    parent.send(('adopt',reservation))
                elif kind=='draft':
                    draft=value;break
                else:raise StopCollection('job_failed')
            if not process.is_alive():raise StopCollection('job_exit')
        while process.is_alive():
            _guard(process.pid,monitor,guard_journal,work_deadline,clock,cancelled)
            process.join(timeout=min(.025,max(0.,work_deadline-clock())))
    except KeyboardInterrupt:reason='cancelled'
    except StopCollection as error:reason=str(error)
    except (Exception,):reason='job_group_identity' if pgid is None and started_process else 'job_integrity_or_publication_failure'
    finally:
        known=_cleanup_job(process,pgid,deadline,clock) if started_process else True
        parent.close();child.close()
    terminal=dict(job_pid=process.pid,pgid=pgid,job_exitcode=process.exitcode,
        group_cleanup_confirmed=known,wall_seconds=clock()-started,
        sampled_peak_rss_bytes=guard_journal.runtime['sampled_peak_rss_bytes'])
    if reason is None and draft is not None and known and process.exitcode==0:
        try:
            terminal['wall_seconds']=clock()-started
            with publication_budget(deadline):
                manifest=finalize_scientific_publication(record,draft,terminal,deadline,clock)
            require(clock()<deadline,'scientific_publication_deadline')
            process.close()
            return dict(manifest,outer_wall_seconds=clock()-started,invocation_success=manifest['complete'],
                data_complete=manifest['complete'],bounded_scientific_completion=False,
                terminal_observation_required=True)
        except (Exception,):reason='job_integrity_or_publication_failure'
    reason=reason or 'job_cleanup_unknown'
    if 'resource_failure' in guard_journal.runtime:
        terminal['resource_failure']=guard_journal.runtime['resource_failure']
    # Preserve whichever projections exist. No replacement scores or fabricated nine files.
    if not (root/'manifest.json').exists() and known and clock()<deadline:
        try:
            runtime=decode(checked_read(root/'runtime.json',LIMITS['output_bytes']))
            runtime['execution_reservation']['status']='unknown'
            runtime['supervision']=terminal;runtime['stop_reason']=reason;runtime['complete']=False
            checkpoint(root,'runtime.json',encoded(runtime))
        except (Exception,):pass
    if started_process and not process.is_alive():process.close()
    return dict(complete=False,invocation_success=False,bounded_scientific_completion=False,
                terminal_observation_required=True,stop_reason=reason,supervision=terminal)
