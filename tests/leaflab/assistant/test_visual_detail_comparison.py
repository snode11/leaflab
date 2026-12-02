"""Synthetic authorities, genuine Store jobs; never the real app or assets."""
import ast
import copy
import hashlib
import json
import os
from pathlib import Path
import sys
from types import SimpleNamespace
from contextlib import contextmanager

import pytest

from leaflab.assistant import visual_detail_comparison as comparison
from leaflab.assistant import understand, visual_detail
from leaflab.assistant.collections import AssistantCollections
from leaflab.evidence.collection import EvidenceCollection
from leaflab.storage import Store
from test_evidence_collection import fixture
from test_assistant_understand import runtime


@pytest.fixture
def generated(tmp_path, monkeypatch):
    path, _, rows = fixture(tmp_path)
    rows[1]['split']='train'
    path.write_text(json.dumps(dict(items=rows,labels=['early_blight','late_blight','leaf_mold'],synthetic=False)))
    digest=hashlib.sha256(path.read_bytes()).hexdigest()
    def collections(root,store):
        value=object.__new__(AssistantCollections)
        value.store=store
        value.evidence=EvidenceCollection(root,store,manifest_path=path,manifest_sha256=digest,
            image_root=root,prediction_sources=())
        value.evidence.availability['models']={'compact':'missing','dino':'missing'}
        return value
    initial=collections(tmp_path,None)
    cases=tuple(dict(case_id=case,item_id=item['id'],input_sha256=item['image_sha256'],
        filename=Path(initial.evidence._record(item['id'])['image_path']).name,source='plantseg',split='train')
        for case,item in zip(('c01','control'),initial.items('source')))
    monkeypatch.setattr(comparison,'CASES',cases)
    monkeypatch.setattr(comparison,'_collections',collections)
    monkeypatch.setattr(comparison,'ADMISSION_SHA',digest)
    monkeypatch.setattr(comparison,'TRAINING_COUNT',2)
    spec=tmp_path/comparison.SPEC
    spec.parent.mkdir(parents=True);spec.write_text('Synthetic spec fixture; no approval claim.')
    monkeypatch.setattr(comparison.shutil,'disk_usage',lambda _:SimpleNamespace(free=30*1024**3))
    return tmp_path,collections


def output(root):
    return root/'outputs/visual_assistant'/comparison.RUN_ID


def test_planned_closed_manifest_sources(generated):
    root,_=generated
    rows=comparison.planned_rows()
    assert [r['condition_id'] for r in rows]==['baseline',visual_detail.POLICY_ID,visual_detail.POLICY_ID,'baseline']
    assert all(not r['attempted'] and r['job_id'] is None and r['cold_seconds'] is None for r in rows)
    manifest=comparison.freeze_manifest(root)
    assert len(manifest)==20 and len(manifest['source_sha256s'])==55
    assert len(manifest['test_sha256s'])==13
    assert len(manifest['native_profiles']['baseline'])==14
    assert len(manifest['native_profiles'][visual_detail.POLICY_ID])==17
    assert manifest['candidate']['prompt']==visual_detail.PROMPT
    assert all(len(v)==6 for v in manifest['source_admission']['prediction_dependencies'].values())
    comparison.verify_sources(manifest['source_sha256s'])
    wrong=dict(manifest['source_sha256s']);wrong['src/leaflab/assistant/understand.py']='0'*64
    with pytest.raises(comparison.ComparisonError):comparison.verify_sources(wrong)


@pytest.mark.parametrize('name', ['manifest.json','planned.json','dispatch-1.json','slot-1.json',
    'sidecar-2.json','network-1.json','failure-2.json','intervention.json','lifecycle.json','execution.json'])
