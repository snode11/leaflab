"""Generated trace/metadata contracts, without image inference or model imports."""
import copy
import importlib
import itertools
import json
import hashlib
from pathlib import Path
import subprocess
import sys
import pytest

LABELS=['early_blight','late_blight','leaf_mold']
BOXES=[(x,y,x+.5,y+.5) for y in (0,.25,.5) for x in (0,.25,.5)]
PAIRS=list(itertools.combinations(range(9),2))


def module():
    return importlib.import_module('experiments.leaf_reference.investigator_evaluate')


def trace():
    scores=[.7,.2,.1]
    return dict(schema_version=1,method_id='leaf_investigator_v1',policy='learned',manual=False,
        labels=LABELS,max_steps=1,image_size=224,stop_on_nonpositive=False,stop_reason='budget_exhausted',status='valid',
        predicted_label=LABELS[0],scores=scores,unique_regions=[0,1],elapsed_seconds=.2,
        steps=[dict(index=0,pair_id=None,region_ids=[],boxes=[],scores=[.2,.7,.1],predicted_label=LABELS[1]),
            dict(index=1,pair_id=0,region_ids=[0,1],boxes=[list(BOXES[0]),list(BOXES[1])],
                 scores=scores,predicted_label=LABELS[0],predicted_utility=.3,new_encodings=2)])


def test_valid_trace_and_overlapping_pair_cache_counts():
    t=trace(); assert module().validate_trace(t) is None
    t['max_steps']=2; t['unique_regions']=[0,1,2]
    t['steps'].append(dict(t['steps'][1],index=2,pair_id=1,region_ids=[0,2],
                          boxes=[list(BOXES[0]),list(BOXES[2])],new_encodings=1))
    assert module().validate_trace(t) is None


@pytest.mark.parametrize('fault',['labels','schema','maxsteps','manual','policy','stopflag','duplicate',
    'pair','box','regions','count','index','overview','final','nan','negative','sum','label','status','elapsed','stop'])
def test_malformed_trace_refused(fault):
    t=trace()
    if fault=='labels': t['labels']=LABELS[::-1]
    if fault=='schema': t['schema_version']=True
    if fault=='maxsteps': t['max_steps']=4
    if fault=='manual': t['manual']='false'
    if fault=='policy': t['policy']='oracle'
    if fault=='stopflag': t.pop('stop_on_nonpositive')
    if fault=='duplicate':
        t['max_steps']=2; t['steps'].append(dict(t['steps'][1],index=2,new_encodings=0))
    if fault=='pair': t['steps'][1]['pair_id']=36
    if fault=='box': t['steps'][1]['boxes'][0]=[0,0,1,1]
    if fault=='regions': t['unique_regions']=[0,1,2]
    if fault=='count': t['steps'][1]['new_encodings']=1
    if fault=='index': t['steps'][1]['index']=0
    if fault=='overview': t['steps'][0]['region_ids']=[0]
    if fault=='final': t['scores']=[.8,.1,.1]
    if fault=='nan': t['steps'][1]['predicted_utility']=float('nan')
    if fault=='negative': t['steps'][0]['scores']=[1.1,-.2,.1]
    if fault=='sum': t['steps'][0]['scores']=[.1,.1,.1]
    if fault=='label': t['steps'][0]['predicted_label']=LABELS[0]
    if fault=='status': t['status']='inconclusive'
    if fault=='elapsed': t['elapsed_seconds']=-1
    if fault=='stop': t['stop_reason']='nonpositive_utility'
    with pytest.raises(ValueError): module().validate_trace(t)


def test_inconclusive_preserves_forced_choice_and_manual_is_separate():
    t=trace(); t.update(status='inconclusive',scores=[.45,.4,.15]);t['steps'][-1]['scores']=t['scores']
    assert module().validate_trace(t) is None
    t.update(manual=True,stop_reason='manual_complete')
    assert module().validate_trace(t) is None


def test_partial_error_trace_is_not_a_valid_runtime_trace():
    t=trace();t.update(status='error',scores=None,predicted_label=None,stop_reason='error',unique_regions=[])
    t['steps']=t['steps'][:1]
    with pytest.raises(ValueError): module().validate_trace(t)


def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False).encode()


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def save(path,value):
    path.write_bytes(canonical(value)+b'\n')


