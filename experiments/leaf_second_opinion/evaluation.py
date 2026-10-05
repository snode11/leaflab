"""All-row descriptive evaluation; random expectations are not realized runs."""
import hashlib
import math
from statistics import median
from .features import FEATURE_SETS

BUDGETS = (0.,.05,.1,.2,.4,1.)


def select_calls(ids, scores, budget, *, positive_only=False):
    ranked = sorted(zip(ids,scores,strict=True), key=lambda pair: (-pair[1], hashlib.sha256(
        ('20261004|'+pair[0]).encode()).hexdigest()))
    return tuple(i for i,s in ranked[:math.floor(budget*len(ids))] if not positive_only or s > 0)


def classification_metrics(labels, truth, predicted):
    matrix = [[0]*len(labels) for _ in labels]
    invalid = 0
    for t,p in zip(truth,predicted,strict=True):
        if p in labels:
            matrix[labels.index(t)][labels.index(p)] += 1
        else:
            invalid += 1
    per_label = []
    for i,label in enumerate(labels):
        support = truth.count(label)
        tp = matrix[i][i]
        fp = sum(row[i] for row in matrix)-tp
        fn = support-tp
        per_label.append(dict(label=label,support=support,tp=tp,fp=fp,fn=fn,
                              precision=tp/(tp+fp) if tp+fp else None,
                              recall=tp/support if support else None,
                              f1=2*tp/(2*tp+fp+fn) if 2*tp+fp+fn else None))
    correct = sum(matrix[i][i] for i in range(len(labels)))
    f1s = [r['f1'] for r in per_label]
    return dict(n=len(truth), correct=correct, accuracy=correct/len(truth) if truth else None,
                macro_f1=sum(f1s)/len(f1s) if all(v is not None for v in f1s) else None,
                invalid=invalid, confusion=matrix, per_label=per_label)


def weighted_gain(gains, groups, sources):
    from .selector import validation_loss
    return validation_loss(gains,groups,sources)


def _metric(rows, decisions, labels, policy, budget, panel):
    selected = {d['image_id']:d for d in decisions}
    ds = [selected[r.image_id] for r in rows]
    result = classification_metrics(labels,tuple(r.truth for r in rows),tuple(d['final_label'] for d in ds))
    sizes = {}
    for row in rows:
        sizes[row.group_id] = sizes.get(row.group_id,0)+1
    for label in result['per_label']:
        class_sizes = {}
        for row in rows:
            if row.truth == label['label']:
                class_sizes[row.group_id] = class_sizes.get(row.group_id,0)+1
        label['group_support'] = dict(n_images=label['support'],n_groups=len(class_sizes),
            min=min(class_sizes.values()) if class_sizes else None,
            median=median(class_sizes.values()) if class_sizes else None,
            max=max(class_sizes.values()) if class_sizes else None)
    result.update(policy=policy,budget=budget,panel=panel,
                  baseline_correct=sum(r.specialist == r.truth for r in rows),
                  corrections=sum(d['correction'] for d in ds), harms=sum(d['harm'] for d in ds),
                  calls=sum(d['called'] for d in ds), fallbacks=sum(d['fallback'] for d in ds),
                  qwen_nonvalid=sum(r.status != 'valid' for r in rows),
                  weighted_gain=weighted_gain(tuple(d['correction']-d['harm'] for d in ds),
                                              tuple(r.group_id for r in rows),tuple(r.source for r in rows)),
                  group_support=dict(n_groups=len(sizes),min=min(sizes.values()),
                                     median=median(sizes.values()),max=max(sizes.values())))
    if result['correct']-result['baseline_correct'] != result['corrections']-result['harms']:
        raise ValueError('paired integer outcome identity failed')
    return result


