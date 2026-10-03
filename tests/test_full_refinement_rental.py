"""Bounded queue mechanics with generated files/fake Qwen, never a real VLM."""
import importlib
import importlib.util
import json
import sys
import time
from pathlib import Path

import pytest


def module():
    name='experiments.leaf_reference.full_refinement_rental'
    assert importlib.util.find_spec(name), 'full one-rental queue missing'
    return importlib.import_module(name)


def test_fixed_phase_order_smoke_before_any_external_and_one_new_qwen_fit():
    m=module()
    assert m.phase_names()==['qwen8-smoke','investigator','qwen8-fit',
        'validation-qwen8b_pretrained','validation-qwen8b_lora',
        'external-qwen8b_pretrained','external-qwen8b_lora']


def test_same_budget_guard_never_restarts_the_clock():
    m=module()
    from experiments.leaf_reference import investigator_rental as old
    assert m.budget_guard is old.budget_guard
    guard=m.budget_guard(started_at=1000,now=4000,hourly_rate=1,spent_usd=20,max_hours=6)
    assert guard['deadline']==22600 and guard['projected_total_usd']==146
    with pytest.raises(ValueError):
        m.budget_guard(started_at=1000,now=22601,hourly_rate=1,spent_usd=20,max_hours=6)


def test_reused_queue_exact_receipts_failure_and_no_duplicate_lock(tmp_path):
    m=module()
    from experiments.leaf_reference import investigator_rental as old
    assert m.exclusive is old.exclusive
    workspace=tmp_path/'full_state';workspace.mkdir()
    jobs=[dict(id='first',command=[sys.executable,'-c',"from pathlib import Path; Path('one').write_text('ready')"],outputs=['one'])]
    deadline=time.time()+20
    m.run_jobs(jobs,workspace,fingerprint='a'*64,deadline=deadline)
    stamp=(workspace/'one').stat().st_mtime_ns
    m.run_jobs(jobs,workspace,fingerprint='a'*64,deadline=deadline)
    assert (workspace/'one').stat().st_mtime_ns==stamp
    with m.exclusive(workspace/'state/queue.lock'):
        with pytest.raises(ValueError,match='another'):
            m.run_jobs(jobs,workspace,fingerprint='a'*64,deadline=deadline)
    (workspace/'one').write_text('tampered')
    with pytest.raises(ValueError,match='output'):
        m.run_jobs(jobs,workspace,fingerprint='a'*64,deadline=deadline)
    assert not (tmp_path/'state').exists()


def test_failure_prevents_later_phase_and_partial_refuses(tmp_path):
    m=module();workspace=tmp_path/'full_state';workspace.mkdir()
    jobs=[dict(id='failed',command=[sys.executable,'-c',"raise SystemExit(7)"],outputs=['missing']),
          dict(id='later',command=[sys.executable,'-c',"from pathlib import Path; Path('later').touch()"],outputs=['later'])]
    with pytest.raises(RuntimeError): m.run_jobs(jobs,workspace,fingerprint='b'*64,deadline=time.time()+20)
    assert not (workspace/'later').exists()
    with pytest.raises(ValueError,match='incomplete'):
        m.run_jobs(jobs,workspace,fingerprint='b'*64,deadline=time.time()+20)


def test_full_manifest_preserves_base_bytes_and_requires_union(tmp_path):
    m=module()
    from experiments.leaf_reference import investigator_rental as old
    (tmp_path/'old.py').write_text('# immutable\n')
    old.write_json(tmp_path/'KIT_MANIFEST.json',dict(files={'old.py':dict(bytes=12,sha256=old.digest(tmp_path/'old.py'))}))
    (tmp_path/'new.py').write_text('# addition\n')
    files={p.name:dict(bytes=p.stat().st_size,sha256=old.digest(p)) for p in tmp_path.iterdir()}
    record=dict(schema_version=1,root='full_leaf_refinement_20260923',base_manifest_sha256=old.digest(tmp_path/'KIT_MANIFEST.json'),files=files)
    old.write_json(tmp_path/'FULL_MANIFEST.json',record)
    assert m.verify_full_kit(tmp_path)==3
    record['files'].pop('old.py');old.write_json(tmp_path/'FULL_MANIFEST.json',record)
    with pytest.raises(ValueError): m.verify_full_kit(tmp_path)