def test_record_limit_no_clipping_or_overwrite(tmp_path,monkeypatch,name):
    tmp_path.chmod(0o700)
    monkeypatch.setattr(comparison.shutil,'disk_usage',lambda _:SimpleNamespace(free=30*1024**3))
    value={'text':'x'*(65536-len(b'{"text":""}'))}
    digest=comparison.write_record(tmp_path,name,value)
    assert (tmp_path/name).stat().st_size==65536
    assert comparison.write_record(tmp_path,name,value)==digest
    with pytest.raises(comparison.ComparisonError):comparison.write_record(tmp_path,name,{'changed':True})
    (tmp_path/name).unlink()
    value['text']+='x'
    with pytest.raises(comparison.ComparisonError) as error:comparison.write_record(tmp_path,name,value)
    assert error.value.code=='record_limit' and not (tmp_path/name).exists()


def test_capacity_names_and_unsafe_paths(tmp_path,monkeypatch):
    tmp_path.chmod(0o700)
    monkeypatch.setattr(comparison.shutil,'disk_usage',lambda _:SimpleNamespace(free=1))
    with pytest.raises(comparison.ComparisonError) as e:comparison.write_record(tmp_path,'manifest.json',{})
    assert e.value.code=='low_disk'
    for name in ('../manifest.json','unknown.json','sidecar-1.json'):
        with pytest.raises(comparison.ComparisonError):comparison.write_record(tmp_path,name,{})


@pytest.fixture
def lifecycle(tmp_path,monkeypatch):
    workspace=tmp_path/'app';Store(workspace,min_free_bytes=0)
    receipt=tmp_path/'owned.txt';receipt.write_text('Synthetic prior owner')
    owner=comparison.prior.OwnedApp(None,77,os.getuid(),'Thu Oct 1 21:24:47 2026',
        Path(sys.executable),comparison._source_root(),receipt,hashlib.sha256(receipt.read_bytes()).hexdigest())
    record=dict(pid=77,port=1234,cookie='b'*40,token='a'*40)
    state=dict(live=True,record=record,locks=[],events=[])
    @contextmanager
    def locked(path,**kw):
        state['locks'].append(path.name)
        try:yield
        finally:state['events'].append(('release',path.name));state['locks'].remove(path.name)
    monkeypatch.setattr(comparison.launcher,'locked',locked)
    monkeypatch.setattr(comparison.launcher,'read_instance',lambda _:state['record'])
    monkeypatch.setattr(comparison.prior,'_observe_owner',lambda pid:dict(uid=owner.uid,birth=owner.birth,
        executable=str(owner.python.resolve())) if state['live'] else None)
    monkeypatch.setattr(comparison.prior,'_assert_idle',lambda *a:None)
    def request(*a,**kw):
        state['events'].append('shutdown');state['live']=False
        return {}
    monkeypatch.setattr(comparison.prior,'_app_request',request)
    def restore(*a):
        assert state['locks']==['.app-launch.lock']
        state['events'].append('restore');a[-1].update(restoration='ready',restored_pid=88,restored_port=1235)
    monkeypatch.setattr(comparison.prior,'_restore_app',restore)
    return workspace,owner,state


def test_lifecycle_owned_and_unknown(lifecycle,tmp_path):
    workspace,owner,state=lifecycle;receipt={}
    with comparison.exclusive_comparison(workspace,tmp_path,owner,receipt,evidence_root=tmp_path/'absent'):
        assert state['locks']==['.app-launch.lock','.app-server.lock']
    assert state['events'].count('shutdown')==1 and state['events'].count('restore')==1
    assert receipt['restoration']=='ready' and not state['locks']
    assert 'b'*40 not in json.dumps(receipt)


