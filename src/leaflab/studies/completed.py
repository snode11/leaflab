"""Bounded, source-pinned saved studies. No inference, imports of ML or writes.

The register's original app_imported flag describes its documentation milestone;
serving it does not rewrite that history. JSON is lossless. CSV is an explicit,
study-qualified leaf projection, including all gates, intervals and cost matches.
"""
import copy
import csv
import hashlib
import io
import json
import math
from pathlib import Path, PurePosixPath
import re
import statistics

from leaflab.storage import StorageError
from leaflab.storage.files import read_bytes

SOURCE_PATH='docs/finishing/2026-10-20/evidence-register.json'
SOURCE_SHA256='78096a6a294fb38f9fa1c8696c77f53c97116fa9f37dba0f51eb1a4866568764'
MAX_SOURCE_BYTES=1024**2
SCHEMA='leaflab_completed_studies_v1'
STUDIES=('tomato_case','flowers_fixed','flowers_adaptive')
SEEDS=[17,29,43]
FIXED_ARMS=dict(zip('ABCD',('ordinary','view_matched','relative','disrupted')))
ADAPTIVE_ARMS=dict(zip('RANC',('random','additive','nested','cubic')))
POPULATIONS={'canonical':6149,'exact_sensitivity':6145,'candidate_sensitivity':6111}
CONTRASTS=('B-A','C-A','C-B','C-D')


class CompletedStudiesError(ValueError):
    def __init__(self,message='Completed-study evidence is unavailable. Original saved files are unchanged.',status=503):
        super().__init__(message);self.status=status


def require(condition):
    if not condition:raise ValueError('Incompatible completed-study metadata.')


def closed(value,keys):
    require(type(value) is dict and set(value)==set(keys.split()))


def text(value):require(type(value) is str and bool(value.strip()))
def digest(value):require(type(value) is str and re.fullmatch('[0-9a-f]{64}',value) is not None)
def integer(value,low=0,high=2**63-1):require(type(value) is int and low<=value<=high)
def number(value,low=-math.inf,high=math.inf):
    require(type(value) in (int,float) and math.isfinite(value) and low<=value<=high)
def agree(left,right):
    number(left);number(right);require(math.isclose(left,right,rel_tol=0,abs_tol=1e-10))


def relative(value):
    text(value);p=PurePosixPath(value)
    require(not p.is_absolute() and '..' not in p.parts and p.as_posix()==value and '\\' not in value)


def strict_json(raw):
    def pairs(items):
        result={}
        for key,value in items:
            require(key not in result);result[key]=value
        return result
    def finite(token):
        value=float(token);number(value);return value
    def invalid(token):raise ValueError('Nonfinite JSON number.')
    return json.loads(raw.decode('utf-8'),object_pairs_hook=pairs,parse_float=finite,parse_constant=invalid)


def metrics(value,images,*,nll=False):
    closed(value,'images correct accuracy macro_recall'+(' nll' if nll else ''))
    integer(value['images'],images,images);integer(value['correct'],0,images)
    number(value['accuracy'],0,1);number(value['macro_recall'],0,1)
    agree(value['accuracy'],value['correct']/images)
    if nll:number(value['nll'],0)


def checkpoint(value,condition,seed,*,fixed=False,budget=False):
    if fixed:
        closed(value,'arm condition seed selected_epoch path bytes sha256')
        integer(value['selected_epoch'],0,20)
        require(value['condition']==condition and value['seed']==seed)
        suffix=f'{condition}-{seed}/selected.pt'
        require(value['path'].endswith('/'+suffix))
    else:
        closed(value,'bytes path sha256 state_sha256 verified')
        digest(value['state_sha256']);require(value['verified'] is True)
        suffix=f'random-{seed}/budget-{condition}.pt' if budget else f'{condition}-{seed}/endpoint.pt'
        require(value['path']==suffix)
    relative(value['path']);digest(value['sha256']);integer(value['bytes'],1)


