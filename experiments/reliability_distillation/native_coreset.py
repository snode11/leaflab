"""Fixed CPU projection/approximate greedy kernel; no model/runtime admission.

Algorithm attribution: pinned PatchCore sampler in the accepted implementation plan.
"""
from dataclasses import asdict,dataclass,fields
import hashlib
import importlib
from leaflab.reliability import native_contracts as n
from leaflab.reliability.contracts import ReliabilityError
from .native_assets import external,positive,RuntimeBinding,observed_version


@dataclass(frozen=True)
class KernelConfig:
    schema_version: int=1
    code_revision: str=n.PATCHCORE_REVISION
    backend_id: str=n.BACKEND_ID
    layers: tuple=('layer2','layer3')
    pretrain_dimension: int=1024
    target_dimension: int=1024
    patch_size: int=3
    patch_stride: int=1
    projected_dimension: int=128
    starting_points: int=10
    coreset_fraction: float=.1
    seed: int=17
    input_order: str='sample-id-row-major-v1'
    projection_rng: str='torch-cpu-fork-seed17-v1'
    anchor_rng: str='numpy-RandomState17-v1'
    distance_update: str='euclidean-first-argmax-min-v1'
    search: str='cpu-IndexFlatL2-k1'
    faiss_threads: int=1

    def __post_init__(self):
        if any(type(getattr(self,f.name)) is not type(f.default) or getattr(self,f.name)!=f.default for f in fields(self)):
            raise ReliabilityError('fixed kernel configuration required')

    def to_dict(self):return asdict(self)
    @property
    def digest(self):return n.canonical_digest(self.to_dict())


def make_cpu_mapper():
    def create():
        torch=importlib.import_module('torch')
        with torch.random.fork_rng(devices=[]):
            torch.random.default_generator.manual_seed(17)
            mapper=torch.nn.Linear(1024,128,bias=False,device='cpu',dtype=torch.float32)
        return mapper
    return external('native projection unavailable',create)


def greedy_indices(projected,starts,*,count):
    import numpy as np
    torch=external('native coreset unavailable',lambda:importlib.import_module('torch'))
    valid=external('native coreset unavailable',lambda:
        torch.is_tensor(projected) and len(projected.shape)==2 and projected.shape[1]==128
        and projected.dtype==torch.float32 and projected.device.type=='cpu'
        and bool(torch.isfinite(projected).all().item()))
    if (not valid or type(starts) is not np.ndarray or starts.dtype!=np.int64 or starts.ndim!=1
            or not 0<len(starts)<=min(10,len(projected)) or len(set(map(int,starts)))!=len(starts)
            or (starts<0).any() or (starts>=len(projected)).any()
            or type(count) is not int or not 0<count<=len(projected)):
        raise ReliabilityError('fixed projected coordinates/anchors/count required')
    def select():
        z=projected
        def distances(v):
            return (z.square().sum(1,keepdim=True)+v.square().sum(1)[None,:]-2*z@v.T).clamp_min(0).sqrt()
        with torch.no_grad():
            closest=distances(z[starts]).mean(1)
            chosen=[]
            for _ in range(count):
                i=int(closest.argmax().item());chosen.append(i)
                closest=torch.minimum(closest,distances(z[i:i+1]).squeeze(1))
            return np.asarray(chosen,dtype=np.int64)
    return external('native coreset unavailable',select)


@dataclass(frozen=True)
class CoresetSelection:
    indices: object
    start_indices: tuple[int,...]
    projection_sha256: str
    runtime_binding: RuntimeBinding
    torch_version: str
    numpy_version: str
    projection_schedule: str='canonical-784-row-blocks-v1'

    def __post_init__(self):
        import numpy as np
        n._hex(self.projection_sha256)
        if type(self.runtime_binding) is not RuntimeBinding:raise ReliabilityError('projection runtime binding required')
        self.runtime_binding.require(torch_version=self.torch_version,numpy_version=self.numpy_version)
        if (type(self.indices) is not np.ndarray or self.indices.dtype!=np.int64 or self.indices.ndim!=1
                or not len(self.indices) or (self.indices<0).any()
                or type(self.start_indices) is not tuple or not self.start_indices
                or any(type(i) is not int or i<0 for i in self.start_indices)
                or self.projection_schedule!='canonical-784-row-blocks-v1'):
            raise ReliabilityError('invalid ordered coreset selection')
        copied=self.indices.copy();copied.setflags(write=False);object.__setattr__(self,'indices',copied)


