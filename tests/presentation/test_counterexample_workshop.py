import importlib.util
import io
from pathlib import Path

import pytest
from PIL import Image

PATH = Path(__file__).resolve().parents[2] / 'tools/serve_counterexample_workshop.py'


def module():
    assert PATH.exists(), 'The bounded workshop adapter has not been implemented'
    spec = importlib.util.spec_from_file_location('workshop_server', PATH)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def pixels():
    im = Image.new('RGB', (96, 80))
    im.putdata([(x % 256, y % 256, (x + y) % 256) for y in range(80) for x in range(96)])
    out = io.BytesIO(); im.save(out, format='PNG')
    return out.getvalue(), im


def test_control_and_crop_are_exact_pixels():
    m = module(); raw, original = pixels()
    control = m.make_input(raw, 'control', None)
    assert Image.open(io.BytesIO(control)).tobytes() == original.tobytes()
    crop = m.make_input(raw, 'crop', [10, 11, 60, 51])
    assert Image.open(io.BytesIO(crop)).tobytes() == original.crop((10, 11, 60, 51)).tobytes()


def test_cover_changes_only_the_requested_region():
    m = module(); raw, original = pixels()
    changed = Image.open(io.BytesIO(m.make_input(raw, 'cover', [10, 11, 60, 51])))
    assert changed.size == original.size
    for y in range(80):
        for x in range(96):
            assert changed.getpixel((x, y)) == ((128, 128, 128) if 10 <= x < 60 and 11 <= y < 51 else original.getpixel((x, y)))


@pytest.mark.parametrize('bounds', [[10, 11, 60, 51], [0, 0, 32, 32], [64, 48, 96, 80], [0, 20, 96, 52], [0, 0, 96, 80]])
def test_keep_and_cover_are_exact_full_canvas_pixel_complements(bounds):
    m = module(); raw, original = pixels()
    kept = Image.open(io.BytesIO(m.make_input(raw, 'keep', bounds)))
    covered = Image.open(io.BytesIO(m.make_input(raw, 'cover', bounds)))
    assert kept.format == 'PNG' and kept.mode == 'RGB' and kept.size == original.size
    for y in range(original.height):
        for x in range(original.width):
            inside = bounds[0] <= x < bounds[2] and bounds[1] <= y < bounds[3]
            pixel = original.getpixel((x, y))
            assert kept.getpixel((x, y)) == (pixel if inside else (128, 128, 128))
            assert covered.getpixel((x, y)) == ((128, 128, 128) if inside else pixel)
    if bounds == [0, 0, 96, 80]:
        assert m.make_input(raw, 'keep', bounds) == m.make_input(raw, 'control', None)


def test_keep_uses_exif_oriented_bounds_and_full_frame_matches_png_control():
    from PIL import ImageOps
    m = module(); _, original = pixels()
    exif = Image.Exif(); exif[274] = 6; exif[315] = 'Generated fixture'
    encoded = io.BytesIO(); original.save(encoded, format='JPEG', exif=exif)
    raw = encoded.getvalue()
    with Image.open(io.BytesIO(raw)) as opened:
        oriented = ImageOps.exif_transpose(opened).convert('RGB')
    assert oriented.size == (80, 96)
    bounds = [48, 64, 80, 96]
    kept = Image.open(io.BytesIO(m.make_input(raw, 'keep', bounds)))
    expected = Image.new('RGB', oriented.size, (128, 128, 128))
    expected.paste(oriented.crop(tuple(bounds)), tuple(bounds))
    assert kept.size == oriented.size and kept.tobytes() == expected.tobytes()
    assert m.make_input(raw, 'keep', [0, 0, 80, 96]) == m.make_input(raw, 'control', None)


@pytest.mark.parametrize('bounds', [None, [], (0, 0, 32, 32), [0, 0, 31, 32], [-1, 0, 32, 32],
    [0, 0, 97, 80], [0, 0, 32.0, 32], [False, 0, 32, 32], [32, 32, 0, 0]])
def test_keep_refuses_invalid_or_undersized_source_bounds(bounds):
    with pytest.raises(ValueError): module().make_input(pixels()[0], 'keep', bounds)


@pytest.mark.parametrize('bounds', [[0, 0, 10, 10], [-1, 0, 40, 40], [0, 0, 100, 80], [0., 0, 40, 40], [True, 0, 40, 40]])
def test_bad_bounds_refused(bounds):
    with pytest.raises(ValueError): module().make_input(pixels()[0], 'crop', bounds)


def test_original_preserves_encoded_bytes_and_rejects_unknown_mode():
    m = module(); raw, _ = pixels()
    assert m.make_input(raw, 'original', None) == raw
    with pytest.raises(ValueError): m.make_input(raw, 'invent', None)