@pytest.mark.parametrize('phase',['shutdown','drain','final'])
@pytest.mark.parametrize('control',[KeyboardInterrupt,SystemExit])
def test_control_cleanup_before_raise(lifecycle,tmp_path,monkeypatch,phase,control):
    workspace,owner,state=lifecycle;receipt={};count=[0]
    root=tmp_path/'evidence';root.mkdir(mode=0o700)
    def interrupt():
        count[0]+=1
        if count[0]<=2:raise control('SECRET')
    if phase=='shutdown':
        def request(*a,**kw):state['live']=False;interrupt()
        monkeypatch.setattr(comparison.prior,'_app_request',request)
    if phase=='drain':
        monkeypatch.setattr(comparison.prior,'_app_request',lambda *a,**kw:{})
        def sleep(_):interrupt();state['live']=False
        monkeypatch.setattr(comparison.prior.time,'sleep',sleep)
    if phase=='final':
        def final(*a):
            assert state['locks']==['.app-launch.lock']
            interrupt()
        monkeypatch.setattr(comparison,'_finalize',final)
    with pytest.raises(control) as error:
        with comparison.exclusive_comparison(workspace,tmp_path,owner,receipt,evidence_root=root):
            if phase!='final':pytest.fail('dispatch while cancelling')
    assert error.value.args==() and error.value.__context__ is None
    assert receipt['restoration']=='ready' and not state['locks']
    assert 'SECRET' not in json.dumps(receipt)


@pytest.fixture
def batch(generated,lifecycle,monkeypatch):
    root,collections=generated;workspace,_,state=lifecycle
    state.update(record=None,live=False)
    monkeypatch.setattr(comparison,'_store',lambda p:Store(p,min_free_bytes=0))
    modules,calls=runtime();modules[0].__version__='2.11.0';modules[1].__version__='4.57.6'
    monkeypatch.setattr(understand,'_verify_snapshot',lambda _:root)
    monkeypatch.setattr(understand,'_runtime_modules',lambda:modules)
    raw=' {"objects":"Cup.","appearance":"Red.","layout":"Left.","background":"Not stated."} '
    monkeypatch.setattr(modules[1].AutoProcessor,'batch_decode',lambda self,*a,**kw:[raw])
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
    monkeypatch.setattr(comparison,'_process',lambda **kw:Child(**kw))
    return root,workspace,modules,calls,made,state


def test_four_real_jobs_and_readonly_reconciliation(batch):
    root,workspace,_,calls,made,_=batch
    report=comparison.run_comparison(app_workspace=workspace,legacy_root=root,evidence_root=output(root))
    assert report['status']=='completed',report
    assert report['attempted_slots']==4 and len(made)==4 and all(c.closed for c in made)
    assert len([c for c in calls if isinstance(c,tuple) and c[0]=='generate'])==4
    assert set(report)=={'schema_version','kind','run_id','status','stop_reason','rows',
        'attempted_slots','model_seconds','orchestration_seconds','total_seconds','resource_admission',
        'resource_before_final','lifecycle_record','lifecycle','output_sha256s'}
    assert len(report['rows'][0])==33
    for row in report['rows']:
        raw=json.loads((output(root)/row['result_record']).read_text())
        assert raw['job']['command_id']==row['planned_command_id']
        assert raw['job']['status']=='completed' and row['durable_publication']
        assert row['sidecar_publication']==(row['slot'] in (2,3))
    assert not (output(root)/'sidecar-1.json').exists()
    before={str(p.relative_to(output(root))):p.read_bytes() for p in output(root).rglob('*') if p.is_file()}
    second=comparison.run_comparison(app_workspace=workspace,legacy_root=root,evidence_root=output(root))
    assert second==report and len(made)==4
    assert before=={str(p.relative_to(output(root))):p.read_bytes() for p in output(root).rglob('*') if p.is_file()}


