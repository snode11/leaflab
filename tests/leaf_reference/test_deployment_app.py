"""Local-only generated classifier/UI checks; no study images or downloads."""
import base64
import importlib
import io
import json
import threading
from http.client import HTTPConnection
from pathlib import Path

import pytest
from PIL import Image


def app():
    return importlib.import_module('experiments.leaf_reference.deployment_app')


def metadata():
    return dict(method_id='leaf_cross_source_fit_v1', synthetic=True, arm='finetune',
        fold=None, labels=['early_blight', 'late_blight', 'leaf_mold'],
        checkpoint_sha256='a'*64, config=dict(seed=20260926, image_size=64))


def encoded():
    out = io.BytesIO(); Image.new('RGB', (96, 80), '#508020').save(out, format='PNG')
    return base64.b64encode(out.getvalue()).decode()


def request(server, method, route, payload=None, headers=None):
    connection = HTTPConnection('127.0.0.1', server.server_port, timeout=5)
    body = json.dumps(payload) if isinstance(payload, dict) else payload
    connection.request(method, route, body=body, headers=headers or {})
    response = connection.getresponse()
    result = response.status, dict(response.getheaders()), response.read()
    connection.close(); return result


@pytest.fixture
def running():
    import torch
    class Model(torch.nn.Module):
        def __init__(self):
            super().__init__(); self.calls = []; self.fail = False
            self.entered = threading.Event(); self.release = threading.Event(); self.block = False

        def forward(self, views):
            self.calls.append(views.clone())
            assert views.shape == (1, 10, 3, 64, 64)
            assert torch.get_num_threads() == 2 and not torch.is_grad_enabled()
            if self.block:
                self.entered.set(); assert self.release.wait(4)
            if self.fail: raise RuntimeError('/private/model/path must not reach browser')
            p = torch.tensor([[1., 2., 3.]]); d = torch.tensor([[3., 2., 1.]])
            return dict(preview_logits=p, detail_logits=d,
                        fusion_probs=(p.softmax(-1)+d.softmax(-1))*.5)
    model = Model(); server = app().make_server(model, metadata(), port=0)
    thread = threading.Thread(target=server.serve_forever, daemon=True); thread.start()
    yield server, model
    model.release.set(); server.shutdown(); server.server_close(); thread.join(2)


def headers(server):
    info = json.loads(request(server, 'GET', '/api/info')[2])
    return {'Content-Type': 'application/json', 'X-Deployment-Token': info['token']}


def test_page_distinct_honest_local_and_has_reset_controls():
    root = Path(__file__).parents[2]/'experiments/leaf_reference/deployment_web'
    html = (root/'index.html').read_text(); js = (root/'app.js').read_text()
    for identity in ('upload', 'run', 'reset', 'sample', 'model-state', 'scores', 'views'):
        assert f'id="{identity}"' in html
    for statement in ('uncalibrated', 'nine', 'saliency', 'healthy', 'treatment'):
        assert statement in html.lower()
    assert 'Investigator' in html and 'not' in html
    assert 'https://' not in html+js and 'http://' not in html+js
    assert 'textContent' in js and 'innerHTML' not in js


def test_metadata_static_no_listing_and_synthetic_label(running):
    server, _ = running
    status, _, raw = request(server, 'GET', '/api/info'); info = json.loads(raw)
    assert status == 200 and info['mode'] == 'engineering_only'
    assert info['checkpoint']['arm'] == 'finetune' and info['checkpoint']['seed'] == 20260926
    assert info['checkpoint']['sha256'] == 'a'*64
    assert info['sample_kind'] == 'generated' and len(info['boxes']) == 9
    status, security, html = request(server, 'GET', '/')
    assert status == 200 and b'Fixed-view' in html
    assert "frame-ancestors 'none'" in security['Content-Security-Policy']
    for route in ('/../../etc/passwd', '/models/', '/api/info?path=x', '/api/investigate'):
        assert request(server, 'GET', route)[0] == 404
    assert request(server, 'GET', '/style.css')[0] == 200


