"""Generated-only first-look diagnostic; no fitting or real image/model access."""
import importlib
import importlib.util
import json
import math
from pathlib import Path
import runpy
import time
import os
import subprocess
import sys

import pytest


def mod():
    name='experiments.leaf_reference.investigator_inspection_diagnostic'
    assert importlib.util.find_spec(name), 'inspection diagnostic missing'
    return importlib.import_module(name)


def test_module_only_namespace_overlay_uses_imported_dependency_files(tmp_path):
    source,checkpoint=synthetic_inputs(tmp_path)
    original=Path(mod().__file__).resolve()
    overlay=tmp_path/'addon'
    target=overlay/'experiments'/'leaf_reference'/original.name
    target.parent.mkdir(parents=True)
    target.write_bytes(original.read_bytes())
    output=tmp_path/'overlay-output'
    code='''
import json,sys,time
from experiments.leaf_reference import investigator_inspection_diagnostic as diagnostic
assert diagnostic.__file__ == sys.argv[1]
receipt=diagnostic.run_diagnostic(sys.argv[2],sys.argv[3],sys.argv[4],synthetic=True,deadline=time.time()+60)
assert receipt['complete'] and receipt['synthetic']
'''
    env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1',
             PYTHONPATH=os.pathsep.join((str(overlay),str(original.parents[2]))))
    result=subprocess.run([sys.executable,'-c',code,str(target),str(source),str(checkpoint),str(output)],
                          cwd=tmp_path,env=env,text=True,capture_output=True,timeout=90)
    assert result.returncode==0,result.stdout+result.stderr
    import hashlib
    receipt=json.loads((output/'receipt.json').read_text())
    for name,digest in receipt['code_sha256s'].items():
        path=target if name==original.name else original.with_name(name)
        assert hashlib.sha256(path.read_bytes()).hexdigest()==digest


def observation():
    pairs=[]
    from experiments.leaf_reference.investigator import PAIRS
    for i,pair in enumerate(PAIRS):
        probs=[.4,.41,.19] if i==0 else [.39,.31,.30] if i==1 else [.2,.5,.3]
        pairs.append(dict(pair_id=i,region_ids=list(pair),predicted_utility=1. if i==2 else 0.,logits=[math.log(p) for p in probs]))
    return dict(preview_logits=[math.log(p) for p in (.1,.6,.3)],pairs=pairs,learned_pair=2,
                encodings=dict(preview=1,regions=9),image_size=64)


def test_analytic_oracle_is_not_any_correct_bound_or_random_draw():
    m=mod();r=m.pair_metrics(observation(),'early_blight')
    assert r['minimum_ce_oracle_pair']==0 and r['learned_pair']==2
    assert r['metrics']['minimum_ce_oracle_accuracy']==0
    assert r['metrics']['any_correct_pair_upper_bound']==1
    assert r['metrics']['uniform_random_expected_accuracy']==pytest.approx(1/36)
    assert r['metrics']['learned_ce_regret']==pytest.approx(math.log(2))
    assert r['metrics']['any_pair_rescue']==1 and r['rescue_pair_count']==1 and r['harm_pair_count']==0
    assert r['pairs'][0]['ce_reduction']==pytest.approx(math.log(4))
    assert r['pairs'][0]['acquisition_utility']==pytest.approx(math.log(4)-.02)
    assert r['pairs'][0]['probability_l1_shift']==pytest.approx(.6)
    assert r['metrics']['learned_rescue']==0


