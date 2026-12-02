"""Generated JPEGs and fake tensors only, never admitted assets or inference."""
import ast
import hashlib
from pathlib import Path

import pytest

from leaflab.assistant import understand, visual_detail as candidate
from test_app_storage import image_bytes
from test_assistant_understand import runtime, Tensor


def fake(monkeypatch, tmp_path, text=' {"objects":"Cup."} \n', count=2, tokens=12):
    modules, calls = runtime(tokens)
    class Version(str):
        pass
    modules[0].__version__ = Version('2.11.0')
    modules[1].__version__ = Version('4.57.6')
    monkeypatch.setattr(understand, '_verify_snapshot', lambda _: tmp_path)
    monkeypatch.setattr(understand, '_runtime_modules', lambda: modules)
    monkeypatch.setattr(modules[1].AutoProcessor, 'batch_decode', lambda self, ids, **kw: [text])
    original = modules[1].Qwen3VLForConditionalGeneration.generate
    def generate(self, **kw):
        original(self, **kw)
        return Tensor([list(range(tokens))+list(range(count))])
    monkeypatch.setattr(modules[1].Qwen3VLForConditionalGeneration, 'generate', generate)
    return modules, calls


def test_exact_prompt_profile_raw_and_one_call(monkeypatch, tmp_path):
    modules, calls = fake(monkeypatch, tmp_path)
    result = candidate.describe_visual_detail(image_bytes(), legacy_root=tmp_path)
    assert result['text'] == ' {"objects":"Cup."} \n'
    assert len(result) == 8 and len(result['identity']) == 19
    native = result['identity']
    assert native['description_policy_id'] == 'visual_detail_json_v1'
    assert native['max_new_tokens'] == 384 and native['output_tokens'] == 2
    assert native['producer_sha256'] == hashlib.sha256(Path(candidate.__file__).read_bytes()).hexdigest()
    assert native['base_producer_sha256'] == candidate.BASELINE_SHA256
    assert type(native['torch_version']) is str and native['torch_version'] == '2.11.0'
    template = next(c for c in calls if isinstance(c, tuple) and c[0] == 'template')
    assert template[1][0]['content'] == [{'type':'text', 'text':candidate.SYSTEM}]
    assert [c['type'] for c in template[1][1]['content']] == ['image', 'text']
    assert template[1][1]['content'][1]['text'] == candidate.PROMPT
    generated = [c for c in calls if isinstance(c, tuple) and c[0] == 'generate']
    assert len(generated) == 1
    assert generated[0][1]['max_new_tokens'] == 384
    assert generated[0][1]['num_beams'] == 1 and generated[0][1]['do_sample'] is False
    assert 'temperature' not in generated[0][1] and calls[-1] == 'release'
    assert result['completion_reason'] == 'eos'
    assert understand.MAX_OUTPUT == 128


@pytest.mark.parametrize('text,count,code', [('x'*32769,2,'raw_retention_failed'),
    ('é'*16385,2,'raw_retention_failed'), ('\ud800',2,'runtime_failure'),
    ('',2,'runtime_failure'), ('x',385,'runtime_failure')])
def test_no_clipping_repair_or_fallback(monkeypatch,tmp_path,text,count,code):
    _, calls = fake(monkeypatch,tmp_path,text,count)
    with pytest.raises(understand.DescriptionError) as error:
        candidate.describe_visual_detail(image_bytes(),legacy_root=tmp_path)
    assert error.value.code == code and error.value.__context__ is None
    assert len([c for c in calls if isinstance(c,tuple) and c[0]=='generate']) == 1


def test_limit_and_malformed_text_retained(monkeypatch,tmp_path):
    fake(monkeypatch,tmp_path,'{malformed',384)
    result=candidate.describe_visual_detail(image_bytes(),legacy_root=tmp_path)
    assert result['text']=='{malformed' and result['completion_reason']=='length'


@pytest.mark.parametrize('change', ['version','input','snapshot','baseline','image'])
def test_preflight_refuses_without_generation(monkeypatch,tmp_path,change):
    modules,calls=fake(monkeypatch,tmp_path,tokens=1537 if change=='input' else 12)
    if change=='version':modules[0].__version__='changed'
    if change=='snapshot':
        monkeypatch.setattr(understand,'_verify_snapshot',lambda _: (_ for _ in ()).throw(ValueError('private')))
    if change=='baseline':
        monkeypatch.setattr(candidate,'BASELINE_SHA256','0'*64)
    with pytest.raises(understand.DescriptionError):
        candidate.describe_visual_detail(b'bad' if change=='image' else image_bytes(),legacy_root=tmp_path)
    assert not any(isinstance(c,tuple) and c[0]=='generate' for c in calls)


def test_genuine_store_publication(monkeypatch,tmp_path):
    from leaflab.storage import Store
    from leaflab.assistant.records import AssistantRecords
    from leaflab.app.assistant import execute_assistant_job
    from test_assistant_collections import setup_collections
    fake(monkeypatch,tmp_path,'not JSON, untouched')
    store=Store(tmp_path/'workspace',min_free_bytes=0)
    collections=setup_collections(tmp_path,store)
    records=AssistantRecords(store,collections)
    job=records.enqueue('visual_detail_fixture','describe',{'item_id':collections.items('source')[0]['id']})
    execute_assistant_job(records,collections,tmp_path,job['id'],captioner=candidate.describe_visual_detail)
    saved=records.get_job(job['id'])
    assert saved['status']=='completed' and saved['result']['text']=='not JSON, untouched'
    assert len(saved['result'])==8 and store.health()['reserved_bytes']==0


def test_imports_lazy():
    tree=ast.parse(Path(candidate.__file__).read_text())
    for node in tree.body:
        roots=({a.name.split('.')[0] for a in node.names} if isinstance(node,ast.Import)
               else {node.module.split('.')[0]} if isinstance(node,ast.ImportFrom) and node.module else set())
        assert not roots & {'torch','transformers','PIL','qwen_vl_utils','httpx','requests'}


@pytest.mark.parametrize('control',[KeyboardInterrupt,SystemExit])
def test_native_control_scrubbed_after_cache_release(monkeypatch,tmp_path,control):
    modules,calls=fake(monkeypatch,tmp_path)
    def interrupted(*a,**kw):raise control('SECRET native detail')
    monkeypatch.setattr(modules[1].Qwen3VLForConditionalGeneration,'generate',interrupted)
    with pytest.raises(control) as error:
        candidate.describe_visual_detail(image_bytes(),legacy_root=tmp_path)
    assert error.value.args==() and error.value.__context__ is None
    assert calls[-1]=='release'
