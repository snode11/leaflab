"""Synthetic native boundaries and orchestration; no pretrained assets."""
import importlib.util
import pytest
import torch
from PIL import Image


def native():
    assert importlib.util.find_spec('leaflab.recognition.native'), 'Native connector missing'
    from leaflab.recognition import native
    return native


def test_three_predicted_views_and_whole_baseline_have_fixed_token_budget():
    n=native();image=Image.new('RGB',(80,60),'green')
    scores=[[.4]*12 for _ in range(12)]
    views,weights,boxes=n.make_views(image,scores,'region_lora',seed=3)
    assert len(views)==3 and len(weights)==432 and len(boxes)==2
    assert all(v.size==(384,384) for v in views)
    assert len(n.make_views(image,scores,'whole_lora')[1])==144
    assert n.make_views(image,scores,'random_lora',seed=3)[2]==n.make_views(image,scores,'random_lora',seed=3)[2]
    assert n.prompt(3)[1]['content'][-1]['type']=='text'
    assert sum(c['type']=='image' for c in n.prompt(3)[1]['content'])==3


def test_generation_prefill_and_cached_text_have_explicit_different_gates():
    n=native();from leaflab.recognition.model import GatedLoRA
    adapter=GatedLoRA(torch.nn.Linear(2,2),rank=1)
    hook=n.ForwardGate([adapter],99,torch.tensor([.2,.8]),'region_lora')
    hook(None,(),{'input_ids':torch.tensor([[8,99,99,7]])})
    assert torch.allclose(adapter._gate,torch.tensor([[0.,.4,.85,0.]]))
    hook(None,(),{'input_ids':torch.tensor([[7]]),'past_key_values':object()})
    assert adapter._gate.tolist()==[[0.]]
    with pytest.raises(ValueError):hook(None,(),{'input_ids':torch.tensor([[99]])})
    with pytest.raises(ValueError):n.ForwardGate([adapter],99,torch.ones(2),'region_lora')(None,(),{'input_ids':torch.tensor([[4]])})


def test_adapter_state_does_not_accept_legacy_or_wrong_condition(tmp_path):
    n=native();from leaflab.recognition.model import GatedLoRA,RegionScorer
    layer=GatedLoRA(torch.nn.Linear(2,2),rank=1);scorer=RegionScorer()
    checkpoint=n.checkpoint([layer],scorer,'region_lora','a'*64)
    with torch.no_grad():layer.b.fill_(5)
    n.restore(checkpoint,[layer],scorer,'region_lora','a'*64)
    assert not layer.b.any()
    with pytest.raises(ValueError):n.restore(checkpoint,[layer],scorer,'visual_lora','a'*64)
    with pytest.raises(ValueError):n.restore(checkpoint,[layer],scorer,'region_lora','b'*64)
    with pytest.raises(ValueError):n.restore({'lora_A':torch.ones(1)},[layer],scorer,'region_lora','a'*64)


def test_manifest_leakage_and_asset_hash_checked_before_any_fit(tmp_path):
    assert importlib.util.find_spec('leaflab.recognition.training'), 'Training workflow missing'
    from leaflab.recognition.training import load_image,check_manifest,CONFIG
    from leaflab.recognition.data import SCHEMA
    import hashlib
    image=tmp_path/'generated.png';Image.new('RGB',(24,24),'green').save(image)
    raw=image.read_bytes();entry=dict(root='source',path=image.name,sha256=hashlib.sha256(raw).hexdigest())
    assert load_image(entry,{'source':tmp_path}).size==(24,24)
    entry['sha256']='0'*64
    with pytest.raises(ValueError):load_image(entry,{'source':tmp_path})
    with pytest.raises(ValueError):check_manifest(dict(schema=SCHEMA,kind='real',items=[]))
    assert CONFIG['conditions'][-1]=='region_lora' and CONFIG['selection']=='prespecified_region_lora'


def test_generated_full_workflow_preserves_all_five_conditions(tmp_path):
    assert importlib.util.find_spec('leaflab.recognition.training'), 'Training workflow missing'
    from leaflab.recognition.training import run_generated
    result=run_generated(tmp_path)
    assert result['kind']=='generated' and len(result['conditions'])==5
    assert result['fit_images']==3 and result['evaluation_images']==3
    assert (tmp_path/'completed.json').is_file()
    assert (tmp_path/'region_lora.pt').is_file()
    import json
    progress=json.loads((tmp_path/'progress.json').read_text())
    assert progress['stage']=='completed' and progress['condition']=='region_lora'
    assert progress['fit_steps']==3 and progress['evaluation_done']==3
    assert result['conditions']['region_lora']['train_seconds']>0
    assert result['conditions']['region_lora']['evaluation_seconds']>0
    with pytest.raises(FileExistsError):run_generated(tmp_path)