@pytest.mark.parametrize('kind', ['blur', 'grayscale'])
def test_stress_transforms_match_pillow_at_original_rgb_dimensions(kind):
    from PIL import ImageFilter, ImageOps
    raw, original = pixels()
    expected = (original.filter(ImageFilter.GaussianBlur(radius=4)) if kind == 'blur'
                else ImageOps.grayscale(original).convert('RGB'))
    transformed = Image.open(io.BytesIO(module().make_input(raw, kind, None)))
    assert transformed.format == 'PNG' and transformed.mode == 'RGB'
    assert transformed.size == original.size
    assert transformed.tobytes() == expected.tobytes()
    if kind == 'grayscale':
        assert len({channel.tobytes() for channel in transformed.split()}) == 1


@pytest.mark.parametrize('kind', ['blur', 'grayscale'])
def test_stress_transforms_refuse_crop_bounds(kind):
    with pytest.raises(ValueError):
        module().make_input(pixels()[0], kind, [0, 0, 32, 32])


class Engine:
    def __init__(self): self.jobs = {}; self.calls = 0
    def flower_guide_readiness(self): return {'ready': True}
    def handle(self, method, path, query, body):
        if method == 'POST':
            self.calls += 1
            self.jobs[body['command_id']] = dict(id=body['command_id'], status='running')
        return 202, self.jobs[body['command_id'] if method == 'POST' else path.split('/')[-1]], 'application/json', {}
    def shutdown(self): return True


@pytest.fixture
def workshop(tmp_path, monkeypatch):
    import hashlib, json
    m = module(); raw, _ = pixels(); engine = Engine()
    cases = [dict(id='flowers-' + str(i), image=dict(url='assets/' + str(i) + '.png', sha256=hashlib.sha256(raw).hexdigest())) for i in (74, 4)]
    monkeypatch.setattr(m.retained, 'resolve_playground', lambda packet, path: (200, 'image/png', json.dumps({'flowers': {'cases': cases}}).encode() if path.endswith('demo-data.json') else raw))
    return m.Workshop(None, tmp_path, tmp_path / 'session', engine=engine, reserve=False), engine, m


def command(i=1, kind='control', bounds=None):
    return dict(command_id=f'{i:032x}', case_id='flowers-74', kind=kind, bounds=bounds)


def test_uncapped_local_resume_preserves_history_and_accepts_past_the_old_limit(workshop):
    w, engine, m = workshop
    for i in range(16):
        row = w.submit(command(i + 1, 'crop', [i, 0, i + 32, 32]))
        engine.jobs[row['id']].update(status='failed', error='Generated terminal fixture')
        w.get(row['id'])
    m.write_once(w.workspace / 'closure.json', {'native_closed': w.close(), 'commands': 16})
    before = {path.name: path.read_bytes() for path in w.workspace.iterdir() if path.is_file()}
    fresh = Engine()
    resumed = m.Workshop(None, w.workspace.parent, w.workspace, engine=fresh, reserve=False,
                        resume=True, unlimited_local=True)
    assert fresh.calls == 0
    state = resumed.state()
    assert state['used'] == 16 and state['run_policy'] == 'local_unlimited'
    assert state['limit'] is None and state['remaining'] is None
    assert all((w.workspace / name).read_bytes() == raw for name, raw in before.items())
    row = resumed.submit(command(17, 'crop', [16, 0, 48, 32]))
    assert fresh.calls == 1
    with pytest.raises(m.RequestError, match='Finish or recover'):
        resumed.submit(command(18, 'crop', [17, 0, 49, 32]))
    fresh.jobs[row['id']].update(status='failed', error='Generated terminal fixture')
    resumed.get(row['id'])
    m.write_once(w.workspace / 'closure-1.json', {'native_closed': resumed.close(), 'commands': 17})
    again = m.Workshop(None, w.workspace.parent, w.workspace, engine=Engine(), reserve=False,
                      resume=True, unlimited_local=True)
    assert again.state()['used'] == 17
    assert len(again.export_snapshot()['results']) == 17
    assert again.submit(command(18, 'crop', [16, 0, 48, 32]))['id'] == row['id']
    assert all((w.workspace / name).read_bytes() == raw for name, raw in before.items())


def test_closed_owner_refuses_late_source_upload(workshop):
    w, _, m = workshop
    assert w.close()
    with pytest.raises(m.RequestError, match='closing'):
        w.register_source({})


