"""Explicit trusted numeric banks; exact CPU FAISS only, never a fallback."""
from dataclasses import dataclass,replace
import hashlib
import importlib
import os
from pathlib import Path
import stat
from leaflab.reliability import native_contracts as n
from leaflab.reliability.contracts import ReliabilityError
from .native_assets import (external,require_authority,verified_file,PreparedRGB,
                            LoadedBackbone,path_identity,RuntimeBinding,observed_version)
from .native_coreset import KernelConfig,estimate_bank,select_coreset
from .native_embedding import embed_rgb

RECEIPT_FIELDS=frozenset(('schema_version','receipt_id','manifest_id','profile_id','specialist_id','bank_id',
    'checkpoint_receipt_id','checkpoint_sha256','authority_record_id','environment_record_id','backend_id',
    'preprocessing_id','code_revision','bank_member_ids','bank_component_ids','patch_order','total_patches',
    'selected_count','dimension','dtype','seed','coreset_fraction','projected_dimension','start_indices',
    'projection_sha256','projection_schedule','kernel_config','kernel_config_sha256','vectors_bytes',
    'vectors_sha256','selection_bytes','selection_sha256','complete','faiss_version','numpy_version',
    'runtime_binding','loader_torch_version','loader_torchvision_version',
    'projection_torch_version','projection_numpy_version'))


@dataclass(frozen=True)
class BankArtifact:
    root: Path
    receipt_id: str
    receipt_sha256: str
    selected_count: int


@dataclass(frozen=True)
class LoadedBank:
    spec: n.ProfileSpec
    bank_receipt_id: str
    runtime_index: object
    vector_count: int
    environment_record_id: str
    runtime_binding: RuntimeBinding
    loader_torch_version: str
    loader_torchvision_version: str
    projection_torch_version: str
    projection_numpy_version: str

    def __post_init__(self):
        if type(self.spec) is not n.ProfileSpec or type(self.vector_count) is not int or self.vector_count<=0:
            raise ReliabilityError('typed loaded bank required')
        n._hex(self.bank_receipt_id)
        from leaflab.reliability.contracts import identifier
        identifier(self.environment_record_id)
        if (type(self.runtime_binding) is not RuntimeBinding
                or self.runtime_binding.environment_record_id!=self.environment_record_id):
            raise ReliabilityError('bank runtime binding required')
        self.runtime_binding.require(torch_version=self.loader_torch_version,
                                     torchvision_version=self.loader_torchvision_version)
        self.runtime_binding.require(torch_version=self.projection_torch_version,
                                     numpy_version=self.projection_numpy_version)


def _directory(root,*,new=False):
    if not isinstance(root,Path) or not root.is_absolute() or '..' in root.parts:
        raise ReliabilityError('absolute private bank directory required')
    try:
        for part in (*reversed(root.parents),root.parent):
            if stat.S_ISLNK(part.lstat().st_mode):raise ReliabilityError('bank ancestor symlink refused')
        if new:
            if root.exists() or root.is_symlink():raise ReliabilityError('new bank root required')
        else:
            value=root.lstat()
            if not stat.S_ISDIR(value.st_mode) or value.st_mode&0o077:
                raise ReliabilityError('private nonsymlink bank directory required')
    except OSError:raise ReliabilityError('bank directory unavailable') from None


def _faiss():
    return external('native FAISS unavailable',lambda:importlib.import_module('faiss'))


def _index(faiss,vectors):
    import numpy as np
    if (not isinstance(vectors,np.ndarray) or vectors.ndim!=2 or vectors.shape[1]!=1024
            or vectors.dtype!=np.float32 or not len(vectors) or not np.isfinite(vectors).all()):
        raise ReliabilityError('finite selected float32 vectors required')
    def create():
        faiss.omp_set_num_threads(1)
        index=faiss.IndexFlatL2(1024)
        index.add(np.ascontiguousarray(vectors,dtype=np.float32))
        if index.d!=1024 or index.ntotal!=len(vectors):raise ValueError('invalid runtime flat index')
        return index
    return external('native FAISS unavailable',create)


def _private_file(path):
    fd=os.open(path,os.O_RDWR|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW|os.O_CLOEXEC,0o600)
    return os.fdopen(fd,'w+b')


def _write(path,payload):
    with _private_file(path) as stream:
        stream.write(payload);stream.flush();os.fsync(stream.fileno())


def _sync_directory(root):
    fd=os.open(root,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW|os.O_CLOEXEC)
    try:os.fsync(fd)
    finally:os.close(fd)


