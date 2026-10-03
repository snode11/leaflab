import copy

import pytest

from leaflab.app.inspector import InspectorService
from leaflab.storage import StorageError
from test_inspector_records import records, snapshot, view
from test_inspector_evidence import admitted


class Evidence:
    calls = 0
    def snapshot(self):
        self.calls += 1
        assert self.calls == 1, 'Replay must not rebuild current evidence'
        return copy.deepcopy(snapshot())

    def preview_member(self, image_id):
        raise StorageError('Pixels unavailable.', 'not_found')


def test_server_owned_save_replay_and_reopen_without_current_evidence(records):
    evidence = Evidence()
    service = InspectorService(records.store, records.store.root, evidence=evidence, records=records)
    body = dict(command_id='api', title='Report', view=view())
    status, report, _ = service.handle('POST', '/api/inspector/reports', {}, body)
    assert status == 201 and evidence.calls == 1
    assert service.handle('POST', '/api/inspector/reports', {}, body)[1] == report
    assert service.handle('GET', '/api/inspector/reports/'+report['id'], {}, None)[1] == report
    assert service.handle('GET', '/api/inspector/reports/by-command/api', {}, None)[1] == report
    assert service.handle('GET', '/api/inspector/reports/'+report['id']+'/export', {'format': 'json'}, None)[0] == 200


def test_unknown_fields_client_snapshot_and_invalid_export_refuse(records):
    service = InspectorService(records.store, records.store.root, evidence=Evidence(), records=records)
    with pytest.raises((ValueError, StorageError)):
        service.handle('POST', '/api/inspector/reports', {}, dict(command_id='fake', snapshot=snapshot()))
    with pytest.raises((ValueError, StorageError)):
        service.handle('GET', '/api/inspector/comparison', {'limit': '101'}, None)


def test_http_routes_enforce_auth_origin_closed_fields_and_never_enqueue(records):
    import json
    import threading
    from leaflab.app.server import make_server
    from test_app_server import request, login
    server = make_server(records.store, records.store.root)
    server.inspector_service = InspectorService(records.store, records.store.root, evidence=Evidence(), records=records)
    server.controller.submit = lambda *a, **k: pytest.fail('Inspector cannot enqueue inference')
    server.controller.jobs.enqueue = lambda *a, **k: pytest.fail('Inspector cannot enqueue inference')
    thread = threading.Thread(target=server.serve_forever, daemon=True); thread.start()
    try:
        assert request(server, '/api/inspector/comparison')[0] == 401
        cookie = login(server)
        body = dict(command_id='http', view=view())
        assert request(server, '/api/inspector/reports', 'POST', body, cookie=cookie, origin=False)[0] == 403
        status, _, raw = request(server, '/api/inspector/reports', 'POST', body, cookie=cookie)
        assert status == 201
        report = json.loads(raw)
        assert request(server, '/api/inspector/reports/'+report['id'], cookie=cookie)[0] == 200
        assert request(server, '/api/inspector/reports/by-command/missing', cookie=cookie)[0] == 404
        assert request(server, '/api/inspector/reports/'+report['id']+'/export?format=csv', cookie=cookie)[0] == 200
        assert request(server, '/api/inspector/reports/'+report['id']+'/export?format=json&include_images=1', cookie=cookie)[0] == 400
        assert request(server, '/api/inspector/reports?path=/private', cookie=cookie)[0] == 400
        assert request(server, '/api/inspector/preview/'+'f'*32, cookie=cookie)[0] == 404
    finally:
        server.shutdown(); thread.join(); server.server_close()


def test_module_imports_are_model_and_decoder_free():
    import subprocess
    import sys
    code = ('import sys; import leaflab.app.inspector, leaflab.inspector.records, '
            'leaflab.inspector.exports, leaflab.inspector.previews; '
            "assert not {'torch','transformers','PIL','numpy'} & set(sys.modules)")
    subprocess.run([sys.executable, '-B', '-c', code], check=True)


def test_saved_text_and_selected_previews_survive_unavailable_current_pair(records):
    context = view(); context['selected_ids'] = [snapshot()['rows'][0]['image_id']]
    report = records.save('missing-current', snapshot(), view=context)
    class Unavailable:
        def snapshot(self): pytest.fail('Saved report must not read current snapshot')
        def preview_member(self, image_id): raise StorageError('Pixels unavailable.', 'not_found')
    service = InspectorService(records.store, records.store.root, evidence=Unavailable(), records=records)
    for fmt in ('html', 'csv', 'json'):
        assert service.handle('GET', '/api/inspector/reports/'+report['id']+'/export', {'format': fmt}, None)[0] == 200
    html = service.handle('GET', '/api/inspector/reports/'+report['id']+'/export', {'include_images': '1'}, None)[1]
    assert b'preview unavailable' in html and b'data:image' not in html


def test_real_pair_contract_save_replay_export_survives_changed_current_files(admitted, tmp_path):
    from leaflab.storage import Store
    from test_inspector_evidence import BASE
    pair, root = admitted
    store = Store(tmp_path/'real-contract-store', min_free_bytes=0)
    service = InspectorService(store, root, evidence=pair)
    data = service.handle('GET', '/api/inspector/comparison', {}, None)[1]
    assert len(data['rows']) == 940
    settings = view(); settings['selected_ids'] = [data['rows'][0]['image_id']]
    body = dict(command_id='real-contract', view=settings)
    report = service.handle('POST', '/api/inspector/reports', {}, body)[1]
    # Mutate only a generated fixture, never the retained historical authority.
    (root/BASE/'manifest.json').write_bytes(b'changed generated authority')
    with pytest.raises(StorageError): service.handle('GET', '/api/inspector/comparison', {}, None)
    assert service.handle('POST', '/api/inspector/reports', {}, body)[1] == report
    assert service.handle('GET', '/api/inspector/reports/'+report['id'], {}, None)[1] == report
    for fmt in ('json', 'csv', 'html'):
        assert service.handle('GET', '/api/inspector/reports/'+report['id']+'/export', {'format': fmt}, None)[0] == 200
    html = service.handle('GET', '/api/inspector/reports/'+report['id']+'/export', {'include_images': '1'}, None)[1]
    assert b'preview unavailable' in html