def select_coreset(features,*,seed=17,runtime_binding=None):
    import numpy as np
    if (type(seed) is not int or seed!=17 or not isinstance(features,np.ndarray)
            or features.ndim!=2 or features.shape[1]!=1024 or features.dtype!=np.float32
            or len(features)<10 or not np.isfinite(features).all()):
        raise ReliabilityError('finite float32 full bank required')
    if type(runtime_binding) is not RuntimeBinding:raise ReliabilityError('reviewed projection runtime required')
    torch=external('native coreset unavailable',lambda:importlib.import_module('torch'))
    torch_version=observed_version(torch);numpy_version=observed_version(np)
    runtime_binding.require(torch_version=torch_version,numpy_version=numpy_version)
    mapper=make_cpu_mapper()  # ONCE per entire bank; never reset per image.
    def project():
        reduced=np.empty((len(features),128),np.float32)
        with torch.no_grad():
            for offset in range(0,len(features),784):
                block=np.ascontiguousarray(features[offset:offset+784]).copy()
                value=mapper(torch.from_numpy(block)).detach().cpu().numpy()
                if value.shape!=(len(block),128) or value.dtype!=np.float32 or not np.isfinite(value).all():
                    raise ReliabilityError('invalid projection output')
                reduced[offset:offset+len(block)]=value
        weights=mapper.weight.detach().cpu().numpy()
        digest=hashlib.sha256(np.asarray(weights,dtype='<f4').tobytes(order='C')).hexdigest()
        return torch.from_numpy(reduced),digest
    projected,digest=external('native projection unavailable',project)
    starts=np.random.RandomState(17).choice(len(features),min(10,len(features)),replace=False).astype(np.int64)
    selected=greedy_indices(projected,starts,count=int(len(features)*.1))
    return CoresetSelection(selected,tuple(map(int,starts)),digest,runtime_binding,torch_version,numpy_version)


def select_coreset_indices(features,*,seed=17,runtime_binding=None):
    return select_coreset(features,seed=seed,runtime_binding=runtime_binding).indices


def estimate_bank(image_count,*,checkpoint_bytes,tensor_bytes,margin_bytes):
    """Conservative structural allowance, NOT a measured peak or feasibility grant."""
    for value in (image_count,checkpoint_bytes,tensor_bytes,margin_bytes):positive(value)
    total=784*image_count;selected=int(total*.1)
    scratch=4*total*1024;projection=4*total*128;vectors=4*selected*1024;selection=8*selected
    prepared=3*image_count*224*224*3  # Retained crop plus conversion/copy allowance.
    anchors=4*total*min(10,total)
    # All mapped scratch pages, projection/temporary copies, selected/read/FAISS
    # copies, checkpoint/model, one-image patch intermediates and reviewed margin.
    resident=(scratch+5*projection+anchors+8*total+5*vectors+selection+prepared+
              checkpoint_bytes+3*tensor_bytes+128*1024*1024+margin_bytes)
    disk=scratch+2*vectors+2*selection+1048576+margin_bytes
    return dict(total_patches=total,selected_count=selected,scratch_bytes=scratch,
                projection_bytes=projection,selected_bytes=vectors,selection_bytes=selection,
                faiss_copy_bytes=vectors,prepared_residency_bytes=prepared,
                resident_bound_bytes=resident,disk_bound_bytes=disk,
                recurrence_coordinate_terms=total*selected*128)
