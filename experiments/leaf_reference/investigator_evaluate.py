"""Validate actual inspection traces and report source-only, full-coverage metrics."""
import hashlib
import itertools
import json
import math
from pathlib import Path

from .evaluate import LABELS, _measure, write_report
from .relative_evaluate import _manifest, _digest
from .student_evaluate import _bytes, _json, _canonical

METHOD_ID='leaf_investigator_v1'
POLICIES=('learned','random','fixed','preview_contrast')
# Pure geometry mirrors the approved model contract without importing torch.
BOXES=tuple((x,y,x+.5,y+.5) for y in (0,.25,.5) for x in (0,.25,.5))
PAIRS=tuple(itertools.combinations(range(9),2))


def _finite(value):
    return type(value) in (int,float) and math.isfinite(value)


def _config(config):
    if (type(config) is not dict or config.get('policy') not in POLICIES
            or type(config.get('manual')) is not bool or type(config.get('stop_on_nonpositive')) is not bool
            or type(config.get('max_steps')) is not int or not 0<=config['max_steps']<=3
            or type(config.get('image_size')) is not int or not 64<=config['image_size']<=448):
        raise ValueError('exact policy/manual/stopping/budget/image-size identity required')


def _scores(scores,label):
    if (type(scores) is not list or len(scores)!=3
            or any(not _finite(x) or not 0<=x<=1 for x in scores)
            or not math.isclose(sum(scores),1,abs_tol=1e-6)
            or type(label) is not str or label not in LABELS
            or scores[LABELS.index(label)]!=max(scores)):
        raise ValueError('finite normalized ordered scores and maximum-score label required')


def validate_trace(trace):
    """Raise ValueError for malformed traces; error rows have no trace at all."""
    _config(trace)
    try: json.dumps(trace,allow_nan=False)
    except (ValueError,TypeError) as exc: raise ValueError('finite JSON-native trace required') from exc
    if (type(trace.get('schema_version')) is not int or trace['schema_version']!=1
            or trace.get('method_id')!=METHOD_ID or trace.get('labels')!=list(LABELS)
            or trace.get('status') not in ('valid','inconclusive')
            or not _finite(trace.get('elapsed_seconds')) or trace['elapsed_seconds']<0
            or type(trace.get('steps')) is not list or not 1<=len(trace['steps'])<=trace['max_steps']+1):
        raise ValueError('trace envelope or actual step count invalid')
    pairs=set(); regions=set()
    for index,step in enumerate(trace['steps']):
        required={'index','pair_id','region_ids','boxes','scores','predicted_label'}
        if (type(step) is not dict or not required.issubset(step)
                or type(step['index']) is not int or step['index']!=index):
            raise ValueError('step identity/index invalid')
        _scores(step['scores'],step['predicted_label'])
        if index==0:
            if step['pair_id'] is not None or step['region_ids']!=[] or step['boxes']!=[]:
                raise ValueError('overview cannot contain acquired regions')
            continue
        pair_id=step['pair_id']
        if type(pair_id) is not int or not 0<=pair_id<36 or pair_id in pairs:
            raise ValueError('out-of-range or repeated acquisition')
        expected=list(PAIRS[pair_id]); boxes=[list(BOXES[r]) for r in expected]
        if (type(step['region_ids']) is not list or any(type(r) is not int for r in step['region_ids'])
                or step['region_ids']!=expected or type(step['boxes']) is not list or len(step['boxes'])!=2
                or any(type(b) is not list or len(b)!=4 or any(not _finite(v) for v in b) for b in step['boxes'])
                or step['boxes']!=boxes):
            raise ValueError('pair regions/normalized boxes differ from canonical geometry')
        if (type(step.get('new_encodings')) is not int
                or step['new_encodings']!=len(set(expected)-regions)
                or 'predicted_utility' not in step
                or (step['predicted_utility'] is not None and not _finite(step['predicted_utility']))):
            raise ValueError('utility/cache encoding count invalid')
        if not trace['manual']:
            if trace['policy']=='fixed' and pair_id!=index-1:
                raise ValueError('fixed policy must acquire lexicographic pairs')
            if trace['policy']=='learned':
                utility=step['predicted_utility']
                if utility is None or (trace['stop_on_nonpositive'] and utility<=0):
                    raise ValueError('learned adaptive acquisition requires positive predicted utility')
        pairs.add(pair_id);regions.update(expected)
    actual=trace.get('unique_regions')
    if type(actual) is not list or any(type(x) is not int for x in actual) or actual!=sorted(regions):
        raise ValueError('unique regions must equal sorted actual acquired union')
    final=trace['steps'][-1]
    if trace.get('scores')!=final['scores'] or trace.get('predicted_label')!=final['predicted_label']:
        raise ValueError('final scores/label disagree with actual trace')
    ranked=sorted(final['scores'],reverse=True)
    if trace['status']!=('inconclusive' if ranked[0]-ranked[1]<.15 else 'valid'):
        raise ValueError('inconclusive must follow fixed uncalibrated gap rule')
    reason=trace.get('stop_reason'); count=len(pairs)
    if trace['manual']:
        if reason!='manual_complete': raise ValueError('manual trace must remain explicitly manual')
    elif reason=='budget_exhausted':
        if count!=trace['max_steps']: raise ValueError('fixed budget not exhausted')
    elif reason=='nonpositive_utility':
        if not trace['stop_on_nonpositive'] or trace['policy']!='learned' or count>=trace['max_steps']:
            raise ValueError('utility stop inconsistent with learned adaptive policy')
    else: raise ValueError('unknown or inconsistent stop reason')


