"""Instance-local observation, never a native model loader.

Only caller-authorized in-memory runtimes are accepted. CLI does not expose this.
"""
import hashlib
import inspect
from pathlib import Path
from collections.abc import Mapping

from . import records as r
from .controls import effective_messages
from .store import evidence


def _snapshot(value):
    return r.parse_json(r.canonical(value))


def _runtime_check(runtime, attempt):
    from experiments.leaf_reference import qwen_runtime as frozen
    r.require(type(runtime) is frozen.QwenRuntime and not runtime.trainable_names,'pretrained exact runtime required')
    r.require(not {'encode','generate'} & set(vars(runtime)),'runtime override')
    path=Path(inspect.getsourcefile(frozen.QwenRuntime))
    r.require(path.stat().st_size<64*1024 and not path.is_symlink())
    raw=path.read_bytes()
    r.require(hashlib.sha256(raw).hexdigest()==r.RUNTIME_SHA,'changed producer')
    # Detect patched methods, including replacing the class's method in memory.
    for name in ('encode','generate'):
        method=getattr(frozen.QwenRuntime,name)
        r.require(inspect.getsourcefile(method)==str(path) and inspect.getsource(method).strip() in raw.decode())
    r.require(runtime.device==attempt.journal.manifest['profile']['device'])
    return frozen


class ProcessorObserver:
    def __init__(self, inner, attempt):
        self.inner,self.attempt=inner,attempt

    def __getattr__(self,key):
        return getattr(self.inner,key)

    def apply_chat_template(self, messages, **kwargs):
        effective=effective_messages(messages,self.attempt.identity['trial'])
        r.require(kwargs==dict(tokenize=False,add_generation_prompt=True))
        # Prevalidate known message limits before underlying rendering.
        requested=_snapshot(messages); captured_effective=_snapshot(effective)
        rendered=self.inner.apply_chat_template(effective,**kwargs)
        r.text(rendered,r.PROMPT_CAP)
        self.attempt.event('template',dict(requested=requested,effective=captured_effective,
            kwargs=_snapshot(kwargs),rendered=rendered,prompt_sha256=hashlib.sha256(rendered.encode()).hexdigest()))
        return rendered

    def __call__(self, **kwargs):
        r.closed(kwargs,('text','images','return_tensors','padding','truncation','do_resize','return_offsets_mapping'))
        images=kwargs['images']; r.require(type(images) is list and len(images)==1)
        image=images[0]; r.require(image.mode=='RGB' and image.size==(384,384),'processor RGB384 required')
        key=self.attempt.blob(r.rgb_header(384,384),image.tobytes())
        self.attempt.event('processor_input',dict(rgb=key,kwargs=_snapshot({k:v for k,v in kwargs.items() if k!='images'})))
        out=self.inner(**kwargs)
        tensors=capture_tensors(self.attempt,out)
        from .store import tensor_refs
        tensor_refs(tensors,load_blobs(self.attempt,tensors))
        self.attempt.event('processor_output',dict(tensors=tensors))
        return out

    def batch_decode(self, ids, **kwargs):
        h,raw=r.tensor_payload(ids); key=self.attempt.blob(h,raw)
        tokens=ids.detach().cpu().tolist()
        r.require(len(tokens)==1 and 0<len(tokens[0])<=32)
        gen=next(e['fields'] for e in self.attempt.events if e['stage']=='generation_input')
        self.attempt.event('decode_input',dict(continuation=key,kwargs=_snapshot(kwargs),
            eos_positions=[i for i,t in enumerate(tokens[0]) if t in gen['eos_ids']],cap_reached=len(tokens[0])==32))
        validate_captured(self.attempt)
        out=self.inner.batch_decode(ids,**kwargs)
        r.require(type(out) is list and len(out)==1 and type(out[0]) is str and len(out[0].encode())<=r.RAW_CAP)
        from experiments.leaf_reference.qwen_runtime import parse_label
        self.attempt.event('decode_output',dict(raw_text=out[0],parsed_label=parse_label(out[0])))
        return out