def cost(value):
    closed(value,'physical_seconds standalone_seconds diagnostic_seconds shared_teacher_and_preparation_seconds')
    for item in value.values():number(item,0)
    agree(value['standalone_seconds'],value['physical_seconds']-value['diagnostic_seconds']
        +value['shared_teacher_and_preparation_seconds'])


def validate_tomato(study):
    closed(study,'id title task report population metric_role runs paired_compact_vs_qwen43 claim_status limitations')
    require(study['task']=='tomato_three_disease')
    require(study['population']==dict(images=138,classes=3,split='exposed_development',
        source_support={'PlantVillage':119,'PlantSeg':19}))
    for key in ('images','classes'):integer(study['population'][key],1)
    for count in study['population']['source_support'].values():integer(count,1)
    runs=study['runs'];require(type(runs) is list and len(runs)==4)
    require([(r['arm'],r['seed']) for r in runs]==[('qwen_continuation',s) for s in SEEDS]+[('compact',None)])
    for run in runs:
        closed(run,'id arm seed metrics checkpoint training_budget training_budget_status endpoint_rule cost_basis')
        require(run['id']==f"tomato_case:{run['arm']}:{run['seed'] or 'retained'}")
        metrics(run['metrics'],138);digest(run['checkpoint']['sha256'])
        require(run['training_budget'] is None)
        for key in ('endpoint_rule','cost_basis','training_budget_status'):text(run[key])
        cp=run['checkpoint']
        if run['arm']=='compact':
            closed(cp,'sha256 selection');closed(cp['selection'],'path sha256')
            text(cp['selection']['path']);digest(cp['selection']['sha256'])
        else:
            closed(cp,'archive bytes member parent_pin seed sha256')
            relative(cp['archive']);require(cp['member']==f"run1/{run['seed']}-continuation.pt")
            require(cp['seed']==run['seed']);integer(cp['bytes'],1)
            closed(cp['parent_pin'],'bytes sha256');integer(cp['parent_pin']['bytes'],1);digest(cp['parent_pin']['sha256'])
    paired=study['paired_compact_vs_qwen43']
    closed(paired,'both_correct both_wrong compact_only_correct qwen43_only_correct')
    for value in paired.values():integer(value,0,138)
    require(sum(paired.values())==138)


def validate_arms(study,expected):
    require(study['task']=='flowers102' and study['seeds']==SEEDS)
    for seed in study['seeds']:integer(seed,1)
    require(set(study['arms'])==set(expected))
    for arm,condition in expected.items():
        require(study['arms'][arm]=={'id':study['id']+':'+arm,'condition':condition})
    require(study['primary_metric']=='macro_recall' and study['secondary_metric']=='accuracy')
    for key in ('endpoint_rule','cost_basis'):text(study[key])


