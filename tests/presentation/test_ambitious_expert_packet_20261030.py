"""Generated packet/routing checks only. No models, real inference or assets."""
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import zipfile

import pytest

ROOT = Path(__file__).resolve().parents[2]
BRIEF = ROOT / 'docs/expert_demo_handoff/2026-10-30-ambitious'


def load(name):
    path = BRIEF / (name + '.py')
    assert path.is_file(), 'The safe portable packet implementation is not present yet'
    sys.path.insert(0, str(BRIEF))
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def packet(tmp_path):
    rows = {'START_HERE.html': b'<h1>Reference only</h1>',
            'preview/presenter/index.html': b'current saved entry',
            'preview/presenter/app.js': b'export const reference=true;',
            'preview/full-index.html': b'full retained tools',
            'preview/contact/index.html': b'research evidence',
            'replay/ready.json': b'{"ready":false}',
            'replay/teaching/b-a-correction.json': json.dumps({'records': [
                {'seed': 17, 'id': 'one'}, {'seed': 29, 'id': 'two'}]}).encode()}
    mapping = {'api': {'/api/demo/flower-guides/readiness': {
        'file': 'replay/ready.json', 'status': 200, 'content_type': 'application/json'}}}
    rows['preview/MAP.json'] = json.dumps(mapping).encode()
    for name, raw in rows.items():
        file = tmp_path / name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(raw)
    manifest = {'files': [{'path': n, 'bytes': len(b), 'sha256': hashlib.sha256(b).hexdigest()}
                          for n, b in rows.items()], 'payload_bytes': sum(map(len, rows.values()))}
    (tmp_path / 'MANIFEST.json').write_text(json.dumps(manifest))
    return rows, manifest


def test_current_and_full_entries_share_pinned_source_without_model_commands(tmp_path):
    api = load('RUN_REVIEW')
    packet(tmp_path)
    p = api.Packet(root=tmp_path)
    assert api.resolve(p, '/presenter/')[2] == b'current saved entry'
    assert api.resolve(p, '/full/')[2] == b'full retained tools'
    assert api.resolve(p, '/full/app.js')[2] == api.resolve(p, '/presenter/app.js')[2]
    assert api.resolve(p, '/contact/')[2] == b'research evidence'
    status, _, body = api.resolve(p, '/api/demo/flower-guides/readiness')
    assert status == 200 and json.loads(body)['ready'] is False
    assert api.resolve(p, '/api/demo/jobs/not-in-packet')[0] == 503


@pytest.mark.parametrize('method', ['POST', 'PUT', 'DELETE', 'PATCH', 'OPTIONS'])
def test_all_mutations_are_refused(tmp_path, method):
    api = load('RUN_REVIEW')
    packet(tmp_path)
    assert api.resolve(api.Packet(root=tmp_path), '/api/demo/jobs', method=method)[0] == 405


@pytest.mark.parametrize('url', ['/../secret', '/%2e%2e/secret', '/a\\b', '/%2f%2fsecret'])
def test_unsafe_paths_and_nonloopback_hosts_refuse(tmp_path, url):
    api = load('RUN_REVIEW')
    packet(tmp_path)
    p = api.Packet(root=tmp_path)
    assert api.resolve(p, url)[0] == 400
    assert api.resolve(p, '/', host='example.com')[0] == 403


def test_changed_member_and_strict_json_refuse(tmp_path):
    api = load('RUN_REVIEW')
    packet(tmp_path)
    p = api.Packet(root=tmp_path)
    (tmp_path / 'preview/presenter/app.js').write_bytes(b'changed')
    assert api.resolve(p, '/presenter/app.js')[0] == 400
    for raw in ['{"a":1,"a":2}', '{"x":NaN}']:
        with pytest.raises(ValueError):
            api.strict(raw)


def test_teaching_filters_do_not_invent_rows_and_unknown_options_refuse(tmp_path):
    api = load('RUN_REVIEW')
    packet(tmp_path)
    p = api.Packet(root=tmp_path)
    status, _, raw = api.resolve(p, '/api/teaching-cases?contrast=b-a&seed=29')
    assert status == 200 and json.loads(raw)['records'] == [{'seed': 29, 'id': 'two'}]
    assert api.resolve(p, '/api/teaching-cases?contrast=unknown')[0] == 400
    assert api.resolve(p, '/api/teaching-cases?extra=1')[0] == 400


