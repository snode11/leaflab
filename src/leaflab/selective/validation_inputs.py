"""Immutable diagnostic inputs. Eligibility is not native execution authority."""
from dataclasses import asdict, dataclass
import hashlib
import json
from pathlib import Path, PurePosixPath
import re

from leaflab.inference.contracts import LABELS, canonical
from .contracts import BANK_ID, TASK_TEXTS, CONTRAST_TEXTS, probabilities, finite

STAGES = ('not_attempted','success','invalid_image','invalid_score','unavailable',
          'failed','cancelled','interrupted')
LIMITS = dict(total_seconds=7200, rss_bytes=4*2**30, output_bytes=512*2**20,
              min_free_bytes=15*2**30)
KIND = 'transductive-selective-diagnostic'


def require(value, reason='diagnostic_integrity'):
    if not value:
        raise ValueError(reason)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def text(value):
    require(type(value) is str and bool(value) and len(value.encode('utf-8')) <= 4096)
    return value


def decode(raw):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            require(key not in result, 'duplicate_key')
            result[key] = value
        return result
    try:
        value = json.loads(raw, object_pairs_hook=unique,
                           parse_constant=lambda _: require(False, 'nonfinite_json'))
        canonical(value)
        return value
    except (TypeError, UnicodeError, json.JSONDecodeError):
        raise ValueError('diagnostic_json') from None


@dataclass(frozen=True)
class PanelRow:
    sample_id: str
    source_id: str
    component_id: str
    original_group_id: str
    scope: str
    true_label: str | None
    scope_reason: str
    fold: int
    image_sha256: str
    image_relative_path: str
    original_item_json: str

    def __post_init__(self):
        for value in (self.sample_id,self.source_id,self.component_id,self.original_group_id,self.scope_reason):
            text(value)
        require(self.scope in ('S','U','unknown'))
        require(self.true_label in LABELS if self.scope == 'S' else self.true_label is None)
        require(type(self.fold) is int and self.fold in range(3))
        require(type(self.image_sha256) is str and re.fullmatch('[0-9a-f]{64}',self.image_sha256))
        path = PurePosixPath(text(self.image_relative_path))
        require(not path.is_absolute() and '..' not in path.parts and str(path) == self.image_relative_path)
        item = decode(self.original_item_json)
        require(canonical(item) == self.original_item_json and item['image_id'] == self.sample_id
                and item['group_id'] == self.original_group_id and item['dataset_id'] == self.source_id
                and item['image_sha256'] == self.image_sha256 and type(item['label_id']) is str
                and bool(item['label_id']))
        if self.scope == 'S':
            require(item['label_id'] == self.true_label and item['split'] == 'train')


@dataclass(frozen=True)
class ScoreRow:
    sample_id: str
    scope_status: str
    specialist_status: str
    cosines: tuple | None
    probabilities: tuple | None
    predicted_label: str | None
    scope_identity_json: str | None
    specialist_identity_json: str | None

    def __post_init__(self):
        text(self.sample_id)
        require(self.scope_status in STAGES and self.specialist_status in STAGES)
        if self.scope_status == 'success':
            require(type(self.cosines) is tuple and len(self.cosines) == 10
                    and all(finite(x) and -1.00001 <= x <= 1.00001 for x in self.cosines))
        else:
            require(self.cosines is None and self.scope_identity_json is None)
        if self.specialist_status == 'success':
            require(type(self.probabilities) is tuple)
            p = probabilities(self.probabilities)
            require(self.predicted_label == LABELS[max(range(3),key=p.__getitem__)])
        else:
            require(self.probabilities is None and self.predicted_label is None
                    and self.specialist_identity_json is None)
        for status, identity in ((self.scope_status,self.scope_identity_json),
                                 (self.specialist_status,self.specialist_identity_json)):
            if status == 'success':
                value = decode(identity)
                require(type(value) is dict and bool(value) and canonical(value) == identity)


