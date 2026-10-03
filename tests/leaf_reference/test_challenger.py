"""Generated feature tensors only: independence, masking and correction contracts."""
import importlib
import subprocess
import sys

import pytest
import torch


def module():
    return importlib.import_module('experiments.leaf_reference.challenger')


def fixture():
    torch.manual_seed(7)
    model=module().build_challenger(feature_dim=6,hidden_dim=8).eval()
    return model,torch.randn(4,6),torch.randn(4,9,6)


def test_shapes_probability_fusion_and_determinism():
    m,o,r=fixture(); out=m(o,r)
    assert out['preview_logits'].shape==out['detail_logits'].shape==(4,3)
    assert out['attention'].shape==out['region_logits'].shape==(4,9,3)
    assert torch.allclose(out['attention'].sum(1),torch.ones(4,3))
    expected=(out['preview_logits'].softmax(-1)+out['detail_logits'].softmax(-1))/2
    assert torch.equal(expected,out['fusion_probs'])
    assert out['gate_features'].shape==(4,module().GATE_FEATURE_DIM)==(4,12)
    assert torch.equal(out['detail_logits'],m(o,r)['detail_logits'])


def test_branches_are_independent_and_bag_supervised():
    m,o,r=fixture(); o.requires_grad_(); r.requires_grad_()
    original=m(o,r)
    assert torch.equal(original['preview_logits'],m(o,r+4)['preview_logits'])
    assert torch.equal(original['detail_logits'],m(o+7,r)['detail_logits'])
    loss=torch.nn.functional.cross_entropy(original['detail_logits'],torch.tensor([0,1,2,0]))
    loss.backward()
    assert o.grad is None and r.grad is not None and r.grad.abs().sum()>0
    assert all(p.grad is None for p in m.preview_head.parameters())


def test_gate_cannot_backpropagate_to_heads_or_input_features():
    m,o,r=fixture(); o.requires_grad_(); r.requires_grad_(); out=m(o,r)
    assert not out['gate_features'].requires_grad
    base=list(m.base_parameters()); gate=list(m.gate_parameters())
    assert {id(p) for p in base}.isdisjoint({id(p) for p in gate})
    assert {id(p) for p in base+gate}=={id(p) for p in m.parameters()}
    features=out['gate_features'].clone().requires_grad_()
    values=m.gate(features); assert values.shape==(4,)
    values.square().sum().backward()
    assert all(p.grad is None for p in base)
    assert any(p.grad is not None and p.grad.abs().sum()>0 for p in gate)
    assert features.grad is None and o.grad is None and r.grad is None


def test_base_loss_does_not_update_gate():
    m,o,r=fixture(); out=m(o,r)
    (out['preview_logits'].square().sum()+out['detail_logits'].square().sum()).backward()
    assert all(p.grad is None for p in m.gate_parameters())
    assert any(p.grad is not None for p in m.base_parameters())


def test_masked_regions_have_no_effect_or_gradient_and_permute_consistently():
    m,o,r=fixture(); r.requires_grad_()
    mask=torch.ones(4,9,dtype=torch.bool); mask[:,[1,4]]=False
    out=m(o,r,mask); changed=r.detach().clone(); changed[:,[1,4]]=10000
    assert torch.equal(out['detail_logits'],m(o,changed,mask)['detail_logits'])
    assert torch.equal(out['attention'][:,[1,4]],torch.zeros(4,2,3))
    out['detail_logits'].square().sum().backward()
    assert torch.equal(r.grad[:,[1,4]],torch.zeros(4,2,6))
    order=torch.tensor([8,0,6,2,7,4,1,5,3])
    permuted=m(o,r.detach()[:,order],mask[:,order])
    assert torch.allclose(permuted['detail_logits'],out['detail_logits'],atol=1e-6)
    assert torch.allclose(permuted['attention'],out['attention'][:,order],atol=1e-6)


def test_all_masked_is_explicit_preview_fallback_with_finite_backward():
    m,o,r=fixture(); mask=torch.ones(4,9,dtype=torch.bool); mask[0]=False
    out=m(o,r,mask); result=module().decide(out,torch.ones(4))
    assert out['detail_available'].tolist()==[False,True,True,True]
    assert torch.equal(out['attention'][0],torch.zeros(9,3))
    assert torch.equal(out['detail_logits'][0],torch.zeros(3))
    for condition in ('preview','detail','fusion','correction'):
        assert torch.equal(result[condition]['scores'][0],result['preview']['scores'][0])
    assert result['actions'].tolist()==[False,True,True,True]
    (out['detail_logits'].sum()+m.gate(out['gate_features']).sum()).backward()
    assert all(p.grad is None or torch.isfinite(p.grad).all() for p in m.parameters())


