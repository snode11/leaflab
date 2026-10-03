import importlib
import math

import pytest


def subject():
    return importlib.import_module('experiments.leaf_refinement.readiness')


def rows():
    return [dict(image_id=f'{s}-{label}-{g}-{i}', group_id=f'{s}-{label}-{g}',
                 dataset_id=s, label_id=label, split='train', eligibility='leaf',
                 image_sha256=f'{n:064x}', image_path=f'images/{n}.png')
            for n, (s, label, g, i) in enumerate(
                ( (s, label, g, i) for s in ('plantseg', 'plantvillage')
                  for label in ('early_blight', 'late_blight', 'leaf_mold')
                  for g in range(3) for i in range(2)), 1)]


def test_source_examples_are_order_stable_two_distinct_groups_per_cell():
    m = subject()
    selected = m.select_examples(rows())
    assert selected == m.select_examples(list(reversed(rows())))
    assert len(selected) == 12
    assert len({r['group_id'] for r in selected}) == 12
    assert all(r['image_id'].endswith('-0') for r in selected)


@pytest.mark.parametrize('mutation', ['validation', 'duplicate', 'mixed_group', 'missing_cell'])
def test_source_selection_refuses_invalid_input(mutation):
    m = subject(); items = rows()
    if mutation == 'validation': items[0]['split'] = 'validation'
    if mutation == 'duplicate': items.append(dict(items[0]))
    if mutation == 'mixed_group': items[0]['group_id'] = items[-1]['group_id']
    if mutation == 'missing_cell': items = items[6:]
    with pytest.raises(ValueError): m.select_examples(items)


def test_nearest_rank_and_exact_per_image_gate():
    m = subject()
    assert m.nearest_rank_p95(list(range(1, 21))) == 19
    cases = [dict(latency_seconds=[.1] * 20), dict(latency_seconds=[5.01] * 20)]
    assert m.latency_gate(cases) is False
    assert m.latency_gate([dict(latency_seconds=[5.0] * 20)]) is True


@pytest.mark.parametrize('values', [[], [1.0] * 19, [math.nan] * 20, [-1.0] * 20, [True] * 20])
def test_latency_evidence_must_have_twenty_finite_positive_samples(values):
    with pytest.raises(ValueError): subject().latency_gate([dict(latency_seconds=values)])


def test_integrity_decode_and_crop_are_inside_timed_callable(tmp_path):
    from PIL import Image
    import hashlib
    m = subject(); image = tmp_path/'leaf.png'
    Image.new('RGB', (80, 40), (32, 128, 64)).save(image)
    row = dict(image_path='leaf.png', image_sha256=hashlib.sha256(image.read_bytes()).hexdigest())
    seen = []
    class Predictor:
        def predict(self, image, *, mode, focus_box=None):
            seen.append((image.size, mode, focus_box))
            return dict(scores=[.2, .3, .5], predicted_label='leaf_mold')
    call = m.image_call(Predictor(), row, tmp_path, 'focus')
    assert call()['predicted_label'] == 'leaf_mold'
    assert seen == [((80, 40), 'focus', [0.25, 0.25, 0.75, 0.75])]
    image.write_bytes(b'bad changed input')
    with pytest.raises(ValueError, match='identity'): call()


def test_image_path_cannot_escape_or_symlink(tmp_path):
    m = subject()
    with pytest.raises(ValueError):
        m.image_call(object(), dict(image_path='../outside.png', image_sha256='a'*64), tmp_path, 'automatic')


def test_no_import_side_effects():
    m = subject()
    assert m.PRECISION == 'float32'
    assert m.CENTRAL_FOCUS == [0.25, 0.25, 0.75, 0.75]


def test_benchmark_receipt_all_graphs_images_modes_without_accuracy_claim(monkeypatch):
    m = subject(); warmup_calls = []
    class Predictor:
        def describe(self): return {'engineering_only': True, 'identity': 'generated'}
    monkeypatch.setattr(m, 'image_call', lambda predictor, row, root, mode:
                        lambda: warmup_calls.append((row['image_id'], mode)))
    receipt = m.run_benchmark(lambda arm: Predictor(), rows(), '.', 'a'*64,
                             measure=lambda call: .01, rss=lambda: 1000)
    assert receipt['stage'] == 'initialized_engineering' and receipt['complete']
    assert receipt['passed'] is True and receipt['peak_rss_bytes'] == 1000
    assert len(warmup_calls) == 3 * 12 * 2 * 3
    assert set(receipt['graphs']) == {'P', 'A', 'M'}
    assert all(len(g['cases']) == 24 for g in receipt['graphs'].values())
    assert all(len(c['latency_seconds']) == 20 for g in receipt['graphs'].values() for c in g['cases'])
    assert 'accuracy' not in receipt


def test_engineering_benchmark_requires_initialized_identity(monkeypatch):
    m = subject()
    class Predictor:
        def describe(self): return {'engineering_only': False}
    with pytest.raises(ValueError, match='engineering'):
        m.run_benchmark(lambda arm: Predictor(), rows(), '.', 'a'*64)


def test_benchmark_memory_failure_is_not_latency_success(monkeypatch):
    m = subject()
    class Predictor:
        def describe(self): return {'engineering_only': True}
    monkeypatch.setattr(m, 'image_call', lambda *a: lambda: None)
    receipt = m.run_benchmark(lambda arm: Predictor(), rows(), '.', 'a'*64,
                             measure=lambda call: .01, rss=lambda: 2147483649)
    assert receipt['passed'] is False
    assert all(g['passed'] for g in receipt['graphs'].values())


def test_cli_refuses_existing_output_before_loading_models(tmp_path, monkeypatch):
    m = subject(); output = tmp_path/'receipt.json'; output.write_text('retained')
    with pytest.raises(ValueError, match='fresh'):
        m.benchmark_from_paths('missing', 'missing', '.', output)
    assert output.read_text() == 'retained'
