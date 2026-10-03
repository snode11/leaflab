"""Nested controller fitting uses generated features, never real source pixels."""
import importlib
import importlib.util
from pathlib import Path
import runpy
import hashlib
import json

import pytest


def trainer():
    name='experiments.leaf_reference.challenger_referee_train'
    assert importlib.util.find_spec(name),'referee trainer missing'
    return importlib.import_module(name)


def rows():
    from experiments.leaf_reference.data import LABELS,SOURCES
    return [dict(image_id=f'{s}-{c}-{g}',dataset_id=s,label_id=c,group_id=f'{s}-{c}-{g}',
                 split='train',image_path=f'{s}-{c}-{g}.png',image_sha256=f'{g:064x}',eligibility='leaf')
            for s in SOURCES for c in LABELS for g in range(6)]


def test_nested_plan_exact_coverage_stable_and_disjoint():
    m=trainer();items=rows();plan=m.make_nested_plan(items,seed=20260925)
    assert plan==m.make_nested_plan(list(reversed(items)),seed=20260925)
    assert set(plan['outer_assignments'])=={r['image_id'] for r in items}
    held=[]
    for outer in plan['folds']:
        fit=set(outer['fit_image_ids']);test=set(outer['heldout_image_ids'])
        assert fit.isdisjoint(test) and fit|test==set(plan['outer_assignments'])
        assert set(outer['inner_assignments'])==fit
        innerheld=[]
        for inner in outer['inner_folds']:
            a=set(inner['fit_image_ids']);b=set(inner['heldout_image_ids'])
            assert a.isdisjoint(b) and a|b==fit
            assert set(inner['fit_group_ids']).isdisjoint(inner['heldout_group_ids'])
            innerheld.extend(b)
        assert len(innerheld)==len(set(innerheld))==len(fit)
        held.extend(test)
    assert len(held)==len(set(held))==len(items)


@pytest.mark.parametrize('fault',['validation','duplicate','support','group_crossing'])
def test_nested_plan_refuses_invalid_authority(fault):
    items=rows()
    if fault=='validation':items[0]['split']='validation'
    if fault=='duplicate':items.append(dict(items[0]))
    if fault=='support':items=[r for r in items if int(r['image_id'].rsplit('-',1)[-1])<4]
    if fault=='group_crossing':items[-1]['group_id']=items[0]['group_id']
    with pytest.raises(ValueError):trainer().make_nested_plan(items,seed=20260925)


def fixture(tmp_path):
    import torch
    from experiments.leaf_reference.challenger_features import save_feature_cache
    from experiments.leaf_reference.challenger_train import fit_challenger
    from experiments.leaf_reference.relative_train import _items_sha
    from experiments.leaf_reference.data import LABELS,SOURCES
    items=rows()+[dict(image_id=f'{s}-{c}-val',dataset_id=s,label_id=c,group_id=f'{s}-{c}-val',split='validation',
                      image_path=f'{s}-{c}-val.png',image_sha256='f'*64,eligibility='leaf') for s in SOURCES for c in LABELS]
    for row in items:row['image_sha256']=hashlib.sha256(row['image_id'].encode()).hexdigest()
    rng=torch.Generator().manual_seed(10)
    payload=dict(schema_version=1,method_id='leaf_challenger_features_v1',synthetic=True,labels=list(LABELS),
                 image_size=64,feature_dim=8,encoder_sha256=None,source_manifest_sha256='a'*64,
                 source_items_sha256=_items_sha(items),items=items,overview=torch.randn(len(items),8,generator=rng),
                 regions=torch.randn(len(items),9,8,generator=rng))
    path=tmp_path/'features.pt';save_feature_cache(payload,path)
    fit_challenger(path,tmp_path/'base',epochs=1,gate_epochs=1,synthetic=True)
    return path,tmp_path/'base'/'selected.pt'


