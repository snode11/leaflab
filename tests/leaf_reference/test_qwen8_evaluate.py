"""Generated metadata only; exact leaf cohort admission is shared, not relaxed."""
import copy
import importlib
import json
from pathlib import Path
import subprocess
import sys

import pytest

from experiments.leaf_reference.qwen_runtime import PROMPT_SHA256

from tests.leaf_reference._support.investigator_evaluate import sha
from tests.leaf_reference._support.investigator_gpu_evaluate import authority, publish


def module():
    return importlib.import_module('experiments.leaf_reference.qwen8_evaluate')


def fixture(tmp_path, scope='external', condition='qwen8b_lora'):
    paths = authority(tmp_path)
    from experiments.leaf_reference.investigator_gpu_evaluate import load_prediction_manifest
    document, identity = load_prediction_manifest(paths[scope], scope=scope,
        source_manifest_path=paths['source'], synthetic=True)
    rows = [dict(schema_version=1, method_id='qwen8b_leaf_lora_v1', condition=condition,
        synthetic=True, **{k:item[k] for k in ('image_id','dataset_id','group_id','split','image_sha256')},
        raw_text=item['label_id'], parser_version='qwen_leaf_exact_v1',
        predicted_label=item['label_id'], status='valid') for item in document['items']]
    binding = dict(identity, schema_version=1, method_id='qwen8b_leaf_lora_v1', condition=condition,
        synthetic=True, labels=document['labels'], model_id='Qwen/Qwen3-VL-8B-Instruct',
        model_revision='0c351dd01ed87e9c1b53cbc748cba10e6187ff3b', snapshot_sha256='a'*64,
        prompt_sha256=PROMPT_SHA256, parser_version='qwen_leaf_exact_v1',
        adapter_sha256='b'*64 if condition=='qwen8b_lora' else None,
        code_sha256s={'qwen8_runtime.py':'c'*64,'qwen8_train.py':'d'*64})
    path=tmp_path/'predictions.jsonl';publish(path,rows,binding)
    return paths,path,rows,binding


def run(paths,pred,out,scope='external',**kwargs):
    return module().evaluate_qwen8(paths[scope],pred,out,scope=scope,
        source_manifest_path=paths['source'],synthetic=True,**kwargs)


@pytest.mark.parametrize('scope',['validation','external'])
def test_full_denominator_separated_panels_idempotent(tmp_path,scope):
    paths,pred,rows,binding=fixture(tmp_path,scope)
    rows[0].update(status='error',raw_text='',predicted_label=None,error='generated failure')
    rows[1].update(status='invalid',raw_text=' early_blight',predicted_label=None)
    rows.pop();publish(pred,rows,binding)
    output=tmp_path/'report.json';report=run(paths,pred,output,scope)
    n=6 if scope=='validation' else 9
    assert report['population_count']==n and report['prediction_count']==n-1
    assert report['complete'] is False
    assert report['status_counts']==dict(valid=n-3,invalid=1,error=1,missing=1)
    panels=[r for d in report['datasets'].values() for r in d.values()]
    assert sum(r['n_images'] for r in panels)==n
    assert sum(r['correct_count'] for r in panels)==n-3
    assert 'pooled' not in report
    if scope=='external':
        assert set(report['datasets'])=={'plantcity','plantseg','imtiaz'}
        assert 'same-dataset' in report['dataset_claims']['plantseg']
        assert 'previously exposed' in report['claim_scope']
    before=output.read_bytes();run(paths,pred,output,scope)
    assert output.read_bytes()==before