@pytest.mark.parametrize('mode',['raw_limit','nonzero','network','source','timeout'])
def test_failure_retained_no_remaining_calls(batch,monkeypatch,mode):
    root,workspace,modules,calls,made,_=batch
    if mode=='raw_limit':
        # First baseline succeeds; candidate exceeds the byte retention boundary.
        def decode(self,*a,**kw):return ['x'*32769 if len(made)==2 else 'A cup.']
        monkeypatch.setattr(modules[1].AutoProcessor,'batch_decode',decode)
    elif mode=='network':
        import socket
        monkeypatch.setattr(modules[1].AutoProcessor,'batch_decode',lambda *a,**kw:socket.getaddrinfo('forbidden',443))
    factory=comparison._process
    def altered(**kw):
        child=factory(**kw);start=child.start
        def run():
            start()
            if mode=='nonzero':child.exitcode=9
            if mode=='timeout':child.alive=True
        child.start=run
        return child
    if mode in ('nonzero','timeout'):monkeypatch.setattr(comparison,'_process',altered)
    if mode=='source':
        monkeypatch.setattr(comparison,'_admit_cases',lambda _:(_ for _ in ()).throw(comparison.ComparisonError('identity_changed')))
    report=comparison.run_comparison(app_workspace=workspace,legacy_root=root,evidence_root=output(root))
    assert report['status']=='incomplete'
    assert len(made)==(2 if mode=='raw_limit' else 0 if mode=='source' else 1)
    if mode=='raw_limit':
        assert report['rows'][1]['error_code']=='raw_retention_failed'
        assert json.loads((output(root)/'failure-2.json').read_text())=={'slot':2,'error_code':'raw_retention_failed'}
        raw=json.loads((output(root)/'slot-2.json').read_text())
        assert raw['job']['status']=='failed' and raw['job']['result'] is None
        assert not (output(root)/'sidecar-2.json').exists()


def test_invalid_contract_is_not_native_failure(batch,monkeypatch):
    root,workspace,modules,_,made,_=batch
    monkeypatch.setattr(modules[1].AutoProcessor,'batch_decode',lambda *a,**kw:['not JSON'])
    report=comparison.run_comparison(app_workspace=workspace,legacy_root=root,evidence_root=output(root))
    assert report['status']=='completed' and len(made)==4
    assert report['rows'][1]['contract_status']=='malformed_json'


def test_safe_help_check_and_imports(monkeypatch,capsys):
    monkeypatch.setattr(comparison,'run_comparison',lambda **kw:pytest.fail('native'))
    monkeypatch.setattr(comparison.launcher,'locked',lambda *a,**kw:pytest.fail('lock'))
    assert comparison.main(['--check'])==0
    with pytest.raises(SystemExit) as error:comparison.main(['--help'])
    assert error.value.code==0
    for module in (comparison,visual_detail):
        for node in ast.parse(Path(module.__file__).read_text()).body:
            roots=({a.name.split('.')[0] for a in node.names} if isinstance(node,ast.Import) else
                   {(node.module or '').split('.')[0]} if isinstance(node,ast.ImportFrom) else set())
            assert not roots&{'torch','transformers','qwen_vl_utils','httpx','requests'}


@pytest.mark.parametrize('mode',['no_owner','busy','second_identity','replacement','lock'])
def test_unsafe_lifecycle_no_dispatch_no_unknown_action(lifecycle,tmp_path,monkeypatch,mode):
    workspace,owner,state=lifecycle
    if mode=='no_owner':owner=None
    if mode=='busy':
        monkeypatch.setattr(comparison.prior,'_assert_idle',lambda *a:(_ for _ in ()).throw(comparison.ComparisonError('lifecycle_failed')))
    if mode=='second_identity':
        original=comparison.prior._observe_owner;count=[0]
        def observe(pid):
            count[0]+=1
            value=original(pid)
            if count[0]>1:value['birth']='replacement'
            return value
        monkeypatch.setattr(comparison.prior,'_observe_owner',observe)
    if mode=='replacement':
        def shutdown(*a,**kw):
            state['events'].append('shutdown')
            monkeypatch.setattr(comparison.prior,'_observe_owner',lambda pid:{'uid':owner.uid,'birth':'other','executable':str(owner.python)})
        monkeypatch.setattr(comparison.prior,'_app_request',shutdown)
    if mode=='lock':
        @contextmanager
        def busy(*a,**kw):
            raise BlockingIOError('SECRET')
            yield
        monkeypatch.setattr(comparison.launcher,'locked',busy)
    receipt={}
    with pytest.raises(comparison.ComparisonError) as error:
        with comparison.exclusive_comparison(workspace,tmp_path,owner,receipt,evidence_root=tmp_path/'absent'):
            pytest.fail('unsafe dispatch')
    assert 'SECRET' not in str(error.value) and 'restore' not in state['events']
    assert not state['locks']
    if mode!='replacement':assert 'shutdown' not in state['events']


