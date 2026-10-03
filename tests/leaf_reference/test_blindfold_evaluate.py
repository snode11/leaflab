"""Blindfold numerical contract: generated rows, no pixels or models."""
import copy
import importlib
import hashlib
import json
import math
import sys
import types

import pytest

LABELS = ('early_blight', 'late_blight', 'leaf_mold')


def module():
    return importlib.import_module('experiments.leaf_reference.blindfold_evaluate')


def population():
    return [dict(image_id=str(i), dataset_id='plantseg', split='validation' if i < 3 else 'test',
                 group_id=f'g{i}', image_sha256=f'{i:064x}', label_id=LABELS[i % 3], eligibility='leaf')
            for i in range(6)]


def row(i, condition='blindfold_combined', status='valid'):
    item = population()[i]
    errors = [.2, .2, .2]; errors[i % 3] = .1
    context = [.1, .2, .2]
    if i % 3 == 0: context = [.2, .1, .2]
    scores = [math.exp(-x / .05) for x in errors]
    return dict(schema_version=1, method_id='blindfold_leaf_v1', synthetic=True,
                condition=condition, **{k:item[k] for k in ('image_id','dataset_id','group_id','image_sha256','split')},
                status=status, predicted_label=LABELS[i % 3] if status == 'valid' else None,
                probabilities=[x/sum(scores) for x in scores] if status == 'valid' else None,
                class_errors=errors if status == 'valid' and condition.startswith('blindfold_') else None,
                tile_errors=[errors[:] for _ in range(16)] if status == 'valid' and condition.startswith('blindfold_') else None,
                context_class_errors=context if status == 'valid' and condition.startswith('blindfold_') else None,
                context_tile_errors=[context[:] for _ in range(16)] if status == 'valid' and condition.startswith('blindfold_') else None,
                reason='nonfinite_output' if status != 'valid' else None)


def test_full_denominator_pairing_and_context_source_split():
    result = module().evaluate_blindfold(population(), [row(0), row(1, status='error')],
                                       baseline_predictions=[row(i, 'tile_ce') for i in range(6)])
    assert result['method_id'] == 'blindfold_leaf_v1' and result['synthetic'] is True
    metric = result['sources']['plantseg']['validation']
    assert metric['accuracy'] == pytest.approx(1/3)
    assert metric['paired']['harmed'] == 2
    assert metric['paired']['macro_f1_delta'] == pytest.approx(-2/3)
    assert metric['status_counts'] == {'valid':1, 'error':1, 'missing':1}
    context = metric['context_diagnostic']
    assert context['n_valid'] == 1 and context['n_images'] == 3
    assert context['label_changes'] == 1 and context['label_change_rate'] == pytest.approx(1/3)
    assert context['mean_absolute_class_error_change'] == pytest.approx(.2/3)
    assert context['context_use_flag'] is True
    assert result['sources']['plantseg']['test']['context_diagnostic']['context_use_flag'] is False


@pytest.mark.parametrize('fault', ['mean','context_mean','label','probabilities','shape','range','nan',
                                  'method','synthetic','split','truth','ce_errors','baseline'])
def test_forged_rows_refuse(fault):
    records = [row(0), row(1)]
    r = records[0]
    if fault == 'mean': r['class_errors'][0] = .05
    if fault == 'context_mean': r['context_class_errors'][0] = .8
    if fault == 'label': r['predicted_label'] = LABELS[1]
    if fault == 'probabilities': r['probabilities'] = [1,0,0]
    if fault == 'shape': r['tile_errors'].pop()
    if fault == 'range': r['tile_errors'][0][0] = -1
    if fault == 'nan': r['tile_errors'][0][0] = float('nan')
    if fault == 'method': r['method_id'] = 'automatic_leaf_consistency_v1'
    if fault == 'synthetic': r['synthetic'] = False
    if fault == 'split': r['split'] = 'test'
    if fault == 'truth': r['true_label'] = LABELS[0]
    if fault == 'ce_errors':
        for r in records: r['condition'] = 'whole_ce'
    kwargs = {'baseline_predictions':[row(0,'whole_ce')]} if fault == 'baseline' else {}
    with pytest.raises(ValueError): module().evaluate_blindfold(population(), records, **kwargs)


def test_first_argmin_tie_and_no_mutation():
    r = row(0)
    r.update(class_errors=[.2]*3, tile_errors=[[.2]*3 for _ in range(16)], probabilities=[1/3]*3)
    original = copy.deepcopy(r)
    module().evaluate_blindfold(population(), [r])
    assert r == original
    r['predicted_label'] = LABELS[1]
    with pytest.raises(ValueError): module().evaluate_blindfold(population(), [r])


