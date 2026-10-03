"""Generated feature tensors only: no source pixels, encoder or acquisition."""
import hashlib
import importlib
import importlib.util
import json
from pathlib import Path

import pytest


def trainer():
    name='experiments.leaf_reference.challenger_train'
    assert importlib.util.find_spec(name), 'challenger trainer missing'
    return importlib.import_module(name)


def items():
    from experiments.leaf_reference.data import LABELS,SOURCES
    return [dict(image_id=f'{s}-{c}-{g}-{j}',dataset_id=s,label_id=c,
                 group_id=f'{s}-{c}-{g}',split='train' if g<3 else 'validation',
                 image_path=f'{s}-{c}-{g}-{j}.png',
                 image_sha256=hashlib.sha256(f'{s}-{c}-{g}-{j}'.encode()).hexdigest(),eligibility='leaf')
            for s in SOURCES for c in LABELS for g in range(4) for j in range(2)]


def test_folds_stable_group_atomic_complete_and_no_validation():
    m=trainer();rows=items();folds=m.make_folds(rows,seed=123)
    assert folds==m.make_folds(list(reversed(rows)),seed=123)
    assert set(folds)=={r['image_id'] for r in rows if r['split']=='train'}
    assert set(folds.values())=={0,1,2}
    for fold in range(3):
        held=[r for r in rows if folds.get(r['image_id'])==fold]
        fit=[r for r in rows if r['split']=='train' and folds[r['image_id']]!=fold]
        assert set(r['group_id'] for r in held).isdisjoint(r['group_id'] for r in fit)
        assert len({(r['dataset_id'],r['label_id']) for r in held})==6
        assert len({(r['dataset_id'],r['label_id']) for r in fit})==6


def test_insufficient_group_support_refuses_in_sample_fallback():
    rows=[r for r in items() if not r['group_id'].endswith('-2')]
    with pytest.raises(ValueError,match='group|fold|support'):trainer().make_folds(rows,seed=1)


def test_group_cannot_cross_train_validation():
    rows=items();rows[-1]['group_id']=rows[0]['group_id']
    with pytest.raises(ValueError,match='group'):trainer().make_folds(rows,seed=1)


def test_gain_target_detached_exact_and_no_truth_in_features():
    import torch
    m=trainer()
    outputs=dict(preview_logits=torch.tensor([[3.,0,0],[3,0,0],[0,3,0]],requires_grad=True),
                 fusion_probs=torch.tensor([[.1,.8,.1],[.1,.8,.1],[.1,.8,.1]],requires_grad=True),
                 gate_features=torch.randn(3,12,requires_grad=True))
    features,targets=m.gate_examples(outputs,torch.tensor([1,0,1]))
    assert targets.tolist()==[1.,-1.,0.]
    assert not features.requires_grad and not targets.requires_grad
    other,_=m.gate_examples(outputs,torch.tensor([0,1,2]))
    assert torch.equal(features,other)


def cache(tmp_path):
    import torch
    from experiments.leaf_reference.challenger_features import save_feature_cache
    from experiments.leaf_reference.data import LABELS
    from experiments.leaf_reference.relative_train import _items_sha
    rows=items();generator=torch.Generator().manual_seed(9)
    payload=dict(schema_version=1,method_id='leaf_challenger_features_v1',synthetic=True,
                 labels=list(LABELS),image_size=224,feature_dim=576,encoder_sha256=None,
                 source_manifest_sha256='a'*64,source_items_sha256=_items_sha(rows),items=rows,
                 overview=torch.randn(len(rows),576,generator=generator),
                 regions=torch.randn(len(rows),9,576,generator=generator))
    path=tmp_path/'features.pt';save_feature_cache(payload,path)
    return path