def _sha(raw):
    return hashlib.sha256(raw).hexdigest()


def _read_rows(path,items,manifest_hash,synthetic):
    raw=_bytes(path); binding_raw=_bytes(str(path)+'.binding.json'); binding=_json(binding_raw)
    expected=dict(method_id=METHOD_ID,labels=list(LABELS),manifest_sha256=manifest_hash,
        validation_items_sha256=_sha(_canonical(sorted(items,key=lambda x:x['image_id'])).encode()),output_sha256=_sha(raw))
    if (type(binding) is not dict or type(binding.get('schema_version')) is not int or binding['schema_version']!=1
            or binding.get('synthetic') is not synthetic or any(binding.get(k)!=v for k,v in expected.items())
            or any(not _digest(binding.get(k)) for k in ('source_manifest_sha256','checkpoint_sha256'))):
        raise ValueError('completed prediction binding mismatch')
    config=binding.get('config');_config(config)
    if type(config.get('seed')) is not int or config['seed']<0: raise ValueError('exact nonnegative policy seed required')
    codes=binding.get('code_sha256s')
    if type(codes) is not dict or not codes or any(type(k) is not str or not k or not _digest(v) for k,v in codes.items()):
        raise ValueError('producer code identity required')
    if raw and not raw.endswith(b'\n'): raise ValueError('incomplete JSONL tail')
    population={x['image_id']:x for x in items}; rows={}
    for line in raw.splitlines():
        row=_json(line)
        if type(row) is not dict or type(row.get('image_id')) is not str: raise ValueError('prediction row identity required')
        key=row['image_id']
        if key not in population or key in rows: raise ValueError('duplicate/unknown prediction ID')
        if (type(row.get('schema_version')) is not int or row['schema_version']!=1
                or row.get('method_id')!=METHOD_ID or row.get('labels')!=list(LABELS)
                or row.get('synthetic') is not synthetic
                or any(k in row for k in ('truth','label_id','true_label','true_label_id'))
                or any(row.get(k)!=population[key][k] for k in ('dataset_id','split','group_id','image_sha256'))):
            raise ValueError('prediction identity/truth differs from governed population')
        if row.get('status')=='error':
            if 'trace' not in row or row['trace'] is not None or type(row.get('error')) is not str or not row['error'].strip():
                raise ValueError('error requires null trace and explicit error string')
        elif row.get('status')=='valid':
            if 'error' not in row or row['error'] is not None: raise ValueError('valid row cannot carry an error')
            validate_trace(row.get('trace'))
            if any(row['trace'][k]!=config[k] for k in ('policy','manual','max_steps','stop_on_nonpositive','image_size')):
                raise ValueError('mixed policy/manual/budget/stopping/image-size regime')
        else: raise ValueError('unknown prediction status')
        rows[key]=row
    return rows,binding,dict(predictions=_sha(raw),prediction_binding=_sha(binding_raw))