def test_three_image_joint_answer_mask_and_real_processor_contract():
    n=native();from types import SimpleNamespace
    seen={}
    class Processor:
        image_token='[IMG]';image_token_id=200
        tokenizer=SimpleNamespace(eos_token_id=201)
        def apply_chat_template(self,rows,**kwargs):
            count=sum(c['type']=='image' for c in rows[1]['content'])
            prefix='SYSTEM'+self.image_token*count+'ASSISTANT'
            return prefix if len(rows)==2 else prefix+rows[2]['content']+'[EOS]'
        def __call__(self,**kwargs):
            seen.update(kwargs);text=kwargs['text'][0].replace('[IMG]','[IMG]'*144)
            ids=[];offsets=[];i=0
            while i<len(text):
                token,width=(200,5) if text[i:].startswith('[IMG]') else (201,5) if text[i:].startswith('[EOS]') else (ord(text[i]),1)
                ids.append(token);offsets.append((i,i+width));i+=width
            return dict(input_ids=torch.tensor([ids]),image_grid_thw=torch.tensor([[1,24,24]]*3),offset_mapping=torch.tensor([offsets]))
    r=n.NativeRecognizer(SimpleNamespace(processor=Processor(),device='cpu'),None,[])
    inputs=r.encode([Image.new('RGB',(384,384))]*3,'late_blight')
    assert (inputs['input_ids']==200).sum()==432
    assert inputs['labels'][inputs['labels']!=-100].tolist()==[*map(ord,'late_blight'),201]
    assert seen['do_resize'] is False and seen['truncation'] is False


def test_bundle_refuses_generated_training_as_a_real_model(tmp_path):
    assert importlib.util.find_spec('leaflab.recognition.serving'), 'Trained deployment connector missing'
    from leaflab.recognition.training import run_generated
    from leaflab.recognition.serving import read_bundle
    run_generated(tmp_path)
    with pytest.raises(ValueError,match='real'):read_bundle(tmp_path)


def test_value_adapters_cover_exact_layers_and_do_not_change_other_projections():
    from leaflab.recognition.model import install_adapters,GatedLoRA
    def construct(count):
        root=torch.nn.Module();root.model=torch.nn.Module();root.model.language_model=torch.nn.Module()
        root.model.language_model.layers=torch.nn.ModuleList()
        for _ in range(count):
            layer=torch.nn.Module();layer.self_attn=torch.nn.Module()
            layer.self_attn.v_proj=torch.nn.Linear(2,2);layer.self_attn.q_proj=torch.nn.Linear(2,2)
            root.model.language_model.layers.append(layer)
        return root
    model=construct(36);adapters=install_adapters(model)
    assert len(adapters)==36 and all(isinstance(a,GatedLoRA) for a in adapters)
    assert all('.v_proj.a' in name or '.v_proj.b' in name for name,p in model.named_parameters() if p.requires_grad)
    with pytest.raises(ValueError):install_adapters(construct(35))


def test_nonfinite_trained_state_is_never_published():
    n=native();from leaflab.recognition.model import GatedLoRA,RegionScorer
    adapter=GatedLoRA(torch.nn.Linear(2,2))
    with torch.no_grad():adapter.b.fill_(float('nan'))
    with pytest.raises(ValueError):n.checkpoint([adapter],RegionScorer(),'region_lora','a'*64)


def test_verified_plain_snapshot_does_not_require_huggingface_cache_metadata(tmp_path):
    assert importlib.util.find_spec('leaflab.recognition.assets'), 'Plain verified snapshot adapter missing'
    from leaflab.recognition.assets import verify_files
    import hashlib
    path=tmp_path/'config.json';path.write_bytes(b'generated config')
    pins={'config.json':dict(bytes=path.stat().st_size,sha256=hashlib.sha256(path.read_bytes()).hexdigest())}
    verify_files(tmp_path,pins)
    path.write_bytes(b'changed config')
    with pytest.raises(ValueError):verify_files(tmp_path,pins)


def test_loader_uses_single_device_without_optional_accelerate(tmp_path,monkeypatch):
    from leaflab.recognition import assets
    from types import SimpleNamespace
    import transformers
    seen={}
    class Model:
        config=SimpleNamespace(_commit_hash=None)
        model=SimpleNamespace(visual=SimpleNamespace(patch_embed=SimpleNamespace(
            proj=torch.nn.Conv3d(3,8,(2,4,4),stride=(2,4,4)))))
        def to(self,device):seen['device']=device;return self
        def requires_grad_(self,value):seen['trainable']=value;self.model.visual.patch_embed.proj.requires_grad_(value)
        def eval(self):pass
    def load(*args,**kwargs):seen.update(kwargs);return Model()
    processor=SimpleNamespace(tokenizer=SimpleNamespace(is_fast=True))
    monkeypatch.setattr(assets,'verify_files',lambda *args:None)
    monkeypatch.setattr(torch.cuda,'is_available',lambda:True)
    monkeypatch.setattr(torch.cuda,'is_bf16_supported',lambda:True)
    monkeypatch.setattr(transformers.AutoProcessor,'from_pretrained',lambda *args,**kwargs:processor)
    monkeypatch.setattr(transformers.Qwen3VLForConditionalGeneration,'from_pretrained',load)
    assets.load_runtime(tmp_path/assets.MODEL_REVISION)
    assert 'device_map' not in seen and seen['device']=='cuda:0'
    assert seen['local_files_only'] is True and seen['dtype']==torch.bfloat16 and seen['trainable'] is False
    assert Model.model.visual.patch_embed.proj._leaflab_matrix_patch is True