def test_keep_uses_existing_closed_admission_fill_identity_and_no_replay_resume(workshop):
    import hashlib
    w, e, m = workshop
    bounds = [10, 11, 60, 51]
    row = w.submit(command(1, 'keep', bounds))
    expected = m.make_input(pixels()[0], 'keep', bounds)
    assert row['fill_rgb'] == [128, 128, 128]
    assert row['dimensions'] == [96, 80] and row['input_mime'] == 'image/png'
    assert row['source_sha256'] == hashlib.sha256(pixels()[0]).hexdigest()
    assert row['input_sha256'] == hashlib.sha256(expected).hexdigest()
    assert (w.workspace / (row['id'] + '.input')).read_bytes() == expected
    e.jobs[row['id']].update(status='failed', error='Generated failure, still counted')
    w.get(row['id'])
    assert w.submit(command(2, 'keep', bounds))['id'] == row['id'] and e.calls == 1
    with pytest.raises(m.RequestError):
        w.submit(dict(command(3, 'keep', bounds), fill_rgb=[0, 0, 0]))
    m.write_once(w.workspace / 'closure.json', {'native_closed': w.close(), 'commands': 1})
    before = {p.name: p.read_bytes() for p in w.workspace.iterdir()}
    fresh = Engine()
    resumed = m.Workshop(None, w.workspace.parent, w.workspace, engine=fresh, reserve=False, resume=True)
    assert resumed.get(row['id'])['fill_rgb'] == [128, 128, 128]
    assert resumed.submit(command(4, 'keep', bounds))['id'] == row['id'] and fresh.calls == 0
    assert resumed.state()['used'] == 1 and resumed.state()['remaining'] == 15
    assert all((w.workspace / name).read_bytes() == raw for name, raw in before.items())


def test_keep_preserves_source_identity_refusal_before_admission(workshop):
    w, e, m = workshop
    w.cases['flowers-74']['image']['sha256'] = 'b' * 64
    with pytest.raises(m.RequestError, match='source identity'):
        w.submit(command(1, 'keep', [0, 0, 32, 32]))
    assert e.calls == 0 and w.state()['used'] == 0


def test_duplicate_condition_reuses_and_conflicting_id_rejects(workshop):
    w, e, m = workshop
    a = w.submit(command()); b = w.submit(command(2))
    assert a['id'] == b['id'] and e.calls == 1
    with pytest.raises(m.RequestError): w.submit(command(1, 'crop', [0, 0, 40, 40]))


def test_no_new_native_after_active_and_unknown_get(workshop):
    w, e, m = workshop; w.submit(command())
    with pytest.raises(m.RequestError): w.submit(command(2, 'crop', [0, 0, 40, 40]))
    with pytest.raises(m.RequestError): w.get('f'*32)
    assert e.calls == 1


def test_terminal_saved_once_and_failed_condition_not_retried(workshop):
    w, e, m = workshop; row = w.submit(command())
    assert (w.workspace / (row['id'] + '.intent.json')).is_file()
    e.jobs[row['id']].update(status='failed', error='generated failure')
    assert w.get(row['id'])['status'] == 'failed'
    assert (w.workspace / (row['id'] + '.json')).is_file()
    w.submit(command(2)); w.state(); w.state()
    assert e.calls == 1


@pytest.mark.parametrize('failed_suffix', ['.intent.json', '.input'])
def test_intake_storage_failure_stays_counted_and_blocks_native_and_new_work(workshop, monkeypatch, failed_suffix):
    w, e, m = workshop
    real_open = Path.open
    def unavailable(path, *args, **kwargs):
        if path.name == command()['command_id'] + failed_suffix:
            raise OSError('Generated private-storage write failure')
        return real_open(path, *args, **kwargs)
    with monkeypatch.context() as fault:
        fault.setattr(Path, 'open', unavailable)
        row = w.submit(command())
    assert row['status'] == 'custody_failed'
    assert row['admission'] == 'not_admitted_native'
    assert e.calls == 0
    assert w.state()['used'] == 1 and w.state()['remaining'] == 15
    assert w.get(row['id']) == row
    assert w.submit(command()) == row
    assert w.submit(command(2)) == row
    with pytest.raises(m.RequestError, match='Finish or recover'):
        w.submit(command(3, 'crop', [0, 0, 40, 40]))
    assert e.calls == 0
    m.write_once(w.workspace / 'closure.json', {'native_closed': w.close(), 'commands': 1})
    with pytest.raises(ValueError, match='closure|custody'):
        m.Workshop(None, w.workspace.parent, w.workspace, engine=Engine(), reserve=False, resume=True)
    assert not (w.workspace / 'resume-1.json').exists()


def test_existing_workspace_refused(workshop):
    w, _, m = workshop
    with pytest.raises(FileExistsError): m.Workshop(None, w.workspace.parent, w.workspace)


def test_accept_then_raise_keeps_same_native_owner_until_terminal(workshop):
    w, e, _ = workshop
    original = e.handle
    def lost_reply(method, path, query, body):
        value = original(method, path, query, body)
        if method == 'POST':
            raise RuntimeError('Generated loss after acceptance')
        return value
    e.handle = lost_reply
    row = w.submit(command())
    assert row['status'] == 'running'
    assert e.calls == 1
    e.jobs[row['id']].update(status='completed', result={'generated': True})
    assert w.get(row['id'])['status'] == 'completed'
    assert (w.workspace / (row['id'] + '.json')).is_file()
    assert e.calls == 1


