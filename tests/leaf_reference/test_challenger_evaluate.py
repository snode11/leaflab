"""Source-only analytical fixtures; no disease images or real fitted heads."""
import copy
import importlib
import hashlib
import json
import sys
from types import SimpleNamespace
import subprocess

import pytest

LABELS=['early_blight','late_blight','leaf_mold']
CONDITIONS=('preview','detail','fusion','correction')


def mod():
    return importlib.import_module('experiments.leaf_reference.challenger_evaluate')


def fixture():
    items=[];rows=[]
    # First two rows share a group: equal-group and equal-image estimands differ.
    for i,truth in enumerate([0,0,1,2]):
        item=dict(image_id=f'i{i}',dataset_id='plantseg' if i<3 else 'plantvillage',
            group_id='g0' if i<2 else f'g{i}',split='validation',label_id=LABELS[truth],
            eligibility='leaf',image_sha256=str(i)*64)
        items.append(item)
        chosen={'preview':[0,1,1,0],'detail':[1,0,2,2],
                'fusion':[0,0,2,2],'correction':[0,0,1,2]}
        decisions={}
        for condition in CONDITIONS:
            index=chosen[condition][i];probs=[.1,.1,.1];probs[index]=.8
            decisions[condition]=dict(predicted_label=LABELS[index],probabilities=probs)
        rows.append(dict(schema_version=1,method_id='leaf_challenger_evaluation_v1',labels=LABELS,
            **{k:item[k] for k in ('image_id','dataset_id','group_id','split','image_sha256')},
            status='valid',error=None,conditions=decisions))
    return items,rows


def test_four_conditions_paired_group_and_oracle():
    items,rows=fixture();report=mod().summarize_challenger(items,rows)
    assert report['population_count']==4
    assert report['conditions']['preview']['pooled']['correct_count']==2
    assert report['conditions']['correction']['pooled']['correct_count']==4
    paired=report['conditions']['correction']['paired_vs_preview']
    assert paired['repaired']==2 and paired['harmed']==0
    assert paired['accuracy_delta']==.5
    assert report['conditions']['correction']['paired_vs_fusion']['repaired']==1
    preview=report['conditions']['preview']
    assert preview['equal_group']['n_groups']==3
    assert preview['equal_group']['accuracy']==pytest.approx(.5)
    assert preview['sources']['plantseg']['n_images']==3
    assert preview['pooled']['per_class']['early_blight']['support']==2
    assert report['oracle_diagnostic']['correct_count']==4
    assert report['oracle_diagnostic']['deployed'] is False


def test_errors_and_missing_remain_in_every_denominator():
    items,rows=fixture();rows[0].update(status='error',error='generated failure',conditions=None)
    rows.pop();r=mod().summarize_challenger(items,rows)
    assert r['complete'] is False
    for condition in r['conditions'].values():
        p=condition['pooled']
        assert p['n_images']==4 and p['status_counts']=={'error':1,'missing':1,'valid':2}
        assert sum(map(sum,p['confusion_matrix']))==4
    assert r['oracle_diagnostic']['correct_count']==2


@pytest.mark.parametrize('fault',['heldout','train','unknown_source','labels','truth','duplicate',
    'unknown','group','image_hash','negative','nan','sum','tie','missing_condition','error_shape'])
def test_bad_authority_or_probabilities_refuse(fault):
    items,rows=fixture()
    if fault=='heldout':items[0]['split']='test'
    if fault=='train':items[0]['split']='train'
    if fault=='unknown_source':items[0]['dataset_id']='plantcity'
    if fault=='labels':rows[0]['labels']=LABELS[::-1]
    if fault=='truth':rows[0]['true_label_id']=LABELS[0]
    if fault=='duplicate':rows.append(copy.deepcopy(rows[0]))
    if fault=='unknown':rows[0]['image_id']='new'
    if fault=='group':rows[0]['group_id']='other'
    if fault=='image_hash':rows[0]['image_sha256']='f'*64
    p=rows[0]['conditions']['preview']
    if fault=='negative':p['probabilities']=[-.1,.1,1.]
    if fault=='nan':p['probabilities']=[float('nan'),.1,.9]
    if fault=='sum':p['probabilities']=[.2,.2,.2]
    if fault=='tie':p.update(probabilities=[.5,.5,0.],predicted_label=LABELS[1])
    if fault=='missing_condition':rows[0]['conditions'].pop('detail')
    if fault=='error_shape':rows[0]['status']='error'
    with pytest.raises(ValueError):mod().summarize_challenger(items,rows)


