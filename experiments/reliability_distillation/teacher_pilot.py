"""Finite generated teacher capture with an independent POSIX child controller.

No CLI/auto-launch and no native-admission shortcut. Actual census, assets and
measured GPU resources require Main's later admitted joins; syntactic IDs and
generated support cannot open that boundary. Failed slots are never retried.
"""
from collections import Counter
from dataclasses import asdict, dataclass, replace
from datetime import datetime, timezone
import fcntl
import hashlib
import json
import math
import multiprocessing
import os
from pathlib import Path
import shutil
import stat
import sys
import time
import uuid
import numpy as np

from leaflab.reliability import native_contracts as n
from leaflab.reliability.contracts import ReliabilityError
from . import census, specialist
from .native_admission import immutable_json, private_directory, read_document, encode
from .qwen_teacher_scoring import (MODEL_ID, REVISION, PROMPT_ID, SCORING_ID,
    SequenceScore, ViewScore, ScoringFailure, validate_recipe)
from .teacher import TeacherSlot, teacher_targets
from .teacher_pixels import RGBView, RECIPE_ID, VIEWS, prepare_teacher_views, rgb_digest

CATEGORIES = ('pcb1', 'candle', 'cashew')
HARD_STOPS = frozenset(('identity', 'pixels', 'oom', 'deadline', 'retention'))


@dataclass(frozen=True)
class RetainedNativeCensus:
    """Main-supplied exact retained inputs, completion and teacher release pins.

    This record is a join request, NOT self-issued permission. The existing
    census validator and retained-accounting reader still authenticate it.
    """
    context: object
    root: Path
    completion_sha256: str
    release_path: Path
    release_sha256: str

    def __post_init__(self):
        from .native_census import CensusInputs
        if type(self.context) is not CensusInputs:
            raise ReliabilityError('actual typed native census inputs required')
        for path in (self.root, self.release_path):
            if not isinstance(path, Path) or not path.is_absolute() or '..' in path.parts:
                raise ReliabilityError('absolute retained native evidence locations required')
        n._hex(self.completion_sha256)
        n._hex(self.release_sha256)


def _read_pinned_document(path, sha, max_bytes):
    from .native_assets import path_identity, verified_file
    st = path_identity(path)
    if st.st_nlink != 1 or st.st_mode & 0o077:
        raise ReliabilityError('private one-link admission evidence required')
    with verified_file(path, sha, st.st_size, max_bytes) as stream:
        try: document = n.parse_document(stream.read().decode('utf-8'))
        except UnicodeError: raise ReliabilityError('invalid native admission encoding') from None
    return document


def _load_native_census(admission, manifest):
    from . import native_census as nc
    if type(admission) is not RetainedNativeCensus:
        raise ReliabilityError('retained native census joins required')
    replace(admission)
    context = nc.validate_inputs(admission.context)
    if context.execution_phase != 'native_cpu' or context.manifest != manifest:
        raise ReliabilityError('actual completed native census and exact manifest required')
    _read_pinned_document(admission.root/'completion.json', admission.completion_sha256,
                          context.resources['max_evidence_bytes'])
    # This public reader validates ALL retained profile/query/operation/digest
    # joins and exact completion. It never loads/rescores the specialist.
    report = nc.retained_accounting(context, admission.root)
    fixed = dict(outcome='COMPLETE_SUPPORT_MET', technical_complete=True,
        scientific_support_met=True, valid_scientific_publication=True, real_census_gate='PASS',
        execution_phase='native_cpu', input_id=n.canonical_digest(context.binding()),
        census_id=context.census_id, manifest_id=manifest.manifest_id)
    if (type(report) is not dict or any(type(report.get(k)) is not type(v) or report[k] != v
                                       for k,v in fixed.items())):
        raise ReliabilityError('actual complete native census support required')
    return report


def _catalog_document(catalog):
    return dict(manifest_id=catalog.manifest_id, profile_id=catalog.profile_id,
                entries=[n.to_document(e) for e in catalog.entries])


def _validate_native_release(admission, manifest, catalogs, model, recipe, limits):
    from leaflab.reliability.contracts import identifier
    fields = {'schema_version', 'record_id', 'review_record_id', 'phase', 'census_completion_sha256',
        'manifest_id', 'model_receipt_digest', 'runtime_recipe_id', 'limits_sha256', 'bank_catalog_digests',
        'model_acquisition_record_id', 'model_rights_record_id', 'runtime_environment_record_id',
        'view_limit', 'forward_limit', 'load_limit'}
    doc = _read_pinned_document(admission.release_path, admission.release_sha256, 1048576)
    if type(doc) is not dict or set(doc) != fields:
        raise ReliabilityError('closed pinned teacher pilot release required')
    for key in ('record_id', 'review_record_id', 'model_acquisition_record_id', 'model_rights_record_id',
                'runtime_environment_record_id'):
        identifier(doc[key])
    expected = dict(schema_version=1, phase='teacher-pilot',
        census_completion_sha256=admission.completion_sha256, manifest_id=manifest.manifest_id,
        model_receipt_digest=model['receipt_digest'], runtime_recipe_id=n.canonical_digest(recipe),
        limits_sha256=n.canonical_digest(limits.document()),
        bank_catalog_digests={category:n.canonical_digest(_catalog_document(c)) for category,c in catalogs.items()},
        runtime_environment_record_id=recipe['environment_record_id'], view_limit=252, forward_limit=504, load_limit=1)
    if any(type(doc[k]) is not type(v) or doc[k] != v for k,v in expected.items()):
        raise ReliabilityError('native teacher release/input/resource conflict')
    return doc