def test_uncertain_admission_blocks_new_work_even_when_id_not_yet_readable(workshop):
    w, e, m = workshop
    def uncertain(method, path, query, body):
        if method == 'POST':
            e.calls += 1
            raise RuntimeError('Generated uncertain admission')
        raise m.RequestError('Unknown ID', 404)
    e.handle = uncertain
    row = w.submit(command())
    assert row['status'] == 'admission_uncertain'
    with pytest.raises(m.RequestError): w.submit(command(2, 'crop', [0, 0, 40, 40]))
    assert e.calls == 1 and not (w.workspace / (row['id'] + '.json')).exists()


def test_known_native_rejection_is_terminal_and_attempt_is_not_refunded(workshop):
    w, e, m = workshop
    def rejected(method, path, query, body):
        if method == 'POST':
            e.calls += 1
            raise m.RequestError('Generated unavailable runtime', 503)
        raise m.RequestError('Unknown ID', 404)
    e.handle = rejected
    row = w.submit(command())
    assert row['status'] == 'failed' and row['admission'] == 'not_admitted_native'
    assert w.state()['used'] == 1
    assert w.submit(command(2))['id'] == row['id'] and e.calls == 1


def test_pre_intent_rejection_explicitly_binds_nonadmission_to_id(workshop):
    w, e, m = workshop
    with pytest.raises(m.RequestError) as caught:
        w.submit(command(1, 'crop', [0, 0, 10, 10]))
    assert caught.value.admission == 'not_admitted'
    assert caught.value.command_id == command()['command_id']
    assert e.calls == 0 and w.state()['used'] == 0


def test_closed_resume_keeps_results_and_budget_without_native_replay(workshop):
    w, e, m = workshop
    row = w.submit(command())
    e.jobs[row['id']].update(status='failed', error='Generated terminal failure')
    w.state()
    with pytest.raises(ValueError):
        m.Workshop(None, w.workspace.parent, w.workspace, engine=Engine(), reserve=False, resume=True)
    m.write_once(w.workspace / 'closure.json', {'native_closed': w.close(), 'commands': 1})
    second = Engine()
    resumed = m.Workshop(None, w.workspace.parent, w.workspace, engine=second, reserve=False, resume=True)
    assert resumed.state()['remaining'] == 15 and resumed.get(row['id'])['status'] == 'failed'
    assert resumed.submit(command(2))['id'] == row['id'] and second.calls == 0
    with pytest.raises(ValueError):
        m.Workshop(None, w.workspace.parent, w.workspace, engine=Engine(), reserve=False, resume=True)


def test_resume_refuses_changed_input_and_unfinished_receipt(workshop):
    w, e, m = workshop
    row = w.submit(command())
    m.write_once(w.workspace / 'closure.json', {'native_closed': True, 'commands': 1})
    with pytest.raises(ValueError):
        m.Workshop(None, w.workspace.parent, w.workspace, engine=Engine(), reserve=False, resume=True)
    e.jobs[row['id']].update(status='failed')
    w.state()
    (w.workspace / (row['id'] + '.input')).write_bytes(b'generated tampered bytes')
    with pytest.raises(ValueError):
        m.Workshop(None, w.workspace.parent, w.workspace, engine=Engine(), reserve=False, resume=True)
    assert not (w.workspace / 'resume-1.json').exists()


def test_cap_does_not_reset_and_post_mutation_cannot_change_journal(workshop):
    w, e, m = workshop
    for i in range(16):
        body = command(i + 1, 'crop', [i, 0, i + 32, 32])
        row = w.submit(body)
        body['bounds'][0] = 60
        assert w.get(row['id'])['request']['bounds'][0] == i
        e.jobs[row['id']].update(status='failed')
        w.state()
    with pytest.raises(m.RequestError): w.submit(command(18, 'cover', [0, 0, 32, 32]))
    assert e.calls == 16


def test_closed_extension_binds_actual_count_once_and_preserves_every_receipt(workshop):
    import json
    w, e, m = workshop
    for index in range(16):
        row = w.submit(command(index+1, 'crop', [index, 0, index+32, 32]))
        e.jobs[row['id']].update(status='failed', error='Generated counted failure')
        w.state()
    m.write_once(w.workspace / 'closure.json', {'native_closed': w.close(), 'commands': 16})
    before = {p.name: p.read_bytes() for p in w.workspace.iterdir() if p.is_file()}
    second = Engine()
    resumed = m.Workshop(None, w.workspace.parent, w.workspace, engine=second,
                        reserve=False, resume=True, extend_limit=64)
    assert resumed.state()['used'] == 16 and resumed.state()['remaining'] == 48
    assert resumed.state()['limit'] == 64 and second.calls == 0
    assert all((w.workspace / name).read_bytes() == raw for name, raw in before.items())
    receipt = w.workspace / 'limit-extension.json'
    frozen = receipt.read_bytes(); value = json.loads(frozen)
    assert value['old_limit'] == 16 and value['new_limit'] == 64 and value['commands_at_extension'] == 16
    assert value['scope'] == '2026-10-30-open-image-workshop' and value['extended_at'] > 0
    row = resumed.submit(command(17, 'cover', [0, 0, 32, 32]))
    second.jobs[row['id']].update(status='failed'); resumed.state()
    m.write_once(w.workspace / 'closure-1.json', {'native_closed': resumed.close(), 'commands': 17})
    third = m.Workshop(None, w.workspace.parent, w.workspace, engine=Engine(), reserve=False, resume=True, extend_limit=64)
    assert third.state()['limit'] == 64 and third.state()['used'] == 17
    assert receipt.read_bytes() == frozen
    m.write_once(w.workspace / 'closure-2.json', {'native_closed': third.close(), 'commands': 17})
    fourth = m.Workshop(None, w.workspace.parent, w.workspace, engine=Engine(), reserve=False, resume=True)
    assert fourth.state()['remaining'] == 47 and receipt.read_bytes() == frozen


