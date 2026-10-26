"""Finite additive 240/1020 capture; accepted 60 collector remains unchanged.

Lifecycle/retention code is adapted from teacher_pilot; metadata/pixel/scoring
identities are reconstructed here. Native release is closed until selected
support, control adoption, actual RGB and twelve-file inventory pass.
"""
from collections import Counter
from dataclasses import asdict, dataclass, replace
from datetime import datetime, timezone
import hashlib
import math
import multiprocessing
import os
from pathlib import Path
import shutil
import sys
import time
import numpy as np
from leaflab.reliability import native_contracts as n
from leaflab.reliability.contracts import ReliabilityError
from . import teacher_pilot as old, census, specialist, teacher_expansion as e
from . import teacher_expansion_controls as controls_module
from . import teacher_expansion_admission as admission_module
from .native_admission import immutable_json, private_directory, read_document, encode
from .qwen_teacher_scoring import (MODEL_ID, REVISION, PROMPT_ID, SCORING_ID,
    ViewScore, ScoringFailure, validate_recipe)
from .teacher_pixels import RECIPE_ID, VIEWS, prepare_teacher_views, rgb_digest
from .teacher import TeacherSlot, teacher_targets

HARD_STOPS = old.HARD_STOPS
PilotReceipt = old.PilotReceipt
_inventory = old._inventory
_write_bytes = old._write_bytes
_score_document = old._score_document
_decode_score = old._decode_score
_authenticate = old._authenticate
_progress = old._progress
_require_terminal_room = old._require_terminal_room
_native_resources = old._native_resources
export_selected = old.export_selected
_WireSnapshot = admission_module._WireSnapshot
_admission_source_pins = admission_module.source_pins

def _refuse(reason):
    error = ReliabilityError('selected comparison support insufficient; no output or model admission'
        if reason == 'selected_support' else 'required alternate control binding unavailable; no load')
    error.refusal = dict(phase='preflight',outcome='REFUSED',reason=reason,
                         planned_views=1020,load_attempts=0,forward_attempts=0)
    raise error

def require_selected_support(rows, errors):
    """Count known components; actual complete Tune support is non-negotiable."""
    if len(rows) != 240 or len({r.sample_id for r in rows}) != 240 or set(errors) != {r.sample_id for r in rows}:
        raise ReliabilityError('exact selected support membership required')
    groups = {}
    for row in rows:
        error = errors[row.sample_id]
        if type(error) is not int or error not in (0,1):
            raise ReliabilityError('exact selected error outcome required')
        value = groups.setdefault(row.component_id,dict(role=row.role,category=row.category,error=0))
        if (value['role'],value['category']) != (row.role,row.category):
            raise ReliabilityError('selected group crosses authority')
        value['error'] = max(value['error'],error)
    counts = {role:dict(errors=sum(g['error'] for g in groups.values() if g['role']==role),
        correct=sum(1-g['error'] for g in groups.values() if g['role']==role)) for role in ('fit','tune')}
    categories = {g['category'] for g in groups.values() if g['error']}
    if (counts['tune']['errors'] < 10 or counts['tune']['correct'] < 10
            or sum(g['error'] for g in groups.values()) < 10
            or sum(1-g['error'] for g in groups.values()) < 10 or len(categories) < 2):
        _refuse('selected_support')
    return counts

def selected_rows(manifest, selection):
    if type(selection) is not dict or set(selection) != {'panel_rows','repeat_ids','selection_sha256'}:
        raise ReliabilityError('closed pinned selection projection required')
    n._hex(selection['selection_sha256'])
    if type(selection['panel_rows']) is not list or type(selection['repeat_ids']) is not list:
        raise ReliabilityError('exact selected metadata lists required')
    by_sample = {r.sample_id:r for r in manifest.rows}
    result = []
    for document in selection['panel_rows']:
        if type(document) is not dict or document.get('sample_id') not in by_sample:
            raise ReliabilityError('selected original absent from manifest')
        row = by_sample[document['sample_id']]
        if n.to_document(row) != document or row.role not in ('fit','tune'):
            raise ReliabilityError('selected original differs from manifest authority')
        result.append(row)
    if len(result) != 240 or len({r.sample_id for r in result}) != 240:
        raise ReliabilityError('exact 240 unique selected originals required')
    return tuple(result)

