"""Generated RGB-only trainer checks; no real source/model acquisition."""
import hashlib
import importlib
import importlib.util
import json
from pathlib import Path

import pytest


def trainer():
    name='experiments.leaf_reference.cross_source_train'
    assert importlib.util.find_spec(name),'pixel trainer missing'
    return importlib.import_module(name)


def fixture(tmp_path):
    from PIL import Image
    from experiments.leaf_reference.data import LABELS,SOURCES
    rows=[]
    for s,source in enumerate(SOURCES):
        for c,label in enumerate(LABELS):
            for group in range(4):
                identity=f'{source}-{label}-{group}';path=tmp_path/f'{identity}.png'
                Image.new('RGB',(72,80),(30+c*60,30+group*30,60+s)).save(path)
                rows.append(dict(image_id=identity,dataset_id=source,label_id=label,group_id=identity,
                                 image_path=path.name,image_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                                 split='train' if group<3 else 'validation',eligibility='leaf'))
    path=tmp_path/'source.json'
    path.write_text(json.dumps(dict(schema_version=1,workflow='automatic_leaf_whole_image_v1',input_kind='whole_image',
                                   source_cohort_sha256='a'*64,synthetic=True,labels=list(LABELS),
                                   image_root=str(tmp_path),items=rows)))
    return path,rows


@pytest.mark.parametrize('arm',['frozen','finetune','supcon','cross_source'])
def test_actual_generated_fold_fit_and_full_state_reload(tmp_path,arm):
    import torch
    m=trainer();source,items=fixture(tmp_path);out=tmp_path/'fit'
    old_threads=torch.get_num_threads();rng=torch.get_rng_state().clone()
    result=m.fit_cross_source(source,None,out,arm=arm,fold=0,synthetic=True,epochs=1,image_size=64,max_seconds=60)
    assert result['complete'] and result['arm']==arm and result['fold']==0
    assert torch.get_num_threads()==old_threads and torch.equal(torch.get_rng_state(),rng)
    model,metadata=m.load_cross_source(out/'selected.pt')
    assert metadata['arm']==arm and metadata['config']['epochs']==1
    predictions=[json.loads(line) for line in (out/'held_predictions.jsonl').read_text().splitlines()]
    from experiments.leaf_reference.challenger_train import make_folds
    folds=make_folds(items,seed=20260926)
    assert {r['image_id'] for r in predictions}=={key for key,fold in folds.items() if fold==0}
    assert all(row['split']=='train' and row['fold']==0 for row in predictions)
    assert all(sum(row['probabilities'])==pytest.approx(1.) for row in predictions)
    assert set(p.name for p in out.iterdir())=={'selected.pt','history.json','held_predictions.jsonl','receipt.json'}
    assert not model.training
    with pytest.raises(ValueError):m.fit_cross_source(source,None,out,arm=arm,synthetic=True,epochs=1,image_size=64)


@pytest.mark.parametrize('kwargs',[{'arm':'other'},{'arm':'frozen','fold':True},
    {'arm':'frozen','fold':3},{'arm':'frozen','max_seconds':0},{'arm':'frozen','device':'mps'},
    {'arm':'frozen','epochs':1}])
def test_bad_controls_refuse_before_output(tmp_path,kwargs):
    with pytest.raises(ValueError):trainer().fit_cross_source('missing',None,tmp_path/'fit',**kwargs)
    assert not (tmp_path/'fit').exists()


def test_final_fit_predicts_validation_only_and_sampler_gets_fit_rows(tmp_path,monkeypatch):
    m=trainer();source,items=fixture(tmp_path)
    from experiments.leaf_reference import cross_source_data as data
    original=data.balanced_batches;seen=[]
    def sampler(rows,**kwargs):
        seen.append([row['image_id'] for row in rows])
        assert all(row['split']=='train' for row in rows)
        return original(rows,**kwargs)
    monkeypatch.setattr(data,'balanced_batches',sampler)
    m.fit_cross_source(source,None,tmp_path/'fit',arm='frozen',synthetic=True,epochs=1,image_size=64,max_seconds=60)
    assert seen==[[r['image_id'] for r in sorted(items,key=lambda r:r['image_id']) if r['split']=='train']]
    rows=[json.loads(line) for line in (tmp_path/'fit'/'held_predictions.jsonl').read_text().splitlines()]
    assert len(rows)==6 and all(r['split']=='validation' and r['fold'] is None for r in rows)


