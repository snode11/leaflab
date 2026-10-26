"""Fixed exposed-panel diagnosis, never an operational calibration policy."""
from bisect import bisect_right
from collections import Counter, defaultdict
import hashlib
import json
import math
import random

from leaflab.inference.contracts import LABELS, canonical
from .validation_inputs import DeclaredPanel, ScoreRow, require, sha, cached_identity

ARMS = ('candidate','msp','margin','entropy','task_max','mcm','scope','accept_all')
TARGETS = (.5,.75,.9,1.)


def fixed_weights(panel):
    groups = defaultdict(lambda:defaultdict(list))
    for row in panel.rows:
        groups[row.source_id][row.component_id].append(row.sample_id)
    return {identity:1/(len(groups)*len(source)*len(ids))
            for source in groups.values() for ids in source.values() for identity in ids}


def diagnostic_scores(panel, scores):
    require(type(panel) is DeclaredPanel and type(scores) is tuple)
    require(all(type(r) is ScoreRow for r in scores))
    lookup = {r.sample_id:r for r in scores}
    require(len(lookup) == len(scores) and set(lookup) == {r.sample_id for r in panel.rows})
    held={r['image_id']:r for r in json.loads(panel.input_json)['held_rows']}
    for row in panel.rows:
        value=lookup[row.sample_id]
        if row.scope=='S' and value.specialist_status=='success':
            require(value.probabilities==tuple(held[row.sample_id]['probabilities'])
                    and value.predicted_label==held[row.sample_id]['predicted_label']
                    and value.specialist_identity_json==cached_identity(panel,row),'cached_supported_evidence_changed')
    refs = {'scope':[], 'msp':[]}
    for row in scores:
        if row.scope_status == 'success':
            refs['scope'].append((max(row.cosines[:3])-max(row.cosines[3:]),row.sample_id))
        if row.specialist_status == 'success':
            refs['msp'].append((max(row.probabilities),row.sample_id))
    values = {key:sorted(x for x,_ in rows) for key,rows in refs.items()}
    weights = fixed_weights(panel)
    rows = []
    for p in panel.rows:
        row = lookup[p.sample_id]
        arms = {key:None for key in ARMS}
        s = m = None
        if row.cosines is not None:
            s = max(row.cosines[:3])-max(row.cosines[3:])
            task = max(row.cosines[:3]); exponent = [math.exp(x-task) for x in row.cosines[:3]]
            arms.update(scope=s,task_max=task,mcm=max(exponent)/sum(exponent))
        if row.probabilities is not None:
            probs = row.probabilities; m = max(probs)
            arms.update(msp=m,margin=sorted(probs)[-1]-sorted(probs)[-2],
                entropy=sum(x*math.log(x) for x in probs if x),accept_all=1.)
        if s is not None and m is not None and all(values.values()):
            arms['candidate'] = min(bisect_right(values['scope'],s)/len(values['scope']),
                                    bisect_right(values['msp'],m)/len(values['msp']))
        rows.append(dict(sample_id=p.sample_id,source_id=p.source_id,component_id=p.component_id,
            original_group_id=p.original_group_id,scope=p.scope,true_label=p.true_label,
            scope_reason=p.scope_reason,fold=p.fold,weight=weights[p.sample_id],scores=arms,
            scope_status=row.scope_status,specialist_status=row.specialist_status,
            cosines=list(row.cosines) if row.cosines is not None else None,
            probabilities=list(row.probabilities) if row.probabilities is not None else None,
            predicted_label=row.predicted_label,
            scope_identity=row.scope_identity_json,specialist_identity=row.specialist_identity_json,
            answerable=row.specialist_status == 'success',
            correct=row.predicted_label == p.true_label if p.scope == 'S' and row.probabilities else None,
            tie=[sha(('20261007|diagnostic-tie-v1|'+p.sample_id).encode()),p.sample_id]))
    return dict(rows=rows, references={key:dict(values=values[key],
        sample_ids=[identity for _,identity in sorted(refs[key])],missing=len(scores)-len(refs[key]),
        convention='count-leq-image-weighted-v1') for key in refs})