def native_early_support(admission, rows):
    """Cheap refusal only: pinned completion terminals, no accounting/model/bank read.

    This is NOT positive native admission. A supported candidate still passes
    the accepted public accounting reader and all observation/profile joins.
    """
    if type(admission) is not old.RetainedNativeCensus:
        raise ReliabilityError('typed retained native census required')
    replace(admission)
    census_id = admission.context.census_id
    completion = old._read_pinned_document(admission.root/'completion.json',
        admission.completion_sha256,admission.context.resources['max_evidence_bytes'])
    report = completion.get('report') if type(completion) is dict else None
    if (type(report) is not dict or report.get('outcome') != 'COMPLETE_SUPPORT_MET'
            or report.get('manifest_id') != admission.context.manifest.manifest_id
            or report.get('census_id') != census_id
            or report.get('execution_phase') != 'native_cpu'):
        raise ReliabilityError('actual pinned completion authority required')
    indexed = {}
    for document in report.get('terminals',()):
        if type(document) is not dict or set(document) != set(n.TerminalAttempt.__dataclass_fields__):
            raise ReliabilityError('closed pinned terminal required')
        terminal = n.TerminalAttempt(**document)
        if terminal.sample_id in indexed:
            raise ReliabilityError('duplicate pinned terminal')
        indexed[terminal.sample_id] = terminal
    errors = {}
    for row in rows:
        terminal = indexed.get(row.sample_id)
        if (terminal is None or terminal.status != 'ok'
                or (terminal.component_id,terminal.role,terminal.category,terminal.reference_label,
                    terminal.manifest_id,terminal.census_id) !=
                   (row.component_id,row.role,row.category,row.label,admission.context.manifest.manifest_id,
                    census_id)
                or type(terminal.decision) is not int or terminal.decision not in (0,1)
                or terminal.error != int(terminal.decision != row.label)):
            raise ReliabilityError('selected pinned terminal/row/component/role conflict')
        errors[row.sample_id] = terminal.error
    return require_selected_support(rows,errors)

@dataclass(frozen=True)
class ExpansionSpec:
    binding_json: str
    context: tuple
    limits: object
    panel_rows: tuple
    repeat_ids: tuple
    selection_json: str
    controls_json: str
    rgb_json: str
    census_reuse_json: str = 'null'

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
        return tuple(dict(slot_id=n.canonical_digest(dict(pilot_id=self.pilot_id,sample_id=sample,
            view=view,repeat_id=repeat,kind=kind)),sample_id=sample,view=view,repeat_id=repeat,kind=kind)
            for sample,view,repeat,kind in self.document['schedule'])

def _binding(selection, env):
    return dict(sample_id=selection.sample_id,observation_id=selection.observation_id,
        frame_id=n.canonical_digest(n.to_document(env.frame)),source_sha256=env.frame.content_sha256)

def _draft(manifest,rows,selection,controls,old_rows,old_repeats):
    return e.build_expansion_schedule(rows=tuple(e.ExpansionRow(r.sample_id,r.component_id,r.category,r.role,r.label) for r in rows),
        eligible_rows=tuple(e.ExpansionRow(r.sample_id,r.component_id,r.category,r.role,r.label) for r in manifest.rows if r.role in ('fit','tune')),
        original_ids=tuple(r.sample_id for r in old_rows),original_repeat_ids=old_repeats,
        repeat_ids=tuple(selection['repeat_ids']),alternative_operator_ids=tuple(controls['alternative_operator_ids']),
        alternate_reference_ids=tuple(controls['alternate_reference_ids']),selection_sha256=selection['selection_sha256'],
        census_completion_sha256='0'*64,original_rgb_completion_sha256='0'*64,
        main_recipe_sha256=RECIPE_ID,alternative_recipe_sha256=controls_module.ALTERNATIVE_RECIPE_ID)

