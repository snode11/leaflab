import hashlib
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from contextlib import contextmanager
import os
import sys
import ast

import pytest

from leaflab.assistant import description_comparison as comparison
from leaflab.assistant import understand, observation_first
from leaflab.assistant.collections import AssistantCollections
from leaflab.assistant.records import AssistantRecords
from leaflab.evidence.collection import EvidenceCollection
from leaflab.storage import Store
from test_evidence_collection import fixture
from test_assistant_understand import runtime


def output_root(root):
    return root/'outputs/visual_assistant/observation_first_20261001'


@pytest.fixture
def generated(tmp_path,monkeypatch):
    path,_,rows=fixture(tmp_path)
    rows[1]['split']='train'
    path.write_text(json.dumps(dict(items=rows,labels=['early_blight','late_blight','leaf_mold'],synthetic=False)))
    digest=hashlib.sha256(path.read_bytes()).hexdigest()
    store=Store(tmp_path/'store',min_free_bytes=0)
    evidence=EvidenceCollection(tmp_path,store,manifest_path=path,manifest_sha256=digest,
                                image_root=tmp_path,prediction_sources=())
    with patch('leaflab.assistant.collections.EvidenceCollection',return_value=evidence):
        collections=AssistantCollections(tmp_path,store)
    items=collections.items('source')
    cases=tuple(dict(case_id=case,item_id=item['id'],input_sha256=item['image_sha256'],
        filename=Path(evidence._record(item['id'])['image_path']).name)
        for case,item in zip(('c01','control'),items))
    monkeypatch.setattr(comparison,'CASES',cases)
    monkeypatch.setattr(comparison,'CASE_BY_ID',{c['case_id']:c for c in cases})
    spec=tmp_path/'docs/superpowers/specs/2026-10-01-observation-first-description-design.md'
    spec.parent.mkdir(parents=True);spec.write_text('Generated fixture, no institutional approval claim.')
    return tmp_path,store,collections,AssistantRecords(store,collections)


def test_planned_rows_never_manufacture_actual_fields():
    rows=comparison._planned_rows()
    assert [(r['case_id'],r['condition']) for r in rows]==[
        ('c01','baseline'),('c01','observation_first_v1'),
        ('control','observation_first_v1'),('control','baseline')]
    for row in rows:
        assert row['attempted'] is False and row['status']=='unattempted'
        for name in ('command_id','job_id','raw_record','emitted_text','cold_seconds','adapter_seconds',
                     'input_tokens','output_tokens','completion_reason','dispatch_status'):
            assert row[name] is None
        assert row['prepared_pixel_parity_status']=='unverified'
        assert row['prepared_pixel_sha256'] is None
        assert row['prepared_pixel_reason']=='not_instrumented'


def test_manifest_exact_strings_bindings_and_unverified_parity(generated):
    root,_,collections,_=generated
    manifest=comparison.freeze_manifest(root)
    assert manifest['candidate']['prompt']==observation_first.PROMPT
    assert manifest['candidate']['prompt_sha256']=='59d43980d85adfacecb7319af51cc3949e14120c8c0a0ec64c97525007e313d5'
    assert len(manifest['slots'])==4 and len(manifest['cases'])==2
    assert manifest['source_sha256s']['src/leaflab/assistant/understand.py']==observation_first.BASELINE_SHA256
    assert manifest['parity']==dict(status='unverified',sha256=None,reason='not_instrumented')
    comparison.verify_sources(manifest['source_sha256s'])
    comparison._admit_cases(collections)
    wrong=dict(manifest['source_sha256s']);wrong['src/leaflab/assistant/understand.py']='0'*64
    with pytest.raises(comparison.ComparisonError):comparison.verify_sources(wrong)


def test_source_bytes_mismatch_refuses(generated,monkeypatch):
    _,_,collections,_=generated
    monkeypatch.setattr(collections,'read_image',lambda _:b'wrong')
    with pytest.raises(comparison.ComparisonError) as error:comparison._admit_cases(collections)
    assert error.value.code=='identity_changed'


