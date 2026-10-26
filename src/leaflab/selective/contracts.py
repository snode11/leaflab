"""Small, model-free contracts. Percentiles are not correctness probabilities."""
import json
import math
import re
from collections import Counter
from leaflab.inference.contracts import LABELS, canonical

BANK_ID = 'leaf_scope_contrast_v1'
TASK_TEXTS = ('a photograph of a tomato leaf with early blight.',
    'a photograph of a tomato leaf with late blight.',
    'a photograph of a tomato leaf with leaf mold.')
CONTRAST_TEXTS = ('a photograph of a healthy tomato leaf.',
    'a photograph of a tomato leaf with another disease.',
    'a photograph of a leaf from another kind of plant.', 'a photograph of a tomato fruit.',
    'a photograph of a plant stem.',
    'a photograph of a whole plant rather than a close view of a leaf.',
    'a photograph of an object that is not a plant.')
STATUSES = ('predicted','withheld_scope','withheld_uncertainty','invalid_image',
            'unavailable','failed','cancelled','interrupted')
ERRORS = ('policy_unavailable','invalid_image','identity_changed','invalid_score',
          'runtime_failure','worker_failure','timeout','cancelled','process_interrupted')
COUNT_KEYS = ('scope_load_attempts','scope_loads','text_encodes','text_cache_hits',
              'text_cache_misses','image_attempts','image_completed','image_failed',
              'specialist_load_attempts','specialist_loads','specialist_attempts',
              'specialist_completed','specialist_failed','specialist_skipped')


def require(value):
    if not value:raise ValueError('Invalid selective evidence.')


def finite(value):
    return type(value) in (int,float) and math.isfinite(value)


def detached(value):
    raw=canonical(value)
    require(len(raw.encode())<=65536)
    return json.loads(raw)


def probabilities(value):
    require(type(value) in (list,tuple) and len(value)==3 and
            all(finite(x) and 0<=x<=1 for x in value) and abs(sum(value)-1)<1e-5)
    return tuple(value)


def _without_prediction_fields(value):
    if type(value) is dict:
        require(not {'predicted_label','predicted_labels','label','label_id'}.intersection(value))
        for child in value.values():_without_prediction_fields(child)
    elif type(value) is list:
        for child in value:_without_prediction_fields(child)


def validate_policy(value):
    value=detached(value)
    require(type(value) is dict and set(value)=={'schema_version','policy_id','kind',
        'verification','bank_id','task_texts','contrast_texts','scope_reference','msp_reference',
        'tau','coverage_target','calibration','scope_identity','specialist_identity','native_acceptance'})
    require(type(value['schema_version']) is int and value['schema_version']==1
        and type(value['policy_id']) is str and bool(re.fullmatch('[A-Za-z0-9_-]{1,128}',value['policy_id']))
        and value['kind']=='operational_supported_cdf'
        and value['verification'] in ('generated_fixture','accepted_operational')
        and value['bank_id']==BANK_ID and value['task_texts']==list(TASK_TEXTS)
        and value['contrast_texts']==list(CONTRAST_TEXTS)
        and finite(value['tau']) and 0<value['tau']<=1
        and type(value['coverage_target']) is float and value['coverage_target']==.9)
    c=value['calibration']
    require(type(c) is dict and set(c)=={'population_id','population_sha256','sample_ids','group_ids',
        'reference_scope','scope_scores','msp_scores','fitting_ancestry','selection_ancestry',
        'calibration_group_ids','evaluation_group_ids','exposure','cdf_convention'})
    require(type(c['population_id']) is str and c['population_id'] and
            type(c['population_sha256']) is str and re.fullmatch('[a-f0-9]{64}',c['population_sha256'])
            and c['cdf_convention']=='count-leq-image-weighted-v1' and type(c['exposure']) is str)
    ids=c['sample_ids'];groups=c['group_ids']
    require(type(ids) is list and 0<len(ids)<=1000 and len(set(ids))==len(ids)
        and all(type(x) is str and 0<len(x)<=256 for x in ids)
        and type(groups) is list and len(groups)==len(ids)
        and all(type(x) is str and 0<len(x)<=256 for x in groups)
        and c['reference_scope']==['supported']*len(ids))
    for key in ('fitting_ancestry','selection_ancestry','calibration_group_ids','evaluation_group_ids'):
        require(type(c[key]) is list and all(type(x) is str and x for x in c[key])
                and len(set(c[key]))==len(c[key]))
    declared=set(c['calibration_group_ids'])
    require(declared==set(groups) and not declared.intersection(
        c['fitting_ancestry']+c['selection_ancestry']+c['evaluation_group_ids']))
    from .policy import FrozenCDF
    sc=FrozenCDF(tuple(value['scope_reference']));mc=FrozenCDF(tuple(value['msp_reference']))
    for key,ref,lo,hi in (('scope_scores',sc,-2,2),('msp_scores',mc,0,1)):
        require(type(c[key]) is list and len(c[key])==len(ids)
            and all(finite(x) and lo<=x<=hi for x in c[key])
            and sorted(c[key])==list(ref.values))
    qs=[min(sc.percentile(s),mc.percentile(m)) for s,m in zip(c['scope_scores'],c['msp_scores'])]
    eligible=[q for q in set(qs) if sum(v>=q for v in qs)/len(qs)>=.9]
    require(value['tau']==max(eligible))
    require(all(type(value[k]) is dict and value[k] for k in ('scope_identity','specialist_identity')))
    if value['verification']=='accepted_operational':require(type(value['native_acceptance']) is dict and value['native_acceptance'])
    else:require(value['native_acceptance'] is None)
    return value