def _join_retained_native(admission, report, profiles, observations):
    from . import native_census as nc
    context = admission.context
    if set(profiles) != {s.profile_id for s in context.specs}:
        raise ReliabilityError('exact retained native profiles required')
    reader = nc.NativeOperations()
    for spec, authority in zip(context.specs, context.authorities):
        doc = read_document(admission.root, 'profile-'+spec.category+'.json')
        # Public profile resume path is decoding/validation only; resume must
        # NEVER be None here (that would build/load a bank).
        result = reader.profile(context, spec, authority, admission.root, resume=doc)
        if profiles[spec.profile_id] != (spec, result.profile):
            raise ReliabilityError('provided native profile differs from retained evidence')
    expected = {t['observation_id']:t for t in report['terminals']}
    if set(observations) != set(expected) or None in expected:
        raise ReliabilityError('exact successful native observation membership required')
    for oid, terminal in expected.items():
        name = 'query-'+hashlib.sha256(terminal['sample_id'].encode()).hexdigest()+'.json'
        doc = read_document(admission.root, name)
        if (doc['terminal'] != terminal or doc['observation'] != n.to_document(observations[oid])
                or n.observation_id(observations[oid]) != oid):
            raise ReliabilityError('provided native observation differs from retained evidence')


@dataclass(frozen=True)
class PilotLimits:
    wall_seconds: float
    ram_bytes: int
    vram_bytes: int
    output_bytes: int
    log_bytes: int
    free_reserve_bytes: int
    poll_seconds: float

    def __post_init__(self):
        for key in ('wall_seconds', 'poll_seconds'):
            value = getattr(self, key)
            if type(value) is not float or not math.isfinite(value) or value <= 0:
                raise ReliabilityError('explicit finite time limits required')
        if self.poll_seconds > min(1., self.wall_seconds):
            raise ReliabilityError('bounded monitor interval required')
        for key in ('ram_bytes', 'vram_bytes', 'output_bytes', 'log_bytes', 'free_reserve_bytes'):
            value = getattr(self, key)
            if type(value) is not int or value <= 0:
                raise ReliabilityError('explicit positive resource limits required')

    def document(self):
        return {k:getattr(self, k) for k in self.__dataclass_fields__}


@dataclass(frozen=True)
class PilotSpec:
    """Canonical binding plus typed context; rebuilt before creating any output."""
    binding_json: str
    context: tuple
    limits: PilotLimits
    panel_rows: tuple
    repeat_ids: tuple

    @property
    def document(self):
        return n.parse_document(self.binding_json)

    @property
    def pilot_id(self):
        return n.canonical_digest(self.document)

    @property
    def generated(self):
        return self.document['generated']

    @property
    def slots(self):
        return tuple(dict(slot_id=n.canonical_digest(dict(pilot_id=self.pilot_id, sample_id=sample,
            view=view, repeat_id=repeat)), sample_id=sample, view=view, repeat_id=repeat)
            for sample, view, repeat in self.document['schedule'])


def _component_order(component):
    return hashlib.sha256(('teacher-pilot-v1|17|'+component).encode()).hexdigest(), component


def _panel(manifest):
    groups = {}
    for row in manifest.rows:
        if row.role in ('fit', 'tune') and row.category in CATEGORIES:
            groups.setdefault(row.component_id, []).append(row)
    selected, counts, accepted = [], Counter(), []
    for component in sorted(groups, key=_component_order):
        members = sorted(groups[component], key=lambda r:r.sample_id)
        addition = Counter((r.category, r.label) for r in members)
        if all(counts[k]+amount <= 10 for k, amount in addition.items()):
            selected.extend(members)
            accepted.append(members[0].sample_id)
            counts.update(addition)
    if (any(counts[(c, label)] != 10 for c in CATEGORIES for label in (0, 1))
            or len(selected) != 60 or len(accepted) < 12):
        raise ReliabilityError('exact whole-component panel support unavailable')
    return tuple(selected), tuple(accepted[:12])


