"""Exercise v2 native plumbing with generated inputs, not pretrained models."""
import importlib.util
from types import SimpleNamespace
import pytest
import torch


def native():
    assert importlib.util.find_spec('leaflab.recognition.balanced_native'), 'v2 native connection missing'
    from leaflab.recognition import balanced_native
    return balanced_native


def tiny():
    n=native();from leaflab.recognition.balanced import BalancedLoRA
    from leaflab.recognition.model import RegionScorer
    runtime=SimpleNamespace(model=torch.nn.Linear(2,2),device='cpu',processor=SimpleNamespace(image_token_id=99))
    return n.BalancedRecognizer(runtime,RegionScorer(),[BalancedLoRA(torch.nn.Linear(2,2),rank=1)],
                                dict(early_blight=2.,late_blight=.5,leaf_mold=1.))


def test_prefill_per_row_alignment_and_cached_text_gates():
    n=native();r=tiny();values=torch.ones(2,432);values[0,144:]=.5;values[1,144:]=1.5
    hook=n.BalancedForwardGate(r.adapters,99,values)
    ids=torch.tensor([[7]+[99]*432+[8],[0,7]+[99]*432])
    hook(None,(),dict(input_ids=ids))
    assert torch.equal(r.adapters[0]._gate[ids==99],values.reshape(-1))
    assert not r.adapters[0]._gate[ids!=99].any()
    hook(None,(),dict(input_ids=torch.tensor([[7],[8]]),past_key_values=object()))
    assert torch.equal(r.adapters[0]._gate,torch.zeros(2,1))
    with pytest.raises(ValueError):hook(None,(),dict(input_ids=torch.tensor([[99],[99]]),past_key_values=object()))


def test_misaligned_batch_cannot_borrow_other_images_scores():
    n=native();r=tiny();hook=n.BalancedForwardGate(r.adapters,99,torch.ones(2,432))
    # Same total image token count is insufficient: each photo must match.
    ids=torch.tensor([[99]*431+[0,0],[99]*433])
    with pytest.raises(ValueError):hook(None,(),dict(input_ids=ids))


def test_gate_context_cleans_up_after_exception():
    r=tiny()
    with pytest.raises(RuntimeError):
        with r.gates([[.5]*432],[12]):
            assert len(r.runtime.model._forward_pre_hooks)==1
            raise RuntimeError('generated fault')
    assert len(r.runtime.model._forward_pre_hooks)==0 and r.adapters[0]._gate is None


def test_seed_reset_is_independent_and_does_not_change_frozen_base_or_scorer():
    r=tiny();base=r.adapters[0].base.weight.detach().clone();scorer={k:v.clone() for k,v in r.scorer.state_dict().items()}
    r.reset(17,'balanced_guided');initial=r.adapters[0].a.detach().clone()
    with torch.no_grad():r.adapters[0].a.fill_(8);r.adapters[0].b.fill_(4)
    r.reset(17,'balanced_uniform')
    assert torch.equal(r.adapters[0].a,initial) and not r.adapters[0].b.any()
    r.reset(29,'balanced_guided');assert not torch.equal(r.adapters[0].a,initial)
    assert torch.equal(base,r.adapters[0].base.weight)
    assert all(torch.equal(v,r.scorer.state_dict()[k]) for k,v in scorer.items())


def test_v2_checkpoint_roundtrip_rejects_wrong_identity_before_any_mutation():
    r=tiny();r.reset(17,'balanced_guided');value=r.snapshot('a'*64,'b'*64,kind='generated')
    with torch.no_grad():r.adapters[0].b.fill_(7)
    original=r.adapters[0].b.detach().clone()
    bad=dict(value,method='leaflab_spatial_value_lora_v1')
    with pytest.raises(ValueError):r.restore(bad,'a'*64,'b'*64,kind='generated')
    assert torch.equal(r.adapters[0].b,original)
    r.restore(value,'a'*64,'b'*64,kind='generated');assert not r.adapters[0].b.any()
    from leaflab.recognition.native import restore
    with pytest.raises(ValueError):restore(value,r.adapters,r.scorer,'region_lora','a'*64)
    bad=dict(value,scorer=dict(value['scorer']))
    key=list(bad['scorer'])[-1];bad['scorer'][key]=torch.full_like(bad['scorer'][key],float('nan'))
    with pytest.raises(ValueError):r.restore(bad,'a'*64,'b'*64,kind='generated')


def test_native_loader_refuses_mac_before_model_allocation(monkeypatch):
    n=native();monkeypatch.setattr(n.sys,'platform','darwin')
    with pytest.raises(ValueError,match='Linux'):
        n.BalancedRecognizer.from_local('/no/model',dict(early_blight=1.,late_blight=1.,leaf_mold=1.))


def test_generated_native_factory_only_trains_exact_value_adapters(monkeypatch):
    n=native();from leaflab.recognition import assets
    model=torch.nn.Module();model.model=torch.nn.Module();model.model.language_model=torch.nn.Module()
    model.model.language_model.layers=torch.nn.ModuleList()
    for _ in range(36):
        layer=torch.nn.Module();layer.self_attn=torch.nn.Module()
        layer.self_attn.v_proj=torch.nn.Linear(2,2);layer.self_attn.q_proj=torch.nn.Linear(2,2)
        model.model.language_model.layers.append(layer)
    runtime=SimpleNamespace(model=model,device='cpu')
    monkeypatch.setattr(n.sys,'platform','linux')
    monkeypatch.setattr(assets,'load_runtime',lambda path:runtime)
    r=n.BalancedRecognizer.from_local('/generated-only',dict(early_blight=1.,late_blight=1.,leaf_mold=1.))
    assert len(r.adapters)==36
    names=[name for name,p in model.named_parameters() if p.requires_grad]
    assert len(names)==72 and all(name.endswith(('.v_proj.a','.v_proj.b')) for name in names)
    assert all(not p.requires_grad for p in r.scorer.parameters())


def test_real_generated_image_views_match_v1_and_weighted_backward_is_connected(monkeypatch):
    n=native();r=tiny();from PIL import Image
    image=Image.new('RGB',(80,60),'green')
    scores,views,weights,boxes,seed=r.prepare(image)
    from leaflab.recognition.native import make_views
    old_views,old_weights,old_boxes=make_views(image,scores,'visual_lora')
    assert boxes==old_boxes and weights==old_weights
    assert [v.tobytes() for v in views]==[v.tobytes() for v in old_views]
    # Real CE/weighted gradient through a tiny parameter; no pretrained runtime.
    logits=torch.randn(2,3,4,requires_grad=True)
    class Model(torch.nn.Module):
        def __init__(self):
            super().__init__();self.model=SimpleNamespace(visual=torch.nn.Linear(1,1))
        def forward(self,**kwargs):return SimpleNamespace(logits=logits)
    r.runtime.model=Model()
    monkeypatch.setattr(r,'encode_batch',lambda *args:dict(input_ids=torch.tensor([[99]*432]*2),
        labels=torch.tensor([[-100,1,2],[-100,-100,3]])))
    losses=r.backward_batch([image,image],['early_blight','late_blight'])
    from leaflab.recognition.native import per_image_losses
    expected=per_image_losses(logits,torch.tensor([[-100,1,2],[-100,-100,3]]))
    gradient=torch.autograd.grad((expected*torch.tensor([2.,.5])).mean(),logits)[0]
    assert torch.allclose(logits.grad,gradient) and len(losses)==2