def validate_fixed(study,sources):
    closed(study,'id title task archived_phase report arms seeds training_budget endpoint_rule checkpoints primary_metric secondary_metric cost_basis populations decisions claim_status limitations')
    validate_arms(study,FIXED_ARMS)
    require(study['training_budget']==dict(epochs=20,updates_per_fit=1700,batch=12))
    require(type(study['checkpoints']) is list and len(study['checkpoints'])==12)
    seen=set()
    for cp in study['checkpoints']:
        arm=cp['arm'];require(arm in FIXED_ARMS and (arm,cp['seed']) not in seen and cp['seed'] in SEEDS)
        checkpoint(cp,FIXED_ARMS[arm],cp['seed'],fixed=True);seen.add((arm,cp['seed']))
    require(set(study['populations'])==set(POPULATIONS))
    for name,images in POPULATIONS.items():
        pop=study['populations'][name]
        closed(pop,'source images exposure arms contrasts')
        integer(pop['images'],images,images)
        require(pop['images']==images and pop['source'] in sources and
            pop['exposure']=='official_test_outcomes_held_until_frozen_Study_1_evaluation')
        require(set(pop['arms'])==set(FIXED_ARMS) and set(pop['contrasts'])==set(CONTRASTS))
        for arm,value in pop['arms'].items():
            closed(value,'accuracy macro_recall seeds');require([r['seed'] for r in value['seeds']]==SEEDS)
            for row in value['seeds']:
                metrics({k:v for k,v in row.items() if k!='seed'},images)
            for metric in ('accuracy','macro_recall'):
                summary=value[metric];closed(summary,'mean range sample_sd')
                values=[row[metric] for row in value['seeds']]
                agree(summary['mean'],statistics.mean(values));agree(summary['sample_sd'],statistics.stdev(values))
                require(type(summary['range']) is list and len(summary['range'])==2)
                agree(summary['range'][0],min(values));agree(summary['range'][1],max(values))
        for contrast,value in pop['contrasts'].items():
            alt,base=contrast.split('-')
            for metric,prefix in (('macro_recall','macro'),('accuracy','accuracy')):
                point=value['mean_'+prefix+'_difference']
                agree(point,pop['arms'][alt][metric]['mean']-pop['arms'][base][metric]['mean'])
                interval=value[prefix+'_interval']
                closed(interval,'bounds confidence degenerate method point quantiles')
                require(interval['confidence']==(.9875 if name=='canonical' and metric=='macro_recall' else .95))
                bounds=interval['bounds'];require(type(bounds) is list and len(bounds)==2)
                number(bounds[0],-1,1);number(bounds[1],bounds[0],1);agree(interval['point'],point)
                require(type(interval['degenerate']) is bool and interval['method']=='basic' and interval['quantiles']=='linear')
            totals=value['seed_photo_totals'];closed(totals,'corrections regressions net_correct')
            integer(totals['corrections'],0,images*3);integer(totals['regressions'],0,images*3)
            require(totals['net_correct']==totals['corrections']-totals['regressions'])
            agree(totals['net_correct']/(images*3),value['mean_accuracy_difference'])
    require(set(study['decisions'])==set(CONTRASTS))
    for key,value in study['decisions'].items():
        require(value['automatic_promotion'] is False and value['practical_margin'] is None)
        require(value['directionally_supported'] is (key!='C-D'))
        require(value['overlap_direction_robust'] is (key!='C-D'));text(value['scope'])


def validate_adaptive(study):
    closed(study,'id title task archived_phase report arms cubic_name population seeds training_budget endpoint_rule primary_metric secondary_metric runs continuations cost_basis gates claim_status limitations')
    validate_arms(study,ADAPTIVE_ARMS)
    require(study['population']==dict(images=1020,classes=102,split='exposed_validation',per_class=10,test_images=0))
    for key in ('images','classes','per_class','test_images'):integer(study['population'][key])
    require(study['training_budget']==dict(epochs=60,updates_per_fit=5100,batch=12))
    runs=study['runs'];require(type(runs) is list and len(runs)==12)
    seen=set()
    for run in runs:
        closed(run,'id arm condition seed metrics checkpoint cost real_updates endpoint_epoch retained')
        arm=run['arm'];seed=run['seed'];require(arm in ADAPTIVE_ARMS and seed in SEEDS and (arm,seed) not in seen)
        seen.add((arm,seed));require(run['id']==f'flowers_adaptive:{arm}:{seed}' and run['condition']==ADAPTIVE_ARMS[arm])
        metrics(run['metrics'],1020,nll=True);checkpoint(run['checkpoint'],run['condition'],seed);cost(run['cost'])
        require(run['endpoint_epoch']==60 and run['real_updates']==5100 and run['retained'] is (seed==17))
    require([row['seed'] for row in study['continuations']]==SEEDS)
    for row in study['continuations']:
        require(row['complete'] is True and row['cap_total_epochs']==200)
        integer(row['stored_loop_counter'],60,200);integer(row['stopped_during_epoch'],60,200);cost(row['cost'])
        require(set(row['matched'])=={'additive','nested','cubic'})
        for condition,match in row['matched'].items():
            checkpoint(match['checkpoint'],condition,row['seed'],budget=True)
            for key in ('random_cost','budget','next_cost','residual'):number(match[key],0)
            require(match['random_cost']<=match['budget']<match['next_cost'])
            agree(match['residual'],match['budget']-match['random_cost']);integer(match['step'],1)
    gates=study['gates'];closed(gates,'measurement selection fixed_recognition cost_recognition all_hurdles_passed')
    for name in ('measurement','selection'):require(type(gates[name]['passed']) is bool)
    measurement=gates['measurement'];integer(measurement['distinct_anchors']);number(measurement['epsilon'],0)
    require([stage['stage'] for stage in measurement['stages']]==[0,1,2])
    for stage in measurement['stages']:
        integer(stage['episodes'],1);integer(stage['qualifying'],0,stage['episodes'])
        integer(stage['zero_ranges'],0,stage['episodes']);agree(stage['fraction'],stage['qualifying']/stage['episodes'])
    require(set(gates['selection']['contrasts'])=={'additive','cubic'})
    for contrast in gates['selection']['contrasts'].values():
        require(type(contrast['passed']) is bool and len(contrast['seed_gains'])==3)
        agree(contrast['mean_gain'],statistics.mean(contrast['seed_gains']));number(contrast['mean_range'],0)
    for name,keys in (('fixed_recognition',{'additive','cubic','random'}),('cost_recognition',{'additive','cubic','nested'})):
        require(set(gates[name])==keys)
        for value in gates[name].values():
            require(type(value['passed']) is bool and value['conditional_on_trained_seeds'] is True)
            for metric in ('mean_macro_pp','mean_accuracy_pp','adjusted_lower_pp'):number(value[metric],-100,100)
            bounds=value['ci95_pp'];require(type(bounds) is list and len(bounds)==2)
            number(bounds[0],-100,100);number(bounds[1],bounds[0],100)
            require(value['adjusted_lower_pp']<=bounds[0])
    all_gates=[gates['measurement']['passed'],gates['selection']['passed']]+[
        value['passed'] for name in ('fixed_recognition','cost_recognition') for value in gates[name].values()]
    require(type(gates['all_hurdles_passed']) is bool and gates['all_hurdles_passed']==all(all_gates))


