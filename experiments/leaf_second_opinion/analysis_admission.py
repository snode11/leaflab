"""Exact consumer-side completeness, not asset readiness or native execution."""
from dataclasses import dataclass, replace
from .contracts import (Admission, CollectionResult, LABELS, canonical_bytes, sha,
                        plain, validate_attempt, require, finite, digest)
from .admission import (expected_keys, REAL_SOURCE, REAL_RECEIPTS, REAL_CHECKPOINTS,
                        REAL_PREPARED, REAL_AUTHORITY)


@dataclass(frozen=True)
class AnalysisData:
    admission: Admission
    collection: CollectionResult
    production: tuple
    cold: tuple


def admit_collection(admission, collection):
    require(type(admission) is Admission and type(collection) is CollectionResult, 'concrete exchange required')
    require(admission.schema_version == 1 and type(admission.synthetic) is bool
            and admission.labels == LABELS, 'authority envelope')
    require(sha(canonical_bytes(replace(admission,admission_sha256=''))) == admission.admission_sha256,
            'authority digest conflict')
    if not admission.synthetic:
        names = ('source','compact_0','compact_1','compact_2','dino_0','dino_1','dino_2','prepared','authority')
        pins = (REAL_SOURCE,*REAL_RECEIPTS,REAL_PREPARED,REAL_AUTHORITY)
        require(tuple(admission.bindings) == tuple(zip(names,pins))
                and tuple(s.checkpoint_sha256 for s in admission.fold_states) == REAL_CHECKPOINTS,
                'external real authority required')
    items = admission.source_items
    ids = {i.image_id for i in items}
    require(len(items) == len(ids) == 580 and len({i.group_id for i in items}) == 452,
            'exact 580/452 authority required')
    require(tuple(sum(i.fold == f for i in items) for f in range(3)) == (197,193,190), 'fold counts')
    groups = {}
    for item in items:
        require(item.dataset_id in ('plantvillage','plantseg') and item.label_id in LABELS
                and digest(item.image_sha256), 'source values')
        require(item.group_id not in groups or groups[item.group_id] == (item.fold,item.dataset_id), 'group crossing')
        groups[item.group_id] = item.fold,item.dataset_id
    states = {(s.model,s.fold):s for s in admission.fold_states}
    require(len(admission.fold_states) == len(states) == 6, 'six fold states')
    for model in ('compact','dino'):
        for fold in range(3):
            require((model,fold) in states, 'missing fold state')
            s = states[model,fold]
            held = {i.image_id for i in items if i.fold == fold}
            require(set(s.held_ids) == held and len(s.held_ids) == len(held)
                    and set(s.fit_ids) == ids-held and len(s.fit_ids) == len(ids-held)
                    and s.seed == 20260926+fold, 'fold ancestry conflict')
    require(collection.status == 'complete' and finite(collection.elapsed_seconds)
            and collection.elapsed_seconds <= 14400, 'incomplete/expired collection')
    require(tuple(collection.bindings) == tuple(admission.bindings), 'collection input bindings')
    expected = expected_keys(admission,purpose='production') + expected_keys(admission,purpose='cold')
    records = collection.attempts
    require(len(records) == len(expected) == 6389 and len({r.key for r in records}) == 6389
            and {r.key for r in records} == set(expected), 'exact attempt grid required')
    require(len({r.attempt_id for r in records}) == 6389
            and len({r.reservation_sha256 for r in records}) == 6389, 'duplicate attempt identity')
    require(len({r.run_id for r in records}) == 1, 'mixed run identity')
    timing_ids = set()
    attempt_by_id = {r.attempt_id:r for r in records}
    for event in collection.timing_events:
        require(set(event) == {'attempt_id','write_seconds'} and event['attempt_id'] in attempt_by_id
                and event['attempt_id'] not in timing_ids and finite(event['write_seconds']), 'parent write timing')
        require(attempt_by_id[event['attempt_id']].timing['write'] is None, 'duplicate write measurement')
        timing_ids.add(event['attempt_id'])
    loads = {r.load_id:r for r in collection.loads}
    require(len(collection.loads) == len(loads) == 16, 'exact loads required')
    validated = {}
    uses = {}
    for row in records:
        row = validate_attempt(plain(row),admission)
        require(row.status != 'unknown' and row.worker_reaped
                and row.error_code not in ('timeout','cancelled','worker_exit','identity_mismatch'),
                'unknown/interrupted attempt')
        require(row.key.model == 'qwen' or row.status == 'valid','failed specialist view')
        if row.key.model == 'qwen':
            # Fallback requires a prepared, bound request and a terminal model
            # outcome. Preparation/integrity refusals are not prediction evidence.
            require(row.view is not None, 'Qwen terminal outcome requires bound view')
            if row.status == 'failed':
                require(row.error_code == 'prediction_failed' and row.raw_text is None,
                        'non-prediction or malformed Qwen failure')
            elif row.status == 'invalid':
                require(row.error_code == 'invalid_output', 'invalid Qwen outcome category')
        require(row.load_id in loads, 'missing load')
        load = loads[row.load_id]
        require(load.status == 'loaded' and load.worker_reaped and load.error_code is None
                and load.run_id == row.run_id and load.purpose == row.key.purpose
                and load.model == row.key.model and load.fold == (None if row.key.model == 'qwen' else row.key.fold)
                and load.profile_sha256 == admission.profile_sha256
                and load.checkpoint_sha256 == row.checkpoint_sha256, 'load binding/completion')
        require((load.elapsed_seconds is None or finite(load.elapsed_seconds))
                and (load.cleanup_seconds is None or finite(load.cleanup_seconds)), 'load timing')
        uses.setdefault(load.load_id,[]).append(row.key)
        validated[row.key] = row
    require(set(uses) == set(loads), 'unused load')
    for load_id,keys in uses.items():
        require(len(keys) == (1 if loads[load_id].purpose == 'cold' else
                             580 if loads[load_id].model == 'qwen' else (197,193,190)[loads[load_id].fold]*5),
                'session workload mismatch')
    view_rows = {(k.image_id,k.model,k.view):r for k,r in validated.items() if k.purpose == 'production'}
    for item in items:
        for model in ('compact','dino'):
            rows = {v:view_rows[item.image_id,model,v] for v in ('original','encoding_control','darker','brighter','mild_blur')}
            require(rows['original'].view['rgb_sha256'] == rows['encoding_control'].view['rgb_sha256'],
                    'encoding control changes RGB')
        for view in ('original','encoding_control','darker','brighter','mild_blur'):
            require(view_rows[item.image_id,'compact',view].view == view_rows[item.image_id,'dino',view].view,
                    'cross-specialist view identity')
        qwen = view_rows[item.image_id,'qwen','original']
        if qwen.view is not None:
            require(qwen.view == view_rows[item.image_id,'compact','original'].view, 'Qwen original view identity')
    for key, row in validated.items():
        if key.purpose == 'cold':
            require(row.view == view_rows[key.image_id,key.model,'original'].view,
                    'cold original view identity')
    return AnalysisData(admission,collection,
                        tuple(validated[k] for k in expected if k.purpose == 'production'),
                        tuple(validated[k] for k in expected if k.purpose == 'cold'))
