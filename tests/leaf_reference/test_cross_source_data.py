"""Data controls for the representation study; generated leaves only."""
from collections import Counter
import importlib
import importlib.util
import random
import runpy
from pathlib import Path

import pytest
import torch


def module():
    name = 'experiments.leaf_reference.cross_source_data'
    assert importlib.util.find_spec(name), 'cross-source data implementation missing'
    return importlib.import_module(name)


def rows():
    from experiments.leaf_reference.data import LABELS, SOURCES
    return [dict(image_id=f'{s}-{c}-{g}-{i}', dataset_id=s, label_id=c,
                 group_id=f'{s}-{c}-{g}', split='train', eligibility='leaf')
            for s in SOURCES for c in LABELS for g in range(4)
            for i in range(g + 1)]


def test_balanced_batches_equal_cells_distinct_groups_deterministic():
    m = module(); items = rows()
    state = random.getstate()
    batches = m.balanced_batches(items, seed=123, steps=10)
    assert random.getstate() == state
    assert batches == m.balanced_batches(items, seed=123, steps=10)
    assert batches != m.balanced_batches(items, seed=124, steps=10)
    assert len(batches) == 10
    for batch in batches:
        assert len(batch) == len(set(batch)) == 12
        selected = [items[i] for i in batch]
        assert len({r['group_id'] for r in selected}) == 12
        assert set(Counter((r['dataset_id'], r['label_id']) for r in selected).values()) == {2}


@pytest.mark.parametrize('fault', ['heldout', 'missing_cell', 'one_group', 'duplicate', 'shared_group', 'bad_label', 'empty'])
def test_invalid_sampler_inputs_rejected(fault):
    items = rows()
    if fault == 'heldout': items[0]['split'] = 'validation'
    if fault == 'missing_cell': items = [r for r in items if r['label_id'] != 'early_blight']
    if fault == 'one_group': items = [r for r in items if r['group_id'].endswith('-0')]
    if fault == 'duplicate': items.append(items[0].copy())
    if fault == 'shared_group': items[-1]['group_id'] = items[0]['group_id']
    if fault == 'bad_label': items[0]['label_id'] = 'healthy'
    if fault == 'empty': items = []
    with pytest.raises(ValueError): module().balanced_batches(items, seed=1, steps=1)


@pytest.mark.parametrize('key,value', [('steps', 0), ('steps', True), ('seed', -1), ('seed', True)])
def test_invalid_sampling_configuration(key, value):
    config = dict(seed=1, steps=1); config[key] = value
    with pytest.raises(ValueError): module().balanced_batches(rows(), **config)


def test_sampling_is_group_uniform_not_duplicate_image_weighted():
    items = rows(); counts = Counter()
    for batch in module().balanced_batches(items, seed=123, steps=1200):
        counts.update(items[i]['group_id'] for i in batch)
    # Every group appears in about half the batches despite 1..4 photos/group.
    assert all(500 < count < 700 for count in counts.values())


def test_image_views_match_existing_original_pixel_geometry(tmp_path):
    from PIL import Image
    from experiments.leaf_reference.investigator import prepare_canvas, prepare_region
    image = Image.new('RGB', (90, 120), (60, 90, 150)); image.save(tmp_path/'leaf.png')
    views = module().image_views(tmp_path/'leaf.png', image_size=64)
    expected = torch.stack([prepare_canvas(image, size=64)] + [prepare_region(image, i, size=64) for i in range(9)])
    expected = (expected - torch.tensor([.485, .456, .406])[None, :, None, None]) / torch.tensor([.229, .224, .225])[None, :, None, None]
    assert views.shape == (10, 3, 64, 64) and views.dtype == torch.float32
    assert torch.equal(views, expected) and torch.isfinite(views).all()
    assert not views.requires_grad


def test_source_admission_preserves_records_and_rejects_changed_bytes(tmp_path):
    factory = runpy.run_path(str(Path(__file__).with_name('test_challenger_run.py')))['source_fixture']
    source = factory(tmp_path/'images')
    document, source_sha, records = module().admit_source(source, synthetic=True)
    assert len(records) == 24 and len(source_sha) == 64
    assert [r['item'] for r in records] == document['items']
    records[0]['path'].write_bytes(b'broken')
    with pytest.raises(ValueError): module().admit_source(source, synthetic=True)
