from pathlib import Path
import pytest
from leaflab.storage import StorageError
from leaflab.descriptions.runtime import execute_description_job, run_description_worker
from test_descriptions_records import setup_records, fake_result
from test_app_storage import image_bytes


def test_one_call_no_implicit_completion(tmp_path, monkeypatch):
    records, _, job = setup_records(tmp_path)
    calls = []
    def captioner(data, *, legacy_root):
        calls.append((data, legacy_root))
        return fake_result(records.snapshot(job['id']))
    from leaflab.inference import PredictionSession
    monkeypatch.setattr(PredictionSession, '__init__', lambda *a, **k: pytest.fail('classifier'))
    execute_description_job(records, tmp_path, job['id'], captioner=captioner)
    assert calls == [(image_bytes(), Path(tmp_path))]
    assert records.get(job['id'])['result'] is None
    with pytest.raises(StorageError):
        execute_description_job(records, tmp_path, job['id'], captioner=captioner)
    assert len(calls) == 1
    assert records.finish_after_reap(job['id'], 'completed')['result']['text'] == ' A cup.\n'


def test_error_sanitized_and_private_until_reap(tmp_path):
    records, _, job = setup_records(tmp_path)
    def bad(*a, **k): raise ValueError('/private/photo.jpg SECRET')
    execute_description_job(records, tmp_path, job['id'], captioner=bad)
    assert records.get(job['id'])['error'] is None
    done = records.finish_after_reap(job['id'], 'failed', 'runtime_failure')
    assert done['error'] == 'runtime_failure' and 'SECRET' not in str(done)
    assert b'SECRET' not in records.store.db_path.read_bytes()


def test_changed_producer_never_calls_captioner(tmp_path, monkeypatch):
    records, _, job = setup_records(tmp_path)
    from leaflab.descriptions import runtime
    monkeypatch.setattr(runtime, 'current_profile', lambda: {})
    execute_description_job(records, tmp_path, job['id'],
                            captioner=lambda *a, **k: pytest.fail('called'))
    done = records.finish_after_reap(job['id'], 'failed', 'identity_changed')
    assert done['error'] == 'identity_changed'


def test_worker_boundary_has_only_fixed_error(tmp_path, monkeypatch, capsys):
    from leaflab.descriptions import runtime
    def bad(*a, **k): raise ValueError('/secret/photo')
    monkeypatch.setattr(runtime, 'execute_description_job', bad)
    with pytest.raises(SystemExit) as error:
        run_description_worker(tmp_path/'w', 2*1024**3, 0, tmp_path, '0'*32)
    assert error.value.code == 1
    assert capsys.readouterr().err == 'description_worker_failed\n'
