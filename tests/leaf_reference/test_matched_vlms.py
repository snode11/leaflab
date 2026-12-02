"""Generated asset receipts/images and injected runtimes; no pretrained loads."""
import hashlib
import importlib
import json
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from PIL import Image

from tests.leaf_reference._support.qwen_runtime import snapshot as qwen_snapshot
from tests.leaf_reference._support.qwen_train import factory, fixture


def mod():
    return importlib.import_module('experiments.leaf_reference.matched_vlms')


def data(root):
    source = fixture(root); value = json.loads(source.read_text())
    value['labels'] = ['early_blight', 'late_blight', 'leaf_mold']; source.write_text(json.dumps(value))
    rows = []
    for i, (dataset, split) in enumerate((('plantseg','test'),('plantcity','external'),('imtiaz','external'))):
        path = root / f'heldout-{i}.png'; Image.new('RGB', (9, 7), (2, i + 3, 9)).save(path)
        rows.append(dict(image_id=f'heldout-{i}', dataset_id=dataset, split=split, group_id=f'h-{i}',
            image_path=path.name, image_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
            label_id=value['labels'][i], eligibility='leaf'))
    target = root / 'heldout.json'; target.write_text(json.dumps(dict(value, items=rows)))
    return source, target


def gemma_snapshot(root):
    path = root / '093f9f388b31de276ce2de164bdc2081324b9767'; path.mkdir()
    files = {'config.json': json.dumps({'model_type':'gemma3'}).encode(),
        'tokenizer.json': b'{}', 'tokenizer_config.json': b'{}', 'preprocessor_config.json': b'{}',
        'model.safetensors.index.json': json.dumps({'weight_map':{'x':'model-1.safetensors'}}).encode(),
        'model-1.safetensors': b'tiny synthetic weights'}
    receipts = path / '.cache/huggingface/download'; receipts.mkdir(parents=True)
    for name, raw in files.items():
        (path / name).write_bytes(raw)
        etag = hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()
        (receipts / (name + '.metadata')).write_text(f'{path.name}\n{etag}\n1700000000.0\n')
    return path


def assets(tmp_path, monkeypatch, condition):
    m = mod()
    if condition == 'openclip':
        path = tmp_path / 'clip.bin'; path.write_bytes(b'synthetic clip')
        monkeypatch.setattr(m, 'OPENCLIP_SHA256', hashlib.sha256(path.read_bytes()).hexdigest())
        return dict(checkpoint=path, snapshot=None)
    if condition == 'gemma4b': return dict(checkpoint=None, snapshot=gemma_snapshot(tmp_path))
    return dict(checkpoint=None, snapshot=qwen_snapshot(tmp_path))


def test_frozen_prompts():
    m = mod()
    assert m.clip_texts() == ['A photograph of a tomato with early blight.',
        'A photograph of a tomato with late blight.', 'A photograph of a tomato with leaf mold.']
    messages = m.instruction_messages()
    assert messages[0]['content'] == 'Classify the tomato photograph. Return one exact label only.'
    assert messages[1]['content'] == [{'type':'image'}, {'type':'text','text':
        'Identify the tomato disease. Choose exactly one label from:\nearly_blight\nlate_blight\nleaf_mold'}]


@pytest.mark.parametrize('condition', ['openclip','gemma4b','qwen_pretrained'])
def test_complete_native_rows_and_resume_no_factory(tmp_path, monkeypatch, condition):
    m = mod(); source, target = data(tmp_path); settings = assets(tmp_path, monkeypatch, condition); calls = []
    def runtime(**kwargs):
        calls.append(kwargs)
        return SimpleNamespace(predict=lambda image: dict(raw_text='early_blight', usage={},
            **({'cosine_similarities':[.2,.2,.1]} if condition == 'openclip' else {})))
    out = tmp_path / 'p.jsonl'
    args = dict(condition=condition, manifest=target, source_manifest=source, output=out,
                synthetic=True, device='cpu', **settings)
    m.predict(**args, runtime_factory=runtime)
    rows = [json.loads(line) for line in out.read_text().splitlines()]
    assert len(rows) == 3 and all(not {'label_id','true_label','true_label_id'} & r.keys() for r in rows)
    assert [r['dataset_id'] for r in rows] == ['plantseg','plantcity','imtiaz']
    assert rows[0]['method_id'] == ('qwen_leaf_lora_v1' if condition.startswith('qwen') else 'leaf_matched_vlms_v1')
    m.validate_rows(json.loads(target.read_text())['items'], rows, condition, True)
    before = {p.name:p.read_bytes() for p in (out,out.with_suffix('.jsonl.binding.json'))}
    m.predict(**args, runtime_factory=lambda **kw: pytest.fail('complete resume made runtime'))
    assert len(calls) == 1 and before == {p.name:p.read_bytes() for p in (out,out.with_suffix('.jsonl.binding.json'))}


