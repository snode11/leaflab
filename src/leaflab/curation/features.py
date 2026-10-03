"""Read-only CPU features from unchanged admitted encoders; lazy native imports."""
from copy import deepcopy
import hashlib
import importlib
import json
import math
import os
from pathlib import Path
import platform
import threading

from .contracts import CurationError, members as checked_members, number, require

PINS = dict(vlm='1bd3c7172de5b207ceac554f5ab5266166f3b9baccc9af5989bc801016d080ad',
            specialist='316147c9fcc06f9eaaec3e3bb840b10f0faae86311652267b32938ef84782da6',
            initialization='b938bf1bc15cd2ec0feacfe3a1bb553fe8ea9ca46a7e1d8d00217f29aef60cd9')
_ACTIVE = threading.Lock()


class FeatureCancelled(CurationError):
    """Explicit cancellation, not an encoder failure or an empty success."""


def _root_role(root, role):
    require(type(role) is str and role in PINS, 'Explicit vlm/specialist/initialization role required.')
    require(isinstance(root, Path) and root.is_absolute() and '..' not in root.parts
            and root.resolve() == root and root.is_dir(), 'Trusted absolute real original root required.')


def _digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()


def _preprocessing(role):
    if role == 'vlm':
        return dict(schema_version=1,recipe='openclip224_native_v1',
                    orientation='EXIF-transpose-once-before-RGB',image_size=224,mode='RGB',
                    mean=[.48145466,.4578275,.40821073],std=[.26862954,.26130258,.27577711],
                    interpolation='bicubic',resize_mode='shortest',fill_color=0,transform='native-eval')
    return dict(schema_version=1,recipe='leaf_dino280_v1',
                orientation='EXIF-transpose-once-before-RGB',resize='PIL-bicubic-direct',image_size=280,
                mean=[.485,.456,.406],std=[.229,.224,.225],dtype='float32',patch_size=14,
                patch_count=400,token_dim=384,normalization_floor=1e-6,
                variance='population-centered-divisor400')


def feature_identity(root, role):
    """Expected pinned recipe only: no asset reads, hashing, native load or availability claim."""
    _root_role(root,role)
    return dict(encoder_id='ViT-B-32/laion2b_s34b_b79k' if role=='vlm' else 'dinov2_vits14',
                checkpoint_sha256=PINS[role],preprocessing_id=_digest(_preprocessing(role)),
                dimensions=512 if role=='vlm' else 384)


def _cancel(predicate):
    if predicate is None: return
    require(callable(predicate), 'Cancellation must be a callable.')
    result = predicate()
    require(type(result) is bool, 'Cancellation predicate must return bool.')
    if result: raise FeatureCancelled('Feature extraction cancelled.')


def _normalize(rows, dimensions):
    require(type(rows) is list and len(rows)==1 and type(rows[0]) is list
            and len(rows[0])==dimensions, 'Single matching CLS/embedding row required.')
    values=[number(x) for x in rows[0]]
    length=math.sqrt(math.fsum(x*x for x in values))
    require(math.isfinite(length) and length>0, 'Finite nonzero feature norm required.')
    return [x/length for x in values]


