"""Fresh leaf-only pretrained streams and isolated native Qwen external adapter.

OpenCLIP/Gemma prompts/loaders adapt tomato_matched_baselines/frozen.py without
its historical cohort, predictions, scheduler or Qwen4B prompt. Native leaf Qwen
runtime/parser/selected-checkpoint identities are preserved, never refitted.
"""
import argparse
from collections import Counter
from functools import lru_cache
import hashlib
import importlib.metadata
import io
import json
import math
from pathlib import Path
import re
import time

from .data import LABELS

METHOD_ID = 'leaf_matched_vlms_v1'
CONDITIONS = ('openclip', 'gemma4b', 'qwen_pretrained', 'qwen_lora')
OPENCLIP_SHA256 = '1bd3c7172de5b207ceac554f5ab5266166f3b9baccc9af5989bc801016d080ad'
GEMMA_REVISION = '093f9f388b31de276ce2de164bdc2081324b9767'
PARSER_VERSION = 'matched_strip_exact_v1'


def clip_texts():
    return ['A photograph of a tomato with ' + label.replace('_', ' ') + '.' for label in LABELS]


def instruction_messages():
    return [{'role':'system','content':'Classify the tomato photograph. Return one exact label only.'},
        {'role':'user','content':[{'type':'image'}, {'type':'text','text':
         'Identify the tomato disease. Choose exactly one label from:\n' + '\n'.join(LABELS)}]}]


def parse_label(text, condition):
    if condition not in CONDITIONS: raise ValueError('unsupported matched VLM')
    if type(text) is not str: return None
    if condition.startswith('qwen'):
        from .qwen_runtime import parse_label as native
        return native(text)
    return text.strip() if text.strip() in LABELS else None


def _stamp(path):
    path = Path(path)
    if not path.is_absolute() or path.resolve() != path or not path.is_file():
        raise ValueError('absolute regular nonsymlink asset required')
    s = path.stat()
    return s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns


@lru_cache(maxsize=128)
def _hash_file(path, stamp):
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda:stream.read(1024*1024), b''): h.update(block)
    if _stamp(path) != stamp: raise ValueError('asset changed during hashing')
    return h.hexdigest()


def _sha(path):
    path = Path(path).absolute()
    return _hash_file(path, _stamp(path))


def code_hashes():
    root = Path(__file__).parent
    return {n:_sha(root/n) for n in ('matched_vlms.py','automatic_train.py','automatic_data.py','data.py')}


def _gemma_assets(snapshot):
    root = Path(snapshot)
    if not root.is_absolute() or root.resolve() != root or not root.is_dir() or root.name != GEMMA_REVISION:
        raise ValueError('exact real Gemma snapshot required')
    try:
        config = root/'config.json'; _stamp(config)
        if json.loads(config.read_bytes())['model_type'] != 'gemma3': raise ValueError('wrong Gemma config')
        index_path = root/'model.safetensors.index.json'; _stamp(index_path)
        index = json.loads(index_path.read_bytes())
        shards = set(index['weight_map'].values())
        if not shards or any(type(s) is not str or Path(s).name != s or not s.endswith('.safetensors') for s in shards):
            raise ValueError('unsafe Gemma shard index')
        required = {'config.json','tokenizer.json','tokenizer_config.json','preprocessor_config.json',
                    'model.safetensors.index.json'} | shards
        required |= {p.name for p in root.iterdir() if p.is_file() or p.is_symlink()}
        hashes = {}
        for name in sorted(required):
            path = root/name; _stamp(path)
            receipt = root/'.cache/huggingface/download'/f'{name}.metadata'; _stamp(receipt)
            raw_receipt = receipt.read_bytes(); lines = raw_receipt.decode().splitlines()
            if len(lines) != 3 or lines[0] != GEMMA_REVISION or not math.isfinite(float(lines[2])):
                raise ValueError('Gemma receipt revision invalid')
            digest = _sha(path)
            if re.fullmatch('[0-9a-f]{64}',lines[1]): expected = digest
            elif re.fullmatch('[0-9a-f]{40}',lines[1]):
                raw = path.read_bytes()
                expected = hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()
            else: raise ValueError('invalid Gemma etag')
            if expected != lines[1]: raise ValueError('Gemma asset disagrees with retained receipt')
            hashes[name] = digest
            hashes[f'.cache/huggingface/download/{name}.metadata'] = hashlib.sha256(raw_receipt).hexdigest()
        return hashes
    except (OSError, KeyError, TypeError, UnicodeError, ValueError):
        raise ValueError('Gemma retained snapshot provenance inconsistent') from None


