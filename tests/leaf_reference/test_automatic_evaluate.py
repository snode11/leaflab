"""Automatic evaluation uses generated metadata only, never model/image calls."""
import copy
import hashlib
import importlib
import json
import subprocess
import sys
import types

import pytest


def api():
    return importlib.import_module('experiments.leaf_reference.automatic_evaluate')


def items():
    labels = ('early_blight', 'late_blight', 'leaf_mold')
    return [dict(image_id=str(i), dataset_id='plantseg', split=split,
                 group_id=f'g{i}', label_id=labels[i % 3], eligibility='leaf',
                 image_sha256=f'{i:064x}')
            for i, split in enumerate(('validation',) * 3 + ('test',) * 3)]


def row(i, predicted=None, *, condition='two_view_js', status='valid'):
    item = items()[i]
    label = predicted or item['label_id']
    probabilities = [0.1] * 3
    probabilities[('early_blight', 'late_blight', 'leaf_mold').index(label)] = 0.8
    return dict(image_id=item['image_id'], dataset_id=item['dataset_id'],
                group_id=item['group_id'], image_sha256=item['image_sha256'],
                method_id='automatic_leaf_consistency_v1', condition=condition,
                predicted_label=label if status == 'valid' else None,
                status=status, probabilities=probabilities if status == 'valid' else None)


def bind(predictions, manifest):
    binding = dict(schema_version=1, method_id='automatic_leaf_consistency_v1',
        condition='two_view_js', checkpoint_sha256='d' * 64,
        manifest_sha256=hashlib.sha256(manifest.read_bytes()).hexdigest(),
        output_sha256=hashlib.sha256(predictions.read_bytes()).hexdigest(),
        code_sha256s={'automatic_train.py': 'e' * 64}, synthetic=True, device='cpu')
    path = predictions.with_suffix(predictions.suffix + '.binding.json')
    path.write_text(json.dumps(binding))
    return path


def test_split_reports_full_population_and_independent_f1_delta():
    baseline = [row(i, condition='two_view_ce') for i in range(6)]
    predictions = [row(0), row(1, 'early_blight'), row(3, status='error')]
    report = api().evaluate_automatic(items(), predictions, baseline_predictions=baseline)
    assert report['condition'] == 'two_view_js'
    assert report['method_id'] == 'automatic_leaf_consistency_v1'
    assert report['population_count'] == 6
    assert set(report['sources']['plantseg']) == {'validation', 'test'}
    validation = report['sources']['plantseg']['validation']
    assert validation['n_images'] == 3
    assert validation['accuracy'] == pytest.approx(1 / 3)
    assert validation['macro_f1'] == pytest.approx(2 / 9)
    assert validation['paired']['accuracy_delta'] == pytest.approx(-2 / 3)
    assert validation['paired']['macro_f1_delta'] == pytest.approx(-7 / 9)
    assert validation['paired']['harmed'] == 2
    assert validation['status_counts'] == {'missing': 1, 'valid': 2}
    test = report['sources']['plantseg']['test']
    assert test['coverage'] == 0 and test['accuracy'] == 0
    assert test['status_counts'] == {'error': 1, 'missing': 2}
    assert sum(map(sum, test['confusion_matrix'])) == 3
    assert 'pooled_accuracy' not in report


@pytest.mark.parametrize('field,value', [
    ('image_id', 'outside'), ('dataset_id', 'other'), ('group_id', 'wrong'),
    ('image_sha256', 'a' * 64), ('method_id', 'manual'), ('condition', 'raw_crop'),
    ('true_label', 'early_blight'), ('status', 'abstained'),
])
def test_invalid_identity_or_manual_records_refuse(field, value):
    prediction = row(0)
    prediction[field] = value
    with pytest.raises(ValueError):
        api().evaluate_automatic(items(), [prediction])


@pytest.mark.parametrize('field', ['dataset_id', 'group_id', 'image_sha256', 'condition', 'method_id'])
def test_required_authority_fields(field):
    prediction = row(0)
    del prediction[field]
    with pytest.raises(ValueError):
        api().evaluate_automatic(items(), [prediction])


def test_mixed_conditions_duplicate_and_wrong_baseline_refuse():
    for predictions in ([row(0), row(1, condition='whole_ce')], [row(0), row(0)]):
        with pytest.raises(ValueError):
            api().evaluate_automatic(items(), predictions)
    with pytest.raises(ValueError):
        api().evaluate_automatic(items(), [row(0)], baseline_predictions=[row(0)])


@pytest.mark.parametrize('scores', [[float('nan'), .1, .9], [1, 2], [0, 0, 0], [True, 0, 0]])
def test_unusable_scores_are_counted_errors_not_dropped(scores):
    prediction = row(0)
    prediction['probabilities'] = scores
    original = copy.deepcopy(prediction)
    report = api().evaluate_automatic(items(), [prediction])
    metric = report['sources']['plantseg']['validation']
    assert metric['status_counts'] == {'error': 1, 'missing': 2}
    assert metric['accuracy'] == 0 and metric['n_images'] == 3
    assert prediction['status'] == original['status'] == 'valid'
    json.dumps(report, allow_nan=False)


def test_population_requires_split_hash_and_label_consistent_groups():
    for field in ('split', 'image_sha256'):
        population = items()
        del population[0][field]
        with pytest.raises(ValueError):
            api().evaluate_automatic(population, [row(0)])


