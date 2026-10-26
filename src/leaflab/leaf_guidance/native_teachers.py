"""Local pinned Qwen/Gemma/Pixtral generation for leaf guidance, never downloads.

Uses the already acquired family formats. No industrial workflow dependency.
API references are pinned in docs/guides/leaflab-guided-review.md.
"""
import hashlib
import importlib
import importlib.metadata
import importlib.util
import json
import os
from pathlib import Path
import platform

from .contracts import require,identity,TEACHERS
from .teacher_work import prompt
from leaflab.storage.files import regular,identity as file_identity


def check_preprocessing_dependencies(families):
    """Fail before paid model loading; no download, image decode or repair."""
    require(set(families)<=set(TEACHERS),'unknown teacher family')
    result={}
    if 'pixtral' in families:
        try:cv2=importlib.import_module('cv2')
        except (ImportError,OSError) as exc:
            raise ValueError('Pixtral requires a working OpenCV preprocessing dependency before model loading') from exc
        require(callable(getattr(cv2,'resize',None)) and isinstance(getattr(cv2,'__version__',None),str),
                'Pixtral OpenCV preprocessing API is incomplete')
        result['opencv']=cv2.__version__
    return result


def check_file(path,size,sha):
    identity(sha);before=regular(path)
    require(size is None or before.st_size==size,'asset size differs')
    hasher=hashlib.sha256()
    with os.fdopen(os.open(path,os.O_RDONLY|os.O_NOFOLLOW),'rb') as stream:
        require(file_identity(os.fstat(stream.fileno()))==file_identity(before),'asset replaced')
        while chunk:=stream.read(2**20):hasher.update(chunk)
        require(file_identity(os.fstat(stream.fileno()))==file_identity(before)==file_identity(regular(path)),'asset changed')
    require(hasher.hexdigest()==sha,'asset hash differs')


def verify_assets(assets,runtime,family):
    require(family in TEACHERS and runtime['family']==family,'teacher family differs')
    root=Path(assets['snapshot']);require(root.is_absolute(),'absolute model snapshot required')
    for relative,item in assets['files'].items():
        p=Path(relative);require(not p.is_absolute() and '..' not in p.parts,'unsafe asset path')
        check_file(root/p,item['size_bytes'],item['sha256'])
    require(sum(v['size_bytes'] for v in assets['files'].values())==assets['bytes'],'asset total differs')
    roots={}
    for package,version in runtime['versions'].items():
        require(importlib.metadata.version(package.replace('_','-'))==version,'installed runtime version differs')
        spec=importlib.util.find_spec(package)
        require(spec is not None and spec.submodule_search_locations,'installed package missing')
        roots[package]=Path(next(iter(spec.submodule_search_locations))).absolute()
    for package,relative,sha in runtime['source_files']:
        p=Path(relative);require(not p.is_absolute() and '..' not in p.parts,'unsafe runtime path')
        check_file(roots[package]/p,None,sha)
    if family in ('qwen','gemma'):
        cfg=json.loads((root/'config.json').read_text())
        require(cfg['model_type']=={'qwen':'qwen3_vl','gemma':'gemma4_unified'}[family],'model format differs')
    else:
        require({'params.json','tekken.json','consolidated.safetensors'}<=set(assets['files']),'original Pixtral format required')
    return root


class HFGenerator:
    def __init__(self,family,model,processor):
        self.family=family;self.model=model;self.processor=processor

    def __call__(self,batch):
        import torch
        texts=[];images=[]
        for task,pictures in batch:
            messages=[dict(role='user',content=[dict(type='image',image=p) for p in pictures]+[dict(type='text',text=prompt(task))])]
            texts.append(self.processor.apply_chat_template(messages,tokenize=False,add_generation_prompt=True,enable_thinking=False))
            if self.family=='gemma':images.append(pictures)
            else:images.extend(pictures)
        policy={'size':{'shortest_edge':4096,'longest_edge':262144}} if self.family=='qwen' else {'max_soft_tokens':280}
        inputs=dict(self.processor(text=texts,images=images,return_tensors='pt',padding=True,add_special_tokens=False,**policy))
        require(inputs['input_ids'].shape[-1]<=8192,'teacher prompt token cap exceeded')
        inputs={k:v.to(device=self.model.device,dtype=self.model.dtype if v.is_floating_point() else v.dtype)
                if torch.is_tensor(v) else v for k,v in inputs.items()}
        with torch.inference_mode():
            generated=self.model.generate(**inputs,max_new_tokens=768,do_sample=False,use_cache=True)
        return self.processor.batch_decode(generated[:,inputs['input_ids'].shape[-1]:],skip_special_tokens=True,
                                           clean_up_tokenization_spaces=False)


class PixtralGenerator:
    def __init__(self,model,tokenizer):self.model=model;self.tokenizer=tokenizer

    def __call__(self,batch):
        from mistral_common.protocol.instruct.messages import UserMessage,ImageChunk,TextChunk
        from mistral_common.protocol.instruct.request import ChatCompletionRequest
        from mistral_inference.generate import generate
        encoded=[]
        for task,pictures in batch:
            request=ChatCompletionRequest(messages=[UserMessage(content=[ImageChunk(image=p) for p in pictures]+[TextChunk(text=prompt(task))])],
                                          truncate_for_context_length=False)
            value=self.tokenizer.encode_chat_completion(request)
            require(len(value.tokens)<=8192 and len(value.images)==4,'bounded four-image Pixtral request required')
            encoded.append(value)
        eos=self.tokenizer.instruct_tokenizer.tokenizer.eos_id
        tokens,_=generate([v.tokens for v in encoded],self.model,images=[v.images for v in encoded],
                          max_tokens=768,temperature=0.,eos_id=eos)
        if not tokens:tokens=[[] for _ in batch]
        return [self.tokenizer.decode(row[:row.index(eos)] if eos in row else row) for row in tokens]


def load(assets,runtime,family,*,batch_size):
    require(platform.system()=='Linux','teachers require the approved remote Linux host')
    require(type(batch_size) is int and 1<=batch_size<=8,'teacher batch size 1..8 required')
    check_preprocessing_dependencies((family,))
    root=verify_assets(assets,runtime,family)
    import torch
    require(torch.cuda.is_available() and torch.cuda.is_bf16_supported(),'CUDA BF16 required; no local fallback')
    torch.set_num_threads(2)
    if family in ('qwen','gemma'):
        from transformers import AutoProcessor
        if family=='qwen':
            from transformers import Qwen3VLForConditionalGeneration as Model
        else:
            from transformers import Gemma4UnifiedForConditionalGeneration as Model
        processor=AutoProcessor.from_pretrained(str(root),local_files_only=True,trust_remote_code=False)
        processor.tokenizer.padding_side='left'
        require(processor.tokenizer.pad_token_id is not None,'native tokenizer padding token missing')
        model=Model.from_pretrained(str(root),local_files_only=True,trust_remote_code=False,dtype=torch.bfloat16,
                                    attn_implementation='eager').to('cuda').eval()
        return HFGenerator(family,model,processor)
    from mistral_inference.transformer import Transformer
    from mistral_common.tokens.tokenizers.mistral import MistralTokenizer
    tokenizer=MistralTokenizer.from_file(str(root/'tekken.json'))
    model=Transformer.from_folder(root,max_batch_size=batch_size,device='cuda',dtype=torch.bfloat16,softmax_fp32=True)
    return PixtralGenerator(model,tokenizer)
