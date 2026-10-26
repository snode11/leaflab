"""Pinned compact bridge supplement. HTTP never reads the large source analysis."""
import copy
import hashlib
import statistics

from leaflab.storage import StorageError
from leaflab.storage.files import read_bytes
from .completed import strict_json, require, digest, integer, number, agree

ANALYSIS_PATH='outputs/bridge_comparisons/20261020/final-analysis/analysis.json'
MANIFEST_PATH='outputs/bridge_comparisons/20261020/final-analysis/complete.json'
ANALYSIS_SHA256='b1f5c4621d5cae96c03246da7d7dadd57ea5ea327025c1e8faaebfe065117ed6'
PROJECTION_PATH='outputs/final_demo/20261021/bridge-projection.json'
PROJECTION_SHA256='035a92c39bb1ef52007ac301bab7b88ff793d3c00f22f02925dcb5b21a71c9a3'
SCHEMA='leaflab_bridge_projection_v1'
METHODS=('adaptive:R','adaptive:A','adaptive:N','adaptive:C_cubic','bridge:VM','bridge:REL')
SEEDS=(17,29,43)
PRIMARY=(('adaptive:N','bridge:VM'),('adaptive:N','bridge:REL'))
EXPLORATORY=tuple((b,c) for b in METHODS[4:] for c in (METHODS[0],METHODS[1],METHODS[3]))+(('bridge:REL','bridge:VM'),)
FIELDS=('method_metrics','per_seed_metrics','contrasts','costs','sample_count','prediction_count','bootstrap_unit','claim_boundary')


def interval(value,*,primary=False,low=-float('inf'),high=float('inf')):
    number(value['point'],low,high)
    require(value['replicates']==10000 and type(value['replicates']) is int
            and value['seed']==20261020 and type(value['seed']) is int)
    require(type(value['coverage']) is str and bool(value['coverage']))
    for key in ('nominal95',)+(('primary975',) if primary else ()):
        require(key in value)
        bounds=value[key];require(type(bounds) is list and len(bounds)==2)
        number(bounds[0],low,high);number(bounds[1],bounds[0],high)
    require(('primary975' in value) is primary)