def _selection(rows, arm, target):
    require(arm in ARMS and target in TARGETS)
    n = sum(r['scope'] == 'S' for r in rows)
    k = math.floor(target*n)
    eligible = [i for i,r in enumerate(rows) if r['answerable'] and r['scores'][arm] is not None]
    supported = sorted((i for i in eligible if rows[i]['scope'] == 'S'),
                       key=lambda i:(-rows[i]['scores'][arm],rows[i]['tie']))
    if arm == 'accept_all':
        return set(eligible),dict(status='complete',k=len(supported),boundary=None,
            selected_ids=[rows[i]['sample_id'] for i in supported])
    if len(supported) < k:
        return set(),dict(status='infeasible',k=k,boundary=None,selected_ids=[])
    if k == 0:
        return set(),dict(status='complete',k=0,boundary=None,selected_ids=[])
    last = rows[supported[k-1]]; score, tie = last['scores'][arm],last['tie']
    selected = set(supported[:k])
    selected.update(i for i in eligible if rows[i]['scope'] != 'S' and
                    (rows[i]['scores'][arm] > score or (rows[i]['scores'][arm] == score and rows[i]['tie'] <= tie)))
    boundary = dict(score=score,tie=list(tie),tied_supported=sum(
        rows[i]['scores'][arm] == score for i in supported),tied_unsupported=sum(
        rows[i]['scope']=='U' and rows[i]['scores'][arm] == score for i in eligible))
    return selected,dict(status='complete',k=k,boundary=boundary,
                          selected_ids=[rows[i]['sample_id'] for i in supported[:k]])


def ratio(numerator, denominator):
    return dict(numerator=numerator,denominator=denominator,
                value=numerator/denominator if denominator else None,
                reason=None if denominator else 'zero_denominator')


def _measures(rows, selected, weighted=False, arm='accept_all'):
    def total(test):
        return sum((r['weight'] if weighted else 1) for i,r in enumerate(rows) if test(i,r))
    s = total(lambda i,r:r['scope']=='S'); u = total(lambda i,r:r['scope']=='U')
    a_s = total(lambda i,r:r['scope']=='S' and i in selected)
    wrong = total(lambda i,r:r['scope']=='S' and i in selected and r['correct'] is False)
    correct = total(lambda i,r:r['scope']=='S' and i in selected and r['correct'] is True)
    a_u = total(lambda i,r:r['scope']=='U' and i in selected)
    all_correct = total(lambda i,r:r['scope']=='S' and r['correct'] is True)
    all_wrong = total(lambda i,r:r['scope']=='S' and r['correct'] is False)
    unknown = total(lambda i,r:r['scope']=='unknown')
    return dict(s_coverage=ratio(a_s,s),s_risk=ratio(wrong,a_s),u_false_acceptance=ratio(a_u,u),
        s_correct_yield=ratio(correct,s),whole_arrival_yield=ratio(correct,total(lambda i,r:True)),
        correct_rejection=ratio(all_correct-correct,all_correct),wrong_rejection=ratio(all_wrong-wrong,all_wrong),
        accepted_u_share=ratio(a_u,a_s+a_u),unknown_acceptance=ratio(
            total(lambda i,r:r['scope']=='unknown' and i in selected),unknown),
        u_valid_rejection=ratio(total(lambda i,r:r['scope']=='U' and r['answerable']
                                     and r['scores'][arm] is not None and i not in selected),
                               total(lambda i,r:r['scope']=='U' and r['answerable'] and r['scores'][arm] is not None)),
        arrival_failure=ratio(total(lambda i,r:r['specialist_status'] not in ('success','not_attempted')
                                    or r['scope_status'] not in ('success','not_attempted')),
                              total(lambda i,r:True)))