def validate_register(value):
    closed(value,'schema date title source_scope live_inference native_execution models_deserialized app_imported bridge_new_fits studies lifecycle sources verification_scope human_review')
    require(value['schema']=='leaflab_completion_register_v1' and value['date']=='2026-10-20')
    require(all(value[key] is False for key in ('live_inference','native_execution','models_deserialized','app_imported')))
    integer(value['bridge_new_fits'],0,0)
    for key in ('title','source_scope','verification_scope','human_review'):text(value[key])
    sources=value['sources'];require(type(sources) is dict and bool(sources))
    for path,pin in sources.items():
        relative(path);closed(pin,'bytes sha256');integer(pin['bytes'],1);digest(pin['sha256'])
    require(type(value['studies']) is list and [s['id'] for s in value['studies']]==list(STUDIES))
    for study in value['studies']:
        require(study['report'] in sources);text(study['title']);text(study['claim_status'])
        require(type(study['limitations']) is list and bool(study['limitations']))
        for limitation in study['limitations']:text(limitation)
    tomato,fixed,adaptive=value['studies']
    validate_tomato(tomato);validate_fixed(fixed,sources);validate_adaptive(adaptive)
    require(value['lifecycle']['state']=='stopped' and value['lifecycle']['source'] in sources)
    return value


CSV_COLUMNS=('row_type','study_id','experiment_id','study_title','task','population','exposure','classes','images',
    'arm','arm_id','contrast','family_role','seed','metric','unit','value','value_type','lower','upper','confidence',
    'adjusted_lower_bound','hurdle','passed','checkpoint_sha256','checkpoint_path','recipe',
    'selection_rule','cost_basis','limitations','source_path','source_sha256','source_bytes','field_path')


def cell(value):
    if value is None:return ''
    if type(value) is bool:return 'true' if value else 'false'
    if type(value) is str:
        # Quoting alone does not prevent spreadsheet formula interpretation.
        return "'"+value if value.lstrip().startswith(('=','+','-','@')) or value.startswith(('\t','\r','\n')) else value
    if type(value) in (list,dict):return json.dumps(value,ensure_ascii=False,allow_nan=False,separators=(',',':'))
    return str(value)


