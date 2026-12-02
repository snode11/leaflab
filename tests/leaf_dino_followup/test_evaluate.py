"""Synthetic paired counts, never study data or inference."""
import copy
import importlib

import pytest

from experiments.leaf_refinement.assets import digest
from experiments.leaf_adaptation.protocol import LABELS

from tests.leaf_dino_followup._support.protocol import (
    historical_fixture,
    source_fixture,
    streams_fixture,
)


def evaluator():
    return importlib.import_module('experiments.leaf_dino_followup.evaluate')


def source_data():
    from experiments.leaf_dino_followup.protocol import prepare_historical
    a=source_fixture(); streams=streams_fixture(a)
    members, hashes=historical_fixture(a,streams)
    history=prepare_historical(a,members,expected_member_hashes=hashes)
    streams.update(history['streams'])
    return a,streams,history['historical_lineage']


def comparison_fixture():
    rows=[]
    for source, split in (('plantseg','test'),('plantcity','external'),('imtiaz','external')):
        for label in LABELS:
            key=f'target-{source}-{label}'
            rows.append(dict(image_id=key,dataset_id=source,group_id=key,label_id=label,
                image_path=key+'.png',image_sha256=digest(key),eligibility='leaf',split=split))
    rows.sort(key=lambda r:r['image_id'])
    return dict(schema_version=1,synthetic=True,labels=list(LABELS),items=rows,
        image_root='not-read',input_kind='whole_image',workflow='automatic_leaf_whole_image_v1',
        source_cohort_sha256='a'*64,admission={})


def comparison_streams(comparison):
    return {f'{arm}-{seed}':[dict(r,arm=arm,base_seed=seed,actual_seed=seed,fold=None,
        labels=list(LABELS),status='valid',predicted_label=r['label_id'],
        probabilities=[float(x==r['label_id']) for x in LABELS]) for r in comparison['items']]
        for arm in ('B','R') for seed in (20260926,20261026,20261126)}


def test_three_seed_mean_is_not_tripled_independent_population():
    a,s,lineage=source_data()
    result=evaluator().evaluate_source(a,s,historical_lineage=lineage)
    assert result['n_images']==72 and result['n_groups']==36 and result['n_seeds']==3
    assert result['primary']['E_delta']==.5
    assert result['primary']['accuracy_delta']==.25
    assert result['primary']['pooled_macro_f1_delta']==.25
    assert result['metrics']['B']['E_mean']==.5
    assert result['metrics']['R']['E_mean']==1.
    assert result['metrics']['B']['E_sample_sd']==0.
    assert result['primary']['bootstrap']['replicates']==10000
    assert result['primary']['bootstrap']['seed']==20260925
    assert result['primary']['bootstrap']['group_count']==36
    assert result['primary']['bootstrap']['strata_count']==18
    assert result['automatic_promotion'] is False
    assert result['historical_outcome']=='uncertain'
    assert result['primary']['by_seed']['20261026']['paired']['rescued']==18
    before=copy.deepcopy((a,s,lineage))
    for rows in s.values(): rows.reverse()
    a['records'].reverse()
    # Authority digests bind original order; restore it, while stream order is irrelevant.
    a['records'].reverse()
    assert evaluator().evaluate_source(a,s,historical_lineage=lineage)==result
    assert lineage==before[2]


def test_group_bootstrap_keeps_entire_three_seed_vector_paired():
    a,s,lineage=source_data()
    # New seed2 reverses every B/R difference; seed3 identical -> zero mean
    # vector at EVERY group, despite nonzero per-seed optimization variation.
    s['B-20261026']=copy.deepcopy(s['R-20261126'])
    s['R-20261026']=copy.deepcopy(s['B-20261126'])
    s['R-20261126']=copy.deepcopy(s['B-20261126'])
    for key,rows in s.items():
        arm,seed=key.split('-')
        for row in rows: row.update(arm=arm,base_seed=int(seed),actual_seed=int(seed)+row['fold'])
    result=evaluator().evaluate_source(a,s,historical_lineage=lineage)
    boot=result['primary']['bootstrap']
    assert result['primary']['E_delta']==0.
    assert boot['E_delta_ci95']==[0.,0.]
    assert boot['pooled_macro_f1_delta_ci95']==[0.,0.]
    assert result['primary']['E_delta_sample_sd']==.5


@pytest.mark.parametrize('fault',['missing_seed','extra_seed','missing_row','duplicate','seed','labels','truth','invalid','history'])
def test_source_complete_authority_and_lineage_refusal(fault):
    a,s,lineage=source_data(); row=s['R-20261026'][0]
    if fault=='missing_seed': del s['R-20261126']
    if fault=='extra_seed': s['R-20260927']=s['R-20261026']
    if fault=='missing_row': s['R-20261026'].pop()
    if fault=='duplicate': s['R-20261026'][1]=copy.deepcopy(row)
    if fault=='seed': row['actual_seed']=True
    if fault=='labels': row['labels'].reverse()
    if fault=='truth': row['label_id']='leaf_mold'
    if fault=='invalid': row.update(status='invalid',predicted_label=None,probabilities=None)
    if fault=='history': s['B-20260926'][0]['probabilities']=[1.,0.,0.]
    with pytest.raises(ValueError): evaluator().evaluate_source(a,s,historical_lineage=lineage)