def validate_control_membership(rows,controls):
    """Check C-supplied controls against the adopted score-blind metadata rule.

    No IDs are written/issued here. Lexical category then label0/1 order; each
    component is represented by its lexical first selected sample.
    """
    groups = {}
    for row in rows:
        if row.role not in ('fit','tune'):
            raise ReliabilityError('control membership needs selected development originals')
        groups.setdefault(row.component_id,[]).append(row)
    representatives = [min(members,key=lambda r:r.sample_id) for members in groups.values()]
    expected = []
    for category in sorted(e.CATEGORIES):
        for label in (0,1):
            candidates = [r for r in representatives if (r.category,r.label)==(category,label)]
            if not candidates:
                _refuse('control_binding')
            expected.append(min(candidates,key=lambda r:(old._component_order(r.component_id),r.sample_id)).sample_id)
    if (len(set(expected)) != 12 or controls['alternative_operator_ids'] != expected
            or controls['alternate_reference_ids'] != expected):
        raise ReliabilityError('control membership differs from frozen category/label/component rank')

def validate_native_release_document(document,expected):
    from leaflab.reliability.contracts import identifier
    gates = {'schema_version','record_id','review_record_id','model_acquisition_record_id',
             'model_rights_record_id','runtime_environment_record_id'}
    if type(document) is not dict or set(document) != set(expected)|gates:
        raise ReliabilityError('closed Main expansion release and rights/acquisition/environment gates required')
    for key in gates-{'schema_version'}:
        identifier(document[key])
    if type(document['schema_version']) is not int or document['schema_version'] != 1 or any(
            type(document[k]) is not type(v) or document[k] != v for k,v in expected.items()):
        raise ReliabilityError('actual expansion release conflict')
    return document