def build_pilot_spec(manifest, admitted_census, profiles, observations, bank_catalogs,
                     model_receipt, runtime_recipe, limits):
    """Generated source QA only. Real census admission is NOT inferred here.

    profiles maps profile_id -> (ProfileSpec, compiled Profile); admitted_census
    carries the complete typed report AND terminals. Recompute that report from
    loaded observations instead of accepting claimed minima or receipt IDs.
    """
    if type(limits) is not PilotLimits:
        raise ReliabilityError('explicit reviewed limits required')
    replace(limits)
    runtime_recipe = validate_recipe(runtime_recipe)
    generated = runtime_recipe['generated']
    if (type(manifest) is not n.RoleManifest
            or any(type(x) is not dict for x in (profiles, observations, bank_catalogs))):
        raise ReliabilityError('complete typed census and profile context required')
    n.validate_role_manifest(n.to_document(manifest))
    if not all(type(v) is tuple and len(v) == 2 for v in profiles.values()):
        raise ReliabilityError('profile specification and compiled profile required')
    specs = tuple(sorted((v[0] for v in profiles.values()), key=lambda s:s.category))
    native_binding = None
    if generated:
        if (type(admitted_census) is not dict or set(admitted_census) != {'report', 'terminals'}
                or type(admitted_census['report']) is not census.CensusReport or model_receipt != {
                    'generated':True, 'receipt_digest':runtime_recipe['model_receipt_digest']}):
            raise ReliabilityError('complete generated census and injected model receipt required')
        report = admitted_census['report']
        rebuilt = census.census(manifest, specs, admitted_census['terminals'],
            profiles={k:v[1] for k,v in profiles.items()}, observations=observations, census_id=report.census_id)
        if report.to_dict() != rebuilt.to_dict() or not rebuilt.support_met:
            raise ReliabilityError('complete generated support required; not native admission')
        report_document = report.to_dict()
    else:
        from .qwen_teacher_scoring import _verify_snapshot
        report_document = _load_native_census(admitted_census, manifest)
        _join_retained_native(admitted_census, report_document, profiles, observations)
        release = _validate_native_release(admitted_census, manifest, bank_catalogs,
                                           model_receipt, runtime_recipe, limits)
        if model_receipt.get('receipt_digest') != runtime_recipe['model_receipt_digest']:
            raise ReliabilityError('native model/runtime receipt conflict')
        _verify_snapshot(model_receipt)
        native_binding = dict(census_completion_sha256=admitted_census.completion_sha256,
            census_inputs_sha256=n.canonical_digest(admitted_census.context.binding()),
            pilot_release_sha256=admitted_census.release_sha256, pilot_release=release)
    panel, repeats = _panel(manifest)
    by_sample = {env.frame.sample_id:env for env in observations.values()}
    if len(by_sample) != len(observations):
        raise ReliabilityError('duplicate observation sample')
    reference_bindings, query_bindings = {}, {}
    used_profiles = {}
    for row in panel:
        env = by_sample.get(row.sample_id)
        if env is None or env.profile_id not in profiles:
            raise ReliabilityError('selected original observation missing')
        spec, profile = profiles[env.profile_id]
        query = n.validate_observation(n.to_document(env), manifest=manifest, spec=spec, profile=profile)
        catalog = bank_catalogs.get(row.category)
        selected = specialist.retrieve_normal(row, query, catalog, manifest=manifest, spec=spec, profile=profile)
        if selected.status != 'ok':
            raise ReliabilityError('frozen normal reference unavailable')
        reference = next(e for e in catalog.entries if e.frame.sample_id == selected.sample_id)
        reference_bindings[row.sample_id] = dict(sample_id=selected.sample_id,
            observation_id=selected.observation_id, frame_id=n.canonical_digest(n.to_document(reference.frame)),
            source_sha256=reference.frame.content_sha256)
        query_bindings[row.sample_id] = dict(observation_id=n.observation_id(query),
            frame_id=n.canonical_digest(n.to_document(query.frame)), source_sha256=query.frame.content_sha256,
            geometry_id=n.canonical_digest(n.to_document(query.geometry)), profile_id=spec.profile_id)
        used_profiles[spec.profile_id] = n.canonical_digest(dict(spec=n.to_document(spec),
                                                               profile=asdict(profile)))
    schedule = [[r.sample_id, view, 0] for r in panel for view in VIEWS]
    schedule += [[sample, 'original', 1] for sample in repeats]
    source_root = Path(__file__).parent
    source_names = ('teacher_pixels.py', 'qwen_teacher_scoring.py', 'teacher_pilot.py')
    implementation = {name:hashlib.sha256((source_root/name).read_bytes()).hexdigest()
                      for name in source_names}
    binding = dict(schema_version=1, generated=generated, manifest_id=manifest.manifest_id,
        census_digest=n.canonical_digest(report_document), profile_digests=used_profiles,
        panel_rows=[n.to_document(r) for r in panel], repeat_ids=list(repeats), schedule=schedule,
        reference_bindings=reference_bindings, query_bindings=query_bindings,
        model_receipt_digest=model_receipt['receipt_digest'], model_id=MODEL_ID, revision=REVISION,
        model_receipt={k:v for k,v in model_receipt.items() if k != 'path'}, runtime_recipe=runtime_recipe,
        scoring_recipe_id=SCORING_ID, prompt_id=PROMPT_ID, pixel_recipe_id=RECIPE_ID,
        runtime_recipe_id=n.canonical_digest(runtime_recipe), limits=limits.document(),
        selection_ids=list(repeats), producer_kind='generated-child' if generated else 'native-child',
        native_admission=native_binding,
        implementation_sha256s=implementation,
        environment=dict(python=sys.version, numpy=np.__version__, platform=sys.platform))
    context = (manifest, admitted_census, dict(profiles), dict(observations), dict(bank_catalogs),
               dict(model_receipt), dict(runtime_recipe))
    return PilotSpec(encode(binding).decode(), context, limits, panel, repeats)


def _validate_spec(spec):
    if type(spec) is not PilotSpec:
        raise ReliabilityError('built teacher pilot specification required')
    fresh = build_pilot_spec(*spec.context, spec.limits)
    if (fresh.binding_json != spec.binding_json or fresh.panel_rows != spec.panel_rows
            or fresh.repeat_ids != spec.repeat_ids):
        raise ReliabilityError('pilot context identity conflict')


def _write_bytes(root, name, data):
    """No-clobber, fsynced publication; never overwrite or repair retained bytes."""
    if type(name) is not str or '/' in name or name in ('', '.', '..') or type(data) is not bytes:
        raise ReliabilityError('simple private byte evidence required')
    with private_directory(root, create=True) as directory:
        try:
            fd = os.open(name, os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC, dir_fd=directory)
        except FileNotFoundError:
            fd = None
        if fd is not None:
            with os.fdopen(fd, 'rb') as stream:
                st = os.fstat(stream.fileno())
                if (not stat.S_ISREG(st.st_mode) or st.st_nlink != 1 or st.st_mode & 0o077
                        or stream.read() != data):
                    raise ReliabilityError('retained private bytes conflict')
            return
        temp = '.pending-'+uuid.uuid4().hex
        try:
            fd = os.open(temp, os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW|os.O_CLOEXEC,
                         0o600, dir_fd=directory)
            with os.fdopen(fd, 'wb') as stream:
                stream.write(data)
                stream.flush()
                os.fsync(stream.fileno())
            os.link(temp, name, src_dir_fd=directory, dst_dir_fd=directory, follow_symlinks=False)
            os.unlink(temp, dir_fd=directory)
            os.fsync(directory)
        except OSError:
            raise ReliabilityError('byte retention incomplete') from None
        finally:
            try: os.unlink(temp, dir_fd=directory)
            except FileNotFoundError: pass


