"""Generated metadata only: no image, model or scientific execution."""
import copy
import hashlib
import importlib
import json

import pytest


def fixture():
    labels = ['early_blight', 'late_blight', 'leaf_mold']
    records = []
    for source in ('plantvillage', 'plantseg'):
        for label in labels:
            for fold in range(3):
                for group, size in enumerate((1, 3)):
                    for image in range(size):
                        key = f'{source}-{label}-{fold}-{group}-{image}'
                        records.append(dict(image_id=key, dataset_id=source, label_id=label,
                            group_id=f'{source}-{label}-{fold}-{group}', fold=fold,
                            split='train', image_sha256=hashlib.sha256(key.encode()).hexdigest()))
    fold_map = {r['image_id']: r['fold'] for r in records}
    authority = dict(schema_version=1, synthetic=True, labels=labels,
        source_manifest_sha256='a'*64, records=records,
        fold_map_sha256=hashlib.sha256(json.dumps(fold_map, sort_keys=True,
            separators=(',', ':')).encode()).hexdigest())
    streams = {}
    for arm in ('B', 'R'):
        rows = []
        for r in records:
            correct = arm == 'R' or r['group_id'].endswith('-1')
            prediction = r['label_id'] if correct else labels[(labels.index(r['label_id'])+1)%3]
            rows.append(dict(r, labels=labels[:], status='valid', predicted_label=prediction,
                             probabilities=[float(x == prediction) for x in labels]))
        streams[arm] = rows
    return authority, streams


def evaluate(authority, streams, **kwargs):
    return importlib.import_module('experiments.leaf_adaptation.evaluate').evaluate(
        authority, streams, **kwargs)


def test_group_cell_score_differs_from_image_accuracy_and_never_promotes():
    a, s = fixture()
    result = evaluate(a, s)
    b = result['metrics']['B']
    assert b['n_images'] == 72 and b['n_groups'] == 36
    assert b['E'] == .5 and b['E_fraction'] == {'numerator': 1, 'denominator': 2}
    assert b['accuracy'] == .75 and b['pooled_macro_f1'] == .75
    assert b['mean_fold_macro_f1'] == .75 and len(b['cells']) == 6
    assert len(b['folds']) == 3 and all(c['n_groups'] == 6 for c in b['cells'])
    assert result['primary']['E_delta'] == .5
    assert result['primary']['paired'] == dict(both_correct=54, both_wrong=0, rescued=18, harmed=0)
    assert result['outcome'] == 'development_lead'
    assert result['automatic_promotion'] is False and result['synthetic'] is True


def test_invalid_prediction_counts_wrong_and_in_f1_denominator():
    a, s = fixture()
    s['R'][0].update(status='invalid', predicted_label=None, probabilities=None,
                     invalid_reason='generated unavailable output')
    r = evaluate(a, s)['metrics']['R']
    assert r['n_images'] == 72 and r['correct'] == 71 and r['invalid'] == 1
    assert r['accuracy'] == 71/72
    early = r['per_class'][0]
    assert early['support'] == 24 and early['fn'] == 1 and early['tp'] == 23
    assert r['pooled_macro_f1'] == pytest.approx((46/47+2)/3)


def test_identical_paired_bootstrap_is_zero_and_frozen():
    a, s = fixture()
    s['R'] = copy.deepcopy(s['B'])
    result = evaluate(a, s)
    b = result['primary']['bootstrap']
    assert b['replicates'] == 10000 and b['seed'] == 20260925
    assert b['E_delta_ci95'] == [0., 0.]
    assert b['pooled_macro_f1_delta_ci95'] == [0., 0.]
    assert b['strata_count'] == 18 and b['group_count'] == 36
    assert result['outcome'] == 'no_evidence_of_benefit'


def test_shuffled_inputs_have_identical_complete_output_and_do_not_mutate():
    a, s = fixture()
    before = copy.deepcopy((a, s))
    first = evaluate(a, s)
    assert (a, s) == before
    a['records'].reverse()
    for rows in s.values():
        rows.reverse()
    assert evaluate(a, s) == first
    assert first['primary']['bootstrap']['E_delta_ci95'] != first['primary']['bootstrap']['pooled_macro_f1_delta_ci95']


@pytest.mark.parametrize('change', ['missing', 'duplicate', 'truth', 'group', 'labels',
                                    'argmax', 'nan', 'invalid_reason', 'status'])