def test_cli_hash_bound_idempotent_output_and_conflicts(tmp_path, monkeypatch):
    manifest = tmp_path / 'manifest.json'
    manifest.write_text(json.dumps(dict(items=items())))
    fake = types.ModuleType('experiments.leaf_reference.automatic_data')
    calls = []
    def load(path, purpose='train'):
        calls.append(purpose)
        return json.loads(path.read_text())
    fake.load_whole_image_manifest = load
    monkeypatch.setitem(sys.modules, fake.__name__, fake)
    predictions = tmp_path / 'predictions.jsonl'
    predictions.write_text(json.dumps(row(0)) + '\n')
    binding = bind(predictions, manifest)
    output = tmp_path / 'report.json'
    args = ['--manifest', str(manifest), '--predictions', str(predictions), '--output', str(output)]
    assert api().main(args) == 0
    raw = output.read_bytes()
    report = json.loads(raw)
    assert calls == ['predict']
    assert report['input_sha256'] == {name: hashlib.sha256(path.read_bytes()).hexdigest()
                                     for name, path in [('manifest', manifest), ('predictions', predictions),
                                                        ('predictions_binding', binding)]}
    assert api().main(args) == 0 and output.read_bytes() == raw
    predictions.write_text(json.dumps(row(0, 'late_blight')) + '\n')
    bind(predictions, manifest)
    with pytest.raises(ValueError, match='conflict'):
        api().main(args)
    assert output.read_bytes() == raw


def test_empty_run_requires_condition_authority():
    with pytest.raises(ValueError, match='condition'):
        api().evaluate_automatic(items(), [])


def test_real_automatic_loader_cli_generated_metadata_only(tmp_path):
    root = tmp_path / 'images'
    root.mkdir()
    population = items()[:3]
    for item in population:
        item['image_path'] = item['image_id'] + '.jpg'
        (root / item['image_path']).write_bytes(b'not an image; must never decode')
    manifest = tmp_path / 'manifest.json'
    manifest.write_text(json.dumps(dict(schema_version=1, synthetic=False,
        workflow='automatic_leaf_whole_image_v1', input_kind='whole_image',
        labels=['early_blight', 'late_blight', 'leaf_mold'], image_root=str(root),
        source_cohort=str(tmp_path / 'cohort.json'), source_cohort_sha256='a' * 64,
        admission=dict(status='human_organ_reviewed_whole_image', role='validation',
            full_candidate_decisions=True, training_authorized=False, reviewer_id='fixture',
            parent_manifest_sha256='b' * 64, source_cohort_sha256='a' * 64, decisions_sha256='c' * 64),
        items=population)))
    predictions = tmp_path / 'predictions.jsonl'
    predictions.write_text(''.join(json.dumps(row(i)) + '\n' for i in range(3)))
    bind(predictions, manifest)
    output = tmp_path / 'report.json'
    assert api().main(['--manifest', str(manifest), '--predictions', str(predictions),
                      '--output', str(output)]) == 0
    assert json.loads(output.read_text())['sources']['plantseg']['validation']['accuracy'] == 1


@pytest.mark.parametrize('fault', ['missing', 'partial', 'output', 'manifest', 'method', 'condition'])
def test_cli_requires_completed_exact_binding(tmp_path, monkeypatch, fault):
    manifest = tmp_path / 'manifest.json'
    manifest.write_text(json.dumps(dict(items=items())))
    fake = types.ModuleType('experiments.leaf_reference.automatic_data')
    fake.load_whole_image_manifest = lambda path, purpose: json.loads(path.read_text())
    monkeypatch.setitem(sys.modules, fake.__name__, fake)
    predictions = tmp_path / 'predictions.jsonl'
    predictions.write_text(json.dumps(row(0)) + '\n')
    sidecar = bind(predictions, manifest)
    document = json.loads(sidecar.read_text())
    if fault == 'missing':
        sidecar.unlink()
    else:
        if fault == 'partial': del document['output_sha256']
        if fault == 'output': document['output_sha256'] = 'f' * 64
        if fault == 'manifest': document['manifest_sha256'] = 'f' * 64
        if fault == 'method': document['method_id'] = 'manual'
        if fault == 'condition': document['condition'] = 'whole_ce'
        sidecar.write_text(json.dumps(document))
    output = tmp_path / 'report.json'
    with pytest.raises(ValueError, match='binding'):
        api().main(['--manifest', str(manifest), '--predictions', str(predictions),
                    '--output', str(output)])
    assert not output.exists()


def test_import_and_math_do_not_import_ml_or_open_network():
    script = '''
import builtins, socket
original = builtins.__import__
def guarded(name, *args, **kwargs):
    if name.split('.')[0] in ('torch', 'torchvision', 'transformers', 'PIL'):
        raise AssertionError(name)
    return original(name, *args, **kwargs)
builtins.__import__ = guarded
def forbidden(*args, **kwargs):
    raise AssertionError('network')
socket.socket = forbidden
from experiments.leaf_reference.automatic_evaluate import evaluate_automatic
try:
    evaluate_automatic([], [])
except ValueError:
    pass
'''
    result = subprocess.run([sys.executable, '-B', '-c', script], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