def test_phase_commands_keep_same_deadline_and_selected_outputs(tmp_path):
    m=module();snapshot=tmp_path/'snapshot'
    jobs=m.full_jobs(tmp_path,device='cuda',snapshot=snapshot,deadline=1234567890)
    assert [j['id'] for j in jobs]==m.phase_names()
    for job in jobs:
        assert job['command'][job['command'].index('--deadline')+1]=='1234567890'
        assert job['command'][job['command'].index('--snapshot')+1]==str(snapshot)
        assert not any('last.pt' in p or 'models/' in p for p in job['outputs'])
    assert jobs[2]['outputs']==['qwen8_results/fit/selected.pt','qwen8_results/fit/history.json']
    assert len(jobs[-1]['outputs'])==3


def test_new_gpu_steps_share_original_lock(tmp_path):
    m=module()
    with m.exclusive(tmp_path/'state/run.lock'):
        with pytest.raises(ValueError,match='another'):
            m.execute_step(tmp_path,'qwen8-smoke',device='cuda',snapshot=tmp_path/'unused',deadline=time.time()+20)


def test_full_recipe_closed_not_a_new_allowance_or_search(tmp_path):
    m=module()
    p=tmp_path/'experiments/leaf_reference/full_refinement_rental/recipe.json'
    p.parent.mkdir(parents=True)
    recipe=dict(schema_version=1,synthetic=False,qwen8=dict(epochs=3,seed=20260921))
    p.write_text(json.dumps(recipe))
    assert m.load_recipe(tmp_path)==recipe
    recipe['qwen8']['epochs']=9;p.write_text(json.dumps(recipe))
    with pytest.raises(ValueError):m.load_recipe(tmp_path)


def test_cli_shared_original_clock_and_snapshot_required():
    m=module()
    args=m.parser().parse_args(['launch','--snapshot','/staged/revision','--started-at','1000',
        '--hourly-rate','.8','--spent-usd','20'])
    assert args.snapshot=='/staged/revision' and args.max_hours==6 and args.device=='cuda'
    with pytest.raises(SystemExit):m.parser().parse_args(['launch'])


def test_compact_export_has_one_nested_investigator_and_no_rolling(tmp_path):
    m=module()
    from experiments.leaf_reference import investigator_rental as old
    old.write_json(tmp_path/'KIT_MANIFEST.json',dict(files={'old.py':{}}))
    old.write_json(tmp_path/'FULL_MANIFEST.json',dict(files={'old.py':{},'KIT_MANIFEST.json':{},'new.py':{}}))
    jobs=m.full_jobs(tmp_path,device='cpu',snapshot=tmp_path/'snapshot',deadline=123)
    members=m.export_members(tmp_path,jobs)
    assert members.count('investigator_results.tar.gz')==1
    assert 'investigator_results.tar.gz.json' in members
    assert 'full_state/qwen8_results/fit/selected.pt' in members
    assert 'new.py' in members and 'old.py' not in members
    assert not any('/last.pt' in p or p.startswith(('models/','data/images/','results/')) for p in members)
    assert len(members)==len(set(members))


