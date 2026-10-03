"""Generated operator tests; no real profile, model, images, rental or network."""
import importlib
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

import pytest


def api():
    return importlib.import_module('experiments.leaf_adaptation_rental.operator')


def test_descendant_selection_ignores_sessions_and_excludes_unrelated():
    # (ppid, starttime, state); sessions/process groups deliberately irrelevant.
    table={10:(1,100,'S'),11:(10,110,'S'),12:(11,120,'S'),13:(10,130,'S'),
           90:(1,900,'S'),91:(90,910,'S')}
    assert api().descendants(table,10) == {11:110,12:120,13:130}
    table[12]=(10,120,'S')  # double-fork orphan adopted by the subreaper
    assert api().descendants(table,10) == {11:110,12:120,13:130}


def test_proc_stat_handles_spaces_and_parentheses():
    fields=['S','42']+['0']*17+['12345']+['0']*6
    assert api().parse_proc_stat('100 (worker (odd) name) '+' '.join(fields)) == (42,12345,'S')
    with pytest.raises(ValueError): api().parse_proc_stat('broken')


def test_reused_pid_never_receives_signal(monkeypatch):
    mod=api(); tree=mod.OwnedTree(10); delivered=[]
    monkeypatch.setattr(tree,'snapshot',lambda:{11:(10,999,'S')})
    monkeypatch.setattr(signal,'pidfd_send_signal',lambda *a:delivered.append(a),raising=False)
    assert tree.send(11,110,signal.SIGKILL) is False
    assert delivered == []


def test_cleanup_stops_then_kills_new_session_and_adopted_children(monkeypatch):
    mod=api(); tree=mod.OwnedTree(10); table={11:(10,110,'S'),12:(11,120,'S'),90:(1,900,'S')}
    delivered=[]
    monkeypatch.setattr(tree,'snapshot',lambda:dict(table))
    monkeypatch.setattr(tree,'reap',lambda:None)
    def send(pid,start,sig):
        assert pid != 90 and table[pid][1] == start
        delivered.append((pid,sig))
        if sig == signal.SIGSTOP:
            ppid,tick,_=table[pid]; table[pid]=(ppid,tick,'T')
        if sig == signal.SIGKILL:
            table.pop(pid)
            for child,(parent,tick,state) in list(table.items()):
                if parent==pid: table[child]=(10,tick,state)
        return True
    monkeypatch.setattr(tree,'send',send)
    assert tree.cleanup(1) is True
    assert set(table)=={90}
    assert {pid for pid,sig in delivered if sig==signal.SIGKILL}=={11,12}
    assert delivered[0][1]==signal.SIGSTOP


def test_cleanup_incomplete_is_honest(monkeypatch):
    tree=api().OwnedTree(10)
    monkeypatch.setattr(tree,'snapshot',lambda:{11:(10,110,'D')})
    monkeypatch.setattr(tree,'send',lambda *a:True)
    monkeypatch.setattr(tree,'reap',lambda:None)
    assert tree.cleanup(.02) is False


def test_detached_child_survives_launcher_and_duplicate_refuses(tmp_path):
    # Test only the detached POSIX handshake, not Linux subreaper claims.
    mod=api(); worker=tmp_path/'stub.py'
    worker.write_text('''import os,sys,time,pathlib
lock_fd,start_fd=int(sys.argv[-2]),int(sys.argv[-1])
assert os.read(start_fd,1)==b'1'
assert os.getsid(0)==os.getpid()
time.sleep(.15)
pathlib.Path(sys.argv[1]).write_text('finished')
''')
    root=tmp_path/'launch'; done=tmp_path/'done'
    code='''import sys
from pathlib import Path
from experiments.leaf_adaptation_rental.operator import detach
print(detach(Path(sys.argv[1]), {'engineering': True}, [sys.executable,'-B',sys.argv[2],sys.argv[3]])['pid'])
'''
    out=subprocess.run([sys.executable,'-B','-c',code,str(root),str(worker),str(done)],
                       capture_output=True,text=True,timeout=3)
    assert out.returncode==0,out.stderr
    pid=int(out.stdout.strip()); assert pid>0
    stop=time.monotonic()+3
    while not done.exists() and time.monotonic()<stop: time.sleep(.02)
    assert done.read_text()=='finished'
    assert json.loads((root/'launch.json').read_bytes())['pid']==pid
    with pytest.raises(ValueError,match='fresh'):
        mod.detach(root,{'engineering':True},[sys.executable,'-B',str(worker),str(done)])


