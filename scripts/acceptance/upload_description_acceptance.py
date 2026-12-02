"""One approved geometry-photo generation through authenticated loopback HTTP.

No retry, extra model, download or original dataset pixels. Tokens stay in memory.
This checks integration and worker cleanup, not description accuracy.
"""
import argparse
import base64
import hashlib
import http.client
import json
from pathlib import Path
import signal
import threading
import time

from leaflab.storage import Store
from leaflab.app.evidence import EvidenceController
from leaflab.app.server import make_server
from leaflab.descriptions.contracts import current_profile
from leaflab.descriptions.records import DescriptionRecords


def write_image(path):
    from PIL import Image, ImageDraw
    image = Image.new('RGB', (256, 256), 'white')
    draw = ImageDraw.Draw(image)
    draw.rectangle((24, 32, 112, 200), fill='blue')
    draw.ellipse((140, 76, 224, 160), fill='red')
    with path.open('xb') as stream:
        image.save(stream, format='PNG')


def save(path, value):
    raw = json.dumps(value, sort_keys=True, indent=2, allow_nan=False).encode()
    if len(raw) > 1024**2:
        raise ValueError('receipt_size')
    with path.open('xb') as stream:
        stream.write(raw)


def final_receipt(receipt, *, retained_bytes, elapsed, cleanup_verified):
    value = dict(receipt, elapsed_seconds=elapsed, cleanup_verified=cleanup_verified,
                 retained_bytes_before_receipt=retained_bytes, aggregate_retained_bytes=0)
    if not cleanup_verified:
        value.update(status='failed', error='cleanup_unconfirmed')
    if elapsed > 420:
        value.update(status='failed', error='acceptance_deadline')
    # The byte count is itself encoded. Iterate until the encoded length is stable.
    for _ in range(8):
        raw = json.dumps(value, sort_keys=True, indent=2, allow_nan=False).encode()
        total = retained_bytes+len(raw)
        if total > 8*1024**2:
            value.update(status='failed', error='evidence_bound')
        if value['aggregate_retained_bytes'] == total:
            return value, raw
        value['aggregate_retained_bytes'] = total
    raise ValueError('receipt_size_did_not_stabilize')


