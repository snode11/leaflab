"""Explicit, read-only projections of small retained scientific records.

This module transcribes validated summaries. It never reconstructs metrics,
loads predictions/models, replays a statistical procedure or repairs evidence.
"""
import hashlib
import json
import math
import re

from .catalog import (RECORDS, DOCUMENTS, EvidenceConflict, EvidenceSizeError,
                      read_allowed, decode_record, resolve_pointer, transport_rational)

LABELS = ('early_blight','late_blight','leaf_mold')
CONDITIONS = ('cross_source','finetune','frozen','supcon','qwen_pretrained','qwen_lora',
              'qwen8b_pretrained','qwen8b_lora','resnet50','efficientnet_b0','handcrafted_svm',
              'openclip','gemma4b','dino_b','dino_r')
DATASETS = {'plantcity':('PlantCity',842,(318,214,310),'external'),
            'plantseg':('PlantSeg',39,(19,6,14),'test'), 'imtiaz':('Imtiaz',59,(36,22,1),'external')}
COMPACT_SEEDS = (20260926,20260927,20260928)
BASES = (20260926,20261026,20261126)
SOURCES = ('comparison','presentation','dino','dino_source','dino_comparators',
           'dino_provenance','cpu_b','cpu_compact','app_compact')
DEFINITIONS = {
    'accuracy':'correct / all governed images; invalid/error outputs remain in denominator',
    'comparability':'Exact matched image/organ/truth/group population, not equal training budget/architecture/precision/input transform; single checkpoints are not three-seed means.',
    'dataset_policy':'Separate PlantSeg test39, PlantCity external842, Imtiaz external59. No pooled external headline.',
    'macro_f1':'Unweighted mean over all three frozen labels of 2TP/(2TP+FP+FN), zero if denominator zero; no supported-only shortcut',
    'seed_sd':'Sample SD with n-1 denominator across three training seeds on same images; not a confidence interval or sampling uncertainty.',
    'units':'Accuracy/F1/SD are fractions in [0,1]; multiply by100 for percent. Paired accuracy_delta and macro_f1_delta are signed fractional differences (after minus before); multiply by100 for percentage points.',
}
LIMITS = ['Examined panels, not pristine confirmation or field diagnosis.',
          'Training budgets, architecture, precision and seed lists differ.',
          'No healthy/unknown rejection, treatment or automatic model-promotion claim.']
E_NOTE = 'E balances correctness within groups, equal groups within source/class cells, then six equal cells.'
COMPLETION = (
    "The retained campaign records writer completion as false. The separate retained "
    "independent closeout records writer completion as true, native exit code0, and "
    "cleanup ok=true, remaining=0, unknown=false. Main's accepted readout attributes "
    "the later completion to independent live ACK/exit/cleanup. Both historical records "
    "remain unchanged; this view neither observes current operation nor proves model readiness.")
COMPLETION_FIELDS = (
    ('/campaign/writer_completion_confirmed',False),
    ('/independent_closeout/writer_completion_confirmed',True),
    ('/independent_closeout/native_exit_code',0),
    ('/independent_closeout/cleanup/ok',True),
    ('/independent_closeout/cleanup/remaining',0),
    ('/independent_closeout/cleanup/unknown',False),
)


def require(condition):
    if not condition:
        raise ValueError('Invalid retained research contract.')


def equal(actual, expected):
    """JSON type/value equality, including bool/int and nested null distinctions."""
    if json.dumps(actual,sort_keys=True,allow_nan=False) != json.dumps(expected,sort_keys=True,allow_nan=False):
        raise EvidenceConflict('Retained research binding conflicts.')


def integer(value, maximum=2**53-1):
    require(type(value) is int and 0 <= value <= maximum)
    return value


def fraction(value, signed=False, nullable=False):
    if value is None and nullable:
        return None
    require(type(value) in (int,float) and math.isfinite(value) and (-1 if signed else 0) <= value <= 1)
    return value