def test_bounded_durable_record_no_overwrite(tmp_path,monkeypatch):
    tmp_path.chmod(0o700)
    monkeypatch.setattr(comparison.shutil,'disk_usage',lambda _:SimpleNamespace(free=16*1024**3))
    assert comparison._write_record(tmp_path,'record.json',{'actual':None})==hashlib.sha256(b'{"actual":null}').hexdigest()
    with pytest.raises(comparison.ComparisonError):comparison._write_record(tmp_path,'record.json',{'actual':True})
    with pytest.raises(comparison.ComparisonError):comparison._write_record(tmp_path,'../bad.json',{})
    with pytest.raises(comparison.ComparisonError):comparison._write_record(tmp_path,'big.json',{'text':'x'*(256*1024)},preparation=True)
    monkeypatch.setattr(comparison.shutil,'disk_usage',lambda _:SimpleNamespace(free=1))
    with pytest.raises(comparison.ComparisonError) as error:comparison._write_record(tmp_path,'low.json',{})
    assert error.value.code=='low_disk'


@pytest.mark.parametrize('field,value',[('prompt_sha256','0'*64),('output_tokens',0),('precision','bf16')])
def test_real_publication_identity_mismatch_not_reusable(generated,monkeypatch,field,value):
    root,store,collections,records=generated;modules,_=runtime()
    modules[0].__version__='2.11.0';modules[1].__version__='4.57.6'
    slot=comparison._planned_rows()[1];case=comparison.CASE_BY_ID[slot['case_id']]
    job=records.enqueue(slot['planned_command_id'],'describe',{'item_id':case['item_id']})
    with patch.object(understand,'_verify_snapshot',return_value=root),patch.object(understand,'_runtime_modules',return_value=modules):
        result=observation_first.describe_observation_first(collections.read_image(case['item_id']),legacy_root=root)
    records.start_job(job['id']);records.finish_job(job['id'],result)
    published=records.get_job(job['id'])
    manifest=comparison.freeze_manifest(root)
    comparison._validate_result(published,slot,manifest)
    published['result']['identity'][field]=value
    with pytest.raises(comparison.ComparisonError):comparison._validate_result(published,slot,manifest)


def test_format_is_observed_not_rewritten():
    text=' A leaf.\n'
    assert 'missing_visible_heading' in comparison._format_deviations(text,'observation_first_v1')
    assert text==' A leaf.\n'
    assert comparison._format_deviations('Visible observations: A leaf.','observation_first_v1')==[]


@pytest.fixture
def lifecycle(tmp_path,monkeypatch):
    assert hasattr(comparison,'OwnedApp'), 'owned lifecycle interface is not implemented'
    workspace=tmp_path/'app';Store(workspace,min_free_bytes=0)
    receipt_path=tmp_path/'ownership.txt';receipt_path.write_text('Synthetic prior owned launch.')
    record=dict(port=1234,pid=77,token='a'*40,cookie='b'*40)
    owner=comparison.OwnedApp(None,77,os.getuid(),'Thu Oct 1 21:24:47 2026',
        Path(sys.executable),comparison._source_root(),receipt_path,
        hashlib.sha256(receipt_path.read_bytes()).hexdigest())
    state=dict(live=True,record=record,events=[],locks=[])
    @contextmanager
    def locked(path,**kw):
        state['events'].append(('take',path.name));state['locks'].append(path.name)
        try:yield
        finally:state['locks'].remove(path.name);state['events'].append(('release',path.name))
    monkeypatch.setattr(comparison.launcher,'locked',locked)
    monkeypatch.setattr(comparison.launcher,'read_instance',lambda _:state['record'])
    monkeypatch.setattr(comparison,'_observe_owner',lambda pid:dict(uid=os.getuid(),birth=owner.birth,
        executable=str(owner.python.resolve())) if state['live'] and pid==77 else None)
    monkeypatch.setattr(comparison,'_assert_idle',lambda *a:None)
    def request(instance,path,**kw):
        state['events'].append(path)
        if path=='/api/shutdown':state['live']=False
        return {}
    monkeypatch.setattr(comparison,'_app_request',request)
    class Restored:
        pid=88
        def poll(self):return None
    def spawn(*args,**kw):
        assert state['locks']==['.app-launch.lock']
        assert kw['close_fds'] is True
        state['record']=dict(record,pid=88);state['events'].append('restore')
        return Restored()
    monkeypatch.setattr(comparison.subprocess,'Popen',spawn)
    monkeypatch.setattr(comparison.launcher,'is_ready',lambda _:True)
    return workspace,owner,state