def run(args):
    started = time.monotonic()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False, mode=0o700)
    receipt = dict(schema_version=1, kind='upload_description_integration',
                   status='failed', error='not_completed', generations_submitted=0,
                   accuracy_evaluation=False, total_bound_seconds=420,
                   worker_bound_seconds=300)
    server = thread = controller = None
    job_id = None
    def deadline(*_):
        raise TimeoutError('acceptance_deadline')
    previous_alarm = signal.signal(signal.SIGALRM, deadline)
    signal.alarm(410)  # Leave ten seconds of the total bound for owned cleanup/receipt.
    try:
        fixture = output/'geometry.png'
        write_image(fixture)
        data = fixture.read_bytes()
        receipt['fixture_sha256'] = hashlib.sha256(data).hexdigest()
        receipt['fixture_bytes'] = len(data)
        store = Store(output/'workspace')
        controller = EvidenceController(store, args.legacy_root)
        close_aux = controller._close_aux
        exits = []
        def observe_close():
            child = controller._lens_process
            if controller._lens_kind == 'descriptions':
                exits.append(dict(pid=child.pid, exitcode=child.exitcode,
                                  alive=child.is_alive(), joined=True))
            close_aux()
        controller._close_aux = observe_close  # Observe only; no model/runtime override.
        server = make_server(store, args.legacy_root, controller=controller, port=0)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        controller.start()
        cookie = None
        def request(path, body=None):
            connection = http.client.HTTPConnection('127.0.0.1', server.server_port, timeout=5)
            headers = {'Origin':f'http://127.0.0.1:{server.server_port}'}
            if cookie:
                headers['Cookie'] = cookie
            encoded = None
            if body is not None:
                encoded = json.dumps(body)
                headers['Content-Type'] = 'application/json'
            try:
                connection.request('GET' if body is None else 'POST', path, encoded, headers)
                response = connection.getresponse()
                raw = response.read(1024**2+1)
                if len(raw) > 1024**2:
                    raise ValueError('response_bound')
                value = json.loads(raw)
                if response.status not in (200,201):
                    raise ValueError('http_refused_'+str(response.status))
                return value, response.getheader('Set-Cookie')
            finally:
                connection.close()
        _, session = request('/api/session', {'token':server.session_token})
        cookie = session.split(';')[0]
        ready = request('/api/descriptions/readiness')[0]['readiness']
        receipt['readiness_before'] = ready
        if not ready['can_describe'] or ready['worker_busy']:
            raise ValueError('runtime_unavailable')
        image = request('/api/descriptions/import', dict(command_id='acceptance-image',
            data_base64=base64.b64encode(data).decode()))[0]['image']
        assert image['input_sha256'] == receipt['fixture_sha256']
        receipt['generations_submitted'] = 1
        job = request('/api/descriptions/jobs', dict(command_id='acceptance-description',
            image_id=image['image_id']))[0]['job']
        job_id = job['id']
        expected_profile = current_profile()
        assert job['profile'] == expected_profile
        while job['status'] in ('queued','running'):
            if time.monotonic()-started >= 380:
                raise TimeoutError('acceptance_deadline')
            time.sleep(.5)
            job = request('/api/descriptions/jobs/'+job_id)[0]['job']
        receipt['terminal_status'] = job['status']
        receipt['job_id'] = job_id
        receipt['image'] = image
        receipt['worker_exits'] = exits
        assert job['status'] == 'completed', job['status']
        assert job['result']['input_sha256'] == image['input_sha256']
        assert job['result']['text'].strip()
        assert job['profile'] == expected_profile
        assert len(exits) == 1 and exits[0]['exitcode'] == 0 and not exits[0]['alive']
        assert controller._lens_process is None
        receipt['reserved_bytes_after'] = store.health()['reserved_bytes']
        assert receipt['reserved_bytes_after'] == 0
        reopened = request('/api/descriptions/jobs/'+job_id)[0]['job']
        assert reopened == job
        assert request('/api/descriptions/jobs?offset=0&limit=20')[0]['total'] == 1
        archive = store.backup()
        receipt['backup_verification'] = store.verify_backup(archive)
        store.restore_backup(archive, output/'restored')
        restored = DescriptionRecords(Store(output/'restored'))
        assert restored.get(job_id) == job
        assert restored.read_original(image['image_id']) == data
        assert len(exits) == 1  # Saved reads/restore have no second generation.
        save(output/'saved_job.json', job)
        receipt.update(status='passed', error=None, saved_reopen=True,
                       fresh_restore=True, worker_reaped=True)
    except Exception as error:
        # Closed diagnostic classification: no exception text, request or credentials.
        receipt['error'] = 'acceptance_deadline' if isinstance(error,TimeoutError) else 'integration_check_failed'
        if controller is not None and job_id:
            try:
                receipt['terminal_status'] = controller._description_records.get(job_id)['status']
            except Exception:
                pass
    finally:
        # The absolute allowance remains active through cleanup and receipt writing.
        remaining = 420-(time.monotonic()-started)
        signal.setitimer(signal.ITIMER_REAL, max(.001,remaining))
        cleanup_verified = False
        try:
            if controller is not None:
                controller.shutdown('cancel')
            if server is not None:
                server.shutdown()
                server.server_close()
            if thread is not None:
                thread.join(timeout=min(3,max(0,420-(time.monotonic()-started))))
            cleanup_verified = ((thread is None or not thread.is_alive()) and
                (controller is None or (controller._lens_process is None and
                 controller._process is None and
                 (controller._thread is None or not controller._thread.is_alive()))))
        except Exception:
            receipt.update(status='failed', error='cleanup_unconfirmed')
        retained = sum(p.stat().st_size for p in output.rglob('*') if p.is_file())
        receipt, raw = final_receipt(receipt, retained_bytes=retained,
            elapsed=time.monotonic()-started, cleanup_verified=cleanup_verified)
        with (output/'acceptance.json').open('xb') as stream:
            stream.write(raw)
        # A pass requires the final write, not just work/cleanup, within the allowance.
        if time.monotonic()-started > 420:
            receipt, raw = final_receipt(receipt, retained_bytes=retained,
                elapsed=time.monotonic()-started, cleanup_verified=cleanup_verified)
            with (output/'acceptance.json').open('wb') as stream:
                stream.write(raw)
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, previous_alarm)
    print(json.dumps({k:receipt[k] for k in ('status','error','generations_submitted','elapsed_seconds')}))
    return 0 if receipt['status'] == 'passed' else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--legacy-root', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    return run(parser.parse_args())


if __name__ == '__main__':
    raise SystemExit(main())