def _load_native(root, role):
    """Reuse accepted loaders; no fallback, hub call, copy or producer change."""
    if role=='vlm':
        from leaflab.assistant.retrieval import RetrievalSession, _decode
        session=RetrievalSession(root)
        session.__enter__()
        try:
            native=session.identity(); cfg=native['preprocessing']['native']
            expected=_preprocessing(role)
            require(cfg.get('size') in (224,[224,224]) and
                    all(cfg.get(k)==expected[k] for k in ('mode','mean','std','interpolation','resize_mode'))
                    and cfg.get('fill_color',0)==0, 'Original OpenCLIP preprocessing differs.')
            return dict(model=session._model,torch=session._torch,decoder=_decode,
                        preprocess=lambda image:session._preprocess(image).unsqueeze(0).to('cpu',dtype=session._torch.float32),
                        native_identity=native,preprocessing=expected,producer=native['producer'],
                        check=session._check,close=session.close,text=session.encode_text,
                        accepted_encode_image=session.encode_image,classifier=None)
        except BaseException:
            session.close(); raise
    from leaflab.models.legacy import LegacyScope, backend_identity
    scope=LegacyScope(root); scope.__enter__()
    torch=None; previous=None
    try:
        torch=importlib.import_module('torch')
        previous=torch.get_num_threads(); torch.set_num_threads(2)
        runtime=importlib.import_module('experiments.leaf_refinement.runtime')
        require(runtime.PREPROCESS_IDENTITY==_preprocessing(role), 'Original DINO preprocessing differs.')
        if role=='specialist':
            backend=scope.backends().create_backend('dino',root)
            native=json.loads(backend_identity('dino',backend))
            model=backend.core._model.encoder
            classifier=backend.predict_bytes
            def check():
                scope.check()
                require(json.loads(backend_identity('dino',backend))==native, 'Loaded specialist identity changed.')
        else:
            assets=importlib.import_module('experiments.leaf_refinement.assets')
            model,native=assets.load_encoder(root/'outputs/leaf_refinement/assets/dinov2_vits14/admission.json')
            require(native.get('architecture')=='dinov2_vits14' and
                    native.get('weights_sha256')==PINS[role], 'Original initialization identity differs.')
            check=scope.check
            classifier=None
        producer=scope.producer()
        def close():
            try: torch.set_num_threads(previous)
            finally: scope.__exit__()
        return dict(model=model,torch=torch,decoder=runtime.decode_image,preprocess=runtime.preprocess,
                    native_identity=deepcopy(native),preprocessing=deepcopy(runtime.PREPROCESS_IDENTITY),
                    producer=producer,check=check,close=close,text=None,
                    classifier=classifier,accepted_encode_image=None)
    except BaseException:
        try:
            if torch is not None and previous is not None: torch.set_num_threads(previous)
        finally: scope.__exit__()
        raise


