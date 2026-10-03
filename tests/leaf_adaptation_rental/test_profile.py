"""Generated metadata and tiny CPU tensor tests; never real CUDA/source pixels."""
import copy
import importlib
import json
from pathlib import Path
import pytest


def api():
    try: return importlib.import_module('experiments.leaf_adaptation_rental.profile')
    except ModuleNotFoundError: pytest.fail('bounded profile not implemented')


def fixture(tmp_path):
    from experiments.leaf_refinement.assets import digest
    records=[]
    for f in range(3):
        for source in ('plantvillage','plantseg'):
            for label in ('early_blight','late_blight','leaf_mold'):
                uid=f'{f}-{source}-{label}'
                records.append(dict(image_id=uid,dataset_id=source,label_id=label,group_id=uid,
                    image_sha256=digest(uid),split='train',fold=f,image_path=uid+'.png'))
    authority=dict(schema_version=1,synthetic=True,records=records,labels=['early_blight','late_blight','leaf_mold'],
        source_manifest_sha256='a'*64,fold_map_sha256=digest({r['image_id']:r['fold'] for r in records}))
    resource=dict(started_at=1000,deadline=21000,max_campaign_seconds=20000,fit_seconds=1000,
        evaluation_seconds=300,preservation_seconds=120,cumulative_ceiling='300',observed_spend='34',
        outstanding='20',reserve='120',hourly_rate='1',storage_transfer='0')
    config=dict(execution_authorized=True,device='cuda',resource=resource,image_root=str(tmp_path),
        admission_path=str(tmp_path/'admission.json'),producer_sha256='c'*64,output_root=str(tmp_path/'campaign'))
    return dict(authority=authority,config=config,config_sha256='b'*64,
        encoder_identity={'generated':True},preprocess_identity={'generated':True})


def arm_result():
    return dict(seed=20260926,initialization_sha256='1'*64,anchor_sha256='2'*64,frozen_prefix_sha256='3'*64,
        losses=[1.,.9,.8,.7],step_seconds=[.1,.2,.15],initialization_seconds=1.,
        peak_allocated_bytes=100,peak_reserved_bytes=200,free_before_bytes=1000,free_after_bytes=800,total_bytes=1200)


def seams(monkeypatch,p):
    mod=api(); calls=[]
    monkeypatch.setattr(mod,'preflight',lambda *a,**k:copy.deepcopy(p))
    monkeypatch.setattr(mod.time,'time',lambda:1100.)
    def fake(prepared,batch,arm,deadline):
        calls.append((arm,[r['image_id'] for r in batch])); return arm_result()
    monkeypatch.setattr(mod,'_profile_arm',fake)
    monkeypatch.setattr(mod,'_gpu_info',lambda:dict(name='generated-fake',torch='test',cuda='test'))
    monkeypatch.setattr(mod,'_read_batch',lambda batch,root:(None,.1))
    return mod,calls


@pytest.mark.parametrize('failure',['execute','disabled','cpu','existing'])
def test_refuse_before_gpu_or_model_access(tmp_path,monkeypatch,failure):
    p=fixture(tmp_path); mod,calls=seams(monkeypatch,p); out=tmp_path/'profile.json'
    if failure=='disabled': p['config']['execution_authorized']=False
    if failure=='cpu': p['config']['device']='cpu'
    if failure=='existing': out.write_text('old')
    with pytest.raises(ValueError): mod.run_profile(tmp_path/'config.json','b'*64,out,execute=failure!='execute')
    assert calls==[]
    assert not out.exists() or out.read_text()=='old'


def test_both_profiles_first_fit_batch_and_recomputed_allowance(tmp_path,monkeypatch):
    p=fixture(tmp_path); mod,calls=seams(monkeypatch,p); out=tmp_path/'profile.json'
    receipt=mod.run_profile(tmp_path/'config.json','b'*64,out,execute=True)
    assert receipt==json.loads(out.read_text()) and receipt['passed'] is True
    assert receipt['engineering'] is True and receipt['scientific_fit'] is False
    assert [x[0] for x in calls]==['B','R'] and calls[0][1]==calls[1][1]
    fit_ids={r['image_id'] for r in p['authority']['records'] if r['fold']!=0}
    assert set(calls[0][1])==fit_ids and len(calls[0][1])==12
    assert receipt['warmup_steps']==1 and receipt['timed_steps']==3
    assert receipt['estimate']['sufficient_allowance'] is True
    assert mod.validate_profile(receipt,p,now=1100)==receipt