def test_lost_shutdown_response_drain_once_then_restore(lifecycle,tmp_path,monkeypatch):
    workspace,owner,state=lifecycle
    def lost(*a,**kw):
        state['live']=False;state['events'].append('shutdown')
        raise OSError('SECRET')
    monkeypatch.setattr(comparison.prior,'_app_request',lost)
    receipt={}
    with pytest.raises(comparison.ComparisonError):
        with comparison.exclusive_comparison(workspace,tmp_path,owner,receipt,evidence_root=tmp_path/'absent'):
            pytest.fail('unknown response dispatch')
    assert receipt['owner_exit']=='proven' and receipt['restoration']=='ready'
    assert state['events'].count('shutdown')==state['events'].count('restore')==1


def test_no_app_no_restore(lifecycle,tmp_path):
    workspace,_,state=lifecycle;state.update(record=None,live=False)
    receipt={}
    with comparison.exclusive_comparison(workspace,tmp_path,None,receipt,evidence_root=tmp_path/'absent'):pass
    assert receipt['restoration']=='not_required' and 'restore' not in state['events']


@pytest.mark.parametrize('change',['extra','raw','sidecar','missing'])
def test_existing_run_refuses_tamper_without_runtime(batch,monkeypatch,change):
    root,workspace,_,_,made,_=batch
    comparison.run_comparison(app_workspace=workspace,legacy_root=root,evidence_root=output(root))
    if change=='extra':(output(root)/'unknown.json').write_bytes(b'{}')
    if change=='raw':(output(root)/'slot-1.json').write_bytes(b'{}')
    if change=='sidecar':(output(root)/'sidecar-2.json').write_bytes(b'{}')
    if change=='missing':(output(root)/'sidecar-3.json').unlink()
    before={str(p.relative_to(output(root))):p.read_bytes() for p in output(root).rglob('*') if p.is_file()}
    monkeypatch.setattr(comparison,'_store',lambda *a:pytest.fail('Store reopen'))
    result=comparison.run_comparison(app_workspace=workspace,legacy_root=root,evidence_root=output(root))
    assert result['status']=='incomplete' and len(made)==4
    assert before=={str(p.relative_to(output(root))):p.read_bytes() for p in output(root).rglob('*') if p.is_file()}


def test_partial_intent_consumed_no_replay(generated,monkeypatch):
    root,_=generated;out=output(root);out.mkdir(mode=0o700,parents=True)
    manifest=comparison.freeze_manifest(root)
    comparison.write_record(out,'manifest.json',manifest)
    comparison.write_record(out,'dispatch-1.json',dict(slot=1,planned_command_id=comparison.SLOTS[0][3],
        command_id=comparison.SLOTS[0][3],job_id='a'*32,dispatch_status='intent_recorded',native_completion_status='unknown'))
    monkeypatch.setattr(comparison,'_store',lambda *a:pytest.fail('Store'))
    monkeypatch.setattr(comparison,'_process',lambda **kw:pytest.fail('process'))
    result=comparison.run_comparison(app_workspace=root/'app',legacy_root=root,evidence_root=out)
    assert result['attempted_slots']==1 and result['rows'][0]['job_id']=='a'*32
    assert result['rows'][0]['native_completion_status']=='unknown'


def test_final_interrupt_freezes_identical_bytes_under_launch(batch,monkeypatch):
    root,workspace,_,_,made,state=batch
    original=comparison.write_record;seen=[]
    def interrupt(root,name,value):
        result=original(root,name,value)
        if name in ('lifecycle.json','execution.json'):
            assert state['locks']==['.app-launch.lock']
            seen.append(name)
            if seen.count(name)==1:raise KeyboardInterrupt('SECRET after durable publish')
        return result
    monkeypatch.setattr(comparison,'write_record',interrupt)
    with pytest.raises(KeyboardInterrupt) as error:
        comparison.run_comparison(app_workspace=workspace,legacy_root=root,evidence_root=output(root))
    assert error.value.args==() and error.value.__context__ is None
    assert len(made)==4 and all(c.closed for c in made)
    assert (output(root)/'execution.json').exists() and state['locks']==[]
    result=json.loads((output(root)/'execution.json').read_text())
    assert 'SECRET' not in json.dumps(result)


