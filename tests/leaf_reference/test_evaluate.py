"""Generated records only; no image/model/data operations."""
import json

import pytest

from experiments.leaf_reference.evaluate import evaluate


def population():
    return [dict(image_id=str(i), dataset_id=source, group_id=f'g{i}', label_id=label, eligibility='leaf')
            for i, (source, label) in enumerate([
                ('plantcity', 'early_blight'), ('plantcity', 'late_blight'),
                ('plantcity', 'leaf_mold'), ('imtiaz', 'early_blight')])]


def prediction(i, label, status='valid'):
    return dict(image_id=str(i), predicted_label=label, status=status)


def test_full_population_missing_and_unavailable_remain_denominator():
    result = evaluate(population(), [prediction(0, 'early_blight'), prediction(1, None, 'unavailable')])
    assert result['population_count'] == 4
    p = result['sources']['plantcity']
    assert p['n_images'] == 3 and p['n_groups'] == 3
    assert p['accuracy'] == pytest.approx(1 / 3)
    assert p['macro_f1'] == pytest.approx(1 / 3)
    assert p['coverage'] == pytest.approx(1 / 3)
    assert p['status_counts'] == {'valid': 1, 'unavailable': 1, 'missing': 1}
    assert p['confusion_matrix'] == [[1, 0, 0, 0], [0, 0, 0, 1], [0, 0, 0, 1]]
    assert result['sources']['imtiaz']['macro_f1_supported'] == 0
    assert result['sources']['imtiaz']['unsupported_label_ids'] == ['late_blight', 'leaf_mold']
    assert result['sources']['imtiaz']['accepted_error'] is None
    assert 'pooled_accuracy' not in result


def test_paired_repairs_and_harms_include_initially_correct_and_missing():
    base = [prediction(0, 'late_blight'), prediction(1, 'late_blight'), prediction(2, 'leaf_mold')]
    after = [prediction(0, 'early_blight'), prediction(1, 'early_blight')]
    r = evaluate(population(), after, baseline_predictions=base)['sources']['plantcity']['paired']
    assert r == dict(repaired=1, harmed=2, both_correct=0, both_wrong=0,
                     n_images=3, accuracy_delta=-1 / 3)


@pytest.mark.parametrize('change', ['duplicate', 'extra', 'label', 'status', 'truth', 'nan'])
def test_bad_predictions_refuse(change):
    rows = [prediction(0, 'early_blight')]
    if change == 'duplicate': rows *= 2
    if change == 'extra': rows[0]['image_id'] = 'outside'
    if change == 'label': rows[0]['predicted_label'] = 'healthy'
    if change == 'status': rows[0]['status'] = 'unavailable'
    if change == 'truth': rows[0]['true_label_id'] = 'early_blight'
    if change == 'nan': rows[0]['seconds'] = float('nan')
    with pytest.raises(ValueError): evaluate(population(), rows)


@pytest.mark.parametrize('change', ['duplicate', 'label', 'group', 'empty'])
def test_bad_population_refuses(change):
    rows = population()
    if change == 'duplicate': rows.append(rows[0])
    if change == 'label': rows[0]['label_id'] = 'healthy'
    if change == 'group': rows[1]['group_id'] = rows[0]['group_id']
    if change == 'empty': rows = []
    with pytest.raises(ValueError): evaluate(rows, [])


def test_input_permutation_does_not_change_report():
    rows = [prediction(0, 'early_blight'), prediction(1, 'leaf_mold')]
    assert evaluate(population(), rows) == evaluate(population()[::-1], rows[::-1])


def test_baseline_duplicates_refuse():
    row = prediction(0, 'early_blight')
    with pytest.raises(ValueError): evaluate(population(), [], baseline_predictions=[row, row])


def test_pending_eligibility_refuses():
    rows = population(); rows[0]['eligibility'] = 'pending'
    with pytest.raises(ValueError): evaluate(rows, [])


def test_predictor_optional_schema_is_accepted_and_identity_checked():
    p = prediction(0, 'early_blight')
    p.update(mode='raw_crop', dataset_id='plantcity', schema_version=1)
    assert evaluate(population(), [p])['sources']['plantcity']['correct_count'] == 1
    p['dataset_id'] = 'plantseg'
    with pytest.raises(ValueError): evaluate(population(), [p])


def test_headless_cli_binds_files_and_refuses_overwrite(tmp_path, monkeypatch):
    from experiments.leaf_reference import data, evaluate as module
    manifest = tmp_path / 'manifest.json'; manifest.write_text('{}')
    monkeypatch.setattr(data, 'load_manifest', lambda path: {'items': population()})
    predictions = tmp_path / 'predictions.jsonl'
    predictions.write_text(json.dumps(prediction(0, 'early_blight')) + '\n')
    output = tmp_path / 'metrics.json'
    args = ['--manifest', str(manifest), '--predictions', str(predictions), '--output', str(output)]
    assert module.main(args) == 0
    original = output.read_bytes(); stamp = output.stat().st_mtime_ns
    assert json.loads(original)['input_sha256']['predictions']
    assert module.main(args) == 0 and output.stat().st_mtime_ns == stamp
    predictions.write_text(json.dumps(prediction(0, 'late_blight')) + '\n')
    with pytest.raises(ValueError, match='conflict'): module.main(args)
    assert output.read_bytes() == original
