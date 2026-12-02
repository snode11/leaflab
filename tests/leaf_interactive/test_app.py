import http.client
import json
import threading

import pytest
from PIL import Image

from experiments.leaf_interactive.adapter import ModelAdapter
from experiments.leaf_interactive.app import make_server
from experiments.leaf_interactive.session import Session

from tests.leaf_interactive._support import FakePredictor, encoded


@pytest.fixture
def server():
    server = make_server(Session(ModelAdapter(FakePredictor())), port=0, generated_test=True)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield server
    server.shutdown()
    server.server_close()
    thread.join()


def request(server, path, payload=None, **headers):
    conn = http.client.HTTPConnection('127.0.0.1', server.server_port, timeout=3)
    body = json.dumps(payload).encode() if payload is not None else None
    defaults = {'Content-Type': 'application/json', 'X-Session-Token': server.session_token}
    defaults.update(headers)
    conn.request('POST' if payload is not None else 'GET', path, body, defaults)
    response = conn.getresponse()
    data = response.read()
    status = response.status
    conn.close()
    return status, data


def test_ui_and_invalid_then_valid_export(server):
    status, body = request(server, '/')
    assert status == 200 and b'Leaf inspection' in body and b'GENERATED TEST' in body
    assert request(server, '/api/upload', {'image': 'bad'})[0] == 400
    status, body = request(server, '/api/upload', {'image': encoded(Image.new('RGB', (64, 64)))})
    assert status == 200
    uid = json.loads(body)['upload_id']
    status, body = request(server, '/api/baseline', {'upload_id': uid})
    assert status == 200 and json.loads(body)['result']['scores'] == [.7, .2, .1]
    status, body = request(server, '/api/export', {})
    assert status == 200 and b'data:image' not in body
    exported = json.loads(body)
    assert exported['generated_test'] is True
    assert exported['evidence_status'] == 'generated fixture; no scientific predictions'
    assert request(server, '/api/reset', {})[0] == 200
    assert request(server, '/api/baseline', {'upload_id': uid})[0] == 400


@pytest.mark.parametrize('headers', [{'X-Session-Token': 'wrong'}, {'Host': 'evil.test'},
    {'Origin': 'https://evil.test'}, {'Content-Type': 'text/plain'}])
def test_request_security(server, headers):
    assert request(server, '/api/reset', {}, **headers)[0] in (400, 403)


def test_closed_routes_payloads_and_no_paths(server):
    assert request(server, '/../adapter.py')[0] == 404
    assert request(server, '/api/upload', {'image': 'bad', 'group_id': 'claim'})[0] == 400
    assert request(server, '/api/unknown', {})[0] == 404
    assert request(server, '/api/export')[0] == 404


def test_no_external_binding():
    with pytest.raises(ValueError):
        make_server(Session(ModelAdapter(FakePredictor())), host='0.0.0.0', port=0)


def test_import_does_not_load_optional_model_or_start_server():
    import os
    import subprocess
    import sys
    code = '''import sys
import experiments.leaf_interactive.app
assert not any(x in sys.modules for x in ('torch', 'torchvision', 'transformers', 'numpy'))
'''
    result = subprocess.run([sys.executable, '-c', code], capture_output=True, text=True,
                            env=dict(os.environ, PYTHONDONTWRITEBYTECODE='1'))
    assert result.returncode == 0, result.stderr


def test_http_bounds_and_duplicate_token(server):
    conn = http.client.HTTPConnection('127.0.0.1', server.server_port, timeout=3)
    conn.putrequest('POST', '/api/reset')
    conn.putheader('X-Session-Token', server.session_token)
    conn.putheader('X-Session-Token', server.session_token)
    conn.putheader('Content-Length', '2')
    conn.putheader('Content-Type', 'application/json')
    conn.endheaders(b'{}')
    assert conn.getresponse().status == 403
    conn.close()
    assert request(server, '/api/reset', {}, **{'Content-Length': str(13*1024*1024)})[0] == 400


def test_runtime_identity_is_not_a_silent_production_fake_toggle():
    with pytest.raises(ValueError, match='trained'):
        make_server(Session(ModelAdapter(FakePredictor(engineering_only=True))), generated_test=True)


def test_production_export_marker_is_explicit_false():
    server = make_server(Session(ModelAdapter(FakePredictor())), port=0)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        status, body = request(server, '/api/export', {})
        assert status == 200
        record = json.loads(body)
        assert record['generated_test'] is False
        assert record['evidence_status'] == 'research prediction; not a clinical diagnosis'
    finally:
        server.shutdown()
        server.server_close()
        thread.join()


def test_preview_endpoint_includes_all_incumbent_views():
    from tests.leaf_interactive._support import metadata, model, Retrieval
    from experiments.leaf_interactive.incumbent import IncumbentAdapter
    subject = Session(IncumbentAdapter(model(), metadata(), Retrieval()))
    uid = subject.upload(encoded(Image.new('RGB', (100, 80), 'green')))['upload_id']
    baseline = subject.predict_baseline(uid)
    server = make_server(subject, port=0)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        status, body = request(server, '/api/preview', {'event_id': baseline['event_id']})
        assert status == 200
        result = json.loads(body)
        assert len(result['previews']) == 10 and result['preview'] is None
        assert all(view['width'] == 224 for view in result['previews'])
        status, body = request(server, '/')
        assert b'280 by 280' not in body
        assert b'input-views' in body
    finally:
        server.shutdown()
        server.server_close()
        thread.join()


def generated_qa_server():
    """Tests-only browser fixture. No trained model, datasets or metrics."""
    import hashlib
    import io
    import tempfile
    from pathlib import Path
    from PIL import ImageDraw
    from experiments.leaf_interactive.references import ReferenceBank
    rows, vectors, pixels = [], {}, {}
    for index in range(6):
        image = Image.new('RGB', (320, 240), (235, 240, 220))
        draw = ImageDraw.Draw(image)
        draw.ellipse((65, 20, 250, 220), fill=(35 + index * 12, 110, 60))
        draw.line((160, 215, 160, 25), fill='white', width=3)
        draw.text((10, 10), 'GENERATED TEST ONLY ' + str(index), fill='black')
        output = io.BytesIO()
        image.save(output, format='PNG')
        identifier = f'generated-{index}'
        pixels[identifier] = output.getvalue()
        rows.append(dict(image_id=identifier, group_id=identifier,
                         label=['early_blight', 'late_blight', 'leaf_mold'][index // 2],
                         source='plantvillage', split='train',
                         content_sha256=hashlib.sha256(output.getvalue()).hexdigest()))
        vectors[identifier] = [1.] + [0.] * 767
    bank = ReferenceBank(rows, vectors, identity={'schema_version': 1, 'generated_test_only': True})
    server = make_server(Session(ModelAdapter(FakePredictor()), bank), port=8770,
                         generated_test=True, reference_loader=pixels.__getitem__)
    directory = Path(tempfile.mkdtemp(prefix='leaf-interactive-generated-qa-'))
    image = Image.new('RGB', (640, 480), (240, 240, 230))
    draw = ImageDraw.Draw(image)
    draw.ellipse((150, 40, 500, 430), fill=(40, 120, 65))
    draw.line((325, 420, 325, 50), fill='white', width=5)
    draw.text((20, 20), 'GENERATED QA - NOT A DISEASE PHOTO', fill='black')
    image.save(directory / 'generated-upload.png')
    print('GENERATED TEST ONLY: http://127.0.0.1:8770', flush=True)
    print('Upload fixture: ' + str(directory / 'generated-upload.png'), flush=True)
    return server


if __name__ == '__main__':
    generated_qa_server().serve_forever()