def fixture(tmp_path):
    from test_relative_evaluate import fixture as validation_fixture
    manifest,_,document,_,_=validation_fixture(tmp_path)
    predictions=tmp_path/'investigator.jsonl'; rows=[]
    for item in document['items']:
        rows.append(dict(schema_version=1,method_id='leaf_investigator_v1',labels=LABELS,synthetic=True,
            **{k:item[k] for k in ('image_id','dataset_id','group_id','image_sha256','split')},
            status='valid',trace=trace(),error=None))
    binding=dict(schema_version=1,method_id='leaf_investigator_v1',labels=LABELS,synthetic=True,
        manifest_sha256=sha(manifest.read_bytes()),validation_items_sha256=sha(canonical(document['items'])),
        source_manifest_sha256='b'*64,checkpoint_sha256='c'*64,code_sha256s={'investigator_runtime.py':'d'*64},
        config=dict(policy='learned',manual=False,max_steps=1,image_size=224,stop_on_nonpositive=False,seed=20260924))
    publish(predictions,rows,binding)
    return manifest,predictions,rows,binding


def publish(path,rows,binding):
    raw=b''.join(canonical(r)+b'\n' for r in rows); path.write_bytes(raw)
    save(Path(str(path)+'.binding.json'),dict(binding,output_sha256=sha(raw)))


def test_evaluation_initial_final_pairs_denominators_and_costs(tmp_path):
    manifest,pred,rows,binding=fixture(tmp_path)
    # Six truths: class0,1,2 twice. Four valid traces, one error, one missing.
    rows.pop(); rows[-1].update(status='error',trace=None,error='nonfinite inference')
    publish(pred,rows,binding)
    out=tmp_path/'report.json'; result=module().evaluate_investigator(manifest,pred,out,synthetic=True)
    assert result['population_count']==6 and not result['complete']
    p=result['pooled']
    assert p['initial']['correct_count']==1 and p['final']['correct_count']==2
    assert p['paired']==dict(rescued=2,harmed=1,both_correct=0,both_wrong=3)
    assert p['final']['status_counts']=={'error':1,'missing':1,'valid':4}
    assert p['effort']['pair_acquisitions_total']==4 and p['effort']['unique_crop_encodings_total']==8
    assert p['effort']['observed_trace_count']==4 and p['effort']['unobserved_count']==2
    assert p['effort']['elapsed_seconds_total']==pytest.approx(.8)
    assert result['comparison_mode']=='fixed_budget'
    assert set(result['sources'])=={'plantseg','plantvillage'}
    before=out.read_bytes();module().evaluate_investigator(manifest,pred,out,synthetic=True)
    assert out.read_bytes()==before


@pytest.mark.parametrize('mode',['manual','cost_adaptive'])
def test_modes_are_named_separately_and_ambiguity_keeps_argmax(tmp_path,mode):
    manifest,pred,rows,binding=fixture(tmp_path)
    for row in rows:
        t=row['trace'];t.update(scores=[.45,.4,.15],status='inconclusive')
        t['steps'][-1]['scores']=t['scores']
        if mode=='manual':t.update(manual=True,stop_reason='manual_complete')
        else:t['stop_on_nonpositive']=True
    binding['config'].update(manual=mode=='manual',stop_on_nonpositive=mode=='cost_adaptive')
    publish(pred,rows,binding)
    result=module().evaluate_investigator(manifest,pred,tmp_path/'mode.json',synthetic=True)
    assert result['comparison_mode']==mode
    assert result['pooled']['final']['correct_count']==2
    assert result['pooled']['ambiguity']['inconclusive_count']==6
    assert result['pooled']['ambiguity']['conclusive_coverage']==0


@pytest.mark.parametrize('fault',['duplicate','unknown','truth','group','labels','mixed_manual','mixed_policy',
    'mixed_budget','mixed_stopping','error_trace','error_missing','binding','training','validation','synthetic','nonvalidation'])