def test_closed_64_to_128_maintenance_is_separate_cumulative_and_once_only(workshop, monkeypatch):
    import hashlib, json
    w, _, m = workshop
    m.write_once(w.workspace / 'closure.json', {'native_closed': w.close(), 'commands': 0})
    engine = Engine()
    extended = m.Workshop(None, w.workspace.parent, w.workspace, engine=engine,
                          reserve=False, resume=True, extend_limit=64)
    for index in range(64):
        row = extended.submit(command(index + 1, 'crop', [index, 0, index + 32, 32]))
        engine.jobs[row['id']].update(status='failed', error='Generated terminal result')
        extended.state()
    m.write_once(w.workspace / 'closure-1.json', {'native_closed': extended.close(), 'commands': 64})

    # An ordinary maintenance resume preserves the existing cumulative bound;
    # it never manufactures the separately authorized 128 receipt.
    ordinary = m.Workshop(None, w.workspace.parent, w.workspace, engine=Engine(),
                          reserve=False, resume=True)
    assert ordinary.state()['limit'] == 64 and ordinary.state()['remaining'] == 0
    assert not (w.workspace / 'limit-extension-128.json').exists()
    m.write_once(w.workspace / 'closure-2.json', {'native_closed': ordinary.close(), 'commands': 64})
    before = {p.name: p.read_bytes() for p in w.workspace.iterdir() if p.is_file()}

    maintained = m.Workshop(None, w.workspace.parent, w.workspace, engine=Engine(),
                            reserve=False, resume=True, extend_limit=128)
    assert maintained.state()['used'] == 64 and maintained.state()['remaining'] == 64
    assert maintained.state()['limit'] == 128
    assert all((w.workspace / name).read_bytes() == raw for name, raw in before.items())
    first = w.workspace / 'limit-extension.json'
    second = w.workspace / 'limit-extension-128.json'
    second_raw = second.read_bytes(); receipt = json.loads(second_raw)
    historical_intents = sorted(w.workspace.glob('*.intent.json'))
    assert receipt == {
        'schema': 'leaflab.workshop-limit-extension.v2',
        'old_limit': 64,
        'new_limit': 128,
        'commands_at_extension': 64,
        'extended_at': receipt['extended_at'],
        'scope': '2026-11-01-counterexample-workshop-closed-maintenance',
        'session_sha256': hashlib.sha256((w.workspace / 'session.json').read_bytes()).hexdigest(),
        'prior_extension_receipt': 'limit-extension.json',
        'prior_extension_sha256': hashlib.sha256(first.read_bytes()).hexdigest(),
        'closure_receipt': 'closure-2.json',
        'closure_sha256': hashlib.sha256((w.workspace / 'closure-2.json').read_bytes()).hexdigest(),
        'terminal_command_ids': [path.name[:32] for path in historical_intents],
        'terminal_history_sha256': m.terminal_history_sha256(w.workspace, historical_intents),
    }
    assert receipt['extended_at'] > 0
    m.write_once(w.workspace / 'closure-3.json', {'native_closed': maintained.close(), 'commands': 64})

    # A later ordinary resume consumes, but never rewrites, the immutable grant.
    captured = []
    class NativeEngine(Engine):
        def __init__(self, root, *, max_jobs):
            super().__init__(); captured.append(max_jobs)
    monkeypatch.setattr(m, 'DemoRecognitionService', NativeEngine)
    resumed = m.Workshop(None, w.workspace.parent, w.workspace, reserve=False, resume=True)
    assert resumed.state()['limit'] == 128 and resumed.state()['remaining'] == 64
    assert captured == [64] and second.read_bytes() == second_raw
    m.write_once(w.workspace / 'closure-4.json', {'native_closed': resumed.close(), 'commands': 64})
    changed = w.workspace / (receipt['terminal_command_ids'][0] + '.json')
    value = json.loads(changed.read_bytes()); value['error'] = 'Rewritten historical result'
    changed.write_text(json.dumps(value))
    with pytest.raises(ValueError, match='terminal intent/result'):
        m.Workshop(None, w.workspace.parent, w.workspace, engine=Engine(), reserve=False, resume=True)


