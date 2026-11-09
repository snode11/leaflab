"""Generated probability vectors only, never retained predictions or native models."""
import importlib
import math
from pathlib import Path

import pytest


def api():
    assert Path('experiments/flowers_feature_transfer/analysis.py').is_file(), 'paired analysis helper is absent'
    return importlib.import_module('experiments.flowers_feature_transfer.analysis')


def generated(mode='gain'):
    m = api()
    labels = {label*10+i+1: label for label in range(102) for i in range(10)}
    vectors = {}
    for label in range(102):
        for correct in (False, True):
            values = [.1/101]*102
            values[label if correct else (label+1)%102] = .9
            vectors[label, correct] = tuple(values)
    rows = []
    for endpoint in ('selected', 'last'):
        for condition in ('B', 'C', 'F', 'F_shuffle'):
            for seed in (17,29,43):
                for image_id, label in labels.items():
                    i = (image_id-1)%10
                    if mode == 'anticorrelated':
                        correct = i < 5
                        if seed == 43:
                            correct = not correct
                        if condition == 'F' and seed != 29:
                            correct = not correct
                    else:
                        correct = i < (9 if condition != 'F' else 10 if endpoint == 'selected' else 8)
                    rows.append(m.PredictionRow(condition, seed, endpoint, image_id, label, vectors[label, correct]))
    return rows, labels


def test_generated_complete_metrics_and_selected_last_gains_harms():
    m = api()
    rows, labels = generated()
    report = m.analyze_predictions(rows, validation_labels=labels)
    assert report['schema'] == 'flowers_feature_transfer_analysis_v1'
    assert len(report['metrics']) == 24
    assert len(report['comparisons']) == 6
    f = next(r for r in report['metrics'] if (r['condition'],r['seed'],r['endpoint']) == ('F',17,'selected'))
    assert f['images'] == 1020 and f['correct'] == 1020
    assert f['macro_recall'] == 1 and f['accuracy'] == 1
    assert f['nll'] == pytest.approx(-math.log(.9))
    assert len(f['per_class']) == 102 and all(r['support'] == 10 for r in f['per_class'])
    primary = next(r for r in report['comparisons'] if (r['contrast'],r['endpoint']) == ('F-C','selected'))
    last = next(r for r in report['comparisons'] if (r['contrast'],r['endpoint']) == ('F-C','last'))
    assert primary['mean_difference_pp'] == pytest.approx(10)
    assert [r['corrections'] for r in primary['paired_counts']] == [102]*3
    assert [r['regressions'] for r in primary['paired_counts']] == [0]*3
    assert last['mean_difference_pp'] == pytest.approx(-10)
    assert report['primary_promotion']['statistical_gates_passed'] is True
    assert report['primary_promotion']['promote'] is False
    assert report['bootstrap']['replicates'] == 20000 and report['bootstrap']['seed'] == 20261027
    assert report['bootstrap']['method'] == 'basic_linear_95'
    assert report['grouping']['biological_grouping_unknown'] is True


def test_joint_full_three_seed_vector_bootstrap_is_deterministic_not_independent_seed_sampling():
    m = api()
    rows, labels = generated('anticorrelated')
    a = m.analyze_predictions(rows, validation_labels=labels)
    b = m.analyze_predictions(list(reversed(rows)), validation_labels=labels)
    assert a == b
    primary = next(r for r in a['comparisons'] if (r['contrast'],r['endpoint']) == ('F-C','selected'))
    assert primary['mean_difference_pp'] == pytest.approx(0)
    assert primary['interval_95_pp'] == pytest.approx([0,0], abs=1e-12)


def test_adjudicated_groups_are_whole_units_and_cross_class_groups_refuse():
    m = api()
    rows, labels = generated()
    groups = {image_id: 'class-'+str(label) for image_id,label in labels.items()}
    report = m.analyze_predictions(rows, validation_labels=labels, duplicate_groups=groups)
    assert report['grouping']['units'] == 102
    primary = next(r for r in report['comparisons'] if (r['contrast'],r['endpoint']) == ('F-C','selected'))
    assert primary['interval_95_pp'] == pytest.approx([10,10], abs=1e-10)
    groups[11] = groups[1]
    with pytest.raises(m.AnalysisError):
        m.analyze_predictions(rows, validation_labels=labels, duplicate_groups=groups)


def test_unequal_duplicate_groups_keep_all_photo_members_in_each_resampled_denominator():
    m = api()
    rows, labels = generated()
    for index, row in enumerate(rows):
        if row.endpoint == 'selected' and row.condition == 'C' and row.image_id in (8, 9):
            p = [.1/101]*102
            p[1] = .9
            rows[index] = m.PredictionRow(row.condition,row.seed,row.endpoint,row.image_id,row.label,tuple(p))
    groups = {i:'class-'+str(label) for i,label in labels.items() if label != 0}
    groups.update({i:'first-seven' for i in range(1,8)})
    report = m.analyze_predictions(rows, validation_labels=labels, duplicate_groups=groups)
    primary = next(r for r in report['comparisons'] if (r['contrast'],r['endpoint']) == ('F-C','selected'))
    point = (101*.1+.3)/102*100
    expected = [2*point-(101*.1+1)/102*100, 2*point-(101*.1+1/22)/102*100]
    assert primary['mean_difference_pp'] == pytest.approx(point)
    assert primary['interval_95_pp'] == pytest.approx(expected, abs=1e-9)


