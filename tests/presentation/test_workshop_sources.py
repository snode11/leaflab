"""Generated-only image intake, immutable sources and authenticated routes."""
import base64
import copy
import hashlib
import io
import json
from pathlib import Path

import pytest
from PIL import Image

from test_counterexample_workshop import Engine, module, command


def image_bytes(size=(64, 48), *, color=(31, 90, 180), format='PNG', **kwargs):
    out = io.BytesIO()
    Image.new('RGB', size, color).save(out, format=format, **kwargs)
    return out.getvalue()


class Packet:
    """The real packet interface, backed exclusively by generated in-memory data."""
    def __init__(self):
        self.raw = image_bytes()
        self.names = [f'Flower {i}' for i in range(102)]
        self.references = [dict(id=f'flower-reference-{2*i+j}', class_id=i,
            display_name=self.names[i], split='train', credit='Generated photographer',
            image_url=f'/api/demo/field-guide/images/flower-reference-{2*i+j}')
            for i in range(102) for j in range(2)]
        self.mapping = {'api': {'/api/demo/field-guide/catalog': {'file': 'catalog.json'}}}
        self.members = {}
        for ref in self.references:
            name = 'photos/' + ref['id'] + '.png'
            self.mapping['api'][ref['image_url']] = dict(file=name, content_type='image/png', status=200)
            self.members[name] = dict(sha256=hashlib.sha256(self.raw).hexdigest(), bytes=len(self.raw))
        self.catalog = dict(tasks=[dict(task_id='flowers', class_names=self.names,
                                       references=list(reversed(self.references)))])

    def json(self, name):
        assert name == 'catalog.json'
        return copy.deepcopy(self.catalog)

    def read(self, name):
        assert name in self.members
        pin = self.members[name]
        if len(self.raw) != pin['bytes'] or hashlib.sha256(self.raw).hexdigest() != pin['sha256']:
            raise ValueError('Generated packet integrity failure')
        return self.raw


@pytest.fixture
def sources(tmp_path, monkeypatch):
    m = module(); packet = Packet(); engine = Engine()
    reviewed = [dict(id=f'flowers-{i}', title=f'Reviewed {i}',
        image=dict(url=f'assets/{i}.png', sha256=hashlib.sha256(packet.raw).hexdigest(),
                   mime='image/png', bytes=len(packet.raw), width=64, height=48),
        reference=dict(class_id=i, display_name=packet.names[i])) for i in (74, 4)]
    def resolve(p, path, method='GET'):
        if path.endswith('demo-data.json'):
            return 200, 'application/json', json.dumps({'flowers': {'cases': reviewed}}).encode()
        return 200, 'image/png', packet.raw
    monkeypatch.setattr(m.retained, 'resolve_playground', resolve)
    w = m.Workshop(packet, tmp_path, tmp_path / 'workshop', engine=engine, reserve=False)
    return w, packet, engine, m


def upload(raw=None, title='My own flower'):
    return dict(data_base64=base64.b64encode(raw or image_bytes()).decode(), display_name=title)


def test_library_is_the_complete_deterministic_training_catalogue_without_inference(sources):
    w, packet, engine, _ = sources
    library = w.library()
    assert library['schema'] == 'leaflab.workshop-library.v1'
    assert library['class_names'] == packet.names
    assert len(library['items']) == 204
    assert [(r['class_id'], r['id']) for r in library['items']] == sorted(
        (r['class_id'], r['id']) for r in packet.references)
    assert all(r['split'] == 'train' for r in library['items'])
    library['items'].clear()
    assert len(w.library()['items']) == 204 and engine.calls == 0


@pytest.mark.parametrize('mutation', ['short', 'duplicate', 'test', 'class', 'url'])
def test_library_refuses_noncanonical_metadata(sources, mutation):
    w, p, _, _ = sources
    rows = p.catalog['tasks'][0]['references']
    if mutation == 'short': rows.pop()
    if mutation == 'duplicate': rows[0] = copy.deepcopy(rows[1])
    if mutation == 'test': rows[0]['split'] = 'test'
    if mutation == 'class': rows[0]['class_id'] = True
    if mutation == 'url': rows[0]['image_url'] = 'https://external.invalid/image.jpg'
    with pytest.raises((ValueError, sources[3].RequestError)):
        w.library()


def test_library_registration_pins_pixels_metadata_and_never_copies_packet_image(sources):
    w, p, engine, _ = sources
    source = w.register_source({'library_id': 'flower-reference-5'})
    assert source['id'] == 'reference-5'
    assert source['image'] == dict(url='/workshop/source-images/reference-5',
        sha256=hashlib.sha256(p.raw).hexdigest(), mime='image/png', bytes=len(p.raw), width=64, height=48)
    assert source['reference']['class_id'] == 2
    assert source['origin']['kind'] == 'training_reference' and source['origin']['split'] == 'train'
    assert w.source_image('reference-5') == ('image/png', p.raw)
    before = {x.name: x.read_bytes() for x in (w.workspace / 'sources').iterdir()}
    source['reference']['class_id'] = 99
    assert w.register_source({'library_id': 'flower-reference-5'})['reference']['class_id'] == 2
    assert all(not x.name.endswith('.image') for x in (w.workspace / 'sources').iterdir())
    assert {x.name: x.read_bytes() for x in (w.workspace / 'sources').iterdir()} == before
    assert engine.calls == 0


