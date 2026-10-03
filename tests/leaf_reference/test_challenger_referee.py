"""Synthetic frozen-head outputs; no data/model acquisition or real fitting."""
import importlib
import subprocess
import sys

import pytest
import torch


def module():
    return importlib.import_module('experiments.leaf_reference.challenger_referee')


def pack():
    from experiments.leaf_reference.challenger import build_challenger
    torch.manual_seed(13);base=build_challenger(feature_dim=5,hidden_dim=8).eval()
    overview=torch.randn(4,5,requires_grad=True);regions=torch.randn(4,9,5,requires_grad=True)
    return base,overview,regions,module().probe_evidence(base,overview,regions)


def test_exact_leave_one_out_bag_forward_and_feature_order():
    base,o,r,p=pack()
    assert set(p)=={'log_p','log_d','confidence','stress','removal_delta','leave_one_out'}
    expected=[]
    for j in range(9):
        mask=torch.ones(4,9,dtype=torch.bool);mask[:,j]=False
        expected.append(base.detail(r,mask)['logits'].softmax(-1))
    assert torch.equal(p['leave_one_out'],torch.stack(expected,1))
    preview=p['log_p'].exp();detail=p['log_d'].exp();f=(preview+detail)/2
    features=torch.cat((p['confidence'],p['stress']),1);delta=detail[:,None]-p['leave_one_out']
    assert torch.equal(p['removal_delta'],delta)
    assert features.shape==(4,21)
    assert torch.equal(features[:,:3],preview) and torch.equal(features[:,3:6],detail)
    assert torch.equal(features[:,6:9],(preview-detail).abs())
    assert torch.allclose(features[:,9],-(preview*preview.log()).sum(-1)/torch.log(torch.tensor(3.)))
    assert torch.allclose(features[:,10],-(detail*detail.log()).sum(-1)/torch.log(torch.tensor(3.)))
    js=.5*((preview*(preview/f).log()).sum(-1)+(detail*(detail/f).log()).sum(-1))/torch.log(torch.tensor(2.))
    assert torch.allclose(features[:,11],js,atol=1e-7)
    assert torch.equal(features[:,12:15],delta.mean(1))
    assert torch.equal(features[:,15:18],delta.std(1,unbiased=False))
    assert torch.equal(features[:,18:21],delta.abs().amax(1))
    assert all(not value.requires_grad for value in p.values())


def test_zero_initialization_is_exact_fusion_and_22_parameters():
    _,_,_,p=pack()
    for use_stress in (False,True):
        model=module().build_referee(use_stress=use_stress);out=model(p)
        assert set(out)=={'probabilities','alpha','log_probs','logit'}
        assert sum(v.numel() for v in model.parameters())==22
        assert torch.equal(out['alpha'],torch.full((4,),.5))
        assert torch.equal(out['probabilities'],(p['log_p'].exp()+p['log_d'].exp())/2)
        assert torch.allclose(out['log_probs'].exp(),out['probabilities'])


def test_gradients_only_referee_even_if_pack_requires_grad():
    base,o,r,p=pack();model=module().build_referee(use_stress=True)
    p={k:v.clone().requires_grad_() for k,v in p.items()}
    output=model(p);loss=module().referee_loss(output,torch.tensor([0,1,2,1]),torch.ones(4))
    loss.backward()
    assert any(v.grad is not None and v.grad.abs().sum()>0 for v in model.parameters())
    assert all(v.grad is None for v in base.parameters()) and o.grad is None and r.grad is None
    assert all(v.grad is None for v in p.values())


def test_confidence_control_cannot_use_stress_features():
    _,_,_,p=pack();m=module();c=m.build_referee(use_stress=False);e=m.build_referee(use_stress=True)
    with torch.no_grad():
        for model in (c,e): model.linear.weight.fill_(.1);model.linear.bias.fill_(.2)
    changed=dict(p,stress=p['stress']+1)
    assert torch.equal(c(p)['probabilities'],c(changed)['probabilities'])
    assert not torch.equal(e(p)['alpha'],e(changed)['alpha'])


