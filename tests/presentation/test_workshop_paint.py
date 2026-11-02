"""Generated RGB fixtures only; these checks never load a real model."""
import base64
import hashlib
import importlib.util
import io
from pathlib import Path

import pytest
from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parents[2]
fixture_spec = importlib.util.spec_from_file_location('paint_fixtures', Path(__file__).with_name('test_counterexample_workshop.py'))
fixtures = importlib.util.module_from_spec(fixture_spec)
fixture_spec.loader.exec_module(fixtures)
workshop = fixtures.workshop


def paint_module():
    path = ROOT / 'tools/workshop_paint.py'
    assert path.is_file(), 'Pixel Reveal exact mask implementation is missing'
    spec = importlib.util.spec_from_file_location('paint_transform', path)
    value = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(value)
    return value


def test_http_paint_size_budget_does_not_expand_legacy_commands(workshop):
    import json
    from types import SimpleNamespace
    w, engine, module = workshop
    Handler = module.handler(w, 'paint-test-cookie')
    def post(body, padding=0):
        encoded = json.dumps(body).encode() + b' ' * padding
        request = Handler.__new__(Handler)
        request.path = '/workshop/jobs'; request.command = 'POST'
        request.server = SimpleNamespace(server_port=12345)
        request.headers = {'Host':'127.0.0.1:12345','Origin':'http://127.0.0.1:12345',
                           'Cookie':'leaflab_workshop=paint-test-cookie','Content-Length':str(len(encoded)),
                           'Content-Type':'application/json'}
        request.rfile = io.BytesIO(encoded); request.wfile = io.BytesIO()
        statuses = []; request.send_response = statuses.append
        request.send_header = lambda *args: None; request.end_headers = lambda: None
        request.serve(); return statuses[0]
    assert post(fixtures.command(1),2048) == 413
    assert post(dict(fixtures.command(2,'paint_keep'), mask=selection()),16384) == 413
    assert engine.calls == 0 and not w.rows
    assert post(dict(fixtures.command(2,'paint_keep'), mask=selection())) == 202
    assert engine.calls == 1