def portable_generated_root(root):
    """Real Investigator code; explicitly fake Qwen modules in a TEMP kit only."""
    import runpy
    from experiments.leaf_reference import investigator_package as package
    from experiments.leaf_reference import investigator_rental as old
    repo=Path(__file__).resolve().parents[1]
    runpy.run_path(str(Path(__file__).with_name('test_investigator_rental.py')))['generated_root'](root)
    for name,raw in package._code_files(repo).items():
        if name.endswith('/recipe.json'): continue
        p=root/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(raw)
    def identities():
        return {str(p.relative_to(root)):dict(bytes=p.stat().st_size,sha256=old.digest(p))
                for p in root.rglob('*') if p.is_file() and p.name!='FULL_MANIFEST.json'}
    old.write_json(root/'KIT_MANIFEST.json',dict(files=identities()))
    folder=root/'experiments/leaf_reference'
    (folder/'full_refinement_rental.py').write_bytes((repo/'experiments/leaf_reference/full_refinement_rental.py').read_bytes())
    old.write_json(folder/'full_refinement_rental/recipe.json',dict(schema_version=1,synthetic=True,qwen8=dict(epochs=3,seed=20260921)))
    old.write_json(folder/'full_refinement_rental/qwen8_snapshot.json',dict(synthetic=True))
    (folder/'qwen8_runtime.py').write_text("def validate_snapshot(snapshot): return 'a'*64\n")
    (folder/'full_refinement_assets.py').write_text("def verify_snapshot(snapshot,pins_path): return dict(verified=True,identity=dict(snapshot=str(snapshot),pins_sha256='b'*64))\n")
    (folder/'qwen8_train.py').write_text('''import json
from pathlib import Path
from .investigator_rental import write_json
def smoke_qwen8(manifest_path,output_dir,**kwargs):
    result=dict(status='passed',synthetic=True);write_json(Path(output_dir)/'smoke.json',result);return result
def fit_qwen8(manifest_path,output_dir,**kwargs):
    assert kwargs['epochs']==3 and kwargs['seed']==20260921 and kwargs['resume'] is False
    root=Path(output_dir);root.mkdir(parents=True);(root/'selected.pt').write_bytes(b'fake adapter only')
    (root/'last.pt').write_bytes(b'excluded rolling state');write_json(root/'history.json',dict(epochs_done=3))
    return dict(epochs_done=3)
def predict_qwen8(manifest_path,output,**kwargs):
    rows=json.loads(Path(manifest_path).read_text())['items']
    Path(output).write_text(''.join(json.dumps(dict(image_id=r['image_id']))+'\\n' for r in rows))
    write_json(str(output)+'.binding.json',dict(synthetic=True,condition=kwargs['condition']))
    return dict(count=len(rows))
''')
    (folder/'qwen8_evaluate.py').write_text('''import json
from pathlib import Path
from .investigator_rental import write_json
def load_qwen8_manifest(manifest_path,**kwargs): return json.loads(Path(manifest_path).read_text()),{}
def evaluate_qwen8(manifest_path,predictions_path,output_path,**kwargs):
    rows=json.loads(Path(manifest_path).read_text())['items']
    result=dict(complete=True,population_count=len(rows),status_counts=dict(error=0,invalid=0,missing=0,valid=len(rows)))
    write_json(output_path,result);return result
''')
    old.write_json(root/'FULL_MANIFEST.json',dict(schema_version=1,root='full_leaf_refinement_20260923',
        base_manifest_sha256=old.digest(root/'KIT_MANIFEST.json'),files=identities()))
    return root


