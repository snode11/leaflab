"""Actual generated-image runtime; no real leaves, initializer or CUDA."""
import importlib
import importlib.util
import json
from pathlib import Path
import runpy

import pytest


def runtime():
    name='experiments.leaf_reference.cross_source_runtime'
    assert importlib.util.find_spec(name),'campaign runtime missing'
    return importlib.import_module(name)


@pytest.fixture(scope='module')
def trained(tmp_path_factory):
    root=tmp_path_factory.mktemp('runtime-images')
    fixture=runpy.run_path(str(Path(__file__).with_name('test_cross_source_train.py')))['fixture']
    source,items=fixture(root)
    from experiments.leaf_reference.cross_source_train import fit_cross_source
    fit_cross_source(source,None,root/'fit',arm='frozen',synthetic=True,epochs=1,image_size=64,max_seconds=60)
    return root,source,items,root/'fit'/'selected.pt'


def test_actual_checkpoint_only_benchmark_repeats_scope_and_restoration(trained):
    import torch
    m=runtime();root,_,items,checkpoint=trained;image=root/items[0]['image_path']
    threads=torch.get_num_threads();rng=torch.get_rng_state().clone();before=checkpoint.read_bytes()
    result=m.benchmark_checkpoint(checkpoint,image,repeats=3)
    assert len(result['latency_seconds'])==3 and all(t>0 for t in result['latency_seconds'])
    assert result['view_count']==10 and result['repeats']==3 and result['environment']['device']=='cpu'
    assert result['timing_scope']=='image decode + normalized ten views + full forward'
    assert sum(result['probabilities'])==pytest.approx(1.)
    assert result['checkpoint_bytes']==len(before) and checkpoint.read_bytes()==before
    assert torch.get_num_threads()==threads and torch.equal(torch.get_rng_state(),rng)
    assert len(m.benchmark_checkpoint(checkpoint,image,repeats=1)['latency_seconds'])==1


@pytest.mark.parametrize('repeats',[0,True,1.5,101])
def test_benchmark_bad_repeat_count_refuses(repeats):
    with pytest.raises(ValueError):runtime().benchmark_checkpoint('missing','missing',repeats=repeats)


def test_generated_profile_full_objective_all_arms_train_only(trained,monkeypatch):
    import torch
    m=runtime();root,source,items,_=trained
    from experiments.leaf_reference import cross_source_data as data
    old=data.image_views;seen=[]
    def view(path,**kwargs):
        seen.append(Path(path).name)
        return old(path,**kwargs)
    monkeypatch.setattr(data,'image_views',view)
    rng=torch.get_rng_state().clone();threads=torch.get_num_threads()
    report=m.profile_campaign(source,None,synthetic=True,image_size=64,max_seconds=120)
    assert report['complete'] and set(report['arms'])=={'frozen','finetune','supcon','cross_source'}
    assert len(report['selected_image_ids'])==12 and len(set(report['selected_image_ids']))==12
    assert all(row['finite_gradients'] and row['optimizer_step'] and row['batch_size']==12 for row in report['arms'].values())
    assert set(seen).issubset({row['image_path'] for row in items if row['split']=='train'})
    assert torch.get_num_threads()==threads and torch.equal(torch.get_rng_state(),rng)


def test_profile_bad_deadline_and_unavailable_cuda_refuse(trained,monkeypatch):
    import torch
    m=runtime();_,source,_,_=trained
    with pytest.raises(ValueError):m.profile_campaign(source,None,synthetic=True,image_size=64,max_seconds=0)
    monkeypatch.setattr(torch.cuda,'is_available',lambda:False)
    with pytest.raises(ValueError,match='CUDA'):m.profile_campaign(source,None,synthetic=True,image_size=64,device='cuda')


def target_bundle(trained,tmp_path):
    import hashlib
    from PIL import Image
    from experiments.leaf_reference.data import LABELS
    from experiments.leaf_reference.cross_source_campaign_evaluate import admit_campaign
    root,source,_,_=trained;items=[]
    for s,dataset in enumerate(('plantseg','plantcity','imtiaz')):
        for c,label in enumerate(LABELS):
            identity=f'target-{dataset}-{label}';path=root/f'{identity}.png'
            Image.new('RGB',(72,80),(2+s,3+c,125)).save(path)
            items.append(dict(image_id=identity,dataset_id=dataset,label_id=label,group_id=identity,
                              split='test' if dataset=='plantseg' else 'external',image_path=path.name,
                              image_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),eligibility='leaf'))
    doc=json.loads(source.read_text());doc['items']=items
    heldout=tmp_path/'heldout.json';heldout.write_text(json.dumps(doc))
    return admit_campaign(source,heldout,synthetic=True)


def test_native_target_prediction_complete_and_verified(trained,tmp_path):
    m=runtime();assert hasattr(m,'predict_checkpoint'),'native prediction missing'
    bundle=target_bundle(trained,tmp_path);root,_,_,checkpoint=trained;out=tmp_path/'target.jsonl'
    receipt=m.predict_checkpoint(checkpoint,bundle,root,out,max_seconds=60)
    assert receipt['complete'] and receipt['target_items_sha256']==bundle['target_items_sha256']
    assert m.verify_prediction(out,checkpoint,items=bundle)==receipt
    rows=[json.loads(line) for line in out.read_text().splitlines()]
    assert len(rows)==len(bundle['items']) and {r['image_id'] for r in rows}=={r['image_id'] for r in bundle['items']}
    assert all(r['seed']==20260926 and r['arm']=='frozen' and sum(r['probabilities'])==pytest.approx(1.) for r in rows)
    assert Path(str(out)+'.receipt.json').is_file()
    with pytest.raises(ValueError):m.predict_checkpoint(checkpoint,bundle,root,out,max_seconds=60)