def test_non_linux_real_launch_refuses_before_detach(monkeypatch,tmp_path):
    mod=api(); monkeypatch.setattr(mod.sys,'platform','darwin')
    with pytest.raises(ValueError,match='Linux'):
        mod.launch(tmp_path/'config.json','a'*64,tmp_path/'launch',profile_seconds=5,execute=True)
    assert not (tmp_path/'launch').exists()


@pytest.mark.parametrize('orphan',[False,True])
def test_linux_subreaper_session_escape_cleanup(tmp_path,orphan):
    if sys.platform!='linux': pytest.skip('requires actual Linux prctl, /proc and pidfd')
    # Real Linux generated integration: never a scientific/model process.
    child_code='import os,time; os.setsid(); p=os.fork(); '
    child_code+=('os._exit(0) if p else os.setsid(); ' if orphan else '')
    child_code+='time.sleep(30)'
    code='''import os,sys,time,subprocess
from pathlib import Path
from experiments.leaf_adaptation_rental.operator import enable_subreaper,OwnedTree,run_phase,OperatorStop
enable_subreaper(); tree=OwnedTree(os.getpid())
try:
    run_phase(Path(sys.argv[1]),'profile',[sys.executable,'-B','-c',sys.argv[2]],
              tree,time.monotonic()+.3,time.monotonic,lambda:False)
except OperatorStop as exc: assert str(exc) in ('deadline','worker_left_descendants')
else: raise AssertionError('escaping worker falsely completed')
assert tree.owned()
assert tree.cleanup(3)
assert not tree.owned()
'''
    sibling=subprocess.Popen([sys.executable,'-B','-c','import time; time.sleep(10)'])
    try:
        out=subprocess.run([sys.executable,'-B','-c',code,str(tmp_path),child_code],
                           capture_output=True,text=True,timeout=5)
        assert out.returncode==0,out.stderr
        assert sibling.poll() is None  # not part of the supervisor's descendant tree
    finally:
        sibling.terminate(); sibling.wait(timeout=2)


def prepared_fixture(tmp_path,monkeypatch):
    mod=api(); now=1000
    config=dict(execution_authorized=True,device='cuda',output_root=str(tmp_path/'campaign'),
        producer_sha256='c'*64,resource=dict(started_at=900,deadline=2000,max_campaign_seconds=1100,
        fit_seconds=100,evaluation_seconds=100,preservation_seconds=100,cumulative_ceiling='300',
        observed_spend='20',outstanding='0',reserve='120',hourly_rate='1',storage_transfer='1'))
    path=tmp_path/'config.json'; path.write_text(json.dumps(config))
    prepared=dict(config=config,authority={'synthetic':True,'fixture':'no scientific inputs'})
    monkeypatch.setattr(mod,'preflight',lambda *a,**k:prepared)
    monkeypatch.setattr(mod,'operator_hashes',lambda:{'operator.py':'d'*64})
    monkeypatch.setattr(mod,'require_linux',lambda:None)
    monkeypatch.setattr(mod.time,'time',lambda:now)
    monkeypatch.setattr(mod,'check_disk',lambda *args:None)
    return prepared,path


@pytest.mark.parametrize('bad',['optin','disabled','profile_bound','existing_output','existing_launch','budget_setup'])
def test_launch_refuses_before_detach(tmp_path,monkeypatch,bad):
    mod=api(); prepared,path=prepared_fixture(tmp_path,monkeypatch)
    monkeypatch.setattr(mod,'detach',lambda *a:pytest.fail('refused launch detached'))
    if bad=='disabled': prepared['config']['execution_authorized']=False
    if bad=='existing_output': Path(prepared['config']['output_root']).mkdir()
    if bad=='existing_launch': (tmp_path/'launch').mkdir()
    if bad=='budget_setup': prepared['config']['resource']['started_at']=100
    with pytest.raises(ValueError):
        mod.launch(path,'a'*64,tmp_path/'launch',profile_seconds=float('nan') if bad=='profile_bound' else 100,
                   execute=bad!='optin')
    assert (tmp_path/'launch').exists() is (bad=='existing_launch')
    assert not (tmp_path/'.campaign.rental-claim.json').exists()