def test_generated_fit_reload_oof_complete_and_heads_only(tmp_path):
    m=trainer();path=cache(tmp_path);before=path.read_bytes();out=tmp_path/'fit'
    result=m.fit_challenger(path,out,epochs=1,gate_epochs=1,synthetic=True)
    model,metadata=m.load_challenger(out/'selected.pt')
    assert result['complete'] and metadata['synthetic']
    assert path.read_bytes()==before
    assert metadata['cache_sha256']==hashlib.sha256(before).hexdigest()
    assert metadata['parameter_count']==sum(p.numel() for p in model.parameters())
    audit=[json.loads(line) for line in (out/'oof.jsonl').read_text().splitlines()]
    expected={r['image_id'] for r in items() if r['split']=='train'}
    assert {r['image_id'] for r in audit}==expected and len(audit)==len(expected)
    for row in audit:
        assert row['split']=='train' and row['fold'] in range(3)
        assert row['target']==int(row['fusion_correct'])-int(row['preview_correct'])
    assert set(p.name for p in out.iterdir())=={'selected.pt','history.json','oof.jsonl','receipt.json'}
    import torch
    state=torch.load(out/'selected.pt',map_location='cpu',weights_only=True)
    assert set(state)=={'schema_version','method_id','metadata','state_dict'}
    with pytest.raises(ValueError,match='fresh|existing|overwrite'):
        m.fit_challenger(path,out,epochs=1,gate_epochs=1,synthetic=True)


@pytest.mark.parametrize('fault',['labels','code','nonfinite','source','dtype','feature_dim'])
def test_checkpoint_binding_and_state_tamper_refused(tmp_path,fault):
    import torch
    m=trainer();path=cache(tmp_path);out=tmp_path/'fit'
    m.fit_challenger(path,out,epochs=1,gate_epochs=1,synthetic=True)
    checkpoint=out/'selected.pt';payload=torch.load(checkpoint,weights_only=True)
    if fault=='labels':payload['metadata']['labels'].reverse()
    if fault=='code':payload['metadata']['code_sha256s']['challenger_train.py']='0'*64
    if fault=='source':payload['metadata']['source_manifest_sha256']='invalid'
    if fault=='nonfinite':next(iter(payload['state_dict'].values())).view(-1)[0]=float('nan')
    if fault=='dtype':
        key=next(iter(payload['state_dict']));payload['state_dict'][key]=payload['state_dict'][key].double()
    if fault=='feature_dim':payload['metadata']['feature_dim']=99
    torch.save(payload,checkpoint)
    receipt=json.loads((out/'receipt.json').read_text())
    receipt['outputs']['selected.pt']=hashlib.sha256(checkpoint.read_bytes()).hexdigest()
    (out/'receipt.json').write_text(json.dumps(receipt))
    with pytest.raises(ValueError):m.load_challenger(checkpoint)


def test_deadline_and_invalid_real_recipe_fail_before_output(tmp_path):
    m=trainer()
    with pytest.raises(ValueError,match='seconds|deadline'):
        m.fit_challenger(tmp_path/'absent',tmp_path/'fit',max_seconds=0,synthetic=True)
    with pytest.raises(ValueError,match='recipe'):
        m.fit_challenger(tmp_path/'absent',tmp_path/'fit',epochs=1)
    assert not (tmp_path/'fit').exists()


def test_validation_features_and_labels_cannot_change_fitted_heads(tmp_path):
    import torch
    from experiments.leaf_reference.challenger_features import load_feature_cache,save_feature_cache
    from experiments.leaf_reference.relative_train import _items_sha
    from experiments.leaf_reference.data import LABELS
    m=trainer();path=cache(tmp_path)
    m.fit_challenger(path,tmp_path/'first',epochs=1,gate_epochs=1,synthetic=True)
    payload,_=load_feature_cache(path,synthetic=True)
    for index,row in enumerate(payload['items']):
        if row['split']=='validation':
            row['label_id']=LABELS[(LABELS.index(row['label_id'])+1)%3]
            payload['overview'][index].fill_(100)
            payload['regions'][index].fill_(-100)
    payload['source_items_sha256']=_items_sha(payload['items'])
    changed=tmp_path/'changed.pt';save_feature_cache(payload,changed)
    m.fit_challenger(changed,tmp_path/'second',epochs=1,gate_epochs=1,synthetic=True)
    first,_=m.load_challenger(tmp_path/'first'/'selected.pt')
    second,_=m.load_challenger(tmp_path/'second'/'selected.pt')
    assert all(torch.equal(value,second.state_dict()[key]) for key,value in first.state_dict().items())
    assert (tmp_path/'first'/'oof.jsonl').read_bytes()==(tmp_path/'second'/'oof.jsonl').read_bytes()


