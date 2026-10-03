"""Generated fixed-panel evidence; no real cohort images or checkpoint loading."""
import copy
import hashlib
import importlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

from test_investigator_evaluate import trace, canonical, save, sha

LABELS=['early_blight','late_blight','leaf_mold']


def module():
    return importlib.import_module('experiments.leaf_reference.investigator_gpu_evaluate')


def authority(tmp_path):
    from PIL import Image
    root=tmp_path/'images';root.mkdir()
    records=[]
    roles=[(s,r) for s in ('plantseg','plantvillage') for r in ('train','validation')]
    roles += [('plantseg','test'),('plantcity','external'),('imtiaz','external')]
    for s,r in roles:
        for label in LABELS:
            name=f'{s}-{r}-{label}';p=root/(name+'.png')
            Image.new('RGB',(16,16),(len(records)*9,10,20)).save(p)
            records.append(dict(image_id=name,dataset_id=s,split=r,group_id=name,label_id=label,
                eligibility='leaf',image_path=p.name,image_sha256=sha(p.read_bytes())))
    base=dict(schema_version=1,synthetic=True,workflow='automatic_leaf_whole_image_v1',input_kind='whole_image',
              labels=LABELS,image_root=str(root),source_cohort='generated',source_cohort_sha256='a'*64)
    paths={}
    for kind in ('source','validation','external'):
        items=[r for r in records if (r['split'] in ('train','validation') if kind=='source' else
                 r['split']=='validation' if kind=='validation' else r['split'] in ('test','external'))]
        paths[kind]=tmp_path/(kind+'.json');save(paths[kind],dict(base,items=sorted(items,key=lambda r:r['image_id'])))
    return paths


def fixture(tmp_path,scope='external'):
    paths=authority(tmp_path);doc=json.loads(paths[scope].read_text());rows=[]
    for item in doc['items']:
        t=trace();t['max_steps']=3
        for index,pair in [(2,[0,2]),(3,[0,3])]:
            from test_investigator_evaluate import BOXES
            t['steps'].append(dict(t['steps'][1],index=index,pair_id=index-1,region_ids=pair,
                                  boxes=[list(BOXES[r]) for r in pair],new_encodings=1))
        t['unique_regions']=[0,1,2,3]
        rows.append(dict(schema_version=1,method_id='leaf_investigator_v1',labels=LABELS,synthetic=True,
            **{k:item[k] for k in ('image_id','dataset_id','group_id','split','image_sha256')},status='valid',trace=t,error=None))
    config=dict(policy='learned',manual=False,max_steps=3,stop_on_nonpositive=False,image_size=224,seed=20260924)
    validation=json.loads(paths['validation'].read_text())
    binding=dict(schema_version=1,method_id='leaf_investigator_v1',producer_id='leaf_investigator_gpu_prediction_v1',
        checkpoint_producer_id='leaf_investigator_gpu_v1',labels=LABELS,synthetic=True,scope=scope,
        manifest_sha256=sha(paths[scope].read_bytes()),source_manifest_sha256=sha(paths['source'].read_bytes()),
        source_cohort_sha256=doc['source_cohort_sha256'],population_items_sha256=sha(canonical(doc['items'])),
        validation_items_sha256=sha(canonical(validation['items'])),checkpoint_sha256='b'*64,
        code_sha256s={'generated.py':'c'*64},config=config,prediction_environment=dict(device='cpu',
            precision='float32',amp_enabled=False,tf32_matmul=False,tf32_cudnn=False,cudnn_benchmark=False))
    pred=tmp_path/'predictions.jsonl';publish(pred,rows,binding)
    return paths,pred,rows,binding


def publish(path,rows,binding):
    raw=b''.join(canonical(r)+b'\n' for r in rows);path.write_bytes(raw)
    save(Path(str(path)+'.binding.json'),dict(binding,output_sha256=sha(raw)))


@pytest.mark.parametrize('scope',['validation','external'])
def test_full_denominator_separate_dataset_panels_and_claims(tmp_path,scope):
    paths,pred,rows,binding=fixture(tmp_path,scope);rows.pop();rows[0].update(status='error',trace=None,error='runtime')
    publish(pred,rows,binding)
    out=tmp_path/'report.json'
    report=module().evaluate_investigator(paths[scope],pred,out,synthetic=True,scope=scope,source_manifest_path=paths['source'])
    n=6 if scope=='validation' else 9
    assert report['population_count']==n and report['complete'] is False
    panels=[v for splits in report['datasets'].values() for v in splits.values()]
    assert sum(v['final']['n_images'] for v in panels)==n
    assert sum(v['final']['status_counts'].get('missing',0) for v in panels)==1
    assert sum(v['final']['status_counts'].get('error',0) for v in panels)==1
    if scope=='external':assert 'pooled' not in report and 'previously exposed' in report['claim_scope']
    else:assert 'selection-exposed' in report['claim_scope'] and report['pooled']['final']['n_images']==6
    before=out.read_bytes();module().evaluate_investigator(paths[scope],pred,out,synthetic=True,scope=scope,source_manifest_path=paths['source'])
    assert out.read_bytes()==before