def test_prior_receipt_owned_app_without_manufactured_handle(lifecycle,tmp_path):
    workspace,owner,state=lifecycle;receipt={}
    with comparison.exclusive_app(workspace,tmp_path,owner,receipt):
        assert state['locks']==['.app-launch.lock','.app-server.lock']
    assert state['events'].count('/api/shutdown')==1
    assert receipt['restoration']=='ready' and owner.restored_process.pid==88
    assert not state['locks']
    assert 'a'*40 not in json.dumps(receipt) and 'b'*40 not in json.dumps(receipt)


@pytest.mark.parametrize('phase',['shutdown','drain','ready','final'])
@pytest.mark.parametrize('control',[KeyboardInterrupt,SystemExit])
def test_control_deferred_through_owned_cleanup(lifecycle,tmp_path,monkeypatch,phase,control):
    workspace,owner,state=lifecycle;receipt={};counts=dict(shutdown=0,interrupt=0,final=0)
    evidence=tmp_path/'evidence';evidence.mkdir()
    def interrupt():
        counts['interrupt']+=1
        if counts['interrupt']<=2:raise control('SECRET cancellation')
    def request(*args,**kw):
        counts['shutdown']+=1
        if phase!='drain':state['live']=False
        if phase=='shutdown':interrupt()
        return {}
    def sleep(_):
        assert state['locks']==['.app-launch.lock']
        if phase=='drain':
            interrupt();state['live']=False
    def ready(_):
        assert not state['live'] and state['locks']==['.app-launch.lock']
        if phase=='ready':interrupt()
        return True
    def finalize(root,value):
        assert state['locks']==['.app-launch.lock'] and value['restoration']=='ready'
        if phase=='final':interrupt()
        counts['final']+=1;state['events'].append('finalized')
    monkeypatch.setattr(comparison,'_app_request',request)
    monkeypatch.setattr(comparison.time,'sleep',sleep)
    monkeypatch.setattr(comparison.launcher,'is_ready',ready)
    monkeypatch.setattr(comparison,'_finalize_records',finalize)
    with pytest.raises(control) as error:
        with comparison.exclusive_app(workspace,tmp_path,owner,receipt,evidence_root=evidence):
            if phase in ('shutdown','drain'):pytest.fail('native dispatch after cancellation')
    assert error.value.args==() and error.value.__context__ is None
    assert receipt['owner_exit']=='proven' and receipt['restoration']=='ready'
    assert receipt['pending_control']==control.__name__ and receipt['error']=='cancelled'
    assert counts['shutdown']==1 and counts['final']==1
    assert state['events'].index('finalized')<state['events'].index(('release','.app-launch.lock'))
    assert not state['locks'] and 'SECRET' not in json.dumps(receipt)


def test_final_publication_interrupt_reconciles_exact_bytes(lifecycle,tmp_path,monkeypatch):
    workspace,owner,state=lifecycle;root=tmp_path/'final';root.mkdir(mode=0o700)
    receipt={'execution':dict(_started=comparison.time.monotonic(),rows=[],status='completed')}
    monkeypatch.setattr(comparison.shutil,'disk_usage',lambda _:SimpleNamespace(free=30*1024**3))
    write=comparison._write_record;seen=[]
    def interrupted(root,name,value,**kw):
        assert state['locks']==['.app-launch.lock']
        result=write(root,name,value,**kw);seen.append(name)
        if seen.count(name)==1:raise KeyboardInterrupt('SECRET after publication')
        return result
    monkeypatch.setattr(comparison,'_write_record',interrupted)
    with pytest.raises(KeyboardInterrupt) as error:
        with comparison.exclusive_app(workspace,tmp_path,owner,receipt,evidence_root=root):pass
    assert error.value.args==() and error.value.__context__ is None
    assert (root/'execution.json').is_file() and (root/'lifecycle.json').is_file()
    execution=json.loads((root/'execution.json').read_text())
    assert execution['output_sha256s']['lifecycle.json']==hashlib.sha256((root/'lifecycle.json').read_bytes()).hexdigest()
    assert 'SECRET' not in json.dumps(execution) and state['locks']==[]


