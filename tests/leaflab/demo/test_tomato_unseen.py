import hashlib
import importlib
import io
import json
from pathlib import Path
import subprocess
import sys

import pytest
from PIL import Image


def subject():
    assert importlib.util.find_spec('experiments.tomato_unseen') is not None, 'Frozen unseen-photo evaluator missing'
    return importlib.import_module('experiments.tomato_unseen')


def cohort(tmp_path):
    records=[]
    for i,label in enumerate(('early_blight','late_blight','leaf_mold')):
        stream=io.BytesIO();Image.new('RGB',(24,20),(10+i,50,80)).save(stream,format='PNG')
        raw=stream.getvalue();p=tmp_path/f'{i}.png';p.write_bytes(raw)
        records.append(dict(id=f'case-{i}',label=label,path=p.name,sha256=hashlib.sha256(raw).hexdigest(),bytes=len(raw),source_id=f'source-{i}',group_id=f'leaf-{i}',source_url='https://example.edu/disease/'+label,image_url='https://example.edu/'+p.name,label_evidence='Publisher specifically labels this tomato leaf.',rights='Private educational evaluation; no public image redistribution.',overlap_status='no_known_overlap'))
    review=dict(schema='leaflab_tomato_unseen_overlap_review_v1',status='screened',accepted=records)
    review_raw=json.dumps(review,sort_keys=True).encode();(tmp_path/'overlap-review.json').write_bytes(review_raw)
    return dict(schema='leaflab_tomato_unseen_cohort_v1',frozen=True,selection='Source and eligibility only; no model predictions used.',overlap_review_path='overlap-review.json',overlap_review_sha256=hashlib.sha256(review_raw).hexdigest(),records=records)


def test_admits_original_bytes_and_freezes_all_inputs_before_any_prediction(tmp_path):
    m=subject();doc=cohort(tmp_path)
    assert len(m.admit_cohort(tmp_path,doc))==3
    (tmp_path/'2.png').write_bytes(b'changed')
    calls=[]
    with pytest.raises(ValueError,match='identity'):
        m.score_cohort(tmp_path,doc,lambda raw,request:calls.append(request))
    assert calls==[]


def test_rejects_repeated_photo_unknown_label_or_unfrozen_source(tmp_path):
    m=subject();doc=cohort(tmp_path)
    doc['records'][1]['sha256']=doc['records'][0]['sha256']
    with pytest.raises(ValueError):m.admit_cohort(tmp_path,doc)


def test_authenticates_actual_overlap_review_and_its_exact_cohort_decisions(tmp_path):
    m=subject();doc=cohort(tmp_path)
    (tmp_path/'overlap-review.json').write_bytes(b'{}')
    with pytest.raises(ValueError,match='review'):
        m.admit_cohort(tmp_path,doc)
    doc=cohort(tmp_path);doc['records'][0]['source_url']='https://another.edu/new-label'
    with pytest.raises(ValueError,match='review'):
        m.admit_cohort(tmp_path,doc)
    doc=cohort(tmp_path);doc['records'][1]['label']='healthy'
    with pytest.raises(ValueError):m.admit_cohort(tmp_path,doc)
    doc=cohort(tmp_path);doc['frozen']=False
    with pytest.raises(ValueError):m.admit_cohort(tmp_path,doc)
    doc=cohort(tmp_path);doc['records'][1]['overlap_status']='uncertain'
    with pytest.raises(ValueError):m.admit_cohort(tmp_path,doc)


def test_summary_reports_late_blight_misses_and_preserves_all_directions():
    m=subject()
    rows=[dict(id='a',label='early_blight',predicted_label='early_blight',probabilities=[.8,.1,.1],source_id='s1',group_id='g1'),dict(id='b',label='late_blight',predicted_label='early_blight',probabilities=[.97,.02,.01],source_id='s2',group_id='g2'),dict(id='c',label='leaf_mold',predicted_label='late_blight',probabilities=[.1,.7,.2],source_id='s3',group_id='g3')]
    result=m.summarise(rows)
    assert result['photos']==3 and result['correct']==1
    assert result['by_class']['late_blight']==dict(n=1,correct=0,recall=0.0)
    assert result['confusion']['late_blight']['early_blight']==1
    assert result['confusion']['leaf_mold']['late_blight']==1
    assert result['wrong_ids']==['b','c'] and result['groups']==3


def test_execution_never_overwrites_or_repeats_a_completed_or_uncertain_attempt(tmp_path):
    m=subject();doc=cohort(tmp_path);out=tmp_path/'run';out.mkdir();(out/'execution-start.json').write_text('{}')
    calls=[]
    with pytest.raises(ValueError,match='already exists'):
        m.execute(tmp_path,doc,out,scorer=lambda raw,request:calls.append(request))
    assert calls==[]


def test_fingerprints_find_resized_or_mirrored_public_photo(tmp_path):
    m=subject();img=Image.new('RGB',(96,64))
    for y in range(64):
        for x in range(96):img.putpixel((x,y),((x*x+y*3)%256,(x*7+y*y)%256,(x+y*2)%256))
    a=m.fingerprints(img)
    resized=img.resize((192,128))
    b=m.fingerprints(resized.transpose(Image.Transpose.FLIP_LEFT_RIGHT))
    assert min((int(x,16)^int(y,16)).bit_count() for x in a['dhash_variants'] for y in b['dhash_variants'])<=2


def test_direct_runner_preserves_clean_legacy_namespace_without_native_inference():
    # Running with -m experiments.tomato_unseen creates an unadmitted parent
    # namespace. Direct script execution leaves legacy admission in control.
    root=Path(__file__).resolve().parents[3]
    code="""import runpy,sys
from pathlib import Path
from leaflab.models.legacy import LegacyScope
runpy.run_path('experiments/tomato_unseen.py',run_name='a072_harness_check')
assert 'experiments' not in sys.modules
LegacyScope(Path.cwd()).check()
print('clean_namespace; no_model_inference')
"""
    result=subprocess.run([sys.executable,'-B','-c',code],cwd=root,text=True,capture_output=True)
    assert result.returncode==0,result.stderr
    assert result.stdout.strip()=='clean_namespace; no_model_inference'
