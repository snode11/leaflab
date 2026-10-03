"""Fixed development comparison. Never a server prompt override or acceptance receipt."""
import hashlib
import json
import math
from pathlib import Path
import shutil
import os
import subprocess
import sqlite3
import time
from contextlib import contextmanager
from dataclasses import dataclass
import http.client
import multiprocessing
import socket
from unittest.mock import patch

from leaflab.inference.contracts import canonical
from leaflab.storage.files import directory, read_bytes, used_bytes, write_blob, regular
from leaflab.app import launcher
from leaflab.storage import Store
from leaflab.assistant.collections import AssistantCollections
from leaflab.assistant.records import AssistantRecords
from leaflab.app.assistant import execute_assistant_job
from . import understand, observation_first as candidate

COMPARISON_ID='observation_first_20261001'
SPEC='docs/superpowers/specs/2026-10-01-observation-first-description-design.md'
CASES=(dict(case_id='c01',item_id='3d107e7f636bcad6d06ea4e21b2d5957',
    input_sha256='19b4612394db43d9a0862de724f99cabeda49743688447a75ad1ad870f90425b',
    filename='5f14b46a718416d2dfd9e1a641664e154068219c0587d12665354a1bf7ea549f.jpg'),
    dict(case_id='control',item_id='00087487f7c3912d0c43a098c5575444',
    input_sha256='3ed8ea90fa4af2f7b651beb30eefe84b789bac9684c77503b672de759f70bca7',
    filename='0bd69fc2ee04008f0cdad9f6cd87637c686717618388771cdba6e6f4e67aa0f0.jpg'))
CASE_BY_ID={row['case_id']:row for row in CASES}
SLOTS=(('c01','baseline',COMPARISON_ID+'_baseline_c01'),
       ('c01',candidate.POLICY_ID,COMPARISON_ID+'_candidate_c01'),
       ('control',candidate.POLICY_ID,COMPARISON_ID+'_candidate_control'),
       ('control','baseline',COMPARISON_ID+'_baseline_control'))
SOURCE_FILES=('src/leaflab/assistant/understand.py','src/leaflab/assistant/observation_first.py',
    'src/leaflab/assistant/description_comparison.py','src/leaflab/app/assistant.py',
    'src/leaflab/assistant/collections.py','src/leaflab/assistant/records.py',
    'src/leaflab/evidence/collection.py','src/leaflab/app/launcher.py')
PROFILE=dict(model_id=understand.MODEL,model_revision=understand.REVISION,device='mps',precision='float16',
    attention='eager',torch_version='2.11.0',transformers_version='4.57.6',max_pixels=200704,
    max_input_tokens=1536,max_new_tokens=128,do_sample=False,num_beams=1)
PARITY=dict(status='unverified',sha256=None,reason='not_instrumented')
ANCHORS=dict(c01=['close-up green leaf','broad irregular brown/gray altered-looking patch',
    'crack-like/dry-looking surface appearance','visible veins','surrounding green relatively continuous tissue'],
    control=['multiple green leaves','irregular brown/yellow discoloration with varying/scattered marks',
    'curled/folded margins','partly occluded green fruit-like form behind leaves','background foliage'])
MAX_RECORDS=8*1024**2
MIN_FREE=15*1024**3


class ComparisonError(ValueError):
    def __init__(self,code):
        allowed={'identity_changed','unknown_owner','lifecycle_failed','child_exit_unproven',
            'publication_failed','size_limit','low_disk','quota_exceeded','deadline_exceeded',
            'budget_exhausted','existing_run','network_denied','runtime_failure','worker_failure',
            'process_interrupted','invalid_image','unavailable','cancelled'}
        if type(code) is not str or code not in allowed:code='runtime_failure'
        self.code=code
        super().__init__('Description comparison unavailable: '+code+'.')


def _require(ok,code='identity_changed'):
    if not ok:raise ComparisonError(code)


def _source_root():
    return Path(__file__).absolute().parents[3]


def _planned_rows():
    return [dict(position=n,case_id=case,condition=condition,planned_command_id=command,
        attempted=False,command_id=None,job_id=None,status='unattempted',durable_publication=False,
        raw_record=None,raw_sha256=None,emitted_text=None,cold_seconds=None,adapter_seconds=None,
        input_tokens=None,output_tokens=None,completion_reason=None,truncated=None,format_deviations=None,
        dispatch_status=None,native_completion_status=None,child_exitcode=None,error=None,stop_reason=None,child_drained=None,
        prepared_pixel_parity_status='unverified',prepared_pixel_sha256=None,
        prepared_pixel_reason='not_instrumented')
        for n,(case,condition,command) in enumerate(SLOTS,1)]


