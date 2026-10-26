"""Invocation-local reuse after semantic admission, never a trust-token API.

The native census uses the separately reviewed exact historical reader adapter.
Catalog semantics are still admitted by the public validator. Weak identity/PID
records only avoid replaying an already-produced specification; they confer no
authority on unregistered callers, another process, or a persistent cache file.
"""
from dataclasses import asdict
import hashlib
import os
from pathlib import Path
import stat
import weakref

from leaflab.reliability import native_contracts as n
from leaflab.reliability.contracts import ReliabilityError

REUSE_ADAPTER_SHA256 = 'da78f059cd08e5ec093c8685863d7454f724664efc934cd250e0876dc8de796f'
METADATA_BYTES = 64*1024*1024
_SPEC_ADMISSIONS = {}
_CENSUS_INPUTS = {}


def source_pins():
    root = Path(__file__).parent
    names = ('teacher_expansion_admission.py', 'teacher_expansion_capture.py',
        'teacher_expansion_controls.py', 'teacher_expansion_host.py', 'teacher_expansion.py',
        'teacher_pilot.py', 'teacher_pixels.py', 'qwen_teacher_scoring.py', 'specialist.py',
        'census.py', 'native_census.py', 'native_assets.py', 'native_admission.py')
    paths = [root/name for name in names] + [Path(n.__file__)]
    from outputs.reliability_distillation import reuse_verified_census_metadata as reuse
    paths.append(Path(reuse.__file__))
    return {str(path):hashlib.sha256(path.read_bytes()).hexdigest() for path in paths}


def _native_key(admission):
    context = admission.context
    return dict(binding=context.binding(), root=str(admission.root),
        completion_sha256=admission.completion_sha256, release_path=str(admission.release_path),
        release_sha256=admission.release_sha256, checkpoint_path=str(context.checkpoint_path),
        asset_paths={key:str(value[0]) for key,value in context.assets.items()})


def input_key(context, limits, selection, controls, rgb, reuse_admission=None):
    manifest, retained, profiles, observations, catalogs, model, recipe = context
    from .teacher_pilot import RetainedNativeCensus, _catalog_document
    if type(retained) is RetainedNativeCensus:
        census = _native_key(retained)
    elif type(retained) is dict and set(retained) == {'report', 'terminals'}:
        census = dict(report=retained['report'].to_dict(),
                      terminals=[n.to_document(value) for value in retained['terminals']])
    else:
        raise ReliabilityError('typed census identity required')
    model = {key:str(value) if isinstance(value, Path) else value for key,value in model.items()}
    return n.canonical_digest(dict(manifest=n.to_document(manifest), census=census,
        profiles={key:dict(spec=n.to_document(value[0]), profile=asdict(value[1]))
                  for key,value in profiles.items()},
        observations={key:n.to_document(value) for key,value in observations.items()},
        catalogs={key:_catalog_document(value) for key,value in catalogs.items()},
        model=model, recipe=recipe, limits=limits.document(), selection=selection,
        controls=controls, rgb=rgb, census_reuse_admission=reuse_admission))


def spec_key(spec):
    return n.canonical_digest(dict(input_key=input_key(spec.context, spec.limits,
        n.parse_document(spec.selection_json), n.parse_document(spec.controls_json),
        n.parse_document(spec.rgb_json), n.parse_document(spec.census_reuse_json)),
        binding_json=spec.binding_json, panel_rows=[n.to_document(row) for row in spec.panel_rows],
        repeat_ids=list(spec.repeat_ids)))


def _remember_spec(spec, wires=None):
    """Private producer seam, called only after the complete builder succeeds."""
    key = id(spec)
    def discard(reference):
        current = _SPEC_ADMISSIONS.get(key)
        if current is not None and current['reference'] is reference:
            _SPEC_ADMISSIONS.pop(key, None)
    _SPEC_ADMISSIONS[key] = dict(reference=weakref.ref(spec, discard), pid=os.getpid(),
        key=spec_key(spec), sources=source_pins(), wires=wires)


def _registered_spec(spec):
    result = _SPEC_ADMISSIONS.get(id(spec))
    if result is None or result['reference']() is not spec:
        return None
    if result['pid'] != os.getpid():
        raise ReliabilityError('cross-process specification admission refused')
    return result


