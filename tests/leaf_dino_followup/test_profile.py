import copy
import importlib
import importlib.util
from pathlib import Path
import pytest


def api():
    try:return importlib.import_module('experiments.leaf_dino_followup.profile')
    except ModuleNotFoundError:pytest.fail('new bounded followup profile absent')


def setup(tmp_path,monkeypatch):
    spec=importlib.util.spec_from_file_location('old_profile_fixtures',Path(__file__).parents[1]/'leaf_adaptation_rental/test_profile.py')
    fixtures=importlib.util.module_from_spec(spec);spec.loader.exec_module(fixtures)
    p=fixtures.fixture(tmp_path)
    p['config']['resource'].update(profile_seconds=600,prediction_seconds=200,cpu_seconds=120,deadline=100000,max_campaign_seconds=99000)
    mod=api();calls=[]
    monkeypatch.setattr(mod,'preflight',lambda *a,**k:copy.deepcopy(p))
    monkeypatch.setattr(mod,'_context',lambda value:value)
    monkeypatch.setattr(mod.time,'time',lambda:1100.)
    monkeypatch.setattr(mod.compute,'_gpu_info',lambda:dict(name='generated',torch='fake',cuda='fake'))
    monkeypatch.setattr(mod.compute,'_read_batch',lambda *a:(None,.1))
    def arm(*args):calls.append(args[2]);return fixtures.arm_result()
    monkeypatch.setattr(mod.compute,'_profile_arm',arm)
    return mod,p,calls


def test_profile_both_arms_new_full_workload_bound(tmp_path,monkeypatch):
    mod,p,calls=setup(tmp_path,monkeypatch)
    receipt=mod.run_profile(tmp_path/'config.json','b'*64,tmp_path/'profile.json',execute=True)
    assert calls==['B','R'] and receipt['kind']=='leaf_dino_followup_cuda_profile'
    assert len(receipt['estimate']['fit_seconds'])==18 and receipt['scientific_fit'] is False
    assert mod.validate_profile(receipt,p,now=1100)==receipt
    p['config']['resource']['deadline']=15000
    with pytest.raises(ValueError):mod.validate_profile(receipt,p,now=1100)


@pytest.mark.parametrize('bad',['disabled','time','partial','estimate'])
def test_profile_failures_no_success(tmp_path,monkeypatch,bad):
    mod,p,calls=setup(tmp_path,monkeypatch);out=tmp_path/'profile.json'
    if bad=='disabled':p['config']['execution_authorized']=False
    if bad=='time':p['config']['resource']['deadline']=15000
    if bad=='partial':
        def fail(*a):raise RuntimeError('generated arm failure')
        monkeypatch.setattr(mod.compute,'_profile_arm',fail)
    if bad=='estimate':
        original=mod.compute._profile_arm
        def slow(*a):r=original(*a);r['step_seconds']=[1000.]*3;return r
        monkeypatch.setattr(mod.compute,'_profile_arm',slow)
    with pytest.raises((ValueError,RuntimeError)):mod.run_profile(tmp_path/'config.json','b'*64,out,execute=True)
    assert not out.exists()


def test_portable_verification_uses_authenticated_admission_bytes(tmp_path,monkeypatch):
    import hashlib,json
    original_context=api()._context
    mod,p,_=setup(tmp_path,monkeypatch);monkeypatch.setattr(mod,'_context',original_context)
    record=dict(schema_version=1,architecture='dinov2_vits14',source_revision='a'*40,source_files={},
        weights_sha256='c'*64,weights_bytes=123,license='Apache-2.0',source_root='/original/source',weights_path='/original/weights')
    raw=json.dumps(record).encode();path=Path(p['config']['admission_path']);path.write_bytes(raw)
    p['config']['admission_sha256']=hashlib.sha256(raw).hexdigest()
    result=mod.run_profile(tmp_path/'config.json','b'*64,tmp_path/'profile.json',execute=True)
    read=mod.read_bytes
    def unavailable(name,*a,**k):
        if Path(name)==path:raise ValueError('historical remote path unavailable')
        return read(name,*a,**k)
    monkeypatch.setattr(mod,'read_bytes',unavailable)
    assert mod.validate_profile(result,p,now=1100,admission_bytes=raw)==result
    with pytest.raises(ValueError):mod.validate_profile(result,p,now=1100,admission_bytes=raw+b' ')