def freeze_manifest(legacy_root):
    candidate.verify_baseline()
    code=None;value=None
    try:
        sources={name:hashlib.sha256(read_bytes(_source_root()/name,1024**2)).hexdigest()
                 for name in SOURCE_FILES}
        prompts={name:dict(system=system,prompt=prompt,
                    prompt_sha256=hashlib.sha256((system+'\n'+prompt).encode()).hexdigest())
                 for name,system,prompt in (('baseline',understand.SYSTEM,understand.PROMPT),
                    ('candidate',candidate.SYSTEM,candidate.PROMPT))}
        _require(prompts['candidate']['prompt_sha256']=='59d43980d85adfacecb7319af51cc3949e14120c8c0a0ec64c97525007e313d5')
        value=dict(schema_version=1,kind='observation_first_comparison_manifest',comparison_id=COMPARISON_ID,
            policy_id=candidate.POLICY_ID,spec=dict(path=SPEC,
                sha256=hashlib.sha256(read_bytes(Path(legacy_root)/SPEC,256*1024)).hexdigest()),
            baseline=prompts['baseline'],candidate=prompts['candidate'],source_sha256s=sources,
            cases=[dict(c,source='plantseg',split='train') for c in CASES],slots=_planned_rows(),
            anchors=ANCHORS,profile=PROFILE,weights_sha256={k:v[1] for k,v in understand.SHARDS.items()},
            preparation=dict(exif_transpose=True,mode='RGB',thumbnail=[448,448],upscale=False,
                metadata_removed=True,max_encoded_bytes=8*1024**2,max_source_pixels=20_000_000),
            limits=dict(attempts=4,call_seconds=300,model_seconds=1200,orchestration_seconds=120,
                total_seconds=1320,preparation_bytes=256*1024,records_bytes=MAX_RECORDS,
                quota_bytes=2*1024**3,min_free_bytes=MIN_FREE),parity=PARITY)
        value=json.loads(canonical(value))
    except Exception:code='identity_changed'
    if code:raise ComparisonError(code) from None
    return value


def verify_sources(bindings):
    code=None
    try:
        _require(type(bindings) is dict and set(bindings)==set(SOURCE_FILES))
        _require(bindings[SOURCE_FILES[0]]==candidate.BASELINE_SHA256)
        for name,digest in bindings.items():
            _require(type(digest) is str and len(digest)==64 and all(c in '0123456789abcdef' for c in digest))
            read_bytes(_source_root()/name,1024**2,digest)
        candidate.verify_baseline()
    except Exception:code='identity_changed'
    if code:raise ComparisonError(code) from None


def _admit_cases(collections):
    code=None
    try:
        for case in CASES:
            item=collections.get_item(case['item_id'])
            row=collections.evidence._record(case['item_id'])
            _require(item['source']=='plantseg' and item['split']=='train')
            _require(item['image_sha256']==case['input_sha256'])
            _require(Path(row['image_path']).name==case['filename'])
            _require(hashlib.sha256(collections.read_image(case['item_id'])).hexdigest()==case['input_sha256'])
    except Exception:code='identity_changed'
    if code:raise ComparisonError(code) from None


def _check_capacity(root,additional):
    _require(type(additional) is int and additional>=0,'size_limit')
    root=Path(root)
    parent=root
    while not parent.exists():parent=parent.parent
    free=shutil.disk_usage(parent).free
    record_bytes=used_bytes(root) if root.exists() else 0
    _require(free>=MIN_FREE+additional,'low_disk')
    _require(record_bytes+additional<=MAX_RECORDS,'size_limit')
    return dict(free_bytes=free,record_bytes=record_bytes,reserved_bytes=additional,
                min_free_bytes=MIN_FREE,max_records_bytes=MAX_RECORDS)


def _write_record(root,name,value,*,preparation=False):
    _require(type(name) is str and '/' not in name and '\\' not in name and name.endswith('.json'),'publication_failed')
    code=None;raw=None
    try:raw=canonical(value).encode('utf-8')
    except Exception:code='publication_failed'
    if code:raise ComparisonError(code) from None
    _require(not preparation or len(raw)<=256*1024,'size_limit')
    _check_capacity(root,len(raw));code=None
    try:write_blob(Path(root)/name,raw)
    except Exception:code='publication_failed'
    if code:raise ComparisonError(code) from None
    return hashlib.sha256(raw).hexdigest()


