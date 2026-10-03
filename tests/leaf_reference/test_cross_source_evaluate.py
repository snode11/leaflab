"""Lightweight sixteen-receipt fixtures, never fit or load models."""
import copy
import hashlib
import importlib
import json
from pathlib import Path
import subprocess
import sys

import pytest

ARMS=('frozen','finetune','supcon','cross_source')
LABELS=['early_blight','late_blight','leaf_mold']


def mod():return importlib.import_module('experiments.leaf_reference.cross_source_evaluate')


def sha(raw):return hashlib.sha256(raw).hexdigest()


def digest(value):return sha(json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False).encode())


def save(path,value):path.write_text(json.dumps(value,sort_keys=True,allow_nan=False)+'\n')


def items_digest(items):return digest(sorted(items,key=lambda r:r['image_id']))


def fixture(tmp_path,monkeypatch,*,image_mode='present'):
    from test_challenger_train import items as make_items
    from experiments.leaf_reference.challenger_train import make_folds
    items=sorted(make_items(),key=lambda r:r['image_id'])
    if image_mode=='present':
        for item in items:(tmp_path/item['image_path']).write_bytes(b'not decoded')
    original_root=tmp_path/'historical-host-missing' if image_mode=='missing_root' else tmp_path
    source=tmp_path/'source.json';save(source,dict(schema_version=1,items=items,labels=LABELS,synthetic=True,
        workflow='automatic_leaf_whole_image_v1',input_kind='whole_image',image_root=str(original_root),
        source_cohort='generated',source_cohort_sha256='a'*64))
    folds=make_folds(items,seed=20260926);study=tmp_path/'study';study.mkdir()
    config=dict(epochs=1,image_size=64,batch_size=12,seed=20260926,head_lr=.001,encoder_lr=.0001,
        weight_decay=.0001,temperature=.1,contrastive_coefficient=.1,threads=2,device='cpu')
    for arm in ARMS:
        for fold in (0,1,2,None):
            root=study/arm/(f'fold-{fold}' if fold is not None else 'final');root.mkdir(parents=True)
            held=[r for r in items if (r['split']=='validation' if fold is None else r['split']=='train' and folds[r['image_id']]==fold)]
            fit=[r for r in items if r['split']=='train' and (fold is None or folds[r['image_id']]!=fold)]
            rows=[]
            for r in held:
                p=[.1]*3;p[LABELS.index(r['label_id'])]=.8
                rows.append(dict(schema_version=1,method_id='leaf_cross_source_prediction_v1',synthetic=True,
                    arm=arm,fold=fold,labels=LABELS,**{k:r[k] for k in ('image_id','dataset_id','group_id','image_sha256','label_id','split')},
                    probabilities=p,predicted_label=r['label_id']))
            (root/'held_predictions.jsonl').write_text(''.join(json.dumps(r,sort_keys=True)+'\n' for r in rows))
            (root/'selected.pt').write_bytes(f'generated-{arm}-{fold}'.encode());save(root/'history.json',[])
            receipt=dict(schema_version=1,method_id='leaf_cross_source_fit_v1',complete=True,synthetic=True,
                arm=arm,fold=fold,source_manifest_sha256=sha(source.read_bytes()),source_items_sha256=items_digest(items),
                fit_items_sha256=items_digest(fit),held_items_sha256=items_digest(held),
                fold_assignments_sha256=sha((json.dumps(folds,sort_keys=True,indent=2)+'\n').encode()),
                encoder_sha256=None,labels=LABELS,config=config,code_sha256s={'fixture.py':'d'*64},
                fit_image_ids=[r['image_id'] for r in fit],held_image_ids=[r['image_id'] for r in held],
                parameter_count=10,total_parameters=20,
                model_seed=20260926+(3 if fold is None else fold),batch_schedule_sha256=digest({'fold':fold}),
                selected_checkpoint_sha256=sha((root/'selected.pt').read_bytes()),
                outputs={p.name:sha(p.read_bytes()) for p in root.iterdir()})
            save(root/'receipt.json',receipt)
    return source,study,items


def test_complete_study_two_populations_four_arms(tmp_path,monkeypatch):
    source,study,items=fixture(tmp_path,monkeypatch);out=tmp_path/'evaluation'
    report=mod().evaluate_cross_source(source,study,out,synthetic=True)
    assert report['panels']['group_held_train']['population_count']==36
    assert report['panels']['exposed_validation']['population_count']==12
    for panel in report['panels'].values():
        assert set(panel['conditions'])==set(ARMS)
        for metric in panel['conditions'].values():
            assert metric['pooled']['accuracy']==metric['pooled']['macro_f1']==1.
            assert metric['equal_cell_group']['accuracy']==1.
            assert metric['paired_vs_frozen']['harmed']==0
            assert metric['sources']['plantseg']['per_class']['early_blight']['support']>0
    assert report['prediction_latency_seconds'] is None
    assert report['study_kind']=='group-held source development; not nested CV'
    assert len(report['fit_bindings'])==16
    assert set(p.name for p in out.iterdir())=={'report.json','binding.json'}
    before={p.name:p.read_bytes() for p in out.iterdir()}
    with pytest.raises(ValueError):mod().evaluate_cross_source(source,study,out,synthetic=True)
    assert before=={p.name:p.read_bytes() for p in out.iterdir()}


