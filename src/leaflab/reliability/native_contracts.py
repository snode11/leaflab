"""Generated native-shaped contracts, not asset admission or native execution.

All joins use complete role metadata. Bank descriptors have a retrieval-only
context; the existing query-only bind_output guard is deliberately unchanged.
"""
from dataclasses import asdict, dataclass, fields
import hashlib
import json
import math
from pathlib import PurePosixPath
import re

from .contracts import (DEVELOPMENT, HELD, ROLES, ReferenceProfile,
                        ReliabilityError, SpecialistOutput, identifier)

NATIVE_FRAME = 'native-visible224-short256-centrecrop-v1'
NATIVE_FEATURE = 'native-patchcore-sq1nn-visible224-pca32x2-scalars8-v1'
PATCHCORE_REVISION = 'fcaa92f124fb1ad74a7acf56726decd4b27cbcad'
BACKEND_ID = 'wrn50_2-layer2+3-d1024-p3s1-coreset0.1-seed17-sq1nn-cpu-flatL2-thread1'


def canonical_digest(document):
    try:
        data = json.dumps(document, sort_keys=True, separators=(',', ':'),
                          ensure_ascii=False, allow_nan=False).encode('utf-8')
    except (ValueError, TypeError, UnicodeError):
        raise ReliabilityError('invalid canonical document') from None
    return hashlib.sha256(data).hexdigest()


def parse_document(text):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ReliabilityError('duplicate document field')
            result[key] = value
        return result
    try:
        return json.loads(text, object_pairs_hook=unique,
                          parse_constant=lambda _: (_ for _ in ()).throw(ReliabilityError('nonfinite JSON')))
    except (TypeError, ValueError, UnicodeError):
        raise ReliabilityError('invalid document') from None


def _hex(value, size=64):
    if type(value) is not str or re.fullmatch('[0-9a-f]{%d}' % size, value) is None:
        raise ReliabilityError('invalid digest or revision')


def _number(value):
    if type(value) not in (int, float) or not math.isfinite(value):
        raise ReliabilityError('invalid finite number')


def _ordered(values):
    if type(values) is not tuple:
        raise ReliabilityError('noncanonical immutable membership')
    for value in values:
        identifier(value)
    if values != tuple(sorted(set(values))):
        raise ReliabilityError('noncanonical immutable membership')


def _closed(document, cls):
    if type(document) is not dict or set(document) != {f.name for f in fields(cls)}:
        raise ReliabilityError('invalid closed record fields')


def _id_fields(record):
    for f in fields(record):
        value = getattr(record, f.name)
        if f.name in ('category', 'role', 'official_split', 'preprocessing_id', 'backend_id',
                      'feature_convention', 'orientation_policy', 'interpolation', 'decoder_version',
                      'status'):
            identifier(value)
        if f.name == 'schema_version':
            if type(value) is not int or value != 1:
                raise ReliabilityError('unsupported schema version')
        elif f.name.endswith('_sha256') or f.name in ('manifest_id', 'profile_id', 'bank_id',
                                                       'specialist_id', 'census_id', 'observation_id'):
            # Only a failure terminal's observation join can be absent.
            if f.name == 'observation_id' and value is None:
                continue
            _hex(value)
        elif f.name in ('source_revision', 'code_revision'):
            _hex(value, 40)


