import hashlib
import importlib

import pytest
import torch


def api():
    try: return importlib.import_module('experiments.leaf_refinement.train')
    except ModuleNotFoundError as exc: pytest.fail(f'training contract missing: {exc}')


def authority():
    rows = []
    for source in ('plantvillage', 'plantseg'):
        for label in ('early_blight', 'late_blight', 'leaf_mold'):
            for fold in range(3):
                for member in range(2):
                    uid = f'{source}:{label}:{fold}:{member}'
                    rows.append(dict(image_id=uid, dataset_id=source, label_id=label,
                        group_id=uid, image_sha256=hashlib.sha256(uid.encode()).hexdigest(),
                        split='train', fold=fold))
    return rows


class GeneratedCache:
    def __init__(self):
        from experiments.leaf_refinement.runtime import PREPROCESS_IDENTITY
        self.identity = dict(schema_version=1, encoder_identity={'weights_sha256':'a'*64},
                             preprocess_identity=PREPROCESS_IDENTITY)
        self.seen = []

    def get(self, record):
        self.seen.append(record['image_id'])
        cls = torch.arange(384, dtype=torch.float32) + int(record['image_sha256'][:3],16)/100
        return cls, cls.expand(400,-1).clone()


def test_balanced_sampler_canonical_order_seed_and_groups():
    mod = api()
    records = [r for r in authority() if r['fold'] != 0]
    draws = mod.balanced_batches(records, seed=4, steps=3)
    assert draws == mod.balanced_batches(list(reversed(records)), seed=4, steps=3)
    mapping = {r['image_id']: r for r in records}
    for batch in draws:
        assert len(batch) == 12
        for source in ('plantvillage','plantseg'):
            for label in ('early_blight','late_blight','leaf_mold'):
                groups = [mapping[i]['group_id'] for i in batch
                          if mapping[i]['dataset_id'] == source and mapping[i]['label_id'] == label]
                assert len(groups) == len(set(groups)) == 2


@pytest.mark.parametrize('bad', ['missing', 'duplicate', 'held', 'cross_group', 'hash'])
def test_membership_errors_fail_before_artifacts(tmp_path, bad):
    mod = api()
    rows = authority(); records = [dict(r) for r in rows if r['fold'] != 0]
    if bad == 'missing': records.pop()
    if bad == 'duplicate': records.append(records[0])
    if bad == 'held': records[0] = next(r for r in rows if r['fold'] == 0)
    if bad == 'cross_group': rows[1]['group_id'] = rows[2]['group_id']
    if bad == 'hash': records[0]['image_sha256'] = 'b'*64
    output = tmp_path/'fit'
    with pytest.raises(ValueError):
        mod.fit_head(records, GeneratedCache(), output, arm='P', fold=0, seed=20260926,
                     authority=rows, max_seconds=30, engineering=True)
    assert not output.exists()


def test_missing_cell_sampler_refuses():
    rows = authority()
    with pytest.raises(ValueError): api().balanced_batches(rows[:-6], seed=1, steps=1)


@pytest.mark.parametrize('arm', ['P', 'A', 'M'])
def test_generated_terminal_fit_reload_and_no_held_reads(tmp_path, monkeypatch, arm):
    mod = api(); rows = authority(); fit = [r for r in rows if r['fold'] != 0]
    cache = GeneratedCache()
    old_threads = torch.get_num_threads()
    receipt = mod.fit_head(fit, cache, tmp_path/'fit', arm=arm, fold=0, seed=20260926,
                          authority=rows, max_seconds=60, engineering=True)
    assert torch.get_num_threads() == old_threads
    assert receipt['epochs'] == 50 and receipt['optimizer_steps'] == 100
    assert receipt['actual_seed'] == 20260926
    assert set(cache.seen) == {r['image_id'] for r in fit}
    assert receipt['engineering'] is True
    assert not (tmp_path/'fit'/'optimizer.pt').exists()
    model, metadata = mod.load_head(tmp_path/'fit')
    assert metadata == receipt
    prediction = mod.predict_records(model, [rows[0]], cache)[0]
    assert prediction['image_id'] == rows[0]['image_id']
    assert prediction['labels'] == ['early_blight', 'late_blight', 'leaf_mold']
    assert sum(prediction['scores']) == pytest.approx(1)
    other = GeneratedCache(); other.identity['encoder_identity'] = {'weights_sha256': 'b'*64}
    with pytest.raises(ValueError): mod.predict_records(model, [rows[0]], other)
    from experiments.leaf_refinement import runtime, assets
    class Encoder(torch.nn.Module):
        def forward_features(self, image):
            return dict(x_norm_clstoken=torch.ones(1,384), x_norm_patchtokens=torch.ones(1,400,384))
    monkeypatch.setattr(assets, 'load_encoder', lambda _: (Encoder(), cache.identity['encoder_identity']))
    with pytest.raises(ValueError, match='engineering'):
        runtime.load_predictor(tmp_path/'unused.json', tmp_path/'fit')
    predictor = runtime.load_predictor(tmp_path/'unused.json', tmp_path/'fit', allow_engineering=True)
    assert predictor.describe()['engineering_only'] is True
    monkeypatch.setattr(assets, 'load_encoder', lambda _: (Encoder(), {'weights_sha256':'f'*64}))
    with pytest.raises(ValueError, match='encoder'):
        runtime.load_predictor(tmp_path/'unused.json', tmp_path/'fit', allow_engineering=True)
    (tmp_path/'fit'/'head.pt').write_bytes(b'corrupt')
    with pytest.raises(ValueError): mod.load_head(tmp_path/'fit')


def test_scientific_population_and_deadline_refuse(tmp_path):
    mod = api(); rows = authority(); fit = [r for r in rows if r['fold'] != 0]
    with pytest.raises(ValueError):
        mod.fit_head(fit, GeneratedCache(), tmp_path/'fit', arm='P', fold=0, seed=20260926,
                     authority=rows, max_seconds=30, engineering=False)
    with pytest.raises(ValueError):
        mod.fit_head(fit, GeneratedCache(), tmp_path/'other', arm='P', fold=0, seed=20260926,
                     authority=rows, max_seconds=-1, engineering=True)
