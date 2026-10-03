import base64
import hashlib
import io

import pytest
from PIL import Image


def metadata():
    return dict(method_id='leaf_cross_source_fit_v1', synthetic=False, arm='cross_source', fold=None,
                labels=['early_blight', 'late_blight', 'leaf_mold'],
                config={'seed': 20260926, 'image_size': 224},
                checkpoint_sha256='cf9f5767562bd2bebb16b0c7315a21b63b4d18c95cd72d7b6f3c88273f7043ad',
                source_manifest_sha256='100c98efa6f0a5bdc928064e3f484945c971e8c4f0af4d94c689cb429be3a14f')


def model():
    import torch
    class Generated(torch.nn.Module):
        def __init__(self):
            super().__init__()
            self.weight = torch.nn.Parameter(torch.zeros(1))
        def forward(self, views):
            preview = views[:, 0].mean((2, 3))
            detail = views[:, 1:].mean((1, 3, 4))
            return {'preview_logits': preview, 'detail_logits': detail,
                    'fusion_probs': (preview.softmax(-1) + detail.softmax(-1)) * .5}
    return Generated()


class Retrieval:
    identity = {'encoder': 'separate-generated-dino', 'recipe': 'normalized-cls-and-mean-patch-v1'}
    def reference_features(self, image):
        return [1.] + [0.] * 767


def test_archive_receipt_pin_is_not_the_checkpoint_receipt_pin(tmp_path, monkeypatch):
    """The accepted archive receipt names a distinct final checkpoint receipt."""
    import experiments.leaf_interactive.incumbent as mod
    import experiments.leaf_interactive.references as references
    from experiments.leaf_refinement import assets
    final_receipt = 'c81c32c284dbcba3999aa82e55f816cf9adf8103ca0489ab7d7a49f98da91f7b'
    selection = dict(selected_arm='cross_source', primary_seed=20260926,
        checkpoint_sha256=mod.CHECKPOINT_SHA256, source_manifest_sha256=mod.SOURCE_SHA256,
        receipt_sha256='1d1c0729d6d025cdcb827349197495c348f1fd67058809862c7a5d4755f7803c')
    source = dict(schema_version=1, synthetic=False, labels=metadata()['labels'],
                  items=[dict(image_id=str(i),split='train') for i in range(580)])
    monkeypatch.setattr(references, '_document', lambda p, sha: selection if str(p).endswith('selection') else source)
    monkeypatch.setattr(mod, '_file', lambda p: {'path':str(p), 'sha256':
        final_receipt if str(p).endswith('receipt.json') else mod.CHECKPOINT_SHA256})
    monkeypatch.setattr(assets, '_admit', lambda p: (tmp_path, b'', {'encoder':'fixture'}))
    rows, identity = mod._inputs(tmp_path/'selection',tmp_path/'selected.pt',tmp_path/'source',tmp_path/'admission')
    assert len(rows)==580 and identity=={'encoder':'fixture'}


def test_incumbent_exact_original_parity_ten_views_and_focus():
    from experiments.leaf_interactive.incumbent import IncumbentAdapter
    from experiments.leaf_reference.deployment_app import predict_image
    from experiments.leaf_interactive.adapter import crop_image
    original = Image.new('RGB', (101, 81), (30, 170, 70))
    runtime = model()
    adapter = IncumbentAdapter(runtime, metadata(), Retrieval())
    expected = predict_image(runtime, metadata(), original)
    actual = adapter.predict(original)
    assert actual['scores'] == expected['scores']
    assert actual['predicted_label'] == expected['predicted_label']
    views = adapter.input_views(original)
    assert len(views) == 10
    assert [v['image_data_url'] for v in views] == [v['image_data_url'] for v in expected['views']]
    for view in views:
        image = Image.open(io.BytesIO(base64.b64decode(view['image_data_url'].split(',')[1])))
        assert image.size == (224, 224)
        assert view['pixel_sha256'] == hashlib.sha256(image.tobytes()).hexdigest()
        assert len(view['tensor_sha256']) == 64
    box = [.1, .1, .9, .9]
    focused = adapter.predict(original, mode='focus', focus_box=box)
    assert focused['scores'] == predict_image(runtime, metadata(), crop_image(original, box))['scores']
    assert 'separate' in adapter.describe()['reference_relationship']
    assert adapter.reference_features(original) == [1.] + [0.] * 767


@pytest.mark.parametrize('field,value', [('arm', 'frozen'), ('synthetic', True),
    ('checkpoint_sha256', 'f'*64), ('config', {'seed': 20260927, 'image_size': 224}), ('fold', 0)])
def test_incumbent_refuses_wrong_checkpoint_metadata(field, value):
    from experiments.leaf_interactive.incumbent import IncumbentAdapter
    with pytest.raises(ValueError):
        IncumbentAdapter(None, dict(metadata(), **{field: value}), Retrieval())


def test_session_incumbent_no_misleading_280_input_and_private_export():
    import json
    from experiments.leaf_interactive.incumbent import IncumbentAdapter
    from experiments.leaf_interactive.session import Session
    from test_adapter import encoded
    subject = Session(IncumbentAdapter(model(), metadata(), Retrieval()))
    upload = subject.upload(encoded(Image.new('RGB', (100, 80), 'green')))
    assert len(upload['model_previews']) == 10
    assert upload['model_preview'] is None
    baseline = subject.predict_baseline(upload['upload_id'])
    assert len(baseline['model_inputs']) == 10
    assert baseline['model_input_pixel_sha256'] is None
    assert all(v['width'] == 224 for v in baseline['model_inputs'])
    assert len(subject.previews(baseline['event_id'])) == 10
    assert 'data:image' not in json.dumps(subject.export_record())
    assert '280' not in subject.export_record()['input_transform']


