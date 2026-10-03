import importlib
import importlib.util
from pathlib import Path
import pytest
import torch

_spec=importlib.util.spec_from_file_location('adaptation_fixtures',Path(__file__).with_name('adaptation_fixtures.py'))
_fixtures=importlib.util.module_from_spec(_spec); _spec.loader.exec_module(_fixtures)
encoder=_fixtures.encoder


def api():
    try: return importlib.import_module('experiments.leaf_adaptation.model')
    except ModuleNotFoundError: pytest.fail('adaptation model not implemented')


def test_exact_suffix_norm_allowlist_eval_and_differentiable_forward():
    m=api().build_model(encoder(),seed=7,engineering=True)
    names=m.trainable_encoder_names
    assert len(names)==4*14+2
    assert 'blocks.8.norm1.weight' in names and 'blocks.11.ls2.gamma' in names
    assert names[-2:]==('norm.bias','norm.weight')
    m.train(); assert not m.encoder.training
    logits=m(torch.ones(2,3,280,280)); logits.sum().backward()
    for n,p in m.encoder.named_parameters():
        assert p.requires_grad==(n in names)
        assert (p.grad is not None)==(n in names)
    assert any(p.grad.abs().sum()>0 for n,p in m.encoder.named_parameters() if n in names)
    assert m.head.classifier.weight.grad is not None


def test_penalty_exact_gradient_head_exclusion_and_anchor_immutability():
    m=api().build_model(encoder(),seed=7,engineering=True)
    initial=m.anchor_sha256
    assert m.anchor_penalty(.001).item()==0
    p=dict(m.encoder.named_parameters())['norm.bias']
    with torch.no_grad(): p.add_(2); m.head.classifier.weight.add_(8)
    penalty=m.anchor_penalty(.001)
    assert penalty.item()==pytest.approx(.001/2*4*4)
    penalty.backward(); assert torch.allclose(p.grad,torch.full_like(p,.002))
    assert m.anchor_sha256==initial
    m.check_invariants()
    assert m.anchor_penalty(0).item()==0
    assert not any('anchor' in n for n in m.state_dict())


@pytest.mark.parametrize('kind',['missing','extra','chunked','norm_eps','dimension','registers'])
def test_refuse_non_author_semantics(kind):
    e=encoder()
    if kind=='missing': del e.blocks[8].ls1.gamma
    if kind=='extra': e.blocks[8].adapter=torch.nn.Linear(4,4)
    if kind=='chunked': e.chunked_blocks=True
    if kind=='norm_eps': e.norm.eps=1e-5
    if kind=='dimension': e.norm=torch.nn.LayerNorm(5,eps=1e-6)
    if kind=='registers': e.num_register_tokens=4
    with pytest.raises(ValueError): api().build_model(e,seed=1,engineering=True)


def test_tiny_encoder_cannot_be_scientific_and_optimizer_groups_are_exact():
    with pytest.raises(ValueError): api().build_model(encoder(),seed=1,engineering=False)
    m=api().build_model(encoder(),seed=1,engineering=True)
    groups=m.optimizer_groups()
    assert [(g['lr'],g['weight_decay']) for g in groups]==[(1e-5,0),(1e-3,1e-4)]
    assert {id(p) for p in groups[0]['params']}=={id(p) for p in m.encoder.parameters() if p.requires_grad}
    assert {id(p) for p in groups[1]['params']}=={id(p) for p in m.head.parameters()}


def test_anchor_device_move_once_and_no_per_step_hash_or_transfer(monkeypatch):
    mod=api(); m=mod.build_model(encoder(),seed=7,engineering=True)
    original=m.anchor_sha256
    # CPU move exercises Module._apply; CUDA is never accessed by this test.
    m.to('cpu'); m.check_invariants()
    ptrs={n:t.data_ptr() for n,t in m._anchor.items()}
    assert all(not t.requires_grad for t in m._anchor.values())
    def refuse(*args,**kwargs): pytest.fail('per-update anchor hash/transfer')
    monkeypatch.setattr(mod,'state_sha256',refuse)
    monkeypatch.setattr(torch.Tensor,'to',refuse)
    m.anchor_penalty(.001).backward(); m.anchor_penalty(.001)
    assert {n:t.data_ptr() for n,t in m._anchor.items()}==ptrs
    assert m.anchor_sha256==original


def test_mutated_anchor_is_detected_at_invariant_boundary():
    m=api().build_model(encoder(),seed=1,engineering=True)
    m._anchor['norm.bias'].add_(1)
    with pytest.raises(ValueError,match='anchor'): m.check_invariants()


def test_zero_lambda_matches_ordinary_loss_and_all_parameter_gradients():
    a=api().build_model(encoder(),seed=4,engineering=True)
    b=api().build_model(encoder(),seed=4,engineering=True)
    pixels=torch.ones(2,3,280,280); target=torch.tensor([0,2])
    ce=torch.nn.functional.cross_entropy
    left=ce(a(pixels),target); right=ce(b(pixels),target)+b.anchor_penalty(0)
    assert torch.equal(left,right)
    left.backward(); right.backward()
    for (n,p),(other,q) in zip(a.named_parameters(),b.named_parameters()):
        assert n==other
        if p.requires_grad: assert torch.equal(p.grad,q.grad)
