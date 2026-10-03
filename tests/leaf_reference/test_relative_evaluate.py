"""Generated validation evidence only; never construct a model or decode images."""
import copy
import hashlib
import importlib
import json
from pathlib import Path
import subprocess
import sys

import pytest

LABELS=['early_blight','late_blight','leaf_mold']
CONDITIONS=['attention','uniform','shuffled','learned']
METHOD='relative_leaf_evidence_v1'


def module():
    return importlib.import_module('experiments.leaf_reference.relative_evaluate')


def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False).encode()


def sha(value):
    return hashlib.sha256(value).hexdigest()


def save(path,value):
    path.write_bytes(canonical(value)+b'\n')


def fixture(tmp_path,condition='attention',wrong=()):
    tmp_path.mkdir(exist_ok=True)
    images=tmp_path/'images'; images.mkdir(exist_ok=True)
    items=[]
    for source in ('plantseg','plantvillage'):
        for i,label in enumerate(LABELS):
            image_id=f'{source}-{i}'; (images/(image_id+'.jpg')).write_bytes(b'not decoded')
            items.append(dict(image_id=image_id,dataset_id=source,group_id=image_id,
                image_path=image_id+'.jpg',image_sha256=sha(image_id.encode()),split='validation',
                label_id=label,eligibility='leaf'))
    manifest=dict(schema_version=1,synthetic=True,workflow='automatic_leaf_whole_image_v1',
        input_kind='whole_image',labels=LABELS,image_root=str(images),source_cohort='generated',
        source_cohort_sha256='a'*64,items=items)
    path=tmp_path/'validation.json'; save(path,manifest)
    config=dict(condition=condition,epochs=10,batch_size=16,image_size=448,learning_rate=.001,
        weight_decay=.0001,threads=2,seed=20260923,device='cpu')
    checkpoint=sha(condition.encode()); rows=[]
    for i,item in enumerate(items):
        label=LABELS[(LABELS.index(item['label_id'])+(i in wrong))%3]
        rows.append(dict(schema_version=1,method_id=METHOD,condition=condition,synthetic=True,
            **{k:item[k] for k in ('image_id','dataset_id','group_id','image_sha256','split')},
            labels=LABELS,checkpoint_sha256=checkpoint,status='valid',predicted_label=label,
            probabilities=[.8 if x==label else .1 for x in LABELS]))
    predictions=tmp_path/(condition+'.jsonl')
    binding=dict(schema_version=1,method_id=METHOD,condition=condition,synthetic=True,
        checkpoint_sha256=checkpoint,manifest_sha256=sha(path.read_bytes()),training_manifest_sha256='b'*64,
        labels=LABELS,seed=20260923,config=config,code_sha256s={'relative.py':'c'*64},
        encoder_sha256=None,validation_items_sha256=sha(canonical(items)))
    publish(predictions,rows,binding)
    return path,predictions,manifest,rows,binding


def publish(path,rows,binding):
    raw=b''.join(canonical(r)+b'\n' for r in rows); path.write_bytes(raw)
    save(Path(str(path)+'.binding.json'),dict(binding,output_sha256=sha(raw)))


def test_complete_metrics_idempotent_output(tmp_path):
    path,pred,_,_,_=fixture(tmp_path); out=tmp_path/'report.json'
    report=module().evaluate_relative(path,pred,out,synthetic=True)
    assert report['pooled']['accuracy']==report['pooled']['macro_f1']==1
    assert report['population_count']==6 and report['complete']
    assert set(report['sources'])=={'plantseg','plantvillage'}
    assert report['pooled']['n_groups']==6
    before=out.read_bytes(); assert module().evaluate_relative(path,pred,out,synthetic=True)==report
    assert out.read_bytes()==before
    out.write_text('{}')
    with pytest.raises(ValueError): module().evaluate_relative(path,pred,out,synthetic=True)
    assert out.read_text()=='{}'


def test_invalid_missing_and_empty_keep_full_denominator(tmp_path):
    path,pred,_,rows,binding=fixture(tmp_path)
    rows.pop(); rows[0].update(status='error',reason='invalid_model_output',predicted_label=None,probabilities=None)
    publish(pred,rows,binding)
    report=module().evaluate_relative(path,pred,tmp_path/'partial.json',synthetic=True)
    assert report['pooled']['accuracy']==pytest.approx(4/6)
    assert report['pooled']['status_counts']=={'error':1,'missing':1,'valid':4}
    assert not report['complete']
    publish(pred,[],binding)
    report=module().evaluate_relative(path,pred,tmp_path/'empty.json',synthetic=True)
    assert report['pooled']['accuracy']==report['pooled']['macro_f1']==0
    assert report['pooled']['status_counts']=={'missing':6}