def test_declared_classification_loss_no_double_weighting():
    import torch
    m=trainer();logits=torch.tensor([[2.,0,0],[0,1,0]],requires_grad=True);truth=torch.tensor([0,2])
    outputs=dict(preview_logits=logits,detail_logits=logits+1,embedding=torch.randn(2,128))
    loss=m.batch_loss(outputs,truth,None,None,arm='frozen')
    assert torch.allclose(loss,torch.nn.functional.cross_entropy(logits,truth))


def test_validation_mutations_do_not_change_final_weights(tmp_path):
    import torch
    from PIL import Image
    from experiments.leaf_reference.data import LABELS
    m=trainer();source,_=fixture(tmp_path)
    m.fit_cross_source(source,None,tmp_path/'first',arm='frozen',synthetic=True,epochs=1,image_size=64,max_seconds=60)
    document=json.loads(source.read_text())
    for row in document['items']:
        if row['split']=='validation':
            row['label_id']=LABELS[(LABELS.index(row['label_id'])+1)%3]
            path=tmp_path/row['image_path'];image=Image.open(path).convert('RGB')
            image.putpixel((0,0),(1,2,3));image.save(path)
            row['image_sha256']=hashlib.sha256(path.read_bytes()).hexdigest()
    source.write_text(json.dumps(document))
    m.fit_cross_source(source,None,tmp_path/'second',arm='frozen',synthetic=True,epochs=1,image_size=64,max_seconds=60)
    first,_=m.load_cross_source(tmp_path/'first'/'selected.pt');second,_=m.load_cross_source(tmp_path/'second'/'selected.pt')
    assert all(torch.equal(value,second.state_dict()[name]) for name,value in first.state_dict().items())


def test_arms_receive_same_sampled_batches_and_model_seed(tmp_path):
    m=trainer();source,_=fixture(tmp_path);receipts=[]
    for arm in ('frozen','finetune'):
        receipts.append(m.fit_cross_source(source,None,tmp_path/arm,arm=arm,fold=1,synthetic=True,epochs=1,image_size=64,max_seconds=60))
    assert receipts[0]['batch_schedule_sha256']==receipts[1]['batch_schedule_sha256']
    assert receipts[0]['model_seed']==receipts[1]['model_seed']==20260927
    assert receipts[0]['fit_image_ids']==receipts[1]['fit_image_ids']


@pytest.mark.parametrize('fault',['recipe','state_dtype','labels','fit_overlap','parameter_count'])
def test_loader_authenticates_complete_state_and_recipe(tmp_path,fault):
    import torch
    m=trainer();source,_=fixture(tmp_path);out=tmp_path/'fit'
    m.fit_cross_source(source,None,out,arm='frozen',fold=0,synthetic=True,epochs=1,image_size=64,max_seconds=60)
    checkpoint=out/'selected.pt';payload=torch.load(checkpoint,weights_only=True)
    if fault=='recipe':payload['metadata']['config']['head_lr']=.2
    if fault=='labels':payload['metadata']['labels'].reverse()
    if fault=='fit_overlap':payload['metadata']['fit_image_ids'].append(payload['metadata']['held_image_ids'][0])
    if fault=='parameter_count':payload['metadata']['parameter_count']=-1
    if fault=='state_dtype':
        key=next(iter(payload['model_state']));payload['model_state'][key]=payload['model_state'][key].double()
    torch.save(payload,checkpoint)
    receipt=json.loads((out/'receipt.json').read_text());receipt.update(payload['metadata'])
    digest=hashlib.sha256(checkpoint.read_bytes()).hexdigest()
    receipt['outputs']['selected.pt']=digest;receipt['selected_checkpoint_sha256']=digest
    (out/'receipt.json').write_text(json.dumps(receipt))
    with pytest.raises(ValueError):m.load_cross_source(checkpoint)