def _validate_result(job,slot,manifest):
    code=None
    try:
        case=CASE_BY_ID[slot['case_id']]
        _require(job['status']=='completed' and job['phase']=='finished' and job['error'] is None)
        _require(type(job['done']) is int and job['done']==job['total']==1)
        _require(job['command_id']==slot['planned_command_id'] and job['request']=={'item_id':case['item_id']})
        result=job['result'];canonical(result)
        _require(type(result) is dict and set(result)=={'schema_version','kind','input_sha256','text',
            'identity','completion_reason','elapsed_seconds','limitations'})
        _require(type(result['schema_version']) is int and result['schema_version']==1 and result['kind']=='describe')
        _require(result['input_sha256']==case['input_sha256'] and type(result['text']) is str and bool(result['text'].strip()))
        identity=result['identity']
        for key,value in manifest['profile'].items():
            _require(type(identity[key]) is type(value) and identity[key]==value)
        for key,bound in (('input_tokens',1536),('output_tokens',128)):
            _require(type(identity[key]) is int and 0<identity[key]<=bound)
        _require(identity['weights_sha256']==manifest['weights_sha256'])
        condition='baseline' if slot['condition']=='baseline' else 'candidate'
        _require(identity['prompt_sha256']==manifest[condition]['prompt_sha256'])
        expected=set(PROFILE)|{'input_tokens','output_tokens','weights_sha256','prompt_sha256'}
        if condition=='candidate':
            expected|={'description_policy_id','producer_sha256','base_producer_sha256'}
            _require(identity['description_policy_id']==candidate.POLICY_ID)
            _require(identity['base_producer_sha256']==candidate.BASELINE_SHA256)
            _require(identity['producer_sha256']==manifest['source_sha256s'][SOURCE_FILES[1]])
        _require(set(identity)==expected)
        _require(type(result['elapsed_seconds']) in (int,float) and math.isfinite(result['elapsed_seconds'])
                 and 0<=result['elapsed_seconds']<=300)
        _require(result['completion_reason'] in ('eos','length'))
        _require((result['completion_reason']=='length')==(identity['output_tokens']==128))
    except Exception:code='publication_failed'
    if code:raise ComparisonError(code) from None


def _format_deviations(text,condition):
    if condition=='baseline':return []
    flags=[]
    if not text.startswith('Visible observations:'):flags.append('missing_visible_heading')
    if not text.partition('Visible observations:')[2].strip():flags.append('empty_visible_content')
    if text.count('Uncertain interpretations:')>1:flags.append('repeated_uncertain_heading')
    if 'Uncertain interpretations:' in text and not text.partition('Uncertain interpretations:')[2].strip():
        flags.append('empty_uncertain_content')
    if any(line.lstrip().startswith(('-', '*', '#')) for line in text.splitlines()):flags.append('extra_bullet_or_heading')
    return flags


@dataclass
class OwnedApp:
    """Trusted Main prior launch evidence, never inferred from a current PID file."""
    process: subprocess.Popen | None
    pid: int
    uid: int
    birth: str
    python: Path
    package_root: Path
    prior_receipt_path: Path
    prior_receipt_sha256: str
    requested_port: int=0
    restored_process: subprocess.Popen | None=None


def _serve_argv(owner,workspace,legacy_root):
    return [str(owner.python),'-B','-m','leaflab.app','--serve','--workspace',str(workspace),
            '--legacy-root',str(legacy_root),'--port',str(owner.requested_port)]


def _observe_owner(pid):
    _require(type(pid) is int and pid>0,'unknown_owner')
    code=None;value=None
    try:
        observed=subprocess.run(['/bin/ps','-p',str(pid),'-o','uid=','-o','lstart=','-o','comm='],
            capture_output=True,text=True,timeout=1,check=False,
            env=dict(os.environ,LC_ALL='C',TZ='Asia/Shanghai'))
        if not (observed.returncode==1 and not observed.stdout.strip()):
            parts=observed.stdout.strip().split(None,6)
            _require(observed.returncode==0 and len(parts)==7 and parts[0].isdigit(),'unknown_owner')
            value=dict(uid=int(parts[0]),birth=' '.join(parts[1:6]),executable=parts[6])
    except Exception:code='unknown_owner'
    if code:raise ComparisonError(code) from None
    return value