def test_comparison_roles_invalid_denominators_and_no_pooled_headline():
    c=comparison_fixture(); s=comparison_streams(c)
    row=s['R-20261026'][0]
    row.update(status='invalid',predicted_label=None,probabilities=None,invalid_reason='synthetic refusal')
    result=evaluator().evaluate_comparison(c,s)
    assert result['population_count']==9 and 'accuracy' not in result
    assert result['datasets']['plantseg']['role']=='same-source diagnostic'
    assert result['datasets']['plantcity']['role']=='exploratory transfer'
    m=result['datasets']['imtiaz']['conditions']['R']['seeds']['20261026']
    assert m['n_images']==3 and m['correct_count']==2 and m['accuracy']==2/3
    assert m['per_class']['early_blight']['fn']==1
    assert m['status_counts']['invalid']==1
    assert result['automatic_promotion'] is False


@pytest.mark.parametrize('fault',['missing','duplicate','role','label','group','extra_seed','real','overlap'])
def test_comparison_authority_refuses(fault):
    from experiments.leaf_dino_followup.protocol import validate_comparison
    c=comparison_fixture(); s=comparison_streams(c)
    if fault=='missing': s['B-20261026'].pop()
    if fault=='duplicate': s['B-20261026'][1]=s['B-20261026'][0]
    if fault=='role': c['items'][0]['split']='train'
    if fault=='label': s['B-20261026'][0]['label_id']='leaf_mold'
    if fault=='group': s['B-20261026'][0]['group_id']='changed'
    if fault=='extra_seed': s['B-20260927']=s['B-20261026']
    if fault=='real': c['synthetic']=False
    if fault=='overlap':
        a=source_fixture(); c['items'][0]['group_id']=a['records'][0]['group_id']
        with pytest.raises(ValueError): validate_comparison(c,a)
        return
    with pytest.raises(ValueError): evaluator().evaluate_comparison(c,s)


def test_optional_comparator_requires_explicit_matching_lineage():
    c=comparison_fixture(); s=comparison_streams(c)
    with pytest.raises(ValueError): evaluator().evaluate_comparison(c,s,comparators={'old':{'rows':s['B-20260926']}})


def test_compatible_comparator_retains_original_lineage_and_source_panels():
    c=comparison_fixture(); s=comparison_streams(c); rows=s['B-20260926']
    lineage=dict(condition_id='retained-context',items_sha256=digest(c['items']),labels=list(LABELS),
        predictions_sha256=digest(rows),artifact_sha256='b'*64,producer_sha256={'old.py':'c'*64})
    old=dict(rows=rows,lineage=lineage)
    result=evaluator().evaluate_comparison(c,s,comparators={'old':old})
    assert result['comparators']['old']['lineage']==lineage
    assert result['comparators']['old']['sources']['plantseg']['accuracy']==1.
    lineage['items_sha256']='d'*64
    with pytest.raises(ValueError): evaluator().evaluate_comparison(c,s,comparators={'old':old})


def test_source_invalid_and_asymmetric_f1_have_independent_arithmetic():
    a,s,lineage=source_data()
    s['R-20261026'][0].update(status='invalid',predicted_label=None,probabilities=None,
        invalid_reason='generated unavailable prediction')
    result=evaluator().evaluate_source(a,s,historical_lineage=lineage)
    m=result['metrics']['R']['seeds']['20261026']
    assert m['n_images']==72 and m['invalid']==1 and m['correct']==71
    assert m['accuracy']==71/72
    assert m['pooled_macro_f1']==pytest.approx((46/47+2)/3)
    assert m['per_class'][0]['support']==24 and m['per_class'][0]['fn']==1
    assert result['primary']['accuracy_delta']==pytest.approx((.25+(.25-1/72)+.25)/3)
    assert result['primary']['pooled_macro_f1_delta']!=result['primary']['accuracy_delta']
    b=result['primary']['bootstrap']
    assert b['E_delta_ci95']!=b['pooled_macro_f1_delta_ci95']


def test_evaluator_import_and_execution_need_no_model_socket_or_environment():
    import subprocess, sys
    script = '''
import importlib.abc, os, socket, sys
class Guard(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname.split('.')[0] in {'torch','PIL','transformers','numpy','requests'}:
            raise AssertionError('optional import '+fullname)
sys.meta_path.insert(0, Guard())
def forbidden(*args, **kwargs): raise AssertionError('resource access')
socket.socket.connect=forbidden
os.getenv=forbidden
import experiments.leaf_dino_followup.evaluate
import experiments.leaf_dino_followup.protocol as p
assert len(p.jobs())==24
'''
    completed=subprocess.run([sys.executable,'-c',script],capture_output=True,text=True)
    assert completed.returncode==0, completed.stderr