def test_choice_is_label_free_and_crops_encoded_once_model_unchanged():
    m=mod()
    import torch
    from PIL import Image
    class Tiny(torch.nn.Module):
        def __init__(self):
            super().__init__();self.bn=torch.nn.BatchNorm1d(64);self.calls=[]
        def preview(self,x):
            self.calls.append('preview');assert not self.training
            return dict(state=self.bn(torch.zeros(1,64)),tokens=torch.zeros(1,9,64),logits=torch.tensor([[0.,1.,0.]]))
        def score_actions(self,state,tokens,logits):
            self.calls.append('score');assert self.calls==['preview','score']
            return torch.arange(36.).reshape(1,36)
        def encode_regions(self,x):
            self.calls.append('regions');assert x.shape==(9,3,64,64)
            return torch.zeros(9,64)
        def update(self,state,pairs):
            self.calls.append('update');assert pairs.shape==(36,2,64)
            return dict(state=state,logits=torch.zeros(36,3))
    model=Tiny().train();before={k:v.clone() for k,v in model.state_dict().items()}
    o=m.inspect_image(model,Image.new('RGB',(80,72)),image_size=64,deadline=time.time()+10)
    assert o['learned_pair']==35 and o['encodings']==dict(preview=1,regions=9)
    assert len(o['pairs'])==36 and model.calls==['preview','score','regions','update']
    assert model.training and all(torch.equal(v,model.state_dict()[k]) for k,v in before.items())
    assert m.pair_metrics(o,'early_blight')['learned_pair']==m.pair_metrics(o,'late_blight')['learned_pair']


def test_group_weighted_split_and_class_support():
    m=mod();rows=[]
    for split in ('train','validation'):
        for i,(group,value) in enumerate((('a',1.),('a',1.),('a',1.),('b',0.))):
            rows.append(dict(split=split,dataset_id='plantseg',group_id=group,label_id='early_blight',
                metrics=dict(learned_accuracy=value)))
    report=m.summarize(rows)
    for split in ('train','validation'):
        assert report[split]['images']==4 and report[split]['groups']==2
        assert report[split]['image_weighted']['learned_accuracy']==.75
        assert report[split]['equal_group_weighted']['learned_accuracy']==.5
        assert report[split]['per_class']['early_blight']['images']==4
        assert report[split]['per_class']['leaf_mold']['images']==0


@pytest.mark.parametrize('fault',['nan','missing','duplicate','wrong_choice'])
def test_invalid_pair_outputs_refuse(fault):
    m=mod();o=observation()
    if fault=='nan':o['pairs'][0]['logits'][0]=float('nan')
    if fault=='missing':o['pairs'].pop()
    if fault=='duplicate':o['pairs'][0]['pair_id']=1
    if fault=='wrong_choice':o['learned_pair']=0
    with pytest.raises(ValueError):m.pair_metrics(o,'early_blight')


def synthetic_inputs(root):
    """Synthetic random checkpoint fixture, not a trained/effectiveness result."""
    import torch
    from experiments.leaf_reference import investigator_gpu_train as t
    source=runpy.run_path(str(Path(__file__).with_name('test_investigator_train.py')))['fixture'](root)
    doc=json.loads(source.read_text());model=t.build_investigator_model()
    cfg=t._config(epochs=1,policy_epochs=1,batch_size=6,image_size=64,learning_rate=.001,threads=2,seed=20260924,device='cpu')
    with t._precision_policy(torch.device('cpu')):env=t._environment(torch.device('cpu'))
    meta=dict(schema_version=1,method_id=t.METHOD_ID,architecture=t.ARCHITECTURE,producer_id=t.PRODUCER_ID,
        labels=doc['labels'],stage='selector',complete=True,synthetic=True,seed=20260924,config=cfg,
        source_manifest_sha256=t.base._sha(source),validation_items_sha256=t.base._items_sha([r for r in doc['items'] if r['split']=='validation']),
        encoder_sha256=None,code_sha256s=t.code_hashes(),training_environment=env,selected_epoch=1,
        validation_macro_f1=0.,validation_accuracy=0.)
    path=root/'synthetic.pt';torch.save(dict(metadata=meta,model_state=model.state_dict()),path)
    return source,path