def test_paired_pretrained_before_after_and_digest_binding(tmp_path):
    paths,pred,rows,binding=fixture(tmp_path)
    before=copy.deepcopy(rows)
    for row in before:row['condition']='qwen8b_pretrained'
    before[0].update(raw_text='leaf_mold',predicted_label='leaf_mold')
    baseline=tmp_path/'baseline.jsonl'
    publish(baseline,before,dict(binding,condition='qwen8b_pretrained',adapter_sha256=None))
    report=run(paths,pred,tmp_path/'paired.json',baseline_predictions=baseline)
    panels=[r for d in report['datasets'].values() for r in d.values()]
    assert sum(r['paired']['repaired'] for r in panels)==1
    assert sum(r['paired']['harmed'] for r in panels)==0
    assert report['baseline_condition']=='qwen8b_pretrained'
    assert report['input_sha256']['baseline_predictions']==sha(baseline.read_bytes())
    assert report['input_sha256']['baseline_binding']==sha(Path(str(baseline)+'.binding.json').read_bytes())


@pytest.mark.parametrize('fault',['4b_method','4b_model','mixed_organ_source','revision','snapshot',
    'prompt','parser','adapter','code','population','validation','cohort','labels','scope',
    'duplicate','unknown','truth','row_group','row_split','raw_parser','invalid_label','error_text',
    'row_method','row_condition','synthetic','output','unfinished'])
def test_wrong_or_unbound_evidence_refuses_before_output(tmp_path,fault):
    paths,pred,rows,b=fixture(tmp_path)
    mutations={'4b_method':('method_id','qwen_leaf_lora_v1'),'4b_model':('model_id','Qwen/Qwen3-VL-4B-Instruct'),
        'mixed_organ_source':('source_manifest_sha256','e'*64),'revision':('model_revision','0'*40),
        'snapshot':('snapshot_sha256',None),'prompt':('prompt_sha256','f'*64),
        'parser':('parser_version','other'),'adapter':('adapter_sha256',None),'code':('code_sha256s',{}),
        'population':('population_items_sha256','e'*64),'validation':('validation_items_sha256','e'*64),
        'cohort':('source_cohort_sha256','e'*64),'labels':('labels',b['labels'][::-1]),'scope':('scope','validation')}
    if fault in mutations:k,v=mutations[fault];b[k]=v
    if fault=='duplicate':rows.append(copy.deepcopy(rows[0]))
    if fault=='unknown':rows[0]['image_id']='unknown'
    if fault=='truth':rows[0]['truth']='early_blight'
    if fault=='row_group':rows[0]['group_id']='unknown'
    if fault=='row_split':rows[0]['split']='train'
    if fault=='raw_parser':rows[0]['raw_text']=' early_blight'
    if fault=='invalid_label':rows[0].update(status='invalid',raw_text='bad',predicted_label='early_blight')
    if fault=='error_text':rows[0].update(status='error',raw_text='',predicted_label=None,error='')
    if fault=='row_method':rows[0]['method_id']='qwen_leaf_lora_v1'
    if fault=='row_condition':rows[0]['condition']='qwen8b_pretrained'
    if fault=='synthetic':rows[0]['synthetic']=False
    publish(pred,rows,b)
    if fault=='output':pred.write_bytes(pred.read_bytes()+b'\n')
    if fault=='unfinished':
        side=Path(str(pred)+'.binding.json');d=json.loads(side.read_text());d.pop('output_sha256');side.write_text(json.dumps(d))
    out=tmp_path/'refused.json'
    with pytest.raises(ValueError):run(paths,pred,out)
    assert not out.exists()


def test_loader_requires_source_and_reuses_exact_admission(tmp_path):
    paths=authority(tmp_path)
    with pytest.raises(ValueError):module().load_qwen8_manifest(paths['validation'],synthetic=True)
    d,a=module().load_qwen8_manifest(paths['external'],scope='external',source_manifest_path=paths['source'],synthetic=True)
    assert len(d['items'])==9 and a['source_manifest_sha256']==sha(paths['source'].read_bytes())
    with pytest.raises(ValueError):module().load_qwen8_manifest(paths['external'],scope='external',source_manifest_path=paths['source'])