def test_128_maintenance_requires_prior_extension_full_terminal64_and_closed_owner(workshop):
    w, _, m = workshop
    m.write_once(w.workspace / 'closure.json', {'native_closed': w.close(), 'commands': 0})
    with pytest.raises(ValueError, match='64|extension'):
        m.Workshop(None, w.workspace.parent, w.workspace, engine=Engine(),
                   reserve=False, resume=True, extend_limit=128)
    assert not (w.workspace / 'limit-extension-128.json').exists()

    extended = m.Workshop(None, w.workspace.parent, w.workspace, engine=Engine(),
                          reserve=False, resume=True, extend_limit=64)
    m.write_once(w.workspace / 'closure-1.json', {'native_closed': extended.close(), 'commands': 0})
    with pytest.raises(ValueError, match='64|terminal'):
        m.Workshop(None, w.workspace.parent, w.workspace, engine=Engine(),
                   reserve=False, resume=True, extend_limit=128)
    assert not (w.workspace / 'limit-extension-128.json').exists()


def test_second_extension_refuses_malformed_or_conflicting_history(workshop):
    import json
    w, _, m = workshop
    m.write_once(w.workspace / 'closure.json', {'native_closed': w.close(), 'commands': 0})
    extended = m.Workshop(None, w.workspace.parent, w.workspace, engine=Engine(),
                          reserve=False, resume=True, extend_limit=64)
    m.write_once(w.workspace / 'closure-1.json', {'native_closed': extended.close(), 'commands': 0})
    m.write_once(w.workspace / 'limit-extension-128.json', {
        'schema': 'leaflab.workshop-limit-extension.v2', 'old_limit': 64, 'new_limit': 128,
        'commands_at_extension': 64, 'extended_at': 1,
        'scope': '2026-11-01-counterexample-workshop-closed-maintenance',
        'session_sha256': '0' * 64, 'prior_extension_receipt': 'limit-extension.json',
        'prior_extension_sha256': '0' * 64, 'closure_receipt': 'closure-1.json',
        'closure_sha256': '0' * 64,
    })
    with pytest.raises(ValueError, match='Conflicting|invalid'):
        m.Workshop(None, w.workspace.parent, w.workspace, engine=Engine(), reserve=False, resume=True)


@pytest.mark.parametrize('limit', [16, 65, 129, True, 64.0, 128.0])
def test_extension_refuses_invalid_or_nonclosed_admission(workshop, limit):
    w, _, m = workshop
    m.write_once(w.workspace / 'closure.json', {'native_closed': True, 'commands': 0})
    with pytest.raises(ValueError):
        m.Workshop(None, w.workspace.parent, w.workspace, engine=Engine(), reserve=False, resume=True, extend_limit=limit)
    assert not (w.workspace / 'limit-extension.json').exists()


def test_extension_requires_closed_resume_and_refuses_conflicting_receipt(workshop):
    import json
    w, _, m = workshop
    with pytest.raises(ValueError):
        m.Workshop(None, w.workspace.parent, w.workspace.parent / 'fresh', engine=Engine(), reserve=False, extend_limit=64)
    with pytest.raises(ValueError):
        m.Workshop(None, w.workspace.parent, w.workspace, engine=Engine(), reserve=False, resume=True, extend_limit=64)
    m.write_once(w.workspace / 'closure.json', {'native_closed': True, 'commands': 0})
    resumed = m.Workshop(None, w.workspace.parent, w.workspace, engine=Engine(), reserve=False, resume=True, extend_limit=64)
    m.write_once(w.workspace / 'closure-1.json', {'native_closed': resumed.close(), 'commands': 0})
    receipt = w.workspace / 'limit-extension.json'
    value = json.loads(receipt.read_bytes()); value['new_limit'] = 65
    receipt.write_text(json.dumps(value))
    with pytest.raises(ValueError):
        m.Workshop(None, w.workspace.parent, w.workspace, engine=Engine(), reserve=False, resume=True)


@pytest.mark.parametrize('limit', [0, -1, 65, True, 16.0, '64'])
def test_native_operator_max_jobs_refuses_unbounded_or_ambiguous_values(tmp_path, limit):
    with pytest.raises(ValueError): module().DemoRecognitionService(tmp_path, max_jobs=limit)


def test_native_operator_limit_is_bounded_default_and_never_http_configurable(tmp_path):
    m = module()
    default = m.DemoRecognitionService(tmp_path)
    extended = m.DemoRecognitionService(tmp_path, max_jobs=64)
    assert default._max_jobs == 16 and extended._max_jobs == 64
    encoded = __import__('base64').b64encode(b'generated-not-an-image').decode()
    # Admission is refused before any readiness/model access or worker creation.
    extended.jobs = {str(i): {} for i in range(64)}
    with pytest.raises(m.RequestError) as caught:
        extended.handle('POST', '/api/demo/flower-guides', {}, dict(command_id='f'*32, data_base64=encoded))
    assert caught.value.status == 409
    with pytest.raises(m.RequestError):
        default.handle('POST', '/api/demo/flower-guides', {}, dict(command_id='f'*32, data_base64=encoded, max_jobs=64))