def _versions(names):
    result = {}
    for name in names:
        try: result[name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError: result[name] = 'not-installed'
    return result


def model_identity(condition, *, checkpoint=None, snapshot=None, device='cuda:0'):
    if condition not in CONDITIONS or re.fullmatch(r'cpu|cuda:\d+',device) is None:
        raise ValueError('unsupported matched condition/device')
    base = dict(labels=list(LABELS), device=device, canonical_image='RGB448-JPEG',
                libraries=_versions(('torch','Pillow','open-clip-torch' if condition=='openclip' else 'transformers')))
    if condition == 'openclip':
        if checkpoint is None or snapshot is not None or _sha(checkpoint) != OPENCLIP_SHA256:
            raise ValueError('OpenCLIP checkpoint pin mismatch')
        return dict(base, model_id='ViT-B-32', revision='laion2b_s34b_b79k', precision='float32',
            prompts=clip_texts(), preprocessing='native-eval-transform', score_type='normalized_cosine',
            tie_rule='first-index', asset_sha256s={'checkpoint':OPENCLIP_SHA256})
    if condition == 'gemma4b':
        if snapshot is None or checkpoint is not None: raise ValueError('Gemma snapshot required; no adapter')
        return dict(base, model_id='google/gemma-3-4b-it', revision=GEMMA_REVISION, precision='bfloat16',
            prompts=instruction_messages(), preprocessing='native-processor', attention='sdpa',
            pan_and_scan=False, processor_use_fast=True,
            generation=dict(do_sample=False,num_beams=1,max_new_tokens=32,use_cache=True,context_limit=4096),
            asset_sha256s=_gemma_assets(snapshot))
    from .qwen_runtime import MODEL_ID, MODEL_REVISION, messages, validate_snapshot
    return dict(base, model_id=MODEL_ID, revision=MODEL_REVISION, precision='bf16',
        prompts=messages(), preprocessing='native-leaf-RGB384-letterbox',
        asset_sha256s={'snapshot_receipt':validate_snapshot(snapshot)})


def _cohort(source_manifest, manifest, synthetic):
    from .automatic_train import load_automatic_inputs
    _, source = load_automatic_inputs(source_manifest,purpose='train',synthetic=synthetic)
    _, records = load_automatic_inputs(manifest,purpose='predict',synthetic=synthetic)
    source_items = [r['item'] for r in source]; items = [r['item'] for r in records]
    if all(x['split']=='validation' for x in items):
        if items != [x for x in source_items if x['split']=='validation']:
            raise ValueError('target must be exact source-validation population')
    else:
        allowed = {('plantseg','test'),('plantcity','external'),('imtiaz','external')}
        if any((x['dataset_id'],x['split']) not in allowed for x in items):
            raise ValueError('only complete validation or admitted nonsource targets allowed')
        for key in ('image_id','group_id','image_sha256'):
            if {x[key] for x in source_items} & {x[key] for x in items}:
                raise ValueError('source/nonsource identity leakage')
        if not synthetic and Counter((x['dataset_id'],x['split']) for x in items) != {
            ('plantseg','test'):39,('plantcity','external'):842,('imtiaz','external'):59}:
            raise ValueError('exact 940-image nonsource population required')
    if not synthetic and Counter(x['split'] for x in source_items) != {'train':580,'validation':138}:
        raise ValueError('exact 580/138 source identity required')
    return records


def make_row(item, output, condition, synthetic):
    from .qwen_runtime import METHOD_ID as QWEN_METHOD, PARSER_VERSION as QWEN_PARSER
    raw = output.get('raw_text'); usage = output.get('usage',{})
    if type(raw) is not str or type(usage) is not dict: raise ValueError('invalid completed VLM output')
    label = parse_label(raw,condition)
    row = dict({k:item[k] for k in ('image_id','dataset_id','group_id','image_sha256','split')},
        schema_version=1, method_id=QWEN_METHOD if condition.startswith('qwen') else METHOD_ID,
        condition=condition,synthetic=synthetic,raw_text=raw,
        parser_version=QWEN_PARSER if condition.startswith('qwen') else PARSER_VERSION,
        status='valid' if label is not None else 'invalid',predicted_label=label)
    if not condition.startswith('qwen'): row['usage']=usage
    if condition=='openclip':
        scores = output.get('cosine_similarities')
        if (type(scores) is not list or len(scores)!=3 or any(type(s) not in (float,int) or not math.isfinite(s) for s in scores)
                or label != LABELS[max(range(3),key=lambda i:scores[i])]):
            raise ValueError('invalid ordered cosine decision')
        row.update(cosine_similarities=scores,score_label_ids=list(LABELS))
    json.dumps(row,allow_nan=False)
    return row


def _error_row(item,condition,synthetic):
    base = make_row(item,dict(raw_text='',usage={}),condition if condition!='openclip' else 'gemma4b',synthetic)
    base.update(condition=condition,status='error',predicted_label=None,reason='invalid_model_output')
    if condition=='openclip': base.update(cosine_similarities=None,score_label_ids=list(LABELS))
    return base


def validate_rows(items, rows, condition, synthetic):
    if condition not in CONDITIONS or type(synthetic) is not bool or type(rows) is not list:
        raise ValueError('invalid row validation contract')
    index={x['image_id']:x for x in items}; seen=set()
    for row in rows:
        key=row.get('image_id') if type(row) is dict else None
        if key not in index or key in seen: raise ValueError('duplicate/unknown prediction identity')
        seen.add(key)
        expected = (_error_row(index[key],condition,synthetic) if row.get('status')=='error' else
            make_row(index[key],dict(raw_text=row.get('raw_text'),usage=row.get('usage',{}),
                cosine_similarities=row.get('cosine_similarities')),condition,synthetic))
        if row!=expected: raise ValueError('prediction identity/parser/score mismatch')


def _image(record, synthetic):
    from PIL import Image, ImageOps
    raw=record['path'].read_bytes()
    if hashlib.sha256(raw).hexdigest()!=record['item']['image_sha256']: raise ValueError('image changed after preflight')
    with Image.open(io.BytesIO(raw)) as image:
        if not synthetic and (image.mode!='RGB' or image.size!=(448,448) or image.format!='JPEG' or image.getexif().get(274,1)!=1):
            raise ValueError('expected admitted canonical 448 RGB JPEG')
        return ImageOps.exif_transpose(image).convert('RGB')


def predict(*, condition, manifest, source_manifest, output, checkpoint=None, snapshot=None,
            device='cuda:0', synthetic=False, runtime_factory=None):
    if runtime_factory is not None and not synthetic: raise ValueError('injected runtime requires synthetic fixture')
    identity=model_identity(condition,checkpoint=checkpoint,snapshot=snapshot,device=device)
    records=_cohort(source_manifest,manifest,synthetic)
    selected=None
    if condition.startswith('qwen'):
        from .qwen_train import _preflight, recipe
        _, native = _preflight(source_manifest,snapshot,synthetic)
        if (condition=='qwen_lora') != (checkpoint is not None): raise ValueError('Qwen adapter/condition mismatch')
        if checkpoint is not None:
            import torch
            selected=torch.load(Path(checkpoint),map_location='cpu',weights_only=True)
            prior=selected.get('binding',{})
            if (any(prior.get(k)!=v for k,v in native.items()) or prior.get('condition')!='qwen_lora'
                    or prior.get('recipe')!=recipe(prior.get('recipe',{}).get('epochs'),prior.get('recipe',{}).get('seed'))):
                raise ValueError('Qwen selected checkpoint original source/producer identity differs')
        binding=dict(native,condition=condition,source_manifest_sha256=native['manifest_sha256'],
            manifest_sha256=_sha(manifest),adapter_sha256=_sha(checkpoint) if checkpoint else None,
            checkpoint_sha256=_sha(checkpoint) if checkpoint else None,adapter_code_sha256s=code_hashes())
    else:
        binding=dict(schema_version=1,method_id=METHOD_ID,condition=condition,synthetic=synthetic,
            source_manifest_sha256=_sha(source_manifest),manifest_sha256=_sha(manifest),
            checkpoint_sha256=_sha(checkpoint) if checkpoint else None,model_identity=identity,code_sha256s=code_hashes())
    from .train import _atomic,_json_bytes
    out=Path(output).absolute();side=Path(str(out)+'.binding.json')
    if out.resolve()!=out or side.resolve()!=side: raise ValueError('unsafe prediction output')
    rows=[]
    if out.exists() or side.exists():
        if not out.is_file() or not side.is_file(): raise ValueError('incomplete prediction binding')
        previous=json.loads(side.read_bytes()); digest=previous.pop('output_sha256',None)
        raw=out.read_bytes()
        if previous!=binding or (digest is not None and hashlib.sha256(raw).hexdigest()!=digest):
            raise ValueError('prediction resume identity/bytes changed')
        if raw and not raw.endswith(b'\n'): raise ValueError('unfinished prediction tail')
        rows=[json.loads(line) for line in raw.splitlines()]
        validate_rows([r['item'] for r in records],rows,condition,synthetic)
        if [r['image_id'] for r in rows]!=[r['item']['image_id'] for r in records[:len(rows)]]:
            raise ValueError('prediction prefix order changed')
        if digest is not None and len(rows)!=len(records): raise ValueError('completed population incomplete')
        if len(rows)==len(records):
            if digest is None: _atomic(side,lambda f:f.write(_json_bytes(dict(binding,output_sha256=_sha(out)))))
            return dict(count=len(rows),**binding,output_sha256=_sha(out))
    engine=(runtime_factory or create_runtime)(condition=condition,snapshot=snapshot,checkpoint=checkpoint,
                                               device=device,selected=selected)
    out.parent.mkdir(parents=True,exist_ok=True)
    if not side.exists():
        _atomic(out,lambda f:f.write(b''));_atomic(side,lambda f:f.write(_json_bytes(binding)))
    for record in records[len(rows):]:
        image=_image(record,synthetic)
        try: row=make_row(record['item'],engine.predict(image),condition,synthetic)
        except ValueError: row=_error_row(record['item'],condition,synthetic)
        rows.append(row)
        payload=b''.join((json.dumps(r,sort_keys=True,allow_nan=False)+'\n').encode() for r in rows)
        _atomic(out,lambda f:f.write(payload))
    completed=dict(binding,output_sha256=_sha(out));_atomic(side,lambda f:f.write(_json_bytes(completed)))
    return dict(count=len(rows),**completed)


class OpenClip:
    def __init__(self,checkpoint,device):
        import torch
        import open_clip
        self.device=device
        self.model,_,self.preprocess=open_clip.create_model_and_transforms('ViT-B-32',pretrained=None,
                                                                           device=device,precision='fp32')
        open_clip.load_checkpoint(self.model,str(checkpoint),strict=True)
        self.model.eval().requires_grad_(False)
        with torch.inference_mode():
            self.texts=self.model.encode_text(open_clip.get_tokenizer('ViT-B-32')(clip_texts()).to(device),normalize=True)

    def predict(self,image):
        import torch
        with torch.inference_mode():
            pixels=self.preprocess(image).unsqueeze(0).to(self.device)
            features=self.model.encode_image(pixels,normalize=True)
            scores=(features.float() @ self.texts.float().T)[0].tolist()
        return dict(raw_text=LABELS[max(range(3),key=lambda i:scores[i])],cosine_similarities=scores,usage={})


class Gemma:
    def __init__(self,snapshot,device):
        import torch
        if not device.startswith('cuda:') or not torch.cuda.is_available() or not torch.cuda.is_bf16_supported():
            raise ValueError('Gemma requires CUDA BF16; no quantization fallback')
        from transformers import AutoProcessor,Gemma3ForConditionalGeneration
        self.device=device
        self.processor=AutoProcessor.from_pretrained(str(snapshot),local_files_only=True,use_fast=True)
        self.model=Gemma3ForConditionalGeneration.from_pretrained(str(snapshot),local_files_only=True,
            dtype=torch.bfloat16,device_map={'':device},attn_implementation='sdpa').eval()
        if getattr(self.model.config,'_commit_hash',None) not in (None,GEMMA_REVISION):
            raise ValueError('Gemma resolved revision mismatch')
        self.model.requires_grad_(False)

    def predict(self,image):
        import torch
        rendered=self.processor.apply_chat_template(instruction_messages(),tokenize=False,add_generation_prompt=True)
        inputs=self.processor(text=[rendered],images=[image],return_tensors='pt',padding=False,
                              truncation=False,do_pan_and_scan=False).to(self.device).to(dtype=torch.bfloat16)
        count=inputs['input_ids'].shape[1]
        if count+32>4096: raise ValueError('Gemma context exceeds frozen allowance')
        with torch.inference_mode():
            output=self.model.generate(**inputs,do_sample=False,num_beams=1,max_new_tokens=32,use_cache=True)
        completion=output[:,count:]
        raw=self.processor.batch_decode(completion,skip_special_tokens=True,clean_up_tokenization_spaces=False)[0]
        return dict(raw_text=raw,usage=dict(input_tokens=count,output_tokens=completion.shape[1]))


def create_runtime(*,condition,snapshot,checkpoint,device,selected):
    if condition=='openclip': return OpenClip(checkpoint,device)
    if condition=='gemma4b': return Gemma(snapshot,device)
    from .qwen_runtime import QwenRuntime
    if device!='cuda:0': raise ValueError('native Qwen runtime is fixed to cuda:0')
    runtime=QwenRuntime.from_local(Path(snapshot),trainable=condition=='qwen_lora',
                                  seed=selected['binding']['recipe']['seed'] if selected else 20260921)
    if selected: runtime.load_adapter_state(selected['weights'])
    class NativeQwen:
        def predict(self,image): return dict(raw_text=runtime.generate(image),usage={})
    return NativeQwen()


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__); sub=parser.add_subparsers(dest='command',required=True)
    p=sub.add_parser('predict');p.add_argument('--condition',choices=CONDITIONS,required=True)
    for name in ('manifest','source-manifest','output'):p.add_argument('--'+name,type=Path,required=True)
    for name in ('snapshot','checkpoint'):p.add_argument('--'+name,type=Path)
    p.add_argument('--device',default='cuda:0');p.add_argument('--synthetic',action='store_true')
    args=vars(parser.parse_args(argv));args.pop('command');print(json.dumps(predict(**args),sort_keys=True,allow_nan=False))
    return 0


if __name__=='__main__':raise SystemExit(main())
