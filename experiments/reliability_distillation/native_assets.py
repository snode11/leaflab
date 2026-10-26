"""Reviewed local assets only; no acquisition, fallback or admission service."""
from contextlib import contextmanager
from collections import OrderedDict
from dataclasses import asdict,dataclass,replace
import hashlib
import importlib
import os
from pathlib import Path
import re
import stat
import warnings
from leaflab.reliability import native_contracts as n
from leaflab.reliability.contracts import ReliabilityError,identifier

OPERATIONS=frozenset(('load_checkpoint','prepare_image','build_bank','load_bank','capture','score_reference'))

# This one historical publisher object has 55 half-precision conv/FC tensors.
# Its full observed byte identity is required, not a filename/prefix or variant alone.
LEGACY_CHECKPOINT_SHA256='95faca4d11227dddf8633dbb5ff6c8a9003c1aa5b8945c73834b8007b10950b8'
LEGACY_CHECKPOINT_SIZE_BYTES=138223492
LEGACY_CHECKPOINT_SOURCE_REVISION='fa347eb9f38c1759b73677a11b17335191e3f602'
LEGACY_CHECKPOINT_URL='https://download.pytorch.org/models/wide_resnet50_2-95faca4d.pth'
LEGACY_HALF_KEYS=frozenset({'conv1.weight','fc.weight','fc.bias'} |
    {f'layer{stage}.{block}.conv{conv}.weight' for stage,count in ((1,3),(2,4),(3,6),(4,3))
        for block in range(count) for conv in (1,2,3)} |
    {f'layer{stage}.0.downsample.0.weight' for stage in range(1,5)})


def external(message,operation):
    """Include external property lookups and calls inside this boundary."""
    try:return operation()
    except Exception:pass
    # Raise outside the handler: private exceptions are not retained as context.
    raise ReliabilityError(message) from None


def positive(value):
    if type(value) is not int or value<=0:raise ReliabilityError('positive byte/resource bound required')


def version_string(value):
    """Normalize string subclasses only; never stringify arbitrary objects."""
    if not isinstance(value,str):raise ReliabilityError('bounded runtime version required')
    value=str.__str__(value)
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9.+_-]{0,127}',value):
        raise ReliabilityError('bounded runtime version required')
    return value


def observed_version(module):
    return external('runtime version unavailable',lambda:version_string(module.__version__))


@dataclass(frozen=True)
class RuntimeBinding:
    """Explicit caller-reviewed environment contents, not permission or an ABI probe."""
    environment_record_id: str
    execution_phase: str
    torch_version: str
    torchvision_version: str
    numpy_version: str
    faiss_version: str

    def __post_init__(self):
        identifier(self.environment_record_id)
        if type(self.execution_phase) is not str or self.execution_phase not in ('generated_injected','native_cpu'):
            raise ReliabilityError('explicit execution phase required')
        for name in ('torch_version','torchvision_version','numpy_version','faiss_version'):
            if type(getattr(self,name)) is not str:raise ReliabilityError('plain reviewed runtime version required')
            version_string(getattr(self,name))

    def require(self,**observed):
        replace(self)
        if any(key not in ('torch_version','torchvision_version','numpy_version','faiss_version')
               or version_string(value)!=getattr(self,key) for key,value in observed.items()):
            raise ReliabilityError('reviewed runtime version mismatch')

    def to_dict(self):return asdict(self)


@dataclass(frozen=True)
class AssetReceipt:
    schema_version: int
    kind: str
    record_id: str
    publisher_locator: str
    variant: str
    source_revision: str
    sha256: str
    size_bytes: int
    acquisition_record_id: str
    rights_record_id: str
    serialization: str

    def __post_init__(self):
        if type(self.schema_version) is not int or self.schema_version!=1:
            raise ReliabilityError('unsupported asset receipt')
        for value in (self.record_id,self.variant,self.acquisition_record_id,self.rights_record_id):identifier(value)
        n._hex(self.sha256);n._hex(self.source_revision,40);positive(self.size_bytes)
        if type(self.publisher_locator) is not str or not self.publisher_locator.startswith('https://'):
            raise ReliabilityError('publisher locator required')
        if ((self.kind,self.serialization) not in (('checkpoint','pytorch-restricted-state-v1'),('image','raster-v1'))
                or self.kind=='checkpoint' and self.variant!='legacy95faca4d'):
            raise ReliabilityError('unsupported asset serialization/variant')

    def to_dict(self):return asdict(self)