def _inventory(root, *, monitoring=False):
    """Descriptor-relative private tree; temporary entries are not final evidence."""
    result = {}
    def visit(fd, prefix):
        for name in sorted(os.listdir(fd)):
            if monitoring and name.startswith('.pending-'):
                continue
            st = os.stat(name, dir_fd=fd, follow_symlinks=False)
            relative = prefix+name
            if stat.S_ISDIR(st.st_mode) and not st.st_mode & 0o077:
                child = os.open(name, os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW|os.O_CLOEXEC, dir_fd=fd)
                try: visit(child, relative+'/')
                finally: os.close(child)
            elif (stat.S_ISREG(st.st_mode) and st.st_nlink in ((1, 2) if monitoring else (1,))
                    and not st.st_mode & 0o077):
                # During atomic link publication a final can briefly have two
                # links. Monitor only sizes; final authentication requires one.
                if monitoring:
                    result[relative] = dict(sha256=None, bytes=st.st_size)
                    continue
                file = os.open(name, os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC, dir_fd=fd)
                try:
                    opened = os.fstat(file)
                    if (opened.st_dev, opened.st_ino) != (st.st_dev, st.st_ino):
                        raise ReliabilityError('evidence inode substitution')
                    data = bytearray()
                    for chunk in iter(lambda:os.read(file, 65536), b''): data.extend(chunk)
                    after = os.fstat(file)
                    if ((after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns)
                            != (opened.st_dev, opened.st_ino, opened.st_size, opened.st_mtime_ns, opened.st_ctime_ns)):
                        raise ReliabilityError('evidence changed while reading')
                    result[relative] = dict(sha256=hashlib.sha256(data).hexdigest(), bytes=len(data))
                finally: os.close(file)
            else:
                raise ReliabilityError('unsafe retained evidence')
    with private_directory(root) as fd: visit(fd, '')
    return result


def _slot_binding(spec, slot):
    document = spec.document
    row = next(r for r in spec.panel_rows if r.sample_id == slot['sample_id'])
    return dict(schema_version=1, pilot_id=spec.pilot_id, **slot,
        component_id=row.component_id, role=row.role, category=row.category,
        reference=document['reference_bindings'][row.sample_id],
        query=document['query_bindings'][row.sample_id], census_digest=document['census_digest'],
        profile_digest=document['profile_digests'][document['query_bindings'][row.sample_id]['profile_id']],
        model_id=MODEL_ID, revision=REVISION, model_receipt_digest=document['model_receipt_digest'],
        prompt_id=PROMPT_ID, scoring_recipe_id=SCORING_ID, pixel_recipe_id=RECIPE_ID,
        runtime_recipe_id=document['runtime_recipe_id'])


def _score_document(score):
    return dict(normal=asdict(score.normal), anomalous=asdict(score.anomalous),
        q=score.q, prompt_id=score.prompt_id, model_id=score.model_id, revision=score.revision,
        reference_sha256=score.reference_sha256, query_sha256=score.query_sha256,
        context_tokens=list(score.context_tokens), image_grid=[list(g) for g in score.image_grid],
        image_tokens=score.image_tokens, forward_attempts=score.forward_attempts,
        forward_completions=score.forward_completions)


def _decode_score(doc):
    fields = set(ViewScore.__dataclass_fields__)
    if type(doc) is not dict or set(doc) != fields:
        raise ReliabilityError('closed view score required')
    data = dict(doc)
    for candidate in ('normal', 'anomalous'):
        d = doc[candidate]
        if type(d) is not dict or set(d) != set(SequenceScore.__dataclass_fields__):
            raise ReliabilityError('closed sequence score required')
        data[candidate] = SequenceScore(d['candidate'], tuple(d['token_ids']),
            tuple(d['scored_positions']), tuple(d['token_logprobs']), d['mean_logprob'])
    data['context_tokens'] = tuple(doc['context_tokens'])
    data['image_grid'] = tuple(tuple(g) for g in doc['image_grid'])
    return ViewScore(**data)