def text(value, cap=2048):
    require(type(value) is str and 0 < len(value) <= cap)
    value.encode('utf-8')
    require(not any(ord(c)<32 and c not in '\n\t' for c in value))
    require(not any(x in value for x in ('/Users/','/home/','/private/','/root/','file://')))
    return value


def digest(value):
    require(type(value) is str and re.fullmatch('[0-9a-f]{64}',value) is not None)
    return value


def provenance(record_id, pointer='', checked=False):
    return dict(record_id=record_id,path=(RECORDS.get(record_id) or DOCUMENTS[record_id])[0],
                pointer=pointer,verification='small_file_binding_checked' if checked else 'retained_record_only')


class Records:
    """One-request byte/parse cache; never a persistent stale-success cache."""
    def __init__(self, root):
        self.root, self.raw, self.parsed = root, {}, {}

    def get(self, key):
        if key not in self.raw:
            self.raw[key] = read_allowed(self.root,key)
        if key not in self.parsed:
            self.parsed[key] = decode_record(self.raw[key])
        return self.parsed[key]

    def sha(self, key):
        self.get(key)
        return hashlib.sha256(self.raw[key]).hexdigest()

    def core(self):
        core = self.get('core')
        equal(core['schema_version'],1)
        equal(core['labels'],list(LABELS))
        equal(set_keys(core['datasets']), sorted(DATASETS))
        for key,(_,n,support,split) in DATASETS.items():
            row = core['datasets'][key]
            equal(row['n_images'],n); equal(row['class_support'],list(support)); equal(row['split'],split)
        equal(set_keys(core['sources']),sorted(SOURCES))
        for key in SOURCES:
            equal(core['sources'][key]['path'],RECORDS[key][0])
            digest(core['sources'][key]['sha256'])
        return core

    def source(self, key):
        require(key in SOURCES)
        core = self.core()
        value = self.get(key)
        equal(self.sha(key),core['sources'][key]['sha256'])
        return value

    def bound(self, binding, source, pointer, expected):
        equal(binding,dict(source=source,pointer=pointer))
        equal(resolve_pointer(self.source(source),pointer),expected)
        return provenance(source,pointer,True)


def set_keys(value):
    require(type(value) is dict)
    return sorted(value)


def section(project):
    failure = None
    try:
        data = project()
    except FileNotFoundError:
        failure = 'missing_evidence'
    except EvidenceSizeError:
        failure = 'oversize_evidence'
    except EvidenceConflict:
        failure = 'conflicting_evidence'
    except (PermissionError,OSError):
        failure = 'unsafe_evidence'
    except (ValueError,TypeError,KeyError,IndexError,UnicodeError,RecursionError,OverflowError):
        failure = 'invalid_evidence'
    if failure is not None:
        return dict(status='unavailable',reason_code=failure,data=None)
    return dict(status='available',reason_code=None,data=data)


def _row_bindings(dataset, index):
    """The accepted Compact, single-condition and DINO pointer families differ."""
    condition = CONDITIONS[index]
    targets = {}
    if index < 4 or index > 12:
        arm = 'B' if index==13 else 'R'
        for metric in ('accuracy','macro_f1'):
            prefix = (f'/dataset_panels/{dataset}/three_seed_summary/{condition}/{metric}' if index<4
                      else f'/summary/{dataset}/{arm}/{metric}')
            source = 'comparison' if index<4 else 'dino'
            targets[metric] = (source,prefix+'/mean')
            targets[metric+'_sample_sd'] = (source,prefix+'/sample_sd')
        if index>12:
            targets['n_images'] = ('dino',f'/metrics/{arm}-20260926/{dataset}/n')
            return targets
        fields = ('aggregation','correct_by_seed','n_images','seeds','valid_by_seed')
    else:
        source = 'comparison' if index<8 else 'presentation'
        prefix = (f'/dataset_panels/{dataset}/individual/{condition}' if index<8
                  else f'/added_condition_metric_details/{condition}/{dataset}')
        for metric in ('accuracy','macro_f1','correct','valid'):
            targets[metric] = (source,prefix+'/'+metric)
        fields = ('aggregation','n_images','accuracy_sample_sd','macro_f1_sample_sd')
        if index>=8: fields += ('seed',)
    for field in fields:
        target = 'n_images_each_seed' if index<4 and field=='n_images' else field
        targets[field] = ('presentation',f'/datasets/{dataset}/rows/{index}/{target}')
    return targets