def test_weighted_nll_exact_normalization_no_floor_or_extra_penalty():
    logits=torch.tensor([[0.,-2.,-2.],[-1000.,0.,-2.]],requires_grad=True)
    log_probs=logits.log_softmax(-1)
    out={'log_probs':log_probs,'probabilities':log_probs.exp(),
         'alpha':torch.tensor([0.,1.]),'logit':torch.tensor([-1000.,1000.])}
    weights=torch.tensor([1.,3.]);y=torch.tensor([0,0])
    loss=module().referee_loss(out,y,weights)
    assert float(loss.detach())==pytest.approx(float((-(log_probs[:,0].detach())*weights).sum()/4))
    assert loss>700  # no probability floor clips this tail
    loss.backward();assert torch.isfinite(logits.grad).all()
    assert float(module().referee_loss(out,y,weights*7).detach())==pytest.approx(float(loss.detach()),rel=1e-6)


def test_stable_extreme_log_mixture_has_finite_policy_gradients():
    _,_,_,p=pack();model=module().build_referee(use_stress=True)
    p=dict(p,log_p=torch.tensor([[0.,-1000.,-2000.]]).repeat(4,1),
           log_d=torch.tensor([[0.,-2000.,-1000.]]).repeat(4,1))
    out=model(p)
    expected=torch.logaddexp(p['log_p'],p['log_d'])-torch.log(torch.tensor(2.))
    assert torch.allclose(out['log_probs'],expected)
    loss=module().referee_loss(out,torch.tensor([1,2,1,2]),torch.ones(4))
    assert loss>900
    loss.backward()
    assert all(torch.isfinite(v.grad).all() for v in model.parameters())


def test_permutation_consistent_stress_and_replay():
    base,o,r,p=pack();order=torch.tensor([8,2,4,5,0,1,6,3,7])
    reordered=module().probe_evidence(base,o,r[:,order])
    assert torch.allclose(reordered['stress'],p['stress'],atol=1e-6)
    assert torch.allclose(reordered['leave_one_out'],p['leave_one_out'][:,order],atol=1e-6)
    assert torch.equal(module().probe_evidence(base,o,r)['confidence'],p['confidence'])


@pytest.mark.parametrize('fault',['mode','training_base','shape','nan','dtype'])
def test_invalid_evidence_boundary(fault):
    from experiments.leaf_reference.challenger import build_challenger
    m=module();base=build_challenger(feature_dim=5,hidden_dim=8).eval();o=torch.zeros(2,5);r=torch.zeros(2,9,5)
    if fault=='mode':
        with pytest.raises(ValueError):m.build_referee(use_stress='other')
        return
    if fault=='training_base':base.train()
    if fault=='shape':r=r[:,:8]
    if fault=='nan':o[0,0]=float('nan')
    if fault=='dtype':r=r.double()
    with pytest.raises(ValueError):m.probe_evidence(base,o,r)


@pytest.mark.parametrize('fault',['target','weights','zero_weights','nan','probabilities','alpha'])
def test_invalid_loss_boundary(fault):
    log_probs=torch.zeros(2,3).log_softmax(-1)
    out={'probabilities':log_probs.exp(),'log_probs':log_probs,
         'alpha':torch.full((2,),.5),'logit':torch.zeros(2)};y=torch.tensor([0,1]);w=torch.ones(2)
    if fault=='target':y=torch.tensor([0,3])
    if fault=='weights':w[0]=-1
    if fault=='zero_weights':w.zero_()
    if fault=='nan':out['probabilities'][0,0]=float('nan')
    if fault=='probabilities':out['probabilities'].zero_()
    if fault=='alpha':out['alpha']=torch.zeros(2,1)
    with pytest.raises(ValueError):module().referee_loss(out,y,w)


def test_two_candidate_equivalence_to_redundant_three_candidate_mix():
    _,_,_,p=pack();a,b,c=.2,.3,.5;alpha=b+c/2
    preview=p['log_p'].exp();detail=p['log_d'].exp()
    triple=a*preview+b*detail+c*(preview+detail)/2
    assert torch.allclose(triple,(1-alpha)*preview+alpha*detail)


def test_lazy_import():
    subprocess.run([sys.executable,'-B','-c',"import sys; import experiments.leaf_reference.challenger_referee; assert not any(k in sys.modules for k in ('torch','torchvision','PIL'))"],check=True)
