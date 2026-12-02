import hashlib
import sys
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np
import pytest

from test_app_storage import image_bytes
from leaflab.assistant import understand


class Tensor:
    def __init__(self, values): self.values=np.array(values)
    @property
    def shape(self): return self.values.shape
    def to(self, device): assert device=='mps'; return self
    def __getitem__(self, key): return Tensor(self.values[key])
    def tolist(self): return self.values.tolist()


def runtime(tokens=12, available=True):
    calls=[]
    class Context:
        def __enter__(self): pass
        def __exit__(self,*args): pass
    torch=SimpleNamespace(float16='fp16',backends=SimpleNamespace(mps=SimpleNamespace(is_available=lambda:available)),
        inference_mode=Context,__version__='test',mps=SimpleNamespace(empty_cache=lambda:calls.append('release')))
    class Processor:
        @classmethod
        def from_pretrained(cls,path,**kw):
            calls.append(('processor',kw));return cls()
        def apply_chat_template(self,messages,**kw):
            calls.append(('template',messages,kw))
            return {'input_ids':Tensor([list(range(tokens))])}
        def batch_decode(self,ids,**kw):
            calls.append(('decode',ids.tolist(),kw));return [' A green leaf.\n']
    class Model:
        @classmethod
        def from_pretrained(cls,path,**kw):calls.append(('model',kw));return cls()
        def to(self,device):assert device=='mps';return self
        def eval(self):calls.append('eval')
        def generate(self,**kw):
            calls.append(('generate',kw));return Tensor([list(range(tokens))+[91,92]])
    return (torch,SimpleNamespace(AutoProcessor=Processor,Qwen3VLForConditionalGeneration=Model,__version__='test')),calls


def test_native_caption_is_new_tokens_only_offline_mps_bounded(tmp_path):
    modules,calls=runtime()
    with patch.object(understand,'_verify_snapshot',return_value=tmp_path),patch.object(understand,'_runtime_modules',return_value=modules):
        result=understand.describe_image(image_bytes(),legacy_root=tmp_path)
    assert result['text']==' A green leaf.\n'
    assert result['input_sha256']==hashlib.sha256(image_bytes()).hexdigest()
    assert result['completion_reason']=='eos'
    assert result['identity']['model_revision']==understand.REVISION
    processor=next(c[1] for c in calls if isinstance(c,tuple) and c[0]=='processor')
    model=next(c[1] for c in calls if isinstance(c,tuple) and c[0]=='model')
    assert processor['local_files_only'] and model['local_files_only']
    assert model['dtype']=='fp16' and model['attn_implementation']=='eager'
    template=next(c for c in calls if isinstance(c,tuple) and c[0]=='template')
    assert [m['role'] for m in template[1]]==['system','user']
    content=template[1][1]['content'];assert len([c for c in content if c['type']=='image'])==1
    assert content[0]['image'].width*content[0]['image'].height<=200704
    assert template[2]['max_pixels']==200704
    generated=next(c[1] for c in calls if isinstance(c,tuple) and c[0]=='generate')
    assert generated['max_new_tokens']==128 and generated['do_sample'] is False and generated['num_beams']==1
    assert 'temperature' not in generated
    assert next(c[1] for c in calls if isinstance(c,tuple) and c[0]=='decode')==[[91,92]]
    assert calls[-1]=='release'