def comparison(records):
    core = records.core()
    equal(core['metric_definitions'],DEFINITIONS)
    rows = core['rows']; require(type(rows) is list and len(rows)==45)
    panels = []
    for dataset_index,(dataset,(title,n,support,split)) in enumerate(DATASETS.items()):
        projected = []
        for index,condition in enumerate(CONDITIONS):
            row = rows[dataset_index*15+index]
            equal(row['condition_id'],condition); equal(row['dataset_id'],dataset)
            equal(row['n_images'],n)
            aggregate = index<4 or index>12
            equal(row['aggregation'],'three_training_seed_mean_sample_sd' if aggregate else 'single_retained_condition')
            targets = _row_bindings(dataset,index)
            equal(set_keys(row['bindings']),sorted(targets))
            evidence = {key:[records.bound(row['bindings'][key],source,pointer,row[key])]
                        for key,(source,pointer) in targets.items()}
            for metric in ('accuracy','macro_f1'):
                fraction(row[metric])
                if aggregate: fraction(row[metric+'_sample_sd'])
                else: equal(row[metric+'_sample_sd'],None)
            if aggregate:
                seeds = COMPACT_SEEDS if index<4 else BASES
                equal(row['seeds'],list(seeds))
                require(all(type(row[key]) is list for key in
                            ('correct_by_seed','valid_by_seed','individual_bindings')))
                require(len(row['correct_by_seed'])==len(row['valid_by_seed'])==len(row['individual_bindings'])==3)
                projected_seeds = list(seeds)
                correct_count = valid_count = None
                correct_by_seed, valid_by_seed = [], []
                for i,seed in enumerate(seeds):
                    correct = integer(row['correct_by_seed'][i],n)
                    valid = integer(row['valid_by_seed'][i],n); require(correct<=valid)
                    correct_by_seed.append(correct); valid_by_seed.append(valid)
                    arm = 'B' if index==13 else 'R'
                    source = 'comparison' if index<4 else 'dino'
                    pointer = (f'/dataset_panels/{dataset}/individual/{condition}.seed-{seed}' if index<4
                               else f'/metrics/{arm}-{seed}/{dataset}')
                    equal(row['individual_bindings'][i],dict(source=source,pointer=pointer))
                    individual = resolve_pointer(records.source(source),pointer)
                    equal(individual['n'],n); equal(individual['correct'],correct)
                    if index<4: equal(individual['valid'],valid)
                    else: equal(integer(individual['invalid'],n),n-valid)
                    evidence.setdefault('individual',[]).append(provenance(source,pointer,True))
            else:
                correct_count = integer(row['correct'],n)
                valid_count = integer(row['valid'],n)
                require(correct_count<=valid_count)
                projected_seeds = [integer(row['seed'])] if 'seed' in row else None
                correct_by_seed = valid_by_seed = None
            projected.append(dict(condition_id=condition,label=text(row['label'],160),
                aggregation=row['aggregation'],n_images=n,
                seeds=projected_seeds,correct=correct_count,valid=valid_count,
                correct_by_seed=correct_by_seed,valid_by_seed=valid_by_seed,accuracy_fraction=row['accuracy'],
                macro_f1_fraction=row['macro_f1'],accuracy_sample_sd_fraction=row['accuracy_sample_sd'],
                macro_f1_sample_sd_fraction=row['macro_f1_sample_sd'],evidence=evidence))
        panels.append(dict(dataset_id=dataset,title=title,split=split,n_images=n,
                           class_support=list(support),rows=projected))
    return dict(labels=list(LABELS),datasets=panels,metric_notes=list(DEFINITIONS.values()),
                limitations=LIMITS+['Imtiaz has one leaf-mold image.'],evidence=[provenance('core','/rows')])


