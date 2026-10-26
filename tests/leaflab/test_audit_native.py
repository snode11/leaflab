"""Generated images/tensors only; no real model or CUDA loads."""
import copy
import hashlib
import importlib.util
from types import SimpleNamespace

import pytest
import torch
from PIL import Image


def native():
    assert importlib.util.find_spec('leaflab.audit.native'), 'audit native connector missing'
    from leaflab.audit import native as n
    return n


class Processor:
    image_token_id=99
    def apply_chat_template(self, messages, **kwargs):
        self.messages=messages
        assert kwargs==dict(tokenize=False,add_generation_prompt=True)
        return repr(messages)
    def __call__(self, **kwargs):
        self.kwargs=kwargs
        return dict(input_ids=torch.tensor([[99]*144+[1,2]]),
                    image_grid_thw=torch.tensor([[1,24,24]]),
                    pixel_values=torch.zeros((1,3)))
    def batch_decode(self, tokens, **kwargs):
        assert tokens.tolist()==[[7]]
        assert kwargs==dict(skip_special_tokens=True,clean_up_tokenization_spaces=False)
        return ['B']


class Model:
    def eval(self):return self
    def generate(self, **kwargs):
        self.kwargs=kwargs
        return torch.cat([kwargs['input_ids'],torch.tensor([[7]])],dim=1)


def test_supplied_prompts_preserve_historical_original_and_change_all_controls(tmp_path):
    n=native()
    from test_evidence_audit import prepared
    from experiments.leaf_reference.qwen_runtime import messages
    p,w,r,b=prepared(tmp_path)
    slots=[s for s in b['slots'] if s['item_id']=='leaf0' and s['condition']=='before']
    assert n.messages(slots[0]['prompt'])==messages()
    processor=Processor();model=Model();runtime=SimpleNamespace(processor=processor,model=model,device='cpu')
    for slot in slots:
        assert n.generate(runtime,Image.new('RGB',(6,9)),slot['prompt'],'qwen')=='B'
        seen=processor.messages
        assert seen[0]['content']+'\n'+seen[1]['content'][1]['text']==slot['prompt']
        assert processor.kwargs['images'][0].size==(384,384)
        assert processor.kwargs['do_resize'] is False
        assert model.kwargs['max_new_tokens']==32 and model.kwargs['do_sample'] is False


def test_invalid_qwen_geometry_fails_before_generation():
    n=native()
    class Wrong(Processor):
        def __call__(self, **kwargs):
            v=super().__call__(**kwargs);v['image_grid_thw']=torch.tensor([[1,16,16]]);return v
    runtime=SimpleNamespace(processor=Wrong(),model=Model(),device='cpu')
    with pytest.raises(ValueError,match='grid'):
        n.generate(runtime,Image.new('RGB',(6,6)),'System\nInstruction','qwen')
    assert not hasattr(runtime.model,'kwargs')


def test_gemma_uses_supplied_prompt_without_qwen_resize():
    n=native();processor=Processor();runtime=SimpleNamespace(processor=processor,model=Model(),device='cpu')
    assert n.generate(runtime,Image.new('RGB',(6,9)),'Return an ID\nC = leaf_mold','gemma')=='B'
    assert processor.kwargs['images'][0].size==(6,9)
    assert processor.kwargs['do_pan_and_scan'] is False
    assert 'do_resize' not in processor.kwargs


def test_pinned_assets_require_full_shard_and_processor_coverage(tmp_path):
    n=native()
    from leaflab.audit import protocol as p
    files={}
    for name,raw in {
        'config.json':b'{}','tokenizer.json':b'{}','tokenizer_config.json':b'{}',
        'preprocessor_config.json':b'{}','model.safetensors':b'generated weights',
    }.items():
        (tmp_path/name).write_bytes(raw);files[name]=dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
    entry=dict(snapshot=str(tmp_path),files=files,assets_sha256=p.digest(files))
    assert n.verify_assets(entry)==tmp_path
    (tmp_path/'model.safetensors').write_bytes(b'corrupt')
    with pytest.raises(ValueError):n.verify_assets(entry)
    del entry['files']['model.safetensors'];entry['assets_sha256']=p.digest(entry['files'])
    with pytest.raises(ValueError,match='weights'):n.verify_assets(entry)