@pytest.mark.parametrize('fault',['source','items','fit','held','folds','labels','recipe','complete','arm','fold',
    'code','initializer','checkpoint','output','row_truth','row_group','row_fold','row_labels','row_arm',
    'duplicate','missing','probabilities','tie','row_split','missing_fit','model_seed','schedule'])
def test_tamper_even_redigested_refuses_before_output(tmp_path,monkeypatch,fault):
    source,study,items=fixture(tmp_path,monkeypatch)
    root=study/'cross_source/fold-0';receipt=json.loads((root/'receipt.json').read_text())
    pred=root/'held_predictions.jsonl';rows=[json.loads(line) for line in pred.read_text().splitlines()]
    for name,key in [('source','source_manifest_sha256'),('items','source_items_sha256'),('fit','fit_items_sha256'),
                     ('held','held_items_sha256'),('folds','fold_assignments_sha256')]:
        if fault==name:receipt[key]='f'*64
    if fault=='labels':receipt['labels']=LABELS[::-1]
    if fault=='recipe':receipt['config']['seed']=1
    if fault=='complete':receipt['complete']=False
    if fault=='arm':receipt['arm']='frozen'
    if fault=='fold':receipt['fold']=False
    if fault=='code':receipt['code_sha256s']={'other.py':'e'*64}
    if fault=='initializer':receipt['encoder_sha256']='e'*64
    if fault=='checkpoint':receipt['selected_checkpoint_sha256']='e'*64
    if fault=='output':receipt['outputs']['history.json']='e'*64
    if fault=='model_seed':receipt['model_seed']=1
    if fault=='schedule':receipt['batch_schedule_sha256']='f'*64
    if fault=='row_truth':rows[0]['label_id']='wrong'
    if fault=='row_group':rows[0]['group_id']='wrong'
    if fault=='row_fold':rows[0]['fold']=1
    if fault=='row_labels':rows[0]['labels']=LABELS[::-1]
    if fault=='row_arm':rows[0]['arm']='frozen'
    if fault=='duplicate':rows.append(copy.deepcopy(rows[0]))
    if fault=='missing':rows.pop()
    if fault=='probabilities':rows[0]['probabilities']=[.2]*3
    if fault=='tie':rows[0].update(probabilities=[.5,.5,0.],predicted_label=LABELS[1])
    if fault=='row_split':rows[0]['split']='validation'
    if fault.startswith('row_') or fault in ('duplicate','missing','probabilities','tie'):
        pred.write_text(''.join(json.dumps(r)+'\n' for r in rows));receipt['outputs'][pred.name]=sha(pred.read_bytes())
    save(root/'receipt.json',receipt)
    if fault=='missing_fit':(root/'receipt.json').rename(root/'not-receipt.json')
    with pytest.raises((ValueError,OSError)):mod().evaluate_cross_source(source,study,tmp_path/'no',synthetic=True)
    assert not (tmp_path/'no').exists()


def test_paired_harm_independent_truth_join(tmp_path,monkeypatch):
    source,study,items=fixture(tmp_path,monkeypatch)
    root=study/'cross_source/final';p=root/'held_predictions.jsonl'
    rows=[json.loads(line) for line in p.read_text().splitlines()]
    wrong=(LABELS.index(rows[0]['label_id'])+1)%3;scores=[.1]*3;scores[wrong]=.8
    rows[0].update(probabilities=scores,predicted_label=LABELS[wrong])
    p.write_text(''.join(json.dumps(r)+'\n' for r in rows));receipt=json.loads((root/'receipt.json').read_text())
    receipt['outputs'][p.name]=sha(p.read_bytes());save(root/'receipt.json',receipt)
    report=mod().evaluate_cross_source(source,study,tmp_path/'evaluation',synthetic=True)
    result=report['panels']['exposed_validation']['conditions']['cross_source']
    assert result['pooled']['correct_count']==11
    assert result['paired_vs_frozen']['harmed']==result['paired_vs_finetune']['harmed']==1


def test_cli_evaluates_metadata_without_reading_image_bytes(tmp_path,monkeypatch):
    source,study,items=fixture(tmp_path,monkeypatch)
    original=Path.read_bytes
    def guard(path):
        if path.suffix=='.png':pytest.fail('evaluator read image bytes')
        return original(path)
    monkeypatch.setattr(Path,'read_bytes',guard)
    assert mod().main(['--source-manifest',str(source),'--study-dir',str(study),
        '--output-dir',str(tmp_path/'report'),'--synthetic'])==0


def test_cli_help_loads_no_ml():
    script='''
import builtins,socket
original=builtins.__import__
def guard(name,*a,**kw):
    if name.split('.')[0] in {'torch','torchvision','transformers'}:raise AssertionError(name)
    return original(name,*a,**kw)
builtins.__import__=guard
socket.socket=lambda *a,**kw: (_ for _ in ()).throw(AssertionError('network'))
from experiments.leaf_reference.cross_source_evaluate import main
main(['--help'])
'''
    result=subprocess.run([sys.executable,'-B','-c',script],capture_output=True,text=True)
    assert result.returncode==0,result.stderr