def test_upload_is_unknown_content_deduped_and_private(sources):
    w, p, engine, _ = sources
    source = w.register_source(upload())
    assert source['id'] == 'upload-' + hashlib.sha256(image_bytes()).hexdigest()
    assert source['reference'] is None and source['origin']['kind'] == 'upload'
    assert source['origin']['split'] is None
    assert w.source_image(source['id']) == ('image/png', image_bytes())
    assert w.register_source(upload(title='Changed name')) == source
    assert len([c for c in w.state()['cases'] if c['origin']['kind'] == 'upload']) == 1
    assert all(x.stat().st_mode & 0o077 == 0 for x in (w.workspace / 'sources').iterdir())
    assert engine.calls == 0


@pytest.mark.parametrize('raw', [b'corrupt', image_bytes((31, 48)), image_bytes(format='GIF'), b'x'*(8*1024**2+1)],
                         ids=['corrupt', 'small', 'gif', 'oversize'])
def test_invalid_uploads_refuse_before_source_or_native_admission(sources, raw):
    w, _, e, _ = sources
    with pytest.raises((ValueError, sources[3].RequestError)): w.register_source(upload(raw))
    assert len(w.state()['cases']) == 2 and e.calls == 0


def test_multiframe_upload_is_refused(sources):
    raw = image_bytes(save_all=True, append_images=[Image.new('RGB', (64, 48), 'red')])
    with pytest.raises((ValueError, sources[3].RequestError)): sources[0].register_source(upload(raw))


@pytest.mark.parametrize('body', [dict(library_id='flower-reference-5', **upload()),
    {'path': '/tmp/any.png'}, {'library_id': 'flower-reference-9999'},
    {'data_base64': '!', 'display_name': 'bad'}, dict(upload(), extra=True),
    dict(upload(), display_name=''), dict(upload(), display_name='../private')])
def test_source_request_is_closed_and_never_accepts_filesystem_paths(sources, body):
    with pytest.raises((ValueError, sources[3].RequestError)): sources[0].register_source(body)


def test_upload_count_bound_dedup_and_source_bytes_rechecked(sources):
    w, _, engine, _ = sources
    first = w.register_source(upload())
    for index in range(15):
        w.register_source(upload(image_bytes(color=(index, 4, 8))))
    assert w.register_source(upload()) == first
    with pytest.raises((ValueError, sources[3].RequestError)): w.register_source(upload(image_bytes(color=(91, 4, 8))))
    path = w.workspace / 'sources' / (first['id'] + '.image')
    path.write_bytes(image_bytes(color=(1, 2, 3)))
    with pytest.raises((ValueError, sources[3].RequestError)): w.source_image(first['id'])
    assert engine.calls == 0


def test_registered_source_can_run_same_exact_transform_without_registration_inference(sources):
    w, _, e, _ = sources
    source = w.register_source(upload())
    row = w.submit(dict(command(), case_id=source['id'], kind='grayscale'))
    assert row['source_sha256'] == source['image']['sha256'] and e.calls == 1


def test_source_routes_enforce_auth_origin_and_body_bounds_without_inference(sources):
    from http.server import ThreadingHTTPServer
    from http.client import HTTPConnection
    import threading
    w, packet, engine, m = sources
    server = ThreadingHTTPServer(('127.0.0.1', 0), m.handler(w, 'source-test'))
    thread = threading.Thread(target=server.serve_forever, daemon=True); thread.start()
    port = server.server_port
    auth = {'Cookie': 'leaflab_workshop=source-test', 'Origin': f'http://127.0.0.1:{port}'}
    def request(method, path, body=None, headers=None):
        conn = HTTPConnection('127.0.0.1', port, timeout=5)
        conn.request(method, path, json.dumps(body) if body is not None else None,
                     {'Content-Type': 'application/json', **(headers or {})})
        response = conn.getresponse()
        result = response.status, response.getheader('Content-Type'), response.read()
        conn.close(); return result
    try:
        assert request('GET', '/workshop/library')[0] == 401
        status, _, raw = request('GET', '/workshop/library', headers=auth)
        assert status == 200 and len(json.loads(raw)['items']) == 204
        assert request('POST', '/workshop/sources', upload(), {**auth, 'Origin': 'http://elsewhere.invalid'})[0] == 403
        status, _, raw = request('POST', '/workshop/sources', upload(), auth)
        assert status == 201
        source = json.loads(raw)
        assert request('GET', source['image']['url'])[0] == 401
        assert request('GET', source['image']['url'], headers={**auth, 'Origin': 'http://elsewhere.invalid'})[0] == 403
        assert request('GET', source['image']['url'], headers=auth) == (200, 'image/png', packet.raw)
        assert request('GET', '/workshop/source-images/../../session.json', headers=auth)[0] == 404
        assert request('POST', '/workshop/sources', upload(), {**auth, 'Content-Length': str(12*1024**2)})[0] == 413
        assert engine.calls == 0 and w.state()['used'] == 0
    finally:
        server.shutdown(); server.server_close(); thread.join(timeout=2)