def _summary(items,rows):
    initial={};final={};traces=[];paired=dict(rescued=0,harmed=0,both_correct=0,both_wrong=0)
    for item in items:
        key=item['image_id'];row=rows.get(key)
        if row:
            if row['status']=='error': initial[key]=final[key]=dict(status='error',predicted_label=None)
            else:
                t=row['trace'];traces.append(t)
                initial[key]=dict(status='valid',predicted_label=t['steps'][0]['predicted_label'])
                final[key]=dict(status='valid',predicted_label=t['predicted_label'])
        before=initial.get(key,{}).get('predicted_label')==item['label_id']
        after=final.get(key,{}).get('predicted_label')==item['label_id']
        case='both_correct' if before and after else 'harmed' if before else 'rescued' if after else 'both_wrong'
        paired[case]+=1
    namespaced=[dict(x,group_id=x['dataset_id']+'|'+x['group_id']) for x in items]
    before,_=_measure(namespaced,initial);after,_=_measure(namespaced,final)
    n=len(traces);counts=[len(t['steps'])-1 for t in traces];unique=[len(t['unique_regions']) for t in traces]
    seconds=[t['elapsed_seconds'] for t in traces]; inconclusive=sum(t['status']=='inconclusive' for t in traces)
    return dict(initial=before,final=after,paired=paired,
        accuracy_delta=after['accuracy']-before['accuracy'],macro_f1_delta=after['macro_f1']-before['macro_f1'],
        ambiguity=dict(inconclusive_count=inconclusive,conclusive_count=n-inconclusive,
            conclusive_coverage=(n-inconclusive)/len(items),inconclusive_rate=inconclusive/len(items)),
        effort=dict(observed_trace_count=n,unobserved_count=len(items)-n,pair_acquisitions_total=sum(counts),
            unique_crop_encodings_total=sum(unique),elapsed_seconds_total=sum(seconds),
            pair_acquisitions_mean=sum(counts)/n if n else None,unique_crop_encodings_mean=sum(unique)/n if n else None,
            elapsed_seconds_mean=sum(seconds)/n if n else None,
            denominator='observed successful traces only; failed/missing effort is unknown, not zero'))


def evaluate_investigator(manifest_path,predictions_path,output_path,*,synthetic=False):
    """Publish one policy/regime report; do not pool fixed/adaptive/manual runs."""
    document,manifest_hash=_manifest(manifest_path,synthetic);items=document['items']
    rows,binding,hashes=_read_rows(predictions_path,items,manifest_hash,synthetic)
    config=binding['config']
    mode='manual' if config['manual'] else 'cost_adaptive' if config['stop_on_nonpositive'] else 'fixed_budget'
    report=dict(schema_version=1,method_id=METHOD_ID,synthetic=synthetic,labels=list(LABELS),
        population_count=len(items),complete=len(rows)==len(items),policy=config['policy'],comparison_mode=mode,
        config=config,pooled=_summary(items,rows),sources={source:{'validation':_summary(
            [x for x in items if x['dataset_id']==source],rows)} for source in ('plantseg','plantvillage')},
        prediction_binding=binding,input_sha256=dict(hashes,manifest=manifest_hash),
        source_cohort_sha256=document['source_cohort_sha256'],
        references=dict(manifest=str(Path(manifest_path).absolute()),predictions=str(Path(predictions_path).absolute())),
        denominator_policy='all governed source-validation images; errors/missing wrong; inconclusive retains argmax',
        claim_scope='development only; uncalibrated ambiguity heuristic; paired crops are not independent observations')
    write_report(output_path,report)
    return report
