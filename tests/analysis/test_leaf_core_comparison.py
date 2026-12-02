"""Small-record reconciliation only: no images, model assets or empirical replay."""
import copy
import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
BUILDER = ROOT / 'outputs/reports/2026-09-27_build_leaf_core_comparison.py'


def module():
    assert BUILDER.is_file(), 'approved comparison builder is not implemented'
    spec = importlib.util.spec_from_file_location('leaf_comparison', BUILDER)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


def test_complete_source_bound_report():
    m = module()
    report = m.build(ROOT)
    m.validate(report, ROOT)
    assert len(report['rows']) == 45
    assert len({r['condition_id'] for r in report['rows']}) == 15
    assert {r['dataset_id'] for r in report['rows']} == {'plantcity', 'plantseg', 'imtiaz'}
    for row in report['rows']:
        assert row['n_images'] == {'plantcity': 842, 'plantseg': 39, 'imtiaz': 59}[row['dataset_id']]
        for field, binding in row['bindings'].items():
            source = json.loads((ROOT / report['sources'][binding['source']]['path']).read_text())
            assert row[field] == m.pointer(source, binding['pointer'])


@pytest.mark.parametrize('field,value', [
    ('accuracy', 0.123), ('n_images', 841), ('seeds', [1, 2, 3]),
    ('accuracy_sample_sd', 0.9),
])
def test_changed_evidence_refuses(field, value):
    m = module()
    report = m.build(ROOT)
    report['rows'][0][field] = value
    with pytest.raises(ValueError):
        m.validate(report, ROOT)


def test_missing_condition_and_pointer_tamper_refuse():
    m = module()
    report = m.build(ROOT)
    changed = copy.deepcopy(report)
    changed['rows'].pop()
    with pytest.raises(ValueError):
        m.validate(changed, ROOT)
    report['rows'][0]['bindings']['accuracy']['pointer'] = '/wrong'
    with pytest.raises(ValueError):
        m.validate(report, ROOT)


def test_primary_is_not_mean_and_timing_is_actual_b():
    m = module()
    report = m.build(ROOT)
    primary = report['primary_checkpoints']
    assert primary['dino']['seed'] == primary['compact']['seed'] == 20260926
    assert primary['dino']['checkpoint_bytes'] == 88564637
    assert primary['compact']['checkpoint_bytes'] == 5073159
    assert primary['dino']['metrics']['plantseg']['correct'] == 37
    assert primary['compact']['metrics']['plantseg']['correct'] == 30
    mean = next(r for r in report['rows'] if r['condition_id'] == 'dino_b' and r['dataset_id'] == 'plantseg')
    assert mean['accuracy'] != primary['dino']['metrics']['plantseg']['accuracy']
    assert report['timing']['dino_b']['arm'] == 'B'
    assert report['timing']['dino_b']['timed_passes'] == 2
    assert 'not measured/retained here' in report['missing_evidence']['vlm_cpu']


def test_deterministic_render_and_report_caveats():
    m = module()
    first, second = m.build(ROOT), m.build(ROOT)
    assert m.canonical(first) == m.canonical(second)
    assert m.render(first) == m.render(second)
    text = m.render(first)
    for required in ['sample SD', 'not a confidence interval', 'one leaf-mold', 'no_go', 'not R', 'No speed-ranking']:
        assert required in text
    assert '20261026' in text and '20261126' in text
    assert text.count('| DINO ordinary B |') == 3


def test_source_hash_and_primary_tamper_refuse():
    m = module()
    report = m.build(ROOT)
    report['sources']['presentation']['sha256'] = '0' * 64
    with pytest.raises(ValueError):
        m.validate(report, ROOT)
    report = m.build(ROOT)
    report['primary_checkpoints']['compact']['metrics']['plantseg']['accuracy'] = 1.0
    with pytest.raises(ValueError):
        m.validate(report, ROOT)


def test_generated_pointer_and_all_seed_counts_match_original_records():
    m = module()
    assert m.pointer({'a/b': [{'~key': 3}]}, '/a~1b/0/~0key') == 3
    report = m.build(ROOT)
    sources = {key: json.loads((ROOT / item['path']).read_text()) for key, item in report['sources'].items()}
    for row in report['rows']:
        if 'seeds' not in row:
            continue
        assert len(row['seeds']) == len(set(row['seeds'])) == 3
        for index, binding in enumerate(row['individual_bindings']):
            original = m.pointer(sources[binding['source']], binding['pointer'])
            assert original['n'] == row['n_images']
            assert original['correct'] == row['correct_by_seed'][index]
            assert original.get('valid', original['n'] - original.get('invalid', 0)) == row['valid_by_seed'][index]


def test_timing_scope_and_primary_source_binding_refuse_tamper():
    m = module()
    report = m.build(ROOT)
    report['timing']['dino_b']['arm'] = 'R'
    with pytest.raises(ValueError):
        m.validate(report, ROOT)


def test_published_bytes_match_deterministic_builder():
    m = module()
    report = m.build(ROOT)
    directory = ROOT / 'outputs/reports'
    assert (directory / (m.STEM + '.json')).read_text() == m.canonical(report)
    assert (directory / (m.STEM + '.md')).read_text() == m.render(report)