def build_bank(new_root,*,manifest,spec,authority,backbone,prepared_images):
    require_authority(authority,'build_bank',spec=spec,manifest=manifest)
    if type(backbone) is not LoadedBackbone or type(prepared_images) is not tuple:
        raise ReliabilityError('backbone and immutable complete bank RGB required')
    estimate=estimate_bank(len(spec.bank_member_ids),checkpoint_bytes=authority.checkpoint_max_bytes,
                           tensor_bytes=authority.tensor_storage_limit_bytes,margin_bytes=authority.workspace_margin_bytes)
    if (estimate['resident_bound_bytes']>authority.bank_work_limit_bytes
            or estimate['disk_bound_bytes']>authority.bank_disk_limit_bytes):
        raise ReliabilityError('bank exceeds reviewed analytic resource envelope')
    replace(backbone)
    if (backbone.checkpoint_receipt_id!=spec.checkpoint_record_id
            or backbone.checkpoint_sha256!=spec.checkpoint_sha256
            or backbone.authority_record_id!=authority.authority_record_id
            or backbone.environment_record_id!=authority.environment_record_id
            or backbone.runtime_binding!=authority.runtime_binding):
        raise ReliabilityError('bank backbone authority mismatch')
    if any(type(p) is not PreparedRGB for p in prepared_images):raise ReliabilityError('admitted RGB bank required')
    images=tuple(sorted((replace(p) for p in prepared_images),key=lambda p:p.frame.sample_id))
    if tuple(p.frame.sample_id for p in images)!=spec.bank_member_ids:
        raise ReliabilityError('complete exact bank membership required')
    rows={r.sample_id:r for r in manifest.rows}
    for p in images:
        row=rows[p.frame.sample_id]
        require_authority(authority,'build_bank',sample_id=row.sample_id)
        if (row.role!='bank' or row.official_split!='train' or row.label!=0 or row.category!=spec.category
                or row.content_sha256!=p.frame.content_sha256 or p.authority_record_id!=authority.authority_record_id):
            raise ReliabilityError('admitted normal bank row/frame mismatch')
    _directory(new_root,new=True)
    faiss=_faiss()
    import numpy as np
    faiss_version=observed_version(faiss);numpy_version=observed_version(np)
    authority.runtime_binding.require(faiss_version=faiss_version,numpy_version=numpy_version)
    config=KernelConfig()
    try:
        new_root.mkdir(mode=0o700)
        # Only newly owned scratch uses memmap. Persisted files NEVER reopen by path.
        with _private_file(new_root/'scratch.f32') as scratch_file:
            scratch_file.truncate(estimate['scratch_bytes'])
            scratch=np.memmap(scratch_file,dtype='<f4',mode='r+',shape=(estimate['total_patches'],1024))
            try:
                for offset,pixels in enumerate(images):scratch[offset*784:(offset+1)*784]=embed_rgb(backbone,pixels)
                scratch.flush();os.fsync(scratch_file.fileno())
                selection=select_coreset(scratch,runtime_binding=authority.runtime_binding)
                indices=selection.indices
                if len(indices)!=estimate['selected_count'] or (indices>=len(scratch)).any():
                    raise ReliabilityError('invalid fixed coreset selection')
                vectors=np.asarray(scratch[indices],dtype=np.float32).copy()
                # Preserve repeats/order; selected[j] belongs to canonical divmod(index,784).
                for j,i in enumerate(indices):
                    if not np.array_equal(vectors[j],scratch[int(i)]):raise ReliabilityError('selected row mismatch')
            finally:
                scratch._mmap.close()
        _index(faiss,vectors)
        vector_bytes=np.asarray(vectors,dtype='<f4').tobytes(order='C')
        index_bytes=np.asarray(indices,dtype='<i8').tobytes(order='C')
        _write(new_root/'vectors.f32',vector_bytes);_write(new_root/'selection.i64',index_bytes)
        document=dict(schema_version=1,manifest_id=manifest.manifest_id,profile_id=spec.profile_id,
            specialist_id=spec.specialist_id,bank_id=spec.bank_id,checkpoint_receipt_id=spec.checkpoint_record_id,
            checkpoint_sha256=spec.checkpoint_sha256,authority_record_id=authority.authority_record_id,
            environment_record_id=authority.environment_record_id,backend_id=spec.backend_id,
            preprocessing_id=spec.preprocessing_id,code_revision=spec.code_revision,
            bank_member_ids=list(spec.bank_member_ids),bank_component_ids=list(spec.bank_component_ids),
            patch_order='sample-id-row-major-v1',total_patches=estimate['total_patches'],selected_count=len(indices),
            dimension=1024,dtype='float32-le',seed=17,coreset_fraction=.1,projected_dimension=128,
            start_indices=list(selection.start_indices),projection_sha256=selection.projection_sha256,
            projection_schedule=selection.projection_schedule,kernel_config=config.to_dict(),kernel_config_sha256=config.digest,
            vectors_bytes=len(vector_bytes),vectors_sha256=hashlib.sha256(vector_bytes).hexdigest(),
            selection_bytes=len(index_bytes),selection_sha256=hashlib.sha256(index_bytes).hexdigest(),complete=True,
            faiss_version=faiss_version,numpy_version=numpy_version,
            runtime_binding=authority.runtime_binding.to_dict(),loader_torch_version=backbone.torch_version,
            loader_torchvision_version=backbone.torchvision_version,projection_torch_version=selection.torch_version,
            projection_numpy_version=selection.numpy_version)
        document['receipt_id']=n.canonical_digest(document)
        import json
        encoded=(json.dumps(document,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
        if len(encoded)>1048576:raise ReliabilityError('bank receipt exceeds bound')
        _sync_directory(new_root)
        _write(new_root/'bank.json',encoded);_sync_directory(new_root)
        return BankArtifact(new_root,document['receipt_id'],hashlib.sha256(encoded).hexdigest(),len(indices))
    except ReliabilityError:raise
    except Exception:raise ReliabilityError('bank publication incomplete') from None


def _check_document(doc,manifest,spec,authority):
    config=KernelConfig()
    if type(doc) is not dict or set(doc)!=RECEIPT_FIELDS:raise ReliabilityError('closed bank receipt required')
    expected=dict(schema_version=1,manifest_id=manifest.manifest_id,profile_id=spec.profile_id,
        specialist_id=spec.specialist_id,bank_id=spec.bank_id,checkpoint_receipt_id=spec.checkpoint_record_id,
        checkpoint_sha256=spec.checkpoint_sha256,authority_record_id=authority.authority_record_id,
        environment_record_id=authority.environment_record_id,backend_id=spec.backend_id,
        preprocessing_id=spec.preprocessing_id,code_revision=spec.code_revision,
        bank_member_ids=list(spec.bank_member_ids),bank_component_ids=list(spec.bank_component_ids),
        patch_order='sample-id-row-major-v1',total_patches=784*len(spec.bank_member_ids),
        selected_count=int(784*len(spec.bank_member_ids)*.1),dimension=1024,dtype='float32-le',seed=17,
        coreset_fraction=.1,projected_dimension=128,projection_schedule='canonical-784-row-blocks-v1',complete=True,
        kernel_config_sha256=config.digest)
    for key,value in expected.items():
        if type(doc[key]) is not type(value) or doc[key]!=value:raise ReliabilityError('bank/profile/config mismatch')
    wire_config=config.to_dict();wire_config['layers']=list(wire_config['layers'])
    if (type(doc['kernel_config']) is not dict or set(doc['kernel_config'])!=set(wire_config)
            or any(type(doc['kernel_config'][k]) is not type(v) or doc['kernel_config'][k]!=v
                   for k,v in wire_config.items())):raise ReliabilityError('bank kernel mismatch')
    core={k:v for k,v in doc.items() if k!='receipt_id'}
    if n.canonical_digest(core)!=doc['receipt_id']:raise ReliabilityError('bank canonical identity mismatch')
    for key in ('vectors_sha256','selection_sha256','projection_sha256'):n._hex(doc[key])
    starts=doc['start_indices'];total=doc['total_patches'];count=doc['selected_count']
    if (type(starts) is not list or len(starts)!=min(10,total)
            or any(type(i) is not int or not 0<=i<total for i in starts) or len(set(starts))!=len(starts)):
        raise ReliabilityError('invalid whole-bank starting anchors')
    if (type(doc['vectors_bytes']) is not int or doc['vectors_bytes']!=count*1024*4
            or type(doc['selection_bytes']) is not int or doc['selection_bytes']!=count*8):
        raise ReliabilityError('numeric bank byte count mismatch')
    runtime=authority.runtime_binding
    if (type(doc['runtime_binding']) is not dict or doc['runtime_binding']!=runtime.to_dict()
            or any(type(v) is not str for v in doc['runtime_binding'].values())):
        raise ReliabilityError('bank reviewed runtime/phase mismatch')
    for field,expected_version in (('loader_torch_version',runtime.torch_version),
            ('loader_torchvision_version',runtime.torchvision_version),('projection_torch_version',runtime.torch_version),
            ('projection_numpy_version',runtime.numpy_version),('faiss_version',runtime.faiss_version),
            ('numpy_version',runtime.numpy_version)):
        if type(doc[field]) is not str or doc[field]!=expected_version:
            raise ReliabilityError('bank producer runtime mismatch')


def load_bank(root,*,manifest,spec,authority,trusted_receipt_sha256):
    require_authority(authority,'load_bank',spec=spec,manifest=manifest);n._hex(trusted_receipt_sha256)
    _directory(root)
    import numpy as np
    meta=root/'bank.json'
    try:size=path_identity(meta).st_size
    except OSError:raise ReliabilityError('bank receipt unavailable') from None
    # Keep the metadata and BOTH numeric descriptors live through index.add.
    with verified_file(meta,trusted_receipt_sha256,size,1048576) as receipt_stream:
        try:doc=n.parse_document(receipt_stream.read(size).decode('utf-8'))
        except UnicodeError:raise ReliabilityError('invalid bank receipt encoding') from None
        _check_document(doc,manifest,spec,authority)
        estimate=estimate_bank(len(spec.bank_member_ids),checkpoint_bytes=authority.checkpoint_max_bytes,
                              tensor_bytes=authority.tensor_storage_limit_bytes,margin_bytes=authority.workspace_margin_bytes)
        if (estimate['resident_bound_bytes']>authority.bank_work_limit_bytes
                or estimate['disk_bound_bytes']>authority.bank_disk_limit_bytes):
            raise ReliabilityError('loaded bank exceeds reviewed resource envelope')
        with (verified_file(root/'vectors.f32',doc['vectors_sha256'],doc['vectors_bytes'],authority.bank_disk_limit_bytes) as vf,
              verified_file(root/'selection.i64',doc['selection_sha256'],doc['selection_bytes'],authority.bank_disk_limit_bytes) as sf):
            vectors=np.frombuffer(vf.read(doc['vectors_bytes']),dtype='<f4').reshape(doc['selected_count'],1024).copy()
            selection=np.frombuffer(sf.read(doc['selection_bytes']),dtype='<i8').copy()
            if (not np.isfinite(vectors).all() or (selection<0).any() or (selection>=doc['total_patches']).any()):
                raise ReliabilityError('invalid persisted bank values/ownership')
            # Numeric row j stays paired with ordered selection[j], including duplicates.
            faiss=_faiss()
            authority.runtime_binding.require(faiss_version=observed_version(faiss),numpy_version=observed_version(np))
            index=_index(faiss,vectors)
            result=LoadedBank(spec,doc['receipt_id'],index,len(vectors),authority.environment_record_id,
                              authority.runtime_binding,doc['loader_torch_version'],doc['loader_torchvision_version'],
                              doc['projection_torch_version'],doc['projection_numpy_version'])
    return result  # All three descriptor/path/ancestor checks finished.


def search_bank(bank,descriptors):
    import numpy as np
    if type(bank) is not LoadedBank:raise ReliabilityError('trusted loaded bank required')
    replace(bank)
    if (type(descriptors) is not np.ndarray or descriptors.dtype!=np.float32
            or descriptors.shape!=(784,1024) or not np.isfinite(descriptors).all()):
        raise ReliabilityError('fixed finite float32 query descriptors required')
    faiss=_faiss()
    bank.runtime_binding.require(faiss_version=observed_version(faiss),numpy_version=observed_version(np))
    def search():
        faiss.omp_set_num_threads(1)
        if bank.runtime_index.d!=1024 or bank.runtime_index.ntotal!=bank.vector_count:raise ValueError('index mismatch')
        distances,indices=bank.runtime_index.search(np.ascontiguousarray(descriptors,dtype=np.float32),1)
        return distances,indices
    distances,indices=external('native FAISS unavailable',search)
    if (type(distances) is not np.ndarray or distances.shape!=(784,1) or distances.dtype!=np.float32
            or not np.isfinite(distances).all() or (distances<0).any()
            or type(indices) is not np.ndarray or indices.shape!=(784,1) or indices.dtype!=np.int64
            or (indices<0).any() or (indices>=bank.vector_count).any()):
        raise ReliabilityError('invalid raw squared1NN output')
    return distances[:,0].copy()
