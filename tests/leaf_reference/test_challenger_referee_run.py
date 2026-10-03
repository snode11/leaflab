"""Generated cached embeddings exercise the complete nested-development path."""
import hashlib
import importlib
import importlib.util
import json

import pytest


def runner():
    name = 'experiments.leaf_reference.challenger_referee_run'
    assert importlib.util.find_spec(name), 'referee runner missing'
    return importlib.import_module(name)


def fixture_cache(tmp_path):
    import torch
    from experiments.leaf_reference.challenger_features import save_feature_cache
    from experiments.leaf_reference.challenger_train import fit_challenger
    from experiments.leaf_reference.data import LABELS, SOURCES
    from experiments.leaf_reference.relative_train import _items_sha
    rows = [dict(image_id=f'{s}-{c}-{g}', group_id=f'{s}-{c}-{g}', dataset_id=s,
                 label_id=c, split='train' if g < 6 else 'validation',
                 image_path=f'{s}-{c}-{g}.png', eligibility='leaf',
                 image_sha256=hashlib.sha256(f'{s}-{c}-{g}'.encode()).hexdigest())
            for s in SOURCES for c in LABELS for g in range(7)]
    gen = torch.Generator().manual_seed(912)
    payload = dict(schema_version=1, method_id='leaf_challenger_features_v1',
        synthetic=True, labels=list(LABELS), image_size=224, feature_dim=576,
        encoder_sha256=None, source_manifest_sha256='a'*64,
        source_items_sha256=_items_sha(rows), items=rows,
        overview=torch.randn(len(rows), 576, generator=gen),
        regions=torch.randn(len(rows), 9, 576, generator=gen))
    cache = tmp_path/'cache.pt'
    save_feature_cache(payload, cache)
    fit_challenger(cache, tmp_path/'original', synthetic=True, epochs=1, gate_epochs=1)
    return cache, tmp_path/'original'/'selected.pt'


def test_complete_nested_run_keeps_originals_and_only_training_rows(tmp_path):
    m = runner()
    cache, base = fixture_cache(tmp_path)
    before = (cache.read_bytes(), base.read_bytes())
    output = tmp_path/'referee'
    result = m.run_referee_study(cache, base, output, synthetic=True,
                                  base_epochs=1, policy_epochs=1)
    assert result['complete'] is True
    assert result['source_train_images'] == 36
    assert result['source_validation_images_evaluated'] == 0
    assert result['external_images_evaluated'] == 0
    assert result['environment']['device'] == 'cpu'
    assert result['environment']['threads'] == 2
    assert result['base_fits'] == 12 and result['policy_fits'] == 8
    assert result['new_artifact_bytes'] < 50*1024**2
    for name, digest in result['outputs'].items():
        assert hashlib.sha256((output/name).read_bytes()).hexdigest() == digest
    rows = [json.loads(s) for s in (output/'fit'/'nested_predictions.jsonl').read_text().splitlines()]
    assert len(rows) == 36 and all(row['split'] == 'train' for row in rows)
    assert json.loads((output/'report.json').read_text())
    assert before == (cache.read_bytes(), base.read_bytes())
    assert not (output/'features.pt').exists()
    with pytest.raises(ValueError, match='fresh|exist'):
        m.run_referee_study(cache, base, output, synthetic=True, base_epochs=1, policy_epochs=1)


def test_real_overrides_rejected_before_creating_output(tmp_path):
    with pytest.raises(ValueError, match='recipe|fixed'):
        runner().run_referee_study(tmp_path/'missing', tmp_path/'base', tmp_path/'out', base_epochs=1)
    assert not (tmp_path/'out').exists()


def test_failed_nested_fit_never_publishes_complete(tmp_path, monkeypatch):
    m = runner()
    cache, base = fixture_cache(tmp_path)
    def fail(*args, **kwargs):
        raise TimeoutError('bounded nested fit')
    monkeypatch.setattr(m, 'run_nested_referee', fail)
    with pytest.raises(TimeoutError):
        m.run_referee_study(cache, base, tmp_path/'out', synthetic=True, base_epochs=1, policy_epochs=1)
    assert not (tmp_path/'out'/'completion.json').exists()


def test_storage_headroom_before_fit(tmp_path, monkeypatch):
    m = runner()
    monkeypatch.setattr(m.shutil, 'disk_usage', lambda _: type('Usage', (), {'free': 1024})())
    with pytest.raises(ValueError, match='storage|space|headroom'):
        m.run_referee_study(tmp_path/'cache', tmp_path/'base', tmp_path/'out')
    assert not (tmp_path/'out').exists()
