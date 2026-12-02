"""Fake tensors/processor only: no native, Pillow, assets or inference."""
import ast
import hashlib
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace

import pytest

from leaflab.assistant import image_audit as native, image_audit_contract as c, understand
from test_image_audit_contract import fixture_jobs


class Tensor:
    def __init__(self, values): self.values = values
    @property
    def shape(self): return (len(self.values), len(self.values[0]))
    def to(self, device): assert device=='mps'; return self
    def __getitem__(self, key):
        rows, columns = key
        if type(rows) is int:
            value = self.values[rows][columns]
            return SimpleNamespace(item=lambda:value)
        return Tensor([row[columns] for row in self.values[rows]])


def fake(monkeypatch, tmp_path, *, text='{bad JSON}', input_tokens=12, tokens=2, eos=99):
    calls = []
    torch = SimpleNamespace(__version__='2.11.0', float16='fp16',
        backends=SimpleNamespace(mps=SimpleNamespace(is_available=lambda:True)),
        inference_mode=nullcontext, mps=SimpleNamespace(empty_cache=lambda:calls.append('release')))
    class Processor:
        @classmethod
        def from_pretrained(cls, path, **kw): calls.append(('processor', kw)); return cls()
        def apply_chat_template(self, messages, **kw):
            calls.append(('template', messages, kw))
            return {'input_ids':Tensor([list(range(input_tokens))])}
        def batch_decode(self, tensor, **kw): calls.append(('decode', tensor.values, kw)); return [text]
    class Model:
        generation_config = SimpleNamespace(eos_token_id=99)
        @classmethod
        def from_pretrained(cls, path, **kw): calls.append(('model', kw)); return cls()
        def to(self, device): assert device=='mps'; return self
        def eval(self): calls.append('eval')
        def generate(self, **kw):
            calls.append(('generate', kw))
            return Tensor([list(range(input_tokens))+[91]*(tokens-1)+[eos]])
    transformers = SimpleNamespace(__version__='4.57.6', AutoProcessor=Processor,
                                   Qwen3VLForConditionalGeneration=Model)
    monkeypatch.setattr(understand, '_verify_snapshot', lambda _:tmp_path)
    monkeypatch.setattr(understand, '_runtime_modules', lambda:(torch, transformers))
    monkeypatch.setattr(understand, '_prepare', lambda data:calls.append('prepare') or 'fake-image')
    return torch, transformers, calls


def call(tmp_path, *, condition='image_audit', data=b'invented', table=None, request=None):
    if table is None: table, job, _, _, _ = fixture_jobs()
    if request is None:
        request = c.render_request(condition=condition, case_id='a01', item_id='2'*32,
            original_sha256=hashlib.sha256(b'invented').hexdigest(), pass1_job_id='1'*32,
            pass1_job_sha256='a'*64, table=table)
    return native.audit_description(data, legacy_root=tmp_path, request=request, table=table,
        producer_sha256=hashlib.sha256(Path(native.__file__).read_bytes()).hexdigest(),
        parser_sha256=hashlib.sha256(Path(c.__file__).read_bytes()).hexdigest())