def test_actual_generated_portable_detached_queue_and_exact_recovery(tmp_path):
    m=module();assert callable(getattr(m,'run_full',None)), 'full runner missing'
    import os
    import subprocess
    root=portable_generated_root(tmp_path/'kit')
    env=dict(os.environ,PYTHONPATH='',PYTHONDONTWRITEBYTECODE='1')
    args=['--root',str(root),'--device','cpu','--snapshot',str(tmp_path/'fake-snapshot'),
          '--started-at',str(time.time()),'--hourly-rate','.8','--spent-usd','20','--max-hours','.1']
    command=[sys.executable,'-m','experiments.leaf_reference.full_refinement_rental']
    first=subprocess.run(command+['launch']+args,cwd=root,env=env,capture_output=True,text=True,timeout=15)
    assert first.returncode==0,first.stderr
    launch=json.loads(first.stdout);assert os.getsid(launch['pid'])==launch['pid']
    duplicate=subprocess.run(command+['launch']+args,cwd=root,env=env,capture_output=True,text=True,timeout=15)
    assert duplicate.returncode!=0 and 'PID' in duplicate.stderr
    end=time.time()+100
    while time.time()<end and not (root/'full_state/completion.json').exists():
        queue=root/'full_state/state/queue-state.json'
        if queue.exists() and json.loads(queue.read_text())['status']=='failed':
            pytest.fail(queue.read_text()+'\n'+Path(launch['log']).read_text())
        time.sleep(.1)
    assert (root/'full_state/completion.json').exists(),Path(launch['log']).read_text()
    archive=root/'full_refinement_results.tar.gz';stamp=archive.stat().st_mtime_ns
    receipt=m.verify_results(archive)
    assert receipt['members'].count('investigator_results.tar.gz')==1
    assert not any('/last.pt' in p for p in receipt['members'])
    again=subprocess.run(command+['run']+args,cwd=root,env=env,capture_output=True,text=True,timeout=20)
    assert again.returncode==0,again.stderr
    assert archive.stat().st_mtime_ns==stamp
    (root/'full_state/qwen8_results/validation-qwen8b_lora/predictions.jsonl').write_text('tampered')
    corrupt=subprocess.run(command+['run']+args,cwd=root,env=env,capture_output=True,text=True,timeout=20)
    assert corrupt.returncode!=0 and 'output' in corrupt.stderr


def test_step_cannot_change_original_deadline(tmp_path):
    m=module()
    from experiments.leaf_reference import investigator_rental as old
    guard=m.budget_guard(started_at=time.time(),now=time.time(),hourly_rate=1,spent_usd=20,max_hours=.1)
    old.write_json(tmp_path/'full_state/rental.json',guard)
    with pytest.raises(ValueError,match='deadline'):
        m.execute_step(tmp_path,'qwen8-smoke',device='cuda',snapshot=tmp_path/'unused',deadline=guard['deadline']+1)


def test_one_visible_gpu_only(tmp_path):
    m=module()
    with pytest.raises(ValueError,match='device'):
        m.preflight(tmp_path,device='cuda:1',snapshot=tmp_path/'unused')


def test_setup_launch_and_recipe_are_static_explicit_and_source_local():
    root=Path(__file__).resolve().parents[1]/'experiments/leaf_reference/full_refinement_rental'
    for name in ('setup.sh','launch.sh','README.md','requirements-gpu.txt','recipe.json'):
        assert (root/name).is_file(),name+' missing'
    setup=(root/'setup.sh').read_text();launch=(root/'launch.sh').read_text()
    assert 'torch==2.11.0 torchvision==0.26.0' in setup and 'cu126' in setup
    assert 'pip check' in setup and '3,11' in setup and 'nvidia-smi' in setup
    assert 'full_refinement_rental launch' in launch and 'HF_HUB_OFFLINE=1' in launch
    req=(root/'requirements-gpu.txt').read_text()
    assert 'transformers==4.57.6' in req and 'peft==0.18.1' in req and 'huggingface-hub==0.36.2' in req
    doc=(root/'README.md').read_text()
    for term in ('--started-at','--hourly-rate','--spent-usd','--snapshot','full_state','verify-results','STOP','six hours'):
        assert term in doc
    assert json.loads((root/'recipe.json').read_text())==dict(schema_version=1,synthetic=False,qwen8=dict(epochs=3,seed=20260921))