def test_nonfinite_gradient_fails_without_success_and_restores_rng(tmp_path,monkeypatch):
    import torch
    m=trainer();source,_=fixture(tmp_path);rng=torch.get_rng_state().clone();threads=torch.get_num_threads()
    class BadGradient(torch.autograd.Function):
        @staticmethod
        def forward(ctx,value):return value.sum()*0+1
        @staticmethod
        def backward(ctx,gradient):return torch.full((12,3),float('nan'))
    monkeypatch.setattr(m,'batch_loss',lambda outputs,*args,**kwargs:BadGradient.apply(outputs['preview_logits']))
    with pytest.raises(ValueError,match='gradient'):
        m.fit_cross_source(source,None,tmp_path/'fit',arm='frozen',fold=0,synthetic=True,epochs=1,image_size=64,max_seconds=60)
    assert not (tmp_path/'fit'/'receipt.json').exists()
    assert torch.get_num_threads()==threads and torch.equal(rng,torch.get_rng_state())


def test_unavailable_cuda_has_no_cpu_fallback(tmp_path,monkeypatch):
    import torch
    monkeypatch.setattr(torch.cuda,'is_available',lambda:False)
    with pytest.raises(ValueError,match='CUDA'):
        trainer().fit_cross_source('missing',None,tmp_path/'fit',arm='frozen',device='cuda')
    assert not (tmp_path/'fit').exists()


def test_changed_pixel_bytes_during_views_refuse_without_success(tmp_path,monkeypatch):
    m=trainer();source,_=fixture(tmp_path)
    from experiments.leaf_reference import cross_source_data as data
    original=data.image_views
    def changed(path,**kwargs):
        result=original(path,**kwargs)
        path.write_bytes(path.read_bytes()+b'changed')
        return result
    monkeypatch.setattr(data,'image_views',changed)
    with pytest.raises(ValueError,match='bytes changed'):
        m.fit_cross_source(source,None,tmp_path/'fit',arm='frozen',fold=0,synthetic=True,epochs=1,image_size=64)
    assert not (tmp_path/'fit'/'receipt.json').exists()


def test_midfit_deadline_preserves_partial_without_receipt(tmp_path,monkeypatch):
    m=trainer();source,_=fixture(tmp_path);calls=0
    def expired(*args):
        nonlocal calls
        calls+=1
        if calls==2:raise TimeoutError('synthetic elapsed')
    monkeypatch.setattr(m,'_check_time',expired)
    with pytest.raises(TimeoutError):
        m.fit_cross_source(source,None,tmp_path/'fit',arm='frozen',fold=0,synthetic=True,epochs=1,image_size=64)
    assert (tmp_path/'fit').is_dir() and not (tmp_path/'fit'/'receipt.json').exists()


def test_campaign_final_seeds_keep_folds_fixed_and_reproduce_base(tmp_path):
    import torch
    m=trainer();source,_=fixture(tmp_path);receipts=[];models=[]
    for index,seed in enumerate((None,20260926,20260927,20260928)):
        kwargs={} if seed is None else dict(seed=seed)
        out=tmp_path/f'seed-{index}'
        receipts.append(m.fit_cross_source(source,None,out,arm='frozen',synthetic=True,epochs=1,image_size=64,max_seconds=60,**kwargs))
        model,meta=m.load_cross_source(out/'selected.pt');models.append(model)
        assert meta['config']['fold_seed']==20260926
    assert len({r['fold_assignments_sha256'] for r in receipts})==1
    assert receipts[0]['batch_schedule_sha256']==receipts[1]['batch_schedule_sha256']
    assert len({r['batch_schedule_sha256'] for r in receipts[1:]})==3
    assert [r['model_seed'] for r in receipts[1:]]==[20260929,20260930,20260931]
    assert all(torch.equal(v,models[1].state_dict()[k]) for k,v in models[0].state_dict().items())


@pytest.mark.parametrize('seed,fold',[(42,None),(True,None),(20260927,0),(20260928,2)])
def test_unapproved_seed_or_repeated_fold_seed_refuses(tmp_path,seed,fold):
    with pytest.raises(ValueError,match='seed'):
        trainer().fit_cross_source('missing',None,tmp_path/'fit',arm='frozen',seed=seed,fold=fold)