def test_actual_random_model_generated_source_only_complete_receipt(tmp_path):
    m=mod();source,checkpoint=synthetic_inputs(tmp_path)
    before=checkpoint.read_bytes();out=tmp_path/'diagnostic'
    receipt=m.run_diagnostic(source,checkpoint,out,device='cpu',deadline=time.time()+30,synthetic=True)
    assert receipt['complete'] and receipt['synthetic'] is True
    assert set(p.name for p in out.iterdir())=={'pairs.jsonl','summary.json','receipt.json'}
    assert len((out/'pairs.jsonl').read_text().splitlines())==12
    summary=json.loads((out/'summary.json').read_text())
    assert summary['splits']['train']['images']==6 and summary['splits']['validation']['images']==6
    assert checkpoint.read_bytes()==before
    assert set(receipt['outputs'])=={'pairs.jsonl','summary.json'}
    with pytest.raises(ValueError,match='fresh'):m.run_diagnostic(source,checkpoint,out,device='cpu',deadline=time.time()+30,synthetic=True)


@pytest.mark.parametrize('fault',['external','hash','binding','expired'])
def test_preflight_refusal_without_success(tmp_path,fault):
    m=mod();source,checkpoint=synthetic_inputs(tmp_path);doc=json.loads(source.read_text())
    if fault=='external':doc['items'][0]['split']='external';source.write_text(json.dumps(doc))
    if fault=='hash':(tmp_path/doc['items'][0]['image_path']).write_bytes(b'changed')
    if fault=='binding':doc['extra_metadata']='different source bytes';source.write_text(json.dumps(doc))
    with pytest.raises((ValueError,TimeoutError)):
        m.run_diagnostic(source,checkpoint,tmp_path/'bad',device='cpu',deadline=0 if fault=='expired' else time.time()+30,synthetic=True)
    assert not (tmp_path/'bad/receipt.json').exists()


def test_cpu_relocation_keeps_original_source_bytes_and_binding(tmp_path):
    m=mod();source,checkpoint=synthetic_inputs(tmp_path)
    import torch
    from experiments.leaf_reference.investigator_train import _sha
    doc=json.loads(source.read_text());doc['image_root']='/unavailable/remote/source-images'
    source.write_text(json.dumps(doc));original=source.read_bytes()
    state=torch.load(checkpoint,weights_only=True);state['metadata']['source_manifest_sha256']=_sha(source)
    torch.save(state,checkpoint)
    result=m.run_diagnostic(source,checkpoint,tmp_path/'relocated',device='cpu',deadline=time.time()+30,
        synthetic=True,image_root=tmp_path)
    assert result['source_manifest_sha256']==_sha(source) and source.read_bytes()==original
    assert result['original_image_root']=='/unavailable/remote/source-images'
    assert result['resolved_image_root']==str(tmp_path)
    # Changing provenance cannot be legalized by selecting the same alternate pixels.
    doc['image_root']='/different/provenance';source.write_text(json.dumps(doc))
    with pytest.raises(ValueError,match='binding'):
        m.run_diagnostic(source,checkpoint,tmp_path/'changed',device='cpu',deadline=time.time()+30,
            synthetic=True,image_root=tmp_path)


def test_failed_partial_has_no_success_receipt(tmp_path,monkeypatch):
    m=mod();source,checkpoint=synthetic_inputs(tmp_path);calls=[]
    original=m.inspect_image
    def failing(*args,**kwargs):
        calls.append(1)
        if len(calls)==2:raise ValueError('injected nonfinite observation')
        return original(*args,**kwargs)
    monkeypatch.setattr(m,'inspect_image',failing)
    with pytest.raises(ValueError):
        m.run_diagnostic(source,checkpoint,tmp_path/'partial',device='cpu',deadline=time.time()+30,synthetic=True)
    assert len((tmp_path/'partial/pairs.jsonl').read_text().splitlines())==1
    assert not (tmp_path/'partial/receipt.json').exists()


def test_relocation_requires_real_root_and_cpu(tmp_path):
    m=mod();source,checkpoint=synthetic_inputs(tmp_path);link=tmp_path/'linked';link.symlink_to(tmp_path,target_is_directory=True)
    for root,device in ((link,'cpu'),(tmp_path,'cuda')):
        with pytest.raises(ValueError):
            m.run_diagnostic(source,checkpoint,tmp_path/'bad-root',device=device,deadline=time.time()+30,
                synthetic=True,image_root=root)