def test_preparation_reuses_cache_and_manifest_pins(tmp_path, monkeypatch):
    import json
    import torch
    import experiments.leaf_interactive.incumbent as mod
    from experiments.leaf_refinement import assets, cache
    def write(name, value):
        path = tmp_path / name
        path.write_bytes(value if type(value) is bytes else json.dumps(value).encode())
        return path
    source_rows = [dict(image_id=f'id-{i}', group_id=f'g-{i}', split='train', eligibility='leaf',
                   dataset_id='plantvillage', label_id=['early_blight','late_blight','leaf_mold'][i%3],
                   image_sha256=f'{i:064x}', image_path=f'{i}.png') for i in range(580)]
    source = write('source.json', dict(schema_version=1, synthetic=False,
                   labels=metadata()['labels'], items=source_rows))
    checkpoint = write('selected.pt', b'generated-checkpoint-not-loadable')
    receipt = write('receipt.json', {'fixture': True})
    source_sha = hashlib.sha256(source.read_bytes()).hexdigest()
    checkpoint_sha = hashlib.sha256(checkpoint.read_bytes()).hexdigest()
    receipt_sha = hashlib.sha256(receipt.read_bytes()).hexdigest()
    selection = write('selection.json', dict(selected_arm='cross_source',primary_seed=20260926,
                checkpoint_sha256=checkpoint_sha,receipt_sha256=mod.ARCHIVE_RECEIPT_SHA256,source_manifest_sha256=source_sha))
    for name,value in [('CHECKPOINT_SHA256',checkpoint_sha),('CHECKPOINT_RECEIPT_SHA256',receipt_sha),
        ('SOURCE_SHA256',source_sha),('SELECTION_SHA256',hashlib.sha256(selection.read_bytes()).hexdigest())]:
        monkeypatch.setattr(mod,name,value)
    admission = write('admission.json', {'fixture': 'no model access'})
    monkeypatch.setattr(assets,'_admit',lambda p:(tmp_path,b'',{'schema_version':1,'encoder':'generated'}))
    calls=[]
    def get(self,row):
        calls.append(row['image_id'])
        return torch.ones(384),torch.ones(400,384)
    monkeypatch.setattr(cache.FeatureCache,'get',get)
    monkeypatch.setattr(assets,'load_encoder',lambda *a:pytest.fail('preparation must not load encoder'))
    result=mod.prepare_incumbent(selection,checkpoint,source,tmp_path,admission,tmp_path/'cache',tmp_path/'prepared')
    assert len(calls)==580
    output=tmp_path/'prepared'
    assert {p.name for p in output.iterdir()}=={'references.json','manifest.json'}
    manifest=mod.validate_incumbent_manifest(result['manifest_path'],expected_sha256=result['manifest_sha256'])
    assert manifest['classifier']['checkpoint']['path']==str(checkpoint)
    assert manifest['reference']['classifier_shared'] is False
    assert manifest['reference']['cache_root']==str(tmp_path/'cache')
    with pytest.raises(ValueError):
        mod.prepare_incumbent(selection,checkpoint,source,tmp_path,admission,tmp_path/'cache',output)
    with pytest.raises(ValueError):
        mod.validate_incumbent_manifest(result['manifest_path'],expected_sha256='f'*64)
    for path in (selection,receipt,source,admission,output/'references.json'):
        saved=path.read_bytes()
        path.write_bytes(b'tampered')
        with pytest.raises(ValueError):
            mod.validate_incumbent_manifest(result['manifest_path'],expected_sha256=result['manifest_sha256'])
        path.write_bytes(saved)
    from experiments.leaf_interactive.incumbent_launch import load_runtime
    from experiments.leaf_reference import cross_source_train
    from test_adapter import encoded
    loaded=[]
    def load_classifier(path,*,device):
        loaded.append(('classifier',device))
        return model(),dict(metadata(),checkpoint_sha256=checkpoint_sha,source_manifest_sha256=source_sha)
    monkeypatch.setattr(cross_source_train,'load_cross_source',load_classifier)
    class Encoder:
        def eval(self):
            return self
        def forward_features(self,pixels):
            loaded.append('reference_only')
            return dict(x_norm_clstoken=torch.ones(1,384),x_norm_patchtokens=torch.ones(1,400,384))
    monkeypatch.setattr(assets,'load_encoder',lambda p:(Encoder(),{'schema_version':1,'encoder':'generated'}))
    session,resolver=load_runtime(result['manifest_path'],expected_sha256=result['manifest_sha256'])
    uid=session.upload(encoded(Image.new('RGB',(100,80),'green')))['upload_id']
    baseline=session.predict_baseline(uid)
    assert len(baseline['model_inputs'])==10
    assert len(session.export_record()['references'])==4
    assert loaded==[('classifier','cpu'),'reference_only']
    with pytest.raises(ValueError):
        resolver('not-a-training-member')
    checkpoint.write_bytes(b'tampered')
    with pytest.raises(ValueError):
        mod.validate_incumbent_manifest(result['manifest_path'],expected_sha256=result['manifest_sha256'])