@dataclass(frozen=True)
class RoleRow:
    sample_id: str
    source_relative_path: str
    content_sha256: str
    official_split: str
    category: str
    label: int
    original_group_ids: tuple[str, ...]
    component_id: str
    alias_ids: tuple[str, ...]
    role: str

    def __post_init__(self):
        _id_fields(self)
        for value in (self.sample_id, self.component_id, self.source_relative_path):
            identifier(value)
        path = PurePosixPath(self.source_relative_path)
        if path.is_absolute() or '..' in path.parts or str(path) != self.source_relative_path or '\\' in str(path):
            raise ReliabilityError('unsafe relative source path')
        _ordered(self.original_group_ids)
        _ordered(self.alias_ids)
        if type(self.label) is not int or self.label not in (0, 1) or self.role not in ROLES:
            raise ReliabilityError('invalid binary label or role')
        if self.category not in DEVELOPMENT | HELD or self.official_split not in ('train', 'test'):
            raise ReliabilityError('unknown category or official split')
        if self.role in ('bank', 'score_reference'):
            if self.label != 0 or self.official_split != 'train':
                raise ReliabilityError('reference is not official train normal')
        elif self.official_split != 'test':
            raise ReliabilityError('query is not official test')
        if self.role in ('fit', 'tune', 'policy_cal') and self.category not in DEVELOPMENT:
            raise ReliabilityError('held category in development')
        if self.role == 'evaluation' and self.category not in HELD:
            raise ReliabilityError('development category in evaluation')


@dataclass(frozen=True)
class RoleManifest:
    schema_version: int
    source_id: str
    source_revision: str
    source_csv_sha256: str
    licence_record_id: str
    admission_record_id: str
    grouping_version: str
    allocation_version: str
    allocation_seed: int
    manifest_id: str
    rows: tuple[RoleRow, ...]

    def __post_init__(self):
        _id_fields(self)
        for name in ('source_id', 'licence_record_id', 'admission_record_id',
                     'grouping_version', 'allocation_version'):
            identifier(getattr(self, name))
        if type(self.allocation_seed) is not int or self.allocation_seed < 0:
            raise ReliabilityError('invalid allocation seed')
        _validate_manifest(self)


def _validate_manifest(m):
    if type(m.rows) is not tuple or not m.rows or any(type(r) is not RoleRow for r in m.rows):
        raise ReliabilityError('missing immutable role rows')
    ids = tuple(r.sample_id for r in m.rows)
    _ordered(ids)
    if len({r.source_relative_path for r in m.rows}) != len(m.rows):
        raise ReliabilityError('duplicate source identity')
    parent = {i: i for i in ids}

    def root(i):
        while parent[i] != i:
            i = parent[i]
        return i

    def join(a, b):
        parent[root(b)] = root(a)

    groups, contents = {}, {}
    for r in m.rows:
        for alias in r.alias_ids:
            if alias not in parent:
                raise ReliabilityError('unresolved known alias')
            join(r.sample_id, alias)
        for group in r.original_group_ids:
            join(r.sample_id, groups.setdefault(group, r.sample_id))
        join(r.sample_id, contents.setdefault(r.content_sha256, r.sample_id))
    members = {}
    for r in m.rows:
        members.setdefault(root(r.sample_id), []).append(r)
    for component in members.values():
        canonical = min(r.sample_id for r in component)
        if any(r.component_id != canonical for r in component):
            raise ReliabilityError('incorrect canonical component')
        if len({(r.category, r.role, r.official_split) for r in component}) != 1:
            raise ReliabilityError('component crosses category/split/role')
    document = asdict(m)
    document.pop('manifest_id')
    if canonical_digest(document) != m.manifest_id:
        raise ReliabilityError('manifest identity mismatch')


def validate_role_manifest(document):
    _closed(document, RoleManifest)
    if type(document['rows']) is not list:
        raise ReliabilityError('invalid role rows')
    rows = []
    for value in document['rows']:
        _closed(value, RoleRow)
        copied = dict(value)
        for key in ('original_group_ids', 'alias_ids'):
            if type(copied[key]) is not list:
                raise ReliabilityError('invalid links')
            copied[key] = tuple(copied[key])
        rows.append(RoleRow(**copied))
    return RoleManifest(**{**document, 'rows': tuple(sorted(rows, key=lambda r: r.sample_id))})


@dataclass(frozen=True)
class Representative:
    component_id: str
    sample_id: str
    omitted_member_ids: tuple[str, ...]

    def __post_init__(self):
        identifier(self.component_id)
        identifier(self.sample_id)
        _ordered(self.omitted_member_ids)
        if self.sample_id in self.omitted_member_ids:
            raise ReliabilityError('representative appears among omissions')