def capture_tensors(attempt, tensors):
    r.require(isinstance(tensors,Mapping) and len(tensors)==len(r.TENSORS))
    r.require(all(type(k) is str for k in tensors) and set(tensors)==set(r.TENSORS))
    result={}
    for key,value in tensors.items():
        h,raw=r.tensor_payload(value)
        result[key]=dict(payload=attempt.blob(h,raw),device=str(value.device),strides=list(value.stride()))
    return result


def load_blobs(attempt, extra=None):
    from .store import read_file
    blobs={}; refs=set()
    def collect(value):
        if type(value) is dict:
            for key,item in value.items():
                if key in ('rgb','sequence','continuation','payload'):
                    r.digest_text(item); refs.add(item)
                else: collect(item)
        elif type(value) is list:
            for item in value: collect(item)
    collect(attempt.events); collect(extra)
    r.require(len(refs)<=32,'attempt payload bound')
    for key in refs:
        path=attempt.journal.root/'blobs'/f'{key}.json'
        h=r.parse_json(read_file(path)); raw=read_file(path.with_suffix('.bin'),r.TENSOR_CAP)
        r.require(r.payload_digest(h,raw)==path.stem)
        blobs[path.stem]=(h,raw)
    return blobs


def validate_captured(attempt):
    return evidence(attempt.events,load_blobs(attempt),attempt.identity['trial'],
                    attempt.journal.manifest['profile']['device'])


class ModelObserver:
    def __init__(self, inner, processor, attempt):
        self.inner,self.processor,self.attempt=inner,processor,attempt

    def eval(self):
        return self.inner.eval()

    def generate(self, **kwargs):
        r.closed(kwargs,(*r.TENSORS,*r.GENERATION))
        args={k:kwargs[k] for k in r.GENERATION}
        r.require(r.canonical(args)==r.canonical(r.GENERATION))
        config=getattr(self.inner,'generation_config',None)
        eos=getattr(config,'eos_token_id',None); pad=getattr(config,'pad_token_id',None)
        eos=[eos] if type(eos) is int else eos
        r.require(type(eos) is list and 0<len(eos)<=16,'unresolved EOS')
        for value in eos: r.integer(value)
        r.integer(pad)
        image_token=getattr(self.processor,'image_token_id',None); r.integer(image_token)
        r.require((kwargs['input_ids']==image_token).sum().item()==144,'144 image tokens required')
        tensors=capture_tensors(self.attempt,{k:kwargs[k] for k in r.TENSORS})
        self.attempt.event('generation_input',dict(tensors=tensors,kwargs=args,eos_ids=list(eos),pad_id=pad,image_token_id=image_token,
            config_source=dict(eos='model.generation_config',pad='model.generation_config')))
        validate_captured(self.attempt)
        self.attempt.event('generation_entered',{})
        out=self.inner.generate(**kwargs)
        self.attempt.event('generation_returned',{})
        h,raw=r.tensor_payload(out)
        self.attempt.event('output_captured',dict(sequence=self.attempt.blob(h,raw)))
        validate_captured(self.attempt)
        return out


def observe(runtime, image, *, attempt, trial):
    """Execute only the supplied runtime, preserving delegate objects and results."""
    try:
        r.require(attempt.status is None and [e['stage'] for e in attempt.events]==['reserved'],'attempt already entered')
        frozen=_runtime_check(runtime,attempt)
        r.require(attempt.identity['trial']==trial and trial in r.TRIALS)
        r.require(image.mode=='RGB' and image.size==(448,448),'supplied RGB448 required')
        raw=image.tobytes()
        r.require(hashlib.sha256(raw).hexdigest()==attempt.identity['supplied_rgb_sha256'],'supplied identity')
        if trial=='gray_canonical': r.require(raw==bytes([128])*(448*448*3),'gray control')
        processor=ProcessorObserver(runtime.processor,attempt)
        model=ModelObserver(runtime.model,runtime.processor,attempt)
        observed=frozen.QwenRuntime(model,processor,device=runtime.device,trainable_names=())
        text=observed.generate(image)
        validate_captured(attempt)
        attempt.finish('complete',{})
        return text
    except BaseException as exc:
        if attempt.status is None:
            category='interrupted' if not isinstance(exc,Exception) else 'capture_failed'
            try: attempt.finish('incomplete',dict(error_category=category))
            except (OSError,ValueError): pass
        raise
