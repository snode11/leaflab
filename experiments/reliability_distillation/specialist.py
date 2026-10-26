"""Pure metadata/numeric adaptation with explicitly generated capture intent.

No decoder, real state loader, pixel operation or native backend is implemented.
Normal bank evidence is retrieval-only, not a bypass of query admission.
"""
from dataclasses import dataclass
import hashlib
import math
from typing import Protocol
import numpy as np

from leaflab.reliability import native_contracts as n
from leaflab.reliability.contracts import ReliabilityError, SpecialistOutput, identifier
from leaflab.reliability.features import pool_descriptors


def prepared_frame_metadata(row, source_width, source_height, *, decoder_version,
                            orientation_policy='stored-no-exif-transpose'):
    if type(row) is not n.RoleRow or type(source_width) is not int or type(source_height) is not int:
        raise ReliabilityError('invalid source/frame metadata')
    w, h = source_width, source_height
    if min(w, h) < 1:
        raise ReliabilityError('invalid source dimensions')
    rw, rh = (256, 256 * h // w) if w <= h else (256 * w // h, 256)
    return n.PreparedFrame(row.sample_id, row.content_sha256, n.NATIVE_FRAME, w, h,
                           orientation_policy, rw, rh, round((rw - 224) / 2), round((rh - 224) / 2),
                           224, 224, 'bilinear', True, decoder_version)


def visible_source_footprint(frame):
    frame = n.decode_frame(n.to_document(frame))
    return (frame.crop_left * frame.source_width / frame.resized_width,
            frame.crop_top * frame.source_height / frame.resized_height,
            (frame.crop_left + 224) * frame.source_width / frame.resized_width,
            (frame.crop_top + 224) * frame.source_height / frame.resized_height)


@dataclass(frozen=True)
class GeneratedLocalState:
    checkpoint_record_id: str
    payload: bytes
    sha256: str


@dataclass(frozen=True)
class GeneratedRGBIntent:
    frame_identity: str
    shape: tuple[int, int, int]
    token: str

    def __post_init__(self):
        n._hex(self.frame_identity)
        identifier(self.token)
        if type(self.shape) is not tuple or self.shape != (224, 224, 3) or any(type(i) is not int for i in self.shape):
            raise ReliabilityError('invalid generated RGB intent')


@dataclass(frozen=True)
class PreprocessingIntent:
    preprocessing_id: str
    frame_id: str
    shape: tuple[int, int, int] = (224, 224, 3)
    input_domain: str = 'unnormalized-rgb-0-255'
    tensor_scale: int = 255
    mean: tuple[float, ...] = (.485, .456, .406)
    std: tuple[float, ...] = (.229, .224, .225)
    normalization_passes: int = 1

    def __post_init__(self):
        n._hex(self.frame_id)
        if (self.preprocessing_id != n.NATIVE_FRAME or type(self.shape) is not tuple
                or self.shape != (224, 224, 3) or any(type(i) is not int for i in self.shape)
                or self.input_domain != 'unnormalized-rgb-0-255' or type(self.tensor_scale) is not int
                or self.tensor_scale != 255 or type(self.normalization_passes) is not int
                or self.normalization_passes != 1 or type(self.mean) is not tuple or type(self.std) is not tuple
                or self.mean != (.485, .456, .406) or self.std != (.229, .224, .225)
                or any(type(v) is not float for v in self.mean + self.std)):
            raise ReliabilityError('invalid preprocessing intent')


@dataclass(frozen=True)
class Capture:
    embeddings: np.ndarray
    patch_shape: tuple[int, int]
    patch_distances: np.ndarray
    raw_score: float

    def __post_init__(self):
        if (type(self.patch_shape) is not tuple or self.patch_shape != (28, 28)
                or any(type(i) is not int for i in self.patch_shape)):
            raise ReliabilityError('invalid captured patch shape')
        n._number(self.raw_score)
        for name, shape in (('embeddings', (784, 1024)), ('patch_distances', (784,))):
            value = getattr(self, name)
            if type(value) is not np.ndarray or value.dtype.kind not in 'fi' or value.shape != shape:
                raise ReliabilityError('invalid captured numerical shape/type')
            a = np.array(value, copy=True)
            if not np.isfinite(a).all():
                raise ReliabilityError('nonfinite capture')
            a.setflags(write=False)
            object.__setattr__(self, name, a)
        if (self.patch_distances < 0).any() or self.raw_score != float(self.patch_distances.max()):
            raise ReliabilityError('raw squared-distance reduction mismatch')


class GeneratedBackend(Protocol):
    def capture(self, rgb_frame: GeneratedRGBIntent, *, prepared_frame: n.PreparedFrame,
                preprocessing: PreprocessingIntent) -> Capture: ...


class CaptureFailure(ReliabilityError):
    """Closed operational outcome, never an invented valid zero score."""
    failure_code = 'backend'


def load_generated_backend(spec, state, *, factory):
    if type(spec) is not n.ProfileSpec or type(state) is not GeneratedLocalState:
        raise ReliabilityError('generated local state required; native loading unimplemented')
    if (type(state.payload) is not bytes or not state.payload or type(state.checkpoint_record_id) is not str
            or state.checkpoint_record_id != spec.checkpoint_record_id or state.sha256 != spec.checkpoint_sha256
            or hashlib.sha256(state.payload).hexdigest() != state.sha256):
        raise ReliabilityError('generated checkpoint identity mismatch')
    failed = False
    try:
        backend = factory(state=state, backbone='wide_resnet50_2', weights=None, strict=True,
                          local_only=True, code_revision=spec.code_revision, backend_id=spec.backend_id,
                          seed=17, eval=True, no_grad=True)
    except Exception:
        failed = True
    if failed:
        raise CaptureFailure('backend') from None
    if not callable(getattr(backend, 'capture', None)):
        raise ReliabilityError('generated backend missing capture')
    return backend


def capture_once(backend, rgb_frame, *, prepared_frame, preprocessing):
    f = n.decode_frame(n.to_document(prepared_frame))
    fid = n.canonical_digest(n.to_document(f))
    if (type(rgb_frame) is not GeneratedRGBIntent or type(preprocessing) is not PreprocessingIntent
            or rgb_frame.frame_identity != fid or preprocessing.frame_id != fid
            or preprocessing.preprocessing_id != f.preprocessing_id):
        raise ReliabilityError('capture/frame/preprocessing identity mismatch')
    failed = False
    try:
        result = backend.capture(rgb_frame, prepared_frame=prepared_frame, preprocessing=preprocessing)
    except Exception:
        failed = True
    if failed:
        raise CaptureFailure('backend') from None
    if type(result) is not Capture:
        raise ReliabilityError('typed capture required')
    return result


def adapt_capture(row, profile, frame, capture, *, manifest, spec):
    n.validate_profile_binding(spec, profile, manifest)
    if type(row) is not n.RoleRow or row not in manifest.rows or type(capture) is not Capture:
        raise ReliabilityError('typed admitted metadata/capture required')
    frame = n.decode_frame(n.to_document(frame))
    if (row.sample_id, row.content_sha256) != (frame.sample_id, frame.content_sha256):
        raise ReliabilityError('capture/row/frame mismatch')
    # Revalidate copied transient numeric data even if a caller manipulated flags.
    c = Capture(capture.embeddings, capture.patch_shape, capture.patch_distances, capture.raw_score)
    a = c.patch_distances.reshape((28, 28))
    g = n.native_geometry(frame, a)
    global_d, region_d = pool_descriptors(c.embeddings.reshape((28, 28, 1024)), g.target, 224, 224)
    output = SpecialistOutput(row.sample_id, row.component_id, spec.profile_id, spec.bank_id,
                              spec.specialist_id, float(c.raw_score), tuple(map(float, global_d)),
                              tuple(map(float, region_d)), tuple(tuple(map(float, r)) for r in a),
                              profile.decision(c.raw_score))
    env = n.ObservationEnvelope(1, manifest.manifest_id, spec.profile_id, spec.specialist_id,
                                spec.bank_id, spec.preprocessing_id, spec.backend_id, n.NATIVE_FEATURE,
                                frame, (28, 28), 1024, output, g)
    return n.validate_observation(n.to_document(env), manifest=manifest, spec=spec, profile=profile)


@dataclass(frozen=True)
class BankCatalog:
    manifest_id: str
    profile_id: str
    entries: tuple[n.ObservationEnvelope, ...]

    def __post_init__(self):
        n._hex(self.manifest_id)
        n._hex(self.profile_id)
        if type(self.entries) is not tuple or any(type(e) is not n.ObservationEnvelope for e in self.entries):
            raise ReliabilityError('invalid immutable bank catalog')


@dataclass(frozen=True)
class ReferenceSelection:
    status: str
    sample_id: str | None
    observation_id: str | None
    profile_id: str
    distance: float | None


def validate_bank_catalog(document, *, manifest, spec, profile):
    if type(document) is not dict or set(document) != {'manifest_id', 'profile_id', 'entries'}:
        raise ReliabilityError('invalid bank catalog fields')
    if document['manifest_id'] != manifest.manifest_id or document['profile_id'] != spec.profile_id:
        raise ReliabilityError('bank catalog identity mismatch')
    if type(document['entries']) is not list:
        raise ReliabilityError('invalid bank entries')
    entries = tuple(n.validate_observation(e, manifest=manifest, spec=spec, profile=profile)
                    for e in document['entries'])
    ids = tuple(e.frame.sample_id for e in entries)
    expected = tuple(r.sample_id for r in n.representatives(manifest, category=spec.category, role='bank'))
    if len(set(ids)) != len(ids) or set(ids) != set(expected):
        raise ReliabilityError('bank representative membership mismatch')
    return BankCatalog(manifest.manifest_id, spec.profile_id,
                       tuple(sorted(entries, key=lambda e: e.frame.sample_id)))


def retrieve_normal(query, observation, admitted_bank_catalog, *, manifest, spec, profile):
    if type(query) is not n.RoleRow or query not in manifest.rows or query.role in ('bank', 'score_reference'):
        raise ReliabilityError('retrieval requires an admitted non-reference query')
    q = n.validate_observation(n.to_document(observation), manifest=manifest, spec=spec, profile=profile)
    if q.frame.sample_id != query.sample_id or type(admitted_bank_catalog) is not BankCatalog:
        raise ReliabilityError('query/catalog identity mismatch')
    catalog = validate_bank_catalog(dict(manifest_id=admitted_bank_catalog.manifest_id,
                                         profile_id=admitted_bank_catalog.profile_id,
                                         entries=[n.to_document(e) for e in admitted_bank_catalog.entries]),
                                    manifest=manifest, spec=spec, profile=profile)
    eligible = [e for e in catalog.entries if e.output.group_id != query.component_id
                and e.frame.sample_id != query.sample_id and e.frame.sample_id not in query.alias_ids]
    if not eligible:
        return ReferenceSelection('unavailable', None, None, spec.profile_id, None)
    ranked = []
    for e in eligible:
        distance = float(np.linalg.norm(np.asarray(q.output.global_descriptor)
                                        - np.asarray(e.output.global_descriptor)))
        if not math.isfinite(distance):
            raise ReliabilityError('nonfinite retrieval distance')
        ranked.append((distance, e.frame.sample_id, e))
    distance, sample, e = min(ranked, key=lambda item: item[:2])
    return ReferenceSelection('ok', sample, n.observation_id(e), spec.profile_id, distance)