def selection(predicate=lambda x, y: (x-110)**2 + (y-120)**2 < 70**2 or (180 <= x < 200 and 40 <= y < 200)):
    bits = bytearray(8192)
    for y in range(256):
        for x in range(256):
            if predicate(x, y):
                i = y * 256 + x
                bits[i // 8] |= 1 << (7 - i % 8)
    return base64.b64encode(bits).decode()


def test_mask_has_fixed_canonical_row_major_msb_bit_order():
    module = paint_module()
    mask = module.decode_mask(selection(lambda x, y: (x, y) in [(0, 0), (7, 0), (8, 0), (255, 255)]))
    assert mask.size == (256, 256) and mask.mode == 'L'
    assert mask.getpixel((0, 0)) == mask.getpixel((7, 0)) == mask.getpixel((8, 0)) == mask.getpixel((255, 255)) == 255
    assert mask.getpixel((1, 0)) == mask.getpixel((0, 1)) == 0


@pytest.mark.parametrize('bad', [None, 2, {}, '', 'not base64!', 'A' * 100, base64.b64encode(b'\0' * 8191).decode(), base64.b64encode(b'\0' * 8193).decode()], ids=['null','number','object','empty','alphabet','short','one-byte-short','one-byte-long'])
def test_malformed_masks_are_refused(bad):
    with pytest.raises(ValueError):
        paint_module().decode_mask(bad)


def test_keep_and_hide_are_exact_complements_on_odd_source_dimensions():
    module = paint_module()
    original = Image.new('RGB', (97, 81))
    original.putdata([(x, y, (x*3+y) % 256) for y in range(81) for x in range(97)])
    encoded = io.BytesIO(); original.save(encoded, format='PNG')
    mask = selection()
    keep = Image.open(io.BytesIO(module.paint_input(encoded.getvalue(), 'paint_keep', mask)))
    hide = Image.open(io.BytesIO(module.paint_input(encoded.getvalue(), 'paint_hide', mask)))
    selected = 0
    for y in range(81):
        for x in range(97):
            gx, gy = int((x+.5)*256/97), int((y+.5)*256/81)
            inside = (gx-110)**2 + (gy-120)**2 < 70**2 or (180 <= gx < 200 and 40 <= gy < 200)
            selected += inside
            rgb = original.getpixel((x, y))
            assert keep.getpixel((x, y)) == (rgb if inside else (128, 128, 128))
            assert hide.getpixel((x, y)) == ((128, 128, 128) if inside else rgb)
    for kind, image in [('paint_keep', keep), ('paint_hide', hide)]:
        assert image.size == original.size and image.mode == 'RGB' and image.format == 'PNG'
        metadata = module.mask_metadata(mask, 97, 81, kind)
        assert metadata['mask_shape'] == [256, 256]
        assert metadata['mask_sha256'] == hashlib.sha256(base64.b64decode(mask)).hexdigest()
        assert metadata['selected_pixels'] == selected
        assert metadata['source_pixels'] == 97*81
        assert metadata['visible_pixels'] == (selected if kind == 'paint_keep' else 97*81-selected)


def test_mask_is_applied_after_exif_orientation():
    module = paint_module()
    _, original = fixtures.pixels()
    exif = Image.Exif(); exif[274] = 6
    encoded = io.BytesIO(); original.save(encoded, format='JPEG', exif=exif)
    with Image.open(io.BytesIO(encoded.getvalue())) as source:
        oriented = ImageOps.exif_transpose(source).convert('RGB')
    mask = selection(lambda x, y: x < 100)
    output = Image.open(io.BytesIO(module.paint_input(encoded.getvalue(), 'paint_keep', mask)))
    assert output.size == (80, 96)
    expanded = module.decode_mask(mask).resize(oriented.size, Image.Resampling.NEAREST)
    assert output.tobytes() == Image.composite(oriented, Image.new('RGB', oriented.size, (128,128,128)), expanded).tobytes()


@pytest.mark.parametrize('predicate', [lambda x,y: False, lambda x,y: True, lambda x,y: (x,y)==(0,0)])
def test_empty_full_or_effectively_empty_source_selections_are_refused(predicate):
    module = paint_module()
    with pytest.raises(ValueError):
        module.paint_input(fixtures.pixels()[0], 'paint_keep', selection(predicate))


def test_painted_admission_is_closed_deduplicated_and_durable(workshop):
    w, engine, module = workshop
    mask = selection()
    command = dict(fixtures.command(1, 'paint_keep'), mask=mask)
    row = w.submit(command)
    expected = paint_module().paint_input(fixtures.pixels()[0], 'paint_keep', mask)
    assert row['fill_rgb'] == [128,128,128]
    assert row['mask_shape'] == [256,256]
    assert 0 < row['selected_pixels'] < row['source_pixels']
    assert row['visible_pixels'] == row['selected_pixels']
    assert row['input_sha256'] == hashlib.sha256(expected).hexdigest()
    assert (w.workspace/(row['id']+'.input')).read_bytes() == expected
    assert row['request'] == {key:value for key,value in command.items() if key != 'command_id'}
    engine.jobs[row['id']].update(status='failed', error='Generated native failure')
    w.get(row['id'])
    assert w.submit(dict(command, command_id='2'*32))['id'] == row['id']
    assert engine.calls == 1 and w.state()['used'] == 1
    other = w.submit(dict(command, command_id='3'*32, mask=selection(lambda x,y: x < 100)))
    assert other['id'] != row['id'] and engine.calls == 2


@pytest.mark.parametrize('change', [dict(mask='bad'), dict(bounds=[0,0,40,40]), dict(extra=True), dict(kind='control'), dict(kind='paint_unknown')])
def test_invalid_painted_commands_never_claim_native_or_custody(workshop, change):
    w, engine, module = workshop
    command = dict(fixtures.command(1, 'paint_keep'), mask=selection())
    with pytest.raises(module.RequestError):
        w.submit(dict(command, **change))
    assert engine.calls == 0 and w.state()['used'] == 0
    assert not (w.workspace/(command['command_id']+'.intent.json')).exists()


def test_new_painted_requests_resume_without_replay_or_counter_reset(workshop):
    w, engine, module = workshop
    row = w.submit(dict(fixtures.command(1, 'paint_hide'), mask=selection()))
    engine.jobs[row['id']].update(status='failed', error='Generated failure, retained')
    row = w.get(row['id'])
    module.write_once(w.workspace/'closure.json', dict(native_closed=w.close(), commands=1))
    fresh = fixtures.Engine()
    restored = module.Workshop(None, w.workspace.parent, w.workspace, engine=fresh, reserve=False, resume=True)
    assert restored.get(row['id']) == row
    assert fresh.calls == 0 and restored.state()['used'] == 1 and restored.state()['remaining'] == 15