def test_origin_host_token_refusal_then_valid_recovery(running):
    server, model = running; good = headers(server)
    assert request(server, 'GET', '/api/info', headers={'Host': 'attacker.example'})[0] == 403
    assert request(server, 'POST', '/api/predict', {}, {'Content-Type': 'application/json'})[0] == 403
    assert request(server, 'POST', '/api/predict', {}, dict(good, Origin='https://attacker.example'))[0] == 403
    assert model.calls == []
    assert request(server, 'POST', '/api/predict', {'image_base64': encoded()}, good)[0] == 200


@pytest.mark.parametrize('payload', [
    {'image_base64': 'not-base64'}, {'image_base64': base64.b64encode(b'not an image').decode()},
    {'image_base64': encoded(), 'label_id': 'early_blight'},
    '{"image_base64":"x","image_base64":"y"}', '[]'])
def test_invalid_upload_and_label_input_refused_then_recovery(running, payload):
    server, model = running; good = headers(server)
    assert request(server, 'POST', '/api/predict', payload, good)[0] == 400
    assert not model.calls
    assert request(server, 'POST', '/api/predict', {'image_base64': encoded()}, good)[0] == 200


def test_request_size_content_type_bounds(running):
    server, model = running; good = headers(server)
    assert request(server, 'POST', '/api/predict', '{}', dict(good, **{'Content-Length': str(13*1024**2)}))[0] == 413
    assert request(server, 'POST', '/api/predict', '{}', dict(good, **{'Content-Type': 'text/plain'}))[0] == 415
    assert not model.calls


def test_actual_forward_fusion_and_ten_input_views(running):
    import torch
    from experiments.leaf_reference.cross_source_data import image_views
    server, model = running; good = headers(server)
    status, _, raw = request(server, 'POST', '/api/predict', {'image_base64': encoded()}, good)
    result = json.loads(raw)
    assert status == 200 and len(model.calls) == 1
    expected = image_views(io.BytesIO(base64.b64decode(encoded())), image_size=64)
    assert torch.equal(model.calls[0][0], expected)
    values = (torch.tensor([1.,2.,3.]).softmax(-1)+torch.tensor([3.,2.,1.]).softmax(-1))*.5
    assert result['scores'] == values.tolist()
    assert result['predicted_label'] == 'early_blight'
    assert result['preview_logits'] == [1.,2.,3.] and result['detail_logits'] == [3.,2.,1.]
    assert len(result['views']) == 10 and result['view_count'] == 10
    assert result['views'][0]['kind'] == 'overview'
    assert [v['region_id'] for v in result['views'][1:]] == list(range(9))
    assert 'trace' not in result and result['calibrated'] is False
    assert result['device'] == 'cpu' and result['threads'] == 2


def test_busy_and_runtime_failure_recover(running):
    server, model = running; good = headers(server); answers = []
    model.block = True
    thread = threading.Thread(target=lambda: answers.append(request(server, 'POST', '/api/predict',
        {'image_base64': encoded()}, good)[0])); thread.start()
    assert model.entered.wait(3)
    assert request(server, 'POST', '/api/predict', {'image_base64': encoded()}, good)[0] == 409
    model.release.set(); thread.join(5); assert answers == [200]
    model.block = False; model.fail = True
    status, _, raw = request(server, 'POST', '/api/predict', {'image_base64': encoded()}, good)
    assert status == 500 and b'/private/' not in raw
    model.fail = False
    assert request(server, 'POST', '/api/predict', {'image_base64': encoded()}, good)[0] == 200


def test_unconfigured_has_no_fake_prediction():
    server = app().make_server(port=0)
    thread = threading.Thread(target=server.serve_forever, daemon=True); thread.start()
    try:
        info = json.loads(request(server, 'GET', '/api/info')[2]); assert not info['ready']
        assert request(server, 'POST', '/api/predict', {'image_base64': encoded()}, headers(server))[0] == 503
    finally: server.shutdown(); server.server_close(); thread.join(2)