def test_import_and_cli_help_are_lightweight():
    script='''
import builtins,socket,sys
original=builtins.__import__
def guard(name,*a,**k):
    if name.split('.')[0] in {'torch','torchvision','transformers','peft','PIL'}:raise AssertionError(name)
    return original(name,*a,**k)
builtins.__import__=guard
socket.socket=lambda *a,**k: (_ for _ in ()).throw(AssertionError('network'))
from experiments.leaf_reference.qwen8_evaluate import main
main(['--help'])
'''
    result=subprocess.run([sys.executable,'-B','-c',script],capture_output=True,text=True)
    assert result.returncode==0,result.stderr


def test_cli_uses_public_evaluator(tmp_path):
    paths,pred,_,_=fixture(tmp_path)
    output=tmp_path/'cli.json'
    assert module().main(['--manifest',str(paths['external']),'--source-manifest',str(paths['source']),
        '--scope','external','--predictions',str(pred),'--output',str(output),'--synthetic'])==0
    assert json.loads(output.read_text())['complete'] is True


@pytest.mark.parametrize('field',['snapshot_sha256','code_sha256s','condition','source_manifest_sha256'])
def test_pair_conflict_refuses_publication(tmp_path,field):
    paths,pred,rows,binding=fixture(tmp_path)
    baseline=tmp_path/'baseline.jsonl'
    before=[dict(r,condition='qwen8b_pretrained') for r in rows]
    old=dict(binding,condition='qwen8b_pretrained',adapter_sha256=None)
    old[field]={'snapshot_sha256':'e'*64,'code_sha256s':{'other.py':'e'*64},
        'condition':'qwen8b_lora','source_manifest_sha256':'e'*64}[field]
    publish(baseline,before,old)
    with pytest.raises(ValueError):run(paths,pred,tmp_path/'refused.json',baseline_predictions=baseline)
    assert not (tmp_path/'refused.json').exists()


def test_public_tiny_fit_four_prediction_streams_real_evaluator_and_resume(tmp_path,monkeypatch):
    import socket
    from tests.leaf_reference._support.qwen8_runtime import snapshot
    from tests.leaf_reference._support.qwen8_train import factory
    from experiments.leaf_reference.qwen8_train import fit_qwen8, predict_qwen8
    class NoSocket(socket.socket):
        def __init__(self,*a,**kw):
            pytest.fail('network forbidden')
    monkeypatch.setattr(socket,'socket',NoSocket)
    paths=authority(tmp_path);snap=snapshot(tmp_path);calls=[]
    fit_qwen8(paths['source'],tmp_path/'fit',snapshot=snap,epochs=1,
              synthetic=True,runtime_factory=factory(calls))
    checkpoint=tmp_path/'fit/selected.pt'
    for scope,n in [('validation',6),('external',9)]:
        baseline=None
        for condition in ['qwen8b_pretrained','qwen8b_lora']:
            output=tmp_path/f'{scope}-{condition}.jsonl'
            kwargs=dict(source_manifest_path=paths['source'],scope=scope,snapshot=snap,
                condition=condition,checkpoint=checkpoint if condition=='qwen8b_lora' else None,synthetic=True)
            produced=predict_qwen8(paths[scope],output,**kwargs,runtime_factory=factory(calls))
            report=run(paths,output,tmp_path/f'{scope}-{condition}.json',scope,baseline_predictions=baseline)
            assert produced['count']==report['prediction_count']==report['population_count']==n
            assert report['complete'] is True and report['status_counts']['valid']==n
            assert report['input_sha256']['predictions']==produced['output_sha256']
            if baseline is None:baseline=output
            else:
                assert report['baseline_complete'] is True
                assert all(panel['paired']['accuracy_delta']==0 for d in report['datasets'].values() for panel in d.values())
            before=(output.read_bytes(),Path(str(output)+'.binding.json').read_bytes())
            predict_qwen8(paths[scope],output,**kwargs,
                runtime_factory=lambda *a,**kw:pytest.fail('completed resume constructed runtime'))
            assert before==(output.read_bytes(),Path(str(output)+'.binding.json').read_bytes())
    assert calls==[True,False,True,False,True]