def representatives(manifest, *, category, role):
    if type(manifest) is not RoleManifest or role not in ('bank', 'score_reference'):
        raise ReliabilityError('normal reference context required')
    grouped = {}
    for r in manifest.rows:
        if r.category == category and r.role == role:
            grouped.setdefault(r.component_id, []).append(r.sample_id)
    return tuple(Representative(c, min(ids), tuple(sorted(set(ids) - {min(ids)})))
                 for c, ids in sorted(grouped.items()))


@dataclass(frozen=True)
class ProfileSpec:
    schema_version: int
    profile_id: str
    category: str
    manifest_id: str
    specialist_id: str
    bank_id: str
    checkpoint_record_id: str
    checkpoint_sha256: str
    code_revision: str
    preprocessing_id: str
    backend_id: str
    coreset_fraction: float
    seed: int
    bank_member_ids: tuple[str, ...]
    bank_component_ids: tuple[str, ...]
    score_representatives: tuple[Representative, ...]

    def __post_init__(self):
        _id_fields(self)
        identifier(self.checkpoint_record_id)
        if self.category not in DEVELOPMENT | HELD or self.preprocessing_id != NATIVE_FRAME:
            raise ReliabilityError('incompatible profile category/preprocessing')
        if self.backend_id != BACKEND_ID or self.code_revision != PATCHCORE_REVISION:
            raise ReliabilityError('incompatible candidate backend')
        if type(self.coreset_fraction) is not float or self.coreset_fraction != .1:
            raise ReliabilityError('invalid coreset setting')
        if type(self.seed) is not int or self.seed != 17:
            raise ReliabilityError('invalid candidate seed')
        _ordered(self.bank_member_ids)
        _ordered(self.bank_component_ids)
        if not self.bank_member_ids or not self.bank_component_ids:
            raise ReliabilityError('missing bank')
        if type(self.score_representatives) is not tuple or any(
                type(r) is not Representative for r in self.score_representatives):
            raise ReliabilityError('invalid representatives')
        _ordered(tuple(r.component_id for r in self.score_representatives))
        d = asdict(self)
        d.pop('profile_id')
        if _specialist_id(d) != self.specialist_id or _bank_id(d) != self.bank_id:
            raise ReliabilityError('specialist/bank identity mismatch')
        if canonical_digest(d) != self.profile_id:
            raise ReliabilityError('profile identity mismatch')


def _specialist_id(d):
    return canonical_digest({k: d[k] for k in ('checkpoint_record_id', 'checkpoint_sha256',
                                              'code_revision', 'preprocessing_id', 'backend_id',
                                              'coreset_fraction', 'seed')})


def _bank_id(d):
    return canonical_digest({k: d[k] for k in ('specialist_id', 'manifest_id', 'bank_member_ids',
                                              'bank_component_ids', 'coreset_fraction', 'seed')})


def make_profile_spec(manifest, *, category, checkpoint_record_id, checkpoint_sha256,
                      preprocessing_id=NATIVE_FRAME):
    """Build identities from full metadata; this never admits checkpoint bytes."""
    d = dict(schema_version=1, category=category, manifest_id=manifest.manifest_id,
             checkpoint_record_id=checkpoint_record_id, checkpoint_sha256=checkpoint_sha256,
             code_revision=PATCHCORE_REVISION, preprocessing_id=preprocessing_id,
             backend_id=BACKEND_ID, coreset_fraction=.1, seed=17,
             bank_member_ids=tuple(r.sample_id for r in manifest.rows
                                   if r.category == category and r.role == 'bank'),
             bank_component_ids=tuple(r.component_id for r in representatives(
                 manifest, category=category, role='bank')),
             score_representatives=representatives(manifest, category=category, role='score_reference'))
    d['specialist_id'] = _specialist_id(d)
    d['bank_id'] = _bank_id(d)
    # Convert nested representatives using the same wire codec as validation.
    wire = {**d, 'score_representatives': [asdict(r) for r in d['score_representatives']]}
    d['profile_id'] = canonical_digest(wire)
    return ProfileSpec(**d)