def matched_boundary(rows, *, arm, target):
    selected, point = _selection(rows,arm,target)
    point.update(supported_accepted=sum(rows[i]['scope']=='S' for i in selected),
        unsupported_ids=[r['sample_id'] for i,r in enumerate(rows) if i in selected and r['scope']=='U'],
        eligibility=sum(r['scores'][arm] is not None for r in rows),
        answerable=sum(r['answerable'] and r['scores'][arm] is not None for r in rows),
        metrics={'pooled':_measures(rows,selected,arm=arm),'weighted':_measures(rows,selected,True,arm)},
        missing_scores={scope:sum(r['scope']==scope and r['scores'][arm] is None for r in rows)
                        for scope in ('S','U','unknown')})
    class_risks = [_measures(tuple(r for r in rows if r['true_label']==label),{
        j for j,(i,r) in enumerate((x for x in enumerate(rows) if x[1]['true_label']==label)) if i in selected
    })['s_risk']['value'] for label in LABELS]
    point['class_macro_risk'] = None if None in class_risks else sum(class_risks)/3
    slices = {}
    for key, values in (('source_id',sorted({r['source_id'] for r in rows})),('true_label',LABELS),
                        ('scope_reason',sorted({r['scope_reason'] for r in rows if r['scope']=='U'})),
                        ('fold',range(3)),('component_id',sorted({r['component_id'] for r in rows}))):
        for value in values:
            indices = [i for i,r in enumerate(rows) if r[key] == value]
            subset = tuple(rows[i] for i in indices)
            accepted = {j for j,i in enumerate(indices) if i in selected}
            slices[f'{key}:{value}'] = dict(arrivals=len(subset),pooled=_measures(subset,accepted,arm=arm),
                                          weighted=_measures(subset,accepted,True,arm))
    point['slices'] = slices
    eligible_s=tuple(r for r in rows if r['scope']=='S' and r['answerable'] and r['scores'][arm] is not None)
    point['conditional']=dict(score_valid_supported=len(eligible_s),
        score_valid_unsupported=sum(r['scope']=='U' and r['scores'][arm] is not None for r in rows),
        unknown_correctness_supported=sum(r['scope']=='S' and r['correct'] is None for r in rows),
        supported_coverage=ratio(point['supported_accepted'],len(eligible_s)))
    if point['status']=='infeasible':
        for measures in (point['metrics'],*point['slices'].values()):
            for weighting in ('pooled','weighted'):
                for metric,value in measures[weighting].items():
                    if metric!='arrival_failure':
                        value.update(value=None,reason='infeasible_coverage')
        point['class_macro_risk']=None
        point['conditional']['supported_coverage'].update(value=None,reason='infeasible_coverage')
    return point


def interval(values):
    defined = sorted(x for x in values if x is not None)
    require(all(type(x) in (float,int) and math.isfinite(x) for x in defined))
    def quantile(p):
        pos = (len(defined)-1)*p; low = math.floor(pos); high = math.ceil(pos)
        return defined[low]+(defined[high]-defined[low])*(pos-low)
    return dict(defined=len(defined),total=len(values),ci95=[quantile(.025),quantile(.975)]
                if len(defined)>=9500 else None,reason=None if len(defined)>=9500 else 'fewer_than_9500_defined')