def test_ce_context_is_not_applicable():
    report = module().evaluate_blindfold(population(), [row(0,'whole_ce')])
    assert report['sources']['plantseg']['validation']['context_diagnostic'] is None


@pytest.mark.parametrize('fault', [None,'output','manifest','condition','synthetic','partial'])
def test_cli_completed_binding_and_immutable_report(tmp_path,monkeypatch,fault):
    manifest = tmp_path/'manifest.json'
    manifest.write_text(json.dumps(dict(items=population(),synthetic=True)))
    fake = types.ModuleType('experiments.leaf_reference.automatic_data')
    fake.load_whole_image_manifest = lambda path,purpose: json.loads(path.read_text())
    monkeypatch.setitem(sys.modules,fake.__name__,fake)
    prediction = tmp_path/'p.jsonl'
    prediction.write_text(json.dumps(row(0))+'\n')
    binding = dict(schema_version=1,method_id='blindfold_leaf_v1',condition='blindfold_combined',
                   synthetic=True,checkpoint_sha256='a'*64,
                   manifest_sha256=hashlib.sha256(manifest.read_bytes()).hexdigest(),
                   output_sha256=hashlib.sha256(prediction.read_bytes()).hexdigest())
    if fault == 'output': binding['output_sha256'] = 'b'*64
    if fault == 'manifest': binding['manifest_sha256'] = 'b'*64
    if fault == 'condition': binding['condition'] = 'tile_ce'
    if fault == 'synthetic': binding['synthetic'] = False
    if fault == 'partial': del binding['output_sha256']
    sidecar = tmp_path/'p.jsonl.binding.json'; sidecar.write_text(json.dumps(binding))
    output = tmp_path/'report.json'
    args = ['--manifest',str(manifest),'--predictions',str(prediction),'--output',str(output)]
    if fault:
        with pytest.raises(ValueError): module().main(args)
        assert not output.exists()
    else:
        assert module().main(args) == 0
        before = output.read_bytes()
        assert module().main(args) == 0 and output.read_bytes() == before
        report = json.loads(before)
        assert report['input_sha256']['predictions'] == binding['output_sha256']
        assert report['synthetic'] is True


def test_error_row_requires_outputs_null_and_bounded_reason():
    r = row(0,status='error')
    r['reason'] = ''
    with pytest.raises(ValueError): module().evaluate_blindfold(population(),[r])
    r['reason'] = 'nonfinite_output'; r['class_errors'] = [0,0,0]
    with pytest.raises(ValueError): module().evaluate_blindfold(population(),[r])


@pytest.mark.parametrize('case', ['rounded_mean_tie', 'rounded_softmax_tie'])
def test_float32_saved_error_decision_is_authoritative(case):
    import torch
    from experiments.leaf_reference.blindfold import score_patches
    r = row(0)
    if case == 'rounded_mean_tie':
        pred = torch.full((1,16,3,3,16,16), .5)
        pred[:,:,2] = .6
        pred[0,0,0] = torch.nextafter(torch.tensor(.5),torch.tensor(1.))
        out = score_patches(pred,torch.zeros((1,16,3,16,16)))
        errors = out['class_errors'][0].tolist()
        tiles = out['tile_errors'][0].tolist()
        probabilities = out['logits'].softmax(-1)[0].tolist()
        assert errors[0] == errors[1]
        assert sum(t[0] for t in tiles)/16 > sum(t[1] for t in tiles)/16
    else:
        errors = [0.009999999776482582,0.009999998845160007,1.0]
        tiles = [errors[:] for _ in range(16)]
        probabilities = (-torch.tensor(errors)/.05).softmax(-1).tolist()
        assert probabilities[0] == probabilities[1] and errors[1] < errors[0]
    choice = min(range(3),key=errors.__getitem__)
    r.update(class_errors=errors,tile_errors=tiles,predicted_label=LABELS[choice],
             probabilities=probabilities,context_class_errors=errors[:],context_tile_errors=copy.deepcopy(tiles))
    assert module().validate_errors(r) == errors
    result = module().evaluate_blindfold(population(),[r])
    diagnostic = result['sources']['plantseg']['validation']['context_diagnostic']
    assert diagnostic['label_changes'] == 0
    assert diagnostic['mean_absolute_class_error_change'] == 0
    r['predicted_label'] = LABELS[(choice+1)%3]
    with pytest.raises(ValueError): module().evaluate_blindfold(population(),[r])