def checkpoint(records, name):
    core = records.core(); row = core['primary_checkpoints'][name]
    equal(row['seed'],20260926)
    source = 'cpu_compact' if name=='compact' else 'cpu_b'
    evidence = []
    targets = {'seed':'seed' if name=='compact' else 'base_seed',
               'parameters':'total_parameters' if name=='compact' else 'parameter_count',
               'checkpoint_bytes':'checkpoint_bytes','checkpoint_sha256':'checkpoint_sha256'}
    equal(set_keys(row['bindings']),sorted(targets))
    for field,target in targets.items():
        evidence.append(records.bound(row['bindings'][field],source,'/'+target,row[field]))
    integer(row['parameters']); integer(row['checkpoint_bytes']); digest(row['checkpoint_sha256'])
    if name=='dino': equal(records.source('cpu_b')['arm'],'B')
    equal(set_keys(row['metrics']),sorted(DATASETS))
    metrics = []
    for dataset,(_,n,_,_) in DATASETS.items():
        m = row['metrics'][dataset]; equal(m['n'],n); integer(m['correct'],n)
        prefix = f'/deployment_primary/dataset_metrics/{dataset}' if name=='compact' else f'/metrics/B-20260926/{dataset}'
        target = 'presentation' if name=='compact' else 'dino'
        equal(set_keys(m['bindings']),sorted(('n','correct','accuracy','macro_f1')))
        for key in ('n','correct','accuracy','macro_f1'):
            evidence.append(records.bound(m['bindings'][key],target,prefix+'/'+key,m[key]))
        metrics.append(dict(dataset_id=dataset,n_images=n,correct=m['correct'],
                            accuracy_fraction=fraction(m['accuracy']),macro_f1_fraction=fraction(m['macro_f1'])))
    selection = 'Recorded DINO B seed20260926 engineering state, not the three-base mean.'
    if name=='compact':
        selected = core['primary_selection']
        evidence.append(records.bound({k:selected[k] for k in ('source','pointer')},
                                      'presentation','/deployment_primary/selection_rule',selected['value']))
        selection = text(selected['value'])
    return dict(condition_id='cross_source' if name=='compact' else 'dino_b',seed=row['seed'],
                parameters=row['parameters'],checkpoint_bytes=row['checkpoint_bytes'],
                checkpoint_sha256=row['checkpoint_sha256'],selection_note=selection,metrics=metrics,
                evidence=evidence,limitations=['Checkpoint storage is not working RAM or current model readiness.'])