def test_incomplete_or_conflicting_rows_refuse(change):
    a, s = fixture()
    r = s['R'][0]
    if change == 'missing': s['R'].pop()
    elif change == 'duplicate': s['R'].append(copy.deepcopy(r))
    elif change == 'truth': r['label_id'] = 'late_blight'
    elif change == 'group': r['group_id'] = 'unrelated'
    elif change == 'labels': r['labels'] = list(reversed(r['labels']))
    elif change == 'argmax': r['predicted_label'] = 'late_blight'
    elif change == 'nan': r['probabilities'] = [float('nan'), 0., 1.]
    elif change == 'invalid_reason': r.update(status='invalid', predicted_label=None, probabilities=None)
    elif change == 'status': del r['status']
    with pytest.raises(ValueError): evaluate(a, s)


def test_retained_incumbent_missing_status_normalized_only_for_context():
    a, s = fixture()
    incumbent = copy.deepcopy(s['B'])
    for r in incumbent:
        del r['status']
    old = copy.deepcopy(incumbent)
    result = evaluate(a, s, incumbent=incumbent)
    assert incumbent == old and result['metrics']['I'] == result['metrics']['B']
    assert result['incumbent_context']['R_minus_I']['E_delta'] == .5
    assert result['automatic_promotion'] is False
    incumbent[0]['predicted_label'] = None
    with pytest.raises(ValueError): evaluate(a, s, incumbent=incumbent)


def test_exact_arm_set_required():
    a, s = fixture()
    s['extra'] = s['B']
    with pytest.raises(ValueError): evaluate(a, s)


def test_positive_but_uncertain_and_negative_outcomes_never_promote():
    a, s = fixture()
    s['R'] = copy.deepcopy(s['B'])
    # Improve one single-image group only: many stratified draws omit it.
    row = s['R'][0]
    row.update(predicted_label=row['label_id'], probabilities=[1., 0., 0.])
    result = evaluate(a, s)
    assert result['primary']['E_delta'] > 0
    assert result['primary']['bootstrap']['E_delta_ci95'][0] == 0
    assert result['outcome'] == 'uncertain' and result['automatic_promotion'] is False
    s['B'], s['R'] = s['R'], s['B']
    result = evaluate(a, s)
    assert result['primary']['E_delta'] < 0
    assert result['outcome'] == 'no_evidence_of_benefit' and result['automatic_promotion'] is False


def test_invalid_reason_is_bound_to_result_identity():
    a, s = fixture()
    s['R'][0].update(status='invalid', predicted_label=None, probabilities=None, invalid_reason='reason one')
    first = evaluate(a, s)
    s['R'][0]['invalid_reason'] = 'reason two'
    second = evaluate(a, s)
    assert first['metrics'] == second['metrics']
    assert first['predictions_sha256'] != second['predictions_sha256']


def test_pooled_f1_is_not_mean_fold_f1_with_unequal_fold_support():
    a, s = fixture()
    # Change class balance in one fold without adding a group.
    template = a['records'][0]
    for n in range(5):
        key = f'extra-{n}'
        a['records'].append(dict(template, image_id=key))
        for arm in s:
            s[arm].append(dict(s[arm][0], image_id=key))
    mapping = {r['image_id']: r['fold'] for r in a['records']}
    a['fold_map_sha256'] = hashlib.sha256(json.dumps(mapping, sort_keys=True,
        separators=(',', ':')).encode()).hexdigest()
    result = evaluate(a, s)['metrics']['B']
    assert result['E'] == .5  # Duplicating a group's images must not reweight E.
    assert result['pooled_macro_f1'] != result['mean_fold_macro_f1']
    assert result['mean_fold_macro_f1'] == sum(f['pooled_macro_f1'] for f in result['folds'])/3


@pytest.mark.parametrize('missing', ['predicted_label', 'probabilities'])
def test_invalid_requires_explicit_null_fields(missing):
    a, s = fixture()
    s['R'][0].update(status='invalid', predicted_label=None, probabilities=None, invalid_reason='unavailable')
    del s['R'][0][missing]
    with pytest.raises(ValueError): evaluate(a, s)


def test_evaluation_performs_no_file_or_network_io(monkeypatch):
    import builtins
    import socket
    from pathlib import Path
    module = importlib.import_module('experiments.leaf_adaptation.evaluate')
    a, s = fixture()

    def forbidden(*args, **kwargs):
        raise AssertionError('Evaluation must use in-memory metadata only')

    monkeypatch.setattr(builtins, 'open', forbidden)
    monkeypatch.setattr(Path, 'open', forbidden)
    monkeypatch.setattr(socket, 'socket', forbidden)
    assert module.evaluate(a, s)['complete'] is True