def validate_profile_spec(document, manifest):
    _closed(document, ProfileSpec)
    d = dict(document)
    for key in ('bank_member_ids', 'bank_component_ids', 'score_representatives'):
        if type(d[key]) is not list:
            raise ReliabilityError('invalid profile collection')
    reps = []
    for r in d['score_representatives']:
        _closed(r, Representative)
        if type(r['omitted_member_ids']) is not list:
            raise ReliabilityError('invalid omissions')
        reps.append(Representative(**{**r, 'omitted_member_ids': tuple(r['omitted_member_ids'])}))
    d.update(bank_member_ids=tuple(d['bank_member_ids']), bank_component_ids=tuple(d['bank_component_ids']),
             score_representatives=tuple(reps))
    spec = ProfileSpec(**d)
    expected = make_profile_spec(manifest, category=spec.category,
                                 checkpoint_record_id=spec.checkpoint_record_id,
                                 checkpoint_sha256=spec.checkpoint_sha256,
                                 preprocessing_id=spec.preprocessing_id)
    if spec != expected:
        raise ReliabilityError('profile/full manifest binding mismatch')
    return spec


@dataclass(frozen=True)
class NormalScoreRow:
    component_id: str
    representative_id: str
    profile_id: str
    bank_id: str
    specialist_id: str
    preprocessing_id: str
    backend_id: str
    raw_score: float

    def __post_init__(self):
        _id_fields(self)
        for value in (self.component_id, self.representative_id):
            identifier(value)
        _number(self.raw_score)
        if self.raw_score < 0 or self.preprocessing_id != NATIVE_FRAME or self.backend_id != BACKEND_ID:
            raise ReliabilityError('invalid normal score record')


def compile_profile(spec, normal_score_rows, manifest):
    spec = validate_profile_spec(to_document(spec), manifest)
    if type(normal_score_rows) is not tuple or len(normal_score_rows) != len(spec.score_representatives):
        raise ReliabilityError('incomplete representative score join')
    indexed = {}
    for r in normal_score_rows:
        if type(r) is not NormalScoreRow or r.component_id in indexed:
            raise ReliabilityError('duplicate or invalid score')
        if (r.profile_id, r.bank_id, r.specialist_id, r.preprocessing_id, r.backend_id) != (
                spec.profile_id, spec.bank_id, spec.specialist_id, spec.preprocessing_id, spec.backend_id):
            raise ReliabilityError('score/profile mismatch')
        indexed[r.component_id] = r
    for rep in spec.score_representatives:
        if rep.component_id not in indexed or indexed[rep.component_id].representative_id != rep.sample_id:
            raise ReliabilityError('representative identity mismatch')
    return ReferenceProfile(spec.profile_id, spec.category, spec.bank_id, spec.specialist_id,
                            spec.bank_component_ids, tuple(r.component_id for r in spec.score_representatives),
                            tuple(indexed[r.component_id].raw_score for r in spec.score_representatives))