@pytest.mark.parametrize('condition,text,status', [('gemma4b',' leaf_mold\n','valid'),
    ('gemma4b','unknown','invalid'),('qwen_pretrained',' leaf_mold\n','invalid')])
def test_parser_preserves_native_contract(condition,text,status):
    assert (mod().parse_label(text, condition) is not None) == (status == 'valid')


def test_openclip_bad_pin_before_runtime(tmp_path, monkeypatch):
    m=mod(); source,target=data(tmp_path); path=tmp_path/'bad.bin';path.write_bytes(b'bad')
    with pytest.raises(ValueError):
        m.predict(condition='openclip',manifest=target,source_manifest=source,output=tmp_path/'out.jsonl',
            checkpoint=path,synthetic=True,device='cpu',runtime_factory=lambda **kw:pytest.fail('bad pin loaded'))
    assert not (tmp_path/'out.jsonl').exists()


def test_gemma_asset_identity_and_receipt_tamper(tmp_path):
    m=mod(); path=gemma_snapshot(tmp_path)
    identity=m.model_identity('gemma4b',snapshot=path,device='cpu')
    assert identity['revision']==path.name and 'model-1.safetensors' in identity['asset_sha256s']
    (path/'config.json').write_text('{}')
    with pytest.raises(ValueError): m.model_identity('gemma4b',snapshot=path,device='cpu')


@pytest.mark.parametrize('fault',['truth','duplicate','identity','score_tie'])
def test_rows_reject_conflicts(tmp_path, fault):
    m=mod(); source,target=data(tmp_path); items=json.loads(target.read_text())['items']
    rows=[m.make_row(item,dict(raw_text='early_blight',usage={},cosine_similarities=[.2,.2,.1]),'openclip',True) for item in items]
    if fault=='truth': rows[0]['label_id']='early_blight'
    if fault=='duplicate': rows.append(rows[0])
    if fault=='identity': rows[0]['group_id']='wrong'
    if fault=='score_tie': rows[0]['predicted_label']='late_blight'
    with pytest.raises(ValueError):m.validate_rows(items,rows,'openclip',True)


def test_qwen_lora_external_uses_original_source_binding(tmp_path,monkeypatch):
    import torch
    from experiments.leaf_reference.qwen_train import fit_qwen
    m=mod();source,target=data(tmp_path);snap=qwen_snapshot(tmp_path)
    fit_qwen(source,tmp_path/'fit',snapshot=snap,epochs=1,synthetic=True,runtime_factory=factory([]))
    checkpoint=tmp_path/'fit/selected.pt'; seen=[]
    def runtime(**kwargs):
        seen.append(kwargs['selected'])
        return SimpleNamespace(predict=lambda image:dict(raw_text='leaf_mold',usage={}))
    out=tmp_path/'qwen.jsonl'
    m.predict(condition='qwen_lora',manifest=target,source_manifest=source,output=out,
        snapshot=snap,checkpoint=checkpoint,synthetic=True,device='cpu',runtime_factory=runtime)
    binding=json.loads(out.with_suffix('.jsonl.binding.json').read_text())
    assert binding['source_manifest_sha256']==hashlib.sha256(source.read_bytes()).hexdigest()
    assert binding['manifest_sha256']==hashlib.sha256(target.read_bytes()).hexdigest()
    assert set(seen[0]['weights'])=={'adapter'}
    saved=torch.load(checkpoint,weights_only=True);saved['binding']['manifest_sha256']='0'*64
    torch.save(saved,checkpoint)
    with pytest.raises(ValueError):
        m.predict(condition='qwen_lora',manifest=target,source_manifest=source,output=tmp_path/'bad.jsonl',
            snapshot=snap,checkpoint=checkpoint,synthetic=True,device='cpu',runtime_factory=runtime)


def test_lazy_import_and_help():
    code="import sys; import experiments.leaf_reference.matched_vlms; assert not any(x in sys.modules for x in ('torch','transformers','open_clip','peft'))"
    subprocess.run([sys.executable,'-B','-c',code],check=True)


def test_openclip_loader_native_scores(tmp_path, monkeypatch):
    import torch
    events = []
    class Model:
        def eval(self): return self
        def requires_grad_(self, value): assert value is False; return self
        def encode_text(self, tokens, normalize):
            assert normalize; return torch.eye(3)
        def encode_image(self, pixels, normalize):
            assert normalize; return torch.tensor([[.2, .2, .1]])
    model = Model()
    def create(name, **kwargs):
        assert name == 'ViT-B-32'
        assert kwargs == dict(pretrained=None, device='cpu', precision='fp32')
        return model, None, lambda image: torch.zeros(3, 2, 2)
    def tokenizer(texts):
        assert texts == mod().clip_texts(); return torch.zeros(3, 1)
    monkeypatch.setitem(sys.modules, 'open_clip', SimpleNamespace(
        create_model_and_transforms=create, get_tokenizer=lambda name: tokenizer,
        load_checkpoint=lambda model, path, strict: events.append((path, strict))))
    result = mod().OpenClip(tmp_path/'fake.bin', 'cpu').predict(object())
    assert events == [(str(tmp_path/'fake.bin'), True)]
    assert result['raw_text'] == 'early_blight'
    assert result['cosine_similarities'] == pytest.approx([.2, .2, .1])


