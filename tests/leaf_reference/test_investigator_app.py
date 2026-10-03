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
    return importlib.import_module('experiments.leaf_reference.investigator_app')


def test_app_module_exists():
    assert importlib.util.find_spec('experiments.leaf_reference.investigator_app') is not None


def test_bundled_interface_has_real_controls_and_no_remote_dependencies():
    root = Path(__file__).parents[2] / 'experiments/leaf_reference/investigator_web'
    assert (root / 'index.html').is_file()
    html = (root / 'index.html').read_text()
    for control in ('upload', 'run', 'policy', 'step-list', 'manual-run', 'model-state'):
        assert f'id="{control}"' in html
    for filename in ('index.html', 'style.css', 'app.js'):
        text = (root / filename).read_text()
        assert 'https://' not in text and 'http://' not in text


@pytest.fixture
def running():
    server = app().make_server(port=0)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield server
    server.shutdown()
    server.server_close()
    thread.join(2)


def request(server, method, route, body=None, headers=None):
    connection = HTTPConnection('127.0.0.1', server.server_port, timeout=5)
    connection.request(method, route, body=body, headers=headers or {})
    response = connection.getresponse()
    result = response.status, dict(response.getheaders()), response.read()
    connection.close()
    return result


def test_unconfigured_ui_is_honest_and_has_no_directory_listing(running):
    status, _, raw = request(running, 'GET', '/api/info')
    info = json.loads(raw)
    assert status == 200 and info['ready'] is False
    assert info['checkpoint'] is None and info['mode'] == 'setup'
    for path in ('/../../etc/passwd', '/%2e%2e/PROJECT.md', '/api/info?file=/etc/passwd', '/models/'):
        assert request(running, 'GET', path)[0] == 404
    status, headers, body = request(running, 'GET', '/')
    assert status == 200 and b'Leaf Investigator' in body
    assert "frame-ancestors 'none'" in headers['Content-Security-Policy']


def test_cross_origin_host_and_missing_token_refused(running):
    assert request(running, 'GET', '/api/info', headers={'Host': 'attacker.example'})[0] == 403
    token = json.loads(request(running, 'GET', '/api/info')[2])['token']
    assert request(running, 'POST', '/api/investigate', '{}', {'Content-Type': 'application/json'})[0] == 403
    headers = {'Content-Type': 'application/json', 'X-Investigator-Token': token,
               'Origin': 'https://attacker.example'}
    assert request(running, 'POST', '/api/investigate', '{}', headers)[0] == 403


def test_no_checkpoint_does_not_generate_fake_predictions(running):
    info = json.loads(request(running, 'GET', '/api/info')[2])
    headers = {'Content-Type': 'application/json', 'X-Investigator-Token': info['token']}
    status, _, raw = request(running, 'POST', '/api/investigate', '{}', headers)
    assert status == 503 and 'checkpoint' in json.loads(raw)['error'].lower()


def test_payload_limits_and_decoder():
    raw = io.BytesIO()
    Image.new('RGB', (80, 80), 'green').save(raw, format='PNG')
    encoded = base64.b64encode(raw.getvalue()).decode()
    image = app().decode_image(encoded)
    assert image.size == (80, 80) and image.mode == 'RGB'
    for invalid in ('../somewhere', 'data:image/png;base64,' + encoded, base64.b64encode(b'not image').decode()):
        with pytest.raises(ValueError):
            app().decode_image(invalid)


def test_generated_sample_identified_as_not_a_disease_photo(running):
    info = json.loads(request(running, 'GET', '/api/info')[2])
    assert info['sample_kind'] == 'generated'
    status, headers, raw = request(running, 'GET', '/api/sample')
    assert status == 200 and headers['Content-Type'] == 'image/png'
    with Image.open(io.BytesIO(raw)) as image:
        assert min(image.size) >= 64