@pytest.mark.parametrize('library',['torch','transformers'])
def test_native_version_string_subclass_publishes_through_original_worker(tmp_path,monkeypatch,library):
    import json
    from leaflab.storage import Store
    from leaflab.assistant.records import AssistantRecords
    from leaflab.app.assistant import execute_assistant_job
    from leaflab.inference.contracts import canonical
    from test_assistant_collections import setup_collections
    class NativeVersion(str):pass # Installed torch.TorchVersion has this base type.
    modules,calls=runtime();setattr(modules[0 if library=='torch' else 1],'__version__',NativeVersion('2.11.0' if library=='torch' else '4.57.6'))
    path=understand._snapshot(tmp_path);path.mkdir(parents=True)
    raw=json.dumps({'model_type':'qwen3_vl','architectures':['Qwen3VLForConditionalGeneration']}).encode()
    blob=hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()
    (path/'config.json').write_bytes(raw)
    metadata=path/'.cache/huggingface/download';metadata.mkdir(parents=True)
    (metadata/'config.json.metadata').write_text(understand.REVISION+'\n'+blob+'\n1729000000.25\n')
    monkeypatch.setattr(understand,'SMALL',('config.json',));monkeypatch.setattr(understand,'SHARDS',{})
    monkeypatch.setattr(understand,'CONFIG_BLOB',blob)
    store=Store(tmp_path/'workspace',min_free_bytes=0);collections=setup_collections(tmp_path,store)
    records=AssistantRecords(store,collections);item=collections.items('source')[0]['id'];captured=[]
    def original_caption(data,**kwargs):
        result=understand.describe_image(data,legacy_root=tmp_path);captured.append(result);return result
    job=records.enqueue('generated_version_'+library,'describe',{'item_id':item})
    with patch.object(understand,'_runtime_modules',return_value=modules):
        execute_assistant_job(records,collections,tmp_path,job['id'],captioner=original_caption)
    saved=records.get_job(job['id'])
    assert saved['status']=='completed',saved
    assert len(captured)==1 and saved['result']==captured[0]
    assert type(captured[0]['identity']['torch_version']) is str
    assert type(captured[0]['identity']['transformers_version']) is str
    assert captured[0]['text']==' A green leaf.\n' and captured[0]['identity']['output_tokens']==2
    canonical(captured[0]);assert store.health()['reserved_bytes']==0
    assert len([c for c in calls if isinstance(c,tuple) and c[0]=='generate'])==1


def test_native_processor_requires_typed_content_for_every_role(tmp_path):
    modules,calls=runtime()
    original=modules[1].AutoProcessor.apply_chat_template
    def native_contract(self,messages,**kwargs):
        # Mirrors Transformers processing_utils.py's visual extraction before render.
        for message in messages:
            [content for content in message['content'] if content['type'] in ('image','video')]
        assert messages[0]['content']==[{'type':'text','text':understand.SYSTEM}]
        return original(self,messages,**kwargs)
    with patch.object(modules[1].AutoProcessor,'apply_chat_template',native_contract),patch.object(understand,'_verify_snapshot',return_value=tmp_path),patch.object(understand,'_runtime_modules',return_value=modules):
        assert understand.describe_image(image_bytes(),legacy_root=tmp_path)['text']==' A green leaf.\n'


@pytest.mark.parametrize('tokens,available,code',[(1537,True,'runtime_failure'),(12,False,'unavailable')])
def test_no_device_fallback_and_no_generation_over_token_bound(tmp_path,tokens,available,code):
    modules,calls=runtime(tokens,available)
    with patch.object(understand,'_verify_snapshot',return_value=tmp_path),patch.object(understand,'_runtime_modules',return_value=modules):
        with pytest.raises(understand.DescriptionError) as exc:understand.describe_image(image_bytes(),legacy_root=tmp_path)
    assert exc.value.code==code
    assert not any(isinstance(c,tuple) and c[0]=='generate' for c in calls)


def test_invalid_image_and_missing_snapshot_before_heavy_import(tmp_path):
    with patch.object(understand,'_runtime_modules',side_effect=AssertionError('heavy load')):
        with pytest.raises(understand.DescriptionError):understand.describe_image(b'bad',legacy_root=tmp_path)
        with pytest.raises(understand.DescriptionError):understand.describe_image(image_bytes(),legacy_root=tmp_path)
        ready=understand.description_readiness(tmp_path)
    assert ready['runtime_verified'] is False and ready['status']=='unavailable'


def test_base_import_has_no_heavy_modules():
    import ast
    tree=ast.parse(open(understand.__file__).read())
    for node in tree.body:
        if isinstance(node,ast.Import):assert not {a.name.split('.')[0] for a in node.names}&{'torch','transformers','qwen_vl_utils'}
        if isinstance(node,ast.ImportFrom):assert node.module.split('.')[0] not in ('torch','transformers','qwen_vl_utils')