def test_bad_prediction_or_binding_refuses_publication(tmp_path,fault):
    manifest,pred,rows,binding=fixture(tmp_path)
    if fault=='duplicate':rows.append(copy.deepcopy(rows[0]))
    if fault=='unknown':rows[0]['image_id']='unknown'
    if fault=='truth':rows[0]['true_label_id']=LABELS[0]
    if fault=='group':rows[0]['group_id']='different'
    if fault=='labels':rows[0]['labels']=LABELS[::-1]
    if fault=='mixed_manual':rows[0]['trace'].update(manual=True,stop_reason='manual_complete')
    if fault=='mixed_policy':rows[0]['trace']['policy']='random'
    if fault=='mixed_budget':rows[0]['trace']['max_steps']=2;rows[0]['trace']['stop_on_nonpositive']=True;rows[0]['trace']['stop_reason']='nonpositive_utility'
    if fault=='mixed_stopping':rows[0]['trace']['stop_on_nonpositive']=True
    if fault=='error_trace':rows[0].update(status='error',error='failure')
    if fault=='error_missing':rows[0].update(status='error',trace=None,error=None)
    if fault=='training':binding['source_manifest_sha256']='bad'
    if fault=='validation':binding['validation_items_sha256']='e'*64
    if fault=='synthetic':rows[0]['synthetic']=False
    if fault=='nonvalidation':
        doc=json.loads(manifest.read_text());doc['items'][0]['split']='test';save(manifest,doc)
        binding['manifest_sha256']=sha(manifest.read_bytes())
    publish(pred,rows,binding)
    if fault=='binding':pred.write_bytes(pred.read_bytes()+b'\n')
    with pytest.raises(ValueError):module().evaluate_investigator(manifest,pred,tmp_path/'no.json',synthetic=True)
    assert not (tmp_path/'no.json').exists()


def test_zero_budget_empty_manual_and_adaptive_stop():
    t=trace();t.update(max_steps=0,unique_regions=[],scores=t['steps'][0]['scores'],predicted_label=LABELS[1])
    t['steps']=t['steps'][:1];module().validate_trace(t)
    t.update(manual=True,stop_reason='manual_complete');module().validate_trace(t)
    t.update(manual=False,max_steps=3,stop_on_nonpositive=True,stop_reason='nonpositive_utility');module().validate_trace(t)


def test_empty_stream_denominator_and_no_heavy_imports(tmp_path):
    manifest,pred,_,binding=fixture(tmp_path);publish(pred,[],binding)
    script=f'''
import builtins,socket
original=builtins.__import__
def guard(name,*args,**kwargs):
    if name.split('.')[0] in {{'torch','torchvision','transformers'}}:raise AssertionError(name)
    return original(name,*args,**kwargs)
builtins.__import__=guard
socket.socket=lambda *a,**k: (_ for _ in ()).throw(AssertionError('network'))
from experiments.leaf_reference.investigator_evaluate import evaluate_investigator
r=evaluate_investigator({str(manifest)!r},{str(pred)!r},{str(tmp_path/'empty.json')!r},synthetic=True)
assert r['pooled']['final']['status_counts']=={{'missing':6}}
assert r['pooled']['final']['accuracy']==0
'''
    result=subprocess.run([sys.executable,'-B','-c',script],capture_output=True,text=True)
    assert result.returncode==0,result.stderr


@pytest.mark.parametrize('options',[dict(policy='learned',stop_on_nonpositive=False),
    dict(policy='learned',stop_on_nonpositive=True),dict(policy='fixed'),dict(policy='random'),
    dict(policy='preview_contrast'),dict(manual_pairs=[3,9]),dict(manual_pairs=[]),dict(max_steps=0)])
def test_actual_runtime_trace_with_generated_image_and_tiny_fake(options):
    from PIL import Image
    from test_investigator_runtime import TinyExaminer
    from experiments.leaf_reference.investigator_runtime import investigate
    result=investigate(TinyExaminer(utility=-.1),Image.new('RGB',(32,48)),**options)
    assert module().validate_trace(result) is None


@pytest.mark.parametrize('value',[None,True,-1,63,449,224.0])
def test_trace_rejects_missing_or_unsupported_image_size(value):
    t=trace()
    if value is None:t.pop('image_size')
    else:t['image_size']=value
    with pytest.raises(ValueError):module().validate_trace(t)


@pytest.mark.parametrize('value',[None,True,-1,63,449,224.0,64])
def test_binding_image_size_is_valid_and_exactly_matches_trace(tmp_path,value):
    manifest,pred,rows,binding=fixture(tmp_path)
    if value is None:binding['config'].pop('image_size')
    else:binding['config']['image_size']=value
    publish(pred,rows,binding)
    with pytest.raises(ValueError):module().evaluate_investigator(manifest,pred,tmp_path/'no-size.json',synthetic=True)
    assert not (tmp_path/'no-size.json').exists()


@pytest.mark.parametrize('size',[64,224,448])
def test_matching_supported_image_size_is_retained(tmp_path,size):
    manifest,pred,rows,binding=fixture(tmp_path)
    binding['config']['image_size']=size
    for row in rows:row['trace']['image_size']=size
    publish(pred,rows,binding)
    result=module().evaluate_investigator(manifest,pred,tmp_path/'size.json',synthetic=True)
    assert result['config']['image_size']==size