def test_workshop_server_raises_the_bounded_static_burst_backlog_only():
    from http.server import ThreadingHTTPServer
    m = module()
    assert issubclass(m.WorkshopHTTPServer, ThreadingHTTPServer)
    assert ThreadingHTTPServer.request_queue_size < m.WorkshopHTTPServer.request_queue_size == 64
    assert m.WorkshopHTTPServer.daemon_threads is ThreadingHTTPServer.daemon_threads


def test_extended_cumulative_cap_remains_64_even_after_failures(workshop):
    w, _, m = workshop
    m.write_once(w.workspace / 'closure.json', {'native_closed': w.close(), 'commands': 0})
    e = Engine()
    w = m.Workshop(None, w.workspace.parent, w.workspace, engine=e, reserve=False, resume=True, extend_limit=64)
    for index in range(64):
        row = w.submit(command(index + 1, 'crop', [index, 0, index + 32, 32]))
        e.jobs[row['id']].update(status='failed')
        w.state()
    with pytest.raises(m.RequestError, match='64-pair'):
        w.submit(command(65, 'grayscale'))
    assert w.state()['used'] == 64 and w.state()['remaining'] == 0 and e.calls == 64


def test_legacy_receipts_without_new_metadata_field_resume_byte_identically(workshop):
    import json
    w, e, m = workshop
    row = w.submit(command())
    e.jobs[row['id']].update(status='completed', result={'generated_legacy_result': True})
    w.state()
    # Generated fixture representing the pre-extension journal format.
    for suffix in ('.intent.json', '.json'):
        path = w.workspace / (row['id'] + suffix)
        value = json.loads(path.read_bytes()); value.pop('source_metadata_sha256')
        path.write_text(json.dumps(value))
    m.write_once(w.workspace / 'closure.json', {'native_closed': w.close(), 'commands': 1})
    before = {p.name: p.read_bytes() for p in w.workspace.iterdir()}
    fresh = Engine()
    resumed = m.Workshop(None, w.workspace.parent, w.workspace, engine=fresh, reserve=False, resume=True, extend_limit=64)
    assert resumed.state()['remaining'] == 63 and fresh.calls == 0
    assert resumed.get(row['id'])['result'] == {'generated_legacy_result': True}
    assert all((w.workspace / name).read_bytes() == raw for name, raw in before.items())


def test_http_requires_cookie_exact_host_origin_and_preserves_known_id(workshop):
    from http.server import ThreadingHTTPServer
    from http.client import HTTPConnection
    import json, threading
    w, engine, m = workshop
    server = ThreadingHTTPServer(('127.0.0.1', 0), m.handler(w, 'generated-test-cookie'))
    thread = threading.Thread(target=server.serve_forever, daemon=True); thread.start()
    port = server.server_port
    def request(method, path, body=None, **extra):
        conn = HTTPConnection('127.0.0.1', port, timeout=5)
        encoded = json.dumps(body) if body is not None else None
        headers = {'Content-Type': 'application/json', **extra}
        conn.request(method, path, encoded, headers); res = conn.getresponse()
        code, raw = res.status, res.read(); conn.close(); return code, raw
    auth = {'Cookie': 'leaflab_workshop=generated-test-cookie', 'Origin': f'http://127.0.0.1:{port}'}
    try:
        assert request('POST', '/workshop/jobs', command())[0] == 401
        assert request('POST', '/workshop/jobs', command(), **{**auth, 'Origin': 'http://evil.test'})[0] == 403
        assert request('POST', '/workshop/jobs', command(), **{**auth, 'Host': 'evil.test'})[0] == 403
        assert request('POST', '/workshop/jobs', command(), **auth)[0] == 202
        assert request('POST', '/workshop/jobs', command(), **auth)[0] == 202
        assert engine.calls == 1
        assert request('GET', '/workshop/jobs/' + command()['command_id'], **auth)[0] == 200
        assert request('POST', '/workshop/jobs', dict(command(), extra=True), **auth)[0] == 400
        assert request('PUT', '/workshop/jobs', command(), **auth)[0] == 405
        assert request('GET', '/workshop/inputs/../../session.json', **auth)[0] == 404
        code, raw = request('POST', '/workshop/jobs', command(3, 'crop', [0, 0, 10, 10]), **auth)
        refusal = json.loads(raw)
        assert code == 409 and refusal['admission'] == 'not_admitted'
        assert refusal['command_id'] == command(3)['command_id']
    finally:
        server.shutdown(); server.server_close(); thread.join(timeout=2)