@pytest.mark.parametrize('fault',['duplicate','unknown','group','truth','labels','method','synthetic','checkpoint',
    'split','nan','negative','sum','argmax','binding_labels','binding_seed','binding_digest','training_hash',
    'validation_hash','cohort','nonvalidation','wrong_source','real_mix','manifest_labels'])
def test_bad_authority_refuses_before_output(tmp_path,fault):
    path,pred,manifest,rows,binding=fixture(tmp_path)
    if fault=='duplicate': rows.append(copy.deepcopy(rows[0]))
    if fault=='unknown': rows[0]['image_id']='unknown'
    if fault=='group': rows[0]['group_id']='other'
    if fault=='truth': rows[0]['truth']='early_blight'
    if fault=='labels': rows[0]['labels']=LABELS[::-1]
    if fault=='method': rows[0]['method_id']='blindfold_leaf_v1'
    if fault=='synthetic': rows[0]['synthetic']=False
    if fault=='checkpoint': rows[0]['checkpoint_sha256']='d'*64
    if fault=='split': rows[0]['split']='train'
    if fault=='negative': rows[0]['probabilities']=[1.2,-.1,-.1]
    if fault=='sum': rows[0]['probabilities']=[.4,.1,.1]
    if fault=='argmax': rows[0]['probabilities']=[.1,.8,.1]
    if fault=='binding_labels': binding['labels']=LABELS[::-1]
    if fault=='binding_seed': binding['seed']=True
    if fault=='training_hash': binding['training_manifest_sha256']='invalid'
    if fault=='validation_hash': binding['validation_items_sha256']='0'*64
    if fault=='cohort': manifest['source_cohort_sha256']='invalid'
    if fault=='nonvalidation': manifest['items'][0]['split']='train'
    if fault=='wrong_source': manifest['items'][0]['dataset_id']='plantcity'
    if fault=='real_mix': manifest['synthetic']=False
    if fault=='manifest_labels': manifest['labels']=LABELS[::-1]
    save(path,manifest); binding['manifest_sha256']=sha(path.read_bytes()); publish(pred,rows,binding)
    if fault=='binding_digest': pred.write_bytes(pred.read_bytes()+b'\n')
    if fault=='nan':
        raw=pred.read_bytes().replace(b'0.8',b'NaN',1); pred.write_bytes(raw)
        save(Path(str(pred)+'.binding.json'),dict(binding,output_sha256=sha(raw)))
    with pytest.raises(ValueError): module().evaluate_relative(path,pred,tmp_path/'no.json',synthetic=True)
    assert not (tmp_path/'no.json').exists()


def reports(tmp_path,errors=None):
    result={}; errors=errors or dict(attention=(0,1),uniform=(0,),shuffled=(1,),learned=())
    for condition in CONDITIONS:
        path,pred,_,_,_=fixture(tmp_path,condition,errors[condition])
        result[condition]=module().evaluate_relative(path,pred,tmp_path/(condition+'.report.json'),synthetic=True)
    return result


def test_pilot_positive_is_not_execution_permission(tmp_path):
    result=module().pilot_decision(reports(tmp_path))
    assert result['learned_vs_attention_pass'] and result['mechanism_distinction_pass'] and result['pilot_pass']
    assert result['external_evaluation_authorized'] is False and result['qwen8b_training_authorized'] is False


@pytest.mark.parametrize('condition',['attention','uniform','shuffled'])
def test_tied_control_retains_negative_outcome(tmp_path,condition):
    errors=dict(attention=(0,1),uniform=(0,),shuffled=(1,),learned=()); errors[condition]=()
    result=module().pilot_decision(reports(tmp_path,errors))
    assert not result['pilot_pass'] and result['reasons']


@pytest.mark.parametrize('fault',['missing','tamper','config','training','cohort','code','seed','incomplete'])
def test_pilot_refuses_incomparable_or_fabricated_reports(tmp_path,fault):
    values=reports(tmp_path)
    if fault=='missing': values.pop('uniform')
    elif fault=='tamper': values['learned']['pooled']['macro_f1']=999
    else:
        pred=tmp_path/'learned.jsonl'; b=json.loads(Path(str(pred)+'.binding.json').read_text())
        rows=[json.loads(x) for x in pred.read_text().splitlines()]
        if fault=='config': b['config']['image_size']=224
        if fault=='training': b['training_manifest_sha256']='d'*64
        if fault=='code': b['code_sha256s']['relative.py']='d'*64
        if fault=='seed': b['seed']=b['config']['seed']=20260924
        if fault=='cohort': values['learned']['comparable_training_binding']['source_cohort_sha256']='d'*64
        if fault=='incomplete': rows.pop()
        publish(pred,rows,b)
        if fault!='cohort':
            values['learned']=module().evaluate_relative(tmp_path/'validation.json',pred,tmp_path/'changed.json',synthetic=True)
    if fault=='incomplete': assert not module().pilot_decision(values)['pilot_pass']
    else:
        with pytest.raises(ValueError): module().pilot_decision(values)


