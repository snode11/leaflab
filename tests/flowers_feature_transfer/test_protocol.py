"""Generated metadata only; no scientific arrays, images, models or remote work."""
import hashlib
import importlib
from pathlib import Path

import pytest


def api():
    name = 'experiments.flowers_feature_transfer.protocol'
    assert (Path(__file__).resolve().parents[2] / 'experiments/flowers_feature_transfer/protocol.py').is_file(), 'Missing bounded feature-transfer protocol'
    return importlib.import_module(name)


def test_twelve_fixed_fresh_fits_and_original_twenty_epoch_recipe():
    p = api()
    assert p.SEEDS == (17, 29, 43)
    assert p.CONDITIONS == ('B', 'C', 'F', 'F_shuffle')
    assert p.fit_queue() == [(s, c) for s in p.SEEDS for c in p.CONDITIONS]
    plan = p.preparation_plan()
    assert plan['fits'] == 12 and plan['updates_per_fit'] == 1700
    assert plan['total_updates'] == 20400 and plan['epochs'] == 20 and plan['batch_size'] == 12
    assert plan['native_verified'] is False and plan['training_authorized'] is False
    assert plan['feature_weight'] == .25 and plan['relative_weight_F'] == 0
    assert plan['diagnostic_batches'] == [[e, b] for e in (1, 5, 10, 20) for b in range(1, 6)]
    assert p.feature_coefficient(1) == .05 and p.feature_coefficient(5) == .25
    assert p.feature_coefficient(20) == .25
    for epoch in (0, 21, True):
        with pytest.raises(ValueError):
            p.feature_coefficient(epoch)


def generated_rows():
    return [dict(image_id=i + 1, label=i // 3, split='train') for i in range(6)]


def test_classwise_sha_cycle_is_seed_independent_bijective_and_preserves_view_position():
    p = api()
    rows = generated_rows()
    for epoch in (1, 5, 20):
        mapping = p.feature_permutation(rows, epoch)
        assert mapping == p.feature_permutation(list(reversed(rows)), epoch)
        for label in (0, 1):
            ids = [r['image_id'] for r in rows if r['label'] == label]
            order = sorted(ids, key=lambda i: (hashlib.sha256(
                f'flowers-feature-repair-v1|{label}|{epoch}|{i}'.encode()).hexdigest(), i))
            assert {i: mapping[i] for i in ids} == {i: order[(j + 1) % 3] for j, i in enumerate(order)}
            assert set(mapping[i] for i in ids) == set(ids)
            assert all(mapping[i] != i for i in ids)
    with pytest.raises(ValueError):
        p.feature_permutation([dict(image_id=1, label=0, split='val')], 1)


def test_source_authentication_is_byte_only_and_closed_to_declared_text_pins(tmp_path, monkeypatch):
    p = api()
    pins = {}
    for name in p.SOURCE_PINS:
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        raw = ('# generated source fixture: ' + name).encode()
        path.write_bytes(raw)
        pins[name] = hashlib.sha256(raw).hexdigest()
    monkeypatch.setattr(p, 'SOURCE_PINS', pins)
    result = p.authenticate_source(tmp_path)
    assert result['source_files'] == p.SOURCE_PINS
    assert 'flowers102/model.py' in ' '.join(result['source_files'])
    assert 'teaching_bridge' not in ' '.join(result['source_files'])
    assert result['arrays_read'] is False and result['native_verified'] is False
    (tmp_path / 'experiments/flowers102/model.py').write_text('# changed generated fixture')
    with pytest.raises(ValueError, match='source identity'):
        p.authenticate_source(tmp_path)


def test_source_identity_refuses_a_generated_missing_or_modified_source(tmp_path):
    p = api()
    with pytest.raises((ValueError, OSError)):
        p.authenticate_source(tmp_path)


def test_preparation_imports_are_lazy_and_native_requires_authority_before_optional_imports(monkeypatch):
    import builtins
    p = api()
    spec = importlib.util.find_spec('experiments.flowers_feature_transfer.run')
    assert spec, 'Missing fail-closed native runner'
    run = importlib.import_module(spec.name)
    original = builtins.__import__

    def guarded(name, *args, **kwargs):
        assert name.split('.')[0] not in {'torch', 'numpy', 'PIL', 'torchvision'}
        return original(name, *args, **kwargs)

    monkeypatch.setattr(builtins, '__import__', guarded)
    with pytest.raises((ValueError, RuntimeError), match='authority'):
        run.execute(None, None, None)
    assert p.preparation_plan()['native_verified'] is False