def validate_projection(value,expected_analysis_sha=None):
    require(value['schema']==SCHEMA and value['status']=='complete'
            and value['experiment_id']=='flowers102_teaching_bridge_v1'
            and value['task']=='flowers102' and value['origin']=='saved_study_analysis')
    require(value['sample_count']==1020 and value['prediction_count']==18360
            and value['new_fits']==6 and value['reused_endpoints']==12 and value['endpoint_count']==18
            and value['seeds']==list(SEEDS) and value['original_adaptive_hurdles_unchanged'] is True)
    source=value['source_analysis'];digest(source['sha256']);digest(source['input_sha256'])
    require(source['path']==ANALYSIS_PATH and source['schema']=='bridge-analysis-v1')
    integer(source['bytes'],1,192*1024**2)
    require(expected_analysis_sha is None or source['sha256']==expected_analysis_sha)
    require(source['manifest']['path']==MANIFEST_PATH);digest(source['manifest']['sha256']);integer(source['manifest']['bytes'],1)
    rows=value['per_seed_metrics'];require(type(rows) is list and len(rows)==18)
    indexed={}
    for row in rows:
        key=row['method'],row['seed']
        require(key[0] in METHODS and type(key[1]) is int and key[1] in SEEDS and key not in indexed)
        integer(row['support'],1020,1020);integer(row['correct'],0,1020)
        number(row['nll'],0);agree(row['accuracy'],row['correct']/1020);agree(row['macro_recall'],row['accuracy'])
        indexed[key]=row
    require(set(indexed)=={(m,s) for m in METHODS for s in SEEDS})
    summaries=value['method_metrics'];require([r['method'] for r in summaries]==list(METHODS))
    means={}
    for row in summaries:
        m=row['method'];means[m]={}
        for metric in ('accuracy','macro_recall','nll'):
            interval(row[metric],low=0)
            point=statistics.mean(indexed[m,s][metric] for s in SEEDS)
            agree(row[metric]['point'],point);means[m][metric]=point
        require(row['accuracy']==row['macro_recall'])
    contrasts=value['contrasts'];require([(r['left'],r['right']) for r in contrasts]==list(PRIMARY+EXPLORATORY))
    for row in contrasts:
        left,right=row['left'],row['right'];primary=(left,right) in PRIMARY
        require(row['role']==('primary' if primary else 'exploratory'))
        interval(row['macro_recall_delta_pp'],primary=primary,low=-100,high=100)
        require(row['accuracy_delta_pp']==row['macro_recall_delta_pp'])
        agree(row['macro_recall_delta_pp']['point'],100*(means[left]['macro_recall']-means[right]['macro_recall']))
        interval(row['nll_delta']);agree(row['nll_delta']['point'],means[left]['nll']-means[right]['nll'])
        require([r['seed'] for r in row['paired_counts_by_seed']]==list(SEEDS))
        for pair in row['paired_counts_by_seed']:
            for key in ('both_correct','both_wrong','left_only_correct','right_only_correct'):integer(pair[key],0,1020)
            require(sum(pair[k] for k in pair if k!='seed')==1020)
            require(pair['both_correct']+pair['left_only_correct']==indexed[left,pair['seed']]['correct']
                    and pair['both_correct']+pair['right_only_correct']==indexed[right,pair['seed']]['correct'])
    costs=value['costs']
    require(set(costs['standalone_counterfactual_seconds'])==set(METHODS))
    for amount in costs['standalone_counterfactual_seconds'].values():number(amount,0)
    for key in ('new_shared_seconds','new_measured_execution_seconds','new_physical_seconds',
                'historical_retained_physical_seconds','actual_billed_wall_seconds'):
        if costs[key] is not None:number(costs[key],0)
    if costs['new_shared_seconds'] is None:require(costs['new_physical_seconds'] is None)
    else:agree(costs['new_physical_seconds'],costs['new_shared_seconds']+costs['new_measured_execution_seconds'])
    require(type(value['bootstrap_unit']) is str and type(value['claim_boundary']) is str)
    return value


def build_bridge_projection(root,*,expected_analysis_sha256=ANALYSIS_SHA256):
    """One-time offline projection, one read/hash of source bytes; no reductions."""
    raw=read_bytes(root/ANALYSIS_PATH,192*1024**2,expected=expected_analysis_sha256)
    document=strict_json(raw)
    require(document['schema']=='bridge-analysis-v1' and document['generated'] is False)
    manifest_raw=read_bytes(root/MANIFEST_PATH,1024**2);manifest=strict_json(manifest_raw)
    require(manifest['schema']=='bridge-analysis-complete-v1'
            and manifest['output_hashes']=={'analysis.json':expected_analysis_sha256}
            and manifest['input_sha256']==document['input_sha256'])
    value=dict(schema=SCHEMA,status='complete',experiment_id='flowers102_teaching_bridge_v1',task='flowers102',
        origin='saved_study_analysis',source_analysis=dict(path=ANALYSIS_PATH,bytes=len(raw),sha256=expected_analysis_sha256,
            input_sha256=document['input_sha256'],schema=document['schema'],manifest=dict(path=MANIFEST_PATH,
                bytes=len(manifest_raw),sha256=hashlib.sha256(manifest_raw).hexdigest())),
        new_fits=6,reused_endpoints=12,endpoint_count=18,seeds=list(SEEDS),original_adaptive_hurdles_unchanged=True,
        **{key:copy.deepcopy(document[key]) for key in FIELDS})
    return validate_projection(value,expected_analysis_sha256)