@pytest.mark.parametrize('bad',['step_nan','step_count','memory','pair','time','partial','changed'])
def test_failure_publishes_no_success(tmp_path,monkeypatch,bad):
    p=fixture(tmp_path); mod,calls=seams(monkeypatch,p); counter=[0]
    def fake(prepared,batch,arm,deadline):
        counter[0]+=1; result=arm_result()
        if bad=='step_nan': result['step_seconds'][0]=float('nan')
        if bad=='step_count': result['step_seconds'].pop()
        if bad=='memory': result['peak_reserved_bytes']=950
        if bad=='pair' and arm=='R': result['initialization_sha256']='4'*64
        if bad=='time': result['step_seconds']=[100.]*3
        if bad=='partial' and arm=='R': raise RuntimeError('generated failure')
        if bad=='changed' and arm=='R': p['config']['producer_sha256']='d'*64
        return result
    monkeypatch.setattr(mod,'_profile_arm',fake)
    out=tmp_path/'profile.json'
    with pytest.raises((ValueError,RuntimeError)): mod.run_profile(tmp_path/'config.json','b'*64,out,execute=True)
    assert not out.exists() and not Path(p['config']['output_root']).exists()


def test_verifier_recomputes_not_trust_passed_or_estimate(tmp_path,monkeypatch):
    p=fixture(tmp_path);mod,_=seams(monkeypatch,p)
    result=mod.run_profile(tmp_path/'config.json','b'*64,tmp_path/'profile.json',execute=True)
    for mutate in ('estimate','batch','recipe','code','config'):
        bad=copy.deepcopy(result)
        if mutate=='estimate': bad['estimate']['six_fit_seconds']=0
        if mutate=='batch': bad['batch_image_ids'][0]='held'
        if mutate=='recipe': bad['recipe']['batch_size']=1
        if mutate=='code': bad['profile_code_sha256']='0'*64
        if mutate=='config': bad['config_sha256']='0'*64
        with pytest.raises(ValueError): mod.validate_profile(bad,p,now=1100)


@pytest.mark.parametrize('arm',['B','R'])
@pytest.mark.parametrize('bad_gradient',[False,True])
def test_discarded_optimizer_steps_with_tiny_cpu_fake_cuda(tmp_path,monkeypatch,arm,bad_gradient):
    """Exercise real autograd/AdamW only on generated tiny CPU tensors."""
    import importlib.util
    import torch
    from experiments.leaf_refinement import assets
    from experiments.leaf_adaptation import model as modeling
    spec=importlib.util.spec_from_file_location('profile_tiny',Path(__file__).parents[1]/'leaf_adaptation/adaptation_fixtures.py')
    tiny=importlib.util.module_from_spec(spec);spec.loader.exec_module(tiny)
    mod=api();p=fixture(tmp_path)
    p['_profile_pixels']=torch.zeros(12,3,280,280)
    monkeypatch.setattr(assets,'load_encoder',lambda _: (tiny.encoder(),p['encoder_identity']))
    original_build=modeling.build_model; built=[]
    def build(*a,**k):
        model=original_build(*a,**k);built.append(model)
        if bad_gradient:
            next(v for v in model.parameters() if v.requires_grad).register_hook(lambda g:g*float('nan'))
        return model
    monkeypatch.setattr(modeling,'build_model',build)
    original_to=torch.Tensor.to
    def to_cpu(self,*args,**kwargs):
        if args and str(args[0])=='cuda': args=('cpu',)+args[1:]
        if str(kwargs.get('device'))=='cuda': kwargs['device']='cpu'
        return original_to(self,*args,**kwargs)
    monkeypatch.setattr(torch.Tensor,'to',to_cpu)
    original_tensor=torch.tensor
    def tensor(*args,**kwargs):
        if kwargs.get('device')=='cuda': kwargs['device']='cpu'
        return original_tensor(*args,**kwargs)
    monkeypatch.setattr(torch,'tensor',tensor)
    cleanups=[]
    monkeypatch.setattr(torch.cuda,'empty_cache',lambda:cleanups.append(True))
    monkeypatch.setattr(torch.cuda,'synchronize',lambda:None)
    monkeypatch.setattr(torch.cuda,'reset_peak_memory_stats',lambda:None)
    monkeypatch.setattr(torch.cuda,'mem_get_info',lambda:(1000,1200))
    monkeypatch.setattr(torch.cuda,'max_memory_allocated',lambda:100)
    monkeypatch.setattr(torch.cuda,'max_memory_reserved',lambda:200)
    steps=[];groups=[];original_optimizer=torch.optim.AdamW
    def optimizer(parameters):
        groups.extend([{k:v for k,v in g.items() if k!='params'} for g in parameters])
        opt=original_optimizer(parameters);step=opt.step
        def counted(*a,**k):steps.append(True);return step(*a,**k)
        opt.step=counted;return opt
    monkeypatch.setattr(torch.optim,'AdamW',optimizer)
    old=torch.get_num_threads();torch.set_num_threads(2)
    try:
        if bad_gradient:
            with pytest.raises(ValueError,match='gradients'):
                mod._profile_arm(p,mod._batch(p),arm,mod.time.time()+60)
            assert not steps
        else:
            result=mod._profile_arm(p,mod._batch(p),arm,mod.time.time()+60)
            mod._arm_valid(result)
            assert len(steps)==4 and len(result['losses'])==4 and len(result['step_seconds'])==3
        assert len(cleanups)==2  # release on success AND failure
        assert [(g['lr'],g['weight_decay']) for g in groups]==[(1e-5,0.),(.001,.0001)]
    finally:torch.set_num_threads(old)