@pytest.mark.parametrize('change',['no_owner','birth','uid','executable','receipt'])
def test_unknown_owner_binding_refuses_before_shutdown(lifecycle,tmp_path,change):
    workspace,owner,state=lifecycle
    if change=='no_owner':owner=None
    elif change=='birth':owner.birth='wrong'
    elif change=='uid':owner.uid=-1
    elif change=='executable':owner.python=tmp_path/'missing'
    else:owner.prior_receipt_sha256='0'*64
    # Probe must remain the actual original identity, not mutate with owner.
    with patch.object(comparison,'_observe_owner',return_value=dict(uid=os.getuid(),
        birth='Thu Oct 1 21:24:47 2026',executable=str(Path(sys.executable).resolve()))):
        with pytest.raises(comparison.ComparisonError):
            with comparison.exclusive_app(workspace,tmp_path,owner,{}):pytest.fail('dispatch')
    assert '/api/shutdown' not in state['events'] and 'restore' not in state['events']


@pytest.mark.parametrize('spelling',['configured','resolved'])
def test_owner_executable_two_spellings_preserve_raw(lifecycle,tmp_path,monkeypatch,spelling):
    workspace,owner,state=lifecycle
    target=tmp_path/'python3.11';target.write_bytes(b'synthetic interpreter, never executed')
    configured=tmp_path/'venv-python';configured.symlink_to(target);owner.python=configured
    raw=str(configured if spelling=='configured' else target)
    observed=dict(uid=owner.uid,birth=owner.birth,executable=raw);calls=[]
    def observe(pid):calls.append(pid);return dict(observed)
    monkeypatch.setattr(comparison,'_observe_owner',observe)
    assert comparison._owned_identity(owner,state['record'],workspace,tmp_path)==observed
    assert calls==[owner.pid]
    assert comparison._serve_argv(owner,workspace,tmp_path)[0]==str(configured)


@pytest.mark.parametrize('change',['unrelated','same_target_alias','uid_subclass','birth_subclass','executable_subclass'])
def test_owner_executable_normalization_is_narrow(lifecycle,tmp_path,monkeypatch,change):
    workspace,owner,state=lifecycle
    target=tmp_path/'python3.11';target.write_bytes(b'synthetic interpreter, never executed')
    configured=tmp_path/'venv-python';configured.symlink_to(target);owner.python=configured
    observed=dict(uid=owner.uid,birth=owner.birth,executable=str(target))
    class Text(str):pass
    class Number(int):pass
    if change=='unrelated':observed['executable']=str(tmp_path/'other-python')
    elif change=='same_target_alias':
        alias=tmp_path/'alias-python';alias.symlink_to(target);observed['executable']=str(alias)
    elif change=='uid_subclass':observed['uid']=Number(owner.uid)
    elif change=='birth_subclass':observed['birth']=Text(owner.birth)
    else:observed['executable']=Text(str(target))
    monkeypatch.setattr(comparison,'_observe_owner',lambda _:observed)
    with pytest.raises(comparison.ComparisonError):
        comparison._owned_identity(owner,state['record'],workspace,tmp_path)
    assert '/api/shutdown' not in state['events'] and 'restore' not in state['events']


def test_owner_raw_executable_change_during_drain_refuses(lifecycle,tmp_path,monkeypatch):
    workspace,owner,state=lifecycle;receipt={}
    target=tmp_path/'python3.11';target.write_bytes(b'synthetic interpreter, never executed')
    configured=tmp_path/'venv-python';configured.symlink_to(target);owner.python=configured
    observed=dict(uid=owner.uid,birth=owner.birth,executable=str(configured));calls=[]
    monkeypatch.setattr(comparison,'_observe_owner',lambda _:dict(observed))
    def shutdown(*args,**kwargs):
        calls.append('shutdown');observed['executable']=str(target)
        return {}
    monkeypatch.setattr(comparison,'_app_request',shutdown)
    with pytest.raises(comparison.ComparisonError):
        with comparison.exclusive_app(workspace,tmp_path,owner,receipt):pytest.fail('dispatch')
    assert calls==['shutdown'] and receipt['owner_exit']=='replacement_observed'
    assert receipt['restoration']=='not_required' and 'restore' not in state['events']