def test_runtime_config_binds_model_checkpoint_and_actual_recipe(tmp_path):
    n=native()
    from leaflab.audit import protocol as p
    entry=dict(id='qwen_pretrained',family='qwen',model_id=n.MODELS['qwen'],
        assets_sha256='a'*64,snapshot=str(tmp_path),files={},adapter=None)
    condition=n.condition(entry)
    assert condition['checkpoint_sha256']=='a'*64
    assert condition['recipe_sha256']==p.digest(n.recipe('qwen'))
    assert n.validate_config([entry],[condition])==[entry]
    wrong=copy.deepcopy(condition);wrong['recipe_sha256']='b'*64
    with pytest.raises(ValueError):n.validate_config([entry],[wrong])
    wrong=copy.deepcopy(entry);wrong['model_id']='other'
    with pytest.raises(ValueError):n.condition(wrong)


def test_paid_runner_refuses_mac_and_expired_deadline_before_loading(monkeypatch,tmp_path):
    n=native()
    monkeypatch.setattr(n.sys,'platform','darwin')
    with pytest.raises(ValueError,match='remote'):
        n.run(tmp_path,tmp_path/'out',[],deadline_epoch=1)
    monkeypatch.setattr(n.sys,'platform','linux')
    with pytest.raises(ValueError,match='deadline'):
        n.run(tmp_path,tmp_path/'out',[],deadline_epoch=1)


def test_predictor_checks_assets_once_and_retains_actual_failure(monkeypatch,tmp_path):
    n=native();events=[]
    entry=dict(id='qwen_pretrained',family='qwen',model_id=n.MODELS['qwen'],
        assets_sha256='a'*64,snapshot=str(tmp_path),files={},adapter=None)
    monkeypatch.setattr(n,'verify_assets',lambda e:events.append('verified'))
    monkeypatch.setattr(n,'load_runtime',lambda e:events.append('loaded') or object())
    monkeypatch.setattr(n,'generate',lambda *a:'early_blight')
    predictor=n.Predictor([entry],n.time.time()+30,tmp_path)
    path=tmp_path/'fixture.png';Image.new('RGB',(6,6)).save(path)
    assert predictor(path,'system\nuser',n.condition(entry))=='early_blight'
    assert predictor(path,'system\nother',n.condition(entry))=='early_blight'
    assert events==['verified','loaded']
    def broken(*args):raise RuntimeError('generated kernel boundary failure')
    monkeypatch.setattr(n,'generate',broken)
    with pytest.raises(RuntimeError):predictor(path,'system\nuser',n.condition(entry))
    import json
    failure=json.loads((tmp_path/'native-failure.json').read_text())
    assert failure['message']=='generated kernel boundary failure'
    assert 'RuntimeError' in failure['traceback']


def test_worker_validates_exact_config_before_model_access(monkeypatch,tmp_path):
    n=native()
    from test_evidence_audit import prepared
    prepared(tmp_path);monkeypatch.setattr(n.sys,'platform','linux')
    monkeypatch.setattr(n,'load_runtime',lambda *a:pytest.fail('unbound model load'))
    with pytest.raises(ValueError):n.worker(tmp_path/'bundle',tmp_path/'attempt',[],n.time.time()+60)


def test_retained_receipts_build_inventory_without_loading_weights(tmp_path):
    n=native();raw=b'{"model_type":"qwen3_vl"}';(tmp_path/'config.json').write_bytes(raw)
    meta=tmp_path/'.cache/huggingface/download';meta.mkdir(parents=True)
    sha=hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()
    (meta/'config.json.metadata').write_text('revision\n'+sha+'\n100\n')
    inventory=n.retained_inventory(tmp_path,'revision')
    assert inventory['config.json']==dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
    assert '.cache/huggingface/download/config.json.metadata' in inventory
    (meta/'config.json.metadata').write_text('other\n'+sha+'\n100\n')
    with pytest.raises(ValueError):n.retained_inventory(tmp_path,'revision')