def build_expansion_spec(manifest,admitted_census,profiles,observations,bank_catalogs,
        model_receipt,runtime_recipe,limits,*,selection,controls,rgb_expectations=None,
        census_reuse_admission=None):
    if type(manifest) is not n.RoleManifest or type(limits) is not old.PilotLimits:
        raise ReliabilityError('typed manifest and finite limits required')
    n.validate_role_manifest(n.to_document(manifest))
    replace(limits)
    rows = selected_rows(manifest,selection)
    old_rows,old_repeats = old._panel(manifest)
    if rows[:60] != old_rows or tuple(selection['repeat_ids'][:12]) != old_repeats:
        raise ReliabilityError('accepted original 60/repeats changed')
    recipe = validate_recipe(runtime_recipe)
    generated = recipe['generated']
    if not generated:
        native_early_support(admitted_census,rows)  # BEFORE public repeat/model bytes.
    if any(type(value) is not dict for value in (profiles,observations,bank_catalogs)):
        raise ReliabilityError('exact profile/observation/catalog mappings required')
    if type(controls) is not dict or set(controls) != {'alternative_operator_ids','alternate_reference_ids','adopted'}:
        raise ReliabilityError('closed fixed controls required')
    if type(controls['adopted']) is not bool or (not generated and not controls['adopted']):
        raise ReliabilityError('native controls need Main/C adoption')
    validate_control_membership(rows,controls)
    draft = _draft(manifest,rows,selection,controls,old_rows,old_repeats)
    if set(bank_catalogs) != set(e.CATEGORIES):
        raise ReliabilityError('exact six development catalogs required')
    specs = tuple(sorted((value[0] for value in profiles.values()),key=lambda value:value.category))
    if generated and census_reuse_admission is not None:
        raise ReliabilityError('generated inputs cannot carry native reuse authority')
    input_context = (manifest, admitted_census, profiles, observations, bank_catalogs, model_receipt, recipe)
    initial_key = admission_module.input_key(input_context, limits, selection, controls,
        {} if rgb_expectations is None else rgb_expectations, census_reuse_admission)
    initial_sources = _admission_source_pins()
    if generated:
        if (type(admitted_census) is not dict or set(admitted_census) != {'report','terminals'}
                or model_receipt != {'generated':True,'receipt_digest':recipe['model_receipt_digest']}):
            raise ReliabilityError('generated census/model boundary required')
        rebuilt = census.census(manifest,specs,admitted_census['terminals'],
            profiles={key:value[1] for key,value in profiles.items()},observations=observations,
            census_id=admitted_census['report'].census_id)
        if rebuilt.to_dict() != admitted_census['report'].to_dict() or not rebuilt.support_met:
            raise ReliabilityError('generated census support conflict')
        report = rebuilt.to_dict()
    else:
        report = admission_module.require_census(admitted_census,manifest,census_reuse_admission)
        old._join_retained_native(admitted_census,report,profiles,observations)
    by_sample = {env.frame.sample_id:env for env in observations.values()}
    retrievals = {}
    for category in sorted(e.CATEGORIES):
        category_spec = next(value for value in specs if value.category == category)
        retrievals[category] = controls_module.admitted_retrieval(bank_catalogs[category],
            manifest=manifest, spec=category_spec, profile=profiles[category_spec.profile_id][1])
    errors = {}
    references,alternate,queries,used = {},{},{},{}
    for row in rows:
        env = by_sample.get(row.sample_id)
        if env is None or env.profile_id not in profiles:
            raise ReliabilityError('selected observation missing')
        spec,profile = profiles[env.profile_id]
        env = n.validate_observation(n.to_document(env),manifest=manifest,spec=spec,profile=profile)
        errors[row.sample_id] = int(env.output.decision != row.label)
        catalog = bank_catalogs.get(row.category)
        chosen = retrievals[row.category].normal(row, env)
        if chosen.status != 'ok':
            raise ReliabilityError('selected normal reference unavailable')
        reference = next(item for item in catalog.entries if item.frame.sample_id == chosen.sample_id)
        references[row.sample_id] = _binding(chosen,reference)
        if row.sample_id in controls['alternate_reference_ids']:
            second = controls_module.retrieve_alternate(row,env,catalog,manifest=manifest,spec=spec,
                profile=profile,retrieval=retrievals[row.category])
            if second.status != 'ok':
                _refuse('control_binding')
            other = next(item for item in catalog.entries if item.frame.sample_id == second.sample_id)
            alternate[row.sample_id] = _binding(second,other)
        queries[row.sample_id] = dict(observation_id=n.observation_id(env),frame_id=n.canonical_digest(n.to_document(env.frame)),
            source_sha256=row.content_sha256,geometry_id=n.canonical_digest(n.to_document(env.geometry)),profile_id=spec.profile_id)
        used[spec.profile_id] = n.canonical_digest(dict(spec=n.to_document(spec),profile=asdict(profile)))
    support = require_selected_support(rows,errors)
    rgb = {} if rgb_expectations is None else rgb_expectations
    required_rgb = {r.sample_id for r in rows}|{r['sample_id'] for r in references.values()}|{r['sample_id'] for r in alternate.values()}
    if not generated:
        if type(rgb) is not dict or set(rgb) != required_rgb:
            raise ReliabilityError('actual complete query/reference Linux RGB admission required')
        for value in rgb.values(): n._hex(value)
        release = old._read_pinned_document(admitted_census.release_path,admitted_census.release_sha256,1048576)
        expected = dict(phase='teacher-expansion',manifest_id=manifest.manifest_id,
            census_completion_sha256=admitted_census.completion_sha256,selection_sha256=selection['selection_sha256'],
            controls_sha256=n.canonical_digest(controls),rgb_admission_sha256=n.canonical_digest(rgb),
            model_receipt_digest=model_receipt['receipt_digest'],runtime_recipe_id=n.canonical_digest(recipe),
            limits_sha256=n.canonical_digest(limits.document()),view_limit=1020,forward_limit=2040,load_limit=1,
            control_definitions_adopted=True,
            runtime_environment_record_id=recipe['environment_record_id'],
            bank_catalog_digests={k:n.canonical_digest(old._catalog_document(v)) for k,v in bank_catalogs.items()})
        validate_native_release_document(release,expected)
        from .qwen_teacher_scoring import _verify_snapshot
        _verify_snapshot(model_receipt)
    # Reconstructed earlier, before any model inventory: no caller schedule authority.
    slot_rows = [[s.sample_id,s.view,s.repeat_ordinal,s.kind] for s in draft.slots]
    source_root = Path(__file__).parent
    source_names = ('teacher_expansion_capture.py','teacher_expansion_controls.py','teacher_expansion.py',
                    'teacher_pilot.py','qwen_teacher_scoring.py','teacher_pixels.py')
    implementation = {name:hashlib.sha256((source_root/name).read_bytes()).hexdigest() for name in source_names}
    binding = dict(schema_version=1,phase='teacher-expansion',generated=generated,manifest_id=manifest.manifest_id,
        panel_rows=[n.to_document(r) for r in rows],repeat_ids=selection['repeat_ids'],schedule=slot_rows,
        selection_sha256=selection['selection_sha256'],selected_support=support,census_digest=n.canonical_digest(report),
        profile_digests=used,reference_bindings=references,alternate_reference_bindings=alternate,query_bindings=queries,
        model_receipt_digest=model_receipt['receipt_digest'],model_id=MODEL_ID,revision=REVISION,
        model_receipt={k:v for k,v in model_receipt.items() if k != 'path'},runtime_recipe=recipe,
        scoring_recipe_id=SCORING_ID,prompt_id=PROMPT_ID,pixel_recipe_id=RECIPE_ID,
        alternative_recipe_id=controls_module.ALTERNATIVE_RECIPE_ID,control_definitions_adopted=controls['adopted'],
        runtime_recipe_id=n.canonical_digest(recipe),limits=limits.document(),
        producer_kind='generated-child' if generated else 'native-child',rgb_expectations=rgb,
        implementation_sha256s=implementation,
        admission_implementation_sha256=hashlib.sha256(Path(admission_module.__file__).read_bytes()).hexdigest(),
        native_admission=None if generated else dict(completion_sha256=admitted_census.completion_sha256,
            release_sha256=admitted_census.release_sha256,census_input_id=n.canonical_digest(admitted_census.context.binding()),
            census_reuse_admission_sha256=n.canonical_digest(census_reuse_admission)))
    context = (manifest,admitted_census,dict(profiles),dict(observations),dict(bank_catalogs),dict(model_receipt),dict(recipe))
    result = ExpansionSpec(encode(binding).decode(),context,limits,rows,tuple(selection['repeat_ids']),
        encode(selection).decode(),encode(controls).decode(),encode(rgb).decode(),encode(census_reuse_admission).decode())
    if (initial_key != admission_module.input_key(result.context,limits,selection,controls,rgb,census_reuse_admission)
            or initial_sources != _admission_source_pins()):
        raise ReliabilityError('expansion inputs/source drift during admission')
    admission_module._remember_spec(result)
    return result