def test_busy_app_never_quiesced(lifecycle,tmp_path,monkeypatch):
    workspace,owner,state=lifecycle
    monkeypatch.setattr(comparison,'_assert_idle',lambda *a:(_ for _ in ()).throw(comparison.ComparisonError('lifecycle_failed')))
    with pytest.raises(comparison.ComparisonError):
        with comparison.exclusive_app(workspace,tmp_path,owner,{}):pytest.fail('dispatch')
    assert '/api/shutdown' not in state['events']


def test_no_initial_app_never_restored(lifecycle,tmp_path):
    workspace,_,state=lifecycle;state['record']=None;state['live']=False
    receipt={}
    with comparison.exclusive_app(workspace,tmp_path,None,receipt):pass
    assert 'restore' not in state['events'] and receipt['restoration']=='not_required'


@pytest.fixture
def batch(generated,lifecycle,monkeypatch):
    root,_,collections,_=generated;workspace,_,state=lifecycle
    state['record']=None;state['live']=False
    monkeypatch.setattr(comparison,'_collections',lambda *a:collections,raising=False)
    monkeypatch.setattr(comparison,'Store',lambda p,**kw:Store(p,min_free_bytes=0),raising=False)
    modules,calls=runtime();modules[0].__version__='2.11.0';modules[1].__version__='4.57.6'
    monkeypatch.setattr(understand,'_verify_snapshot',lambda _:root)
    monkeypatch.setattr(understand,'_runtime_modules',lambda:modules)
    made=[]
    class Child:
        def __init__(self,**kw):self.kw=kw;self.alive=False;self.exitcode=None;self.closed=False;made.append(self)
        def start(self):
            assert state['locks']==['.app-launch.lock','.app-server.lock']
            self.kw['target'](*self.kw['args']);self.exitcode=0
        def join(self,timeout=None):pass
        def is_alive(self):return self.alive
        def terminate(self):self.alive=False
        def kill(self):self.alive=False
        def close(self):self.closed=True
    monkeypatch.setattr(comparison,'_process',lambda **kw:Child(**kw),raising=False)
    monkeypatch.setattr(comparison.shutil,'disk_usage',lambda _:SimpleNamespace(free=30*1024**3))
    return root,workspace,modules,calls,made,state


def test_four_slots_real_publication_no_replay(batch):
    root,workspace,_,calls,made,_=batch;output=output_root(root)
    report=comparison.run_comparison(app_workspace=workspace,legacy_root=root,evidence_root=output)
    assert report['status']=='completed',report
    assert report['attempted_slots']==4 and len(made)==4 and all(c.closed for c in made)
    assert len([c for c in calls if isinstance(c,tuple) and c[0]=='generate'])==4
    manifest=json.loads((output/'manifest.json').read_text())
    for n,row in enumerate(report['rows'],1):
        raw=json.loads((output/row['raw_record']).read_text())
        assert raw['job']['status']=='completed' and row['durable_publication']
        assert raw['job']['result']['text']==' A green leaf.\n'
        assert raw['job']['command_id']==row['command_id']==row['planned_command_id']
        assert hashlib.sha256((output/row['raw_record']).read_bytes()).hexdigest()==row['raw_sha256']
        comparison._validate_result(raw['job'],row,manifest)
        assert row['child_drained'] and row['prepared_pixel_sha256'] is None
    before={p.relative_to(output):p.read_bytes() for p in output.rglob('*') if p.is_file()}
    second=comparison.run_comparison(app_workspace=workspace,legacy_root=root,evidence_root=output)
    assert second['stop_reason']=='existing_run' and len(made)==4
    assert before=={p.relative_to(output):p.read_bytes() for p in output.rglob('*') if p.is_file()}


def test_bad_publication_stops_remaining_slots(batch,monkeypatch):
    root,workspace,modules,_,made,_=batch
    class BadVersion(str):pass
    modules[0].__version__=BadVersion('wrong')
    result=comparison.run_comparison(app_workspace=workspace,legacy_root=root,evidence_root=output_root(root))
    assert result['status']=='incomplete' and result['attempted_slots']==1 and len(made)==1
    for row in result['rows'][1:]:
        assert not row['attempted'] and row['command_id'] is None and row['cold_seconds'] is None
    assert result['rows'][0]['durable_publication'] is False