def panel_inputs(rows, *, held_rows, generated, input_sha256s=None, producer_pins=None):
    require(type(generated) is bool)
    pins = dict(input_sha256s or {})
    require(all(type(k) is str and type(v) is str and re.fullmatch('[0-9a-f]{64}',v)
                for k,v in pins.items()))
    required = ('protocol','admission','bindings','ledger','adjudication','inventory','source_rows','eligibility')
    require(generated or set(required).issubset(pins))
    result = dict(schema_version=1, artifact_kind=KIND,
        bank=dict(bank_id=BANK_ID, task_texts=list(TASK_TEXTS), contrast_texts=list(CONTRAST_TEXTS)),
        panel=[asdict(row) for row in rows], held_rows=list(held_rows),
        selection=[dict(sample_id=r.sample_id, component_id=r.component_id, fold=r.fold)
                   for r in rows if r.scope == 'U'], limits=dict(LIMITS),
        formulas=dict(cdf='count-leq-image-weighted-v1',candidate='min-global-marginal-cdfs',
            tie='20261007|diagnostic-tie-v1|',weights='1/(K*G_h*n_g)',
            bootstrap_seed=20261007,bootstrap_replicates=10000),
        verification='generated' if generated else 'native-not-released',
        input_sha256s=pins, runtime_pins={}, held_stream_sha256s={},fold_receipt_sha256s={},
        fold_checkpoint_pins={},producer_source_sha256s={},runner_source_sha256s={})
    for key in required:
        result[key+'_sha256'] = pins.get(key,sha(('generated:'+key).encode()))
    if producer_pins is not None:
        allowed={'runtime_pins','held_stream_sha256s','fold_receipt_sha256s','fold_checkpoint_pins',
                 'producer_source_sha256s','runner_source_sha256s'}
        require(type(producer_pins) is dict and set(producer_pins)==allowed,'native_producer_pins')
        result.update(decode(canonical(producer_pins)))
    return result


@dataclass(frozen=True)
class DeclaredPanel:
    rows: tuple[PanelRow, ...]
    input_json: str
    generated: bool

    def __post_init__(self):
        require(type(self.generated) is bool and type(self.rows) is tuple and bool(self.rows))
        require(all(type(r) is PanelRow for r in self.rows))
        require(len({r.sample_id for r in self.rows}) == len(self.rows))
        owners, folds = {}, {}
        for row in self.rows:
            require(owners.setdefault(row.component_id,row.source_id) == row.source_id,'multiple_scored_sources')
            require(folds.setdefault(row.component_id,row.fold) == row.fold,'component_fold_conflict')
            if self.generated:
                require(row.sample_id.startswith('generated:') and row.component_id.startswith('generated:'))
        inputs = decode(self.input_json)
        require(canonical(inputs) == self.input_json and inputs['artifact_kind'] == KIND)
        require(set(inputs) == set(panel_inputs(self.rows,held_rows=(),generated=True)))
        require(type(inputs['schema_version']) is int and inputs['schema_version']==1)
        require(inputs['limits']==LIMITS and inputs['formulas']==panel_inputs(
            self.rows,held_rows=(),generated=True)['formulas'])
        require(all(type(v) is str and re.fullmatch('[0-9a-f]{64}',v)
                    for v in inputs['input_sha256s'].values()))
        expected=panel_inputs(self.rows,held_rows=(),generated=True,input_sha256s=inputs['input_sha256s'])
        for key in ('protocol','admission','bindings','ledger','adjudication','inventory','source_rows','eligibility'):
            require(inputs[key+'_sha256']==expected[key+'_sha256'],'pin_binding_changed')
        for key in ('held_stream_sha256s','fold_receipt_sha256s','producer_source_sha256s','runner_source_sha256s'):
            require(type(inputs[key]) is dict and all(type(k) is str and type(v) is str
                and re.fullmatch('[0-9a-f]{64}',v) for k,v in inputs[key].items()),'pin_map_schema')
        require(inputs['selection']==[dict(sample_id=r.sample_id,component_id=r.component_id,fold=r.fold)
            for r in self.rows if r.scope=='U'])
        require(inputs['panel'] == [asdict(row) for row in self.rows])
        require(inputs['bank'] == dict(bank_id=BANK_ID,task_texts=list(TASK_TEXTS),
                                      contrast_texts=list(CONTRAST_TEXTS)))
        require(inputs['verification'] == ('generated' if self.generated else 'native-not-released'))
        if not self.generated:
            require(sum(r.scope == 'S' for r in self.rows) == 580)
            require(len({r.component_id for r in self.rows if r.scope=='S'})==452)
            require(all(inputs[k] for k in ('held_stream_sha256s','fold_receipt_sha256s',
                'fold_checkpoint_pins','producer_source_sha256s','runner_source_sha256s','runtime_pins')),
                'complete_native_pins_required')
        require(sum(r.scope == 'U' for r in self.rows) <= 60)
        held = {x['image_id']:x for x in inputs['held_rows']}
        require(len(held) == len(inputs['held_rows']))
        require(set(held) == {r.sample_id for r in self.rows if r.scope == 'S'})
        for row in self.rows:
            if row.scope != 'S':
                continue
            value = held[row.sample_id]
            require(value['labels'] == list(LABELS) and value['fold'] == row.fold
                    and type(value['fold']) is int and value['arm'] == 'cross_source'
                    and value['synthetic'] is False and value['image_sha256'] == row.image_sha256
                    and value['label_id'] == row.true_label and value['group_id'] == row.original_group_id
                    and value['dataset_id'] == row.source_id)
            p = probabilities(value['probabilities'])
            require(value['predicted_label'] == LABELS[max(range(3),key=p.__getitem__)])