def test_zip_reads_without_expansion_and_manifest_covers_every_member(tmp_path):
    api = load('RUN_REVIEW')
    verify = load('VERIFY_PACKAGE')
    rows, manifest = packet(tmp_path)
    archive = tmp_path / 'generated.zip'
    with zipfile.ZipFile(archive, 'x') as z:
        for name, raw in rows.items():
            z.writestr(api.NAME + '/' + name, raw)
        z.writestr(api.NAME + '/MANIFEST.json', json.dumps(manifest))
    p = api.Packet(archive=archive)
    assert api.resolve(p, '/presenter/')[0] == 200
    p.close()
    assert verify.verify(archive)['payload_files'] == len(rows)
    with zipfile.ZipFile(archive, 'a') as z:
        z.writestr(api.NAME + '/unlisted.txt', 'refuse this')
    with pytest.raises(ValueError):
        verify.verify(archive)


def test_commission_is_ambitious_not_one_click_or_a_five_minute_ceiling():
    text = '\n'.join(p.read_text() for p in sorted(BRIEF.glob('0*.md')))
    for phrase in ['10–12', 'after the first result', 'five-minute cut',
                   'Flowers-led', 'Tomato-led', 'new tools', 'training',
                   'not authority', 'artificial', 'not an approved concept']:
        assert phrase.lower() in text.lower(), phrase


def test_builder_refuses_bulk_private_payloads_and_deduplicates_shared_blobs(tmp_path):
    path = ROOT / 'tools/packaging/package_ambitious_demo_expert_20261030.py'
    assert path.is_file(), 'The bounded direct-to-ZIP builder is not present yet'
    spec = importlib.util.spec_from_file_location('ambitious_builder', path)
    api = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(api)
    p = api.Payload()
    assert p.add('a.txt', b'known', 'unit') == 'a.txt'
    assert p.shared('b.txt', b'known', 'unit') == 'a.txt'
    assert len(p.rows) == 1
    for name in ['weights.pt', '.env', 'nested/.ssh/key', '../escape.txt', 'nested/file.zip']:
        with pytest.raises(ValueError):
            p.add(name, b'not allowed', 'unit')
    with pytest.raises(ValueError):
        p.add('a.txt', b'changed', 'unit')
    same = tmp_path / 'source.txt'
    same.write_bytes(b'known')
    assert p.file('a.txt', same, 'confirmed existing source') == 'a.txt'
    same.write_bytes(b'changed')
    with pytest.raises(ValueError):
        p.file('a.txt', same, 'conflicting source')


def test_long_demo_completion_requires_operated_proof_and_prototype_permission_is_bounded():
    text = (BRIEF / '07_DELIVERABLES_AND_ACCEPTANCE.md').read_text()
    for phrase in ['concept/prototype demonstrated', 'full functional demonstration completed',
                   'operated timing', 'local non-model', 'cannot alone']:
        assert phrase in text, phrase
    assert 'No execution,' not in text


def test_latest_brief_does_not_limit_creativity_to_current_features_models_or_two_tasks():
    text = (BRIEF / '08_CREATIVE_FREEDOM.md').read_text()
    for phrase in ['completely new', 'not\nmandatory', 'model architecture',
                   'not a requirement', '10–12', 'after the first result']:
        assert phrase in text, phrase
    short = (BRIEF / '00_SEND_TO_EXPERT.md').read_text()
    assert '08_CREATIVE_FREEDOM.md' in short


def test_route_rebinding_reuses_exact_bytes_and_rejects_recovery_substitution():
    path = ROOT / 'tools/packaging/package_ambitious_demo_expert_20261030.py'
    spec = importlib.util.spec_from_file_location('ambitious_bindings', path)
    api = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(api)
    assert hasattr(api, 'bind_routes'), 'Missing exact-hash route rebinding'
    raw = b'{"saved":true}'
    row = dict(file='missing-response.json', bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest(), status=200)
    p = api.Payload()
    p.add('canonical.json', raw, 'unit')
    bound = api.bind_routes(p, {'/api/a': row}, lambda _: (_ for _ in ()).throw(AssertionError('Must reuse')))
    assert bound['/api/a']['file'] == 'canonical.json'
    q = api.Payload()
    assert api.bind_routes(q, {'/api/a': row}, lambda _: raw)['/api/a']['file'] in q.rows
    with pytest.raises(ValueError):
        api.bind_routes(api.Payload(), {'/api/a': row}, lambda _: b'other bytes')
