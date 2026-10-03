import ast
import hashlib
from pathlib import Path
from unittest.mock import patch

import pytest

from leaflab.assistant import observation_first as candidate
from leaflab.assistant import understand
from leaflab.assistant.records import AssistantRecords
from leaflab.app.assistant import execute_assistant_job
from leaflab.inference.contracts import canonical
from leaflab.storage import Store
from test_assistant_collections import setup_collections
from test_assistant_understand import runtime, Tensor
from test_app_storage import image_bytes


def invoke(tmp_path, modules):
    with patch.object(understand, '_verify_snapshot', return_value=tmp_path), \
         patch.object(understand, '_runtime_modules', return_value=modules):
        return candidate.describe_observation_first(image_bytes(), legacy_root=tmp_path)


def test_exact_prompt_profile_and_raw_decode(tmp_path):
    modules, calls = runtime()
    result = invoke(tmp_path, modules)
    assert result['text'] == ' A green leaf.\n'
    assert candidate.SYSTEM == understand.SYSTEM
    assert hashlib.sha256((candidate.SYSTEM+'\n'+candidate.PROMPT).encode()).hexdigest() == \
        '59d43980d85adfacecb7319af51cc3949e14120c8c0a0ec64c97525007e313d5'
    template = next(c for c in calls if isinstance(c, tuple) and c[0]=='template')
    assert [m['role'] for m in template[1]] == ['system', 'user']
    assert template[1][0]['content'] == [{'type':'text', 'text':candidate.SYSTEM}]
    assert [x['type'] for x in template[1][1]['content']] == ['image', 'text']
    assert template[1][1]['content'][1]['text'] == candidate.PROMPT
    assert template[2] == dict(tokenize=True, add_generation_prompt=True,
        return_dict=True, return_tensors='pt', max_pixels=200704)
    generation = next(c[1] for c in calls if isinstance(c, tuple) and c[0]=='generate')
    assert generation['max_new_tokens']==128 and generation['do_sample'] is False
    assert generation['num_beams']==1 and 'temperature' not in generation
    model = next(c[1] for c in calls if isinstance(c, tuple) and c[0]=='model')
    assert model == dict(local_files_only=True, revision=understand.REVISION,
                        dtype='fp16', attn_implementation='eager')
    assert next(c[1] for c in calls if isinstance(c, tuple) and c[0]=='decode') == [[91,92]]
    assert result['identity']['description_policy_id']=='observation_first_v1'
    assert result['identity']['base_producer_sha256']==candidate.BASELINE_SHA256
    assert calls[-1]=='release'


@pytest.mark.parametrize('tokens,available,code', [(1537,True,'runtime_failure'),(12,False,'unavailable')])
def test_bounds_and_no_fallback(tmp_path,tokens,available,code):
    modules,calls=runtime(tokens,available)
    with pytest.raises(understand.DescriptionError) as error:
        invoke(tmp_path,modules)
    assert error.value.code==code
    assert not any(isinstance(c,tuple) and c[0]=='generate' for c in calls)


@pytest.mark.parametrize('count',[0,128,129])
def test_output_bound_retains_length(tmp_path,count):
    modules,_=runtime()
    modules[1].Qwen3VLForConditionalGeneration.generate=lambda self,**kw:Tensor([list(range(12))+[91]*count])
    if count==128:
        result=invoke(tmp_path,modules)
        assert result['completion_reason']=='length' and result['text']==' A green leaf.\n'
    else:
        with pytest.raises(understand.DescriptionError):invoke(tmp_path,modules)


@pytest.mark.parametrize('text',['', ' ', '\ud800'])
def test_invalid_text_fails_closed(tmp_path,text):
    modules,_=runtime()
    modules[1].AutoProcessor.batch_decode=lambda *a,**k:[text]
    with pytest.raises(understand.DescriptionError) as error:invoke(tmp_path,modules)
    assert error.value.code=='runtime_failure'


@pytest.mark.parametrize('library',['torch','transformers'])
def test_real_publication_with_native_version_subclass(tmp_path,library):
    class Version(str):pass
    modules,calls=runtime()
    setattr(modules[0 if library=='torch' else 1],'__version__',Version('test'))
    store=Store(tmp_path/'store',min_free_bytes=0)
    collections=setup_collections(tmp_path,store);records=AssistantRecords(store,collections)
    item=collections.items('source')[0]['id']
    job=records.enqueue('candidate_publication','describe',{'item_id':item})
    with patch.object(understand,'_verify_snapshot',return_value=tmp_path), \
         patch.object(understand,'_runtime_modules',return_value=modules):
        execute_assistant_job(records,collections,tmp_path,job['id'],captioner=candidate.describe_observation_first)
    published=records.get_job(job['id'])
    assert published['status']=='completed',published
    assert published['result']['text']==' A green leaf.\n'
    assert type(published['result']['identity'][library+'_version']) is str
    canonical(published['result']);assert store.health()['reserved_bytes']==0


def test_identity_before_preparation_and_import(tmp_path):
    with patch.object(candidate,'read_bytes',side_effect=ValueError('SECRET')), \
         patch.object(understand,'_prepare',side_effect=AssertionError('prepare')):
        with pytest.raises(understand.DescriptionError) as error:
            candidate.describe_observation_first(b'x',legacy_root=tmp_path)
    assert error.value.code=='identity_changed' and error.value.__cause__ is None


@pytest.mark.parametrize('exception',[ImportError('SECRET'),RuntimeError('SECRET')])
def test_external_failure_is_sanitized(tmp_path,exception):
    modules,_=runtime()
    modules[1].AutoProcessor.from_pretrained=lambda *a,**k:(_ for _ in ()).throw(exception)
    with pytest.raises(understand.DescriptionError) as error:invoke(tmp_path,modules)
    assert 'SECRET' not in str(error.value) and error.value.__cause__ is None
    assert error.value.__context__ is None


def test_no_eager_native_imports():
    tree=ast.parse(Path(candidate.__file__).read_text())
    for node in tree.body:
        if isinstance(node,ast.Import):
            assert not {a.name.split('.')[0] for a in node.names}&{'torch','transformers','qwen_vl_utils'}
        if isinstance(node,ast.ImportFrom):
            assert (node.module or '').split('.')[0] not in {'torch','transformers','qwen_vl_utils'}
