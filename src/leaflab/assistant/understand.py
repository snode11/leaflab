"""One original offline Qwen description; called only inside the isolated worker.

Presence is not runtime acceptance. The controller owns the 300-second wall
deadline (including cold loading); no model survives this one-job process.
"""
import hashlib
import importlib.util
import io
import json
import math
import os
import re
from pathlib import Path
import time

from leaflab.storage.files import read_bytes, regular, identity

MODEL='Qwen/Qwen3-VL-4B-Instruct'
REVISION='ebb281ec70b05090aa6165b016eac8ec08e71b17'
CONFIG_BLOB='22be8bb79043d39840ca5e70d7a2dab80311602c'
MAX_PIXELS=200704
MAX_INPUT=1536
MAX_OUTPUT=128
PROMPT='Describe the visible contents of this image in a few concise sentences. Mention observable appearance and spatial details. Do not diagnose disease, infer hidden facts, or give treatment advice.'
SYSTEM='You describe images. Report only visible evidence and clearly distinguish uncertainty.'
RECEIPT='outputs/visual_assistant/reliability_20261001/description_acceptance.json'
SHARDS={
    'model-00001-of-00002.safetensors':(4967229296,'30a01a0556622645a3cce87b655bbbbbc1f170c196099f1b666c93202c3339a9'),
    'model-00002-of-00002.safetensors':(3908490048,'046296a2a387efb43b0c997d5833c789604d168834f6e0d3064bf7bb13d002a6'),
}
SMALL=('config.json','chat_template.json','tokenizer.json','tokenizer_config.json',
       'preprocessor_config.json','model.safetensors.index.json','generation_config.json',
       'vocab.json','merges.txt','video_preprocessor_config.json')


class DescriptionError(ValueError):
    def __init__(self,code):
        self.code=code
        super().__init__('Local image description unavailable: '+code+'.')


def _snapshot(root):
    return Path(root)/'outputs/ubuntu_assets/fyp_model_store/qwen3_vl_4b'/REVISION


def description_readiness(legacy_root):
    path=_snapshot(legacy_root)
    present=path.is_dir() and not path.is_symlink() and all(
        (path/name).is_file() and not (path/name).is_symlink() for name in (*SMALL,*SHARDS))
    dependencies=all(importlib.util.find_spec(name) is not None for name in ('torch','transformers','PIL'))
    available=present and dependencies
    acceptance=_acceptance(legacy_root)
    verified=available and acceptance=='passed'
    available=available and acceptance not in ('failed','invalid')
    return dict(available=available,status='accepted' if verified else 'available_unverified' if available else 'unavailable',
        verification='runtime_receipt' if verified else 'presence_only',runtime_verified=verified,acceptance=acceptance,
        model_id=MODEL,model_revision=REVISION,
        limitations=['Actual MPS FP16 acceptance is required.',
                     'Generated descriptions are unverified, not diagnostic advice.'])


def _acceptance(legacy_root):
    path=Path(legacy_root)/RECEIPT
    if not path.exists() and not path.is_symlink():return 'unverified'
    try:
        def unique(pairs):
            value={}
            for k,v in pairs:
                if k in value:raise ValueError('duplicate')
                value[k]=v
            return value
        receipt=json.loads(read_bytes(path,16384),object_pairs_hook=unique)
        expected=dict(schema_version=1,kind='description_app_acceptance',status='passed',error=None,
            model_id=MODEL,model_revision=REVISION,device='mps',precision='float16',attention='eager',
            max_pixels=MAX_PIXELS,max_input_tokens=MAX_INPUT,max_new_tokens=MAX_OUTPUT,deadline_seconds=300,
            do_sample=False,num_beams=1,torch_version='2.11.0',transformers_version='4.57.6',
            prompt_sha256=hashlib.sha256((SYSTEM+'\n'+PROMPT).encode()).hexdigest())
        if type(receipt) is not dict or set(receipt)!=set(expected)|{'producer_sha256','cases'}:
            raise ValueError('fields')
        if any(type(receipt[k]) is not type(v) or receipt[k]!=v for k,v in expected.items()):raise ValueError('profile')
        if type(receipt['producer_sha256']) is not str or re.fullmatch('[0-9a-f]{64}',receipt['producer_sha256']) is None:
            raise ValueError('producer digest')
        read_bytes(Path(__file__).absolute(),1024**2,receipt['producer_sha256'])
        if type(receipt['cases']) is not list or len(receipt['cases'])!=2:raise ValueError('two cases required')
        for case,expected_case in zip(receipt['cases'],_APP_CASES):
            _verify_app_case(path.parent,case,expected_case,expected,unique)
        return 'passed'
    except Exception:return 'invalid'