@dataclass(frozen=True)
class BackendAuthority:
    schema_version: int
    authority_record_id: str
    checkpoint_receipt_id: str
    checkpoint_receipt_sha256: str
    source_admission_id: str
    manifest_id: str
    environment_record_id: str
    allowed_operations: tuple[str,...]
    allowed_sample_ids: tuple[str,...]
    checkpoint_max_bytes: int
    image_max_bytes: int
    source_pixel_limit: int
    resized_pixel_limit: int
    tensor_storage_limit_bytes: int
    bank_work_limit_bytes: int
    bank_disk_limit_bytes: int
    workspace_margin_bytes: int
    runtime_binding: RuntimeBinding

    def __post_init__(self):
        if type(self.schema_version) is not int or self.schema_version!=1:
            raise ReliabilityError('unsupported backend authority')
        for value in (self.authority_record_id,self.checkpoint_receipt_id,self.source_admission_id,
                      self.environment_record_id):identifier(value)
        n._hex(self.manifest_id);n._hex(self.checkpoint_receipt_sha256)
        if (type(self.runtime_binding) is not RuntimeBinding
                or replace(self.runtime_binding).environment_record_id!=self.environment_record_id):
            raise ReliabilityError('reviewed runtime/environment binding required')
        n._ordered(self.allowed_sample_ids)
        if (type(self.allowed_operations) is not tuple or not self.allowed_operations
                or any(type(v) is not str or v not in OPERATIONS for v in self.allowed_operations)
                or self.allowed_operations!=tuple(sorted(set(self.allowed_operations)))):
            raise ReliabilityError('closed allowed operations required')
        for name in ('checkpoint_max_bytes','image_max_bytes','source_pixel_limit','resized_pixel_limit',
                     'tensor_storage_limit_bytes','bank_work_limit_bytes','bank_disk_limit_bytes',
                     'workspace_margin_bytes'):positive(getattr(self,name))

    def require(self,operation,*,spec=None,manifest=None,sample_id=None):
        # An object supplied by a trusted reviewed caller, not self-issued approval.
        replace(self)
        if operation not in self.allowed_operations:raise ReliabilityError('backend operation not authorized')
        if spec is not None and (type(spec) is not n.ProfileSpec or spec.manifest_id!=self.manifest_id
                                or spec.checkpoint_record_id!=self.checkpoint_receipt_id):
            raise ReliabilityError('authority/profile mismatch')
        if manifest is not None:
            if type(manifest) is not n.RoleManifest:raise ReliabilityError('typed source manifest required')
            n.validate_role_manifest(n.to_document(manifest))
            if (manifest.manifest_id!=self.manifest_id or manifest.admission_record_id!=self.source_admission_id):
                raise ReliabilityError('authority/source admission mismatch')
            if spec is not None:n.validate_profile_spec(n.to_document(spec),manifest)
        if sample_id is not None and sample_id not in self.allowed_sample_ids:
            raise ReliabilityError('sample outside authorized scope')

    def to_dict(self):return asdict(self)


def require_authority(authority,operation,**bindings):
    if type(authority) is not BackendAuthority:raise ReliabilityError('reviewed backend authority required')
    authority.require(operation,**bindings)


def path_identity(path):
    if not isinstance(path,Path) or not path.is_absolute() or '..' in path.parts:
        raise ReliabilityError('absolute nonsymlink local path required')
    for part in (*reversed(path.parents),path):
        if stat.S_ISLNK(part.lstat().st_mode):raise ReliabilityError('local symlink refused')
    value=path.lstat()
    if not stat.S_ISREG(value.st_mode):raise ReliabilityError('regular local file required')
    return value


def identity(value):
    return (value.st_dev,value.st_ino,value.st_size,value.st_mtime_ns,value.st_ctime_ns)


@contextmanager
def verified_file(path,sha256,size_bytes,max_bytes):
    """Hash and consume the SAME FD; final checks run before caller returns."""
    n._hex(sha256);positive(size_bytes);positive(max_bytes)
    if size_bytes>max_bytes:raise ReliabilityError('local file exceeds reviewed bound')
    fd=None;stream=None
    try:
        before=path_identity(path)
        if before.st_size!=size_bytes:raise ReliabilityError('local file size mismatch')
        fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC)
        opened=os.fstat(fd)
        if identity(before)!=identity(opened) or not stat.S_ISREG(opened.st_mode):
            raise ReliabilityError('local descriptor identity mismatch')
        stream=os.fdopen(fd,'rb',closefd=True);fd=None
        digest=hashlib.sha256();remaining=size_bytes
        while remaining:
            chunk=stream.read(min(65536,remaining))
            if not chunk:raise ReliabilityError('local file truncated')
            digest.update(chunk);remaining-=len(chunk)
        if stream.read(1) or digest.hexdigest()!=sha256:
            raise ReliabilityError('local file digest mismatch')
        stream.seek(0)
        if identity(os.fstat(stream.fileno()))!=identity(opened):raise ReliabilityError('local file changed')
        yield stream
        if (identity(path_identity(path))!=identity(opened)
                or identity(os.fstat(stream.fileno()))!=identity(opened)):
            raise ReliabilityError('local file changed during consumption')
    except OSError:raise ReliabilityError('local file unavailable') from None
    finally:
        if stream is not None:stream.close()
        if fd is not None:os.close(fd)