def test_actual_nested_fit_twelve_bases_eight_policies_and_reload(tmp_path,monkeypatch):
    import torch
    m=trainer();cache,base=fixture(tmp_path);original=base.read_bytes();base_calls=[];policy_calls=[]
    originalbase=m._train_base;originalpolicy=m._train_policies
    def trackbase(overview,regions,items,config,model_seed,deadline):
        assert all(r['split']=='train' for r in items)
        base_calls.append((set(r['image_id'] for r in items),model_seed))
        return originalbase(overview,regions,items,config,model_seed,deadline)
    def trackpolicy(pack,items,config,policy_seed,deadline):
        assert all(not value.requires_grad for value in pack.values())
        policy_calls.append(set(r['image_id'] for r in items))
        return originalpolicy(pack,items,config,policy_seed,deadline)
    monkeypatch.setattr(m,'_train_base',trackbase);monkeypatch.setattr(m,'_train_policies',trackpolicy)
    out=tmp_path/'nested';receipt=m.run_nested_referee(cache,base,out,synthetic=True,base_epochs=1,policy_epochs=1)
    assert receipt['complete'] and base.read_bytes()==original
    assert len(base_calls)==12 and len(policy_calls)==4  # two controls in each call
    plan=m.make_nested_plan(rows())
    for f,outer in enumerate(plan['folds']):
        test=set(outer['heldout_image_ids'])
        assert all(test.isdisjoint(ids) for ids,_ in base_calls[f*4:(f+1)*4])
        assert test.isdisjoint(policy_calls[f])
        assert [seed for _,seed in base_calls[f*4:(f+1)*4]]==[20260925+100+10*f+i for i in range(3)]+[20260925+f]
    assert policy_calls[-1]==set(plan['outer_assignments'])
    rows_out=[json.loads(line) for line in (out/'nested_predictions.jsonl').read_text().splitlines()]
    assert len(rows_out)==36 and {r['image_id'] for r in rows_out}==set(plan['outer_assignments'])
    assert json.loads((out/'folds.json').read_text())==plan['outer_assignments']
    policies,metadata=m.load_referees(out/'selected.pt',base)
    assert set(policies)=={'confidence','evidence'} and metadata['base_checkpoint_sha256']==hashlib.sha256(original).hexdigest()
    checkpoint=torch.load(out/'selected.pt',weights_only=True)
    assert set(checkpoint)=={'metadata','policy_states'}
    assert sum(value.numel() for state in checkpoint['policy_states'].values() for value in state.values())==44
    assert set(p.name for p in out.iterdir())=={'selected.pt','history.json','nested_predictions.jsonl','folds.json','receipt.json'}
    with pytest.raises(ValueError):m.run_nested_referee(cache,base,out,synthetic=True,base_epochs=1,policy_epochs=1)


def test_nested_real_recipe_and_deadline_refuse_without_outputs(tmp_path):
    m=trainer()
    with pytest.raises(ValueError,match='recipe'):m.run_nested_referee('absent','absent',tmp_path/'out',base_epochs=1)
    with pytest.raises(ValueError,match='seconds'):m.run_nested_referee('absent','absent',tmp_path/'out',max_seconds=0)
    assert not (tmp_path/'out').exists()


def test_batch_weighted_objective_has_global_not_ratio_gradient():
    import torch
    m=trainer()
    assert hasattr(m,'_balanced_nll'),'globally balanced minibatch loss missing'
    logits=torch.tensor([[.8,.1,-.4],[.2,.7,-.1]],requires_grad=True)
    probabilities=logits.softmax(1);truth=torch.tensor([0,2]);weights=torch.tensor([.2,2.8])
    output=dict(probabilities=probabilities,log_probs=logits.log_softmax(1),alpha=torch.full((2,),.5),logit=torch.zeros(2))
    loss=m._balanced_nll(output,truth,weights)
    expected=(-probabilities[range(2),truth].log()*weights).mean()
    assert torch.allclose(loss,expected)
    actual_gradient=torch.autograd.grad(loss,logits,retain_graph=True)[0]
    expected_gradient=torch.autograd.grad(expected,logits)[0]
    assert torch.allclose(actual_gradient,expected_gradient)


