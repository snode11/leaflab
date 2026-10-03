"""Pure nested train-development summaries; never evaluate the 138 validation rows."""
from collections import Counter
import hashlib
import json
import math
import re

from .evaluate import LABELS, evaluate, _measure
from .challenger_evaluate import _equal_group, _paired

METHOD_ID='leaf_challenger_referee_evaluation_v1'
CONDITIONS=('preview','detail','fusion','confidence_referee','evidence_referee')
NLL_FLOOR=1e-12


def _digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()


def _validate(items,rows,folds,synthetic):
    evaluate(items,[])
    if type(synthetic) is not bool or (not synthetic and len(items)!=580):
        raise ValueError('exact synthetic flag or full 580 training population required')
    for item in items:
        if (item.get('split')!='train' or item['dataset_id'] not in ('plantseg','plantvillage')
                or type(item.get('image_sha256')) is not str
                or re.fullmatch('[0-9a-f]{64}',item['image_sha256']) is None):
            raise ValueError('source TRAIN identities only; no validation/heldout rows')
    population={r['image_id']:r for r in items}
    if (type(folds) is not dict or set(folds)!=set(population)
            or any(type(v) is not int or v not in (0,1,2) for v in folds.values())
            or set(folds.values())!={0,1,2}):
        raise ValueError('complete exact three-outer-fold authority required')
    groups={}
    for item in items:
        signature=(item['dataset_id'],item['label_id'],folds[item['image_id']])
        group=item['group_id']
        if group in groups and groups[group]!=signature:
            raise ValueError('group crosses source/label/outer fold')
        groups[group]=signature
    cells={(s,c) for s in ('plantseg','plantvillage') for c in LABELS}
    for fold in range(3):
        for held in (True,False):
            if {(r['dataset_id'],r['label_id']) for r in items if (folds[r['image_id']]==fold)==held}!=cells:
                raise ValueError('every outer heldout and fit partition needs six-cell support')
    if type(rows) is not list or len(rows)!=len(items):
        raise ValueError('every training example must be held out exactly once; incomplete evidence refused')
    seen=set()
    for row in rows:
        if (type(row) is not dict or type(row.get('schema_version')) is not int or row['schema_version']!=1
                or row.get('method_id')!=METHOD_ID or row.get('labels')!=list(LABELS)
                or row.get('status','valid')!='valid' or row.get('error') is not None
                or type(row.get('image_id')) is not str or row['image_id'] not in population
                or row['image_id'] in seen or any(k in row for k in ('truth','label_id','true_label','true_label_id'))):
            raise ValueError('unique truth-free condition row identity required')
        key=row['image_id'];seen.add(key)
        if (type(row.get('fold')) is not int or row['fold']!=folds[key]
                or any(row.get(k)!=population[key][k] for k in ('dataset_id','group_id','split','image_sha256'))):
            raise ValueError('source/group/content/fold join mismatch')
        if type(row.get('conditions')) is not dict or set(row['conditions'])!=set(CONDITIONS):
            raise ValueError('all five condition probabilities required; no dropped failures')
        for decision in row['conditions'].values():
            if type(decision) is not dict:
                raise ValueError('condition decision object required')
            p=decision.get('probabilities')
            if (type(p) is not list or len(p)!=3
                    or any(type(v) not in (int,float) or not math.isfinite(v) or not 0<=v<=1 for v in p)
                    or not math.isclose(sum(p),1.,rel_tol=0.,abs_tol=1e-6)
                    or decision.get('predicted_label')!=LABELS[p.index(max(p))]):
                raise ValueError('finite normalized ordered probabilities/first-label argmax required')


def summarize_referee(items, rows, *, folds, synthetic=False):
    """Join caller-authenticated TRAIN truth to complete nested outer predictions.

    Fold joins prove population/group separation, not that a model actually used
    only those fit rows. The producer must authenticate inner target/base ancestry.
    """
    _validate(items,rows,folds,synthetic)
    from .relative_train import training_weights
    items=sorted(items,key=lambda r:r['image_id'])
    rows=sorted(rows,key=lambda r:r['image_id'])
    weights=training_weights(items)
    indexed={r['image_id']:r for r in rows}
    streams={c:{r['image_id']:dict(image_id=r['image_id'],status='valid',
        predicted_label=r['conditions'][c]['predicted_label']) for r in rows} for c in CONDITIONS}
    def nll(selected,condition):
        return math.fsum(weights[r['image_id']]*-math.log(max(NLL_FLOOR,
            indexed[r['image_id']]['conditions'][condition]['probabilities'][LABELS.index(r['label_id'])]))
            for r in selected)/math.fsum(weights[r['image_id']] for r in selected)
    reports={}
    for condition,predictions in streams.items():
        sources={}
        for source in ('plantseg','plantvillage'):
            selected=[r for r in items if r['dataset_id']==source]
            sources[source]=dict(_measure(selected,predictions)[0],weighted_nll=nll(selected,condition),
                equal_group=_equal_group(selected,predictions),
                paired_vs_fusion=_paired(selected,predictions,streams['fusion']),
                paired_vs_confidence_referee=_paired(selected,predictions,streams['confidence_referee']))
        reports[condition]=dict(pooled=_measure(items,predictions)[0],sources=sources,
            equal_group=_equal_group(items,predictions),weighted_nll=nll(items,condition),
            paired_vs_fusion=_paired(items,predictions,streams['fusion']),
            paired_vs_confidence_referee=_paired(items,predictions,streams['confidence_referee']))
    return dict(schema_version=1,method_id=METHOD_ID,synthetic=synthetic,label_ids=list(LABELS),
        population_count=len(items),prediction_count=len(rows),complete=True,conditions=reports,
        outer_fold_counts={str(k):v for k,v in sorted(Counter(folds.values()).items())},
        input_sha256=dict(items=_digest(items),rows=_digest(rows),folds=_digest(folds)),
        nll_probability_floor=NLL_FLOOR,
        nll_weighting='training_weights: equal source/class cells, then equal groups, then equal images within group; normalized by sum of weights',
        denominator_policy='complete exact-once outer-heldout TRAIN population; missing/error probabilities refuse, never excluded',
        claim_scope='nested train development; not unseen test or 138-image validation evidence; no CI or superiority claim',
        provenance_limit='fold joins verify group-atomic partitions; producer must authenticate outer-fit and inner-policy target ancestry')