def _validate_spec(spec):
    if type(spec) is not ExpansionSpec:
        raise ReliabilityError('rebuilt expansion specification required')
    registered = admission_module._registered_spec(spec)
    if registered is not None:
        if registered['key'] != admission_module.spec_key(spec) or registered['sources'] != _admission_source_pins():
            raise ReliabilityError('expansion input/source identity drift')
        if registered['wires'] is not None:
            if type(registered['wires']) is not _WireSnapshot:
                raise ReliabilityError('exact private wire snapshot required')
            registered['wires'].verify()
        if not spec.generated:
            native_early_support(spec.context[1],spec.panel_rows)
            report = admission_module.require_census(spec.context[1],spec.context[0],
                                                     n.parse_document(spec.census_reuse_json))
            if n.canonical_digest(report) != spec.document['census_digest']:
                raise ReliabilityError('retained census report conflict')
            old._read_pinned_document(spec.context[1].release_path,spec.context[1].release_sha256,1048576)
            from .qwen_teacher_scoring import _verify_snapshot
            _verify_snapshot(spec.context[5])
        if registered['key'] != admission_module.spec_key(spec) or registered['sources'] != _admission_source_pins():
            raise ReliabilityError('expansion identity drift during authentication')
        return
    if (spec.document.get('generated') is False or type(spec.context[1]) is old.RetainedNativeCensus
            or validate_recipe(spec.context[6])['generated'] is False):
        raise ReliabilityError('unregistered or cross-process native specification refused')
    fresh = build_expansion_spec(*spec.context,spec.limits,selection=n.parse_document(spec.selection_json),
        controls=n.parse_document(spec.controls_json),rgb_expectations=n.parse_document(spec.rgb_json),
        census_reuse_admission=n.parse_document(spec.census_reuse_json))
    if fresh.binding_json != spec.binding_json or fresh.panel_rows != spec.panel_rows or fresh.repeat_ids != spec.repeat_ids:
        raise ReliabilityError('expansion context identity conflict')