def test_sources_restore_from_closed_journal_and_refuse_metadata_or_byte_changes(sources):
    w, p, e, m = sources
    local = w.register_source(upload())
    reference = w.register_source({'library_id': 'flower-reference-5'})
    m.write_once(w.workspace / 'closure.json', {'native_closed': w.close(), 'commands': 0})
    second = m.Workshop(p, w.workspace.parent, w.workspace, engine=Engine(), reserve=False, resume=True)
    assert second.source_image(local['id'])[1] == image_bytes()
    assert second.source_image(reference['id'])[1] == p.raw
    assert len(second.state()['cases']) == 4 and e.calls == 0
    m.write_once(w.workspace / 'closure-1.json', {'native_closed': second.close(), 'commands': 0})
    path = w.workspace / 'sources' / (local['id'] + '.json')
    receipt = json.loads(path.read_bytes()); receipt['source']['title'] = 'Tampered title'
    path.write_text(json.dumps(receipt))
    with pytest.raises(ValueError):
        m.Workshop(p, w.workspace.parent, w.workspace, engine=Engine(), reserve=False, resume=True)


def test_upload_symlinks_and_private_workspace_capacity_refused(sources, monkeypatch):
    import workshop_sources
    w, _, e, _ = sources
    monkeypatch.setattr(workshop_sources, 'MAX_WORKSPACE_BYTES', 512)
    with pytest.raises(ValueError): w.register_source(upload())
    assert e.calls == 0 and len(w.cases) == 2
    monkeypatch.setattr(workshop_sources, 'MAX_WORKSPACE_BYTES', 1024**3)
    source = w.register_source(upload())
    file = w.workspace / 'sources' / (source['id'] + '.image')
    file.unlink(); file.symlink_to(w.workspace / 'session.json')
    with pytest.raises((ValueError, OSError)): w.source_image(source['id'])


def test_oriented_jpeg_size_is_bound_and_declared_packet_mime_cannot_lie(sources):
    w, p, _, _ = sources
    exif = Image.Exif(); exif[274] = 6
    source = w.register_source(upload(image_bytes((64, 32), format='JPEG', exif=exif)))
    assert (source['image']['width'], source['image']['height'], source['image']['mime']) == (32, 64, 'image/jpeg')
    p.mapping['api']['/api/demo/field-guide/images/flower-reference-5']['content_type'] = 'image/jpeg'
    with pytest.raises(ValueError): w.register_source({'library_id': 'flower-reference-5'})


def test_pixel_ceiling_rejected_from_generated_header_before_expansion(sources):
    import struct, zlib
    raw = bytearray(image_bytes())
    raw[16:24] = struct.pack('>II', 5001, 4000)
    raw[29:33] = struct.pack('>I', zlib.crc32(raw[12:29]))
    with pytest.raises(ValueError, match='20 million'):
        sources[0].register_source(upload(bytes(raw)))


def test_pending_result_reserve_cannot_be_consumed_by_source_registration(sources, monkeypatch):
    import workshop_sources
    w, _, e, _ = sources
    row = w.submit(command())
    used = sum(p.stat().st_size for p in w.workspace.rglob('*') if p.is_file())
    monkeypatch.setattr(workshop_sources, 'MAX_WORKSPACE_BYTES', used + len(image_bytes()) + 8192)
    with pytest.raises(ValueError, match='workspace'):
        w.register_source(upload())
    assert e.calls == 1 and w.get(row['id'])['status'] == 'running'


def test_free_disk_gate_blocks_source_and_command_before_any_new_writes(sources, monkeypatch):
    import workshop_sources
    from types import SimpleNamespace
    w, _, e, m = sources
    w.reserve = w.sources.reserve = True
    monkeypatch.setattr(workshop_sources.shutil, 'disk_usage', lambda path: SimpleNamespace(free=25*1024**3))
    before = {p.name for p in w.workspace.iterdir()}
    with pytest.raises(ValueError, match='25GiB'): w.register_source(upload())
    with pytest.raises(m.RequestError, match='25GiB'): w.submit(command())
    assert {p.name for p in w.workspace.iterdir()} == before and e.calls == 0


def test_closed_resume_refuses_dangling_source_directory(sources):
    w, p, _, m = sources
    (w.workspace / 'sources').symlink_to(w.workspace / 'missing-directory', target_is_directory=True)
    m.write_once(w.workspace / 'closure.json', {'native_closed': w.close(), 'commands': 0})
    with pytest.raises(ValueError, match='source directory|workspace entry'):
        m.Workshop(p, w.workspace.parent, w.workspace, engine=Engine(), reserve=False, resume=True, extend_limit=64)
    assert not (w.workspace / 'limit-extension.json').exists()


def test_new_sessions_describe_open_image_scope_not_the_old_two_photo_limit(sources):
    session = json.loads((sources[0].workspace / 'session.json').read_bytes())
    assert session['max_pairs'] == 16
    assert 'Open-image workshop' in session['scope']