class FeatureSession:
    """One fresh PID/thread-owned encoder; settings/model references released on exit."""
    def __init__(self,root,role,*,cancellation=None):
        _root_role(root,role)
        require(cancellation is None or callable(cancellation), 'Cancellation must be callable.')
        self.root,self.role,self.cancellation=root,role,cancellation
        self._used=False; self._entered=False; self._owner=None; self._native=None
        self._identity=None; self._provenance=None

    def __enter__(self):
        _cancel(self.cancellation)
        require(not self._used and _ACTIVE.acquire(blocking=False), 'One fresh serial feature session required.')
        self._used=self._entered=True; self._owner=(os.getpid(),threading.get_ident())
        try:
            self._native=_load_native(self.root,self.role)
            self._identity=feature_identity(self.root,self.role)
            self._validate_native()
            native=self._native
            self._provenance=dict(schema_version=1,role=self.role,encoder_identity=deepcopy(self._identity),
                preprocessing=deepcopy(native['preprocessing']),views=dict(
                    original='original decoded/oriented RGB before native deterministic preprocessing',
                    reflected='horizontal reflection after decode/orientation before native deterministic preprocessing'),
                native_identity=deepcopy(native['native_identity']),producer=dict(
                    adapter_version='collection-features-v1',adapter_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                    native=deepcopy(native['producer'])),runtime=dict(python=platform.python_version(),
                    torch=str(native['torch'].__version__),device='cpu',dtype='float32',threads=2,batch_size=1))
            _cancel(self.cancellation)
            return self
        except BaseException as exc:
            self.close()
            if isinstance(exc,(FeatureCancelled,CurationError)): raise
            raise CurationError('Admitted feature encoder could not be loaded.') from None

    def _validate_native(self):
        n=self._native; model=n['model']; torch=n['torch']; native=n['native_identity']
        pin=native.get('checkpoint_sha256',native.get('weights_sha256'))
        require(pin==PINS[self.role] and n['preprocessing']==_preprocessing(self.role),
                'Loaded feature identity/preprocessing differs.')
        dimension=(getattr(getattr(model,'visual',None),'output_dim',None) if self.role=='vlm'
                   else getattr(model,'embed_dim',None))
        require(type(dimension) is int and dimension==self._identity['dimensions']
                and getattr(model,'training',None) is False, 'Exact evaluation encoder dimension required.')
        parameters=list(model.parameters())
        require(bool(parameters) and all(p.device.type=='cpu' and p.dtype==torch.float32
                                        and torch.isfinite(p).all() for p in parameters),
                'Finite CPU FP32 encoder required.')
        n['check']()

    def _check(self):
        require(self._entered and self._owner==(os.getpid(),threading.get_ident()),
                'Use an active feature session on its owning PID/thread.')

    def identity(self):
        self._check(); return deepcopy(self._identity)

    def provenance(self):
        self._check(); return deepcopy(self._provenance)

    def close(self):
        if not self._entered: return
        self._check()
        try:
            if self._native is not None: self._native['close']()
        finally:
            self._native=None; self._identity=self._provenance=None; self._entered=False
            _ACTIVE.release()

    def __exit__(self,*args): self.close()

    def encode_image(self,data,*,reflected=False):
        self._check()
        require(type(reflected) is bool, 'Reflection flag must be bool.')
        require(type(data) is bytes and 0<len(data)<=8*2**20, 'Original image bytes up to 8 MiB required.')
        try:
            _cancel(self.cancellation); n=self._native; n['check']()
            image=n['decoder'](data)
            if reflected:
                from PIL import ImageOps
                image=ImageOps.mirror(image)
            tensor=n['preprocess'](image)
            _cancel(self.cancellation)
            with n['torch'].inference_mode():
                output=(n['model'].encode_image(tensor) if self.role=='vlm'
                        else n['model'].forward_features(tensor)['x_norm_clstoken'])
                require(output.device.type=='cpu' and output.dtype==n['torch'].float32,
                        'CPU FP32 native features required.')
                rows=output.detach().cpu().tolist()
            result=_normalize(rows,self._identity['dimensions'])
            n['check'](); _cancel(self.cancellation)
            return result
        except BaseException as exc:
            self.close()
            if isinstance(exc,(FeatureCancelled,CurationError)): raise
            raise CurationError('Admitted image feature encoding failed.') from None

    def encode_text(self,text):
        self._check()
        require(self.role=='vlm', 'Only the VLM role has a text encoder.')
        require(type(text) is str and bool(text.strip()) and len(text)<=512, 'Bounded nonempty query text required.')
        try:
            _cancel(self.cancellation); self._native['check']()
            values=self._native['text'](text)
            result=_normalize([values],self._identity['dimensions'])
            self._native['check'](); _cancel(self.cancellation)
            return result
        except BaseException as exc:
            self.close()
            if isinstance(exc,(FeatureCancelled,CurationError)): raise
            raise CurationError('Admitted text feature encoding failed.') from None


def encode_collection(image_reader,members,*,encoder_id,views=('original','reflected'),
                      output=None,cancellation=None,session):
    """Extract one role without partial publication; caller owns active context/DB/deadline."""
    rows=checked_members(members)
    require(list(rows)==sorted(rows), 'Sorted extraction membership required.')
    require(type(views) is tuple and views in (('original',),('original','reflected')),
            'Canonical original[/reflected] views required.')
    require(callable(image_reader) and (output is None or callable(output)), 'Reader/output callbacks required.')
    require(isinstance(session,FeatureSession) and session.role==encoder_id, 'Active matching role session required.')
    try:
        features=dict(identity=session.identity(),**{view:{} for view in views})
        forwards=0
        for item,row in rows.items():
            _cancel(cancellation)
            data=image_reader(item)
            require(type(data) is bytes and 0<len(data)<=8*2**20 and
                    hashlib.sha256(data).hexdigest()==row['image_sha256'], 'Original member content differs.')
            for view in views:
                _cancel(cancellation)
                features[view][item]=session.encode_image(data,reflected=view=='reflected'); forwards+=1
        _cancel(cancellation)
        result=dict(schema_version=1,encoder_id=encoder_id,identity=session.provenance(),
                    members=deepcopy(members),views=list(views),features=features,image_forwards=forwards)
        if output is not None: output(deepcopy(result))
        return result
    except BaseException as exc:
        session.close()
        if isinstance(exc,(FeatureCancelled,CurationError)): raise
        raise CurationError('Collection feature extraction failed; no complete record returned.') from None
