"""No models: exact classifier semantics and bounded generated output."""
import hashlib
import json

import pytest


def test_exact_frozen_prompt_and_parser():
    from leaflab.testbench.qwen import SYSTEM, USER, PROMPT_SHA256, parse_label
    assert hashlib.sha256(json.dumps([SYSTEM, USER], separators=(',', ':')).encode()).hexdigest() == PROMPT_SHA256
    assert PROMPT_SHA256 == 'c2f47bd3fb18ea05c9212f291d836064bee769c170a3307f4a3723d73bc1bc4d'
    assert parse_label('early_blight') == 'early_blight'
    assert parse_label(' early_blight') is None
    assert parse_label('early_blight\n') is None
    assert parse_label('early_blight because...') is None


def test_raw_invalid_output_is_retained_not_repaired():
    from leaflab.testbench.qwen import classify_output
    result = classify_output('early_blight\n', original_sha256='a' * 64,
                             prepared_sha256='b' * 64, input_tokens=180, output_tokens=4)
    assert result['raw_text'] == 'early_blight\n'
    assert result['label'] is None and result['parse_status'] == 'invalid'
    assert result['error'] == 'invalid_output'


@pytest.mark.parametrize('tokens', [True, -1, 33, 1.5])
def test_output_token_bound(tokens):
    from leaflab.testbench.qwen import classify_output
    with pytest.raises(ValueError):
        classify_output('leaf_mold', original_sha256='a' * 64,
                        prepared_sha256='b' * 64, input_tokens=180, output_tokens=tokens)


def test_new_profile_readiness_never_accepts_caption_receipt(tmp_path, monkeypatch):
    from leaflab.testbench import qwen
    monkeypatch.setattr(qwen, '_runtime_modules', lambda: pytest.fail('heavy import'))
    ready = qwen.classifier_readiness(tmp_path)
    assert not ready['available'] and not ready['runtime_verified']


def test_generated_classifier_uses_original_prompt_one_image_greedy_slice(tmp_path, monkeypatch):
    from types import SimpleNamespace
    from test_assistant_understand import Tensor
    from test_app_storage import image_bytes
    from leaflab.testbench import qwen
    events = []

    class Context:
        def __enter__(self): pass
        def __exit__(self, *args): pass
    torch = SimpleNamespace(float16='fp16', inference_mode=Context,
        backends=SimpleNamespace(mps=SimpleNamespace(is_available=lambda: True)),
        mps=SimpleNamespace(empty_cache=lambda: None), __version__='fake')

    class Processor:
        tokenizer = SimpleNamespace(convert_tokens_to_ids=lambda value: 7)
        @classmethod
        def from_pretrained(cls, path, **kwargs):
            assert kwargs['local_files_only']; return cls()
        def apply_chat_template(self, messages, **kwargs):
            assert messages == [dict(role='system', content=qwen.SYSTEM),
                dict(role='user', content=[{'type': 'image'}, {'type': 'text', 'text': qwen.USER}])]
            assert kwargs == dict(tokenize=False, add_generation_prompt=True)
            return 'template'
        def __call__(self, **kwargs):
            assert kwargs['images'][0].size == (384,384)
            assert kwargs['do_resize'] is False and kwargs['truncation'] is False
            return {'input_ids': Tensor([[7]*144+[1,2]]), 'image_grid_thw': Tensor([[1,24,24]])}
        def batch_decode(self, values, **kwargs):
            assert values.tolist() == [[9,10]]
            assert kwargs['clean_up_tokenization_spaces'] is False
            return ['late_blight']
    class Model:
        config = SimpleNamespace(_commit_hash=None)
        @classmethod
        def from_pretrained(cls, path, **kwargs):
            assert kwargs['dtype'] == 'fp16' and kwargs['attn_implementation'] == 'eager'
            assert kwargs['local_files_only']; return cls()
        def to(self, device): assert device == 'mps'; return self
        def eval(self): pass
        def generate(self, **kwargs):
            assert kwargs['do_sample'] is False and kwargs['num_beams'] == 1
            assert kwargs['max_new_tokens'] == 32 and 'temperature' not in kwargs
            events.append('generate'); return Tensor([[7]*144+[1,2,9,10]])
    monkeypatch.setattr(qwen, '_verify_snapshot', lambda root: tmp_path)
    monkeypatch.setattr(qwen, '_runtime_modules', lambda: (torch, SimpleNamespace(
        AutoProcessor=Processor, Qwen3VLForConditionalGeneration=Model, __version__='fake')))
    result = qwen.classify_image(image_bytes(), legacy_root=tmp_path)
    assert result['label'] == 'late_blight' and result['input_tokens'] == 146
    assert result['output_tokens'] == 2 and events == ['generate']