def test_outer_heldout_values_and_labels_do_not_change_any_fit(monkeypatch):
    import torch,time
    m=trainer();items=rows();plan=m.make_nested_plan(items);outer=plan['folds'][0]
    x=torch.randn(len(items),8);z=torch.randn(len(items),9,8)
    base=m._train_base;policies=m._train_policies;snapshots=[]
    def capture_base(*args,**kwargs):
        model,history=base(*args,**kwargs)
        snapshots.append({k:v.detach().clone() for k,v in model.state_dict().items()})
        return model,history
    def capture_policies(*args,**kwargs):
        result,history=policies(*args,**kwargs)
        for model in result.values():snapshots.append({k:v.detach().clone() for k,v in model.state_dict().items()})
        return result,history
    monkeypatch.setattr(m,'_train_base',capture_base);monkeypatch.setattr(m,'_train_policies',capture_policies)
    config=dict(m.RECIPE,epochs=1)
    threads=torch.get_num_threads();torch.set_num_threads(2)
    try:
        m._outer_fit(x,z,items,outer,config,dict(policy_epochs=1),time.monotonic()+30)
        first=snapshots[:];snapshots.clear()
        altered=[dict(row) for row in items]
        for index,row in enumerate(altered):
            if row['image_id'] in outer['heldout_image_ids']:
                row['label_id']='late_blight';x[index].fill_(50);z[index].fill_(-50)
        m._outer_fit(x,z,altered,outer,config,dict(policy_epochs=1),time.monotonic()+30)
        assert len(first)==len(snapshots)==6
        assert all(torch.equal(v,b[k]) for a,b in zip(first,snapshots) for k,v in a.items())
    finally:torch.set_num_threads(threads)


@pytest.mark.parametrize('fault',['dtype','recipe','base','labels','training_items','cache_receipt','feature_code'])
def test_policy_loader_refuses_tamper_even_with_rehashed_receipt(tmp_path,fault):
    import torch
    m=trainer();cache,base=fixture(tmp_path);out=tmp_path/'study'
    m.run_nested_referee(cache,base,out,synthetic=True,base_epochs=1,policy_epochs=1)
    checkpoint=out/'selected.pt';payload=torch.load(checkpoint,weights_only=True)
    if fault=='dtype':
        state=payload['policy_states']['confidence'];key=next(iter(state));state[key]=state[key].double()
    if fault=='recipe':payload['metadata']['policy_recipe']['shrinkage']=.5
    if fault=='base':payload['metadata']['base_checkpoint_sha256']='0'*64
    if fault=='labels':payload['metadata']['labels'].reverse()
    if fault=='training_items':payload['metadata']['training_items_sha256']='0'*64
    if fault=='feature_code':payload['metadata']['binding']['code_sha256s']['challenger_features.py']='0'*64
    torch.save(payload,checkpoint)
    receipt=json.loads((out/'receipt.json').read_text());receipt['outputs']['selected.pt']=hashlib.sha256(checkpoint.read_bytes()).hexdigest()
    if fault=='cache_receipt':receipt['cache_sha256']='0'*64
    (out/'receipt.json').write_text(json.dumps(receipt))
    with pytest.raises(ValueError):m.load_referees(checkpoint,base)


def test_midfit_deadline_restores_environment_and_never_publishes(tmp_path,monkeypatch):
    import torch
    m=trainer();cache,base=fixture(tmp_path);rng=torch.get_rng_state().clone();threads=torch.get_num_threads()
    def expired(*_):raise TimeoutError('synthetic deadline')
    monkeypatch.setattr(m,'_train_base',expired)
    with pytest.raises(TimeoutError):m.run_nested_referee(cache,base,tmp_path/'study',synthetic=True,base_epochs=1,policy_epochs=1)
    assert torch.get_num_threads()==threads and torch.equal(torch.get_rng_state(),rng)
    assert not (tmp_path/'study'/'receipt.json').exists()
