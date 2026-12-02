"""Fake generator/loader only; CPU orchestration and generated image files."""
import importlib
import json
import sys
import types
from pathlib import Path

import pytest

from tests.leaf_reference._support.investigator_evaluate import BOXES, canonical, sha, trace
from tests.leaf_reference._support.investigator_gpu_evaluate import authority


def module():return importlib.import_module('experiments.leaf_reference.investigator_gpu_predict')


def setup(tmp_path,monkeypatch):
    from experiments.leaf_reference.investigator_gpu_train import _precision_policy
    paths=authority(tmp_path);calls=[]
    metadata=dict(schema_version=1,method_id='leaf_investigator_v1',producer_id='leaf_investigator_gpu_v1',
        labels=['early_blight','late_blight','leaf_mold'],stage='selector',complete=True,synthetic=True,
        source_manifest_sha256=sha(paths['source'].read_bytes()),
        validation_items_sha256=sha(canonical(json.loads(paths['validation'].read_text())['items'])),
        checkpoint_sha256='b'*64,code_sha256s={'generated.py':'c'*64},config={'image_size':224})
    fake=types.ModuleType('experiments.leaf_reference.investigator_gpu_train')
    def load(path,*,device='cpu'):calls.append(('load',device));return object(),metadata
    fake.load_investigator_checkpoint=load;fake._precision_policy=_precision_policy
    monkeypatch.setitem(sys.modules,fake.__name__,fake)
    def investigate(model,image,**kwargs):
        calls.append(('inspect',kwargs));t=trace();t['max_steps']=3;t['policy']=kwargs['policy']
        for i in (2,3):t['steps'].append(dict(t['steps'][1],index=i,pair_id=i-1,region_ids=[0,i],
            boxes=[list(BOXES[0]),list(BOXES[i])],new_encodings=1))
        t['unique_regions']=[0,1,2,3];return t
    monkeypatch.setattr(module(),'investigate',investigate)
    return paths,calls,metadata


@pytest.mark.parametrize('scope',['validation','external'])
def test_fresh_complete_prediction_evaluation_roundtrip(tmp_path,monkeypatch,scope):
    paths,calls,metadata=setup(tmp_path,monkeypatch);out=tmp_path/'run'
    result=module().predict_investigator(paths[scope],tmp_path/'fake.pt',out,scope=scope,
        source_manifest_path=paths['source'],synthetic=True)
    n=6 if scope=='validation' else 9
    assert result['records']==n and result['errors']==0
    assert calls[0]==('load','cpu') and len(calls)==n+1
    assert all('label' not in kwargs for _,kwargs in calls[1:])
    from experiments.leaf_reference.investigator_gpu_evaluate import evaluate_investigator
    report=evaluate_investigator(paths[scope],result['predictions'],tmp_path/'report.json',scope=scope,
        source_manifest_path=paths['source'],synthetic=True)
    assert report['complete'] and report['population_count']==n
    before=Path(result['predictions']).read_bytes();count=len(calls)
    with pytest.raises(ValueError):module().predict_investigator(paths[scope],tmp_path/'fake.pt',out,
        scope=scope,source_manifest_path=paths['source'],synthetic=True)
    assert len(calls)==count and Path(result['predictions']).read_bytes()==before


def test_all_runtime_errors_remain_nine_rows(tmp_path,monkeypatch):
    paths,calls,_=setup(tmp_path,monkeypatch)
    def fail(*a,**kw):raise RuntimeError('generated failure')
    monkeypatch.setattr(module(),'investigate',fail)
    r=module().predict_investigator(paths['external'],tmp_path/'fake.pt',tmp_path/'run',scope='external',
        source_manifest_path=paths['source'],synthetic=True)
    rows=[json.loads(x) for x in Path(r['predictions']).read_text().splitlines()]
    assert r['records']==r['errors']==len(rows)==9 and all(x['trace'] is None for x in rows)


