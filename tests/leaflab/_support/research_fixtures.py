"""Generated small evidence only. No empirical files, models or images are read."""
import copy
import hashlib
import json

from leaflab.research.catalog import RECORDS, DOCUMENTS

LABELS = ['early_blight','late_blight','leaf_mold']
CONDITIONS = ['cross_source','finetune','frozen','supcon','qwen_pretrained','qwen_lora',
              'qwen8b_pretrained','qwen8b_lora','resnet50','efficientnet_b0','handcrafted_svm',
              'openclip','gemma4b','dino_b','dino_r']
DATASETS = {'plantcity':(842,[318,214,310],'external'),
            'plantseg':(39,[19,6,14],'test'), 'imtiaz':(59,[36,22,1],'external')}
COMPACT = [20260926,20260927,20260928]
BASES = [20260926,20261026,20261126]
DEFINITIONS = {
    'accuracy':'correct / all governed images; invalid/error outputs remain in denominator',
    'comparability':'Exact matched image/organ/truth/group population, not equal training budget/architecture/precision/input transform; single checkpoints are not three-seed means.',
    'dataset_policy':'Separate PlantSeg test39, PlantCity external842, Imtiaz external59. No pooled external headline.',
    'macro_f1':'Unweighted mean over all three frozen labels of 2TP/(2TP+FP+FN), zero if denominator zero; no supported-only shortcut',
    'seed_sd':'Sample SD with n-1 denominator across three training seeds on same images; not a confidence interval or sampling uncertainty.',
    'units':'Accuracy/F1/SD are fractions in [0,1]; multiply by100 for percent. Paired accuracy_delta and macro_f1_delta are signed fractional differences (after minus before); multiply by100 for percentage points.',
}
GEOMETRY_RULES = dict.fromkeys(['base_consistency','cell_harm_safeguards','f1_safeguards',
                              'mean_mechanism_gain','total_method_safeguard'],False)
PATCH_RULES = dict.fromkeys(['accuracy_nonloss','base_E_floor','cell_harm_floor',
                           'macro_f1_nonloss','mean_E_gain'],False) | {'two_positive_bases':True}


def put(value, pointer, item):
    parts = pointer.strip('/').split('/')
    for i, part in enumerate(parts[:-1]):
        next_list = parts[i+1].isdigit()
        if isinstance(value,list):
            while len(value) <= int(part): value.append({})
            value = value[int(part)]
        else:
            value = value.setdefault(part, [] if next_list else {})
    last = parts[-1]
    if isinstance(value,list):
        while len(value) <= int(last): value.append({})
        value[int(last)] = copy.deepcopy(item)
    else: value[last] = copy.deepcopy(item)


def path_for(root, record):
    return root/(RECORDS.get(record) or DOCUMENTS[record])[0]


def write_record(root, record, value):
    path = path_for(root,record)
    path.parent.mkdir(parents=True,exist_ok=True)
    raw = json.dumps(value,sort_keys=True,allow_nan=False).encode()
    path.write_bytes(raw)
    return hashlib.sha256(raw).hexdigest()


def read_record(root, record):
    return json.loads(path_for(root,record).read_bytes())


def mutate_record(root, record, edit, *, rebind=False):
    value = read_record(root,record); edit(value)
    digest = write_record(root,record,value)
    if rebind:
        core = read_record(root,'core'); core['sources'][record]['sha256'] = digest
        write_record(root,'core',core)