def test_prediction_bad_source_binding_before_publication(trained,tmp_path):
    m=runtime();assert hasattr(m,'predict_checkpoint'),'native prediction missing'
    bundle=target_bundle(trained,tmp_path);bundle['source_manifest_sha256']='b'*64
    with pytest.raises(ValueError):m.predict_checkpoint(trained[3],bundle,trained[0],tmp_path/'out.jsonl',max_seconds=60)
    assert not (tmp_path/'out.jsonl').exists()


def test_rehashed_prediction_truth_change_still_refuses(trained,tmp_path):
    import hashlib
    m=runtime();assert hasattr(m,'predict_checkpoint'),'native prediction missing'
    bundle=target_bundle(trained,tmp_path);out=tmp_path/'out.jsonl'
    m.predict_checkpoint(trained[3],bundle,trained[0],out,max_seconds=60)
    rows=[json.loads(line) for line in out.read_text().splitlines()];rows[0]['label_id']='invalid'
    out.write_text(''.join(json.dumps(row)+'\n' for row in rows))
    side=Path(str(out)+'.receipt.json');receipt=json.loads(side.read_text())
    receipt['output_sha256']=hashlib.sha256(out.read_bytes()).hexdigest();side.write_text(json.dumps(receipt))
    with pytest.raises(ValueError):m.verify_prediction(out,trained[3],items=bundle)


def test_cpu_cli_uses_checkpoint_without_initializer(trained):
    import os,subprocess,sys
    m=runtime();root,_,items,checkpoint=trained
    result=subprocess.run([sys.executable,'-m',m.__name__,'image','--checkpoint',str(checkpoint),'--image',str(root/items[0]['image_path'])],
                          capture_output=True,text=True,env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1'),timeout=30)
    assert result.returncode==0,result.stderr
    assert json.loads(result.stdout)['repeats']==1


def test_prediction_verification_never_constructs_model(trained,tmp_path,monkeypatch):
    m=runtime();bundle=target_bundle(trained,tmp_path);out=tmp_path/'out.jsonl'
    m.predict_checkpoint(trained[3],bundle,trained[0],out,max_seconds=60)
    def forbidden(*args,**kwargs):raise AssertionError('metadata verification constructed a model')
    monkeypatch.setattr(m,'load_cross_source',forbidden)
    assert m.verify_prediction(out,trained[3],items=bundle)['complete']


def test_prediction_failure_retains_partial_without_success(trained,tmp_path,monkeypatch):
    m=runtime();bundle=target_bundle(trained,tmp_path);out=tmp_path/'out.jsonl';original=m._views;calls=0
    def fail(*args,**kwargs):
        nonlocal calls
        calls+=1
        if calls==2:raise TimeoutError('synthetic deadline')
        return original(*args,**kwargs)
    monkeypatch.setattr(m,'_views',fail)
    with pytest.raises(TimeoutError):m.predict_checkpoint(trained[3],bundle,trained[0],out,max_seconds=60)
    assert len(out.read_text().splitlines())==1 and not Path(str(out)+'.receipt.json').exists()


@pytest.mark.parametrize('fault',['duplicate','probabilities','seed'])
def test_rehashed_bad_prediction_rows_refuse(trained,tmp_path,fault):
    import hashlib
    m=runtime();bundle=target_bundle(trained,tmp_path);out=tmp_path/'out.jsonl'
    m.predict_checkpoint(trained[3],bundle,trained[0],out,max_seconds=60)
    rows=[json.loads(line) for line in out.read_text().splitlines()]
    if fault=='duplicate':rows[-1]=rows[0]
    if fault=='probabilities':rows[0]['probabilities']=[.8,.8,.8]
    if fault=='seed':rows[0]['seed']=20260928
    out.write_text(''.join(json.dumps(row)+'\n' for row in rows))
    side=Path(str(out)+'.receipt.json');receipt=json.loads(side.read_text())
    receipt['output_sha256']=hashlib.sha256(out.read_bytes()).hexdigest();side.write_text(json.dumps(receipt))
    with pytest.raises(ValueError):m.verify_prediction(out,trained[3],items=bundle)


def test_profile_midstep_failure_restores_global_state(trained,monkeypatch):
    import torch
    m=runtime();_,source,_,_=trained;rng=torch.get_rng_state().clone();threads=torch.get_num_threads()
    def invalid(*args,**kwargs):return torch.tensor(float('nan'),requires_grad=True)
    monkeypatch.setattr(m,'batch_loss',invalid)
    with pytest.raises(ValueError,match='profile loss'):m.profile_campaign(source,None,synthetic=True,image_size=64)
    assert torch.get_num_threads()==threads and torch.equal(torch.get_rng_state(),rng)


def test_environment_records_producing_dependency_versions():
    import torch
    from importlib.metadata import version
    result=runtime()._environment(torch.device('cpu'))
    for name in ('torchvision','Pillow','numpy'):
        assert result[name]==version(name)
