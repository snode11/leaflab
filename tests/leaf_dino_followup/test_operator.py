"""Control-plane only; never launches a rental/model worker."""
import importlib
import json
from pathlib import Path
import pytest


def api():return importlib.import_module('experiments.leaf_dino_followup.operator')


def test_reuses_accepted_linux_tree_primitives_without_mutation():
    from experiments.leaf_adaptation_rental import operator as old
    m=api()
    assert m.OwnedTree is old.OwnedTree and m.run_phase is old.run_phase
    assert m.detach is old.detach and m.enable_subreaper is old.enable_subreaper


def test_commands_use_fixed_followup_modules_and_profile_binding(tmp_path):
    m=api();record=dict(config_path='/tmp/c.json',config_sha256='a'*64,python='/python',
        profile_path=None,profile_sha256=None)
    commands=m.commands(record,tmp_path)
    assert 'experiments.leaf_dino_followup.profile' in commands['profile']
    assert 'experiments.leaf_dino_followup.runner' in commands['campaign']
    assert '--profile' in commands['campaign'] and '--profile-sha256' in commands['campaign']
    assert '--execute' in commands['profile'] and '--execute' in commands['campaign']


def test_status_requires_exact_token_and_never_retries(tmp_path,monkeypatch):
    m=api();(tmp_path/'launch.json').write_text(json.dumps({'token':'test-token'}))
    monkeypatch.setattr(m,'old_status',lambda root:{'state':'uncertain','complete':False,'retry_allowed':False})
    with pytest.raises(ValueError):m.status(tmp_path,token='wrong')
    assert m.status(tmp_path,token='test-token')['retry_allowed'] is False


def test_launch_refuses_without_execute_before_detach(tmp_path,monkeypatch):
    m=api();monkeypatch.setattr(m,'require_linux',lambda:None)
    monkeypatch.setattr(m,'detach',lambda *a:pytest.fail('must not spawn'))
    with pytest.raises(ValueError):m.launch(tmp_path/'c.json','a'*64,tmp_path/'launch',token='t',execute=False)


def test_persistent_claim_blocks_second_launch_before_profile(tmp_path,monkeypatch):
    import importlib.util
    path=Path(__file__).with_name('test_runtime.py')
    spec=importlib.util.spec_from_file_location('operator_fixture',path)
    helpers=importlib.util.module_from_spec(spec);spec.loader.exec_module(helpers)
    p,_,_=helpers.prepared(tmp_path);m=api();records=[]
    monkeypatch.setattr(m,'require_linux',lambda:None)
    monkeypatch.setattr(m,'check_disk',lambda *a:None)
    monkeypatch.setattr(m.time,'time',lambda:1002)
    def detached(root,record,command):records.append(record);return {'complete':False,'state':'launched'}
    monkeypatch.setattr(m,'detach',detached)
    result=m.launch(Path(p['config_path']),p['config_sha256'],tmp_path/'launch',token='test',execute=True)
    assert not result['complete'] and len(records)==1
    assert records[0]['original_started_at']==1000
    with pytest.raises(ValueError,match='claimed'):
        m.launch(Path(p['config_path']),p['config_sha256'],tmp_path/'second-launch',token='other',execute=True)
    assert len(records)==1 and not Path(p['config']['output_root']).exists()


def test_supervisor_preserves_failed_state_until_owned_cleanup(tmp_path,monkeypatch):
    import os
    m=api();lock=os.open(tmp_path/'.lock',os.O_CREAT|os.O_RDWR,0o600)
    reader,writer=os.pipe();os.write(writer,b'1');os.close(writer)
    (tmp_path/'launch.json').write_text(json.dumps(dict(pid=os.getpid(),pid_starttime=99,
        config_sha256='a'*64,operator_sha256s={'fixture':'b'*64},token='test')))
    monkeypatch.setattr(m,'require_linux',lambda:None)
    monkeypatch.setattr(m,'enable_subreaper',lambda:None)
    read=Path.read_text
    monkeypatch.setattr(Path,'read_text',lambda p,*a,**k:'fixture' if str(p)=='/proc/self/stat' else read(p,*a,**k))
    monkeypatch.setattr(m,'parse_proc_stat',lambda raw:(0,99,'S'))
    monkeypatch.setattr(m.signal,'signal',lambda *a:None)
    monkeypatch.setattr(m.time,'sleep',lambda *_:None)
    states=[];cleanup=[]
    class Tree:
        def __init__(self,pid):assert pid==os.getpid()
        def cleanup(self,seconds):cleanup.append(seconds);return len(cleanup)>1
    monkeypatch.setattr(m,'OwnedTree',Tree)
    def fail(*a):raise m.OperatorStop('deadline')
    monkeypatch.setattr(m,'execute_steps',fail)
    status=m._status
    def tracked(root,value):states.append(value['state']);status(root,value)
    monkeypatch.setattr(m,'_status',tracked)
    assert m.supervise_launch(tmp_path,lock,reader)==124
    assert states==['cleanup_pending','deadline'] and len(cleanup)==2
    final=json.loads((tmp_path/'exit.json').read_bytes())
    assert not final['complete'] and final['token']=='test'


@pytest.mark.parametrize('bad',[None,'checksum','unsafe_identity'])
def test_completed_archive_uses_separate_large_bound_not_checkpoint_limit(tmp_path,monkeypatch,bad):
    from experiments.leaf_dino_followup import campaign,profile
    m=api();output=tmp_path/'run';output.mkdir();profile_path=tmp_path/'profile.json';profile_path.write_text('{}')
    (output/'complete.json').write_text(json.dumps({'complete':True,'config_sha256':'a'*64}))
    (output/'export_receipt.json').write_text(json.dumps({'sha256':'b'*64}))
    record=dict(profile_path=str(profile_path),profile_sha256='c'*64,config_sha256='a'*64,
        absolute_deadline=10000,commands={'campaign':['generated-only']})
    # Resource arithmetic and file-size paths are real; process/model work is not.
    import importlib.util
    spec=importlib.util.spec_from_file_location('archive_bound_resources',Path(__file__).with_name('test_runner.py'))
    helper=importlib.util.module_from_spec(spec);spec.loader.exec_module(helper)
    p={'config':{'resource':helper.resource(),'output_root':str(output)}}
    monkeypatch.setattr(m,'reload',lambda *a:p);monkeypatch.setattr(m,'check_disk',lambda *a:None)
    monkeypatch.setattr(m.time,'time',lambda:1002);monkeypatch.setattr(m.time,'monotonic',lambda:1002)
    monkeypatch.setattr(profile,'validate_profile',lambda *a,**k:None)
    monkeypatch.setattr(m,'run_phase',lambda *a:None)
    observed=[]
    def bounded(path,*,maximum=512*2**20):
        if Path(path).name=='selected.tar.gz':
            observed.append(maximum)
            if maximum<1500*2**20:raise ValueError('bounded regular artifact required')
            if bad=='unsafe_identity':raise ValueError('artifact changed during hashing')
            return ('d' if bad=='checksum' else 'b')*64,1500*2**20
        return 'c'*64,2
    monkeypatch.setattr(campaign,'file_info',bounded)
    if bad is None:
        result=m.execute_steps(tmp_path,record,object(),lambda:False)
        assert result['complete'] is True
    else:
        with pytest.raises(ValueError,match='conflict' if bad=='checksum' else 'changed'):
            m.execute_steps(tmp_path,record,object(),lambda:False)
    assert observed==[10*2**30]
    # The ordinary checkpoint default must remain unchanged.
    with pytest.raises(ValueError):campaign.file_sha(output/'selected.tar.gz')