def paired_bootstrap(panel, scored, *, replicates=10000, seed=20261007):
    require(type(replicates) is int and 0 < replicates <= 10000 and seed == 20261007)
    groups = defaultdict(lambda:defaultdict(list))
    for row in scored['rows']:
        groups[row['source_id']][row['component_id']].append(row)
    rng = random.Random(seed)
    series = {key:[] for key in ('s_risk','u_false_acceptance','weighted_s_risk','weighted_u_false_acceptance')}
    draw_digest = hashlib.sha256(); reasons = Counter()
    for _ in range(replicates):
        rows = []
        for source in sorted(groups):
            components = sorted(groups[source])
            for occurrence in range(len(components)):
                component = components[rng.randrange(len(components))]
                for original in groups[source][component]:
                    row = dict(original,tie=tuple(original['tie'])+(source,occurrence))
                    rows.append(row)
        selections = {arm:_selection(rows,arm,.9) for arm in ('candidate','msp')}
        if any(point['status']=='infeasible' for _,point in selections.values()):
            values = {key:None for key in series}; reasons['infeasible_coverage'] += 1
        else:
            values = {}
            for weighted in (False,True):
                metrics = {arm:_measures(rows,selected,weighted) for arm,(selected,_) in selections.items()}
                for metric in ('s_risk','u_false_acceptance'):
                    x, y = (metrics[arm][metric]['value'] for arm in ('candidate','msp'))
                    key = ('weighted_' if weighted else '')+metric
                    values[key] = None if x is None or y is None else x-y
            if any(x is None for x in values.values()):
                reasons['zero_denominator'] += 1
        for key,value in values.items():
            series[key].append(value)
        draw_digest.update((canonical(values)+'\n').encode())
    observed = {}
    for weighted in (False,True):
        metrics = {arm:_measures(scored['rows'],_selection(scored['rows'],arm,.9)[0],weighted,arm)
                   for arm in ('candidate','msp')}
        for metric in ('s_risk','u_false_acceptance'):
            x,y = (metrics[arm][metric]['value'] for arm in ('candidate','msp'))
            infeasible=any(_selection(scored['rows'],a,.9)[1]['status']=='infeasible'
                           for a in ('candidate','msp'))
            observed[('weighted_' if weighted else '')+metric] = None if infeasible or x is None or y is None else x-y
    return dict(seed=seed,draws=replicates,cdf_refitted=False,boundary_recomputed_each_draw=True,
        weights_fixed=True,series=series,intervals={key:dict(interval(value),observed=observed[key])
            for key,value in series.items()},undefined_reasons=dict(reasons),draw_sha256=draw_digest.hexdigest())


def evaluate_panel(panel, scores):
    scored = diagnostic_scores(panel,scores); rows = tuple(scored['rows'])
    common = tuple(r for r in rows if r['scope_status']=='success' and r['specialist_status']=='success')
    correct = sum(r['correct'] is True for r in rows if r['scope']=='S')
    s = sum(r['scope']=='S' for r in rows); u = sum(r['scope']=='U' for r in rows)
    complete_s = all(r['answerable'] for r in rows if r['scope']=='S')
    complete_u = all(r['answerable'] for r in rows if r['scope']=='U')
    group_support={}
    for source in sorted({r.source_id for r in panel.rows}):
        sizes=sorted(Counter(r.component_id for r in panel.rows if r.source_id==source).values())
        midpoint=(len(sizes)-1)/2
        group_support[source]=dict(scored_groups=len(sizes),sizes=sizes,
            minimum=min(sizes),maximum=max(sizes),median=(sizes[math.floor(midpoint)]+sizes[math.ceil(midpoint)])/2)
    return dict(schema_version=1,artifact_kind='transductive-selective-diagnostic',
        references=scored['references'],scores=scored['rows'],weights=fixed_weights(panel),group_support=group_support,
        arrivals=dict(supported=s,unsupported=u,reference_unknown=len(rows)-s-u,
            unknown_correctness=sum(r['scope']=='S' and r['correct'] is None for r in rows),
            scope_statuses=dict(Counter(r['scope_status'] for r in rows)),
            specialist_statuses=dict(Counter(r['specialist_status'] for r in rows))),
        points={arm:{str(t):matched_boundary(rows,arm=arm,target=t) for t in TARGETS} for arm in ARMS},
        common_valid=dict(arrivals=len(common),points={arm:{str(t):matched_boundary(common,arm=arm,target=t)
            for t in TARGETS} for arm in ARMS}),
        analytic={str(t):dict(random_s_risk=(s-correct)/s if complete_s and s else None,
            random_u_acceptance=math.floor(t*s)/s if complete_s and complete_u and s and u else None,
            oracle_s_risk=max(0,math.floor(t*s)-correct)/math.floor(t*s)
                if complete_s and math.floor(t*s) else None,oracle_u_boundary=None) for t in TARGETS},
        bootstrap=paired_bootstrap(panel,scored),limitation='exposed transductive known-group diagnosis; not app policy')