def compose_eligibility(admission, bindings, ledger, adjudication):
    # Only the two exact sparse selectors are composable, not closure_complete.
    canonical([admission,bindings,ledger,adjudication])
    overlay = adjudication['sparse_eligibility_overlay']
    require(set(overlay)=={'preserve_original_files','composition','source_spanning_selector',
        'exact_leaf_gap_selector','expected_distinct_overridden_ids','all_other_dispositions_unchanged',
        'unknown_or_new_conflicts'} and overlay['preserve_original_files'] is True)
    a, b = overlay['source_spanning_selector'], overlay['exact_leaf_gap_selector']
    require(a == dict(file='outputs/selective_prediction/preparation_20261008/resolution_ledger.json',
        array='cross_source_components',predicate='emitted_component_id is not null',
        component_id_field='emitted_component_id',image_id_fields=['parent_roles.S','parent_roles.U'],
        expected_components=215,expected_S_ids=154,expected_U_ids=76,
        new_disposition='eligible-for-proposed-conditional-development',
        override_reason_only='Historical source-spanning ancestry refusal; scored-member source is unique and all ancestral links remain intact.'))
    require(b == dict(file='outputs/selective_prediction/preparation_20261008/resolution_ledger.json',
        array='plantvillage_leaf_joins',image_id_field='image_id',component_id_field='emitted_component_id',
        expected_unique_ids=44,new_disposition='eligible-for-proposed-conditional-development',
        override_reason_only='Historical positive exact-leaf-join requirement, not any actual unresolved known edge. Historical closure_complete=false stays unchanged and is not a biological-independence certificate.'))
    require((a['expected_components'],a['expected_S_ids'],a['expected_U_ids'],
             b['expected_unique_ids'],overlay['expected_distinct_overridden_ids']) == (215,154,76,44,274))
    require(overlay['all_other_dispositions_unchanged'] is True)
    records = {x['image_id']:x for x in admission['records']}
    components = {x['component_id']:x for x in admission['known_components']}
    bound = {x['component_id']:x for x in bindings['known_component_bindings']}
    require(len(records) == len(admission['records']) and len(components) == len(admission['known_components'])
            and len(bound) == len(bindings['known_component_bindings']))
    selected = [x for x in ledger['cross_source_components'] if x['emitted_component_id'] is not None]
    require(len(selected) == 215 and len({x['emitted_component_id'] for x in selected}) == 215)
    scopes = {'S':set(), 'U':set()}
    for entry in selected:
        component = entry['emitted_component_id']
        require(component in components and component in bound)
        c, producer = components[component], bound[component]
        require(not c.get('fold_conflict') and not producer.get('fold_conflict')
                and len(set(c['held_folds'])) <= 1 and not entry.get('unresolved_asserted_edge')
                and c['held_folds']==producer['held_folds']==entry['heldfolds'])
        require(len(set(entry['proposed_scored_sources'])) == 1)
        for scope, key in (('S','supported_ids'),('U','unsupported_ids')):
            ids = entry['parent_roles'][scope]
            require(len(set(ids)) == len(ids) and set(ids) == set(c[key]))
            for identity in ids:
                require(identity in records and records[identity]['component_id'] == component
                        and identity in c['all_known_member_ids'] and identity not in scopes[scope]
                        and records[identity]['status']=='quarantined'
                        and records[identity]['role']==('supported-development-candidate'
                            if scope=='S' else 'unsupported-nonleaf-candidate'))
                scopes[scope].add(identity)
    require((len(scopes['S']),len(scopes['U'])) == (154,76))
    leaf = ledger['plantvillage_leaf_joins']
    require(len(leaf) == 44 and len({x['image_id'] for x in leaf}) == 44)
    for x in leaf:
        require(x['image_id'] in records and records[x['image_id']]['component_id'] == x['emitted_component_id']
                and x['emitted_component_id'] in components and not x['known_held_fold_conflict']
                and records[x['image_id']]['role']=='supported-development-candidate'
                and records[x['image_id']]['status']=='quarantined')
        c=components[x['emitted_component_id']]; producer=bound[x['emitted_component_id']]
        require(not c['fold_conflict'] and not producer['fold_conflict']
                and c['held_folds']==producer['held_folds']==[x['held_fold']]
                and type(x['held_fold']) is int and x['held_fold']==records[x['image_id']]['held_fold'],
                'leaf_fold_conflict')
    override = scopes['S'] | scopes['U'] | {x['image_id'] for x in leaf}
    require(len(override) == 274)
    return dict(overridden_ids=sorted(override), eligible_ids=sorted(override | {
        x['image_id'] for x in records.values() if x['status'] == 'admitted-for-proposed-development'}))


