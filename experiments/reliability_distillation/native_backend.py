"""Connect admitted RGB, genuine embedding and trusted bank; no scientific gate."""
from dataclasses import dataclass,replace
from leaflab.reliability import native_contracts as n
from leaflab.reliability.contracts import ReliabilityError
from .native_assets import LoadedBackbone,PreparedRGB,BackendAuthority,RuntimeBinding,require_authority
from .native_bank import LoadedBank,search_bank
from .native_embedding import embed_rgb
from .native_coreset import KernelConfig


@dataclass(frozen=True)
class NativeBackend:
    backbone: LoadedBackbone
    bank: LoadedBank
    spec: n.ProfileSpec
    authority: BackendAuthority

    def __post_init__(self):
        if (type(self.backbone) is not LoadedBackbone or type(self.bank) is not LoadedBank
                or type(self.spec) is not n.ProfileSpec or type(self.authority) is not BackendAuthority):
            raise ReliabilityError('typed admitted backend inputs required')
        replace(self.backbone);replace(self.bank);replace(self.spec);replace(self.authority)
        if (self.bank.spec!=self.spec or self.backbone.checkpoint_sha256!=self.spec.checkpoint_sha256
                or self.backbone.checkpoint_receipt_id!=self.spec.checkpoint_record_id
                or self.backbone.authority_record_id!=self.authority.authority_record_id
                or self.backbone.environment_record_id!=self.authority.environment_record_id
                or self.bank.environment_record_id!=self.authority.environment_record_id
                or self.authority.manifest_id!=self.spec.manifest_id
                or self.backbone.runtime_binding!=self.authority.runtime_binding
                or self.bank.runtime_binding!=self.authority.runtime_binding):
            raise ReliabilityError('backend authority/checkpoint/bank mismatch')

    def _capture(self,rgb_frame,*,prepared_frame,preprocessing,operation):
        from .specialist import PreprocessingIntent,Capture,CaptureFailure
        # Copy/revalidate RGB witness; no hidden normalized tensor or file reopen.
        replace(self)
        if type(rgb_frame) is not PreparedRGB or type(preprocessing) is not PreprocessingIntent:
            raise ReliabilityError('actual unnormalized admitted RGB required')
        pixels=replace(rgb_frame);intent=replace(preprocessing)
        require_authority(self.authority,operation,spec=self.spec,sample_id=pixels.frame.sample_id)
        if (type(prepared_frame) is not n.PreparedFrame or prepared_frame!=pixels.frame
                or intent.frame_id!=pixels.frame_id or intent.preprocessing_id!=self.spec.preprocessing_id
                or pixels.authority_record_id!=self.authority.authority_record_id):
            raise ReliabilityError('capture image/frame/preprocessing authority mismatch')
        try:
            descriptors=embed_rgb(self.backbone,pixels)
            distances=search_bank(self.bank,descriptors)
            return Capture(descriptors,(28,28),distances,float(distances.max()))
        except Exception:pass
        raise CaptureFailure('backend') from None

    def capture(self,rgb_frame,*,prepared_frame,preprocessing):
        return self._capture(rgb_frame,prepared_frame=prepared_frame,preprocessing=preprocessing,operation='capture')


def open_backend(*,backbone,bank,spec,authority):
    return NativeBackend(backbone,bank,spec,authority)