def test_launch_binds_exact_profile_then_core_commands(tmp_path,monkeypatch):
    mod=api(); prepared,path=prepared_fixture(tmp_path,monkeypatch); seen=[]
    monkeypatch.setattr(mod,'detach',lambda root,record,command:seen.append(record) or {'pid':123,'complete':False})
    result=mod.launch(path,'a'*64,tmp_path/'launch',profile_seconds=100,execute=True)
    assert result['complete'] is False
    r=seen[0]; assert r['original_started_at']==900 and r['absolute_deadline']==2000
    assert r['commands']['profile']==[sys.executable,'-B','-m','experiments.leaf_adaptation_rental.profile',
        '--config',str(path),'--config-sha256','a'*64,'--output',str(tmp_path/'launch/profile.json'),'--execute']
    assert r['commands']['campaign']==[sys.executable,'-B','-m','experiments.leaf_adaptation.runner',
        'run','--config',str(path),'--config-sha256','a'*64,'--execute']


@pytest.mark.parametrize('failure',[None,'profile_process','profile_receipt','changed_identity','profile_budget'])
def test_profile_gate_controls_queue_without_retry(tmp_path,monkeypatch,failure):
    mod=api(); prepared,path=prepared_fixture(tmp_path,monkeypatch); seen=[]
    root=tmp_path/'launch'; record_box=[]
    monkeypatch.setattr(mod,'detach',lambda root,record,command:record_box.append(record))
    mod.launch(path,'a'*64,root,profile_seconds=100,execute=True)
    record=record_box[0]; root.mkdir()
    def phase(root,name,command,tree,stop,clock,interrupted):
        seen.append(name)
        if name=='profile':
            if failure=='profile_process': raise mod.OperatorStop('worker_failed')
            (root/'profile.json').write_text('{"generated":true}')
            if failure=='changed_identity': prepared['config']['producer_sha256']='f'*64
            if failure=='profile_budget': prepared['config']['resource']['fit_seconds']=200
        else:
            out=Path(prepared['config']['output_root']);out.mkdir()
            (out/'complete.json').write_text(json.dumps({'complete':True,'config_sha256':'a'*64}))
            (out/'export_receipt.json').write_text('{"sha256":"'+('e'*64)+'"}')
    monkeypatch.setattr(mod,'run_phase',phase)
    validations=[]
    def validate(*a,**k):
        validations.append(True)
        if failure=='profile_receipt': raise ValueError('refused profile')
    monkeypatch.setattr(mod,'check_profile',validate)
    if failure:
        with pytest.raises((ValueError,mod.OperatorStop)):
            mod.execute_steps(root,record,object(),lambda:False)
        assert seen==['profile']
    else:
        result=mod.execute_steps(root,record,object(),lambda:False)
        assert seen==['profile','campaign'] and validations==[True]
        assert result['complete'] is True


def test_phase_deadline_fails_without_waiting_for_sleeping_worker(tmp_path):
    mod=api()
    class NoChildren:
        def reap(self): pass
        def owned(self): return {}
    # Use an already elapsed deadline: no child may start.
    with pytest.raises(mod.OperatorStop,match='deadline'):
        mod.run_phase(tmp_path,'profile',[sys.executable,'-B','-c','raise AssertionError'],
                      NoChildren(),0,lambda:1,lambda:False)
    assert not (tmp_path/'profile.log').exists()


def test_disk_floor_checks_both_filesystems(tmp_path,monkeypatch):
    mod=api(); seen=[]
    import shutil
    def space(path):
        seen.append(Path(path)); return type('Space',(),{'free':2*2**30-1})()
    monkeypatch.setattr(shutil,'disk_usage',space)
    with pytest.raises(ValueError,match='disk'):
        mod.check_disk(tmp_path/'launch',tmp_path/'campaign')
    assert seen == [tmp_path]


def test_phase_log_limit_is_fail_closed(tmp_path,monkeypatch):
    mod=api(); monkeypatch.setattr(mod,'LOG_BYTES',128)
    children=[]; real=subprocess.Popen
    def spawn(*a,**k):
        child=real(*a,**k); children.append(child); return child
    monkeypatch.setattr(mod.subprocess,'Popen',spawn)
    class Tree:
        def reap(self): pass
        def owned(self): return {}
    try:
        with pytest.raises(mod.OperatorStop,match='log_limit'):
            mod.run_phase(tmp_path,'profile',[sys.executable,'-B','-c','print("x"*1024)'],
                Tree(),time.monotonic()+3,time.monotonic,lambda:False)
        assert (tmp_path/'profile.log').stat().st_size<=128
    finally:
        for child in children:
            if child.poll() is None: child.kill()
            child.wait(timeout=2)