def test_import_and_evaluation_are_torch_free(tmp_path):
    path,pred,_,_,_=fixture(tmp_path)
    script=f'''
import builtins,socket
original=builtins.__import__
def guard(name,*args,**kwargs):
    if name.split('.')[0] in {{'torch','torchvision','transformers'}}: raise AssertionError(name)
    return original(name,*args,**kwargs)
builtins.__import__=guard
socket.socket=lambda *a,**k: (_ for _ in ()).throw(AssertionError('network'))
from experiments.leaf_reference.relative_evaluate import evaluate_relative
evaluate_relative({str(path)!r},{str(pred)!r},{str(tmp_path/'guard.json')!r},synthetic=True)
'''
    result=subprocess.run([sys.executable,'-B','-c',script],capture_output=True,text=True)
    assert result.returncode==0,result.stderr


def test_macro_f1_gain_cannot_hide_accuracy_loss(tmp_path):
    values=reports(tmp_path)
    for condition,choices in [('attention',[0,0,0,0,0,0]),('learned',[0,2,1,1,2,1])]:
        pred=tmp_path/(condition+'.jsonl'); binding=json.loads(Path(str(pred)+'.binding.json').read_text())
        rows=[json.loads(line) for line in pred.read_text().splitlines()]
        for row,choice in zip(rows,choices):
            row.update(predicted_label=LABELS[choice],probabilities=[.8 if i==choice else .1 for i in range(3)])
        publish(pred,rows,binding)
        values[condition]=module().evaluate_relative(tmp_path/'validation.json',pred,tmp_path/(condition+'.altered.json'),synthetic=True)
    assert values['learned']['pooled']['macro_f1']>values['attention']['pooled']['macro_f1']
    assert not module().pilot_decision(values)['learned_vs_attention_pass']


def test_generated_real_contract_requires_exact_138_and_source_admission(tmp_path):
    path,pred,manifest,rows,binding=fixture(tmp_path)
    originals=manifest['items']; expanded=[]; expanded_rows=[]
    for i in range(138):
        old=originals[i%6]; item=dict(old,image_id=f'id-{i:03}',group_id=f'g-{i:03}',
            image_sha256=sha(str(i).encode()),image_path=f'{i}.jpg')
        (Path(manifest['image_root'])/item['image_path']).write_bytes(b'not decoded')
        expanded.append(item)
        expanded_rows.append(dict(rows[i%6],synthetic=False,**{k:item[k] for k in
            ('image_id','group_id','image_sha256')}))
    manifest.update(synthetic=False,items=expanded,admission=dict(status='human_organ_reviewed_whole_image',
        role='validation',full_candidate_decisions=True,training_authorized=False,reviewer_id='generated',
        parent_manifest_sha256='d'*64,source_cohort_sha256='a'*64,decisions_sha256='e'*64))
    save(path,manifest)
    binding.update(synthetic=False,encoder_sha256='047dcff4addef86ea5bc2eff13c9614dc11f47ab1160d0a71a25e7db994f4e1f',
        manifest_sha256=sha(path.read_bytes()),validation_items_sha256=sha(canonical(expanded)))
    publish(pred,expanded_rows,binding)
    result=module().evaluate_relative(path,pred,tmp_path/'138.json')
    assert result['population_count']==138 and result['pooled']['accuracy']==1
    manifest['items'].pop(); save(path,manifest)
    binding.update(manifest_sha256=sha(path.read_bytes()),validation_items_sha256=sha(canonical(manifest['items'])))
    publish(pred,expanded_rows[:-1],binding)
    with pytest.raises(ValueError,match='138'): module().evaluate_relative(path,pred,tmp_path/'137.json')


@pytest.mark.parametrize('choice,accepted',[(1,True),(2,False)])
def test_fp32_softmax_tie_preserves_logit_selected_label(tmp_path,choice,accepted):
    path,pred,_,rows,binding=fixture(tmp_path)
    # Exported float32 softmax for logits [0, 1e-8, -1]: distinct logits,
    # exactly tied first two probabilities. The producer keeps logits argmax=1.
    rows[0].update(predicted_label=LABELS[choice],
                   probabilities=[0.42231881618499756,0.42231881618499756,0.15536241233348846])
    publish(pred,rows,binding)
    if accepted:
        result=module().evaluate_relative(path,pred,tmp_path/'tie.json',synthetic=True)
        assert result['pooled']['correct_count']==5
        assert result['pooled']['status_counts']=={'valid':6}
    else:
        with pytest.raises(ValueError): module().evaluate_relative(path,pred,tmp_path/'lower.json',synthetic=True)
        assert not (tmp_path/'lower.json').exists()