@pytest.mark.parametrize('fault',['training_identity','validation_identity','old_producer','incomplete','labels','adaptive','budget','device','corrupt_image'])
def test_deviant_inputs_refuse_without_completed_binding(tmp_path,monkeypatch,fault):
    paths,calls,metadata=setup(tmp_path,monkeypatch);kw={}
    if fault=='training_identity':metadata['source_manifest_sha256']='f'*64
    if fault=='validation_identity':metadata['validation_items_sha256']='f'*64
    if fault=='old_producer':metadata['producer_id']='old'
    if fault=='incomplete':metadata['complete']=False
    if fault=='labels':metadata['labels']=list(reversed(metadata['labels']))
    if fault=='adaptive':kw['stop_on_nonpositive']=True
    if fault=='budget':kw['max_steps']=2
    if fault=='device':kw['device']='mps'
    if fault=='corrupt_image':
        doc=json.loads(paths['external'].read_text());(Path(doc['image_root'])/doc['items'][0]['image_path']).write_bytes(b'changed')
    with pytest.raises(ValueError):module().predict_investigator(paths['external'],tmp_path/'fake.pt',tmp_path/'run',
        scope='external',source_manifest_path=paths['source'],synthetic=True,**kw)
    assert not (tmp_path/'run/predictions.jsonl.binding.json').exists()
    assert all(c[0]!='inspect' for c in calls)


def test_unavailable_cuda_refuses_without_fallback_or_output(tmp_path,monkeypatch):
    import torch
    paths,calls,_=setup(tmp_path,monkeypatch);monkeypatch.setattr(torch.cuda,'is_available',lambda:False)
    with pytest.raises(ValueError,match='CUDA unavailable'):
        module().predict_investigator(paths['validation'],tmp_path/'fake.pt',tmp_path/'run',device='cuda:0',synthetic=True)
    assert calls==[] and not (tmp_path/'run').exists()


def test_decode_errors_are_retained_without_dropping_images(tmp_path,monkeypatch):
    paths,calls,metadata=setup(tmp_path,monkeypatch)
    d=json.loads(paths['external'].read_text())
    for item in d['items']:
        p=Path(d['image_root'])/item['image_path'];p.write_bytes(item['image_id'].encode());item['image_sha256']=sha(p.read_bytes())
    from tests.leaf_reference._support.investigator_evaluate import save
    save(paths['external'],d)
    r=module().predict_investigator(paths['external'],tmp_path/'fake.pt',tmp_path/'run',scope='external',
        source_manifest_path=paths['source'],synthetic=True)
    assert r['errors']==r['records']==9 and len(calls)==1


@pytest.mark.parametrize('failure',[False,True])
def test_prediction_fp32_policy_and_restoration(tmp_path,monkeypatch,failure):
    import torch
    paths,calls,_=setup(tmp_path,monkeypatch);original=module().investigate;observed=[]
    monkeypatch.setattr(torch.backends.cuda.matmul,'allow_tf32',True)
    monkeypatch.setattr(torch.backends.cudnn,'allow_tf32',True)
    monkeypatch.setattr(torch.backends.cudnn,'benchmark',True)
    def inspect(*args,**kwargs):
        observed.append((torch.backends.cuda.matmul.allow_tf32,torch.backends.cudnn.allow_tf32,
                         torch.backends.cudnn.benchmark,torch.is_autocast_enabled('cpu')))
        if failure:raise RuntimeError('generated inference failure')
        return original(*args,**kwargs)
    monkeypatch.setattr(module(),'investigate',inspect)
    with torch.autocast('cpu',dtype=torch.bfloat16):
        result=module().predict_investigator(paths['validation'],tmp_path/'fake.pt',tmp_path/'run',synthetic=True)
        assert torch.is_autocast_enabled('cpu')
    assert observed==[(False,False,False,False)]*6
    assert torch.backends.cuda.matmul.allow_tf32 and torch.backends.cudnn.allow_tf32 and torch.backends.cudnn.benchmark
    env=json.loads(Path(result['binding']).read_text())['prediction_environment']
    assert env['precision']=='float32'
    assert all(env[k] is False for k in ('amp_enabled','tf32_matmul','tf32_cudnn','cudnn_benchmark'))
    assert result['errors']==(6 if failure else 0)