def timing(records, name):
    source = {'dino_b':'cpu_b','compact_classifier':'cpu_compact','compact_application':'app_compact'}[name]
    core = records.core(); row = core['timing'][name]
    evidence = [records.bound(core['timing_bindings'][name],source,'',row)]
    equal(row['complete'],True)
    env = row['environment']; require(type(env) is dict)
    measurements=[]
    def add(key,label,value,unit,observations,scope):
        require(type(value) in (int,float) and math.isfinite(value) and value>=0)
        if observations is not None: integer(observations)
        measurements.append(dict(id=key,label=label,value=value,unit=unit,observations=observations,scope=scope))
    if name=='dino_b':
        equal(row['arm'],'B'); equal(row['base_seed'],20260926)
        require(type(row['panel_image_ids']) is list and len(row['panel_image_ids'])==12)
        equal(row['timed_passes'],2)
        for loop in ('model_only_ms','end_to_end_ms'):
            equal(row[loop]['n'],24)
            for q in ('p50','p95'):
                add(loop.removesuffix('_ms')+'_'+q+'_ms',loop+' '+q,row[loop][q],'ms',24,
                    'Separate 24-observation loop over 12 source images; do not combine percentiles.')
        add('cold_restore_seconds','Cold restore',row['cold_restore_seconds'],'seconds',None,'Cold model restore')
        add('peak_process_rss_bytes','Peak process RSS',row['peak_process_rss_bytes'],'bytes',None,'Process memory')
        hardware_fields=row.get('hardware',{}); require(type(hardware_fields) is dict)
        hardware=hardware_fields.get('cpu'); precision=env.get('dtype'); device=env.get('device')
        title='DINO B'; scope=text(row['scope'])
        exclusions=['Preprocessing plus forward is not browser/application latency.']
    elif name=='compact_classifier':
        equal(row['seed'],20260926); equal(row['repeats'],20); equal(row['warmup_repeats'],3); equal(row['view_count'],10)
        scope=text(row['timing_scope']); title='Compact classifier'
        for key in ('median_seconds','p95_seconds','load_seconds'):
            add(key,key,row[key],'seconds',20 if key!='load_seconds' else None,'One fixed source image, ten views')
        for key in ('repeats','warmup_repeats'): add(key,key,integer(row[key]),'count',None,'Retained loop count')
        hardware=env.get('processor'); precision=env.get('precision'); device=env.get('device')
        exclusions=['Load and warmup excluded from repeated timing; not throughput or field accuracy.']
    else:
        scope=text(row['timing_scope']); title='Compact reference-assisted application'
        add('cold_runtime_load_ms','Cold runtime load',row['cold_runtime_load_ms'],'ms',None,'Runtime construction')
        for key in ('automatic','focus','search'):
            add(key+'_p95_ms',key+' worst-case p95',row['worst_case_p95_ms'][key+'_ms'],'ms',None,
                'Retained older application panel; not the current description operation')
        model=row['model']; require(type(model) is dict)
        hardware=env.get('cpu'); precision=model.get('dtype'); device=model.get('device')
        exclusions=[text(row['exclusions'])]
    return dict(title=title,hardware=text(hardware,160) if hardware is not None else None,
                precision=text(precision,80) if precision is not None else None,
                device=text(device,80) if device is not None else None,scope=scope,exclusions=exclusions,
                measurements=measurements,evidence=evidence,
                limitations=['Different measurement scopes; no common speed ranking or ratio.'])


def scalar(value, signed=False):
    return dict(kind='scalar',value=fraction(value,signed))


def metric(record, pointer, arm, contrast, name, value, sd=None, by_base=None):
    return dict(id=(arm or contrast)+'.'+name,arm=arm,contrast=contrast,metric=name,
                unit='fraction_delta' if contrast else 'fraction',value=value,
                sample_sd=scalar(sd) if sd is not None else None,by_base=by_base,
                evidence=[provenance(record,pointer)])


def interval(row, contrast, *, anchored=False):
    equal(row['replicates'],10000); equal(row['seed'],20260925)
    equal(row['n_groups' if anchored else 'group_count'],452)
    equal(row['strata' if anchored else 'strata_count'],18)
    values=row['E_delta_ci95']; require(type(values) is list and len(values)==2)
    low,high=(fraction(v,True) for v in values); require(low<=high)
    return dict(kind='retained_conditional_bootstrap',contrast=contrast,metric='balanced_E',
                low=scalar(low,True),high=scalar(high,True),replicates=10000,seed=20260925,
                scope_note='Conditional paired-group descriptive interval, 452 groups/18 strata; not retraining uncertainty, significance or promotion.')