@pytest.mark.parametrize('condition', ['image_audit','text_audit'])
def test_exact_roles_raw_greedy_and_real_eos(monkeypatch, tmp_path, condition):
    _, _, calls = fake(monkeypatch, tmp_path)
    if condition=='text_audit':
        monkeypatch.setattr(understand, '_prepare', lambda _:pytest.fail('text touched pixels'))
    result = call(tmp_path, condition=condition, data=None if condition=='text_audit' else b'invented')
    assert result['text']=='{bad JSON}' and result['completion_reason']=='eos'
    assert len(result)==8 and result['identity']['image_input']==(condition=='image_audit')
    template = next(x for x in calls if type(x) is tuple and x[0]=='template')
    assert [m['role'] for m in template[1]]==['system','user']
    assert template[1][0]['content']==[{'type':'text','text':c.SYSTEM}]
    assert [x['type'] for x in template[1][1]['content']]==(
        ['image','text'] if condition=='image_audit' else ['text'])
    generated = [x for x in calls if type(x) is tuple and x[0]=='generate']
    assert len(generated)==1
    assert generated[0][1]['do_sample'] is False and generated[0][1]['num_beams']==1
    assert generated[0][1]['max_new_tokens']==384 and 'temperature' not in generated[0][1]
    assert next(x for x in calls if type(x) is tuple and x[0]=='decode')[1]==[[91,99]]
    for name in ('processor','model'):
        kw = next(x[1] for x in calls if type(x) is tuple and x[0]==name)
        assert kw['local_files_only'] is True and kw['revision']==understand.REVISION
    assert next(x[1] for x in calls if type(x) is tuple and x[0]=='model')['dtype']=='fp16'
    assert calls[-1]=='release' and understand.MAX_OUTPUT==128


@pytest.mark.parametrize('eos,tokens,reason', [(1,2,'stop'), (99,384,'length')])
def test_no_count_based_eos_guess(monkeypatch,tmp_path,eos,tokens,reason):
    fake(monkeypatch,tmp_path,eos=eos,tokens=tokens)
    assert call(tmp_path)['completion_reason']==reason


@pytest.mark.parametrize('kwargs,code', [({'input_tokens':1537},'input_limit'),
    ({'tokens':385},'runtime_failure'), ({'text':'x'*32769},'raw_limit'),
    ({'text':'\ud800'},'invalid_encoding'), ({'text':''},'runtime_failure')])
def test_sanitized_failure_no_clip(monkeypatch,tmp_path,kwargs,code):
    fake(monkeypatch,tmp_path,**kwargs)
    with pytest.raises(c.AuditError) as error: call(tmp_path)
    assert error.value.code==code and error.value.__context__ is None


@pytest.mark.parametrize('change', ['version','request','bytes','snapshot','text_bytes'])
def test_preflight_refuses_no_generation(monkeypatch,tmp_path,change):
    torch, transformers, calls = fake(monkeypatch,tmp_path)
    table, _, request, _, _ = fixture_jobs()
    if change=='version': torch.__version__='changed'
    if change=='request': request['user']+=' changed'
    if change=='snapshot':
        monkeypatch.setattr(understand,'_verify_snapshot',lambda _:(_ for _ in ()).throw(ValueError('SECRET')))
    with pytest.raises(c.AuditError):
        if change=='text_bytes': call(tmp_path,condition='text_audit',data=b'invented')
        elif change in ('request','bytes'): call(tmp_path,table=table,request=request)
        else: call(tmp_path)
    assert not any(type(x) is tuple and x[0]=='generate' for x in calls)


@pytest.mark.parametrize('exception', [ValueError, ImportError, KeyboardInterrupt, SystemExit])
def test_external_exception_scrubbed_after_release(monkeypatch,tmp_path,exception):
    _, transformers, calls = fake(monkeypatch,tmp_path)
    def broken(self, **kw): raise exception('SECRET environment path')
    monkeypatch.setattr(transformers.Qwen3VLForConditionalGeneration,'generate',broken)
    expected = exception if exception in (KeyboardInterrupt,SystemExit) else c.AuditError
    with pytest.raises(expected) as error: call(tmp_path)
    assert 'SECRET' not in str(error.value) and error.value.__context__ is None
    assert calls[-1]=='release'


def test_no_eager_optional_imports():
    tree=ast.parse(Path(native.__file__).read_text())
    for node in tree.body:
        roots = {x.name.split('.')[0] for x in node.names} if isinstance(node,ast.Import) else (
            {node.module.split('.')[0]} if isinstance(node,ast.ImportFrom) and node.module else set())
        assert not roots & {'torch','transformers','PIL','httpx','requests','socket'}