def test_first_label_tie_and_group_weighting():
    items,rows=fixture()
    rows[0]['conditions']['preview'].update(probabilities=[.5,.5,0.],predicted_label=LABELS[0])
    assert mod().summarize_challenger(items,rows)['conditions']['preview']['pooled']['correct_count']==2
    # Only the two-image group is correct: 2/4 images but 1/3 groups.
    for i,index in enumerate([0,0,0,0]):
        p=[0.,0.,0.];p[index]=1.
        rows[i]['conditions']['preview']=dict(probabilities=p,predicted_label=LABELS[index])
    report=mod().summarize_challenger(items,rows)['conditions']['preview']
    assert report['pooled']['accuracy']==.5
    assert report['equal_group']['accuracy']==pytest.approx(1/3)
    assert report['equal_group']['confusion_matrix'][0][0]==pytest.approx(1.)


def execution_fixture(tmp_path,monkeypatch):
    import torch
    items,rows=fixture()
    train=[dict(r,image_id='train-'+r['image_id'],group_id='train-'+r['group_id'],split='train') for r in items]
    cache_path=tmp_path/'cache.pt';cache_path.write_bytes(b'generated cache')
    checkpoint=tmp_path/'selected.pt';checkpoint.write_bytes(b'generated head state')
    binding=dict(cache_sha256=hashlib.sha256(cache_path.read_bytes()).hexdigest(),
        source_manifest_sha256='a'*64,source_items_sha256='b'*64,encoder_sha256='c'*64,
        labels=LABELS,synthetic=True,image_size=224,feature_dim=576,code_sha256s={'fixture.py':'d'*64})
    payload=dict(binding,schema_version=1,method_id='leaf_challenger_features_v1',items=train+items,
        overview=torch.arange(8,dtype=torch.float32)[:,None].expand(8,576),regions=torch.zeros(8,9,576))
    metadata=dict(binding,schema_version=1,method_id='leaf_challenger_heads_v1',complete=True,
        checkpoint_sha256=hashlib.sha256(checkpoint.read_bytes()).hexdigest(),config={'threads':2},
        model_config={'feature_dim':576,'hidden_dim':128},parameter_count=1)
    calls=[]
    class Model(torch.nn.Module):
        def __init__(self):
            super().__init__();self.p=torch.nn.Parameter(torch.ones(1))
        def forward(self,overview,regions):
            index=int(overview[0,0])-4;calls.append(index)
            if index<0:pytest.fail('training features entered evaluation')
            return dict(index=index,gate_features=torch.zeros(1,12))
        def gate(self,features):return torch.zeros(1)
    model=Model()
    def decide(outputs,gate_values):
        index=outputs['index']
        return dict({c:dict(predictions=torch.tensor([LABELS.index(rows[index]['conditions'][c]['predicted_label'])]),
            scores=torch.tensor([rows[index]['conditions'][c]['probabilities']])) for c in CONDITIONS},
            gate_values=gate_values,actions=torch.tensor([False]),detail_available=torch.tensor([True]))
    monkeypatch.setitem(sys.modules,'experiments.leaf_reference.challenger_features',
        SimpleNamespace(load_feature_cache=lambda path,synthetic=False:(payload,binding)))
    monkeypatch.setitem(sys.modules,'experiments.leaf_reference.challenger_train',
        SimpleNamespace(load_challenger=lambda path:(model,metadata)))
    monkeypatch.setitem(sys.modules,'experiments.leaf_reference.challenger',SimpleNamespace(decide=decide))
    return cache_path,checkpoint,payload,metadata,model,calls


def test_evaluator_publishes_all_rows_and_bound_outputs(tmp_path,monkeypatch):
    cache,checkpoint,payload,metadata,model,calls=execution_fixture(tmp_path,monkeypatch)
    out=tmp_path/'evaluation'
    report=mod().evaluate_challenger(cache,checkpoint,out,synthetic=True)
    assert calls==[0,1,2,3]
    assert set(p.name for p in out.iterdir())=={'predictions.jsonl','report.json','binding.json'}
    rows=[json.loads(line) for line in (out/'predictions.jsonl').read_text().splitlines()]
    assert len(rows)==4 and all(row['split']=='validation' for row in rows)
    assert all(not {'label_id','truth','true_label_id'}&row.keys() for row in rows)
    assert report['conditions']['correction']['pooled']['correct_count']==4
    binding=json.loads((out/'binding.json').read_text())
    for name,digest in binding['output_sha256s'].items():
        assert hashlib.sha256((out/name).read_bytes()).hexdigest()==digest
    before={p.name:p.read_bytes() for p in out.iterdir()}
    with pytest.raises(ValueError):mod().evaluate_challenger(cache,checkpoint,out,synthetic=True)
    assert before=={p.name:p.read_bytes() for p in out.iterdir()}