def study_base(title, mechanism, control, status, record):
    return dict(title=title,mechanism=mechanism,control=control,
        population=dict(scope='Source development only',n_images=580,n_groups=452,
            excluded_validation_images=138,excluded_comparison_images=940,
            exposure_note='Exposed source population; excludes Rachin; repeats are not independent images.'),
        recorded_status=status,adoption='No automatic model promotion.',
        execution_evidence=dict(basis='retained_record_only',statement='Retained source-development evidence; not a new execution.',
                                provenance=[provenance(record)]),
        metrics=[],rules=[],references=[],uncertainty=dict(kind='not_available',reason='No accepted interval in this projection.'),
        limitations=[E_NOTE,'Source-only results are not additional comparison rows.'],evidence=[provenance(record)])


def anchored(records):
    core=records.core(); row=core['anchoring_source_contrast']
    binding=records.bound(core['anchoring_binding'],'dino_source','/primary',row)
    value=study_base('Anchored DINO','Anchored R minus plain B; '+E_NOTE,'Plain DINO B',
                     'retained_source_contrast','dino_source')
    value['evidence']=[binding]
    for name in ('accuracy','macro_f1','E'):
        m=row[name]
        value['metrics'].append(metric('dino_source','/primary/'+name,None,'R-B',
            'balanced_E' if name=='E' else name,scalar(m['mean'],True),m['sample_sd']))
    value['uncertainty']=interval(row['bootstrap'],'R-B',anchored=True)
    value['limitations'].append('Conditional interval and seed sample SD are different uncertainties.')
    return value


GEOMETRY_RULES = ('base_consistency','cell_harm_safeguards','f1_safeguards','mean_mechanism_gain','total_method_safeguard')
PATCH_RULES = ('accuracy_nonloss','base_E_floor','cell_harm_floor','macro_f1_nonloss','mean_E_gain','two_positive_bases')


def gate_records(records, study, status, fits, rules):
    gate=records.get(study+'_gate'); complete=records.get(study+'_complete'); backup=records.get(study+'_backup')
    for row in (gate,complete,backup): equal(row['schema_version'],1); equal(row['status'],status)
    equal(gate['complete'],True); equal(complete['complete'],True); equal(backup['verified'],True)
    equal(gate['n_images'],580); equal(gate['n_groups'],452)
    equal(backup['checkpoints'],fits); equal(backup['held_streams'],fits); equal(backup['comparison_streams'],0)
    equal(digest(complete['source_gate_sha256']),records.sha(study+'_gate'))
    equal(set_keys(gate['rules']),sorted(rules))
    for rule in rules: equal(gate['rules'][rule],study=='patch' and rule=='two_positive_bases')
    return gate,complete,backup


def geometry(records):
    gate,complete,_=gate_records(records,'geometry','no_go_source_development',27,GEOMETRY_RULES)
    row=records.get('geometry_audit'); equal(row['schema_version'],1); equal(row['status'],gate['status'])
    equal(row['rules'],gate['rules'])
    for key,expected in [('unique_images',580),('unique_groups',452),('source_fits',27),
                          ('comparison_not_accessed',940),('validation_excluded',138)]:
        equal(row['denominators'][key],expected)
    equal(digest(row['provenance']['source_gate_raw_sha256']),records.sha('geometry_gate'))
    for key in ('config_sha256','producer_sha256'):
        equal(digest(row['provenance'][key]),digest(complete[key]))
    value=study_base('Geometry study','Learned pooling and geometry consistency; '+E_NOTE,
                     'Mean pooling M; learned pooling A; geometry C',row['status'],'geometry_audit')
    for arm in ('M','A','C'):
        for name in ('accuracy','macro_f1','E'):
            m=row['aggregate'][arm][name]
            value['metrics'].append(metric('geometry_audit',f'/aggregate/{arm}/{name}',arm,None,
                'balanced_E' if name=='E' else name,scalar(m['mean']),m['sample_sd']))
    for contrast in ('A-M','C-A','C-M'):
        for name in ('accuracy','macro_f1','E'):
            m=row['mean_deltas'][contrast][name]
            if name=='E': equal(m['exact'],gate['contrasts'][contrast]['mean'])
            value['metrics'].append(metric('geometry_audit',f'/mean_deltas/{contrast}/{name}',None,contrast,
                'balanced_E' if name=='E' else name,scalar(m['value'],True)))
    for key in ('E_delta_ci95','replicates','seed','group_count','strata_count'):
        equal(row['bootstrap'][key],gate['bootstrap'][key])
    value['uncertainty']=interval(row['bootstrap'],'C-A')
    value['rules']=[dict(id=r,passed=gate['rules'][r],evidence=[provenance('geometry_gate','/rules/'+r)])
                    for r in GEOMETRY_RULES]
    value['execution_evidence']['statement']='Retained complete source no-go; 27 fits/held streams, zero comparison streams; all five rules false.'
    value['evidence'] += [provenance('geometry_gate','',True),provenance('geometry_complete'),provenance('geometry_backup')]
    value['limitations'].append('Positive A−M diagnostic does not reverse the failed C gate or compare with deployed DINO.')
    return value