def require_census(admission, manifest, reuse_admission):
    """Fresh exact wire/provenance authentication; no public-accounting replay."""
    from . import native_census as c
    from .teacher_pilot import RetainedNativeCensus, _read_pinned_document
    from outputs.reliability_distillation import reuse_verified_census_metadata as reuse
    if (type(admission) is not RetainedNativeCensus or type(reuse_admission) is not dict
            or admission.context.manifest != manifest or admission.context.execution_phase != 'native_cpu'):
        raise ReliabilityError('explicit reviewed native census reuse admission required')
    if hashlib.sha256(Path(reuse.__file__).read_bytes()).hexdigest() != REUSE_ADAPTER_SHA256:
        raise ReliabilityError('reviewed census reuse implementation conflict')
    context = admission.context
    key = n.canonical_digest(_native_key(admission))
    pins = source_pins()
    previous = _CENSUS_INPUTS.get(id(context))
    if previous is not None and previous[0]() is context and previous[1] == os.getpid():
        if previous[2:] != (key, pins):
            raise ReliabilityError('native census input/source drift')
    else:
        c.validate_inputs(context)
        if key != n.canonical_digest(_native_key(admission)) or pins != source_pins():
            raise ReliabilityError('native census changed during validation')
        ident = id(context)
        def discard(reference):
            if _CENSUS_INPUTS.get(ident, (None,))[0] is reference:
                _CENSUS_INPUTS.pop(ident, None)
        _CENSUS_INPUTS[ident] = (weakref.ref(context, discard), os.getpid(), key, pins)
    # This accepted adapter requires actual reviewed planned-stage receipts,
    # complete fresh private wire identity, source/runtime pins and no refusal.
    report = reuse.authenticate(context, admission.root, reuse_admission)
    _read_pinned_document(admission.root/'completion.json', admission.completion_sha256,
                         min(METADATA_BYTES, context.resources['max_evidence_bytes']))
    fixed = dict(outcome='COMPLETE_SUPPORT_MET', technical_complete=True,
        scientific_support_met=True, valid_scientific_publication=True, real_census_gate='PASS',
        execution_phase='native_cpu', input_id=n.canonical_digest(context.binding()),
        census_id=context.census_id, manifest_id=manifest.manifest_id)
    if type(report) is not dict or any(type(report.get(k)) is not type(v) or report[k] != v
                                       for k,v in fixed.items()):
        raise ReliabilityError('actual complete native census support required')
    return report


def _private_hash(path, maximum):
    from .native_assets import path_identity
    before = path_identity(path)
    fields = ('st_dev', 'st_ino', 'st_size', 'st_mtime_ns', 'st_ctime_ns', 'st_mode', 'st_uid', 'st_nlink')
    identity = lambda value:tuple(getattr(value, name) for name in fields)
    if (before.st_uid != os.getuid() or before.st_nlink != 1 or before.st_mode & 0o077
            or before.st_size <= 0 or before.st_size > maximum):
        raise ReliabilityError('bounded private one-link metadata required')
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        opened = os.fstat(fd)
        if identity(opened) != identity(before):
            raise ReliabilityError('metadata descriptor conflict')
        digest = hashlib.sha256()
        remaining = before.st_size
        while remaining:
            data = os.read(fd, min(65536, remaining))
            if not data:
                raise ReliabilityError('metadata truncated')
            digest.update(data); remaining -= len(data)
        if (os.read(fd, 1) or identity(os.fstat(fd)) != identity(before)
                or identity(path_identity(path)) != identity(before)):
            raise ReliabilityError('metadata changed during read')
        return digest.hexdigest(), identity(before)
    finally:
        os.close(fd)


class _WireSnapshot:
    """Fresh raw identity only; this is NEVER positive semantic admission."""
    def __init__(self, pins, maximum, aggregate_maximum, namespace=None):
        self.pins, self.maximum, self.aggregate_maximum = pins, maximum, aggregate_maximum
        self.namespace = namespace

    @classmethod
    def capture_paths(cls, paths, *, maximum, aggregate_maximum):
        if (type(maximum) is not int or type(aggregate_maximum) is not int
                or not 0 < maximum <= METADATA_BYTES or aggregate_maximum <= 0):
            raise ReliabilityError('finite metadata bounds required')
        pins = {}
        total = 0
        for path in sorted(set(paths), key=str):
            before = path.stat(follow_symlinks=False)
            total += before.st_size
            if total > aggregate_maximum:
                raise ReliabilityError('aggregate metadata bound exceeded')
            pins[path] = _private_hash(path, maximum)
        return cls(pins, maximum, aggregate_maximum)

    @classmethod
    def capture(cls, root, *, maximum, aggregate_maximum):
        from .native_admission import private_directory
        with private_directory(root):
            paths = tuple(root.iterdir())
            result = cls.capture_paths(paths, maximum=maximum, aggregate_maximum=aggregate_maximum)
            result.namespace = (root, tuple(sorted(path.name for path in paths)))
        return result

    def verify(self):
        from .native_admission import private_directory
        if self.namespace is not None:
            root, names = self.namespace
            with private_directory(root):
                if tuple(sorted(path.name for path in root.iterdir())) != names:
                    raise ReliabilityError('private metadata membership drift')
        total = 0
        for path, expected in self.pins.items():
            try:
                before = path.stat(follow_symlinks=False)
                total += before.st_size
                if total > self.aggregate_maximum or _private_hash(path, self.maximum) != expected:
                    raise ReliabilityError('private metadata identity drift')
            except OSError:
                raise ReliabilityError('private metadata unavailable') from None
