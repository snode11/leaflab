"""Pure-JSON finite calibration and separate evaluation. No ML/native imports."""
import math
from .protocol import LABELS, CONDITIONS, SEEDS, NAMES, GRID, RIDGE, require, digest, validate_protocol


def vector(values):
    require(isinstance(values, (list, tuple)) and len(values) == 3
            and all(type(v) in (int, float) and math.isfinite(v) for v in values), 'three finite scores required')


def predict(scores, offsets):
    vector(scores); vector(offsets)
    return LABELS[max(range(3), key=lambda i: scores[i] + offsets[i])]


def validate_scores(protocol, exports, partition):
    require(partition in ('calibration','evaluation') and set(exports) == set(NAMES), 'incomplete score exports')
    ids = [r['image_id'] for r in protocol[partition]]
    for rows in exports.values():
        require([r['image_id'] for r in rows] == ids, 'score identity/order differs')
        for row in rows:
            require(set(row) == {'image_id','partition','scores','token_counts'} and row['partition'] == partition,
                    'score partition/schema differs')
            vector(row['scores'])
            require(isinstance(row['token_counts'], list) and len(row['token_counts']) == 3
                    and all(type(n) is int and 2 <= n <= 33 for n in row['token_counts']), 'invalid answer token counts')


def fit_all(protocol, calibration):
    # Validation here reads only calibration truths, never evaluation outcomes.
    require(protocol.get('labels') == list(LABELS) and protocol.get('offsets') == dict(grid=list(GRID),late=0.,ridge=RIDGE),
            'calibration rule changed')
    validate_scores(protocol, calibration, 'calibration')
    truths = [LABELS.index(r['label_id']) for r in protocol['calibration']]
    counts = [truths.count(i) for i in range(3)]
    require(min(counts) > 0, 'calibration lacks a class')
    fits = {}
    for name in NAMES:
        best = None
        for early in GRID:
            for mold in GRID:
                offsets = [early, 0., mold]; loss = 0.
                for row, truth in zip(calibration[name], truths):
                    logits = [s+b for s,b in zip(row['scores'], offsets)]; high = max(logits)
                    nll = high + math.log(sum(math.exp(v-high) for v in logits)) - logits[truth]
                    loss += nll / (3*counts[truth])
                norm = early*early + mold*mold
                objective = loss + RIDGE*norm/2
                candidate = (objective, norm, early, mold)
                if best is None or candidate < best:
                    best = candidate
        objective, norm, early, mold = best
        fits[name] = dict(offsets=[early,0.,mold], objective=objective, candidates=len(GRID)**2,
                          boundary=early in (GRID[0],GRID[-1]) or mold in (GRID[0],GRID[-1]))
    return dict(schema='leaflab_score_offsets_v1', protocol_sha256=digest(protocol),
                calibration_sha256=digest(calibration), calibration_photos=len(truths), fits=fits)


def metrics(truths, predictions):
    require(len(truths) == len(predictions) and truths and set(truths) == set(LABELS)
            and all(p in (*LABELS,None) for p in predictions), 'invalid metric inputs')
    confusion = [[sum(t==a and p==b for t,p in zip(truths,predictions)) for b in (*LABELS,None)] for a in LABELS]
    per_class = {}
    for i, label in enumerate(LABELS):
        support = truths.count(label); tp = confusion[i][i]; predicted = predictions.count(label)
        per_class[label] = dict(support=support, correct=tp, recall=tp/support, f1=2*tp/(support+predicted))
    return dict(photos=len(truths), accuracy=sum(t==p for t,p in zip(truths,predictions))/len(truths),
                macro_recall=sum(v['recall'] for v in per_class.values())/3,
                macro_f1=sum(v['f1'] for v in per_class.values())/3, per_class=per_class,
                confusion=confusion, confusion_columns=[*LABELS,None], invalid=predictions.count(None))


def contrast(truths, a, b):
    ma, mb = metrics(truths,a), metrics(truths,b)
    counts = dict(fixed=0, regressed=0, both_correct=0, both_wrong=0)
    for t,x,y in zip(truths,a,b):
        key = 'both_correct' if x==t and y==t else 'both_wrong' if x!=t and y!=t else 'fixed' if x==t else 'regressed'
        counts[key] += 1
    return dict(deltas={k:ma[k]-mb[k] for k in ('accuracy','macro_recall','macro_f1')},
                recall_deltas={c:ma['per_class'][c]['recall']-mb['per_class'][c]['recall'] for c in LABELS}, paired=counts)


def evaluate(protocol, evaluation, fitted):
    validate_protocol(protocol); validate_scores(protocol,evaluation,'evaluation')
    require(fitted.get('schema') == 'leaflab_score_offsets_v1' and fitted.get('protocol_sha256') == digest(protocol)
            and set(fitted['fits']) == set(NAMES) and fitted['calibration_photos'] == len(protocol['calibration']),
            'frozen calibration binding differs')
    truths = [r['label_id'] for r in protocol['evaluation']]; ids = [r['image_id'] for r in protocol['evaluation']]
    predictions = {}; variants = {c:{} for c in CONDITIONS}; contrasts = {}
    for name in NAMES:
        fit = fitted['fits'][name]; offsets = fit['offsets']; vector(offsets)
        require(offsets[1] == 0 and offsets[0] in GRID and offsets[2] in GRID and fit['candidates'] == 1089
                and type(fit['objective']) in (int,float) and math.isfinite(fit['objective']), 'invalid frozen offset fit')
        greedy = {r['image_id']:r['label'] for r in protocol['archived_greedy'][name]}
        modes = dict(archived_greedy=[greedy[i] for i in ids],
                     zero_offset=[predict(r['scores'],[0,0,0]) for r in evaluation[name]],
                     adjusted=[predict(r['scores'],offsets) for r in evaluation[name]])
        predictions[name] = modes; seed, condition = name.split('-',1)
        variants[condition][seed] = {k:metrics(truths,v) for k,v in modes.items()}
        contrasts[name] = dict(offset_effect=contrast(truths,modes['adjusted'],modes['zero_offset']),
                              scoring_vs_greedy=contrast(truths,modes['zero_offset'],modes['archived_greedy']))
    primary = {}; both = {}
    for seed in SEEDS:
        equal, balanced = (predictions[f'{seed}-{c}'] for c in CONDITIONS)
        primary[str(seed)] = contrast(truths,equal['adjusted'],balanced['zero_offset'])
        both[str(seed)] = contrast(truths,equal['adjusted'],balanced['adjusted'])
    return dict(schema='leaflab_score_adjustment_results_v1', kind=protocol['kind'], held_test=False,
        training_updates=0, protocol_sha256=digest(protocol), offsets_sha256=digest(fitted),
        evaluation_sha256=digest(evaluation), evaluation_photos=len(truths), variants=variants,
        primary_adjusted_equal_vs_unadjusted_balanced=primary, adjusted_equal_vs_adjusted_balanced=both,
        within_checkpoint_contrasts=contrasts,
        cases=[dict(image_id=i,truth=t,predictions={n:{k:v[j] for k,v in modes.items()} for n,modes in predictions.items()})
               for j,(i,t) in enumerate(zip(ids,truths))], limitations=protocol['limitations'])