@pytest.mark.parametrize('field',['cache_sha256','source_manifest_sha256','source_items_sha256',
    'encoder_sha256','labels','synthetic','complete','checkpoint_sha256'])
def test_ancestry_mismatch_refuses_before_inference_publication(tmp_path,monkeypatch,field):
    cache,checkpoint,payload,metadata,model,calls=execution_fixture(tmp_path,monkeypatch)
    metadata[field]=LABELS[::-1] if field=='labels' else False if field in ('synthetic','complete') else 'e'*64
    with pytest.raises(ValueError):mod().evaluate_challenger(cache,checkpoint,tmp_path/'no',synthetic=True)
    assert not calls and not (tmp_path/'no').exists()


def test_heldout_cache_and_prediction_errors(tmp_path,monkeypatch):
    cache,checkpoint,payload,metadata,model,calls=execution_fixture(tmp_path,monkeypatch)
    payload['items'][0]['split']='test'
    with pytest.raises(ValueError):mod().evaluate_challenger(cache,checkpoint,tmp_path/'no',synthetic=True)
    assert not calls and not (tmp_path/'no').exists()
    payload['items'][0]['split']='train'
    original=model.forward
    def sometimes(overview,regions):
        if int(overview[0,0])==5:raise RuntimeError('generated inference failure')
        return original(overview,regions)
    model.forward=sometimes
    report=mod().evaluate_challenger(cache,checkpoint,tmp_path/'errors',synthetic=True)
    assert report['complete'] is True
    for condition in report['conditions'].values():
        assert condition['pooled']['n_images']==4 and condition['pooled']['status_counts']['error']==1


def test_actual_generated_cache_fit_evaluate_cli(tmp_path):
    from tests.leaf_reference._support.challenger_train import cache
    from experiments.leaf_reference.challenger_train import fit_challenger
    path=cache(tmp_path)
    fit_challenger(path,tmp_path/'fit',epochs=1,gate_epochs=1,synthetic=True)
    output=tmp_path/'evaluation'
    assert mod().main(['--cache',str(path),'--checkpoint',str(tmp_path/'fit/selected.pt'),
        '--output',str(output),'--synthetic'])==0
    report=json.loads((output/'report.json').read_text())
    assert report['complete'] and report['population_count']==12
    assert report['execution']['head_parameter_count']>0
    rows=[json.loads(line) for line in (output/'predictions.jsonl').read_text().splitlines()]
    assert all(r['status']=='valid' and r['detail_available'] for r in rows)
    for row in rows:
        a=row['conditions']['preview']['probabilities'];b=row['conditions']['detail']['probabilities']
        assert row['conditions']['fusion']['probabilities']==pytest.approx([(x+y)/2 for x,y in zip(a,b)])
        chosen='fusion' if row['gate_value']>0 else 'preview'
        assert row['action']==chosen and row['conditions']['correction']==row['conditions'][chosen]
    for condition in report['conditions'].values():
        for ref in ('preview','fusion'):
            paired=condition['paired_vs_'+ref]
            delta=condition['pooled']['correct_count']-report['conditions'][ref]['pooled']['correct_count']
            assert paired['repaired']-paired['harmed']==delta


def test_help_and_analytical_import_need_no_ml_or_network():
    script='''
import builtins,socket
original=builtins.__import__
def guard(name,*a,**kw):
    if name.split('.')[0] in {'torch','torchvision','transformers','PIL'}:raise AssertionError(name)
    return original(name,*a,**kw)
builtins.__import__=guard
socket.socket=lambda *a,**kw: (_ for _ in ()).throw(AssertionError('network'))
from experiments.leaf_reference.challenger_evaluate import main
main(['--help'])
'''
    result=subprocess.run([sys.executable,'-B','-c',script],capture_output=True,text=True)
    assert result.returncode==0,result.stderr
