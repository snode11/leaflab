"""Paired source-screen arithmetic only; no model, image or file access.

Producer receipts are authenticated by the executor. This module independently
checks row authority, keeps invalid outputs, and never authorizes promotion.
"""
from collections import defaultdict
from fractions import Fraction
import hashlib
import json
import random

from . import protocol


BOOTSTRAP_SEED = 20260925
BOOTSTRAP_REPLICATES = 10000
CELLS = tuple((source, label) for source in ('plantvillage', 'plantseg')
              for label in protocol.LABELS)


def _correct(row):
    return row['status'] == 'valid' and row['predicted_label'] == row['label_id']


def _confusion(rows):
    counts = [0] * 12  # Three truth rows; three labels plus invalid column.
    for row in rows:
        truth = protocol.LABELS.index(row['label_id'])
        prediction = (protocol.LABELS.index(row['predicted_label'])
                      if row['status'] == 'valid' else 3)
        counts[4 * truth + prediction] += 1
    return counts


def _classes(counts):
    result = []
    for i, label in enumerate(protocol.LABELS):
        tp = counts[4*i+i]
        support = sum(counts[4*i:4*i+4])
        fp = sum(counts[4*j+i] for j in range(3)) - tp
        fn = support - tp
        result.append(dict(label=label, support=support, tp=tp, fp=fp, fn=fn,
            precision=tp/(tp+fp) if tp+fp else 0.,
            recall=tp/support if support else 0.,
            f1=2*tp/(2*tp+fp+fn) if 2*tp+fp+fn else 0.))
    return result


def _f1(counts):
    # Recompute F1 from resampled confusion counts, not from accuracy deltas.
    total = 0.
    for i in range(3):
        tp = counts[4*i+i]
        denominator = sum(counts[4*i:4*i+4]) + sum(counts[4*j+i] for j in range(3))
        total += 2*tp/denominator if denominator else 0.
    return total/3


def _group_scores(rows):
    groups = defaultdict(list)
    for row in rows:
        groups[(row['dataset_id'], row['label_id'], row['group_id'])].append(row)
    return {key: Fraction(sum(_correct(row) for row in values), len(values))
            for key, values in groups.items()}


def _summary(rows):
    groups = _group_scores(rows)
    cells = []
    exact_cells = []
    for source, label in CELLS:
        scores = [score for (s, lab, _), score in groups.items() if (s, lab) == (source, label)]
        value = sum(scores, Fraction()) / len(scores)
        exact_cells.append(value)
        selected = [r for r in rows if (r['dataset_id'], r['label_id']) == (source, label)]
        cells.append(dict(dataset_id=source, label_id=label, n_images=len(selected),
            n_groups=len(scores), correct=sum(_correct(r) for r in selected),
            invalid=sum(r['status'] == 'invalid' for r in selected), E=float(value)))
    e = sum(exact_cells, Fraction())/6
    counts = _confusion(rows)
    correct = sum(_correct(r) for r in rows)
    return dict(n_images=len(rows), n_groups=len(groups), correct=correct,
        invalid=sum(r['status'] == 'invalid' for r in rows), accuracy=correct/len(rows),
        E=float(e), E_fraction=dict(numerator=e.numerator, denominator=e.denominator),
        minimum_cell_E=min(float(v) for v in exact_cells), cells=cells,
        pooled_macro_f1=_f1(counts), per_class=_classes(counts),
        confusion=[counts[i:i+4] for i in range(0, 12, 4)])


def _metrics(rows):
    result = _summary(rows)
    result['folds'] = [dict(fold=fold, **_summary([r for r in rows if r['fold'] == fold]))
                       for fold in range(3)]
    result['mean_fold_macro_f1'] = sum(f['pooled_macro_f1'] for f in result['folds'])/3
    return result


def _difference(before, after, metrics_before, metrics_after):
    paired = dict(both_correct=0, both_wrong=0, rescued=0, harmed=0)
    for key in sorted(before):
        b, r = _correct(before[key]), _correct(after[key])
        case = 'both_correct' if b and r else 'both_wrong' if not b and not r else 'rescued' if r else 'harmed'
        paired[case] += 1
    b = metrics_before['E_fraction']
    r = metrics_after['E_fraction']
    delta = Fraction(r['numerator'], r['denominator']) - Fraction(b['numerator'], b['denominator'])
    return dict(E_delta=float(delta), E_delta_fraction=dict(numerator=delta.numerator, denominator=delta.denominator),
        accuracy_delta=(paired['rescued']-paired['harmed'])/len(before),
        pooled_macro_f1_delta=metrics_after['pooled_macro_f1']-metrics_before['pooled_macro_f1'],
        cell_deltas=[dict(dataset_id=a['dataset_id'], label_id=a['label_id'], E_delta=a['E']-b['E'])
                     for b, a in zip(metrics_before['cells'], metrics_after['cells'])],
        paired=paired)


def _percentile(sorted_values, fraction):
    """Linear interpolation between order statistics (type-7 percentile)."""
    position = (len(sorted_values)-1)*fraction
    lower = int(position)
    upper = min(lower+1, len(sorted_values)-1)
    return sorted_values[lower] + (position-lower)*(sorted_values[upper]-sorted_values[lower])