@contextmanager
def verified_asset(path,receipt,*,authority):
    if type(receipt) is not AssetReceipt:raise ReliabilityError('actual asset receipt required')
    replace(receipt)
    op='load_checkpoint' if receipt.kind=='checkpoint' else 'prepare_image'
    require_authority(authority,op)
    if receipt.kind=='checkpoint':
        if (receipt.record_id!=authority.checkpoint_receipt_id or
                n.canonical_digest(receipt.to_dict())!=authority.checkpoint_receipt_sha256):
            raise ReliabilityError('actual checkpoint receipt identity mismatch')
        cap=authority.checkpoint_max_bytes
    else:cap=authority.image_max_bytes
    with verified_file(path,receipt.sha256,receipt.size_bytes,cap) as stream:yield stream


@dataclass(frozen=True)
class LoadedBackbone:
    model: object
    checkpoint_receipt_id: str
    checkpoint_sha256: str
    authority_record_id: str
    environment_record_id: str
    runtime_binding: RuntimeBinding
    torch_version: str
    torchvision_version: str

    def __post_init__(self):
        for v in (self.checkpoint_receipt_id,self.authority_record_id,self.environment_record_id):identifier(v)
        n._hex(self.checkpoint_sha256)
        if (type(self.runtime_binding) is not RuntimeBinding
                or self.runtime_binding.environment_record_id!=self.environment_record_id):
            raise ReliabilityError('backbone runtime binding required')
        self.runtime_binding.require(torch_version=self.torch_version,torchvision_version=self.torchvision_version)


def _legacy_half_receipt(receipt):
    if type(receipt) is not AssetReceipt: return False
    receipt=replace(receipt)
    return (receipt.kind,receipt.variant,receipt.sha256,receipt.size_bytes,
            receipt.source_revision,receipt.publisher_locator,receipt.serialization)==(
        'checkpoint','legacy95faca4d',LEGACY_CHECKPOINT_SHA256,LEGACY_CHECKPOINT_SIZE_BYTES,
        LEGACY_CHECKPOINT_SOURCE_REVISION,LEGACY_CHECKPOINT_URL,'pytorch-restricted-state-v1')


def require_exact_tensor_state(state,expected,limit,torch,*,receipt=None):
    """Exact state, except lossless half->float for the pinned legacy conv/FC keys.

    Do not convert/create another state dict. Strict load copies finite half values
    exactly into the existing CPU FP32 model; BN/integer buffers stay dtype-exact.
    Both source and target state storage must fit the reviewed per-state allowance.
    """
    positive(limit)
    if (type(state) not in (dict,OrderedDict) or type(expected) not in (dict,OrderedDict) or not expected
            or set(state)!=set(expected) or any(type(k) is not str for k in state)):
        raise ReliabilityError('local state keys mismatch')
    total=0;target_total=0;legacy_half=_legacy_half_receipt(receipt)
    for key,value in state.items():
        target=expected[key]
        valid=external('local checkpoint unavailable',lambda:(torch.is_tensor(value)
            and torch.is_tensor(target) and value.device.type=='cpu' and target.device.type=='cpu'
            and value.layout==torch.strided and target.layout==torch.strided
            and value.shape==target.shape and (value.dtype==target.dtype or
                (legacy_half and key in LEGACY_HALF_KEYS and value.dtype==torch.float16
                 and target.dtype==torch.float32))))
        if not valid:raise ReliabilityError('local state shape/dtype mismatch')
        size=external('local checkpoint unavailable',lambda:value.untyped_storage().nbytes())
        if type(size) is not int or size<0:raise ReliabilityError('invalid local tensor storage')
        total+=size
        target_size=external('local checkpoint unavailable',lambda:target.untyped_storage().nbytes())
        if type(target_size) is not int or target_size<0:raise ReliabilityError('invalid target tensor storage')
        target_total+=target_size
        if max(total,target_total)>limit:raise ReliabilityError('local tensor storage exceeds reviewed bound')
        finite=external('local checkpoint unavailable',lambda:
            not (value.is_floating_point() or value.is_complex()) or bool(torch.isfinite(value).all().item()))
        if not finite:raise ReliabilityError('nonfinite local state')