def _owned_identity(owner,instance,workspace,legacy_root):
    code=None;expected=None
    try:
        _require(type(owner) is OwnedApp and type(owner.pid) is int and owner.pid>0,'unknown_owner')
        _require(type(owner.uid) is int and owner.uid==os.getuid(),'unknown_owner')
        _require(type(owner.birth) is str and len(owner.birth.split())==5,'unknown_owner')
        _require(instance['pid']==owner.pid,'unknown_owner')
        _require(owner.python.is_absolute() and owner.python.is_file() and owner.package_root.is_absolute(),'unknown_owner')
        _require(type(owner.requested_port) is int and 0<=owner.requested_port<=65535,'unknown_owner')
        read_bytes(owner.prior_receipt_path,1024**2,owner.prior_receipt_sha256)
        read_bytes(owner.package_root/'src/leaflab/assistant/understand.py',1024**2,candidate.BASELINE_SHA256)
        # ps may retain the configured venv spelling rather than its resolved
        # interpreter. Admit only those two spellings, then keep the actual raw
        # identity unchanged for the second observation and natural drain.
        spellings={str(owner.python),str(owner.python.resolve(strict=True))}
        expected=_observe_owner(owner.pid)
        _require(type(expected) is dict and type(expected.get('uid')) is int
            and expected['uid']==owner.uid and type(expected.get('birth')) is str
            and expected['birth']==' '.join(owner.birth.split())
            and type(expected.get('executable')) is str
            and expected['executable'] in spellings,'unknown_owner')
        if owner.process is not None:
            _require(isinstance(owner.process,subprocess.Popen) and owner.process.pid==owner.pid
                and owner.process.poll() is None and owner.process.args==_serve_argv(owner,workspace,legacy_root),'unknown_owner')
    except Exception:code='unknown_owner'
    if code:raise ComparisonError(code) from None
    return expected


def _decode_json(raw):
    def unique(pairs):
        result={}
        for key,value in pairs:
            _require(key not in result,'publication_failed');result[key]=value
        return result
    value=json.loads(raw,object_pairs_hook=unique,
        parse_constant=lambda _:(_ for _ in ()).throw(ValueError('finite JSON required')))
    canonical(value)
    return value


def _app_request(instance,path,*,body=None):
    code=None;value=None;connection=None
    try:
        _require(type(instance['port']) is int and 0<instance['port']<=65535,'lifecycle_failed')
        _require(path in ('/api/health','/api/shutdown'),'lifecycle_failed')
        _require((path=='/api/health' and body is None) or
                 (path=='/api/shutdown' and body=={'mode':'finish_current'}),'lifecycle_failed')
        connection=http.client.HTTPConnection('127.0.0.1',instance['port'],timeout=1)
        headers={'Cookie':f"leaflab_session_{instance['port']}={instance['cookie']}"}
        if body is not None:
            headers.update({'Content-Type':'application/json','Origin':f"http://127.0.0.1:{instance['port']}"})
        connection.request('GET' if body is None else 'POST',path,
            body=None if body is None else canonical(body),headers=headers)
        response=connection.getresponse();raw=response.read(1024**2+1)
        _require(response.status==200 and len(raw)<=1024**2,'lifecycle_failed')
        value=_decode_json(raw);_require(type(value) is dict,'lifecycle_failed')
    except Exception:code='lifecycle_failed'
    finally:
        if connection is not None:
            try:connection.close()
            except Exception:pass
        headers=raw=response=connection=None
    if code:raise ComparisonError(code) from None
    return value