@dataclass(frozen=True)
class PreparedFrame:
    sample_id: str
    content_sha256: str
    preprocessing_id: str
    source_width: int
    source_height: int
    orientation_policy: str
    resized_width: int
    resized_height: int
    crop_left: int
    crop_top: int
    frame_width: int
    frame_height: int
    interpolation: str
    antialias: bool
    decoder_version: str

    def __post_init__(self):
        _id_fields(self)
        identifier(self.sample_id)
        identifier(self.decoder_version)
        integers = (self.source_width, self.source_height, self.resized_width, self.resized_height,
                    self.crop_left, self.crop_top, self.frame_width, self.frame_height)
        if any(type(v) is not int for v in integers) or min(self.source_width, self.source_height) < 1:
            raise ReliabilityError('invalid frame dimensions')
        w, h = self.source_width, self.source_height
        rw, rh = (256, 256 * h // w) if w <= h else (256 * w // h, 256)
        if (self.resized_width, self.resized_height, self.crop_left, self.crop_top,
                self.frame_width, self.frame_height) != (rw, rh, round((rw - 224) / 2),
                                                       round((rh - 224) / 2), 224, 224):
            raise ReliabilityError('frame resize/crop mismatch')
        if (self.preprocessing_id != NATIVE_FRAME or self.orientation_policy != 'stored-no-exif-transpose'
                or self.interpolation != 'bilinear' or self.antialias is not True):
            raise ReliabilityError('unsupported frame policy')


def decode_frame(document):
    _closed(document, PreparedFrame)
    return PreparedFrame(**document)


@dataclass(frozen=True)
class BlurRecipe:
    kernel: int = 5
    sigma: float = 1.
    boundary: str = 'reflect'
    outside: str = 'unchanged'
    apply: str = 'box-only'

    def __post_init__(self):
        if (type(self.kernel) is not int or self.kernel != 5 or type(self.sigma) is not float
                or self.sigma != 1. or (self.boundary, self.outside, self.apply) != (
                    'reflect', 'unchanged', 'box-only')):
            raise ReliabilityError('invalid blur recipe')


@dataclass(frozen=True)
class NativeGeometry:
    version: str
    algorithm_version: str
    frame_id: str
    sample_id: str
    width: int
    height: int
    max_cell: tuple[int, int]
    heatmap_shape: tuple[int, int]
    side: int
    target: tuple[int, int, int, int]
    control: tuple[int, int, int, int]
    seed: int
    grid: str
    operator: str
    blur: BlurRecipe

    def __post_init__(self):
        from experiments.reliability_distillation.views import VIEW_VERSION
        _hex(self.frame_id)
        identifier(self.sample_id)
        if (self.version != NATIVE_FRAME or self.algorithm_version != VIEW_VERSION
                or self.grid != 'side-step-plus-last-edge-row-major' or self.operator != 'blur'
                or type(self.blur) is not BlurRecipe):
            raise ReliabilityError('invalid native geometry recipe')
        for value, expected in ((self.width, 224), (self.height, 224), (self.side, 56), (self.seed, 17)):
            if type(value) is not int or value != expected:
                raise ReliabilityError('invalid native geometry dimension')
        for value, length in ((self.max_cell, 2), (self.heatmap_shape, 2),
                              (self.target, 4), (self.control, 4)):
            if type(value) is not tuple or len(value) != length or any(type(i) is not int for i in value):
                raise ReliabilityError('invalid native geometry coordinates')
        if self.heatmap_shape != (28, 28) or any(not 0 <= i < 28 for i in self.max_cell):
            raise ReliabilityError('invalid patch geometry')
        for x, y, right, bottom in (self.target, self.control):
            if not (0 <= x < right <= 224 and 0 <= y < bottom <= 224
                    and right - x == bottom - y == 56):
                raise ReliabilityError('invalid fixed-size geometry box')


def native_geometry(frame, heatmap):
    from experiments.reliability_distillation.views import view_geometry, VIEW_VERSION
    g = view_geometry(frame.sample_id, 224, 224, heatmap)
    return NativeGeometry(NATIVE_FRAME, VIEW_VERSION, canonical_digest(to_document(frame)),
                          frame.sample_id, 224, 224, g.max_cell, (28, 28), 56, g.target,
                          g.control, 17, 'side-step-plus-last-edge-row-major', 'blur', BlurRecipe())


@dataclass(frozen=True)
class ObservationEnvelope:
    schema_version: int
    manifest_id: str
    profile_id: str
    specialist_id: str
    bank_id: str
    preprocessing_id: str
    backend_id: str
    feature_convention: str
    frame: PreparedFrame
    patch_shape: tuple[int, int]
    descriptor_dimension: int
    output: SpecialistOutput
    geometry: NativeGeometry

    def __post_init__(self):
        _id_fields(self)
        if (self.preprocessing_id != NATIVE_FRAME or self.feature_convention != NATIVE_FEATURE
                or self.backend_id != BACKEND_ID or type(self.frame) is not PreparedFrame
                or type(self.output) is not SpecialistOutput or type(self.geometry) is not NativeGeometry):
            raise ReliabilityError('incompatible native-shaped observation')
        if type(self.patch_shape) is not tuple or self.patch_shape != (28, 28) or any(
                type(i) is not int for i in self.patch_shape):
            raise ReliabilityError('invalid captured patch shape')
        if type(self.descriptor_dimension) is not int or self.descriptor_dimension != 1024:
            raise ReliabilityError('invalid captured descriptor dimension')
        o = self.output
        if (o.sample_id != self.frame.sample_id or (o.profile_id, o.bank_id, o.specialist_id) != (
                self.profile_id, self.bank_id, self.specialist_id) or self.frame.preprocessing_id != self.preprocessing_id):
            raise ReliabilityError('observation internal identity mismatch')
        if len(o.global_descriptor) != 1024 or len(o.region_descriptor) != 1024:
            raise ReliabilityError('invalid pooled dimensions')
        if len(o.heatmap) != 28 or any(len(r) != 28 for r in o.heatmap):
            raise ReliabilityError('invalid retained patch distances')
        for value in (o.raw_score,) + o.global_descriptor + o.region_descriptor + tuple(v for r in o.heatmap for v in r):
            _number(value)
        if any(v < 0 for r in o.heatmap for v in r) or o.raw_score != max(max(r) for r in o.heatmap):
            raise ReliabilityError('raw squared-distance reduction mismatch')
        if self.geometry != native_geometry(self.frame, o.heatmap):
            raise ReliabilityError('geometry/capture mismatch')


def _decode_output(document):
    _closed(document, SpecialistOutput)
    d = dict(document)
    for key in ('global_descriptor', 'region_descriptor', 'heatmap'):
        if type(d[key]) is not list:
            raise ReliabilityError('invalid numerical collection')
    if any(type(r) is not list for r in d['heatmap']):
        raise ReliabilityError('invalid heatmap rows')
    d.update(global_descriptor=tuple(d['global_descriptor']), region_descriptor=tuple(d['region_descriptor']),
             heatmap=tuple(tuple(r) for r in d['heatmap']))
    return SpecialistOutput(**d)


def validate_profile_binding(spec, profile, manifest):
    validate_profile_spec(to_document(spec), manifest)
    if type(profile) is not ReferenceProfile or (profile.profile_id, profile.category, profile.bank_id,
            profile.specialist_id, profile.bank_groups, profile.score_groups) != (
            spec.profile_id, spec.category, spec.bank_id, spec.specialist_id, spec.bank_component_ids,
            tuple(r.component_id for r in spec.score_representatives)):
        raise ReliabilityError('compiled profile binding mismatch')


def validate_observation(document, *, manifest, spec, profile):
    validate_profile_binding(spec, profile, manifest)
    _closed(document, ObservationEnvelope)
    d = dict(document)
    d['frame'] = decode_frame(d['frame'])
    d['output'] = _decode_output(d['output'])
    _closed(d['geometry'], NativeGeometry)
    g = dict(d['geometry'])
    _closed(g['blur'], BlurRecipe)
    g['blur'] = BlurRecipe(**g['blur'])
    for key in ('max_cell', 'heatmap_shape', 'target', 'control'):
        if type(g[key]) is not list:
            raise ReliabilityError('invalid geometry array')
        g[key] = tuple(g[key])
    d['geometry'] = NativeGeometry(**g)
    if type(d['patch_shape']) is not list:
        raise ReliabilityError('invalid patch array')
    d['patch_shape'] = tuple(d['patch_shape'])
    env = ObservationEnvelope(**d)
    row = next((r for r in manifest.rows if r.sample_id == env.frame.sample_id), None)
    if row is None or row.category != spec.category or (row.content_sha256, row.component_id) != (
            env.frame.content_sha256, env.output.group_id):
        raise ReliabilityError('observation/full row mismatch')
    if (env.manifest_id, env.profile_id, env.bank_id, env.specialist_id,
            env.preprocessing_id, env.backend_id) != (manifest.manifest_id, spec.profile_id,
                spec.bank_id, spec.specialist_id, spec.preprocessing_id, spec.backend_id):
        raise ReliabilityError('observation/full profile mismatch')
    if env.output.decision != profile.decision(env.output.raw_score):
        raise ReliabilityError('observation decision mismatch')
    # Reference observations are numeric evidence only, not query/student rows.
    if row.role not in ('bank', 'score_reference'):
        from .contracts import bind_output
        bind_output(env.output, profile)
    return env


def observation_id(envelope):
    if type(envelope) is not ObservationEnvelope:
        raise ReliabilityError('typed observation required')
    return canonical_digest(to_document(envelope))


@dataclass(frozen=True)
class TerminalAttempt:
    schema_version: int
    census_id: str
    sample_id: str
    component_id: str
    category: str
    role: str
    manifest_id: str
    profile_id: str
    specialist_id: str
    bank_id: str
    preprocessing_id: str
    backend_id: str
    status: str
    failure_code: str | None
    observation_id: str | None
    raw_score: float | None
    decision: int | None
    reference_label: int
    error: int | None

    def __post_init__(self):
        _id_fields(self)
        identifier(self.sample_id)
        identifier(self.component_id)
        if (self.role not in ('fit', 'tune') or self.category not in DEVELOPMENT
                or self.preprocessing_id != NATIVE_FRAME or self.backend_id != BACKEND_ID
                or type(self.reference_label) is not int or self.reference_label not in (0, 1)):
            raise ReliabilityError('invalid census terminal identity')
        if self.status == 'ok':
            _hex(self.observation_id)
            _number(self.raw_score)
            if (self.failure_code is not None or self.raw_score < 0 or type(self.decision) is not int
                    or self.decision not in (0, 1) or type(self.error) is not int
                    or self.error != int(self.decision != self.reference_label)):
                raise ReliabilityError('invalid successful terminal algebra')
        elif self.status in ('invalid_input', 'unavailable', 'failed'):
            if (self.failure_code not in ('decode', 'identity', 'shape', 'nonfinite', 'missing_asset', 'backend')
                    or any(v is not None for v in (self.observation_id, self.raw_score, self.decision, self.error))):
                raise ReliabilityError('invalid sanitized failure terminal')
        else:
            raise ReliabilityError('unknown terminal status')


def validate_terminal(document, *, census_id, manifest, spec, profile, observation):
    _closed(document, TerminalAttempt)
    t = TerminalAttempt(**document)
    validate_profile_binding(spec, profile, manifest)
    r = next((r for r in manifest.rows if r.sample_id == t.sample_id), None)
    if r is None or (t.census_id, t.component_id, t.category, t.role, t.reference_label,
            t.manifest_id, t.profile_id, t.specialist_id, t.bank_id, t.preprocessing_id, t.backend_id) != (
            census_id, r.component_id, r.category, r.role, r.label, manifest.manifest_id,
            spec.profile_id, spec.specialist_id, spec.bank_id, spec.preprocessing_id, spec.backend_id):
        raise ReliabilityError('terminal/full authority mismatch')
    if t.status == 'ok':
        if type(observation) is not ObservationEnvelope:
            raise ReliabilityError('loaded observation required')
        env = validate_observation(to_document(observation), manifest=manifest, spec=spec, profile=profile)
        if (observation_id(env), env.frame.sample_id, env.output.raw_score, env.output.decision) != (
                t.observation_id, t.sample_id, t.raw_score, t.decision):
            raise ReliabilityError('terminal/actual observation mismatch')
    elif observation is not None:
        raise ReliabilityError('failure cannot carry an observation')
    return t


def to_document(record):
    allowed = (RoleRow, RoleManifest, Representative, ProfileSpec, NormalScoreRow,
               PreparedFrame, BlurRecipe, NativeGeometry, ObservationEnvelope, TerminalAttempt)
    if type(record) not in allowed:
        raise ReliabilityError('unknown record codec')
    # JSON conversion gives detached lists rather than exposing mutable tuples.
    return json.loads(json.dumps(asdict(record), allow_nan=False))