def export_response(w, m):
    """Exercise the real authenticated handler with in-memory HTTP I/O, no socket."""
    import json
    from types import SimpleNamespace
    Handler = m.handler(w, 'generated-export-cookie')
    request = Handler.__new__(Handler)
    request.path = '/workshop/export'; request.command = 'GET'
    request.server = SimpleNamespace(server_port=12345)
    request.headers = {'Host': '127.0.0.1:12345', 'Cookie': 'leaflab_workshop=generated-export-cookie'}
    request.wfile = io.BytesIO()
    statuses = []
    request.send_response = statuses.append
    request.send_header = lambda *args: None
    request.end_headers = lambda: None
    request.serve()
    assert statuses == [200]
    return json.loads(request.wfile.getvalue())


def test_export_admission_interleaving_cannot_disagree_on_rows_or_counts(workshop, monkeypatch):
    import threading
    w, e, m = workshop
    first = w.submit(command())
    e.jobs[first['id']].update(status='failed'); w.get(first['id'])
    requested, attempted, admitted = threading.Event(), threading.Event(), threading.Event()
    errors = []
    ready, state = e.flower_guide_readiness, w.state
    def readiness():
        requested.set()
        assert attempted.wait(2), 'Generated admission did not reach the lock'
        return ready()
    def legacy_state_boundary():
        snapshot = state()
        assert admitted.wait(2), 'Legacy state/get boundary did not release the lock'
        return snapshot
    def admit():
        try:
            assert requested.wait(2)
            attempted.set()
            w.submit(command(2, 'cover', [0, 0, 32, 32]))
            admitted.set()
        except Exception as error:
            errors.append(error)
    monkeypatch.setattr(e, 'flower_guide_readiness', readiness)
    monkeypatch.setattr(w, 'state', legacy_state_boundary)
    thread = threading.Thread(target=admit, daemon=True); thread.start()
    try:
        payload = export_response(w, m)
    finally:
        requested.set(); thread.join(timeout=3)
    assert not thread.is_alive() and not errors and admitted.is_set()
    assert len(w.rows) == 2 and e.calls == 2  # admission happened, but not inside the snapshot
    exported = payload['state']
    assert exported['used'] == len(exported['rows']) == len(payload['results']) == 1
    assert exported['remaining'] == exported['limit'] - 1
    assert [r['id'] for r in exported['rows']] == [r['id'] for r in payload['results']] == [first['id']]


def test_export_completion_interleaving_collects_once_not_once_per_get(workshop, monkeypatch):
    import copy
    w, e, m = workshop
    first = w.submit(command())
    original = e.handle
    reads = []
    def finish_between_reads(method, path, query, body):
        value = copy.deepcopy(original(method, path, query, body))
        if method == 'GET':
            reads.append(path)
            if len(reads) == 1:
                e.jobs[first['id']].update(status='completed', result={'generated': [1, 2]})
        return value
    monkeypatch.setattr(e, 'handle', finish_between_reads)
    payload = export_response(w, m)
    assert len(reads) == 1
    assert payload['state']['rows'][0]['status'] == payload['results'][0]['status'] == 'running'
    assert 'result' not in payload['results'][0]
    completed = export_response(w, m)
    assert len(reads) == 2
    assert completed['state']['rows'][0]['status'] == completed['results'][0]['status'] == 'completed'
    assert completed['results'][0]['result'] == {'generated': [1, 2]}
    assert 'result' not in completed['state']['rows'][0]


def test_export_snapshot_is_deeply_detached_and_preserves_schema_scope_and_metadata(workshop):
    import copy
    w, e, _ = workshop
    first = w.submit(command(1, 'keep', [0, 0, 32, 32]))
    e.jobs[first['id']].update(status='completed', result={'generated': [1, 2]})
    ready = {'ready': True, 'models': {'A': {'id': 'generated-model'}}}
    e.flower_guide_readiness = lambda: ready
    payload = w.export_snapshot()
    assert payload['schema'] == 'leaflab.workshop-export.v1'
    assert payload['scope'] == 'Exploratory interventions on reviewed, training-reference or unknown-upload photos; not accuracy, attention or crop truth'
    state, results = payload['state'], payload['results']
    assert state['schema'] == 'leaflab.workshop.v1' and state['used'] == 1
    assert state['limit'] == 16 and state['remaining'] == 15
    assert state['rows'] == [{k: v for k, v in results[0].items() if k != 'result'}]
    assert results[0]['fill_rgb'] == [128, 128, 128] and results[0]['source_sha256'] == first['source_sha256']
    assert state['cases'] == list(w.cases.values()) and state['ready'] == ready
    before = copy.deepcopy(payload)
    w.rows[first['id']]['result']['generated'][0] = 99
    w.rows[first['id']]['request']['bounds'][0] = 10
    w.cases['flowers-74']['image']['sha256'] = 'b' * 64
    ready['models']['A']['id'] = 'changed'
    assert payload == before
    results[0]['request']['bounds'][0] = 12
    assert w.rows[first['id']]['request']['bounds'][0] == 10