@pytest.mark.parametrize('resist_term',[False,True])
def test_nested_timeout_stops_descendants_before_unlock(tmp_path,resist_term):
    import os
    import signal
    import subprocess
    m=module();root=tmp_path/'queue';root.mkdir()
    child_code="""import os,signal,time
from pathlib import Path
if RESIST: signal.signal(signal.SIGTERM,signal.SIG_IGN)
Path('grandchild.pid').write_text(str(os.getpid()))
while True:
    Path('heartbeat').write_text(str(time.monotonic()))
    time.sleep(.02)
""".replace('RESIST',repr(resist_term))
    parent_code="import subprocess,sys,time; from pathlib import Path; import os; Path('worker.pid').write_text(str(os.getpid())); subprocess.Popen([sys.executable,'-c',"+repr(child_code)+"]); time.sleep(60)"
    jobs=[dict(id='nested',command=[sys.executable,'-c',parent_code],outputs=['never-publish']),
          dict(id='later',command=[sys.executable,'-c',"from pathlib import Path; Path('later').touch()"],outputs=['later'])]
    def running(pid):
        result=subprocess.run(['ps','-o','stat=','-p',str(pid)],capture_output=True,text=True)
        return bool(result.stdout.strip()) and not result.stdout.strip().startswith('Z')
    try:
        with pytest.raises(subprocess.TimeoutExpired):
            m.run_jobs(jobs,root,fingerprint='d'*64,deadline=time.time()+.8)
        grandchild=int((root/'grandchild.pid').read_text())
        worker=int((root/'worker.pid').read_text())
        assert not running(grandchild), 'grandchild still executing after timeout/unlock'
        assert not running(worker), 'direct phase worker not reaped'
        with pytest.raises(ChildProcessError): os.waitpid(worker,os.WNOHANG)
        with m.exclusive(root/'state/queue.lock'):
            assert not running(grandchild), 'lock-free live descendant'
        assert json.loads((root/'state/queue-state.json').read_text())['status']=='failed'
        assert not (root/'state/nested.json').exists() and not (root/'later').exists()
        assert not (root/'never-publish').exists()
        with pytest.raises(ValueError,match='incomplete'):
            m.run_jobs(jobs,root,fingerprint='d'*64,deadline=time.time()+10)
    finally:
        # Cleanup only these generated test processes, including expected RED orphan.
        for name in ('grandchild.pid','worker.pid'):
            if (root/name).exists():
                pid=int((root/name).read_text())
                if running(pid):
                    try: os.kill(pid,signal.SIGKILL)
                    except ProcessLookupError: pass


def test_term_cancellation_cleans_owned_tree_and_records_failure(tmp_path):
    import os
    import signal
    import subprocess
    root=tmp_path/'queue';root.mkdir()
    child="import os,signal,time; from pathlib import Path; signal.signal(signal.SIGTERM,signal.SIG_IGN); Path('child.pid').write_text(str(os.getpid())); time.sleep(60)"
    worker="import subprocess,sys,time,os; from pathlib import Path; Path('worker.pid').write_text(str(os.getpid())); subprocess.Popen([sys.executable,'-c',"+repr(child)+"]); time.sleep(60)"
    jobs=[dict(id='nested',command=[sys.executable,'-c',worker],outputs=['not-published'])]
    script="import time; from experiments.leaf_reference.full_refinement_rental import run_jobs; run_jobs("+repr(jobs)+",'.',fingerprint='c'*64,deadline=time.time()+30)"
    env=dict(os.environ,PYTHONPATH=str(Path(__file__).resolve().parents[1]),PYTHONDONTWRITEBYTECODE='1')
    def running(pid):
        result=subprocess.run(['ps','-o','stat=','-p',str(pid)],capture_output=True,text=True)
        return bool(result.stdout.strip()) and not result.stdout.strip().startswith('Z')
    with (root/'supervisor.log').open('w') as log:
        supervisor=subprocess.Popen([sys.executable,'-c',script],cwd=root,env=env,stdout=log,stderr=log)
    try:
        end=time.time()+5
        while time.time()<end and not (root/'child.pid').exists():time.sleep(.02)
        assert (root/'child.pid').exists()
        supervisor.send_signal(signal.SIGTERM)
        assert supervisor.wait(timeout=8)!=0
        assert not running(int((root/'child.pid').read_text())), 'cancelled supervisor left running child'
        assert not running(int((root/'worker.pid').read_text()))
        assert json.loads((root/'state/queue-state.json').read_text())['status']=='failed'
        assert not (root/'state/nested.json').exists()
    finally:
        for name in ('child.pid','worker.pid'):
            if (root/name).exists():
                pid=int((root/name).read_text())
                if running(pid):
                    try:os.kill(pid,signal.SIGKILL)
                    except ProcessLookupError:pass
        if supervisor.poll() is None:supervisor.kill()
        supervisor.wait()