def test_failed_generation_stops_with_no_fabricated_text(batch):
    root,workspace,modules,_,made,_=batch
    modules[1].Qwen3VLForConditionalGeneration.generate=lambda *a,**k:(_ for _ in ()).throw(RuntimeError('SECRET'))
    result=comparison.run_comparison(app_workspace=workspace,legacy_root=root,evidence_root=output_root(root))
    assert result['attempted_slots']==1 and result['rows'][0]['emitted_text'] is None
    assert result['rows'][0]['error']=='runtime_failure'
    assert 'SECRET' not in json.dumps(result)


def test_owned_drain_retains_lease_until_exit():
    events=[]
    class Child:
        checks=0
        def is_alive(self):self.checks+=1;return self.checks<5
        def terminate(self):events.append('terminate')
        def kill(self):events.append('kill')
        def join(self,timeout=None):events.append(('join',timeout))
        def close(self):events.append('close')
    receipt={};comparison._drain_owned(Child(),receipt)
    assert receipt['intervention_required'] and receipt['child_drained']
    assert events[-1]=='close'


def test_accepted_shutdown_lost_response_drains_and_restores(lifecycle,tmp_path,monkeypatch):
    workspace,owner,state=lifecycle;receipt={}
    def lost(instance,path,**kw):
        assert state['locks']==['.app-launch.lock']
        state['live']=False
        raise comparison.ComparisonError('lifecycle_failed')
    monkeypatch.setattr(comparison,'_app_request',lost)
    with pytest.raises(comparison.ComparisonError):
        with comparison.exclusive_app(workspace,tmp_path,owner,receipt):pytest.fail('native dispatch')
    assert receipt['quiesced'] is True and receipt['restoration']=='ready'
    assert receipt['shutdown_response']=='unknown' and state['events'].count('restore')==1


def test_lifecycle_lock_contention_is_closed(lifecycle,tmp_path,monkeypatch):
    workspace,owner,state=lifecycle
    @contextmanager
    def busy(*a,**kw):
        raise BlockingIOError('SECRET lock')
        yield
    monkeypatch.setattr(comparison.launcher,'locked',busy)
    with pytest.raises(comparison.ComparisonError) as error:
        with comparison.exclusive_app(workspace,tmp_path,owner,{}):pytest.fail('dispatch')
    assert 'SECRET' not in str(error.value) and '/api/shutdown' not in state['events']


def test_failed_restoration_does_not_claim_ready_or_kill(lifecycle,tmp_path,monkeypatch):
    workspace,owner,state=lifecycle;receipt={}
    monkeypatch.setattr(comparison.subprocess,'Popen',lambda *a,**kw:(_ for _ in ()).throw(OSError('SECRET')))
    with comparison.exclusive_app(workspace,tmp_path,owner,receipt):pass
    assert receipt['restoration']=='failed' and receipt['restoration_error']=='lifecycle_failed'
    assert 'SECRET' not in json.dumps(receipt)


def test_nonzero_child_exit_stops_despite_completed_store(batch,monkeypatch):
    root,workspace,_,_,made,_=batch
    factory=comparison._process
    def abnormal(**kw):
        child=factory(**kw);start=child.start
        def start_and_fail():start();child.exitcode=9
        child.start=start_and_fail
        return child
    monkeypatch.setattr(comparison,'_process',abnormal)
    result=comparison.run_comparison(app_workspace=workspace,legacy_root=root,evidence_root=output_root(root))
    assert result['attempted_slots']==1 and len(made)==1
    assert result['rows'][0]['child_exitcode']==9
    assert result['rows'][0]['durable_publication'] is False
    raw=json.loads((output_root(root)/result['rows'][0]['raw_record']).read_text())
    assert raw['job']['status']=='completed'  # retain genuine DB truth separately
    assert result['rows'][0]['error']=='worker_failure'


