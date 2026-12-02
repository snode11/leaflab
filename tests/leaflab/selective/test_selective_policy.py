from copy import deepcopy
import math
import pytest
from leaflab.selective.policy import FrozenCDF, policy_from_dict, score_scope, decide
from selective_generated import policy_document, generated_policy


def test_right_continuous_duplicate_cdf():
    cdf=FrozenCDF((.1,.2,.2,.5))
    assert cdf.percentile(.2)==.75
    assert cdf.percentile(0)==0 and cdf.percentile(1)==1


@pytest.mark.parametrize('values',[(),(.2,.1),(True,),(.1,math.nan),(.1,math.inf)])
def test_bad_cdf(values):
    with pytest.raises(ValueError):FrozenCDF(values)


def test_bank_score_and_conjunction():
    p=generated_policy(); c=(.6,.4,.3)+(.1,)*7
    assert score_scope(c)==.5
    r=decide(p,c,(.8,.1,.1))
    assert r['status']=='predicted' and r['q']==min(r['scope_percentile'],r['msp_percentile'])
    assert decide(p,c,None)['status']=='needs_specialist'
    assert decide(p,(0.,)*3+(.8,)*7,None)['status']=='withheld_scope'
    assert decide(p,c,(.34,.33,.33))['status']=='withheld_uncertainty'


def test_exact_ties_pass_without_batch_coordinates():
    p=generated_policy(); d=policy_document(); s=d['scope_reference'][1]
    c=(s, -1., -1.)+(0.,)*7
    r=decide(p,c,(d['msp_reference'][1],.24,.22))
    assert r['q']==.2 and r['status']=='predicted'
    assert decide(p,c,(d['msp_reference'][1],.24,.22))==r


def test_full_signal_scope_priority_keeps_both_flags():
    r=decide(generated_policy(),(-.9,)*3+(.5,)*7,(.34,.33,.33))
    assert r['status']=='withheld_scope' and r['uncertainty_failed'] is True


@pytest.mark.parametrize('change',['order','kind','groups','cdf','tau','bool'])
def test_policy_changes_refuse(change):
    d=deepcopy(policy_document())
    if change=='order':d['task_texts'].reverse()
    if change=='kind':d['kind']='diagnostic_panel'
    if change=='groups':d['calibration']['evaluation_group_ids']=['g1']
    if change=='cdf':d['scope_reference'][0]=-.6
    if change=='tau':d['tau']=.1
    if change=='bool':d['tau']=True
    with pytest.raises(ValueError):policy_from_dict(d)


def test_policy_is_detached_and_immutable():
    d=policy_document();p=policy_from_dict(d);d['calibration']['scope_scores'][0]=99
    assert p.to_dict()['calibration']['scope_scores'][0]==-.5
    with pytest.raises(Exception):p.tau=.9


@pytest.mark.parametrize('c,p',[((.1,)*9,(.8,.1,.1)),((math.nan,)*10,(.8,.1,.1)),((.1,)*10,(.8,.3,.1)),((.1,)*10,(True,0.,0.))])
def test_invalid_scores_refuse(c,p):
    with pytest.raises(ValueError):decide(generated_policy(),c,p)