def evaluate_rows(rows, selectors, labels):
    score_map = {(r['image_id'],r['feature_set']):r for r in selectors.scores}
    policies = [kind+':'+features for features in FEATURE_SETS for kind in ('benefit','difficulty')]
    policies += ['confidence','entropy','disagreement','transform']
    decisions, metrics, random = [], [], []
    for policy,budget in [(p,b) for p in policies for b in BUDGETS]+[('specialist',0.),('qwen',1.)]:
        policy_decisions = []
        for fold in range(3):
            part = tuple(r for r in rows if r.fold == fold)
            scores = []
            for row in part:
                if ':' in policy:
                    kind,feature_set = policy.split(':')
                    score = score_map[row.image_id,feature_set]
                    value = score['help']-score['harm'] if kind == 'benefit' else score['difficulty']
                else:
                    s,full = row.vector('S'),row.vector('S+D+A+T')
                    value = {'confidence':-s[0], 'entropy':s[2], 'disagreement':full[6],
                             'transform':max(full[8],full[10],full[12]),'specialist':0,'qwen':1}[policy]
                scores.append(value)
            called = set(select_calls(tuple(r.image_id for r in part),tuple(scores),budget,
                                      positive_only=policy.startswith('benefit:')))
            for row,score in zip(part,scores,strict=True):
                call = row.image_id in called
                final = row.qwen if call and row.status == 'valid' else row.specialist
                before,after = row.specialist == row.truth,final == row.truth
                policy_decisions.append(dict(policy=policy,budget=budget,image_id=row.image_id,
                    fold=row.fold,source=row.source,group_id=row.group_id,truth=row.truth,
                    specialist=row.specialist,qwen=row.qwen,status=row.status,score=score,
                    final_label=final,called=call,fallback=call and row.status != 'valid',
                    correction=int(after and not before),harm=int(before and not after)))
        decisions.extend(policy_decisions)
        panels = [('all',rows)]
        panels += [('source:'+s,tuple(r for r in rows if r.source == s)) for s in sorted({r.source for r in rows})]
        panels += [('fold:'+str(f),tuple(r for r in rows if r.fold == f)) for f in range(3)]
        for panel,part in panels:
            metrics.append(_metric(part,policy_decisions,labels,policy,budget,panel))
    for fold in range(3):
        part = tuple(r for r in rows if r.fold == fold)
        for b in BUDGETS:
            k = math.floor(b*len(part))
            random.append(dict(fold=fold,budget=b,n=len(part),expected_calls=k,
                expected_corrections=sum(r.targets[0] for r in part)*k/len(part),
                expected_harms=sum(r.targets[1] for r in part)*k/len(part),
                macro_f1=None,kind='analytic_expectation_not_realized'))
    random_summary = []
    panels = [('all',rows)]
    panels += [('source:'+s,tuple(r for r in rows if r.source == s)) for s in sorted({r.source for r in rows})]
    panels += [('fold:'+str(f),tuple(r for r in rows if r.fold == f)) for f in range(3)]
    panels += [(f'fold:{f}/source:{s}',tuple(r for r in rows if r.fold == f and r.source == s))
               for f in range(3) for s in sorted({r.source for r in rows})
               if any(r.fold == f and r.source == s for r in rows)]
    fold_n = {f:sum(r.fold == f for r in rows) for f in range(3)}
    for b in BUDGETS:
        for panel,part in panels:
            probabilities = tuple(math.floor(b*fold_n[r.fold])/fold_n[r.fold] for r in part)
            help_count = sum(r.targets[0]*p for r,p in zip(part,probabilities,strict=True))
            harm_count = sum(r.targets[1]*p for r,p in zip(part,probabilities,strict=True))
            baseline = sum(r.truth == r.specialist for r in part)
            random_summary.append(dict(panel=panel,budget=b,n=len(part),expected_calls=sum(probabilities),
                baseline_correct=baseline,expected_correct=baseline+help_count-harm_count,
                expected_corrections=help_count,expected_harms=harm_count,
                expected_accuracy=(baseline+help_count-harm_count)/len(part),
                weighted_gain=weighted_gain(tuple((r.targets[0]-r.targets[1])*p for r,p in zip(part,probabilities,strict=True)),
                    tuple(r.group_id for r in part),tuple(r.source for r in part)),
                macro_f1=None,kind='analytic_exact_k_expectation_not_realized'))
    return dict(decisions=decisions,metrics=metrics,random_expectations=random,random_summary=random_summary,
                raw_qwen=classification_metrics(labels,tuple(r.truth for r in rows),
                    tuple(r.qwen if r.status == 'valid' else None for r in rows)),
                bootstrap=None,cached_ancestry_leakage=True)


def evaluate_policies(data, rows, selectors):
    return evaluate_rows(rows,selectors,data.admission.labels)