class BridgeStudiesService:
    def __init__(self,root,*,test_pin=None):
        self.root=root;self.expected_sha256=PROJECTION_SHA256 if test_pin is None else test_pin
        self.generated=test_pin is not None;digest(self.expected_sha256)

    def read(self):
        source=dict(path=PROJECTION_PATH,bytes=None,sha256=self.expected_sha256)
        try:
            raw=read_bytes(self.root/PROJECTION_PATH,1024**2,expected=self.expected_sha256)
            value=validate_projection(strict_json(raw),None if self.generated else ANALYSIS_SHA256)
            return dict(value,source=dict(source,bytes=len(raw)),evidence_kind='generated' if self.generated else 'retained')
        except (OSError,ValueError,TypeError,KeyError,StorageError,RecursionError,OverflowError):
            return dict(schema=SCHEMA,status='unavailable',source=source,
                        reason='The pinned bridge presentation is unavailable; original studies are unchanged.')


def csv_rows(supplement):
    """Typed supplementary leaves with their own projection source, no pooling."""
    source=supplement['source']
    base=dict(study_id='flowers_adaptive',study_title='Flowers Study 2 supplementary bridge',task='flowers102',
              experiment_id=supplement.get('experiment_id','flowers102_teaching_bridge_v1'),
              population='exposed_validation',exposure='exposed_validation',images=1020,classes=102,
              source_path=source['path'],source_sha256=source['sha256'],source_bytes=source['bytes'])
    def walk(value,path,context):
        c=dict(context)
        if type(value) is dict:
            if 'method' in value:c.update(arm=value['method'],arm_id=value['method'])
            model_seed_row=path.split('.')[-2] in ('per_seed_metrics','paired_counts_by_seed')
            if model_seed_row and 'seed' in value:c['seed']=value['seed']
            if 'left' in value:c.update(contrast=value['left']+' minus '+value['right'],family_role=value['role'])
            for key,item in value.items():
                child=dict(c)
                if key in METHODS:child.update(arm=key,arm_id=key)
                if key in ('accuracy','macro_recall','nll','accuracy_delta_pp','macro_recall_delta_pp','nll_delta'):
                    child.update(metric=key.replace('_delta_pp','').replace('_delta',''),row_type='supplement_metric',
                                 unit='percentage_points' if key.endswith('_pp') else 'nats' if key.startswith('nll') else 'fraction')
                if key in ('nominal95','primary975'):
                    child.update(row_type='supplement_uncertainty',confidence=.95 if key=='nominal95' else .975,
                                 lower=item[0],upper=item[1])
                if 'point' in value and key in ('seed','replicates','coverage'):
                    # Interval metadata is not a metric observation or a model seed.
                    for inherited in ('metric','unit','row_type','confidence','lower','upper'):
                        child.pop(inherited,None)
                    child.update(row_type='supplement_metadata',
                                 metric='bootstrap_seed' if key=='seed' else key,
                                 unit='rng_seed' if key=='seed' else 'count' if key=='replicates' else 'source_native')
                if 'seconds' in key:child.update(unit='seconds',row_type='supplement_cost')
                yield from walk(item,path+'.'+key,child)
        elif type(value) is list and value:
            for index,item in enumerate(value):yield from walk(item,path+'.'+str(index),c)
        else:
            name=path.split('.')[-1]
            if name in ('support','correct','sample_count','prediction_count','new_fits','reused_endpoints','endpoint_count',
                        'both_correct','both_wrong','left_only_correct','right_only_correct'):
                c['unit']='count'
            elif name=='bytes':c['unit']='bytes'
            yield dict(c,row_type=c.get('row_type','supplement_metadata'),field_path=path,metric=c.get('metric',path.split('.')[-1]),
                       unit=c.get('unit','source_native'),value=value,
                       value_type='null' if value is None else 'boolean' if type(value) is bool else 'number' if type(value) in (int,float) else 'text')
    yield from walk(supplement,'supplements.flowers_adaptive_bridge',base)
