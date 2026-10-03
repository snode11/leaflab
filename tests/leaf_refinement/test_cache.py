import importlib

import pytest
import torch


def api():
    try: return importlib.import_module('experiments.leaf_refinement.cache')
    except ModuleNotFoundError as exc: pytest.fail(f'cache contract missing: {exc}')


def record():
    return dict(image_id='fixture', image_sha256='a'*64, label_id='early_blight', split='train')


def identity():
    return dict(schema_version=1, encoder_identity={'weights_sha256': 'b'*64},
                preprocess_identity={'recipe': 'fixed-v1'})


def test_identity_bound_roundtrip_and_read_only_constructor(tmp_path):
    mod = api()
    root = tmp_path / 'cache'
    cache = mod.FeatureCache(root, identity())
    assert not root.exists()
    cls, patches = torch.ones(384), torch.ones(400, 384)
    cache.put(record(), cls, patches)
    actual = cache.get(record())
    assert torch.equal(actual[0], cls) and torch.equal(actual[1], patches)
    # Labels do not determine a per-image feature key.
    assert torch.equal(cache.get(dict(record(), label_id='leaf_mold'))[0], cls)
    with pytest.raises(ValueError):
        cache.get(dict(record(), image_sha256='c'*64))
    with pytest.raises(ValueError):
        mod.FeatureCache(root, dict(identity(), encoder_identity={'weights_sha256': 'd'*64})).get(record())


def test_cache_corruption_and_unsafe_root_refused(tmp_path):
    mod = api()
    root = tmp_path / 'cache'
    cache = mod.FeatureCache(root, identity())
    cache.put(record(), torch.ones(384), torch.ones(400,384))
    path = next(root.glob('*.features'))
    raw = bytearray(path.read_bytes()); raw[-1] ^= 1; path.write_bytes(raw)
    with pytest.raises(ValueError, match='integrity'): cache.get(record())
    link = tmp_path / 'link'; link.symlink_to(root)
    with pytest.raises(ValueError): mod.FeatureCache(link, identity())


def test_duplicate_different_features_never_overwrites(tmp_path):
    cache = api().FeatureCache(tmp_path, identity())
    cache.put(record(), torch.ones(384), torch.ones(400,384))
    cache.put(record(), torch.ones(384), torch.ones(400,384))
    with pytest.raises(ValueError): cache.put(record(), torch.zeros(384), torch.ones(400,384))


@pytest.mark.parametrize('bad', ['nan', 'shape', 'gradient'])
def test_invalid_or_gradient_features_refused(tmp_path, bad):
    cache = api().FeatureCache(tmp_path, identity())
    cls, patches = torch.ones(384), torch.ones(400,384)
    if bad == 'nan': cls[0] = float('nan')
    if bad == 'shape': patches = patches[:399]
    if bad == 'gradient': patches.requires_grad_()
    with pytest.raises(ValueError): cache.put(record(), cls, patches)


def test_cache_identity_cannot_be_mutated_by_caller(tmp_path):
    cache = api().FeatureCache(tmp_path, identity())
    exposed = cache.identity
    exposed['encoder_identity']['weights_sha256'] = 'f'*64
    assert cache.identity == identity()


def test_populate_generated_source_image_and_resume_without_reextract(tmp_path):
    import hashlib
    from PIL import Image
    from experiments.leaf_refinement.runtime import PREPROCESS_IDENTITY
    mod = api()
    path = tmp_path/'image.png'; Image.new('RGB',(20,30),'green').save(path)
    row = dict(record(), image_path='image.png', image_sha256=hashlib.sha256(path.read_bytes()).hexdigest())
    class Extractor:
        calls = 0
        def describe(self):
            return {'model_identity':{'encoder': identity()['encoder_identity']},
                    'preprocess_identity': PREPROCESS_IDENTITY}
        def extract_tokens(self, image):
            self.calls += 1
            assert image.mode == 'RGB'
            return torch.ones(1,384), torch.ones(1,400,384)
    extractor = Extractor()
    cache = mod.FeatureCache(tmp_path/'cache', dict(identity(),preprocess_identity=PREPROCESS_IDENTITY))
    mod.populate_cache([row], extractor, cache, image_root=tmp_path, max_seconds=10)
    mod.populate_cache([row], extractor, cache, image_root=tmp_path, max_seconds=10)
    assert extractor.calls == 1
    with pytest.raises(ValueError):
        mod.populate_cache([dict(row,split='test')], extractor, cache,image_root=tmp_path,max_seconds=10)
    with pytest.raises(ValueError):
        mod.populate_cache([dict(row,image_id='new',image_sha256='c'*64)], extractor, cache,image_root=tmp_path,max_seconds=10)


def test_extraction_reserves_incoming_missing_entries_before_work(tmp_path, monkeypatch):
    import shutil
    from types import SimpleNamespace
    from experiments.leaf_refinement.runtime import PREPROCESS_IDENTITY
    mod = api()
    cache = mod.FeatureCache(tmp_path/'cache',dict(identity(),preprocess_identity=PREPROCESS_IDENTITY))
    class Extractor:
        def describe(self):
            return {'model_identity':{'encoder':identity()['encoder_identity']},
                    'preprocess_identity':PREPROCESS_IDENTITY}
        def extract_tokens(self,image): raise AssertionError('extraction must not begin')
    monkeypatch.setattr(shutil,'disk_usage',lambda _:SimpleNamespace(free=15*2**30+2**20))
    with pytest.raises(ValueError,match='headroom'):
        mod.populate_cache([dict(record(),image_path='not-read.png')],Extractor(),cache,
                            image_root=tmp_path,max_seconds=10)
    assert not cache.root.exists()