def _verify_snapshot(root):
    """Check retained HF metadata and original shard pins before runtime imports."""
    path=_snapshot(root)
    if path.name!=REVISION or path.is_symlink() or not path.is_dir():raise ValueError('snapshot')
    for name in (*SMALL,*SHARDS):
        lines=read_bytes(path/'.cache/huggingface/download'/(name+'.metadata'),4096).decode('ascii').splitlines()
        if len(lines)!=3 or lines[0]!=REVISION or not math.isfinite(float(lines[2])):raise ValueError('metadata')
        if name in SHARDS:
            size,expected=SHARDS[name]
            if lines[1]!=expected:raise ValueError('shard metadata')
            before=regular(path/name)
            if before.st_size!=size:raise ValueError('shard size')
            fd=os.open(path/name,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
            digest=hashlib.sha256()
            with os.fdopen(fd,'rb') as stream:
                if identity(before)!=identity(os.fstat(stream.fileno())):raise ValueError('changed shard')
                for chunk in iter(lambda:stream.read(1024**2),b''):digest.update(chunk)
                if identity(before)!=identity(os.fstat(stream.fileno())):raise ValueError('changed shard')
            if identity(before)!=identity(regular(path/name)) or digest.hexdigest()!=expected:raise ValueError('shard identity')
        else:
            data=read_bytes(path/name,16*1024**2)
            blob=hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()
            if blob!=lines[1]:raise ValueError('file identity')
            if name=='config.json':
                cfg=json.loads(data)
                if (blob!=CONFIG_BLOB or cfg.get('model_type')!='qwen3_vl'
                        or cfg.get('architectures')!=['Qwen3VLForConditionalGeneration']):raise ValueError('original model')
    if any(path.glob('*adapter*')):raise ValueError('adapted model not admitted')
    return path


def _runtime_modules():
    import torch
    import transformers
    return torch,transformers


def _prepare(data):
    if type(data) is not bytes or not 0<len(data)<=8*1024**2:raise DescriptionError('invalid_image')
    from PIL import Image,ImageOps
    try:
        with Image.open(io.BytesIO(data)) as source:
            if (source.format not in ('JPEG','PNG','WEBP') or source.width*source.height>20_000_000
                    or getattr(source,'n_frames',1)!=1):raise ValueError('image')
            source.load()
            image=ImageOps.exif_transpose(source).convert('RGB')
            image.thumbnail((448,448))
            # A fresh image removes EXIF/file metadata before native processing.
            clean=Image.new('RGB',image.size);clean.paste(image)
            return clean
    except Exception:raise DescriptionError('invalid_image') from None


def describe_image(data,*,legacy_root):
    started=time.monotonic();image=_prepare(data)
    try:path=_verify_snapshot(legacy_root)
    except Exception:raise DescriptionError('identity_changed') from None
    code=None;result=None;torch=None
    try:
        torch,transformers=_runtime_modules()
        if not torch.backends.mps.is_available():raise DescriptionError('unavailable')
        processor=transformers.AutoProcessor.from_pretrained(str(path),local_files_only=True,revision=REVISION)
        model=transformers.Qwen3VLForConditionalGeneration.from_pretrained(str(path),local_files_only=True,
            revision=REVISION,dtype=torch.float16,attn_implementation='eager')
        model=model.to('mps');model.eval()
        messages=[dict(role='system',content=[dict(type='text',text=SYSTEM)]),dict(role='user',content=[
            dict(type='image',image=image),dict(type='text',text=PROMPT)])]
        inputs=processor.apply_chat_template(messages,tokenize=True,add_generation_prompt=True,
            return_dict=True,return_tensors='pt',max_pixels=MAX_PIXELS)
        count=inputs['input_ids'].shape[-1]
        if type(count) is not int or not 0<count<=MAX_INPUT:raise DescriptionError('runtime_failure')
        inputs={key:value.to('mps') for key,value in inputs.items()}
        with torch.inference_mode():
            output=model.generate(**inputs,do_sample=False,num_beams=1,max_new_tokens=MAX_OUTPUT)
        new=output[:,count:];new_count=new.shape[-1]
        if not 0<new_count<=MAX_OUTPUT:raise DescriptionError('runtime_failure')
        texts=processor.batch_decode(new,skip_special_tokens=True,clean_up_tokenization_spaces=False)
        if len(texts)!=1 or type(texts[0]) is not str or not texts[0].strip():raise DescriptionError('runtime_failure')
        texts[0].encode('utf-8')
        result=dict(schema_version=1,kind='describe',input_sha256=hashlib.sha256(data).hexdigest(),text=texts[0],
            identity=dict(model_id=MODEL,model_revision=REVISION,device='mps',precision='float16',attention='eager',
                torch_version=str(torch.__version__),transformers_version=str(transformers.__version__),
                input_tokens=count,output_tokens=new_count,max_pixels=MAX_PIXELS,max_input_tokens=MAX_INPUT,
                max_new_tokens=MAX_OUTPUT,prompt_sha256=hashlib.sha256((SYSTEM+'\n'+PROMPT).encode()).hexdigest(),
                do_sample=False,num_beams=1,weights_sha256={k:v[1] for k,v in SHARDS.items()}),
            completion_reason='length' if new_count==MAX_OUTPUT else 'eos',elapsed_seconds=time.monotonic()-started,
            limitations=['Generated visible content is unverified, not a diagnosis or treatment recommendation.'])
    except DescriptionError as exc:code=exc.code
    except ImportError:code='unavailable'
    except Exception:code='runtime_failure'
    finally:
        # Discard model/input/third-party exceptions before raising a closed error.
        model=processor=inputs=output=new=messages=None
        if torch is not None:
            try:torch.mps.empty_cache()
            except Exception:pass
    if code is not None:raise DescriptionError(code) from None
    return result


# Two prospectively fixed app-publication checks, never historical smoke fallback.
_APP_CASES=(('c01','3d107e7f636bcad6d06ea4e21b2d5957',
    '19b4612394db43d9a0862de724f99cabeda49743688447a75ad1ad870f90425b'),
    ('control','00087487f7c3912d0c43a098c5575444',
    '3ed8ea90fa4af2f7b651beb30eefe84b789bac9684c77503b672de759f70bca7'))


def _seconds(value):
    return type(value) in (int,float) and math.isfinite(value) and 0<=value<=300


def _verify_app_case(parent,case,expected,profile,unique):
    key,item,digest=expected;name='description_app_'+key+'.json';command='qwen_reliability_20261001_app_'+key
    fields={'case_id','item_id','input_sha256','raw_result_name','raw_result_sha256'}
    if type(case) is not dict or set(case)!=fields:raise ValueError('case fields')
    for field,value in (('case_id',key),('item_id',item),('input_sha256',digest),('raw_result_name',name)):
        if type(case[field]) is not str or case[field]!=value:raise ValueError('case identity')
    sha=case['raw_result_sha256']
    if type(sha) is not str or re.fullmatch('[0-9a-f]{64}',sha) is None:raise ValueError('raw digest')
    raw=json.loads(read_bytes(parent/name,1024**2,sha),object_pairs_hook=unique)
    if type(raw) is not dict or set(raw)!={'schema_version','kind','command_id','elapsed_seconds','job'}:
        raise ValueError('raw fields')
    if (type(raw['schema_version']) is not int or raw['schema_version']!=1
            or raw['kind']!='description_app_verification' or raw['command_id']!=command
            or not _seconds(raw['elapsed_seconds'])):raise ValueError('raw identity')
    job=raw['job'];job_fields={'id','command_id','kind','status','request','done','total','phase','result','error','created_at','updated_at'}
    if type(job) is not dict or set(job)!=job_fields:raise ValueError('job fields')
    if (type(job['id']) is not str or re.fullmatch('[0-9a-f]{32}',job['id']) is None
            or job['command_id']!=command or job['kind']!='describe' or job['status']!='completed'
            or job['phase']!='finished' or job['error'] is not None or job['request']!={'item_id':item}
            or any(type(job[k]) is not int or job[k]!=1 for k in ('done','total'))
            or any(type(job[k]) is not str or not job[k] for k in ('created_at','updated_at'))):
        raise ValueError('completed job required')
    result=job['result']
    if type(result) is not dict or set(result)!={'schema_version','kind','input_sha256','text','identity','completion_reason','elapsed_seconds','limitations'}:
        raise ValueError('result fields')
    if (type(result['schema_version']) is not int or result['schema_version']!=1 or result['kind']!='describe'
            or result['input_sha256']!=digest or type(result['text']) is not str or not result['text'].strip()
            or len(result['text'].encode('utf-8'))>32768 or not _seconds(result['elapsed_seconds'])
            or result['completion_reason'] not in ('eos','length','stop','max_new_tokens')
            or type(result['limitations']) is not list or any(type(v) is not str for v in result['limitations'])):
        raise ValueError('result identity')
    identity=result['identity'];expected_identity={k:profile[k] for k in (
        'model_id','model_revision','device','precision','attention','max_pixels','max_input_tokens',
        'max_new_tokens','do_sample','num_beams','prompt_sha256','torch_version','transformers_version')}
    expected_identity['weights_sha256']={name:value[1] for name,value in SHARDS.items()}
    if type(identity) is not dict or set(identity)!=set(expected_identity)|{'input_tokens','output_tokens'}:
        raise ValueError('native identity fields')
    if any(type(identity[k]) is not type(v) or identity[k]!=v for k,v in expected_identity.items()):
        raise ValueError('native profile')
    if (type(identity['input_tokens']) is not int or not 0<identity['input_tokens']<=MAX_INPUT
            or type(identity['output_tokens']) is not int or not 0<identity['output_tokens']<=MAX_OUTPUT):
        raise ValueError('native token bounds')