def _worker(spec, root, source_rgb, teacher_factory, cancel):
    """Single producer. Parent controls termination; no retry after any entry."""
    teacher, stop_code = None, None
    try:
        immutable_json(root, 'load-start.json', dict(pilot_id=spec.pilot_id, load_attempts=1))
        teacher = teacher_factory()
        teacher.load(admitted_snapshot=spec.context[5], runtime_recipe=spec.context[6])
        immutable_json(root, 'load-complete.json', dict(pilot_id=spec.pilot_id, loaded=True))
        observations = {o.frame.sample_id:o for o in spec.context[3].values()}
        bank = {o.frame.sample_id:o for c in spec.context[4].values() for o in c.entries}
        for slot in spec.slots:
            if cancel.is_set():
                stop_code = 'deadline'
                break
            start = time.monotonic()
            binding = _slot_binding(spec, slot)
            immutable_json(root/'starts', slot['slot_id']+'.json', binding)
            attempts, completions, candidate_index = 0, 0, 0
            score, query, reference, failure = None, None, None, None
            def on_forward(phase, candidate):
                nonlocal attempts, completions, candidate_index
                if phase == 'attempt':
                    if cancel.is_set(): raise ScoringFailure('deadline')
                    if (candidate_index >= 2 or attempts >= 2
                            or candidate != ('normal', 'anomalous')[candidate_index]):
                        raise ScoringFailure('identity')
                    attempts += 1
                elif phase == 'complete':
                    if candidate != ('normal', 'anomalous')[candidate_index] or completions != attempts-1:
                        raise ScoringFailure('identity')
                    completions += 1
                    candidate_index += 1
                else:
                    raise ScoringFailure('identity')
                immutable_json(root/'forwards', f'{slot["slot_id"]}-{attempts}-{phase}.json',
                    dict(slot_id=slot['slot_id'], phase=phase, candidate=candidate,
                         attempts=attempts, completions=completions))
            try:
                env = observations[slot['sample_id']]
                query = prepare_teacher_views(source_rgb(env.frame.sample_id, binding['query']['frame_id']),
                    frame=env.frame, observation=env)[VIEWS.index(slot['view'])]
                ref = bank[binding['reference']['sample_id']]
                reference = prepare_teacher_views(source_rgb(ref.frame.sample_id, binding['reference']['frame_id']),
                    frame=ref.frame, observation=ref)[0]
                reference = replace(reference, view='reference')
                if slot['sample_id'] in spec.repeat_ids and slot['repeat_id'] == 0:
                    for view in (query, reference):
                        _write_bytes(root/'pixels', view.rgb_bytes_sha256+'.rgb', view.rgb_bytes)
                        immutable_json(root/'pixel-metadata', view.sample_id+'-'+view.view+'.json', view.metadata())
                score = teacher.score(reference, query, on_forward=on_forward)
                if type(score) is not ViewScore:
                    raise ScoringFailure('identity')
                replace(score)
                if (score.reference_sha256 != reference.rgb_bytes_sha256
                        or score.query_sha256 != query.rgb_bytes_sha256
                        or (attempts, completions) != (2, 2)):
                    raise ScoringFailure('identity')
            except ScoringFailure as error:
                failure = error.code
            except ReliabilityError:
                failure = 'identity'
            except Exception:
                failure = 'runtime'
            status = 'valid' if failure is None else 'cancelled' if failure == 'deadline' else 'failed'
            terminal = dict(binding, status=status,
                failure_code=failure, scores=_score_document(score) if failure is None else None,
                q=score.q if failure is None else None,
                reference_pixels=reference.metadata() if reference is not None else None,
                query_pixels=query.metadata() if query is not None else None,
                forward_attempts=attempts, forward_completions=completions,
                elapsed_seconds=float(time.monotonic()-start))
            immutable_json(root/'terminals', slot['slot_id']+'.json', terminal)
            if failure in HARD_STOPS:
                stop_code = failure
                break
    except Exception:
        stop_code = 'retention' if (root/'load-complete.json').exists() else 'runtime'
    finally:
        if teacher is not None:
            try: teacher.close()
            except Exception: stop_code = 'runtime'
    # If this publication fails, parent records missing producer completion.
    immutable_json(root, 'producer.json', dict(pilot_id=spec.pilot_id, stop_code=stop_code, closed=True))


@dataclass(frozen=True)
class PilotReceipt:
    root: Path
    receipt_json: str

    @property
    def document(self):
        return n.parse_document(self.receipt_json)


@dataclass(frozen=True)
class BackupReceipt:
    root: Path
    receipt_json: str

    @property
    def document(self):
        return n.parse_document(self.receipt_json)


