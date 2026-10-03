"""General text/image retrieval using one original, offline OpenCLIP session."""
import hashlib
import io
import json
import math
import os
import platform
from pathlib import Path
import re
import threading

from leaflab.inference.contracts import ConfigurationError, OutputError, bounded_bytes, canonical
from . import retrieval_assets as assets

_ACTIVE=threading.Lock()
DIMENSIONS=512
MODEL='ViT-B-32'
REVISION='laion2b_s34b_b79k'


def retrieval_readiness(legacy_root):
    available=assets.presence(legacy_root)
    return dict(available=available,status='present' if available else 'unavailable',
        verification='presence_only',runtime_verified=False,model_id=MODEL,model_revision=REVISION,
        checkpoint_sha256=assets.CHECKPOINT_SHA256,checkpoint_bytes=assets.CHECKPOINT_BYTES,
        limitations=['File presence is not successful runtime acceptance.',
                     'Cosine similarity is a retrieval score, not correctness probability.'])


def _vector(value, dimensions=None, *, normalize=False):
    if (type(value) is not list or not 0<len(value)<=DIMENSIONS
            or dimensions is not None and len(value)!=dimensions
            or any(type(x) not in (int,float) or not math.isfinite(x) for x in value)):
        raise ValueError('Finite matching embedding dimensions required.')
    length=math.sqrt(math.fsum(float(x)*float(x) for x in value))
    if not math.isfinite(length) or length==0 or not normalize and abs(length-1)>1e-5:
        raise ValueError('Nonzero normalized embedding required.')
    return [float(x)/length if normalize else float(x) for x in value]


def _excluded(values):
    if type(values) not in (list,tuple,set,frozenset) or any(type(x) is not str for x in values):
        raise ValueError('Explicit string exclusions required.')
    return set(values)


def rank_matches(entries, query_vector, *, limit=20, exclude_ids=(), exclude_hashes=(), exclude_groups=()):
    """Validate before ranking; signed cosine with stable ID ties and no label input."""
    query=_vector(query_vector)
    if type(entries) is not list or type(limit) is not int or not 1<=limit<=100:
        raise ValueError('A list of entries and limit 1–100 required.')
    ids,hashes,groups=map(_excluded,(exclude_ids,exclude_hashes,exclude_groups))
    seen=set();matches=[]
    for entry in entries:
        if type(entry) is not dict or set(entry)!={'item_id','image_sha256','group_id','vector'}:
            raise ValueError('Closed retrieval entry required.')
        item,sha,group=entry['item_id'],entry['image_sha256'],entry['group_id']
        if (type(item) is not str or not item or len(item)>512 or item in seen
                or type(sha) is not str or re.fullmatch('[0-9a-f]{64}',sha) is None
                or group is not None and (type(group) is not str or not group or len(group)>512)):
            raise ValueError('Unique item and content/group identity required.')
        seen.add(item)
        vector=_vector(entry['vector'],len(query))
        if item in ids or sha in hashes or group in groups:continue
        similarity=math.fsum(x*y for x,y in zip(query,vector))
        # Tiny roundoff may exceed the mathematical cosine bounds.
        matches.append(dict(item_id=item,image_sha256=sha,group_id=group,
                            similarity=max(-1.,min(1.,similarity))))
    matches.sort(key=lambda r:(-r['similarity'],r['item_id']))
    return [dict(row,rank=i+1) for i,row in enumerate(matches[:limit])]


def _runtime_modules():
    import torch
    import open_clip
    return torch,open_clip


def _decode(data):
    if not bounded_bytes(data):raise ValueError('Image bytes must fit 8 MiB.')
    from PIL import Image, ImageOps
    try:
        with Image.open(io.BytesIO(data)) as image:
            if (image.format not in ('JPEG','PNG','WEBP') or image.width*image.height>20_000_000
                    or getattr(image,'n_frames',1)!=1):raise ValueError('Invalid image.')
            image.load()
            return ImageOps.exif_transpose(image).convert('RGB')
    except Exception:
        raise ValueError('Single JPEG/PNG/WebP image up to 20 megapixels required.') from None


def _preprocess_identity(model):
    cfg=getattr(getattr(model,'visual',None),'preprocess_cfg',None)
    if type(cfg) is not dict:raise ConfigurationError('Actual native preprocessing identity absent.')
    cfg=json.loads(canonical({k:list(v) if type(v) is tuple else v for k,v in cfg.items()}))
    if (cfg.get('size') not in (224,[224,224]) or cfg.get('mode')!='RGB'
            or cfg.get('mean')!=[.48145466,.4578275,.40821073]
            or cfg.get('std')!=[.26862954,.26130258,.27577711]
            or cfg.get('interpolation')!='bicubic' or cfg.get('resize_mode')!='shortest'):
        raise ConfigurationError('Original CLIP evaluation preprocessing differs.')
    return dict(native=cfg,orientation='EXIF-transpose-once-before-RGB',transform='native-eval')