def score_references(backend,prepared_images,*,manifest,spec,authority):
    from .specialist import PreprocessingIntent
    if type(backend) is not NativeBackend or backend.spec!=spec or backend.authority!=authority:
        raise ReliabilityError('exact bound native backend required')
    require_authority(authority,'score_reference',spec=spec,manifest=manifest)
    if (type(prepared_images) is not tuple or any(type(p) is not PreparedRGB for p in prepared_images)
            or len(spec.score_representatives)<100
            or tuple(p.frame.sample_id for p in prepared_images)!=tuple(r.sample_id for r in spec.score_representatives)):
        raise ReliabilityError('complete ordered normal representatives required')
    images=tuple(replace(p) for p in prepared_images)
    source={r.sample_id:r for r in manifest.rows}
    for rep,p in zip(spec.score_representatives,images):
        row=source[rep.sample_id]
        require_authority(authority,'score_reference',sample_id=row.sample_id)
        if (row.component_id!=rep.component_id or row.role!='score_reference' or row.label!=0
                or row.official_split!='train' or row.category!=spec.category
                or row.content_sha256!=p.frame.content_sha256 or p.authority_record_id!=authority.authority_record_id):
            raise ReliabilityError('normal representative source/frame mismatch')
    rows=[]
    for rep,p in zip(spec.score_representatives,images):
        captured=backend._capture(p,prepared_frame=p.frame,preprocessing=PreprocessingIntent(spec.preprocessing_id,p.frame_id),
                                  operation='score_reference')
        rows.append(n.NormalScoreRow(rep.component_id,rep.sample_id,spec.profile_id,spec.bank_id,spec.specialist_id,
                                     spec.preprocessing_id,spec.backend_id,float(captured.raw_score)))
    # Rows only. Caller uses accepted compile_profile separately, never partial rows.
    return tuple(rows)


@dataclass(frozen=True)
class OperationEvidence:
    """One explicit successful call, never a global ledger or admission decision."""
    spec: n.ProfileSpec
    authority: BackendAuthority
    manifest: n.RoleManifest
    bank_receipt_id: str
    runtime_binding: RuntimeBinding
    execution_phase: str
    frames: tuple
    operation_counts: tuple
    kernel_config_sha256: str
    loader_torch_version: str
    loader_torchvision_version: str
    projection_torch_version: str
    projection_numpy_version: str
    real_census_gate: str='NOT RUN'
    scientific_support_met: bool=False
    production_admitted: bool=False

    def __post_init__(self):
        if type(self.spec) is not n.ProfileSpec or type(self.authority) is not BackendAuthority:
            raise ReliabilityError('typed operation authority/profile required')
        replace(self.spec);replace(self.authority);n._hex(self.bank_receipt_id)
        if (type(self.runtime_binding) is not RuntimeBinding or self.runtime_binding!=self.authority.runtime_binding
                or self.execution_phase!=self.runtime_binding.execution_phase
                or type(self.execution_phase) is not str):
            raise ReliabilityError('operation runtime/phase mismatch')
        self.runtime_binding.require(torch_version=self.loader_torch_version,
                                     torchvision_version=self.loader_torchvision_version)
        self.runtime_binding.require(torch_version=self.projection_torch_version,
                                     numpy_version=self.projection_numpy_version)
        if (self.real_census_gate!='NOT RUN' or type(self.real_census_gate) is not str
                or self.scientific_support_met is not False or self.production_admitted is not False):
            raise ReliabilityError('operation evidence cannot promote status')
        if self.kernel_config_sha256!=KernelConfig().digest:
            raise ReliabilityError('operation kernel mismatch')
        if type(self.frames) is not tuple or not self.frames:
            raise ReliabilityError('immutable complete operation frames required')
        for frame in self.frames:
            if type(frame) is not n.PreparedFrame:raise ReliabilityError('typed operation frame required')
            n.decode_frame(n.to_document(frame))
            if frame.preprocessing_id!=self.spec.preprocessing_id:
                raise ReliabilityError('operation preprocessing mismatch')
        ids=tuple(frame.sample_id for frame in self.frames)
        if len(set(ids))!=len(ids):raise ReliabilityError('unique operation frames required')
        counts=self.operation_counts
        if (type(counts) is not tuple or len(counts)!=3
                or any(type(pair) is not tuple or len(pair)!=2 or type(pair[0]) is not str
                       or type(pair[1]) is not int or pair[1]!=len(self.frames) for pair in counts)):
            raise ReliabilityError('observed immutable operation counts required')
        operation='capture' if len(self.frames)==1 else 'score_reference'
        if counts!=tuple(sorted(((operation,len(ids)),('embed',len(ids)),('search',len(ids))))):
            raise ReliabilityError('closed operation counts required')
        if type(self.manifest) is not n.RoleManifest:raise ReliabilityError('operation source manifest required')
        require_authority(self.authority,operation,spec=self.spec,manifest=self.manifest)
        source={row.sample_id:row for row in self.manifest.rows}
        for frame in self.frames:
            row=source.get(frame.sample_id)
            if row is None or row.content_sha256!=frame.content_sha256 or row.category!=self.spec.category:
                raise ReliabilityError('operation evidence source/frame mismatch')
        for sample_id in ids:require_authority(self.authority,operation,sample_id=sample_id)
        if operation=='score_reference' and ids!=tuple(r.sample_id for r in self.spec.score_representatives):
            raise ReliabilityError('complete ordered reference evidence required')

    def to_dict(self):
        return dict(schema_version=1,execution_phase=self.execution_phase,
            authority_record_id=self.authority.authority_record_id,source_admission_id=self.authority.source_admission_id,
            manifest_id=self.spec.manifest_id,checkpoint_receipt_id=self.spec.checkpoint_record_id,
            checkpoint_sha256=self.spec.checkpoint_sha256,bank_id=self.spec.bank_id,bank_receipt_id=self.bank_receipt_id,
            environment_record_id=self.runtime_binding.environment_record_id,runtime_binding=self.runtime_binding.to_dict(),
            profile_id=self.spec.profile_id,specialist_id=self.spec.specialist_id,backend_id=self.spec.backend_id,
            preprocessing_id=self.spec.preprocessing_id,kernel_config_sha256=self.kernel_config_sha256,
            kernel_config=KernelConfig().to_dict(),
            frame_ids=[n.canonical_digest(n.to_document(frame)) for frame in self.frames],
            frames=[n.to_document(frame) for frame in self.frames],operation_counts=dict(self.operation_counts),
            loader_torch_version=self.loader_torch_version,loader_torchvision_version=self.loader_torchvision_version,
            projection_torch_version=self.projection_torch_version,projection_numpy_version=self.projection_numpy_version,
            real_census_gate=self.real_census_gate,scientific_support_met=self.scientific_support_met,
            production_admitted=self.production_admitted)