def _records(spec, root):
    """Reconstruct states and count durable forwards, including interrupted slots."""
    states, targets, attempts, completions, valid = [], [], 0, 0, 0
    main = {}
    known = {s['slot_id'] for s in spec.slots}
    for directory in ('starts', 'terminals'):
        if (root/directory).exists() and any(name[:-5] not in known or not name.endswith('.json')
                                          for name in os.listdir(root/directory)):
            raise ReliabilityError('extra pilot slot evidence')
    for slot in spec.slots:
        sid = slot['slot_id']
        start_path, terminal_path = root/'starts'/(sid+'.json'), root/'terminals'/(sid+'.json')
        status, qvalue = 'not_attempted', None
        expected = _slot_binding(spec, slot)
        if terminal_path.exists() and not start_path.exists():
            raise ReliabilityError('terminal without start')
        if start_path.exists():
            if read_document(root/'starts', sid+'.json') != expected:
                raise ReliabilityError('retained start identity mismatch')
            status = 'interrupted'
            a, c = 0, 0
            for index, candidate in enumerate(('normal', 'anomalous'), start=1):
                for phase in ('attempt', 'complete'):
                    name = f'{sid}-{index}-{phase}.json'
                    if (root/'forwards'/name).exists():
                        if phase == 'attempt':
                            if c != a: raise ReliabilityError('forward after incomplete candidate')
                            a += 1
                        else:
                            if a != c+1: raise ReliabilityError('completion without attempt')
                            c += 1
                        if read_document(root/'forwards', name) != dict(slot_id=sid, phase=phase,
                                candidate=candidate, attempts=a, completions=c):
                            raise ReliabilityError('forward evidence mismatch')
            attempts += a
            completions += c
            if terminal_path.exists():
                d = read_document(root/'terminals', sid+'.json')
                extra = {'status', 'failure_code', 'scores', 'q', 'reference_pixels', 'query_pixels',
                         'forward_attempts', 'forward_completions', 'elapsed_seconds'}
                if type(d) is not dict or set(d) != set(expected)|extra or any(d[k] != v for k,v in expected.items()):
                    raise ReliabilityError('retained terminal identity mismatch')
                if (type(d['elapsed_seconds']) is not float or not math.isfinite(d['elapsed_seconds'])
                        or d['elapsed_seconds'] < 0 or d['forward_attempts'] != a or d['forward_completions'] != c):
                    raise ReliabilityError('terminal accounting mismatch')
                status = d['status']
                if status == 'valid':
                    score = _decode_score(d['scores'])
                    ref, query = d['reference_pixels'], d['query_pixels']
                    if (d['failure_code'] is not None or d['q'] != score.q or (a, c) != (2, 2)
                            or type(ref) is not dict or type(query) is not dict
                            or ref['sample_id'] != expected['reference']['sample_id'] or ref['view'] != 'reference'
                            or query['sample_id'] != slot['sample_id'] or query['view'] != slot['view']
                            or query['frame_id'] != expected['query']['frame_id']
                            or query['geometry_id'] != expected['query']['geometry_id']
                            or ref['frame_id'] != expected['reference']['frame_id']
                            or ref['rgb_bytes_sha256'] != score.reference_sha256
                            or query['rgb_bytes_sha256'] != score.query_sha256):
                        raise ReliabilityError('retained score pixel identity mismatch')
                    qvalue = score.q
                    valid += 1
                elif (status not in ('failed', 'unavailable', 'cancelled')
                        or d['failure_code'] not in HARD_STOPS|{'tokens', 'nonfinite', 'runtime'}
                        or d['scores'] is not None or d['q'] is not None):
                    raise ReliabilityError('invalid retained failure')
        states.append(dict(slot, status=status))
        if slot['repeat_id'] == 0:
            main.setdefault(slot['sample_id'], []).append(TeacherSlot(slot['view'],
                'valid' if status == 'valid' else 'unavailable', qvalue))
    for sample in (r.sample_id for r in spec.panel_rows):
        vector = teacher_targets(main[sample])
        targets.append(dict(sample_id=sample, values=list(vector.values), valid=list(vector.valid)))
    complete = sum(all(s.status == 'valid' for s in group) for group in main.values())
    if attempts > 504 or completions > attempts or valid > 252:
        raise ReliabilityError('pilot accounting ceiling exceeded')
    return dict(slots=states, targets=targets, complete_originals=complete, valid_views=valid,
        entered_views=sum(s['status'] != 'not_attempted' for s in states),
        forward_attempts=attempts, forward_completions=completions)


def _authenticate(receipt):
    if type(receipt) is not PilotReceipt:
        raise ReliabilityError('retained pilot receipt required')
    doc = receipt.document
    if read_document(receipt.root, 'receipt.json') != doc:
        raise ReliabilityError('receipt content identity mismatch')
    inventory = _inventory(receipt.root)
    inventory.pop('receipt.json', None)
    if inventory != doc['inventory']:
        raise ReliabilityError('retained pilot inventory mismatch')
    if doc['process']['reaped'] is not True:
        raise ReliabilityError('terminal producer reaping required')


def _progress(root):
    result = dict(slot_id=None, candidate=None, forward_attempts=0, forward_completions=0)
    directory = root/'forwards'
    if not directory.exists(): return result
    names = [name for name in os.listdir(directory) if name.endswith('.json')]
    result['forward_attempts'] = sum(name.endswith('-attempt.json') for name in names)
    result['forward_completions'] = sum(name.endswith('-complete.json') for name in names)
    if names:
        latest = max(names, key=lambda name:(directory/name).stat().st_mtime_ns)
        record = read_document(directory, latest)
        result.update(slot_id=record['slot_id'], candidate=record['candidate'])
    return result


def _native_source(spec):
    """Use A's admitted decoder/receipt/authority boundary, not guessed paths."""
    from .native_assets import prepare_native_rgb
    context = spec.context[1].context
    rows = {r.sample_id:r for r in context.manifest.rows}
    bindings = {s.category:(s,a) for s,a in zip(context.specs, context.authorities)}
    def pixels(sample_id, frame_id):
        row = rows[sample_id]
        profile, authority = bindings[row.category]
        path, receipt = context.assets[sample_id]
        prepared = prepare_native_rgb(path, receipt, row=row, spec=profile, authority=authority)
        if prepared.frame_id != frame_id:
            raise ReliabilityError('native visible RGB differs from retained original frame')
        return prepared.rgb.tobytes()
    return pixels


def _native_resources(progress, limits):
    """Dormant Linux-only independent sampler; never used by generated QA.

    RAM sums parent+child RSS (shared pages may be double-counted); VRAM is whole
    device usage, not claimed per-model attribution. Both are conservative caps.
    """
    import subprocess
    failed = False
    try:
        if sys.platform != 'linux': raise ValueError('Linux sampler required')
        result = subprocess.run(['nvidia-smi', '--query-gpu=memory.total,memory.used',
            '--format=csv,noheader,nounits', '-i', '0'], capture_output=True,
            timeout=min(1., limits.wall_seconds), check=False)
        if result.returncode != 0 or len(result.stdout) > 256: raise ValueError('sampler failure')
        parts = result.stdout.decode('ascii').strip().split(',')
        if len(parts) != 2 or any(not p.strip().isdigit() for p in parts): raise ValueError('sampler shape')
        total, used = (int(p.strip())*1024**2 for p in parts)
        if not 0 <= used <= total or total < limits.vram_bytes: raise ValueError('physical GPU bound')
        rss = 0
        for pid in (os.getpid(), progress['pid']):
            if pid is None: continue
            try:
                fields = Path('/proc', str(pid), 'statm').read_text().split()
                rss += int(fields[1])*os.sysconf('SC_PAGE_SIZE')
            except FileNotFoundError:
                if pid == os.getpid(): raise
                # Producer can exit between is_alive and sampling; exit/reap is
                # recorded independently, and missing RSS is not a success grant.
        sample = dict(rss_bytes=rss, vram_bytes=used, method='procfs-rss-sum-device-vram-nvidia-smi-v1')
    except Exception:
        failed = True
    if failed: raise ReliabilityError('independent native resource sampler unavailable') from None
    return sample