def test_transitive_prompt_spec_tests_change_before_dispatch_refuses(batch,monkeypatch):
    root,workspace,_,_,made,_=batch
    original=comparison._process
    def mutate(**kw):
        process=original(**kw);start=process.start
        def changed():
            start();(root/comparison.SPEC).write_text('Changed spec')
        process.start=changed
        return process
    monkeypatch.setattr(comparison,'_process',mutate)
    result=comparison.run_comparison(app_workspace=workspace,legacy_root=root,evidence_root=output(root))
    assert result['status']=='incomplete' and len(made)==1


@pytest.mark.parametrize('phase',['raw','sidecar','final'])
def test_publication_failure_stops_without_hidden_success(batch,monkeypatch,phase):
    root,workspace,_,_,made,_=batch
    original=comparison.write_record
    def failed(root,name,value):
        target={'raw':'slot-1.json','sidecar':'sidecar-2.json','final':'execution.json'}[phase]
        if name==target:raise comparison.ComparisonError('publication_failed')
        return original(root,name,value)
    monkeypatch.setattr(comparison,'write_record',failed)
    report=comparison.run_comparison(app_workspace=workspace,legacy_root=root,evidence_root=output(root))
    assert report['status']=='incomplete'
    assert len(made)=={'raw':1,'sidecar':2,'final':4}[phase]
    if phase=='raw':assert report['rows'][0]['durable_publication'] is False
    if phase=='sidecar':assert report['rows'][1]['sidecar_publication'] is False
    assert all(c.closed for c in made)


def test_persistent_fsync_not_readable_success(tmp_path,monkeypatch):
    tmp_path.chmod(0o700)
    monkeypatch.setattr(comparison.shutil,'disk_usage',lambda _:SimpleNamespace(free=30*1024**3))
    comparison.write_record(tmp_path,'manifest.json',{})
    monkeypatch.setattr(comparison,'sync_directory',lambda _:(_ for _ in ()).throw(OSError('SECRET')))
    with pytest.raises(comparison.ComparisonError) as error:comparison.write_record(tmp_path,'manifest.json',{})
    assert error.value.code=='publication_failed' and error.value.__context__ is None
    assert (tmp_path/'manifest.json').read_bytes()==b'{}'


def test_real_drain_survives_cleanup_errors_without_extra_slot(batch,monkeypatch):
    root,workspace,_,_,made,_=batch
    factory=comparison._process
    def child(**kw):
        value=factory(**kw);value.alive=True
        start=value.start
        def terminate():raise OSError('SECRET cleanup')
        value.terminate=terminate
        value.start=lambda:start()
        return value
    monkeypatch.setattr(comparison,'_process',child)
    report=comparison.run_comparison(app_workspace=workspace,legacy_root=root,evidence_root=output(root))
    assert len(made)==1 and made[0].closed and report['rows'][0]['child_drained']
    assert report['rows'][0]['cleanup_errors']==['terminate_failed']
    assert 'SECRET' not in json.dumps(report)


def test_restore_failure_incomplete_after_all_children_drained(batch,monkeypatch):
    root,workspace,_,_,made,state=batch
    # Supply genuine-shaped generated owner and live synthetic process identity.
    receipt=root/'owned-restore.txt';receipt.write_text('Synthetic owner')
    owner=comparison.prior.OwnedApp(None,77,os.getuid(),'Thu Oct 1 21:24:47 2026',
        Path(sys.executable),comparison._source_root(),receipt,hashlib.sha256(receipt.read_bytes()).hexdigest())
    state.update(live=True,record=dict(pid=77,port=1234,cookie='b'*40,token='a'*40))
    def restore(*args):args[-1].update(restoration='failed',restoration_error='lifecycle_failed')
    monkeypatch.setattr(comparison.prior,'_restore_app',restore)
    report=comparison.run_comparison(app_workspace=workspace,legacy_root=root,evidence_root=output(root),owned_app=owner)
    assert len(made)==4 and all(c.closed for c in made)
    assert report['status']=='incomplete' and report['lifecycle']['restoration']=='failed'