def test_gate_training_preserves_base_and_detaches_features():
    import torch,time
    from experiments.leaf_reference.challenger import build_challenger
    m=trainer();model=build_challenger(feature_dim=4,hidden_dim=8)
    base=[p.detach().clone() for p in model.base_parameters()]
    features=torch.randn(6,12,requires_grad=True)
    m._fit_gate(model,features,torch.tensor([1.,0,-1,0,1,-1]),dict(m.RECIPE,gate_epochs=1),time.monotonic()+10)
    assert all(torch.equal(a,b) and b.grad is None for a,b in zip(base,model.base_parameters()))
    assert features.grad is None


def test_changed_cache_during_fit_never_publishes_success(tmp_path,monkeypatch):
    m=trainer();path=cache(tmp_path);original=m._fit_gate
    def change(*args,**kwargs):
        result=original(*args,**kwargs)
        path.write_bytes(path.read_bytes()+b'changed')
        return result
    monkeypatch.setattr(m,'_fit_gate',change)
    with pytest.raises(ValueError):m.fit_challenger(path,tmp_path/'fit',epochs=1,gate_epochs=1,synthetic=True)
    assert not (tmp_path/'fit'/'receipt.json').exists()


def test_actual_fold_fit_membership_and_detached_oof_gate_inputs(tmp_path,monkeypatch):
    m=trainer();path=cache(tmp_path);base=m._fit_base;gate=m._fit_gate;fitted=[];gate_seen=[]
    def observe_base(model,overview,regions,rows,config,deadline):
        fitted.append(rows)
        return base(model,overview,regions,rows,config,deadline)
    def observe_gate(model,features,targets,config,deadline):
        assert not features.requires_grad and not targets.requires_grad
        assert features.shape==(36,12) and targets.shape==(36,)
        gate_seen.append(True)
        return gate(model,features,targets,config,deadline)
    monkeypatch.setattr(m,'_fit_base',observe_base);monkeypatch.setattr(m,'_fit_gate',observe_gate)
    m.fit_challenger(path,tmp_path/'fit',epochs=1,gate_epochs=1,synthetic=True)
    audit=[json.loads(line) for line in (tmp_path/'fit'/'oof.jsonl').read_text().splitlines()]
    assert len(fitted)==4 and gate_seen==[True]
    for fold in range(3):
        held={r['group_id'] for r in audit if r['fold']==fold}
        assert held.isdisjoint(r['group_id'] for r in fitted[fold])
    assert len(fitted[-1])==36 and all(r['split']=='train' for group in fitted for r in group)


def test_mid_fit_deadline_restores_threads_without_success(tmp_path,monkeypatch):
    import torch
    m=trainer();path=cache(tmp_path);calls=0;threads=torch.get_num_threads();rng=torch.get_rng_state().clone()
    def expire(_):
        nonlocal calls
        calls+=1
        if calls==4:raise TimeoutError('synthetic deadline')
    monkeypatch.setattr(m,'_check_time',expire)
    with pytest.raises(TimeoutError):m.fit_challenger(path,tmp_path/'fit',epochs=1,gate_epochs=1,synthetic=True)
    assert torch.get_num_threads()==threads and torch.equal(torch.get_rng_state(),rng)
    assert not (tmp_path/'fit'/'receipt.json').exists()