def write_research_fixture(root):
    docs = {key:{'schema_version':1} for key in RECORDS}
    core = docs['core']
    core.update(labels=LABELS.copy(),datasets={},rows=[],sources={},metric_definitions=DEFINITIONS.copy(),
                primary_checkpoints={},timing={},timing_bindings={})
    def bind(source,pointer,value):
        put(docs[source],pointer,value)
        return {'source':source,'pointer':pointer}
    for dataset,(n,support,split) in DATASETS.items():
        core['datasets'][dataset] = dict(n_images=n,class_support=support,split=split)
        for index,condition in enumerate(CONDITIONS):
            aggregate = index < 4 or index > 12
            seeds = COMPACT if index < 4 else BASES
            row = dict(condition_id=condition,dataset_id=dataset,label='Generated '+condition,
                       n_images=n,accuracy=0.0,macro_f1=0.0,
                       accuracy_sample_sd=0.0 if aggregate else None,
                       macro_f1_sample_sd=0.0 if aggregate else None,
                       aggregation='three_training_seed_mean_sample_sd' if aggregate else 'single_retained_condition')
            bindings = {}
            if aggregate:
                row.update(seeds=seeds.copy(),correct_by_seed=[0]*3,valid_by_seed=[n]*3,individual_bindings=[])
                arm = 'B' if condition=='dino_b' else 'R'
                for seed in seeds:
                    p = (f'/dataset_panels/{dataset}/individual/{condition}.seed-{seed}' if index<4
                         else f'/metrics/{arm}-{seed}/{dataset}')
                    individual = dict(n=n,correct=0,accuracy=0.0,macro_f1=0.0)
                    individual.update({'valid':n} if index<4 else {'invalid':0})
                    row['individual_bindings'].append(bind('comparison' if index<4 else 'dino',p,individual))
                for metric in ('accuracy','macro_f1'):
                    p = (f'/dataset_panels/{dataset}/three_seed_summary/{condition}/{metric}' if index<4
                         else f'/summary/{dataset}/{arm}/{metric}')
                    source = 'comparison' if index<4 else 'dino'
                    bindings[metric] = bind(source,p+'/mean',0.0)
                    bindings[metric+'_sample_sd'] = bind(source,p+'/sample_sd',0.0)
            else:
                row.update(correct=0,valid=n)
                if index>=8: row['seed']=20260921
                p = (f'/dataset_panels/{dataset}/individual/{condition}' if index<8
                     else f'/added_condition_metric_details/{condition}/{dataset}')
                source = 'comparison' if index<8 else 'presentation'
                for key in ('accuracy','macro_f1','correct','valid'):
                    bindings[key] = bind(source,p+'/'+key,row[key])
            if index > 12:
                bindings['n_images'] = bind('dino',f'/metrics/{arm}-20260926/{dataset}/n',n)
            else:
                for key in row:
                    if key in ('condition_id','dataset_id','label','individual_bindings') or key in bindings:
                        continue
                    target = 'n_images_each_seed' if key=='n_images' and aggregate else key
                    bindings[key] = bind('presentation',f'/datasets/{dataset}/rows/{index}/{target}',row[key])
            row['bindings'] = bindings
            core['rows'].append(row)
    docs['cpu_b'].update(arm='B',base_seed=20260926,checkpoint_bytes=128,checkpoint_sha256='b'*64,
                         parameter_count=100,complete=True,model_only_ms=dict(n=24,p50=1.0,p95=2.0),
                         end_to_end_ms=dict(n=24,p50=3.0,p95=4.0),cold_restore_seconds=1.0,
                         peak_process_rss_bytes=256,hardware={'cpu':'Generated CPU'},
                         environment={'dtype':'float32','device':'cpu'},panel_image_ids=['generated']*12,
                         timed_passes=2,warmup_calls=12,scope='Generated separate loops')
    docs['cpu_compact'].update(seed=20260926,checkpoint_bytes=64,checkpoint_sha256='c'*64,
                              total_parameters=50,complete=True,median_seconds=0.1,p95_seconds=0.2,
                              load_seconds=1.0,repeats=20,warmup_repeats=3,view_count=10,
                              environment={'processor':'Generated CPU','precision':'float32','device':'cpu'},
                              timing_scope='Generated ten-view single-image loop')
    docs['app_compact'].update(complete=True,cold_runtime_load_ms=10.0,
                              worst_case_p95_ms=dict(automatic_ms=1.0,focus_ms=2.0,search_ms=3.0),
                              environment={'cpu':'Generated CPU'},model={'device':'cpu','dtype':'float32'},
                              timing_scope='Generated application scope',exclusions='HTTP excluded')
    for name,source in [('dino_b','cpu_b'),('compact_classifier','cpu_compact'),('compact_application','app_compact')]:
        core['timing'][name] = copy.deepcopy(docs[source])
        core['timing_bindings'][name] = {'source':source,'pointer':''}
    for name,source in [('compact','cpu_compact'),('dino','cpu_b')]:
        checkpoint = dict(seed=20260926,parameters=50 if name=='compact' else 100,
                          checkpoint_bytes=64 if name=='compact' else 128,
                          checkpoint_sha256=('c' if name=='compact' else 'b')*64,metrics={},bindings={})
        for key in ('seed','parameters','checkpoint_bytes','checkpoint_sha256'):
            target = ('total_parameters' if name=='compact' else 'parameter_count') if key=='parameters' else key
            if key=='seed' and name=='dino': target='base_seed'
            checkpoint['bindings'][key] = bind(source,'/'+target,checkpoint[key])
        for dataset,(n,_,_) in DATASETS.items():
            metric = dict(n=n,correct=0,accuracy=0.0,macro_f1=0.0)
            prefix = f'/deployment_primary/dataset_metrics/{dataset}' if name=='compact' else f'/metrics/B-20260926/{dataset}'
            target = 'presentation' if name=='compact' else 'dino'
            metric['bindings'] = {k:bind(target,prefix+'/'+k,v) for k,v in metric.copy().items()}
            checkpoint['metrics'][dataset] = metric
        core['primary_checkpoints'][name] = checkpoint
    core['primary_selection'] = bind('presentation','/deployment_primary/selection_rule','Generated source-only selection')
    core['primary_selection']['value'] = 'Generated source-only selection'
    bootstrap = dict(E_delta_ci95=[-0.1,0.1],n_groups=452,replicates=10000,seed=20260925,strata=18)
    primary = {k:dict(mean=0.0,sample_sd=0.0) for k in ('accuracy','macro_f1','E')}
    primary['bootstrap'] = bootstrap
    core['anchoring_source_contrast'] = copy.deepcopy(primary)
    core['anchoring_binding'] = bind('dino_source','/primary',primary)
    for study,rules,fits,status in [('geometry',GEOMETRY_RULES,27,'no_go_source_development'),
                                    ('patch',PATCH_RULES,18,'complete_source_no_go')]:
        gate = docs[study+'_gate']
        gate.update(complete=True,status=status,n_images=580,n_groups=452,rules=rules.copy())
        docs[study+'_complete'].update(complete=True,status=status,config_sha256='a'*64,producer_sha256='b'*64)
        docs[study+'_backup'].update(verified=True,status=status,held_streams=fits,
                                     checkpoints=fits,comparison_streams=0)
    g = docs['geometry_audit']
    g.update(status='no_go_source_development',denominators=dict(unique_images=580,unique_groups=452,
              source_fits=27,comparison_not_accessed=940,validation_excluded=138),
              aggregate={},mean_deltas={},rules=GEOMETRY_RULES.copy(),
              bootstrap=dict(E_delta_ci95=[-0.1,0.1],group_count=452,replicates=10000,
                             seed=20260925,strata_count=18),
              provenance=dict(config_sha256='a'*64,producer_sha256='b'*64))
    for arm in ('M','A','C'):
        g['aggregate'][arm] = {m:dict(mean=0.5,sample_sd=0.0) for m in ('accuracy','macro_f1','E')}
    for contrast in ('A-M','C-A','C-M'):
        g['mean_deltas'][contrast] = {m:dict(value=0.0,exact={'numerator':0,'denominator':1})
                                    for m in ('accuracy','macro_f1','E')}
    docs['geometry_gate'].update(bootstrap=copy.deepcopy(g['bootstrap']),contrasts={
        k:dict(mean={'numerator':0,'denominator':1},sample_sd=0.0) for k in ('A-M','C-A','C-M')})
    fraction = {'numerator':9007199254740993,'denominator':90071992547409930}
    summary = {m:dict(mean=fraction.copy(),sample_sd=0.0,
                     by_base={str(seed):fraction.copy() for seed in BASES}) for m in ('accuracy','F1','E')}
    docs['patch_gate'].update(summaries={a:copy.deepcopy(summary) for a in ('patch_mean_cls','patch_top40_cls')},
                              delta=copy.deepcopy(summary))
    for value in docs['patch_gate']['delta'].values():
        value['mean']['numerator'] *= -1
        for v in value['by_base'].values(): v['numerator'] *= -1
    second = docs['second_opinion']
    second.update(population=[dict(panel=p,images=n,groups=groups) for p,n,groups in
                              [('all',580,452),('source:plantseg',154,142),('source:plantvillage',426,310)]],
                  reference_details=[{} for _ in range(42)],evaluation_uncertainty=None,
                  scientific_limits=dict(cached_ancestry_leakage=True,measured_routed_latency=False,
                                         scientific_success_gate=False,bootstrap=None),
                  cost_header=dict(cost_kind='estimated_component_replay',native_latency=False,success_gate=False),
                  costs=[dict(complete=False,router_seconds=None)],
                  campaign=dict(writer_completion_confirmed=False,identity={'private':'SECRET'}),
                  independent_closeout=dict(writer_completion_confirmed=True,native_exit_code=0,
                                             cleanup=dict(ok=True,remaining=0,unknown=False)))
    for start,policy,budget in [(0,'benefit:S',0.2),(18,'benefit:S+D+A+T',0.2),(24,'confidence',0.2),
                                (36,'specialist',0.0),(39,'qwen',1.0)]:
        for offset,pop in enumerate(second['population']):
            second['reference_details'][start+offset] = dict(policy=policy,panel=pop['panel'],budget=budget,
                n=pop['images'],n_groups=pop['groups'],calls=0,correct=0,corrections=0,harms=0,net=0,
                accuracy=0.0,macro_f1=0.0,pooled_gain=0.0,weighted_gain=0.0)
    for study in ('geometry','patch'):
        digest = write_record(root,study+'_gate',docs[study+'_gate'])
        docs[study+'_complete']['source_gate_sha256'] = digest
        if study=='geometry': g['provenance']['source_gate_raw_sha256']=digest
    for key,doc in docs.items():
        if key != 'core':
            digest = write_record(root,key,doc)
            if key in ('comparison','presentation','dino','dino_source','dino_comparators',
                       'dino_provenance','cpu_b','cpu_compact','app_compact'):
                core['sources'][key] = dict(path=RECORDS[key][0],sha256=digest)
    write_record(root,'core',core)
    for key in DOCUMENTS:
        path = path_for(root,key); path.parent.mkdir(parents=True,exist_ok=True)
        path.write_bytes(b'policy,panel\ngenerated,all\n' if key.endswith('all-arms') else b'# Generated evidence\n')