def test_capacity_evidence_overflow_no_write(tmp_path,monkeypatch):
    monkeypatch.setattr(comparison.shutil,'disk_usage',lambda _:SimpleNamespace(free=30*1024**3))
    monkeypatch.setattr(comparison,'used_bytes',lambda _:8*1024**2)
    with pytest.raises(comparison.ComparisonError) as error:comparison.write_record(tmp_path,'manifest.json',{})
    assert error.value.code=='size_limit' and not (tmp_path/'manifest.json').exists()


def test_alternate_root_cannot_reset_allowance(batch):
    root,workspace,_,_,made,_=batch
    result=comparison.run_comparison(app_workspace=workspace,legacy_root=root,evidence_root=root/'other')
    assert result['stop_reason']=='identity_changed' and len(made)==0
    assert not (root/'other').exists()


def test_model_duration_and_resources_are_observed(batch):
    root,workspace,_,_,_,_=batch
    result=comparison.run_comparison(app_workspace=workspace,legacy_root=root,evidence_root=output(root))
    assert result['model_seconds']==sum(r['cold_seconds'] for r in result['rows'])
    assert result['total_seconds']>=result['model_seconds']
    assert result['resource_admission']['free_bytes']==30*1024**3
    assert result['rows'][0]['resource_admission']['reserved_bytes']==2*1024**2
    assert all(r['parity']=={'status':'unverified','sha256':None,'reason':'not_instrumented'} for r in result['rows'])


@pytest.mark.parametrize('control',[KeyboardInterrupt,SystemExit])
def test_real_restore_readiness_repeated_control_once_launch(lifecycle,tmp_path,monkeypatch,control):
    workspace,owner,state=lifecycle;counts={'ready':0,'launch':0}
    class Restored:
        pid=88
        def poll(self):return None
    def spawn(*a,**kw):
        counts['launch']+=1
        assert state['locks']==['.app-launch.lock']
        state['record']=dict(state['record'],pid=88)
        return Restored()
    def ready(*a):
        counts['ready']+=1
        if counts['ready']<=2:raise control('SECRET readiness')
        return True
    # Use the actual fixed primitive, captured before the lifecycle fixture replacement.
    monkeypatch.setattr(comparison.prior,'_restore_app',REAL_RESTORE)
    monkeypatch.setattr(comparison.prior.subprocess,'Popen',spawn)
    monkeypatch.setattr(comparison.launcher,'is_ready',ready)
    with pytest.raises(control) as error:
        with comparison.exclusive_comparison(workspace,tmp_path,owner,{},evidence_root=tmp_path/'absent'):pass
    assert counts=={'ready':3,'launch':1} and error.value.args==()
    assert owner.restored_process.pid==88 and not state['locks']


REAL_RESTORE=comparison.prior._restore_app


def test_final_source_drift_refuses_final_publication(batch,monkeypatch):
    root,workspace,_,_,made,_=batch
    original=comparison.verify_sources
    def verify(sources):
        if len(made)==4 and all(c.closed for c in made):
            raise comparison.ComparisonError('identity_changed')
        return original(sources)
    # Drift occurs only in the final held-lock step, not the native-return check.
    final=comparison._finalize
    def final_check(root,receipt):
        monkeypatch.setattr(comparison,'verify_sources',verify)
        return final(root,receipt)
    monkeypatch.setattr(comparison,'_finalize',final_check)
    report=comparison.run_comparison(app_workspace=workspace,legacy_root=root,evidence_root=output(root))
    assert report['status']=='incomplete' and not (output(root)/'execution.json').exists()
    assert len(made)==4 and all(c.closed for c in made)
