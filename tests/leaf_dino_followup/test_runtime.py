"""Generated full queue, no tensor/model/image/network operations."""
import json
from pathlib import Path
import tarfile

import pytest

from experiments.leaf_dino_followup import campaign, protocol

from tests.leaf_dino_followup._support.runtime import cpu_worker, prepared, put, run, worker


def test_generated_complete_queue_export_and_streamed_backup(tmp_path,monkeypatch):
    p,result,calls=run(tmp_path)
    assert calls==list(protocol.jobs()) and result['complete'] is True
    root=Path(p['config']['output_root'])
    progress=json.loads((root/'status.json').read_bytes())
    assert progress['state']=='complete' and progress['completed_jobs']==24 and progress['current_job'] is None
    from experiments.leaf_dino_followup.export import export_campaign
    from experiments.leaf_dino_followup.backup import verify_backup
    archive=tmp_path/'selected.tar.gz';receipt=export_campaign(root,archive)
    receipt_path=tmp_path/'export_receipt.json';put(receipt_path,receipt)
    monkeypatch.setattr(tarfile.TarFile,'extractall',lambda *a,**k:pytest.fail('extraction forbidden'))
    verified=verify_backup(archive,receipt_path,root/'complete.json',expected_sha256=receipt['sha256'])
    assert verified['checkpoints']==18 and verified['comparison_streams']==6
    assert verified['verified'] and not verified['models_loaded'] and not verified['full_extraction']
    assert sum(n.endswith('/adapted.pt') for n in receipt['members'])==18
    assert not any(n.startswith('inputs/retained/history/') and n.endswith('.pt') for n in receipt['members'])
    with pytest.raises(ValueError,match='fresh'):
        campaign.execute_campaign(p,execute=True,profile_path=tmp_path/'profile.json',
            profile_sha256=campaign.file_sha(tmp_path/'profile.json'),worker=worker,cpu_worker=cpu_worker,now=lambda:1002)


@pytest.mark.parametrize('bad',['disabled','profile','deadline','worker','pair','preserved'])
def test_queue_fail_closed(tmp_path,bad):
    p,path,pin=prepared(tmp_path);root=Path(p['config']['output_root'])
    if bad=='disabled':p['config']['execution_authorized']=False
    if bad=='profile':pin='0'*64
    def failed(job,directory,c):
        if bad=='worker':raise ValueError('generated failure')
        worker(job,directory,c)
        if bad=='preserved':(root/'inputs/config.json').write_bytes(b'{}')
        if bad=='pair' and job['arm']=='R':
            r=json.loads((directory/'receipt.json').read_bytes());r['initialization_sha256']='0'*64;put(directory/'receipt.json',r)
    with pytest.raises(ValueError):
        campaign.execute_campaign(p,execute=True,profile_path=path,profile_sha256=pin,
            worker=failed,cpu_worker=cpu_worker,now=lambda:99999 if bad=='deadline' else 1002)
    assert not (root/'complete.json').exists()
    if root.exists():assert json.loads((root/'status.json').read_bytes())['state']=='failed'


def test_public_check_and_worker_without_owner_are_metadata_only(tmp_path,monkeypatch,capsys):
    from experiments.leaf_dino_followup import runner
    p,_,_=prepared(tmp_path);monkeypatch.setattr(runner.time,'time',lambda:1002)
    args=['--config',p['config_path'],'--config-sha256',p['config_sha256']]
    assert runner.main(['check',*args])==0
    result=json.loads(capsys.readouterr().out)
    assert result['fits']==18 and result['comparison_streams']==6 and not result['output_created']
    with pytest.raises((ValueError,OSError)):runner.main(['worker-job',*args,'--job',protocol.jobs()[0]['id'],'--execute'])


def test_transitive_source_closure_and_no_optional_imports():
    names=campaign.code_names()
    assert {'experiments/leaf_adaptation/campaign.py','experiments/leaf_adaptation_rental/profile.py',
        'experiments/leaf_adaptation_rental/operator.py','experiments/leaf_reference/evaluate.py'}<=names
    import subprocess,sys
    code="import sys; from experiments.leaf_dino_followup import runner,backup,operator; assert not ({'torch','PIL','numpy','transformers'} & set(sys.modules))"
    done=subprocess.run([sys.executable,'-B','-c',code],capture_output=True,text=True)
    assert done.returncode==0,done.stderr


def test_public_export_runs_in_bounded_original_preservation_window(tmp_path,monkeypatch,capsys):
    from experiments.leaf_dino_followup import runner
    p,path,pin=prepared(tmp_path);root=Path(p['config']['output_root']);calls=[]
    monkeypatch.setattr(runner.time,'time',lambda:1002)
    def executed(*a,**k):root.mkdir()
    monkeypatch.setattr(campaign,'execute_campaign',executed)
    def bounded(command,log,seconds):
        calls.append((command,seconds));put(root/'export_receipt.json',{'fixture':True})
    monkeypatch.setattr(runner,'supervise',bounded)
    assert runner.main(['run','--config',p['config_path'],'--config-sha256',p['config_sha256'],
        '--profile',str(path),'--profile-sha256',pin,'--execute'])==0
    assert len(calls)==1 and calls[0][1]<=p['config']['resource']['preservation_seconds']
    assert 'experiments.leaf_dino_followup.export' in calls[0][0]
