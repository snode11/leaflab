"""Generated pixels/engine only. No real weights or study images are loaded."""
import hashlib
import importlib.util
import io
import json
from pathlib import Path

import pytest
from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('tiles_fixtures', Path(__file__).with_name('test_counterexample_workshop.py'))
fixtures = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fixtures)
IDENTITY = list(range(9))
SCATTER = [8, 3, 6, 1, 4, 7, 2, 5, 0]


def tiles():
    path = ROOT / 'tools/workshop_tiles.py'
    assert path.is_file(), 'Tile Lab exact source-pixel transform is missing'
    spec = importlib.util.spec_from_file_location('tile_transform', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def image_bytes(size=(101, 98), orientation=None):
    image = Image.new('RGB', size)
    image.putdata([(x % 256, y % 256, (x*3+y*5) % 256) for y in range(size[1]) for x in range(size[0])])
    out = io.BytesIO()
    if orientation:
        exif = Image.Exif(); exif[274] = orientation
        image.save(out, 'JPEG', exif=exif)
        with Image.open(io.BytesIO(out.getvalue())) as opened:
            image = ImageOps.exif_transpose(opened).convert('RGB')
    else:
        image.save(out, 'PNG')
    return out.getvalue(), image


def test_identity_is_exact_grid_crop_without_interpolation():
    raw, original = image_bytes()
    output = Image.open(io.BytesIO(tiles().tile_input(raw, IDENTITY)))
    assert output.size == (99, 96) and output.format == 'PNG' and output.mode == 'RGB'
    assert output.tobytes() == original.crop((0, 0, 99, 96)).tobytes()
    assert tiles().tile_geometry(101, 98) == dict(tile_size=[33, 32], grid_size=[99, 96], grid_bounds=[0, 0, 99, 96], omitted_right=2, omitted_bottom=2)


@pytest.mark.parametrize('orientation', [None, 6])
def test_every_pixel_is_copied_once_after_orientation(orientation):
    raw, original = image_bytes(orientation=orientation)
    output = Image.open(io.BytesIO(tiles().tile_input(raw, SCATTER)))
    tw, th = original.width//3, original.height//3
    for y in range(output.height):
        for x in range(output.width):
            source = SCATTER[(y//th)*3+x//tw]
            assert output.getpixel((x, y)) == original.getpixel(((source % 3)*tw+x % tw, (source//3)*th+y % th))
    assert sorted(output.getpixel((x,y)) for y in range(th*3) for x in range(tw*3)) == sorted(original.getpixel((x,y)) for y in range(th*3) for x in range(tw*3))


@pytest.mark.parametrize('bad', [None, [], list(range(8)), list(range(10)), [0]*9, [0,1,2,3,4,5,6,7,9], [0,1,2,3,4,5,6,7,8.0], [False,1,2,3,4,5,6,7,8], tuple(range(9)), '012345678'])
def test_order_requires_exact_integer_permutation(bad):
    with pytest.raises(ValueError):
        tiles().tile_input(image_bytes()[0], bad)


@pytest.mark.parametrize('size', [(95, 120), (120, 95), (0, 120), (True, 120), (96.0, 120)])
def test_undersized_or_non_integer_geometry_refuses(size):
    with pytest.raises(ValueError):
        tiles().tile_geometry(*size)


@pytest.fixture
def tile_workshop(tmp_path, monkeypatch):
    module = fixtures.module(); raw, _ = image_bytes(); engine = fixtures.Engine()
    cases = [dict(id='flowers-'+str(i), image=dict(url='assets/'+str(i)+'.png', sha256=hashlib.sha256(raw).hexdigest())) for i in (74, 4)]
    monkeypatch.setattr(module.retained, 'resolve_playground', lambda packet, path: (200, 'image/png', json.dumps({'flowers': {'cases': cases}}).encode() if path.endswith('demo-data.json') else raw))
    return module.Workshop(None, tmp_path, tmp_path/'session', engine=engine, reserve=False), engine, module, raw


def command(identifier=1, order=None):
    return dict(fixtures.command(identifier, 'tiles'), order=IDENTITY if order is None else order)


def test_native_descriptor_is_closed_durable_and_order_bound(tile_workshop):
    w, engine, module, raw = tile_workshop
    row = w.submit(command())
    assert row['request'] == dict(case_id='flowers-74', kind='tiles', bounds=None, order=IDENTITY)
    expected = tiles().tile_input(raw, IDENTITY)
    assert row['dimensions'] == [99, 96] and row['input_mime'] == 'image/png' and row['fill_rgb'] is None
    assert row['grid_bounds'] == [0, 0, 99, 96] and row['tile_size'] == [33, 32]
    assert row['omitted_right'] == row['omitted_bottom'] == 2
    assert row['input_sha256'] == hashlib.sha256(expected).hexdigest()
    assert (w.workspace/(row['id']+'.input')).read_bytes() == expected
    engine.jobs[row['id']].update(status='failed', error='Generated failure, still counted')
    w.get(row['id'])
    assert w.submit(command(2))['id'] == row['id'] and engine.calls == 1
    with pytest.raises(Exception):
        w.submit(command(1, SCATTER))
    changed = w.submit(command(3, SCATTER))
    assert changed['request']['order'] == SCATTER and changed['input_sha256'] != row['input_sha256']
    assert w.state()['used'] == 2 and engine.calls == 2


@pytest.mark.parametrize('mutate', [lambda v:v.pop('order'), lambda v:v.update(order=[0]*9), lambda v:v.update(bounds=[0,0,99,96]), lambda v:v.update(mask='bad'), lambda v:v.update(kind='crop')])
def test_bad_descriptor_never_admits_or_runs(tile_workshop, mutate):
    w, engine, module, raw = tile_workshop
    value = command(); mutate(value)
    with pytest.raises(Exception):
        w.submit(value)
    assert not w.rows and engine.calls == 0


def test_no_extra_order_or_mask_can_leak_into_legacy_transform(tile_workshop):
    w, engine, module, raw = tile_workshop
    for kind in ['original', 'control', 'crop', 'paint_keep']:
        with pytest.raises(ValueError):
            module.make_input(raw, kind, None, order=IDENTITY)
    with pytest.raises(ValueError):
        module.make_input(raw, 'tiles', None, order=IDENTITY, mask='bad')


def test_tile_identity_is_kept_in_closed_resume_without_reexecution(tile_workshop):
    w, engine, module, raw = tile_workshop
    row = w.submit(command(1, SCATTER))
    engine.jobs[row['id']].update(status='failed', error='Generated native terminal')
    w.get(row['id'])
    module.write_once(w.workspace/'closure.json', dict(native_closed=w.close(), commands=1))
    fresh = fixtures.Engine()
    resumed = module.Workshop(None, w.workspace.parent, w.workspace, engine=fresh, reserve=False, resume=True)
    assert resumed.rows[row['id']]['request']['order'] == SCATTER
    assert resumed.state()['used'] == 1 and fresh.calls == 0
    assert resumed.submit(command(2, SCATTER))['id'] == row['id'] and fresh.calls == 0


def test_native_entry_serves_real_local_pages_and_keeps_old_entry(tile_workshop):
    from types import SimpleNamespace
    w, engine, module, raw = tile_workshop
    Handler = module.handler(w, 'generated-cookie')
    def get(path):
        request = Handler.__new__(Handler)
        request.path = path; request.command = 'GET';request.server = SimpleNamespace(server_port=12345)
        request.headers = {'Host':'127.0.0.1:12345'};request.rfile = io.BytesIO();request.wfile = io.BytesIO()
        statuses=[];headers={};request.send_response=statuses.append;request.send_header=lambda key,value:headers.update({key:value});request.end_headers=lambda:None
        request.serve();return statuses[0],headers,request.wfile.getvalue()
    status, headers, body = get('/demo')
    assert status == 200 and b'data-leaflab-entry="true"' in body and b'<iframe' not in body
    assert "frame-src 'self'" in headers['Content-Security-Policy']
    assert "frame-ancestors 'none'" in headers['Content-Security-Policy']
    status, headers, body = get('/demo-presenter/presentation-mode.mjs')
    assert status == 200 and b'LEAFLAB_DEMO_STORY' in body
    assert "frame-ancestors 'self'" in headers['Content-Security-Policy']
    status, headers, body = get('/workshop')
    assert status == 200 and b'<section id="response-reel" data-lab-panel="reel"' in body and b'<section id="tile-lab" data-lab-panel="tiles"' in body
    assert "frame-ancestors 'self'" in headers['Content-Security-Policy']
    assert engine.calls == 0