def _count_coherence(value):
    """Declared evidence for one serial image, not a native load estimator."""
    c=value['counts']
    require(all(n<=10 if key=='text_encodes' else n<=1 for key,n in c.items()))
    for prefix in ('scope','specialist'):
        require(c[prefix+'_loads']<=c[prefix+'_load_attempts'])
    for prefix in ('image','specialist'):
        require(c[prefix+'_completed']+c[prefix+'_failed']==c[prefix+'_attempts'])
    require(c['text_cache_hits']+c['text_cache_misses']<=c['scope_loads'])
    if c['text_encodes']:
        require(c['scope_loads']==1 and c['text_cache_misses']==1)
    if c['image_attempts']:
        require(c['scope_loads']==1 and c['text_encodes']==10)
    if value['cosines'] is not None:require(c['image_completed']==1)
    require(c['specialist_load_attempts']<=c['specialist_attempts']
        and c['specialist_loads']<=c['specialist_completed'])
    if c['specialist_attempts']:
        require(value['cosines'] is not None and value['signals']['scope_failed'] is False)
    if value['probabilities'] is not None:
        require(c['specialist_completed']==1 and c['specialist_loads']==1)
    if value['status']=='withheld_scope':require(c['specialist_skipped']==1)
    if c['specialist_skipped']:
        require(value['cosines'] is not None and value['signals']['scope_failed'] is True
            and value['probabilities'] is None and not any(c[key] for key in (
                'specialist_attempts','specialist_completed','specialist_failed',
                'specialist_load_attempts','specialist_loads')))