def test_length_limited_output_is_not_valid_even_if_text_matches():
    from leaflab.testbench.qwen import classify_output
    result=classify_output('leaf_mold',original_sha256='a'*64,prepared_sha256='b'*64,
                           input_tokens=146,output_tokens=32)
    assert result['raw_text']=='leaf_mold' and result['label'] is None
    assert result['parse_status']=='invalid'


def test_runtime_identity_is_retained_and_closed():
    from leaflab.testbench.qwen import classify_output
    runtime={'torch_version':'fake','transformers_version':'fake','device':'mps',
             'precision':'float16','attention':'eager','prepared_width':384,'prepared_height':384,
             'image_tokens':144,'max_context':2048,'max_new_tokens':32,'do_sample':False,'num_beams':1}
    result=classify_output('leaf_mold',original_sha256='a'*64,prepared_sha256='b'*64,
                           input_tokens=146,output_tokens=2,runtime=runtime)
    assert result['runtime']==runtime
    with pytest.raises(ValueError):
        classify_output('leaf_mold',original_sha256='a'*64,prepared_sha256='b'*64,
                        input_tokens=146,output_tokens=2,runtime=dict(runtime,device='cpu'))


def test_missing_snapshot_has_closed_error_before_heavy_import(tmp_path,monkeypatch):
    from leaflab.testbench import qwen
    from test_app_storage import image_bytes
    monkeypatch.setattr(qwen,'_runtime_modules',lambda:pytest.fail('native import'))
    with pytest.raises(qwen.ClassifierError) as exc:
        qwen.classify_image(image_bytes(),legacy_root=tmp_path)
    assert exc.value.code=='identity_changed'
    assert str(tmp_path) not in str(exc.value)


def test_classifier_receipt_requires_two_complete_cases_and_own_producer(tmp_path,monkeypatch):
    from leaflab.testbench import qwen
    from leaflab.assistant import understand
    path=understand._snapshot(tmp_path);path.mkdir(parents=True)
    for name in (*understand.SMALL,*understand.SHARDS):(path/name).touch()
    runtime=dict(torch_version='2.11.0',transformers_version='4.57.6',device='mps',
        precision='float16',attention='eager',prepared_width=384,prepared_height=384,image_tokens=144,
        max_context=2048,max_new_tokens=32,do_sample=False,num_beams=1)
    cases=[dict(result=qwen.classify_output('leaf_mold',original_sha256=d*64,prepared_sha256='c'*64,
                    input_tokens=146,output_tokens=2,runtime=runtime),reaped=True,elapsed_seconds=2.) for d in ('a','b')]
    receipt=dict(schema_version=1,profile_id=qwen.PROFILE_ID,
        producer_sha256=hashlib.sha256(__import__('pathlib').Path(qwen.__file__).read_bytes()).hexdigest(),cases=cases)
    target=tmp_path/qwen.RECEIPT;target.parent.mkdir(parents=True)
    target.write_text(json.dumps(receipt))
    assert qwen.classifier_readiness(tmp_path)['available']
    cases[0]['reaped']=False;target.write_text(json.dumps(receipt))
    assert not qwen.classifier_readiness(tmp_path)['available']