def test_intervention_record_failure_never_abandons_owned_drain(tmp_path,monkeypatch):
    events=[]
    class Child:
        checks=0;exitcode=-9
        def is_alive(self):self.checks+=1;return self.checks<5
        def terminate(self):pass
        def kill(self):pass
        def join(self,timeout=None):pass
        def close(self):events.append('closed')
    monkeypatch.setattr(comparison,'_write_record',lambda *a,**kw:(_ for _ in ()).throw(comparison.ComparisonError('publication_failed')))
    receipt={};comparison._drain_owned(Child(),receipt,evidence_root=tmp_path)
    assert events==['closed'] and receipt['child_drained']
    assert receipt['intervention_record_error']=='publication_failed'


def test_preflight_refusal_returns_four_null_rows(batch,monkeypatch):
    root,workspace,_,_,made,_=batch
    monkeypatch.setattr(comparison,'_admit_cases',lambda _:(_ for _ in ()).throw(comparison.ComparisonError('identity_changed')))
    result=comparison.run_comparison(app_workspace=workspace,legacy_root=root,evidence_root=output_root(root))
    assert result['stop_reason']=='identity_changed' and result['attempted_slots']==0 and not made
    assert len(result['rows'])==4 and all(r['command_id'] is None for r in result['rows'])
    assert not output_root(root).exists()


def test_cold_deadline_not_hidden_by_completed_database(batch,monkeypatch):
    root,workspace,_,_,made,_=batch;clock=[0.]
    monkeypatch.setattr(comparison.time,'monotonic',lambda:clock[0])
    factory=comparison._process
    def slow(**kw):
        child=factory(**kw)
        child.join=lambda timeout=None:clock.__setitem__(0,301.)
        return child
    monkeypatch.setattr(comparison,'_process',slow)
    result=comparison.run_comparison(app_workspace=workspace,legacy_root=root,evidence_root=output_root(root))
    assert result['attempted_slots']==1 and len(made)==1
    assert result['rows'][0]['error']=='deadline_exceeded'
    assert result['rows'][0]['cold_seconds']==301 and result['rows'][0]['child_drained']


def test_check_help_is_no_call_and_imports_lazy(monkeypatch,capsys):
    monkeypatch.setattr(comparison,'run_comparison',lambda **kw:pytest.fail('native dispatch'))
    monkeypatch.setattr(comparison.launcher,'locked',lambda *a,**kw:pytest.fail('app lock'))
    with pytest.raises(SystemExit) as error:comparison.main(['--help'])
    assert error.value.code==0 and '--check' in capsys.readouterr().out
    assert comparison.main(['--check'])==0
    for module in (comparison,observation_first):
        tree=ast.parse(Path(module.__file__).read_text())
        for node in tree.body:
            roots={alias.name.split('.')[0] for alias in node.names} if isinstance(node,ast.Import) else \
                {(node.module or '').split('.')[0]} if isinstance(node,ast.ImportFrom) else set()
            assert not roots&{'torch','transformers','qwen_vl_utils'}


def test_drain_cleanup_failure_still_proves_exit():
    events=[]
    class Child:
        alive=True;exitcode=-9
        def is_alive(self):return self.alive
        def terminate(self):raise OSError('SECRET')
        def kill(self):self.alive=False
        def join(self,timeout=None):pass
        def close(self):events.append('close')
    receipt={};comparison._drain_owned(Child(),receipt)
    assert receipt['child_drained'] and events==['close']
    assert 'SECRET' not in json.dumps(receipt)


def test_other_root_cannot_reset_fixed_allowance(batch):
    root,workspace,_,_,made,_=batch
    result=comparison.run_comparison(app_workspace=workspace,legacy_root=root,evidence_root=root/'another')
    assert result['stop_reason']=='identity_changed' and not made and not (root/'another').exists()


def test_resource_observations_and_cycle_free_return(batch):
    root,workspace,_,_,_,_=batch
    result=comparison.run_comparison(app_workspace=workspace,legacy_root=root,evidence_root=output_root(root))
    assert result['resource_admission']['free_bytes']==30*1024**3
    assert result['rows'][0]['resource_admission']['reserved_bytes']==2*1024**2
    assert result['resource_before_final']['record_bytes']<8*1024**2
    assert json.loads(comparison.canonical(result))['attempted_slots']==4