def test_snapshot_retained_metadata_original_config_and_changed_commit(tmp_path):
    import json
    path=understand._snapshot(tmp_path);path.mkdir(parents=True)
    metadata=path/'.cache/huggingface/download';metadata.mkdir(parents=True)
    raw=json.dumps({'model_type':'qwen3_vl','architectures':['Qwen3VLForConditionalGeneration']}).encode()
    blob=hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()
    (path/'config.json').write_bytes(raw)
    meta=metadata/'config.json.metadata';meta.write_text(understand.REVISION+'\n'+blob+'\n1729000000.25\n')
    with patch.object(understand,'SMALL',('config.json',)),patch.object(understand,'SHARDS',{}),patch.object(understand,'CONFIG_BLOB',blob,create=True):
        assert understand._verify_snapshot(tmp_path)==path
        meta.write_text('a'*40+'\n'+blob+'\n1729000000.25\n')
        with pytest.raises(ValueError):understand._verify_snapshot(tmp_path)
        meta.write_text(understand.REVISION+'\n'+blob+'\nNaN\n')
        with pytest.raises(ValueError):understand._verify_snapshot(tmp_path)


APP_CASES=(('c01','3d107e7f636bcad6d06ea4e21b2d5957','19b4612394db43d9a0862de724f99cabeda49743688447a75ad1ad870f90425b'),
    ('control','00087487f7c3912d0c43a098c5575444','3ed8ea90fa4af2f7b651beb30eefe84b789bac9684c77503b672de759f70bca7'))


def app_raw(case):
    key,item,digest=case;command='qwen_reliability_20261001_app_'+key
    result=dict(schema_version=1,kind='describe',input_sha256=digest,text='Generated test text.\n',
        identity=dict(model_id=understand.MODEL,model_revision=understand.REVISION,device='mps',precision='float16',
            attention='eager',torch_version='2.11.0',transformers_version='4.57.6',input_tokens=258,output_tokens=82,
            max_pixels=200704,max_input_tokens=1536,max_new_tokens=128,
            prompt_sha256=hashlib.sha256((understand.SYSTEM+'\n'+understand.PROMPT).encode()).hexdigest(),
            do_sample=False,num_beams=1,weights_sha256={k:v[1] for k,v in understand.SHARDS.items()}),
        completion_reason='eos',elapsed_seconds=1.,limitations=['Generated test fixture, not native acceptance.'])
    job=dict(id=('1' if key=='c01' else '2')*32,command_id=command,kind='describe',status='completed',
        request={'item_id':item},done=1,total=1,phase='finished',result=result,error=None,
        created_at='2026-10-01T00:00:00Z',updated_at='2026-10-01T00:00:01Z')
    return dict(schema_version=1,kind='description_app_verification',command_id=command,elapsed_seconds=2.,job=job)


def raw_bytes(value):
    import json
    return json.dumps(value,sort_keys=True,separators=(',',':')).encode()


def write_app_raws(parent):
    for case in APP_CASES:(parent/('description_app_'+case[0]+'.json')).write_bytes(raw_bytes(app_raw(case)))


def receipt():
    return dict(schema_version=1,kind='description_app_acceptance',status='passed',error=None,model_id=understand.MODEL,
        model_revision=understand.REVISION,device='mps',precision='float16',attention='eager',max_pixels=200704,
        max_input_tokens=1536,max_new_tokens=128,deadline_seconds=300,do_sample=False,num_beams=1,
        torch_version='2.11.0',transformers_version='4.57.6',
        prompt_sha256=hashlib.sha256((understand.SYSTEM+'\n'+understand.PROMPT).encode()).hexdigest(),
        producer_sha256=hashlib.sha256(open(understand.__file__,'rb').read()).hexdigest(),
        cases=[dict(case_id=case[0],item_id=case[1],input_sha256=case[2],raw_result_name='description_app_'+case[0]+'.json',
            raw_result_sha256=hashlib.sha256(raw_bytes(app_raw(case))).hexdigest()) for case in APP_CASES])