def _bound_frames(backend,images,manifest,operation):
    if type(backend) is not NativeBackend:raise ReliabilityError('typed native backend required')
    replace(backend)
    if type(manifest) is not n.RoleManifest:raise ReliabilityError('operation source manifest required')
    require_authority(backend.authority,operation,spec=backend.spec,manifest=manifest)
    if type(images) is not tuple or any(type(p) is not PreparedRGB for p in images):
        raise ReliabilityError('immutable admitted operation images required')
    rows={row.sample_id:row for row in manifest.rows}
    for pixels in images:
        replace(pixels)
        row=rows.get(pixels.frame.sample_id)
        if (row is None or row.content_sha256!=pixels.frame.content_sha256
                or row.category!=backend.spec.category or pixels.authority_record_id!=backend.authority.authority_record_id):
            raise ReliabilityError('operation source/frame binding mismatch')
    return tuple(p.frame for p in images)


def _evidence(backend,frames,operation,manifest):
    count=len(frames)
    return OperationEvidence(backend.spec,backend.authority,manifest,backend.bank.bank_receipt_id,
        backend.authority.runtime_binding,backend.authority.runtime_binding.execution_phase,frames,
        tuple(sorted(((operation,count),('embed',count),('search',count)))),KernelConfig().digest,
        backend.backbone.torch_version,backend.backbone.torchvision_version,
        backend.bank.projection_torch_version,backend.bank.projection_numpy_version)


def capture_with_evidence(backend,pixels,*,manifest,preprocessing):
    """Retain the returned record explicitly alongside the unchanged Capture."""
    frames=_bound_frames(backend,(pixels,),manifest,'capture')
    captured=backend.capture(pixels,prepared_frame=pixels.frame,preprocessing=preprocessing)
    return captured,_evidence(backend,frames,'capture',manifest)


def score_references_with_evidence(backend,prepared_images,*,manifest,spec,authority):
    """No record or partial tuple is returned if any reference fails."""
    frames=_bound_frames(backend,prepared_images,manifest,'score_reference')
    rows=score_references(backend,prepared_images,manifest=manifest,spec=spec,authority=authority)
    return rows,_evidence(backend,frames,'score_reference',manifest)
