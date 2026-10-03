"""Analytical nested train-development evidence; no model or real cohort reads."""
import copy
import importlib
import json
import math

import pytest

LABELS=['early_blight','late_blight','leaf_mold']
CONDITIONS=('preview','detail','fusion','confidence_referee','evidence_referee')


def mod():
    return importlib.import_module('experiments.leaf_reference.challenger_referee_evaluate')


def fixture():
    items=[];rows=[];folds={}
    for source in ('plantseg','plantvillage'):
        for label in LABELS:
            for fold in range(3):
                for j in range(2 if fold==0 else 1):
                    key=f'{source}-{label}-{fold}-{j}'
                    item=dict(image_id=key,dataset_id=source,label_id=label,split='train',
                        group_id=f'{source}-{label}-{fold}',image_sha256='a'*64,eligibility='leaf')
                    items.append(item);folds[key]=fold
                    p=[.1,.1,.1];p[LABELS.index(label)]=.8
                    rows.append(dict(schema_version=1,method_id='leaf_challenger_referee_evaluation_v1',
                        labels=LABELS,fold=fold,**{k:item[k] for k in ('image_id','dataset_id','group_id','split','image_sha256')},
                        conditions={c:dict(probabilities=p.copy(),predicted_label=label) for c in CONDITIONS}))
    return items,rows,folds


def run(items,rows,folds):
    return mod().summarize_referee(items,rows,folds=folds,synthetic=True)


def test_five_conditions_exact_weighted_nll_and_deterministic_order():
    items,rows,folds=fixture();report=run(items,rows,folds)
    assert report['population_count']==24 and report['complete'] is True
    assert report['claim_scope'].startswith('nested train development')
    assert report['outer_fold_counts']=={'0':12,'1':6,'2':6}
    for metric in report['conditions'].values():
        assert metric['pooled']['accuracy']==metric['pooled']['macro_f1']==1.
        assert metric['weighted_nll']==pytest.approx(-math.log(.8))
        assert metric['equal_group']['n_groups']==18
        assert metric['sources']['plantseg']['n_images']==12
        assert metric['pooled']['per_class']['early_blight']['support']==8
        assert metric['paired_vs_fusion']['both_correct']==24
    assert report==run(items[::-1],rows[::-1],dict(reversed(list(folds.items()))))
    json.dumps(report,allow_nan=False)


def test_nll_matches_training_weights_and_zero_probability_floor():
    from experiments.leaf_reference.relative_train import training_weights
    items,rows,folds=fixture()
    rows[0]['conditions']['evidence_referee']=dict(probabilities=[0.,.5,.5],predicted_label=LABELS[1])
    weights=training_weights(items)
    losses=[-math.log(max(r['conditions']['evidence_referee']['probabilities'][LABELS.index(i['label_id'])],1e-12))
        for i,r in zip(items,rows)]
    expected=sum(weights[i['image_id']]*loss for i,loss in zip(items,losses))/sum(weights.values())
    assert expected==pytest.approx(-math.log(1e-12)/36-35*math.log(.8)/36)
    report=run(items,rows,folds)
    assert report['conditions']['evidence_referee']['weighted_nll']==pytest.approx(expected)
    assert report['nll_probability_floor']==1e-12


def test_paired_rescue_harm_against_both_controls():
    items,rows,folds=fixture()
    for index,condition in [(0,'fusion'),(0,'confidence_referee'),(1,'evidence_referee'),(2,'confidence_referee')]:
        truth=LABELS.index(items[index]['label_id']);wrong=(truth+1)%3;p=[.1]*3;p[wrong]=.8
        rows[index]['conditions'][condition]=dict(probabilities=p,predicted_label=LABELS[wrong])
    report=run(items,rows,folds);m=report['conditions']['evidence_referee']
    assert m['paired_vs_fusion']['repaired']==m['paired_vs_fusion']['harmed']==1
    assert m['paired_vs_confidence_referee']['repaired']==2
    assert m['paired_vs_confidence_referee']['harmed']==1
    assert m['paired_vs_confidence_referee']['accuracy_delta']==pytest.approx(1/24)


@pytest.mark.parametrize('fault',['validation','heldout','source','labels','truth','duplicate','missing',
    'extra','group','hash','fold','bool_fold','group_cross_fold','fold_missing','fold_extra','fold_support',
    'nan','negative','sum','tie','missing_condition','unknown_condition','error','error_with_scores'])
def test_invalid_incomplete_or_leaky_evidence_refuses(fault):
    items,rows,folds=fixture()
    if fault=='validation':items[0]['split']='validation'
    if fault=='heldout':items[0]['split']='test'
    if fault=='source':items[0]['dataset_id']='plantcity'
    if fault=='labels':rows[0]['labels']=LABELS[::-1]
    if fault=='truth':rows[0]['true_label_id']=LABELS[0]
    if fault=='duplicate':rows.append(copy.deepcopy(rows[0]))
    if fault=='missing':rows.pop()
    if fault=='extra':rows[0]['image_id']='unknown'
    if fault=='group':rows[0]['group_id']='other'
    if fault=='hash':rows[0]['image_sha256']='f'*64
    if fault=='fold':rows[0]['fold']=2
    if fault=='bool_fold':rows[0]['fold']=False
    if fault=='group_cross_fold':folds[rows[0]['image_id']]=2;rows[0]['fold']=2
    if fault=='fold_missing':folds.pop(rows[0]['image_id'])
    if fault=='fold_extra':folds['extra']=0
    if fault=='fold_support':
        for row in rows:
            if row['dataset_id']=='plantseg' and items[[r['image_id'] for r in items].index(row['image_id'])]['label_id']==LABELS[0]:
                folds[row['image_id']]=0;row['fold']=0
    p=rows[0]['conditions']['preview']
    if fault=='nan':p['probabilities'][0]=float('nan')
    if fault=='negative':p['probabilities']=[-.1,.1,1.]
    if fault=='sum':p['probabilities']=[.1,.1,.1]
    if fault=='tie':p.update(probabilities=[.5,.5,0.],predicted_label=LABELS[1])
    if fault=='missing_condition':rows[0]['conditions'].pop('detail')
    if fault=='unknown_condition':rows[0]['conditions']['other']=p
    if fault=='error':rows[0]['conditions']=None
    if fault=='error_with_scores':rows[0].update(status='error',error='failure')
    with pytest.raises(ValueError):run(items,rows,folds)


def test_real_requires_580_and_no_input_mutation():
    items,rows,folds=fixture();before=copy.deepcopy((items,rows,folds))
    with pytest.raises(ValueError):mod().summarize_referee(items,rows,folds=folds)
    run(items,rows,folds)
    assert (items,rows,folds)==before