def test_analytic_correction_choices_and_first_label_ties():
    preview=torch.tensor([[.8,.1,.1],[.1,.8,.1],[1/3,1/3,1/3]])
    detail=torch.tensor([[.05,.9,.05],[.8,.1,.1],[1/3,1/3,1/3]])
    out=dict(preview_logits=preview.log(),detail_logits=detail.log(),
             fusion_probs=(preview+detail)/2,detail_available=torch.ones(3,dtype=torch.bool))
    result=module().decide(out,torch.tensor([.5,-.5,0.]))
    assert result['preview']['predictions'].tolist()==[0,1,0]
    assert result['correction']['predictions'].tolist()==[1,1,0]
    assert result['actions'].tolist()==[True,False,False]
    truth=torch.tensor([1,1,0])
    before=result['preview']['predictions']==truth; after=result['correction']['predictions']==truth
    assert int((~before&after).sum())-int((before&~after).sum())==int(after.sum()-before.sum())==1
    harmed=module().decide(out,torch.ones(3))
    truth=torch.tensor([0,1,0])
    before= harmed['preview']['predictions']==truth
    after= harmed['correction']['predictions']==truth
    assert int((before&~after).sum())==2


def test_gate_feature_order_retains_all_class_probabilities():
    m,o,r=fixture(); out=m(o,r)
    p=out['preview_logits'].softmax(-1);d=out['detail_logits'].softmax(-1)
    features=out['gate_features']
    assert torch.equal(features[:,:3],p)
    assert torch.equal(features[:,3:6],d)
    assert torch.equal(features[:,6:9],(p-d).abs())
    assert torch.allclose(features[:,9],-(p*p.log()).sum(-1))
    assert torch.allclose(features[:,10],-(d*d.log()).sum(-1))
    assert torch.equal(features[:,11],torch.ones(4))


@pytest.mark.parametrize('fault',['overview_shape','region_shape','nan','infinity','double','integer','mask_shape','mask_dtype','empty'])
def test_invalid_feature_inputs_fail_closed(fault):
    m,o,r=fixture(); mask=None
    if fault=='overview_shape': o=o[:,:5]
    if fault=='region_shape': r=r[:,:8]
    if fault=='nan': r[0,0,0]=float('nan')
    if fault=='infinity': o[0,0]=float('inf')
    if fault=='double': o=o.double()
    if fault=='integer': r=r.long()
    if fault=='mask_shape': mask=torch.ones(4,8,dtype=torch.bool)
    if fault=='mask_dtype': mask=torch.ones(4,9)
    if fault=='empty': o=o[:0];r=r[:0]
    with pytest.raises(ValueError): m(o,r,mask)


@pytest.mark.parametrize('fault',['gate_shape','gate_nan','threshold_nan','threshold_bool','fusion'])
def test_decision_rejects_invalid_boundaries(fault):
    m,o,r=fixture(); out=m(o,r); values=torch.zeros(4); threshold=0.
    if fault=='gate_shape': values=torch.zeros(4,1)
    if fault=='gate_nan': values[0]=float('nan')
    if fault=='threshold_nan': threshold=float('nan')
    if fault=='threshold_bool': threshold=True
    if fault=='fusion': out['fusion_probs']=torch.zeros(4,3)
    with pytest.raises(ValueError): module().decide(out,values,threshold=threshold)


def test_lazy_import_and_state_roundtrip():
    subprocess.run([sys.executable,'-B','-c',"import sys; import experiments.leaf_reference.challenger; assert 'torch' not in sys.modules and 'torchvision' not in sys.modules"],check=True)
    m,o,r=fixture(); other=module().build_challenger(feature_dim=6,hidden_dim=8)
    other.load_state_dict(m.state_dict(),strict=True);other.eval()
    assert torch.equal(m(o,r)['fusion_probs'],other(o,r)['fusion_probs'])


@pytest.mark.parametrize('kwargs',[{'feature_dim':True},{'feature_dim':0},{'hidden_dim':-1},{'hidden_dim':1.5}])
def test_invalid_architecture_dimensions(kwargs):
    with pytest.raises(ValueError):module().build_challenger(**kwargs)