def load_local_backbone(path,receipt,*,spec,authority):
    require_authority(authority,'load_checkpoint',spec=spec)
    if (type(receipt) is not AssetReceipt or receipt.kind!='checkpoint'
            or receipt.record_id!=spec.checkpoint_record_id or receipt.sha256!=spec.checkpoint_sha256):
        raise ReliabilityError('actual checkpoint/profile binding required')
    with verified_asset(path,receipt,authority=authority) as stream:
        torch=external('local checkpoint unavailable',lambda:importlib.import_module('torch'))
        vision=external('local checkpoint unavailable',lambda:importlib.import_module('torchvision'))
        torch_version=observed_version(torch);vision_version=observed_version(vision)
        authority.runtime_binding.require(torch_version=torch_version,torchvision_version=vision_version)
        state=external('local checkpoint unavailable',lambda:torch.load(stream,map_location='cpu',weights_only=True))
        def construct():
            with torch.device('cpu'):
                return vision.models.wide_resnet50_2(weights=None)
        model=external('local checkpoint unavailable',construct)
        expected=external('local checkpoint unavailable',lambda:model.state_dict())
        require_exact_tensor_state(state,expected,authority.tensor_storage_limit_bytes,torch,receipt=receipt)
        external('local checkpoint unavailable',lambda:model.load_state_dict(state,strict=True))
        external('local checkpoint unavailable',lambda:model.requires_grad_(False))
        external('local checkpoint unavailable',lambda:model.eval())
        result=LoadedBackbone(model,receipt.record_id,receipt.sha256,authority.authority_record_id,
                              authority.environment_record_id,authority.runtime_binding,torch_version,vision_version)
    return result


@dataclass(frozen=True)
class PreparedRGB:
    frame: n.PreparedFrame
    rgb: object
    frame_id: str
    asset_receipt_id: str
    authority_record_id: str

    def __post_init__(self):
        import numpy as np
        f=n.decode_frame(n.to_document(self.frame));identifier(self.asset_receipt_id);identifier(self.authority_record_id)
        if self.frame_id!=n.canonical_digest(n.to_document(f)):raise ReliabilityError('prepared RGB frame mismatch')
        rgb=np.array(self.rgb,copy=True)
        if rgb.dtype!=np.uint8 or rgb.shape!=(224,224,3):raise ReliabilityError('unnormalized RGB crop required')
        rgb.setflags(write=False);object.__setattr__(self,'rgb',rgb)


def prepare_native_rgb(path,receipt,*,row,spec,authority):
    require_authority(authority,'prepare_image',spec=spec,sample_id=getattr(row,'sample_id',None))
    if (type(row) is not n.RoleRow or type(receipt) is not AssetReceipt or receipt.kind!='image'
            or row.content_sha256!=receipt.sha256 or row.category!=spec.category):
        raise ReliabilityError('actual image/row binding mismatch')
    from PIL import Image,__version__
    import numpy as np
    from .specialist import prepared_frame_metadata
    try:
        with verified_asset(path,receipt,authority=authority) as stream,warnings.catch_warnings():
            warnings.simplefilter('error',Image.DecompressionBombWarning)
            with Image.open(stream) as image:
                if (getattr(image,'n_frames',1)!=1 or min(image.size)<1
                        or image.width*image.height>authority.source_pixel_limit or image.getexif().get(274,1)!=1):
                    raise ReliabilityError('unsupported admitted image')
                frame=prepared_frame_metadata(row,image.width,image.height,decoder_version='Pillow-'+__version__)
                if frame.resized_width*frame.resized_height>authority.resized_pixel_limit:
                    raise ReliabilityError('admitted resize exceeds reviewed bound')
                crop=image.convert('RGB').resize((frame.resized_width,frame.resized_height),Image.Resampling.BILINEAR)
                rgb=np.array(crop.crop((frame.crop_left,frame.crop_top,frame.crop_left+224,frame.crop_top+224)))
                result=PreparedRGB(frame,rgb,n.canonical_digest(n.to_document(frame)),receipt.record_id,
                                   authority.authority_record_id)
        return result
    except ReliabilityError:raise
    except Exception:raise ReliabilityError('admitted image unavailable') from None