def csv_projection(envelope):
    """One explicitly typed field per row, with inherited scientific context.

    Full field paths make this a transparent projection, not a pooled leaderboard
    or a second statistical analysis. Unknown/null stays null, never zero.
    """
    stream=io.StringIO(newline='');writer=csv.DictWriter(stream,CSV_COLUMNS,quoting=csv.QUOTE_ALL)
    writer.writeheader();source=envelope['source']

    def walk(value,path,context,checkpoints):
        c=dict(context)
        if type(value) is dict:
            if 'seed' in value:c['seed']=value['seed']
            if 'arm' in value:c.update(arm=value['arm'],arm_id=c.get('study_id','')+':'+value['arm'])
            if 'endpoint_rule' in value:c['selection_rule']=value['endpoint_rule']
            if 'cost_basis' in value:c['cost_basis']=value['cost_basis']
            if 'passed' in value:c['passed']=value['passed']
            if 'adjusted_lower_pp' in value:c['adjusted_lower_bound']=value['adjusted_lower_pp']
            if 'ci95_pp' in value:c.update(lower=value['ci95_pp'][0],upper=value['ci95_pp'][1],confidence=.95)
            if 'bounds' in value:c.update(lower=value['bounds'][0],upper=value['bounds'][1],confidence=value.get('confidence'))
            cp=value.get('checkpoint')
            if cp is None:cp=checkpoints.get((c.get('arm'),c.get('seed')))
            if cp:c.update(checkpoint_sha256=cp['sha256'],checkpoint_path=cp.get('path',cp.get('archive','')))
            for key,item in value.items():
                child=dict(c)
                if key in POPULATIONS:child.update(population=key,exposure=item['exposure'],images=item['images'],classes=102)
                if path.endswith('.arms'):
                    child.update(arm=key,arm_id=child['study_id']+':'+key)
                if path.endswith('.contrasts'):child['contrast']=key
                aliases={condition:arm for arm,condition in ADAPTIVE_ARMS.items()}
                if path.endswith(('.gates.fixed_recognition','.gates.selection.contrasts')):
                    child.update(arm='N',arm_id='flowers_adaptive:N',contrast='flowers_adaptive:N-'+aliases[key])
                if path.endswith('.gates.cost_recognition'):
                    arm=aliases[key]
                    child.update(arm=arm,arm_id='flowers_adaptive:'+arm,contrast='flowers_adaptive:'+arm+'-R_budget')
                if path.endswith('.matched'):
                    child.update(arm='R',arm_id='flowers_adaptive:R',contrast='budget_match:'+key)
                if key in ('macro_interval','accuracy_interval'):
                    child.update(row_type='uncertainty',metric='macro_recall' if key=='macro_interval' else 'accuracy')
                if key=='gates' or '.gates.' in path:child['row_type']='gate'
                if path.endswith('.gates'):child['hurdle']=key
                if key=='matched' or '.matched.' in path:child['row_type']='cost_match'
                if key=='cost':child['row_type']='cost'
                if key in ('metrics','accuracy','macro_recall','nll') and child.get('row_type') not in ('gate','uncertainty','cost_match'):
                    child['row_type']='metric'
                if key in ('accuracy','macro_recall','nll'):child['metric']=key
                walk(item,path+'.'+key,child,checkpoints)
        elif type(value) is list and value:
            for index,item in enumerate(value):walk(item,path+'.'+str(index),c,checkpoints)
        else:
            name=path.split('.')[-1]
            row=dict(c,field_path=path,value=value,
                value_type='null' if value is None else 'boolean' if type(value) is bool else 'number' if type(value) in (int,float) else 'text')
            row.setdefault('row_type','metadata')
            row.setdefault('metric',name)
            if name in ('accuracy','macro_recall','nll','budget'):row['metric']=name
            metric=row['metric']
            row['unit']=('seconds' if name.endswith('_seconds') or name in ('budget','random_cost','next_cost','residual')
                else 'percentage_points' if name.endswith('_pp') or 'ci95_pp' in path
                else 'fraction' if metric in ('accuracy','macro_recall') or name=='fraction'
                else 'nats' if name=='nll' else 'source_native')
            row.update(source_path=source['path'],source_sha256=source['sha256'],source_bytes=source['bytes'])
            writer.writerow({key:cell(row.get(key)) for key in CSV_COLUMNS})

    register=envelope['register']
    for study in register['studies']:
        pop=study.get('population',{})
        context=dict(study_id=study['id'],study_title=study['title'],task=study['task'],
            population=pop.get('split',''),exposure=pop.get('split',''),classes=pop.get('classes',102),
            images=pop.get('images',''),recipe=study.get('training_budget'),
            selection_rule=study.get('endpoint_rule',''),cost_basis=study.get('cost_basis',''),limitations=study['limitations'])
        checkpoints={(cp['arm'],cp['seed']):cp for cp in study.get('checkpoints',[])}
        walk(study,'studies.'+study['id'],context,checkpoints)
    for key,value in register.items():
        if key!='studies':walk(value,key,{'row_type':'provenance'}, {})
    from .bridge import csv_rows
    for supplement in envelope.get('supplements',{}).values():
        for row in csv_rows(supplement):
            writer.writerow({key:cell(row.get(key)) for key in CSV_COLUMNS})
    return stream.getvalue().encode('utf-8')


