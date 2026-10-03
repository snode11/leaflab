import importlib.util
import json
import hashlib
from pathlib import Path

import pytest
from PIL import Image


def app_module():
    assert importlib.util.find_spec('experiments.leaf_reference.app') is not None, 'annotation application is missing'
    from experiments.leaf_reference import app
    return app


@pytest.fixture
def pilot(tmp_path):
    image = tmp_path / 'leaf.png'
    Image.new('RGB', (100, 80), 'green').save(image)
    item = dict(image_id='sample-1', dataset_id='plantvillage', group_id='g1',
                image_path=image.name, image_sha256=hashlib.sha256(image.read_bytes()).hexdigest(),
                label_id='early_blight', split='train', eligibility='pending')
    path = tmp_path / 'pilot.json'
    path.write_text(json.dumps(dict(schema_version=1, synthetic=False, source_cohort='fixture',
                                   image_root=str(tmp_path), items=[item])))
    return path, tmp_path / 'annotations'


def row():
    return dict(image_id='sample-1', annotator_id='alice', human_confirmed=True,
                organ_target='leaf', reference_status='usable',
                concern_box=[0.1, 0.1, 0.4, 0.5], reference_box=[0.6, 0.1, 0.9, 0.5],
                elapsed_seconds=14.0)


def test_public_manifest_hides_ground_truth_and_saved_progress(pilot):
    app = app_module()
    store = app.AnnotationStore(*pilot, 'alice')
    listing = store.public_items()
    assert listing == [{'image_id': 'sample-1', 'saved': False}]
    assert 'early_blight' not in json.dumps(listing)
    assert 'plantvillage' not in json.dumps(listing)


def test_saving_and_resuming_is_per_annotator(pilot):
    app = app_module()
    store = app.AnnotationStore(*pilot, 'alice')
    store.save(row())
    assert store.public_items()[0]['saved']
    assert app.AnnotationStore(*pilot, 'alice').get_annotation('sample-1')['concern_box'] == row()['concern_box']
    assert not app.AnnotationStore(*pilot, 'bob').public_items()[0]['saved']
    assert not list(pilot[1].glob('*.tmp'))


@pytest.mark.parametrize('change', [
    {'annotator_id': 'bob'}, {'human_confirmed': False}, {'image_id': '../secret'},
    {'concern_box': [-1, 0, 1, 1]}, {'concern_box': [0, 0, 0.001, 0.001]},
    {'reference_box': [0.2, 0.2, 0.8, 0.8]}, {'elapsed_seconds': float('nan')},
])
def test_bad_annotations_do_not_create_files(pilot, change):
    app = app_module()
    store = app.AnnotationStore(*pilot, 'alice')
    with pytest.raises(ValueError):
        store.save({**row(), **change})
    assert not (pilot[1] / 'alice.json').exists()


def test_unavailable_reference_is_a_real_record(pilot):
    app = app_module()
    store = app.AnnotationStore(*pilot, 'alice')
    store.save({**row(), 'reference_status': 'none', 'reference_box': None, 'concern_box': None})
    assert store.get_annotation('sample-1')['reference_status'] == 'none'


def test_annotator_name_cannot_escape_destination(pilot):
    app = app_module()
    with pytest.raises(ValueError):
        app.AnnotationStore(*pilot, '../bob')


def test_no_silent_dataset_rebinding(pilot):
    app = app_module()
    store = app.AnnotationStore(*pilot, 'alice')
    store.save(row())
    manifest = json.loads(pilot[0].read_text())
    manifest['items'][0]['image_sha256'] = '0' * 64
    pilot[0].write_text(json.dumps(manifest))
    with pytest.raises(ValueError, match='manifest'):
        app.AnnotationStore(*pilot, 'alice')


def test_http_only_serves_pilot_images_and_protects_writes(pilot):
    app = app_module()
    import threading
    from urllib.request import urlopen, Request
    from urllib.error import HTTPError
    server = app.make_server(app.AnnotationStore(*pilot, 'alice'), port=0)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base = 'http://127.0.0.1:' + str(server.server_port)
    try:
        with urlopen(base + '/api/session') as response:
            session = json.load(response)
        assert session['model_status'] == 'not_loaded'
        with urlopen(base) as response:
            html = response.read().decode()
        assert 'Comparison area' in html and 'canvas' in html
        with urlopen(base + '/app.js') as response:
            assert 'pointerdown' in response.read().decode()
        with pytest.raises(HTTPError) as error:
            urlopen(Request(base + '/api/annotation', json.dumps(row()).encode(),
                            {'Content-Type': 'application/json'}))
        assert error.value.code == 403
        with pytest.raises(HTTPError) as error:
            urlopen(Request(base + '/api/annotation', json.dumps(row()).encode(),
                            {'Content-Type': 'application/json', 'X-Session-Token': session['token'],
                             'Origin': 'https://example.com'}))
        assert error.value.code == 403
        with urlopen(Request(base + '/api/annotation', json.dumps(row()).encode(),
                             {'Content-Type': 'application/json', 'X-Session-Token': session['token']})) as response:
            assert json.load(response)['saved']
        with pytest.raises(HTTPError) as error:
            urlopen(base + '/image/unknown')
        assert error.value.code == 404
        with pytest.raises(HTTPError) as error:
            urlopen(Request(base + '/api/session', headers={'Host': 'evil.example'}))
        assert error.value.code == 403
    finally:
        server.shutdown()
        server.server_close()
        thread.join()