@pytest.mark.parametrize('regression', [False, True], ids=['exact-tie', 'one-photo-regression'])
@pytest.mark.parametrize('whole_class_groups', [False, True], ids=['photographs', 'whole-class-groups'])
def test_public_analysis_uses_exact_paired_counts_for_redistributed_seed_successes(regression, whole_class_groups):
    m = api()
    labels = {label*10+i+1: label for label in range(102) for i in range(10)}
    rows = []
    for endpoint in ('selected', 'last'):
        for condition in ('B', 'C', 'F', 'F_shuffle'):
            for seed in (17, 29, 43):
                successes = set()
                if condition == 'F':
                    successes = set(range(1, 11)) if seed != 43 else {1, 2, 3}
                elif condition == 'C' and seed == 43:
                    successes = {1, 11, 12, 13} if regression else {1, 11, 12}
                for image_id, label in labels.items():
                    probabilities = [0.0] * 102
                    probabilities[label if image_id in successes else (label+1) % 102] = 1.0
                    rows.append(m.PredictionRow(condition, seed, endpoint, image_id, label, probabilities))
    groups = {image_id: 'class-' + str(label) for image_id, label in labels.items()} if whole_class_groups else None
    report = m.analyze_predictions(rows, validation_labels=labels, duplicate_groups=groups,
                                   native_export_parity=True)  # Generated gate control, not native evidence.
    expected = [100*10/1020, 100*10/1020, -100/1020 if regression else 0.0]
    for endpoint in ('selected', 'last'):
        comparison = next(row for row in report['comparisons']
                          if (row['contrast'], row['endpoint']) == ('F-C', endpoint))
        assert comparison['seed_differences_pp'] == expected
        assert comparison['mean_difference_pp'] == math.fsum(expected) / 3
        assert comparison['interval_95_pp'][0] > 0
        assert [row['corrections'] - row['regressions'] for row in comparison['paired_counts']] == [10, 10, -1 if regression else 0]
    assert all(row['macro_recall'] == row['accuracy'] == row['correct']/1020 for row in report['metrics'])
    primary = report['primary_promotion']
    assert primary['mean_difference_pp'] == report['comparisons'][0]['mean_difference_pp']
    assert primary['all_seed_nonnegative'] is (not regression)
    assert primary['promote'] is (not regression)
    assert report == m.analyze_predictions(list(reversed(rows)), validation_labels=dict(reversed(list(labels.items()))),
                                           duplicate_groups=groups, native_export_parity=True)


def test_prediction_sequences_freeze_and_ties_and_zero_true_probability_have_declared_rules():
    m = api()
    values = [1/102]*102
    row = m.PredictionRow('F',17,'selected',1,0,values)
    values[0] = 0
    assert row.probabilities[0] == 1/102 and row.predicted_label == 0
    with pytest.raises(m.AnalysisError):
        m.PredictionRow('F',True,'selected',1,0,tuple(values))
    rows, labels = generated()
    p = [0.0]*102
    p[1] = 1.0
    for index, item in enumerate(rows):
        if (item.condition,item.seed,item.endpoint,item.image_id) == ('F',17,'selected',1):
            rows[index] = m.PredictionRow('F',17,'selected',1,0,tuple(p))
            break
    report = m.analyze_predictions(rows,validation_labels=labels)
    metric = next(r for r in report['metrics'] if (r['condition'],r['seed'],r['endpoint']) == ('F',17,'selected'))
    assert metric['nll'] == pytest.approx((1019 * -math.log(.9) - math.log(1e-12))/1020)


@pytest.mark.parametrize('mutation', ['missing', 'duplicate', 'truth', 'seed', 'endpoint'])
def test_incomplete_or_conflicting_pairing_fails_before_bootstrap(mutation):
    m = api()
    rows, labels = generated()
    row = rows[0]
    if mutation == 'missing':
        rows.pop()
    elif mutation == 'duplicate':
        rows[-1] = row
    else:
        values = dict(condition=row.condition, seed=row.seed, endpoint=row.endpoint, image_id=row.image_id,
                      label=row.label, probabilities=row.probabilities)
        values[{'truth':'label','seed':'seed','endpoint':'endpoint'}[mutation]] = {'truth':1,'seed':99,'endpoint':'test'}[mutation]
        try:
            rows[0] = m.PredictionRow(**values)
        except m.AnalysisError:
            return
    with pytest.raises(m.AnalysisError):
        m.analyze_predictions(rows, validation_labels=labels)


@pytest.mark.parametrize('probabilities', [(1.0,)*102, (float('nan'),)*102, (True,)*102, (.5,)*101])
def test_probabilities_are_finite_ordered_102_class_distributions(probabilities):
    m = api()
    with pytest.raises(m.AnalysisError):
        m.PredictionRow('F',17,'selected',1,0,probabilities)


def test_promotion_requires_every_frozen_gate_and_native_export_parity():
    m = api()
    assert m.promotion_decision((.5,.5,.5),(.01,.9),native_export_parity=True)['promote'] is True
    for differences, interval, parity in [((.49,)*3,(.01,.9),True), ((-.1,1,1),(.01,2),True),
                                        ((1,1,1),(0,2),True), ((1,1,1),(.1,2),False)]:
        assert m.promotion_decision(differences, interval, native_export_parity=parity)['promote'] is False
    with pytest.raises(m.AnalysisError):
        m.promotion_decision((1,1,1),(.1,2),native_export_parity=1)