def test_microbatch_loss_preserves_equal_image_weight_with_different_answer_lengths():
    n=native()
    assert hasattr(n,'per_image_losses'), 'Token-weighted batches would change the objective'
    torch.manual_seed(5)
    logits=torch.randn(2,5,7,requires_grad=True)
    labels=torch.tensor([[-100,-100,1,2,3],[-100,-100,-100,-100,4]])
    losses=n.per_image_losses(logits,labels)
    expected=torch.stack([torch.nn.functional.cross_entropy(logits[i,:-1],labels[i,1:],ignore_index=-100) for i in range(2)])
    assert torch.allclose(losses,expected)
    actual_gradient=torch.autograd.grad(losses.mean(),logits,retain_graph=True)[0]
    expected_gradient=torch.autograd.grad(expected.mean(),logits)[0]
    assert torch.allclose(actual_gradient,expected_gradient)


def test_prefill_gate_accepts_a_real_microbatch_without_cross_image_weights():
    n=native();from leaflab.recognition.model import GatedLoRA
    a=GatedLoRA(torch.nn.Linear(2,2))
    n.ForwardGate([a],99,[.2,.8],'region_lora')(None,(),{'input_ids':torch.tensor([[1,99,2],[1,99,2]])})
    assert torch.allclose(a._gate,torch.tensor([[0.,.4,0.],[0.,.85,0.]]))


def test_microbatch_processor_keeps_each_answer_and_image_group_separate():
    n=native();from types import SimpleNamespace
    class Processor:
        image_token='[IMG]';image_token_id=200
        tokenizer=SimpleNamespace(eos_token_id=201)
        def apply_chat_template(self,rows,**kwargs):
            count=sum(c['type']=='image' for c in rows[1]['content'])
            prefix='SYSTEM'+self.image_token*count+'ASSISTANT'
            return prefix if len(rows)==2 else prefix+rows[2]['content']+'[EOS]'
        def __call__(self,**kwargs):
            rows=[];offset_rows=[]
            for value in kwargs['text']:
                text=value.replace('[IMG]','[IMG]'*144);ids=[];offsets=[];i=0
                while i<len(text):
                    token,width=(200,5) if text[i:].startswith('[IMG]') else (201,5) if text[i:].startswith('[EOS]') else (ord(text[i]),1)
                    ids.append(token);offsets.append((i,i+width));i+=width
                rows.append(ids);offset_rows.append(offsets)
            width=max(map(len,rows))
            return dict(input_ids=torch.tensor([r+[0]*(width-len(r)) for r in rows]),
                offset_mapping=torch.tensor([r+[(0,0)]*(width-len(r)) for r in offset_rows]),
                image_grid_thw=torch.tensor([[1,24,24]]*len(kwargs['images'])))
    r=n.NativeRecognizer(SimpleNamespace(processor=Processor(),device='cpu'),None,[])
    image=Image.new('RGB',(384,384));labels=['early_blight','leaf_mold']
    inputs=r.encode_batch([[image]*3,[image]*3],labels)
    assert (inputs['input_ids']==200).sum(1).tolist()==[432,432]
    for i,label in enumerate(labels):
        assert inputs['labels'][i][inputs['labels'][i]!=-100].tolist()==[*map(ord,label),201]


def test_80gb_route_does_not_recompute_layers_to_save_unused_memory(monkeypatch):
    n=native();from types import SimpleNamespace
    from leaflab.recognition import assets
    import sys
    class Model:
        def gradient_checkpointing_enable(self,**kwargs):raise AssertionError('unnecessary recomputation')
    monkeypatch.setattr(sys,'platform','linux')
    monkeypatch.setattr(assets,'load_runtime',lambda snapshot:SimpleNamespace(model=Model(),device='cpu'))
    monkeypatch.setattr(n,'install_adapters',lambda model:[])
    n.NativeRecognizer.from_local('generated')


def test_prespecified_demo_condition_runs_first_without_dropping_controls():
    from leaflab.recognition import training
    assert hasattr(training,'execution_order'), 'Prioritize the useful prespecified model'
    order=training.execution_order(training.CONFIG)
    assert order[0]=='region_lora' and len(order)==5 and set(order)==set(training.CONFIG['conditions'])