def test_fixed_local_receipt_failure_refuses_profile_and_bad_identity(tmp_path):
    import json
    snapshot=understand._snapshot(tmp_path);snapshot.mkdir(parents=True)
    for name in (*understand.SMALL,*understand.SHARDS):(snapshot/name).touch()
    path=tmp_path/understand.RECEIPT;path.parent.mkdir(parents=True)
    write_app_raws(path.parent)
    with patch.object(understand.importlib.util,'find_spec',return_value=object()):
        assert understand.description_readiness(tmp_path)['runtime_verified'] is False
        path.write_text(json.dumps(dict(receipt(),status='failed',error='runtime_failure')))
        ready=understand.description_readiness(tmp_path)
        assert ready['available'] is False and ready['runtime_verified'] is False
        path.write_text(json.dumps(receipt()))
        ready=understand.description_readiness(tmp_path)
        assert ready['available'] is True and ready['runtime_verified'] is True
        path.write_text(json.dumps(dict(receipt(),model_revision='b'*40)))
        assert understand.description_readiness(tmp_path)['available'] is False
        path.write_text(json.dumps(dict(receipt(),producer_sha256='c'*64)))
        assert understand.description_readiness(tmp_path)['available'] is False
        path.write_text(json.dumps(receipt()))
        (path.parent/'description_app_c01.json').write_bytes(b'{"changed":true}')
        assert understand.description_readiness(tmp_path)['available'] is False


def test_receipt_binds_both_fixed_app_siblings(tmp_path):
    import json
    path=tmp_path/understand.RECEIPT;path.parent.mkdir(parents=True)
    write_app_raws(path.parent);path.write_text(json.dumps(receipt()))
    assert understand._acceptance(tmp_path)=='passed'
    for name in ('../description_app_c01.json','description_app_control.json','/tmp/private.json'):
        value=receipt();value['cases'][0]['raw_result_name']=name;path.write_text(json.dumps(value))
        assert understand._acceptance(tmp_path)=='invalid'


def test_new_reliability_receipt_path_is_not_historical():
    assert understand.RECEIPT=='outputs/visual_assistant/reliability_20261001/description_acceptance.json'


def test_historical_receipt_never_substitutes_for_fresh_acceptance(tmp_path):
    import json
    old=tmp_path/'outputs/visual_assistant/acceptance_20261001/description_smoke.json'
    old.parent.mkdir(parents=True);old.write_text(json.dumps(receipt()))
    (old.parent/'description_smoke_attempt01.json').write_bytes(b'{}')
    before={p.name:p.read_bytes() for p in old.parent.iterdir()}
    assert understand._acceptance(tmp_path)=='unverified'
    assert before=={p.name:p.read_bytes() for p in old.parent.iterdir()}


@pytest.mark.parametrize('change',['request','result_hash','model','tokens_bool','empty_text','failed','elapsed','case_order','missing_control'])
def test_app_receipt_rejects_semantic_tamper_even_with_matching_file_sha(tmp_path,change):
    import json
    path=tmp_path/understand.RECEIPT;path.parent.mkdir(parents=True);write_app_raws(path.parent)
    value=receipt();raw=app_raw(APP_CASES[0]);job=raw['job']
    if change=='request':job['request']['item_id']='f'*32
    elif change=='result_hash':job['result']['input_sha256']='f'*64
    elif change=='model':job['result']['identity']['model_revision']='f'*40
    elif change=='tokens_bool':job['result']['identity']['input_tokens']=True
    elif change=='empty_text':job['result']['text']=' '
    elif change=='failed':job.update(status='failed',error='runtime_failure',result=None)
    elif change=='elapsed':raw['elapsed_seconds']=301.
    elif change=='case_order':value['cases'].reverse()
    else:(path.parent/'description_app_control.json').unlink()
    encoded=raw_bytes(raw);(path.parent/'description_app_c01.json').write_bytes(encoded)
    if change not in ('case_order','missing_control'):value['cases'][0]['raw_result_sha256']=hashlib.sha256(encoded).hexdigest()
    path.write_text(json.dumps(value));assert understand._acceptance(tmp_path)=='invalid'