def test_generated_network_matches_original_tensor_fusion():
    import torch
    from experiments.leaf_reference.cross_source_model import build_cross_source_model
    from experiments.leaf_reference.cross_source_data import image_views
    model = build_cross_source_model(None, arm='finetune', synthetic=True, seed=20260926).eval()
    image = app().decode_image(encoded()); result = app().predict_image(model, metadata(), image)
    with torch.inference_mode():
        expected = model(image_views(io.BytesIO(base64.b64decode(encoded())), image_size=64)[None])
    assert torch.allclose(torch.tensor(result['scores']), expected['fusion_probs'][0], atol=1e-6)


def test_cli_cpu_strict_loader_and_arguments(monkeypatch, tmp_path):
    from experiments.leaf_reference import cross_source_train
    called = {}
    def loader(path, *, device): called.update(path=path, device=device); return object(), metadata()
    monkeypatch.setattr(cross_source_train, 'load_cross_source', loader)
    class Server:
        server_port = 8768
        def serve_forever(self): called['served'] = True
        def server_close(self): called['closed'] = True
    monkeypatch.setattr(app(), 'make_server', lambda *a, **k: Server())
    checkpoint = tmp_path/'selected.pt'; checkpoint.write_bytes(b'generated')
    app().main(['--checkpoint', str(checkpoint)])
    assert called == dict(path=checkpoint, device='cpu', served=True, closed=True)


def test_source_sample_uses_only_hashed_training_image_and_relocation(tmp_path):
    import hashlib
    raw = base64.b64decode(encoded()); path = tmp_path/'chosen.png'; path.write_bytes(raw)
    items = []
    for split in ('train', 'validation'):
        for i, label in enumerate(metadata()['labels']):
            items.append(dict(image_id=f'{split}-{i}', dataset_id='plantseg',
                group_id=f'group-{split}-{i}', image_path='chosen.png' if (split,i)==('train',0) else f'never-read-{split}-{i}.png',
                image_sha256=hashlib.sha256(raw if (split,i)==('train',0) else f'{split}-{i}'.encode()).hexdigest(),
                label_id=label, split=split, eligibility='leaf'))
    document = dict(schema_version=1, synthetic=True, labels=metadata()['labels'],
        workflow='automatic_leaf_whole_image_v1', input_kind='whole_image',
        source_cohort_sha256='b'*64, image_root='/missing/historical/root', items=items)
    manifest = tmp_path/'source.json'; manifest.write_text(json.dumps(document))
    meta = dict(metadata(), source_manifest_sha256=hashlib.sha256(manifest.read_bytes()).hexdigest())
    image = app().source_sample(manifest, meta, image_root=tmp_path)
    assert image.size == (96,80)
    path.write_bytes(b'changed')
    with pytest.raises(ValueError, match='bytes changed'): app().source_sample(manifest, meta, image_root=tmp_path)
    meta['source_manifest_sha256'] = '0'*64
    with pytest.raises(ValueError, match='manifest differs'): app().source_sample(manifest, meta, image_root=tmp_path)


def test_wrong_fusion_is_never_returned(running):
    import torch
    server, model = running
    original = model.forward
    def wrong(views):
        result = original(views); result['fusion_probs'] = torch.tensor([[1.,0.,0.]])
        return result
    model.forward = wrong
    status, _, raw = request(server, 'POST', '/api/predict', {'image_base64': encoded()}, headers(server))
    assert status == 400 and 'scores' not in json.loads(raw)


def test_decoder_image_size_bound_before_forward(running):
    server, model = running; output = io.BytesIO()
    Image.new('RGB', (16,16)).save(output, format='PNG')
    payload = dict(image_base64=base64.b64encode(output.getvalue()).decode())
    assert request(server, 'POST', '/api/predict', payload, headers(server))[0] == 400
    assert not model.calls


def test_rejects_nonfinal_or_wrong_label_metadata():
    for key, value in [('fold', 0), ('labels', ['leaf_mold','late_blight','early_blight'])]:
        meta = metadata(); meta[key] = value
        with pytest.raises(ValueError): app().make_server(object(), meta, port=0)