def test_synthetic_512_receipts_match_producer_contract(tmp_path,monkeypatch):
    source,study,_=fixture(tmp_path,monkeypatch)
    for arm in ARMS:
        for name in ('fold-0','fold-1','fold-2','final'):
            path=study/arm/name/'receipt.json'
            receipt=json.loads(path.read_text());receipt['config']['image_size']=512
            save(path,receipt)
    report=mod().evaluate_cross_source(source,study,tmp_path/'evaluation',synthetic=True)
    assert report['complete'] is True
    with pytest.raises(ValueError):mod()._config(dict(receipt['config'],epochs=20),False)


@pytest.mark.parametrize('image_mode',['missing_root','missing_images'])
def test_bound_original_manifest_needs_no_original_image_files(tmp_path,monkeypatch,image_mode):
    source,study,_=fixture(tmp_path,monkeypatch,image_mode=image_mode)
    before=source.read_bytes()
    report=mod().evaluate_cross_source(source,study,tmp_path/'portable-evaluation',synthetic=True)
    assert report['complete'] is True
    assert report['source_manifest_sha256']==sha(before)
    assert source.read_bytes()==before


@pytest.mark.parametrize('fault',['absolute','parent','backslash','double_slash','nul','extra_field',
    'duplicate','organ','split','hash','labels','workflow','schema','synthetic','leakage'])
def test_metadata_only_admission_remains_strict(tmp_path,monkeypatch,fault):
    source,_,_=fixture(tmp_path,monkeypatch,image_mode='missing_root')
    doc=json.loads(source.read_text());row=doc['items'][0]
    paths={'absolute':'/outside.png','parent':'../outside.png','backslash':'a\\b.png',
        'double_slash':'a//b.png','nul':'bad\x00.png'}
    if fault in paths:row['image_path']=paths[fault]
    if fault=='extra_field':row['unapproved']=True
    if fault=='duplicate':doc['items'].append(copy.deepcopy(row))
    if fault=='organ':row['eligibility']='fruit'
    if fault=='split':row['split']='test'
    if fault=='hash':row['image_sha256']='bad'
    if fault=='labels':doc['labels']=LABELS[::-1]
    if fault=='workflow':doc['workflow']='other'
    if fault=='schema':doc['schema_version']=True
    if fault=='synthetic':doc['synthetic']=False
    if fault=='leakage':doc['items'][-1]['group_id']=row['group_id']
    save(source,doc)
    with pytest.raises(ValueError):mod()._admit_metadata(source,synthetic=True)


def test_real_authority_pins_not_bypassed_without_image_files(tmp_path,monkeypatch):
    from experiments.leaf_reference.investigator_gpu_evaluate import COHORT_PIN,DECISIONS_PIN,PARENT_PIN
    source,_,_=fixture(tmp_path,monkeypatch,image_mode='missing_root')
    doc=json.loads(source.read_text());doc.update(synthetic=False,source_cohort_sha256=COHORT_PIN)
    doc['admission']=dict(status='human_organ_reviewed_whole_image',role='source',
        full_candidate_decisions=True,training_authorized=False,reviewer_id='generated',
        source_cohort_sha256=COHORT_PIN,decisions_sha256=DECISIONS_PIN,parent_manifest_sha256=PARENT_PIN)
    save(source,doc)
    with pytest.raises(ValueError,match='retained exact leaf cohort'):
        mod()._admit_metadata(source,synthetic=False)


def test_accepted_source_schema_without_optional_source_cohort(tmp_path,monkeypatch):
    source,study,_=fixture(tmp_path,monkeypatch,image_mode='missing_root')
    doc=json.loads(source.read_text());doc.pop('source_cohort');save(source,doc)
    for arm in ARMS:
        for name in ('fold-0','fold-1','fold-2','final'):
            path=study/arm/name/'receipt.json';receipt=json.loads(path.read_text())
            receipt['source_manifest_sha256']=sha(source.read_bytes());save(path,receipt)
    report=mod().evaluate_cross_source(source,study,tmp_path/'evaluation',synthetic=True)
    assert report['complete'] is True
    doc['source_cohort']=False;save(source,doc)
    with pytest.raises(ValueError):mod()._admit_metadata(source,synthetic=True)


@pytest.mark.parametrize('owner',['main','trainer'])
def test_existing_owner_source_fixtures_admit_without_rewriting(tmp_path,owner):
    if owner=='main':
        from test_challenger_run import source_fixture
        source=source_fixture(tmp_path/'generated')
    else:
        from test_cross_source_train import fixture as training_fixture
        source,_=training_fixture(tmp_path)
    original=source.read_bytes()
    assert 'source_cohort' not in json.loads(original)
    document,digest_value=mod()._admit_metadata(source,synthetic=True)
    assert len(document['items'])==24 and digest_value==sha(original)
    assert source.read_bytes()==original
