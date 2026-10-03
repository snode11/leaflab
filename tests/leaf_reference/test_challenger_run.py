"""One real generated-image pipeline, including a separate human challenge."""
import hashlib
import importlib
import importlib.util
import json

import pytest


def runner():
    name = 'experiments.leaf_reference.challenger_run'
    assert importlib.util.find_spec(name), 'challenger runner missing'
    return importlib.import_module(name)


def source_fixture(root):
    from PIL import Image
    from experiments.leaf_reference.data import LABELS, SOURCES
    root.mkdir()
    rows = []
    for source in SOURCES:
        for label in LABELS:
            for group in range(4):
                identity = f'{source}-{label}-{group}'
                image = root / f'{identity}.png'
                Image.new('RGB', (72, 80), (len(rows)*9, 60, 100)).save(image)
                rows.append(dict(image_id=identity, dataset_id=source, label_id=label,
                    group_id=identity, split='train' if group < 3 else 'validation',
                    eligibility='leaf', image_path=image.name,
                    image_sha256=hashlib.sha256(image.read_bytes()).hexdigest()))
    path = root / 'source.json'
    path.write_text(json.dumps(dict(schema_version=1, synthetic=True,
        workflow='automatic_leaf_whole_image_v1', input_kind='whole_image',
        image_root=str(root), labels=list(LABELS), source_cohort_sha256='a'*64, items=rows)))
    return path


def test_generated_images_to_complete_fit_eval_and_manual_challenge(tmp_path):
    m = runner(); source = source_fixture(tmp_path/'images'); output = tmp_path/'run'
    result = m.run_challenger(source, None, output, synthetic=True, image_size=64,
                              epochs=1, gate_epochs=1)
    assert result['complete'] is True and result['synthetic'] is True
    assert result['source_train_images'] == 18 and result['source_validation_images'] == 6
    assert result['automatic_conditions'] == ['preview', 'detail', 'fusion', 'correction']
    assert result['new_artifact_bytes'] < 250*1024**2
    for relative, expected in result['outputs'].items():
        assert hashlib.sha256((output/relative).read_bytes()).hexdigest() == expected
    report = json.loads((output/'evaluation'/'report.json').read_text())
    assert report['population_count'] == 6
    assert len((output/'evaluation'/'predictions.jsonl').read_text().splitlines()) == 6
    cache = output/'features.pt'; checkpoint = output/'fit'/'selected.pt'
    before = checkpoint.read_bytes(); cache_before = cache.read_bytes()
    identity = json.loads(source.read_text())['items'][-1]['image_id']
    ordinary = m.challenge_regions(cache, checkpoint, identity, [], synthetic=True)
    excluded = m.challenge_regions(cache, checkpoint, identity, [0, 2, 8], synthetic=True)
    empty = m.challenge_regions(cache, checkpoint, identity, list(range(9)), synthetic=True)
    assert ordinary['manual_challenge'] is True and excluded['excluded_regions'] == [0, 2, 8]
    assert all(excluded['attention'][i] == [0., 0., 0.] for i in (0, 2, 8))
    assert empty['detail_available'] is False and empty['action'] == 'preview'
    assert all(c['probabilities'] == empty['conditions']['preview']['probabilities']
               for c in empty['conditions'].values())
    assert empty['automatic_benchmark_eligible'] is False
    assert checkpoint.read_bytes() == before and cache.read_bytes() == cache_before
    with pytest.raises(ValueError, match='fresh|exist'):
        m.run_challenger(source, None, output, synthetic=True, image_size=64, epochs=1, gate_epochs=1)
    for bad in ([True], [9], [-1], [1, 1]):
        with pytest.raises(ValueError):
            m.challenge_regions(cache, checkpoint, identity, bad, synthetic=True)


def test_real_recipe_overrides_refused_before_work(tmp_path):
    with pytest.raises(ValueError, match='recipe|fixed'):
        runner().run_challenger(tmp_path/'missing', None, tmp_path/'out', epochs=1)
    assert not (tmp_path/'out').exists()


def test_failed_fit_cannot_publish_pipeline_success(tmp_path, monkeypatch):
    m = runner(); source = source_fixture(tmp_path/'images')
    def fail(*args, **kwargs):
        raise TimeoutError('test bounded fit')
    monkeypatch.setattr(m, 'fit_challenger', fail)
    with pytest.raises(TimeoutError):
        m.run_challenger(source, None, tmp_path/'run', synthetic=True, image_size=64,
                          epochs=1, gate_epochs=1)
    assert not (tmp_path/'run'/'completion.json').exists()