def _require_terminal_room(spec, root, *, additional=0, log_size=0, process=None):
    """Reserve exact final bytes after reap; sampled child use is not a hard cap.

    No deletion/repair when exceeded. Refusal preserves partial evidence and
    never publishes or reuses a successful receipt outside the reviewed limits.
    """
    retained = sum(value['bytes'] for value in _inventory(root).values())
    if (retained + additional > spec.limits.output_bytes
            or log_size > spec.limits.log_bytes
            or shutil.disk_usage(root).free < spec.limits.free_reserve_bytes + additional):
        error = ReliabilityError('terminal retention limit; preserve reaped partial root, no retry')
        error.stop_code = 'retention'
        error.technical_status = 'technical_incomplete'
        error.process = process
        raise error


def collect_pilot(spec, *, capture_root, source_rgb, teacher_factory, observer, stop_signal):
    """One forked generated child, independent finite monitor, no rerun grant.

    observer(progress) -> exact rss_bytes/vram_bytes/method. Generated sampler
    values never claim measured native GPU resources. No inherited model is used:
    teacher_factory constructs/loads exactly once inside the child.
    """
    _validate_spec(spec)
    if not spec.generated:
        if any(value is not None for value in (source_rgb, teacher_factory, observer)):
            raise ReliabilityError('injected live teacher/pixels/resources are forbidden')
        from .qwen_teacher_scoring import LocalQwenTeacher
        source_rgb, teacher_factory = _native_source(spec), LocalQwenTeacher
        observer = lambda progress:_native_resources(progress, spec.limits)
    root = capture_root
    if not isinstance(root, Path) or not root.is_absolute():
        raise ReliabilityError('absolute private capture root required')
    if os.name != 'posix' or 'fork' not in multiprocessing.get_all_start_methods():
        raise ReliabilityError('local POSIX fork controller required')
    if (root/'receipt.json').exists():
        receipt = PilotReceipt(root, encode(read_document(root, 'receipt.json')).decode())
        _authenticate(receipt)
        _require_terminal_room(spec, root,
            log_size=len(encode(read_document(root, 'resources.json')['samples'])),
            process=receipt.document['process'])
        doc = receipt.document
        if (doc['pilot_id'] != spec.pilot_id or read_document(root, 'plan.json') != spec.document
                or doc['stop_code'] is not None or doc['process']['exit_code'] != 0
                or any(s['status'] in ('not_attempted', 'interrupted') for s in doc['slots'])
                or any(doc[k] != v for k,v in _records(spec, root).items())):
            raise ReliabilityError('conflicting or unfinished capture; no rerun')
        return receipt
    if root.exists():
        raise ReliabilityError('unfinished capture requires Main disposition; no retry')
    if not spec.generated and any(module in sys.modules for module in ('torch', 'transformers')):
        raise ReliabilityError('native controller requires model/CUDA-free parent')
    # Atomic ownership: two callers cannot both observe a missing root and load.
    try: root.mkdir(mode=0o700)
    except OSError: raise ReliabilityError('capture root unavailable or already owned') from None
    with private_directory(root): pass
    immutable_json(root, 'plan.json', spec.document)
    context = multiprocessing.get_context('fork')
    cancel = context.Event()
    child = context.Process(target=_worker, args=(spec, root, source_rgb, teacher_factory, cancel))
    start, started_at = time.monotonic(), datetime.now(timezone.utc).isoformat()
    samples, stop_code, launched, terminated = [], None, False, False
    # Cancellation and resource preflight happen BEFORE load, even in generated QA.
    def sample_resources():
        progress = dict(pilot_id=spec.pilot_id, producer_kind=spec.document['producer_kind'], pid=child.pid,
                        phase='running' if launched else 'preflight', **_progress(root))
        value = observer(progress)
        if (type(value) is not dict or set(value) != {'rss_bytes', 'vram_bytes', 'method'}
                or value['method'] != ('generated-sampler' if spec.generated else
                                      'procfs-rss-sum-device-vram-nvidia-smi-v1')
                or any(type(value[k]) is not int or value[k] < 0 for k in ('rss_bytes', 'vram_bytes'))):
            raise ReliabilityError('closed generated resource sample required')
        sample = dict(value, elapsed_seconds=float(time.monotonic()-start), phase=progress['phase'],
                      **{k:progress[k] for k in ('slot_id', 'candidate', 'forward_attempts', 'forward_completions')})
        samples.append(sample)
        if (value['rss_bytes'] > spec.limits.ram_bytes or value['vram_bytes'] > spec.limits.vram_bytes
                or sum(v['bytes'] for v in _inventory(root, monitoring=True).values()) > spec.limits.output_bytes
                or len(encode(samples)) > spec.limits.log_bytes
                or shutil.disk_usage(root).free < spec.limits.free_reserve_bytes):
            return 'retention'
        return None
    try:
        stop_code = 'deadline' if stop_signal() else sample_resources()
        if stop_code is None:
            child.start()
            launched = True
            while child.is_alive():
                if time.monotonic()-start >= spec.limits.wall_seconds or stop_signal():
                    stop_code = 'deadline'
                if stop_code is None:
                    stop_code = sample_resources()
                if stop_code is not None:
                    cancel.set()
                    child.terminate()
                    terminated = True
                    break
                child.join(spec.limits.poll_seconds)
    except (Exception, KeyboardInterrupt):
        stop_code = 'retention'
    finally:
        if launched:
            if child.is_alive():
                cancel.set()
                child.terminate()
                terminated = True
            child.join(1.)
            if child.is_alive():
                child.kill()
                child.join(1.)
                terminated = True
            if child.is_alive():
                raise ReliabilityError('producer reap failed; preserve root')
    process = dict(launched=launched, exit_code=child.exitcode if launched else None,
                   terminated=terminated, reaped=not launched or not child.is_alive())
    if (root/'producer.json').exists():
        producer = read_document(root, 'producer.json')
        if producer.get('pilot_id') != spec.pilot_id or producer.get('closed') is not True:
            raise ReliabilityError('producer completion identity mismatch')
        stop_code = stop_code or producer['stop_code']
    elif launched:
        stop_code = stop_code or 'runtime'
    accounting = _records(spec, root)
    method = 'generated-sampler' if spec.generated else 'procfs-rss-sum-device-vram-nvidia-smi-v1'
    resources = dict(method=method, interval=spec.limits.poll_seconds, samples=samples)
    resource_bytes = encode(resources)
    inventory = _inventory(root)
    inventory['resources.json'] = dict(sha256=hashlib.sha256(resource_bytes).hexdigest(),
                                      bytes=len(resource_bytes))
    load_attempts = int((root/'load-start.json').exists())
    technical = 'technical_complete' if (accounting['complete_originals'] >= 57
        and stop_code is None and process['exit_code'] == 0) else 'technical_incomplete'
    document = dict(schema_version=1, pilot_id=spec.pilot_id, generated=spec.generated,
        producer_kind=spec.document['producer_kind'], planned_views=252, load_attempts=load_attempts,
        **accounting, process=process, stop_code=stop_code, started_at=started_at,
        ended_at=datetime.now(timezone.utc).isoformat(), elapsed_seconds=float(time.monotonic()-start),
        scientific_status='NOT_RUN' if spec.generated or not launched else technical,
        teacher_usefulness='NOT_EVALUATED', technical_status=technical,
        inventory=inventory, backup_status='not_requested')
    receipt_bytes = encode(document)
    # Child is reaped. Reserve the complete resources+receipt payload before
    # either final publication; recheck remaining headroom at each boundary.
    _require_terminal_room(spec, root, additional=len(resource_bytes)+len(receipt_bytes),
                           log_size=len(encode(samples)), process=process)
    immutable_json(root, 'resources.json', resources)
    _require_terminal_room(spec, root, additional=len(receipt_bytes),
                           log_size=len(encode(samples)), process=process)
    immutable_json(root, 'receipt.json', document)
    _require_terminal_room(spec, root, log_size=len(encode(samples)), process=process)
    receipt = PilotReceipt(root, encode(document).decode())
    _authenticate(receipt)
    return receipt


