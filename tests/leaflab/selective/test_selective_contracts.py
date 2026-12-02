import pytest
from leaflab.selective.contracts import TASK_TEXTS, CONTRAST_TEXTS, summarize_reference_rows, validate_result


def test_exact_frozen_bank():
    assert TASK_TEXTS==('a photograph of a tomato leaf with early blight.',
        'a photograph of a tomato leaf with late blight.','a photograph of a tomato leaf with leaf mold.')
    assert CONTRAST_TEXTS==('a photograph of a healthy tomato leaf.',
        'a photograph of a tomato leaf with another disease.',
        'a photograph of a leaf from another kind of plant.','a photograph of a tomato fruit.',
        'a photograph of a plant stem.',
        'a photograph of a whole plant rather than a close view of a leaf.',
        'a photograph of an object that is not a plant.')


def rows():
    return [dict(sample_id=str(i),source='source',group_id='mixed' if i in (0,2) else str(i),
        reference_scope=scope,true_label=truth,action=action,predicted_label=label)
        for i,(scope,truth,action,label) in enumerate([
            ('S','early_blight','predicted','early_blight'),
            ('S','leaf_mold','predicted','early_blight'),
            ('U',None,'predicted','early_blight'),('unknown',None,'failure',None)])]


def test_distinct_denominators_and_mixed_group():
    r=summarize_reference_rows(rows())
    assert r['arrivals']==4 and r['risk']==.5 and r['unsupported_acceptance']==1
    assert r['correct_yield']==.25 and r['failures']==1
    assert r['groups']['source']['mixed']==2


def test_reject_all_is_not_zero_risk():
    data=rows()
    for r in data:r.update(action='withheld',predicted_label=None)
    r=summarize_reference_rows(data)
    assert r['risk'] is None and r['correct_yield']==0 and r['supported_coverage']==0
    with pytest.raises(ValueError):summarize_reference_rows(data+[data[0]])


def test_result_cannot_smuggle_disease_on_withholding():
    with pytest.raises(ValueError):validate_result({'status':'withheld_scope','predicted_label':None})


def test_nested_predicted_label_cannot_be_hidden_in_withheld_identity(tmp_path):
    from leaflab.selective.runtime import check_image
    from selective_generated import Scope,Specialist,generated_policy
    from test_app_storage import image_bytes
    result=check_image(image_bytes(),policy=generated_policy(),legacy_root=tmp_path,
        scope_factory=lambda root:Scope(root,score=-.9),specialist_factory=Specialist)
    # Detached nested identities must not carry an unpublished disease label.
    result['policy']['scope_identity']['predicted_label']='early_blight'
    result['scope_identity']['predicted_label']='early_blight'
    with pytest.raises(ValueError):validate_result(result)


@pytest.mark.parametrize('changes',[
    'zero_all',
    {'image_attempts':0,'image_completed':9,'image_failed':3},
    {'specialist_attempts':7,'specialist_completed':7,'specialist_loads':8},
    {'text_encodes':11},
    {'scope_loads':1,'scope_load_attempts':0},
    {'image_failed':1},
    {'specialist_failed':1},
    {'text_encodes':9},
    {'image_attempts':0,'image_completed':0},
    {'specialist_attempts':0,'specialist_completed':0,'specialist_load_attempts':0,'specialist_loads':0},
    {'specialist_load_attempts':0,'specialist_loads':0},
    {'text_cache_hits':1},
])
def test_review_i1_contradictory_one_image_evidence_refuses(tmp_path,changes):
    from test_selective_runtime import run
    result,_,_=run(tmp_path)
    if changes=='zero_all':changes={key:0 for key in result['counts']}
    result['counts'].update(changes)
    with pytest.raises(ValueError):validate_result(result)


@pytest.mark.parametrize('changes',[
    {'specialist_skipped':0},
    {'specialist_attempts':1,'specialist_completed':1},
    {'specialist_load_attempts':1,'specialist_loads':1},
])
def test_review_i1_scope_withholding_requires_skip_without_specialist_work(tmp_path,changes):
    from test_selective_runtime import run
    result,_,_=run(tmp_path,score=-.9);result['counts'].update(changes)
    with pytest.raises(ValueError):validate_result(result)


def test_review_i2_cross_source_connected_component_refuses():
    data=rows();data[2]['source']='other-source'
    with pytest.raises(ValueError):summarize_reference_rows(data)


def test_review_i2_same_source_mixed_scope_component_stays_whole():
    data=rows();data[3]['group_id']='mixed'
    result=summarize_reference_rows(data)
    assert result['groups']=={'source':{'mixed':3,'1':1}}
    assert result['supported']==2 and result['unsupported']==1 and result['unknown']==1