def patch(records):
    row,_,_=gate_records(records,'patch','complete_source_no_go',18,PATCH_RULES)
    value=study_base('Patch study','Mean versus top-40 class-score pooling; '+E_NOTE,
                     'patch_mean_cls',row['status'],'patch_gate')
    groups=[(arm,None,row['summaries'][arm],'/summaries/'+arm) for arm in ('patch_mean_cls','patch_top40_cls')]
    groups.append((None,'top40-mean',row['delta'],'/delta'))
    for arm,contrast,group,prefix in groups:
        for name in ('accuracy','F1','E'):
            m=group[name]; equal(set_keys(m['by_base']),[str(s) for s in BASES])
            by_base=[dict(base_seed=seed,value=transport_rational(m['by_base'][str(seed)],signed=contrast is not None))
                     for seed in BASES]
            value['metrics'].append(metric('patch_gate',prefix+'/'+name,arm,contrast,
                {'F1':'macro_f1','E':'balanced_E'}.get(name,name),
                transport_rational(m['mean'],signed=contrast is not None),m['sample_sd'],by_base))
    value['rules']=[dict(id=r,passed=row['rules'][r],evidence=[provenance('patch_gate','/rules/'+r)]) for r in PATCH_RULES]
    value['execution_evidence']['statement']='Retained complete source no-go; 18 fits/held streams, zero comparison streams; only two_positive_bases met.'
    value['uncertainty']['reason']='No independent post-run statistical audit/interval identified; code review is not results acceptance.'
    value['evidence'] += [provenance('patch_complete'),provenance('patch_backup')]
    return value