class RetrievalSession:
    """Single owning-thread CPU session; verified load once, released at exit."""
    def __init__(self,legacy_root):
        self.root=legacy_root
        self._entered=False;self._used=False;self._owner=None
        self._torch=None;self._model=None;self._previous_threads=None
        self._tokenizer=None;self._preprocess=None;self._identity=None

    def __enter__(self):
        if self._used or not _ACTIVE.acquire(blocking=False):
            raise ConfigurationError('One fresh serial retrieval session required.')
        self._used=self._entered=True
        self._owner=(os.getpid(),threading.get_ident())
        try:
            admitted=assets.admit_assets(self.root)
            # Verify before imports/construction; deserialize on the same descriptor.
            with assets.verified_checkpoint(admitted['checkpoint'],admitted['checkpoint_sha256'],
                                            admitted['checkpoint_bytes']) as stream:
                self._torch,clip=_runtime_modules()
                self._previous_threads=self._torch.get_num_threads()
                self._torch.set_num_threads(2)
                model,_,preprocess=clip.create_model_and_transforms(MODEL,pretrained=None,
                    pretrained_image=False,device='cpu',precision='fp32')
                state=self._torch.load(stream,map_location='cpu',weights_only=True)
                if not isinstance(state,dict) or not state:raise ConfigurationError('Local state dictionary required.')
                if 'state_dict' in state:state=state['state_dict']
                if not isinstance(state,dict) or not state or any(type(k) is not str for k in state):
                    raise ConfigurationError('Local state dictionary required.')
                if all(k.startswith('module.') for k in state):state={k[7:]:v for k,v in state.items()}
                model.load_state_dict(state,strict=True)
                del state
                model.eval()
                tokenizer=clip.get_tokenizer(MODEL)
                if getattr(tokenizer,'context_length',None)!=77 or not callable(getattr(tokenizer,'encode',None)):
                    raise ConfigurationError('Original local 77-token tokenizer required.')
                if not callable(preprocess):raise ConfigurationError('Native evaluation transform required.')
                self._identity=canonical(dict(schema_version=1,model_id=MODEL,model_revision=REVISION,
                    checkpoint_sha256=admitted['checkpoint_sha256'],checkpoint_bytes=admitted['checkpoint_bytes'],
                    dimensions=DIMENSIONS,tokenizer=dict(name=MODEL,context_length=77,
                        config_sha256=admitted['config_sha256'],bpe_sha256=admitted['bpe_sha256']),
                    producer=dict(adapter_version='openclip-retrieval-v1',source_sha256={
                        name:hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
                        for name in ('retrieval.py','retrieval_assets.py')}),
                    preprocessing=_preprocess_identity(model),runtime=dict(python=platform.python_version(),
                        torch=str(self._torch.__version__),open_clip=str(clip.__version__),
                        device='cpu',precision='float32',batch_size=1,threads=2)))
                self._model,self._preprocess,self._tokenizer=model,preprocess,tokenizer
            return self
        except BaseException:
            self.close()
            raise

    def _check(self):
        if not self._entered or self._owner!=(os.getpid(),threading.get_ident()):
            raise ConfigurationError('Use an active retrieval session on its owning thread/process.')

    def close(self):
        if not self._entered:return
        self._check()
        try:
            self._model=self._preprocess=self._tokenizer=None
            if self._torch is not None and self._previous_threads is not None:
                self._torch.set_num_threads(self._previous_threads)
        finally:
            self._torch=None;self._identity=None;self._entered=False
            _ACTIVE.release()

    def __exit__(self,*args):self.close()

    def identity(self):
        self._check()
        return json.loads(self._identity)

    def _encode(self,kind,tensor):
        try:
            with self._torch.inference_mode():
                encode=self._model.encode_text if kind=='text' else self._model.encode_image
                rows=encode(tensor).float().detach().cpu().tolist()
            if type(rows) is not list or len(rows)!=1:raise ValueError('Single embedding required.')
            return _vector(rows[0],DIMENSIONS,normalize=True)
        except Exception:
            self.close()
            raise OutputError('Original OpenCLIP encoding failed.') from None

    def encode_text(self,text):
        self._check()
        if type(text) is not str or not text.strip() or len(text)>512:
            raise ValueError('Nonempty text up to 512 characters required.')
        payload=self._tokenizer.encode(text)
        if not payload or len(payload)>75:
            raise ValueError('Text must fit the actual 77-token context without truncation.')
        return self._encode('text',self._tokenizer([text]).to('cpu'))

    def encode_image(self,data):
        self._check()
        image=_decode(data)
        return self._encode('image',self._preprocess(image).unsqueeze(0).to('cpu',dtype=self._torch.float32))