def test_status_of_dead_supervisor_is_uncertain_not_retryable(tmp_path,monkeypatch):
    mod=api(); (tmp_path/'launch.json').write_text('{"pid":123,"pid_starttime":7}')
    (tmp_path/'status.json').write_text('{"state":"profile","complete":false}')
    monkeypatch.setattr(mod.sys,'platform','darwin')
    result=mod.status(tmp_path)
    assert result['state']=='uncertain' and result['retry_allowed'] is False


def test_second_launch_dir_cannot_duplicate_same_campaign(tmp_path,monkeypatch):
    mod=api(); _,path=prepared_fixture(tmp_path,monkeypatch); calls=[]
    monkeypatch.setattr(mod,'detach',lambda *a:calls.append(a))
    mod.launch(path,'a'*64,tmp_path/'first',profile_seconds=100,execute=True)
    with pytest.raises(ValueError,match='claimed'):
        mod.launch(path,'a'*64,tmp_path/'second',profile_seconds=100,execute=True)
    assert len(calls)==1


def test_pid_reuse_after_pidfd_open_also_refuses_signal(monkeypatch):
    mod=api(); tree=mod.OwnedTree(10); calls=[]; snapshots=iter([{11:110},{11:999}])
    monkeypatch.setattr(tree,'owned',lambda:next(snapshots))
    monkeypatch.setattr(os,'pidfd_open',lambda *a:os.open(os.devnull,os.O_RDONLY),raising=False)
    monkeypatch.setattr(signal,'pidfd_send_signal',lambda *a:calls.append(a),raising=False)
    assert tree.send(11,110,signal.SIGKILL) is False
    assert calls==[]


def test_exact_member_a_profile_validator_is_used(tmp_path,monkeypatch):
    import importlib.util
    spec=importlib.util.spec_from_file_location('profile_fixture',Path(__file__).with_name('test_profile.py'))
    fixture=importlib.util.module_from_spec(spec); spec.loader.exec_module(fixture)
    prepared=fixture.fixture(tmp_path); profile,_=fixture.seams(monkeypatch,prepared)
    receipt=profile.run_profile(tmp_path/'config.json','b'*64,tmp_path/'profile.json',execute=True)
    assert api().check_profile(tmp_path,prepared,1100)==receipt
    receipt['estimate']['six_fit_seconds']=0
    (tmp_path/'profile.json').write_text(json.dumps(receipt))
    with pytest.raises(ValueError,match='estimate'): api().check_profile(tmp_path,prepared,1100)


@pytest.mark.parametrize('state,code',[('complete',0),('deadline',124),('failed',1)])
def test_supervisor_terminal_receipts_follow_full_cleanup(tmp_path,monkeypatch,state,code):
    mod=api(); lock=os.open(tmp_path/'.lock',os.O_CREAT|os.O_RDWR,0o600)
    reader,writer=os.pipe();os.write(writer,b'1');os.close(writer)
    record={'pid':os.getpid(),'pid_starttime':12345,'config_sha256':'a'*64,'operator_sha256s':{'operator.py':'b'*64}}
    (tmp_path/'launch.json').write_text(json.dumps(record))
    original=Path.read_text
    def read(path,*a,**k):
        if str(path)=='/proc/self/stat':
            return f'{os.getpid()} (fake) '+' '.join(['S','42']+['0']*17+['12345']+['0']*6)
        return original(path,*a,**k)
    monkeypatch.setattr(Path,'read_text',read)
    monkeypatch.setattr(mod,'require_linux',lambda:None)
    monkeypatch.setattr(mod,'enable_subreaper',lambda:None)
    monkeypatch.setattr(mod.signal,'signal',lambda *a:None)
    cleanups=[]
    class Tree:
        def cleanup(self,seconds): cleanups.append(seconds);return len(cleanups)>1
    monkeypatch.setattr(mod,'OwnedTree',lambda _:Tree())
    def steps(*args):
        if state=='deadline': raise mod.OperatorStop('deadline')
        if state=='failed': raise ValueError('generated failure')
        return {'complete':True}
    monkeypatch.setattr(mod,'execute_steps',steps)
    statuses=[]; original_status=mod._status
    def status(root,value): statuses.append(value['state']);original_status(root,value)
    monkeypatch.setattr(mod,'_status',status)
    assert mod.supervise_launch(tmp_path,lock,reader)==code
    receipt=json.loads((tmp_path/'exit.json').read_bytes())
    assert receipt['state']==state and receipt['complete'] is (code==0)
    assert receipt['config_sha256']=='a'*64
    assert statuses==['cleanup_pending',state] and len(cleanups)==2