def second_opinion(records):
    row=records.get('second_opinion'); equal(row['schema_version'],1)
    for pointer,expected in COMPLETION_FIELDS: equal(resolve_pointer(row,pointer),expected)
    for key,expected in [('cached_ancestry_leakage',True),('measured_routed_latency',False),
                          ('scientific_success_gate',False),('bootstrap',None)]:
        equal(row['scientific_limits'][key],expected)
    equal(row['evaluation_uncertainty'],None)
    equal(row['cost_header']['cost_kind'],'estimated_component_replay')
    equal(row['cost_header']['native_latency'],False); equal(row['cost_header']['success_gate'],False)
    require(type(row['costs']) is list and 0<len(row['costs'])<=100)
    for cost in row['costs']: equal(cost['complete'],False); equal(cost['router_seconds'],None)
    populations=(('all',580,452),('source:plantseg',154,142),('source:plantvillage',426,310))
    require(type(row['population']) is list)
    for panel,n,groups in populations:
        matches=[p for p in row['population'] if p['panel']==panel]; require(len(matches)==1)
        equal(matches[0]['images'],n); equal(matches[0]['groups'],groups)
    value=study_base('Source-only second opinion','Benefit before expert calls versus confidence selection',
                     'Specialist-only and always-Qwen references','completed_source_negative','second_opinion')
    require(type(row['reference_details']) is list and len(row['reference_details'])==42)
    for start,policy,budget in ((0,'benefit:S',0.2),(18,'benefit:S+D+A+T',0.2),(24,'confidence',0.2),
                                (36,'specialist',0.0),(39,'qwen',1.0)):
        for offset,(panel,n,groups) in enumerate(populations):
            r=row['reference_details'][start+offset]
            equal(r['policy'],policy); equal(r['panel'],panel); equal(r['budget'],budget)
            equal(r['n'],n); equal(r['n_groups'],groups)
            for key in ('calls','correct','corrections','harms'): integer(r[key],n)
            require(type(r['net']) is int and -n<=r['net']<=n)
            value['references'].append(dict(policy=policy,panel=panel,budget_fraction=budget,n_images=n,
                n_groups=groups,calls=r['calls'],correct=r['correct'],corrections=r['corrections'],harms=r['harms'],net=r['net'],
                accuracy_fraction=fraction(r['accuracy']),macro_f1_fraction=fraction(r['macro_f1'],nullable=True),
                pooled_gain_fraction=fraction(r['pooled_gain'],True),weighted_gain_fraction=fraction(r['weighted_gain'],True),
                evidence=[provenance('second_opinion',f'/reference_details/{start+offset}')]))
    value['execution_evidence']=dict(basis='separate_retained_completion_records',statement=COMPLETION,
        provenance=[provenance('second_opinion',p) for p,_ in COMPLETION_FIELDS]+[provenance('second-opinion-narrative')])
    value['adoption']='Retain specialist-only default; no automatic Qwen override or router promotion.'
    value['limitations']=[
        'Weighted gain balances groups within source then equal sources, not six-cell E.',
        'Cached training ancestry crosses selector folds; exploratory, not leakage-free confirmation.',
        'Budget is a ceiling; reference JSON is not all budgets. Use the accepted all-arm table.',
        'Incomplete component replay costs; null router time is not zero; no measured routed latency or cost success.',
        'Declared null Macro-F1 convention is separate from the stored zero-convention variant.',
        'No causal diagnosis of Qwen output concentration, healthy screening or treatment claim.']
    value['uncertainty']['reason']='No bootstrap interval retained for this source-only study.'
    return value


def read_research_document(root, document_id):
    require(type(document_id) is str and document_id in DOCUMENTS)
    data=read_allowed(root,document_id)
    decoded=data.decode('utf-8'); require('\x00' not in decoded)
    # Accepted textual downloads are not an operator-file export mechanism.
    require(not any(x in decoded for x in ('/Users/','/home/','/private/','/root/','file://')))
    _,_,mime,filename=DOCUMENTS[document_id]
    return data,mime,filename


def build_research_snapshot(root):
    records=Records(root)
    return dict(schema_version=1,read_only=True,comparison=section(lambda:comparison(records)),
        checkpoints={key:section(lambda name=name:checkpoint(records,name)) for key,name in [('compact','compact'),('dino_b','dino')]},
        timing={**{name:section(lambda name=name:timing(records,name)) for name in ('dino_b','compact_classifier','compact_application')},
                'missing_measurements':['VLM CPU timing: Not measured in this record.',
                                        'Other condition sizes: Not measured in this record.']},
        source_studies={name:section(lambda project=project:project(records)) for name,project in
                        [('anchored_dino',anchored),('geometry',geometry),('patch',patch),('second_opinion',second_opinion)]},
        documents=[dict(id=key,title={'core-narrative':'Core comparison narrative',
                    'second-opinion-narrative':'Second-opinion accepted narrative',
                    'second-opinion-all-arms':'Second-opinion all-arm table'}[key],
                    url='/api/research/documents/'+key,mime=entry[2],filename=entry[3]) for key,entry in DOCUMENTS.items()],
        limitations=LIMITS.copy())