def _bootstrap(before, after):
    grouped = defaultdict(list)
    for key in sorted(before):
        row = before[key]
        grouped[(row['dataset_id'], row['label_id'], row['fold'], row['group_id'])].append(key)
    strata = defaultdict(list)
    cell_sizes = defaultdict(int)
    for (source, label, fold, group), keys in sorted(grouped.items()):
        b, r = [before[k] for k in keys], [after[k] for k in keys]
        delta = (sum(_correct(x) for x in r)-sum(_correct(x) for x in b))/len(keys)
        strata[(source, label, fold)].append((delta, _confusion(b), _confusion(r)))
        cell_sizes[(source, label)] += 1
    ordered = [(values, cell_sizes[key[:2]]) for key, values in sorted(strata.items())]
    rng = random.Random(BOOTSTRAP_SEED)
    e_deltas, f1_deltas = [], []
    for _ in range(BOOTSTRAP_REPLICATES):
        e_delta = 0.
        b_counts, r_counts = [0]*12, [0]*12
        for groups, cell_n in ordered:
            for _ in range(len(groups)):
                difference, b, r = groups[rng.randrange(len(groups))]
                e_delta += difference/(6*cell_n)
                for j in range(12):
                    b_counts[j] += b[j]
                    r_counts[j] += r[j]
        e_deltas.append(e_delta)
        f1_deltas.append(_f1(r_counts)-_f1(b_counts))
    e_deltas.sort()
    f1_deltas.sort()
    return dict(seed=BOOTSTRAP_SEED, replicates=BOOTSTRAP_REPLICATES,
        strata_count=len(strata), group_count=len(grouped),
        strata='dataset_id/label_id/fold; resample groups preserving each stratum group count',
        pairing='All images of each sampled group and both arms retained together',
        percentile_method='linear type-7, 2.5% and 97.5%',
        E_delta_ci95=[_percentile(e_deltas, .025), _percentile(e_deltas, .975)],
        pooled_macro_f1_delta_ci95=[_percentile(f1_deltas, .025), _percentile(f1_deltas, .975)],
        limitation='Conditional descriptive interval; excludes retraining and adaptive design-selection uncertainty.')


def evaluate(authority, streams, *, incumbent=None):
    """Evaluate complete B/R row lists; optional retained I is context only."""
    if type(streams) is not dict or set(streams) != {'B', 'R'}:
        raise ValueError('Exactly B and R complete prediction streams required.')
    protocol.validate_authority(authority)
    checked = {arm: protocol.validate_prediction_rows(streams[arm], authority) for arm in ('B', 'R')}
    if incumbent is not None:
        if type(incumbent) is not list or any(type(row) is not dict for row in incumbent):
            raise ValueError('Retained incumbent must be a row list.')
        # Historical valid rows predate status. Do not normalize new-arm rows or
        # replace an explicitly malformed status, prediction or probability vector.
        normalized = [dict(row, status=row.get('status', 'valid')) for row in incumbent]
        checked['I'] = protocol.validate_prediction_rows(normalized, authority)
    metrics = {arm: _metrics([rows[key] for key in sorted(rows)]) for arm, rows in checked.items()}
    primary = _difference(checked['B'], checked['R'], metrics['B'], metrics['R'])
    primary['bootstrap'] = _bootstrap(checked['B'], checked['R'])
    if primary['E_delta'] <= 0:
        outcome = 'no_evidence_of_benefit'
    elif primary['bootstrap']['E_delta_ci95'][0] <= 0:
        outcome = 'uncertain'
    else:
        outcome = 'development_lead'
    context = None
    if 'I' in checked:
        context = {f'{arm}_minus_I': _difference(checked['I'], checked[arm], metrics['I'], metrics[arm])
                   for arm in ('B', 'R')}
    canonical_rows = {arm: [dict(
        {k: row[k] for k in (*protocol.FIELDS, 'labels', 'status', 'predicted_label', 'probabilities')},
        invalid_reason=row.get('invalid_reason') or None) for _, row in sorted(rows.items())]
        for arm, rows in checked.items()}
    digest = hashlib.sha256(json.dumps(canonical_rows, sort_keys=True,
        separators=(',', ':'), allow_nan=False).encode()).hexdigest()
    return dict(schema_version=1, method_id='leaf_adaptation_source_evaluation_v1',
        synthetic=authority['synthetic'], complete=True, automatic_promotion=False,
        source_manifest_sha256=authority['source_manifest_sha256'], fold_map_sha256=authority['fold_map_sha256'],
        predictions_sha256=digest, labels=list(protocol.LABELS), base_seed=protocol.BASE_SEED,
        screening_seeds=1, metrics=metrics, primary=primary, incumbent_context=context, outcome=outcome,
        definitions=dict(E='Group mean correctness, equal groups within cell, equal six source/class cells',
            pooled_macro_f1='Three fixed labels, invalid outputs are false negatives; zero denominator gives zero',
            mean_fold_macro_f1='Unweighted mean of three separately computed held-fold macro-F1s',
            confusion_columns=[*protocol.LABELS, '__invalid__'], delta='R minus B; fractional units'),
        limitations=['Reused development folds, not independent confirmation or field accuracy.',
            'One screening seed does not establish seed stability; incumbent is contextual only.',
            'Development lead requires manual cell-harm, incumbent and feasibility assessment; no automatic continuation.'])