class CompletedStudiesService:
    def __init__(self,root,*,test_pin=None,bridge=None):
        self.root=Path(root).absolute()
        self.expected_sha256=SOURCE_SHA256 if test_pin is None else test_pin
        digest(self.expected_sha256)
        self.evidence_kind='retained' if test_pin is None else 'generated'
        from .bridge import BridgeStudiesService
        self.bridge=BridgeStudiesService(self.root) if bridge is None else bridge

    def read(self):
        try:
            raw=read_bytes(self.root/SOURCE_PATH,MAX_SOURCE_BYTES,expected=self.expected_sha256)
            register=validate_register(strict_json(raw))
        except (OSError,ValueError,TypeError,KeyError,StorageError,RecursionError,OverflowError):
            raise CompletedStudiesError() from None
        return dict(schema=SCHEMA,presentation_schema='leaflab_completed_studies_presentation_v2',status='complete',evidence_kind=self.evidence_kind,live_inference=False,
            pooled_leaderboard=False,source=dict(path=SOURCE_PATH,bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest()),
            register=register,supplements={'flowers_adaptive_bridge':self.bridge.read()})

    def handle(self,method,path,query,body):
        if method!='GET':raise CompletedStudiesError('Completed studies are read-only.',405)
        if path not in ('/api/completed-studies','/api/completed-studies/export'):
            raise CompletedStudiesError('Completed-study route not found.',404)
        if body is not None or type(query) is not dict:
            raise CompletedStudiesError('Completed-study GET has no body.',400)
        exporting=path.endswith('/export')
        if not set(query)<=({'format','study'} if exporting else set()):
            raise CompletedStudiesError('Unknown completed-study query.',400)
        study=query.get('study','all');fmt=query.get('format','json')
        if type(study) is not str or study not in ('all',*STUDIES) or type(fmt) is not str or fmt not in ('json','csv'):
            raise CompletedStudiesError('Unknown completed study or export format.',400)
        envelope=self.read()
        if not exporting:return 200,envelope,'application/json',{}
        envelope=copy.deepcopy(envelope)
        if study!='all':envelope['register']['studies']=[s for s in envelope['register']['studies'] if s['id']==study]
        if study not in ('all','flowers_adaptive'):envelope['supplements']={}
        envelope['export_selection']=dict(study=study,format=fmt)
        data=json.dumps(envelope,allow_nan=False,ensure_ascii=False,separators=(',',':')).encode() if fmt=='json' else csv_projection(envelope)
        return 200,data,'application/json' if fmt=='json' else 'text/csv; charset=utf-8',{
            'Content-Disposition':f'attachment; filename="leaflab-completed-studies-{study}.{fmt}"'}