def _slot_binding(spec,slot):
    document = spec.document
    row = next(r for r in spec.panel_rows if r.sample_id == slot['sample_id'])
    reference = (document['alternate_reference_bindings'] if slot['kind']=='alternate_reference'
                 else document['reference_bindings'])[row.sample_id]
    return dict(schema_version=1,pilot_id=spec.pilot_id,**slot,component_id=row.component_id,
        role=row.role,category=row.category,reference=reference,query=document['query_bindings'][row.sample_id],
        census_digest=document['census_digest'],profile_digest=document['profile_digests'][document['query_bindings'][row.sample_id]['profile_id']],
        model_id=MODEL_ID,revision=REVISION,model_receipt_digest=document['model_receipt_digest'],prompt_id=PROMPT_ID,
        scoring_recipe_id=SCORING_ID,pixel_recipe_id=controls_module.ALTERNATIVE_RECIPE_ID
        if slot['kind']=='alternative_operator' else RECIPE_ID,runtime_recipe_id=document['runtime_recipe_id'])

def _native_source(spec):
    original = old._native_source(spec)
    expected = spec.document['rgb_expectations']
    def pixels(sample_id,frame_id):
        data = original(sample_id,frame_id)
        if rgb_digest(data,224,224) != expected.get(sample_id):
            raise ReliabilityError('actual Linux RGB byte parity failed')
        return data
    return pixels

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
                data = source_rgb(env.frame.sample_id, binding['query']['frame_id'])
                query = (controls_module.prepare_mean_view(data,frame=env.frame,observation=env,view=slot['view'])
                    if slot['kind']=='alternative_operator' else prepare_teacher_views(data,
                    frame=env.frame,observation=env)[VIEWS.index(slot['view'])])
                ref = bank[binding['reference']['sample_id']]
                reference = prepare_teacher_views(source_rgb(ref.frame.sample_id, binding['reference']['frame_id']),
                    frame=ref.frame, observation=ref)[0]
                reference = replace(reference, view='reference')
                if slot['sample_id'] in spec.repeat_ids and slot['repeat_id'] == 0:
                    for view in (query, reference):
                        _write_bytes(root/'pixels', view.rgb_bytes_sha256+'.rgb', view.rgb_bytes)
                        immutable_json(root/'pixel-metadata', slot['slot_id']+'-'+view.sample_id+'-'+view.view+'.json', view.metadata())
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
                            or query['recipe_id'] != expected['pixel_recipe_id']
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
        if slot['kind'] == 'main':
            main.setdefault(slot['sample_id'], []).append(TeacherSlot(slot['view'],
                'valid' if status == 'valid' else 'unavailable', qvalue))
    for sample in (r.sample_id for r in spec.panel_rows):
        vector = teacher_targets(main[sample])
        targets.append(dict(sample_id=sample, values=list(vector.values), valid=list(vector.valid)))
    complete = sum(all(s.status == 'valid' for s in group) for group in main.values())
    if attempts > 2040 or completions > attempts or valid > 1020:
        raise ReliabilityError('pilot accounting ceiling exceeded')
    return dict(slots=states, targets=targets, complete_originals=complete, valid_views=valid,
        entered_views=sum(s['status'] != 'not_attempted' for s in states),
        forward_attempts=attempts, forward_completions=completions)


def collect_expansion(spec, *, capture_root, source_rgb, teacher_factory, observer, stop_signal):
    """One forked generated child, independent finite monitor, no rerun grant.

    observer(progress) -> exact rss_bytes/vram_bytes/method. Generated sampler
    values never claim measured native GPU resources. No inherited model is used:
    teacher_factory constructs/loads exactly once inside the child.
    """
    _validate_spec(spec)
    if not spec.generated:
        if any(value is not None for value in (source_rgb, teacher_factory, observer)):
            raise ReliabilityError('injected live teacher/pixels/resources are forbidden')
        from .teacher_expansion_controls import ExpansionQwenTeacher
        source_rgb, teacher_factory = _native_source(spec), ExpansionQwenTeacher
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
    technical = 'technical_complete' if (accounting['complete_originals'] >= 228
        and stop_code is None and process['exit_code'] == 0) else 'technical_incomplete'
    document = dict(schema_version=1, pilot_id=spec.pilot_id, generated=spec.generated,
        producer_kind=spec.document['producer_kind'], planned_views=1020, load_attempts=load_attempts,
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