def test_gemma_loader_and_generation_fake_only(tmp_path, monkeypatch):
    import torch
    events = []
    class Inputs(dict):
        def to(self, *args, **kwargs): return self
    class Processor:
        def apply_chat_template(self, messages, **kwargs):
            assert messages == mod().instruction_messages()
            assert kwargs == dict(tokenize=False, add_generation_prompt=True)
            return 'rendered'
        def __call__(self, **kwargs):
            assert kwargs == dict(text=['rendered'], images=[image], return_tensors='pt',
                                 padding=False, truncation=False, do_pan_and_scan=False)
            return Inputs(input_ids=torch.tensor([[1, 2, 3]]))
        def batch_decode(self, completion, **kwargs):
            assert completion.tolist() == [[4, 5]]
            assert kwargs == dict(skip_special_tokens=True, clean_up_tokenization_spaces=False)
            return [' leaf_mold\n']
    class Model:
        config = SimpleNamespace(_commit_hash=None)
        def eval(self): return self
        def requires_grad_(self, value): assert value is False
        def generate(self, **kwargs):
            assert not torch.is_grad_enabled()
            assert {k:v for k,v in kwargs.items() if k != 'input_ids'} == dict(
                do_sample=False, num_beams=1, max_new_tokens=32, use_cache=True)
            return torch.tensor([[1, 2, 3, 4, 5]])
    def processor(path, **kwargs):
        events.append('processor'); assert kwargs == dict(local_files_only=True, use_fast=True)
        return Processor()
    def model(path, **kwargs):
        events.append('model'); assert kwargs == dict(local_files_only=True, dtype=torch.bfloat16,
            device_map={'':'cuda:0'}, attn_implementation='sdpa')
        return Model()
    monkeypatch.setattr(torch.cuda, 'is_available', lambda: True)
    monkeypatch.setattr(torch.cuda, 'is_bf16_supported', lambda: True)
    monkeypatch.setitem(sys.modules, 'transformers', SimpleNamespace(
        AutoProcessor=SimpleNamespace(from_pretrained=processor),
        Gemma3ForConditionalGeneration=SimpleNamespace(from_pretrained=model)))
    image = object()
    result = mod().Gemma(tmp_path, 'cuda:0').predict(image)
    assert events == ['processor', 'model']
    assert result == dict(raw_text=' leaf_mold\n', usage=dict(input_tokens=3, output_tokens=2))


def test_native_qwen_runtime_adapter_boundary(tmp_path, monkeypatch):
    from experiments.leaf_reference import qwen_runtime
    events = []
    runtime = SimpleNamespace(load_adapter_state=lambda weights: events.append(weights),
                              generate=lambda image: 'late_blight')
    def load(path, **kwargs):
        assert path == tmp_path
        assert kwargs == dict(trainable=True, seed=20260921)
        return runtime
    monkeypatch.setattr(qwen_runtime.QwenRuntime, 'from_local', load)
    selected = dict(binding=dict(recipe=dict(seed=20260921)), weights={'adapter':'fake'})
    engine = mod().create_runtime(condition='qwen_lora', snapshot=tmp_path,
        checkpoint=None, device='cuda:0', selected=selected)
    assert engine.predict(object()) == dict(raw_text='late_blight', usage={})
    assert events == [selected['weights']]


def test_interrupted_prefix_resume_and_completed_tamper(tmp_path, monkeypatch):
    m = mod(); source, target = data(tmp_path)
    settings = assets(tmp_path, monkeypatch, 'gemma4b'); calls = []
    def interrupted(image):
        calls.append(1)
        if len(calls) == 2: raise RuntimeError('synthetic interruption')
        return dict(raw_text='unknown', usage={})
    args = dict(condition='gemma4b', manifest=target, source_manifest=source,
        output=tmp_path/'p.jsonl', synthetic=True, device='cpu', **settings)
    with pytest.raises(RuntimeError):
        m.predict(**args, runtime_factory=lambda **kw: SimpleNamespace(predict=interrupted))
    assert len(args['output'].read_text().splitlines()) == 1
    calls.clear()
    def finish(image):
        calls.append(1); return dict(raw_text='leaf_mold', usage={})
    m.predict(**args, runtime_factory=lambda **kw: SimpleNamespace(predict=finish))
    assert len(calls) == 2
    rows = [json.loads(x) for x in args['output'].read_text().splitlines()]
    assert rows[0]['status'] == 'invalid'
    args['output'].write_text(args['output'].read_text().replace('unknown', 'changed'))
    with pytest.raises(ValueError, match='bytes changed'):
        m.predict(**args, runtime_factory=lambda **kw: pytest.fail('tamper loaded runtime'))