@pytest.mark.parametrize('fault',['source_missing','source_group','source_id','source_hash','cohort','labels',
    'duplicate','unknown','manual','adaptive','budget','image_size','scope','producer','validation_hash','truth','device','output_hash'])
def test_external_deviations_refuse_before_report(tmp_path,fault):
    paths,pred,rows,binding=fixture(tmp_path);source=paths['source']
    if fault in ('source_group','source_id','source_hash'):
        d=json.loads(source.read_text());target=json.loads(paths['external'].read_text())['items'][0]
        field={'source_group':'group_id','source_id':'image_id','source_hash':'image_sha256'}[fault]
        d['items'][0][field]=target[field];save(source,d);binding['source_manifest_sha256']=sha(source.read_bytes())
    if fault=='source_missing':source=None
    if fault=='cohort':binding['source_cohort_sha256']='f'*64
    if fault=='labels':rows[0]['labels']=LABELS[::-1]
    if fault=='duplicate':rows.append(copy.deepcopy(rows[0]))
    if fault=='unknown':rows[0]['image_id']='new'
    if fault=='manual':binding['config']['manual']=True
    if fault=='adaptive':binding['config']['stop_on_nonpositive']=True
    if fault=='budget':binding['config']['max_steps']=2
    if fault=='image_size':binding['config']['image_size']=64
    if fault=='scope':binding['scope']='validation'
    if fault=='producer':binding['checkpoint_producer_id']='old'
    if fault=='validation_hash':binding['validation_items_sha256']='f'*64
    if fault=='truth':rows[0]['label_id']=LABELS[0]
    if fault=='device':binding['prediction_environment']['device']='mps'
    publish(pred,rows,binding)
    if fault=='output_hash':pred.write_bytes(pred.read_bytes()+b'\n')
    with pytest.raises(ValueError):module().evaluate_investigator(paths['external'],pred,tmp_path/'no.json',
        synthetic=True,scope='external',source_manifest_path=source)
    assert not (tmp_path/'no.json').exists()


def test_real_pin_refuses_same_count_identity_replacement():
    m=module()
    forged=dict(items=[{'image_id':f'forged-{i}'} for i in range(940)],source_cohort_sha256=m.COHORT_PIN,
                admission=dict(decisions_sha256=m.DECISIONS_PIN,parent_manifest_sha256=m.PARENT_PIN))
    with pytest.raises(ValueError):m.validate_real_authority(forged,'external')


def test_portable_root_preserves_exact_items_and_evaluator_has_no_heavy_imports(tmp_path,monkeypatch):
    paths,pred,rows,binding=fixture(tmp_path)
    original=json.loads(paths['external'].read_text())['items']
    monkeypatch.chdir(tmp_path)
    for p in paths.values():
        d=json.loads(p.read_text());d['image_root']='images';save(p,d)
    doc,identity=module().load_prediction_manifest(paths['external'],scope='external',source_manifest_path=paths['source'],synthetic=True)
    assert doc['items']==original and Path(doc['image_root'])==tmp_path/'images'
    script=f'''
import builtins,socket
original=builtins.__import__
def guard(name,*a,**k):
    if name.split('.')[0] in {{'torch','torchvision','transformers'}}:raise AssertionError(name)
    return original(name,*a,**k)
builtins.__import__=guard
socket.socket=lambda *a,**k: (_ for _ in ()).throw(AssertionError('network'))
from experiments.leaf_reference.investigator_gpu_evaluate import load_prediction_manifest
load_prediction_manifest({str(paths['external'])!r},scope='external',source_manifest_path={str(paths['source'])!r},synthetic=True)
'''
    import os
    env=dict(os.environ,PYTHONPATH=str(Path(__file__).resolve().parents[2]),PYTHONDONTWRITEBYTECODE='1')
    r=subprocess.run([sys.executable,'-B','-c',script],capture_output=True,text=True,env=env)
    assert r.returncode==0,r.stderr


def test_malformed_trace_and_report_conflict_are_not_repaired(tmp_path):
    paths,pred,rows,binding=fixture(tmp_path);out=tmp_path/'report.json'
    module().evaluate_investigator(paths['external'],pred,out,scope='external',source_manifest_path=paths['source'],synthetic=True)
    before=out.read_bytes();rows[0]['trace']['unique_regions']=[];publish(pred,rows,binding)
    with pytest.raises(ValueError):module().evaluate_investigator(paths['external'],pred,out,scope='external',source_manifest_path=paths['source'],synthetic=True)
    assert out.read_bytes()==before


@pytest.mark.parametrize('field',['precision','amp_enabled','tf32_matmul','tf32_cudnn','cudnn_benchmark'])
@pytest.mark.parametrize('bad',['missing',True,0,'false'])
def test_prediction_precision_receipt_requires_exact_policy(tmp_path,field,bad):
    paths,pred,rows,binding=fixture(tmp_path)
    env=binding['prediction_environment']
    if bad=='missing':env.pop(field)
    else:env[field]=bad
    publish(pred,rows,binding)
    with pytest.raises(ValueError):module().evaluate_investigator(paths['external'],pred,tmp_path/'precision.json',
        scope='external',source_manifest_path=paths['source'],synthetic=True)
    assert not (tmp_path/'precision.json').exists()