def _assert_idle(workspace,instance):
    health=_app_request(instance,'/api/health')
    _require(health.get('controller_error') is None and health.get('model_worker_busy') is False
        and health.get('running_jobs')==[],'lifecycle_failed')
    storage=health.get('storage',{})
    _require(storage.get('reserved_bytes')==0 and storage.get('writable') is True,'lifecycle_failed')
    _require(type(storage.get('free_bytes')) is int and storage['free_bytes']>=MIN_FREE,'low_disk')
    _require(type(storage.get('used_bytes')) is int and storage['used_bytes']<=2*1024**3,'quota_exceeded')
    code=None;connection=None
    try:
        db=Path(workspace)/'leaflab.sqlite3';regular(db)
        for suffix in ('-wal','-shm','-journal'):
            path=Path(str(db)+suffix)
            if path.exists() or path.is_symlink():regular(path)
        connection=sqlite3.connect(db.as_uri()+'?mode=ro',uri=True,timeout=1)
        present={r[0] for r in connection.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        for table in ('jobs','evidence_runs','robust_runs','assistant_jobs'):
            if table not in present:continue
            row=connection.execute(f"SELECT COUNT(*) FROM {table} WHERE status IN ('queued','running') OR reserved_bytes<>0").fetchone()
            _require(row[0]==0,'lifecycle_failed')
    except Exception:code='lifecycle_failed'
    finally:
        if connection is not None:connection.close()
    if code:raise ComparisonError(code) from None


def _defer_control(receipt,control):
    # Retain no exception object, message or traceback from external boundaries.
    receipt.setdefault('pending_control',control.__name__)
    receipt['error']='cancelled'


def _wait_app_exit(owner,expected,receipt,started):
    while True:
        try:
            if owner.process is not None:owner.process.poll()
            current=_observe_owner(owner.pid)
        except Exception:
            receipt.update(intervention_required=True,owner_exit='unproven')
            current=expected
        except (KeyboardInterrupt,SystemExit) as exc:
            _defer_control(receipt,type(exc))
            continue
        if current is None:
            receipt['owner_exit']='proven';return True
        if current!=expected:
            receipt['owner_exit']='replacement_observed';return False
        if time.monotonic()-started>120:
            receipt['overrun']=True;receipt['error']='budget_exhausted'
        # Raced work drains naturally. Never terminate/cancel the existing app.
        try:time.sleep(.1)
        except (KeyboardInterrupt,SystemExit) as exc:_defer_control(receipt,type(exc))


def _restore_app(owner,workspace,legacy_root,receipt):
    code=None
    try:
        env=dict(os.environ,PYTHONPATH=str(owner.package_root/'src'),PYTHONDONTWRITEBYTECODE='1')
        child=subprocess.Popen(_serve_argv(owner,workspace,legacy_root),stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,close_fds=True,start_new_session=True,env=env)
        owner.restored_process=child;deadline=time.monotonic()+15
        while time.monotonic()<deadline:
            try:
                instance=launcher.read_instance(workspace)
                if instance and instance['pid']==child.pid and launcher.is_ready(instance):
                    receipt.update(restoration='ready',restored_pid=child.pid,restored_port=instance['port'])
                    return
                if child.poll() is not None:break
                time.sleep(.1)
            except (KeyboardInterrupt,SystemExit) as exc:_defer_control(receipt,type(exc))
        code='lifecycle_failed'
    except Exception:code='lifecycle_failed'
    # Do not cancel possible newly arrived app work on a readiness deadline.
    receipt.update(restoration='failed',restoration_error=code)


@contextmanager
def _exclusive_app(app_workspace,legacy_root,owned_app,receipt,*,evidence_root=None):
    """Actual workspace locks; prior-owned receipt and fresh live identity required."""
    workspace=directory(app_workspace);started=time.monotonic();quiesced=False
    receipt.update(restoration='not_required',quiesced=False,exclusive=False,overrun=False)
    with launcher.locked(workspace/'.app-launch.lock',blocking=False):
        try:
            instance=launcher.read_instance(workspace)
            if instance is not None:
                expected=_owned_identity(owned_app,instance,workspace,legacy_root)
                _assert_idle(workspace,instance)
                _require(_observe_owner(owned_app.pid)==expected,'unknown_owner')
                _require(launcher.read_instance(workspace)==instance,'unknown_owner')
                shutdown_error=False
                try:_app_request(instance,'/api/shutdown',body={'mode':'finish_current'})
                except Exception:shutdown_error=True
                except (KeyboardInterrupt,SystemExit) as exc:
                    _defer_control(receipt,type(exc));shutdown_error=True
                receipt['shutdown_response']='unknown' if shutdown_error else 'accepted'
                # One possibly accepted request is never repeated. Keep launch
                # exclusion while its exact owned identity naturally drains.
                _require(_wait_app_exit(owned_app,expected,receipt,started),'unknown_owner')
                quiesced=True;receipt['quiesced']=True
                receipt['ownership_receipt_sha256']=owned_app.prior_receipt_sha256
                _require(not receipt.get('pending_control'),'cancelled')
                _require(not shutdown_error and not receipt.get('intervention_required'),'lifecycle_failed')
                _require(not receipt['overrun'],'budget_exhausted')
            elif owned_app is not None:
                _require(_observe_owner(owned_app.pid) is None,'unknown_owner')
            with launcher.locked(workspace/'.app-server.lock',blocking=False):
                after=launcher.read_instance(workspace)
                _require(after==instance,'unknown_owner')
                receipt['exclusive']=True
                try:yield
                except (KeyboardInterrupt,SystemExit) as exc:_defer_control(receipt,type(exc))
        finally:
            if quiesced:_restore_app(owned_app,workspace,legacy_root,receipt)
            receipt['lifecycle_seconds']=max(0.,time.monotonic()-started)
            if evidence_root is not None and Path(evidence_root).is_dir():
                while True:
                    try:
                        _finalize_records(Path(evidence_root),receipt);break
                    except (KeyboardInterrupt,SystemExit) as exc:_defer_control(receipt,type(exc))


@contextmanager
def exclusive_app(app_workspace,legacy_root,owned_app,receipt,*,evidence_root=None):
    """Sanitize external lock/launcher failures after safe owned cleanup."""
    code=None
    try:
        with _exclusive_app(app_workspace,legacy_root,owned_app,receipt,evidence_root=evidence_root):yield
    except ComparisonError as exc:code=exc.code
    except Exception:code='lifecycle_failed'
    if receipt.get('pending_control'):
        control=KeyboardInterrupt if receipt['pending_control']=='KeyboardInterrupt' else SystemExit
        raise control() from None
    if code:
        receipt['error']=code
        raise ComparisonError(code) from None


def _collections(legacy_root,store):
    return AssistantCollections(legacy_root,store)


@contextmanager
def _offline_child():
    """Deny before DNS/connect; parent authenticated loopback is not patched."""
    attempted={'network_denied':False}
    def deny(*args,**kwargs):
        attempted['network_denied']=True
        raise understand.DescriptionError('runtime_failure')
    with patch.object(socket.socket,'connect',deny),patch.object(socket.socket,'connect_ex',deny), \
         patch.object(socket,'create_connection',deny),patch.object(socket,'getaddrinfo',deny), \
         patch.object(socket,'gethostbyname',deny),patch.object(socket,'gethostbyname_ex',deny):
        yield attempted


def _run_slot(store_root,legacy_root,job_id,slot_index,bindings):
    verify_sources(bindings)
    _require(type(slot_index) is int and 0<=slot_index<4)
    store=Store(Path(store_root));collections=_collections(Path(legacy_root),store)
    records=AssistantRecords(store,collections)
    case,condition,command=SLOTS[slot_index];job=records.get_job(job_id)
    if job['command_id']!=command or job['request']!={'item_id':CASE_BY_ID[case]['item_id']}:
        records.fail_job(job_id,'identity_changed');return
    captioner=understand.describe_image if condition=='baseline' else candidate.describe_observation_first
    with _offline_child() as network:
        execute_assistant_job(records,collections,Path(legacy_root),job_id,captioner=captioner)
    if network['network_denied']:
        _write_record(Path(store_root).parent,f'network-{slot_index+1}.json',dict(error='network_denied'))


def _process(**kwargs):
    return multiprocessing.get_context('spawn').Process(**kwargs)


def _drain_owned(child,receipt,*,evidence_root=None):
    def alive():
        try:
            value=child.is_alive()
            if type(value) is not bool:raise ValueError('unknown liveness')
            return value
        except BaseException:
            receipt.update(intervention_required=True,error='child_exit_unproven')
            return True
    def cleanup(name,*args,**kwargs):
        try:getattr(child,name)(*args,**kwargs)
        except BaseException:receipt.setdefault('cleanup_errors',[]).append(name+'_failed')
    if alive():cleanup('terminate');cleanup('join',timeout=2)
    if alive():cleanup('kill');cleanup('join',timeout=2)
    if alive():
        receipt.update(intervention_required=True,error='child_exit_unproven')
        if evidence_root is not None:
            try:
                _write_record(evidence_root,'intervention.json',dict(error='child_exit_unproven',
                    position=receipt.get('position'),no_advance=True))
            except Exception:receipt['intervention_record_error']='publication_failed'
        # Safety cleanup may exceed allowance. Never release the lease or retry.
        while alive():cleanup('join',timeout=.1)
    receipt['child_drained']=True
    try:receipt['child_exitcode']=getattr(child,'exitcode',None)
    except Exception:receipt['child_exitcode']=None
    cleanup('close')


def _execute_slot(records,collections,slot,manifest,*,clock=time.monotonic):
    started=clock();child=None;error=None;control=None;job=None;root=records.store.root.parent
    try:
        verify_sources(manifest['source_sha256s'])
        slot['resource_admission']=_check_capacity(root,2*1024**2)
        existing=next((j for j in records.list_jobs() if j['command_id']==slot['planned_command_id']),None)
        _require(existing is None,'existing_run')
        case=CASE_BY_ID[slot['case_id']]
        _require(hashlib.sha256(collections.read_image(case['item_id'])).hexdigest()==case['input_sha256'])
        job=records.enqueue(slot['planned_command_id'],'describe',{'item_id':case['item_id']})
        slot.update(attempted=True,command_id=job['command_id'],job_id=job['id'],dispatch_status='intent_recorded')
        _write_record(root,f"dispatch-{slot['position']}.json",dict(position=slot['position'],
            planned_command_id=slot['planned_command_id'],command_id=job['command_id'],job_id=job['id'],
            dispatch_status='intent_recorded',native_completion_status='unknown'))
        remaining=300-(clock()-started);_require(remaining>0,'deadline_exceeded')
        child=_process(target=_run_slot,args=(str(records.store.root),str(collections.evidence.legacy_root),
            job['id'],slot['position']-1,manifest['source_sha256s']),daemon=False)
        child.start();slot['dispatch_status']='started'
        child.join(timeout=max(0.,300-(clock()-started)))
        if child.is_alive() or clock()-started>300:error='deadline_exceeded'
    except ComparisonError as exc:error=exc.code
    except Exception:error='runtime_failure'
    except BaseException as exc:
        control=type(exc);error='runtime_failure'
    finally:
        if child is not None:_drain_owned(child,slot,evidence_root=root)
        slot['cold_seconds']=max(0.,clock()-started) if slot['attempted'] else None
    if slot.get('intervention_required'):error='child_exit_unproven'
    if slot.get('cleanup_errors'):error=error or 'worker_failure'
    if child is not None and (type(slot.get('child_exitcode')) is not int or slot['child_exitcode']!=0):
        error=error or 'worker_failure'
    if job is not None:
        job=records.get_job(job['id'])
        if job['status'] in ('queued','running'):
            records.fail_job(job['id'],'deadline_exceeded' if error=='deadline_exceeded' else 'process_interrupted')
            job=records.get_job(job['id'])
        if job['status']!='completed':error=error or job['error'] or 'runtime_failure'
        try:
            if (root/f"network-{slot['position']}.json").exists():raise ComparisonError('network_denied')
            if error:raise ComparisonError(error)
            _validate_result(job,slot,manifest)
            verify_sources(manifest['source_sha256s'])
        except ComparisonError as exc:error=exc.code
        raw_name=f"slot-{slot['position']}.json"
        raw=dict(schema_version=1,kind='observation_first_slot',position=slot['position'],case_id=slot['case_id'],
            condition=slot['condition'],job=job,source_sha256s=manifest['source_sha256s'],parity=PARITY)
        digest=_write_record(root,raw_name,raw)
        _require(hashlib.sha256(read_bytes(root/raw_name,1024**2)).hexdigest()==digest,'publication_failed')
        slot.update(raw_record=raw_name,raw_sha256=digest,native_completion_status=
            'completed' if job['status']=='completed' else 'unknown')
        if not error:
            result=job['result'];identity=result['identity']
            slot.update(status='completed',durable_publication=True,emitted_text=result['text'],
                adapter_seconds=result['elapsed_seconds'],input_tokens=identity['input_tokens'],
                output_tokens=identity['output_tokens'],completion_reason=result['completion_reason'],
                truncated=result['completion_reason']=='length',
                format_deviations=_format_deviations(result['text'],slot['condition']))
    if error:slot.update(status='failed' if slot['attempted'] else 'unattempted',error=error,stop_reason=error)
    if control is not None:raise control()
    return slot


def _file_bindings(root):
    result={}
    for path in sorted(root.rglob('*')):
        if path.is_file() and path.name!='execution.json':
            result[str(path.relative_to(root))]=hashlib.sha256(read_bytes(path,MAX_RECORDS)).hexdigest()
    return result


def _finalize_records(root,receipt):
    # Freeze final bytes once. An interrupt after a durable write reconciles
    # that same content, never recomputes clocks or loses the execution record.
    frozen=receipt.get('_finalization')
    if frozen is None:
        lifecycle={k:v for k,v in receipt.items() if k!='execution'}
        original=receipt.get('execution')
        execution=dict(original) if original is not None else None
        if execution is not None:
            elapsed=max(0.,time.monotonic()-execution.pop('_started'))
            model=sum(r['cold_seconds'] or 0 for r in execution['rows'])
            execution.update(model_seconds=model,orchestration_seconds=max(0.,elapsed-model),total_seconds=elapsed,
                lifecycle_record='lifecycle.json',lifecycle=lifecycle)
            if elapsed>1320 or model>1200 or elapsed-model>120 or receipt.get('overrun'):
                execution.update(status='incomplete',stop_reason='budget_exhausted')
            if receipt['restoration']=='failed':execution.update(status='incomplete',restoration_failed=True)
        frozen=dict(lifecycle=lifecycle,execution=execution)
        receipt['_finalization']=frozen
    execution=frozen['execution']
    _write_record(root,'lifecycle.json',frozen['lifecycle'])
    if execution is not None:
        if 'output_sha256s' not in execution:
            execution['output_sha256s']=_file_bindings(root)
            execution['resource_before_final']=_check_capacity(root,256*1024)
        _write_record(root,'execution.json',execution)
        original=receipt['execution']
        original.clear();original.update(execution)
    receipt.pop('_finalization',None)


def _existing(root,manifest):
    stored=_decode_json(read_bytes(root/'manifest.json',256*1024))
    _require(stored==manifest,'identity_changed')
    if (root/'execution.json').exists():
        execution=_decode_json(read_bytes(root/'execution.json',MAX_RECORDS))
        for name,digest in execution['output_sha256s'].items():
            path=Path(name);_require(not path.is_absolute() and '..' not in path.parts)
            read_bytes(root/path,MAX_RECORDS,digest)
        for row in execution['rows']:
            if row['durable_publication']:
                raw=_decode_json(read_bytes(root/row['raw_record'],1024**2,row['raw_sha256']))
                _validate_result(raw['job'],row,stored)
        execution['stop_reason']='existing_run';execution['reconciled_only']=True
        return execution
    rows=_planned_rows()
    for row in rows:
        path=root/f"dispatch-{row['position']}.json"
        if path.exists():
            intent=_decode_json(read_bytes(path,256*1024))
            _require(intent['planned_command_id']==row['planned_command_id'])
            row.update(attempted=True,command_id=intent['command_id'],job_id=intent['job_id'],
                status='unauthenticated',dispatch_status='unknown',native_completion_status='unknown',stop_reason='existing_run')
    return dict(status='incomplete',stop_reason='existing_run',rows=rows,
                attempted_slots=sum(r['attempted'] for r in rows),reconciled_only=True)


def run_comparison(*,app_workspace,legacy_root,evidence_root,owned_app=None):
    """Trusted Main entry, never an HTTP policy switch. Existing runs never replay."""
    started=time.monotonic();rows=_planned_rows()
    report=dict(status='incomplete',rows=rows,attempted_slots=0,stop_reason=None,_started=started)
    error=None;control=None;lifecycle={}
    try:
        root=Path(evidence_root);legacy_root=Path(legacy_root)
        _require(root.is_absolute() and Path(app_workspace).is_absolute() and legacy_root.is_absolute())
        _require(root!=Path(app_workspace) and Path(app_workspace) not in root.parents)
        _require(root==legacy_root/'outputs/visual_assistant'/COMPARISON_ID)
        manifest=freeze_manifest(legacy_root)
        if root.exists() or root.is_symlink():return _existing(root,manifest)
        report['resource_admission']=_check_capacity(root,2*1024**2)
        preflight=_collections(legacy_root,None);_admit_cases(preflight)
        _require(time.monotonic()-started<120,'budget_exhausted')
    except ComparisonError as exc:error=exc.code
    except Exception:error='identity_changed'
    if error:
        report.update(stop_reason=error,model_seconds=0,orchestration_seconds=max(0.,time.monotonic()-started))
        report['total_seconds']=report['orchestration_seconds']
        for slot in rows:slot['stop_reason']=error
        report.pop('_started',None)
        return report
    try:
        with exclusive_app(app_workspace,legacy_root,owned_app,lifecycle,evidence_root=root):
            directory(root,create=True)
            lifecycle['execution']=report
            try:
                store=Store(root/'store');collections=_collections(legacy_root,store)
                records=AssistantRecords(store,collections)
                _write_record(root,'manifest.json',manifest,preparation=True)
                _write_record(root,'planned.json',dict(rows=rows),preparation=True)
                for slot in rows:
                    cold=sum(r['cold_seconds'] or 0 for r in rows)
                    elapsed=time.monotonic()-started
                    if cold>=1200 or elapsed-cold>=120 or elapsed>=1320:
                        error='budget_exhausted';break
                    _execute_slot(records,collections,slot,manifest,clock=time.monotonic)
                    if slot['status']!='completed':error=slot['stop_reason'] or 'runtime_failure';break
            except ComparisonError as exc:error=exc.code
            except Exception:error='runtime_failure'
            except BaseException as exc:control=type(exc);error='cancelled'
            finally:
                report['attempted_slots']=sum(r['attempted'] for r in rows)
                report['status']='completed' if not error and all(r['status']=='completed' for r in rows) else 'incomplete'
                report['stop_reason']=error
                for slot in rows:
                    if not slot['attempted']:slot['stop_reason']=error
    except ComparisonError as exc:error=exc.code
    except Exception:error='runtime_failure'
    if error:
        report['status']='incomplete'
        if report['stop_reason'] is None:report['stop_reason']=error
        for slot in rows:
            if not slot['attempted']:slot['stop_reason']=error
    report.pop('_started',None)
    report['attempted_slots']=sum(r['attempted'] for r in rows)
    if control is not None:raise control()
    return report


def main(argv=None):
    """Help/source check only. Main's trusted Python interface owns execution."""
    import argparse
    parser=argparse.ArgumentParser(description='Fixed observation-first comparison: no default promotion.')
    parser.add_argument('--check',action='store_true',help='Check small source/prompt identity only; no native calls.')
    args=parser.parse_args(argv)
    if not args.check:parser.print_help();return 0
    code=None
    try:
        candidate.verify_baseline()
        _require(hashlib.sha256((candidate.SYSTEM+'\n'+candidate.PROMPT).encode()).hexdigest()==
                 '59d43980d85adfacecb7319af51cc3949e14120c8c0a0ec64c97525007e313d5')
    except Exception:code='identity_changed'
    print('Identity check failed.' if code else 'Source/prompt identity checked; no native calls or runtime acceptance.')
    return 1 if code else 0


if __name__=='__main__':raise SystemExit(main())