def select_generated_u(components):
    require(type(components) is tuple and len({r['component_id'] for r in components}) == len(components))
    for row in components:
        require(row['component_id'].startswith('generated:') and row['unsupported_ids']
                and all(x.startswith('generated:') for x in row['unsupported_ids']))
        require(len(set(row['held_folds'])) <= 1)
    ordered = sorted(components,key=lambda r:(sha(('selective_u_order_v1\0'+r['component_id']).encode()),r['component_id']))
    return tuple(dict(row, sample_id=min(row['unsupported_ids']), fold=row['held_folds'][0]
        if row['held_folds'] else int(sha(('selective_u_fold_v1\0'+row['component_id']).encode()),16)%3)
        for row in ordered[:60])


def freeze_panel(*, documents, held_rows, selected_u, input_sha256s, generated=False, producer_pins=None):
    eligible = compose_eligibility(**{key:documents[key] for key in ('admission','bindings','ledger','adjudication')})
    require(set(documents['inventory']) <= {'schema_version','image_root','items','labels','seed',
        'source_cohort','source_cohort_sha256','source_roles','synthetic'})
    inventory = {x['image_id']:x for x in documents['inventory']['items']}
    require(len(inventory)==len(documents['inventory']['items']))
    records = {x['image_id']:x for x in documents['admission']['records']}
    components = {c['component_id']:c for c in documents['admission']['known_components']}
    chosen = {x['sample_id']:x for x in selected_u}
    supported = {x['image_id']:x for x in held_rows}
    require(len(chosen) == len(selected_u) and len(supported) == len(held_rows))
    require(len(selected_u)<=60 and len({x['component_id'] for x in selected_u})==len(selected_u))
    require(set(supported)|set(chosen) <= set(eligible['eligible_ids']))
    require(set(supported)=={r['image_id'] for r in records.values()
                            if r['role']=='supported-development-candidate'})
    eligible_components=[c for c in components.values() if any(
        identity in eligible['eligible_ids'] for identity in c['unsupported_ids'])]
    ordered=sorted(eligible_components,key=lambda c:(sha(
        ('selective_u_order_v1\0'+c['component_id']).encode()),c['component_id']))[:60]
    require([x['component_id'] for x in selected_u]==[c['component_id'] for c in ordered],
            'finalized_u_selection_changed')
    family=documents['bindings']['folds']
    require(len(family)==3 and {x['fold'] for x in family}=={0,1,2},'complete_unique_fold_family')
    all_ids=[identity for fold in family for identity in fold['held_ids']]
    require(len(all_ids)==len(set(all_ids)) and set(all_ids)==set(supported),'full_disjoint_held_ids')
    require({fold['fold']:len(fold['held_ids']) for fold in family}=={0:197,1:193,2:190},'original_held_counts')
    for fold in family:
        require(type(fold['fold']) is int and fold['fold'] in range(3)
                and fold['labels']==list(LABELS) and fold['arm']=='cross_source')
        require(set(fold['held_ids'])=={x['image_id'] for x in held_rows if x['fold']==fold['fold']})
    for identity,x in chosen.items():
        require(identity in records and x['component_id']==records[identity]['component_id'])
        c=components[x['component_id']]
        require(identity==min(c['unsupported_ids']) and identity in documents['eligibility']['excluded_image_ids'])
        inherited={records[s]['held_fold'] for s in c['supported_ids']}
        require(len(inherited)<=1)
        expected=next(iter(inherited)) if inherited else int(sha(
            ('selective_u_fold_v1\0'+c['component_id']).encode()),16)%3
        require(type(x['fold']) is int and x['fold']==expected)
    rows = []
    for identity in sorted(set(supported)|set(chosen)):
        item, record = inventory[identity], records[identity]
        scope = 'S' if identity in supported else 'U'
        fold = record['held_fold'] if scope == 'S' else chosen[identity]['fold']
        rows.append(PanelRow(identity,item['dataset_id'],record['component_id'],item['group_id'],scope,
            item['label_id'] if scope == 'S' else None, 'retained tomato leaf' if scope=='S'
            else text(documents['eligibility']['rule']),fold,item['image_sha256'],
            item['image_path'],canonical(item)))
    rows = tuple(rows)
    return DeclaredPanel(rows,canonical(panel_inputs(rows,held_rows=held_rows,generated=generated,
                                                   input_sha256s=input_sha256s,producer_pins=producer_pins)),generated)


def read_panel_inputs(root: Path, request: dict) -> DeclaredPanel:
    # Do not read/traverse even small real authority until a future exact release.
    from .validation_runner import native_release
    native_release()
    raise ValueError('native_execution_unavailable')


def cached_identity(panel, row):
    """Bind saved S evidence to the exact frozen vector/row and producer pins."""
    require(row.scope=='S')
    inputs=decode(panel.input_json)
    held=next(x for x in inputs['held_rows'] if x['image_id']==row.sample_id)
    return canonical(dict(producer='original-held-compact',arm='cross_source',fold=row.fold,
        held_row_sha256=sha(canonical(held).encode()),
        held_stream_sha256=inputs['held_stream_sha256s'].get(str(row.fold)),
        fold_checkpoint_pin=inputs['fold_checkpoint_pins'].get(str(row.fold)),
        producer_source_sha256s=inputs['producer_source_sha256s']))