def validate_result(value):
    value=detached(value)
    require(type(value) is dict)
    keys={'schema_version','kind','input_sha256','status','verification','policy','bank_id',
          'stage','scope_identity','specialist_identity','cosines','probabilities','signals',
          'counts','timings','error'}
    require(set(value)==keys|({'predicted_label'} if value.get('status')=='predicted' else set()))
    if value.get('status')!='predicted':_without_prediction_fields(value)
    require(type(value['schema_version']) is int and value['schema_version']==1
        and value['kind']=='leaf_selective_v1' and value['status'] in STATUSES
        and value['verification'] in ('generated_fixture','accepted_operational','not_verified')
        and type(value['input_sha256']) is str and re.fullmatch('[a-f0-9]{64}',value['input_sha256'])
        and value['bank_id']==BANK_ID and value['stage'] in ('admission','preparing','scope','specialist','finished')
        and value['error'] in (None,*ERRORS))
    counts=value['counts'];timings=value['timings']
    require(type(counts) is dict and set(counts)==set(COUNT_KEYS)
        and all(type(x) is int and x>=0 for x in counts.values()))
    require(type(timings) is dict and set(timings)=={'preparation','scope','specialist','total'}
        and all(x is None or finite(x) and x>=0 for x in timings.values()))
    p=value['policy']
    if p is not None:
        p=validate_policy(p);require(value['verification']==p['verification'])
    else:
        require(value['status'] in ('unavailable','invalid_image','cancelled','interrupted','failed')
            and value['verification']=='not_verified' and value['cosines'] is None
            and value['probabilities'] is None and value['scope_identity'] is None
            and value['specialist_identity'] is None and not any(counts.values()))
    c=value['cosines'];probs=value['probabilities']
    require(c is None or type(c) is list and len(c)==10 and all(finite(x) and -1.00001<=x<=1.00001 for x in c))
    if probs is not None:probabilities(probs)
    sig=value['signals']
    require(type(sig) is dict and set(sig)=={'s','m','scope_percentile','msp_percentile','q',
            'scope_failed','uncertainty_failed','specialist_evidence'})
    for k in ('s','m','scope_percentile','msp_percentile','q'):require(sig[k] is None or finite(sig[k]))
    for k in ('scope_failed','uncertainty_failed'):require(sig[k] is None or type(sig[k]) is bool)
    require(sig['specialist_evidence'] in ('not_run','not_run_yet','not_run_scope_withheld','computed'))
    if c is not None:
        from .policy import policy_from_dict,decide,score_scope
        expected=decide(policy_from_dict(p),tuple(c),tuple(probs) if probs is not None else None)
        require(value['scope_identity']==p['scope_identity'] and sig['s']==score_scope(tuple(c)))
        require(all(sig[k]==expected[k] for k in ('scope_percentile','msp_percentile','q',
                'scope_failed','uncertainty_failed','specialist_evidence')))
        require(sig['m']==(max(probs) if probs is not None else None))
        if value['status'] in ('predicted','withheld_scope','withheld_uncertainty'):
            require(value['status']==expected['status'] and value['error'] is None)
    else:require(all(sig[k] is None for k in ('s','m','scope_percentile','msp_percentile','q','scope_failed','uncertainty_failed')))
    if probs is not None:require(p is not None and value['specialist_identity']==p['specialist_identity'])
    if value['status']=='predicted':
        require(probs is not None and c is not None and value['predicted_label']==LABELS[max(range(3),key=probs.__getitem__)])
    if value['status']=='withheld_scope':require(c is not None and probs is None)
    if value['status']=='withheld_uncertainty':require(c is not None and probs is not None)
    _count_coherence(value)
    return value


def summarize_reference_rows(rows):
    require(type(rows) is list)
    seen=set();sources={};groups={};group_sources={};n=Counter()
    for r in rows:
        require(type(r) is dict and set(r)=={'sample_id','source','group_id','reference_scope','true_label','action','predicted_label'})
        require(all(type(r[k]) is str and r[k] for k in ('sample_id','source','group_id')) and r['sample_id'] not in seen)
        seen.add(r['sample_id']);scope=r['reference_scope'];action=r['action']
        owner=group_sources.setdefault(r['group_id'],r['source'])
        require(owner==r['source'])
        require(scope in ('S','U','unknown') and action in ('predicted','withheld','failure')
            and (r['true_label'] in LABELS if scope=='S' else r['true_label'] is None)
            and (r['predicted_label'] in LABELS if action=='predicted' else r['predicted_label'] is None))
        n['arrivals']+=1;n[scope]+=1;n['failures']+=action=='failure'
        n['accepted_supported']+=scope=='S' and action=='predicted'
        n['wrong_supported']+=scope=='S' and action=='predicted' and r['predicted_label']!=r['true_label']
        n['accepted_unsupported']+=scope=='U' and action=='predicted'
        n['correct']+=scope=='S' and action=='predicted' and r['predicted_label']==r['true_label']
        sources[r['source']]=sources.get(r['source'],0)+1
        g=groups.setdefault(r['source'],{});g[r['group_id']]=g.get(r['group_id'],0)+1
    ratio=lambda a,b:n[a]/n[b] if n[b] else None
    return dict(arrivals=n['arrivals'],supported=n['S'],unsupported=n['U'],unknown=n['unknown'],
        failures=n['failures'],accepted_supported=n['accepted_supported'],wrong_supported=n['wrong_supported'],
        accepted_unsupported=n['accepted_unsupported'],correct=n['correct'],risk=ratio('wrong_supported','accepted_supported'),
        supported_coverage=ratio('accepted_supported','S'),unsupported_acceptance=ratio('accepted_unsupported','U'),
        correct_yield=ratio('correct','arrivals'),sources=sources,groups=groups)
