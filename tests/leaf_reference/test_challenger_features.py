"""Generated-only feature-cache integrity and frozen encoder checks."""
import hashlib
import importlib
import importlib.util
import json
from pathlib import Path
import runpy

import pytest
import torch


def module():
    name = 'experiments.leaf_reference.challenger_features'
    assert importlib.util.find_spec(name), 'challenger feature module not implemented'
    return importlib.import_module(name)


def fixture(tmp_path):
    make = runpy.run_path(str(Path(__file__).with_name('test_investigator_train.py')))['fixture']
    return make(tmp_path)


def payload(tmp_path):
    source = fixture(tmp_path)
    document = json.loads(source.read_text())
    from experiments.leaf_reference.investigator_gpu_evaluate import items_digest
    return dict(schema_version=1, method_id='leaf_challenger_features_v1', synthetic=True,
                labels=document['labels'], image_size=64, feature_dim=8, encoder_sha256=None,
                source_manifest_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
                source_items_sha256=items_digest(document['items']), items=document['items'],
                overview=torch.randn(12, 8), regions=torch.randn(12, 9, 8))


def test_cache_roundtrip_and_receipt_binding(tmp_path):
    m = module(); value = payload(tmp_path); path = tmp_path/'cache.pt'
    m.save_feature_cache(value, path)
    loaded, binding = m.load_feature_cache(path, synthetic=True)
    assert torch.equal(loaded['overview'], value['overview'])
    assert binding['cache_sha256'] == hashlib.sha256(path.read_bytes()).hexdigest()
    assert binding['source_items_sha256'] == value['source_items_sha256']
    assert json.loads(path.with_suffix('.pt.json').read_text())['complete'] is True
    with pytest.raises(ValueError, match='exist|fresh'):
        m.save_feature_cache(value, path)
    path.write_bytes(path.read_bytes()+b'changed')
    with pytest.raises(ValueError, match='hash|checksum|SHA'):
        m.load_feature_cache(path, synthetic=True)


@pytest.mark.parametrize('fault', ['nan', 'shape', 'labels', 'duplicate', 'heldout', 'group', 'digest', 'real'])
def test_invalid_cache_is_rejected_before_publication(tmp_path, fault):
    m = module(); value = payload(tmp_path)
    if fault == 'nan': value['regions'][0, 0, 0] = float('nan')
    if fault == 'shape': value['regions'] = value['regions'][:, :8]
    if fault == 'labels': value['labels'].reverse()
    if fault == 'duplicate': value['items'][1] = value['items'][0]
    if fault == 'heldout': value['items'][0]['split'] = 'external'
    if fault == 'group': value['items'][-1]['group_id'] = value['items'][0]['group_id']
    if fault == 'digest': value['source_items_sha256'] = '0'*64
    if fault == 'real': value['synthetic'] = False
    with pytest.raises(ValueError): m.save_feature_cache(value, tmp_path/'invalid.pt')
    assert not (tmp_path/'invalid.pt').exists()


def test_actual_encoder_generated_images_is_frozen_and_source_only(tmp_path):
    m = module(); source = fixture(tmp_path); path = tmp_path/'features.pt'
    receipt = m.extract_features(source, None, path, synthetic=True, image_size=64,
                                 max_seconds=60)
    value, binding = m.load_feature_cache(path, synthetic=True)
    assert value['overview'].shape == (12, 576)
    assert value['regions'].shape == (12, 9, 576)
    assert not value['regions'].requires_grad and torch.isfinite(value['regions']).all()
    assert receipt['images'] == 12 and receipt['encoder_frozen'] is True
    assert binding['synthetic'] is True
    assert set(r['split'] for r in value['items']) == {'train', 'validation'}


def test_encoder_has_no_trainable_weights_and_extraction_does_not_mutate_bn():
    m = module()
    from PIL import Image
    old = torch.get_num_threads()
    torch.set_num_threads(2)
    try:
        encoder = m.build_feature_encoder(None, synthetic=True)
        before = {k: v.clone() for k, v in encoder.state_dict().items()}
        overview, regions = m.encode_image(encoder, Image.new('RGB', (90, 100)), image_size=64)
        assert overview.shape == (576,) and regions.shape == (9, 576)
        assert not any(p.requires_grad for p in encoder.parameters())
        assert not encoder.training
        assert all(torch.equal(v, encoder.state_dict()[k]) for k, v in before.items())
    finally:
        torch.set_num_threads(old)


def test_wrong_image_bytes_and_deadline_never_publish_success(tmp_path):
    m = module(); source = fixture(tmp_path); document = json.loads(source.read_text())
    with pytest.raises(ValueError):
        m.extract_features(source, None, tmp_path/'expired.pt', synthetic=True, max_seconds=0)
    (tmp_path/document['items'][0]['image_path']).write_bytes(b'wrong')
    with pytest.raises(ValueError):
        m.extract_features(source, None, tmp_path/'wrong.pt', synthetic=True, image_size=64)
    assert not (tmp_path/'wrong.pt.json').exists()