def export_selected(receipt, *, destination):
    """Copy only frozen retained evidence to a NEW private local destination.

    Original capture is never changed, including on copy failure. A partial
    destination remains visibly incomplete, not a reason to rerun inference.
    No weights/environment/data trees are followed or implicitly selected.
    """
    _authenticate(receipt)
    if (not isinstance(destination, Path) or not destination.is_absolute()
            or destination.exists() or destination.is_symlink()):
        raise ReliabilityError('new private selected destination required')
    if receipt.document['process']['reaped'] is not True:
        raise ReliabilityError('producer must be reaped before backup')
    inventory = _inventory(receipt.root)
    total = sum(v['bytes'] for v in inventory.values())
    if shutil.disk_usage(destination.parent).free-total < 15*1024**3:
        raise ReliabilityError('selected backup would violate 15GiB free headroom')
    failed = False
    try:
        with private_directory(destination, create=True): pass
        for name, expected in inventory.items():
            relative = Path(name)
            parent = destination/relative.parent
            with private_directory(parent, create=True): pass
            with private_directory(receipt.root/relative.parent) as fd:
                file = os.open(relative.name, os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC, dir_fd=fd)
                with os.fdopen(file, 'rb') as stream:
                    opened = os.fstat(stream.fileno())
                    if not stat.S_ISREG(opened.st_mode) or opened.st_nlink != 1 or opened.st_mode & 0o077:
                        raise ReliabilityError('unsafe selected backup source')
                    data = stream.read()
            if hashlib.sha256(data).hexdigest() != expected['sha256'] or len(data) != expected['bytes']:
                raise ReliabilityError('selected backup source changed')
            _write_bytes(parent, relative.name, data)
        if _inventory(destination) != inventory:
            raise ReliabilityError('selected backup verification failed')
    except Exception:
        failed = True
    if failed:
        raise ReliabilityError('selected backup incomplete; preserve source and partial destination') from None
    return BackupReceipt(destination, encode(dict(schema_version=1, pilot_id=receipt.document['pilot_id'],
        complete=True, inventory=inventory, copied_bytes=total, source_receipt_sha256=
        hashlib.sha256(receipt.receipt_json.encode()).hexdigest())).decode())
