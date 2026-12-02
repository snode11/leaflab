import json
import threading

import pytest
from PIL import Image

from experiments.leaf_interactive.adapter import ModelAdapter
from experiments.leaf_interactive.session import Session

from tests.leaf_interactive._support import FakePredictor, encoded


def session(predictor=None):
    return Session(ModelAdapter(predictor or FakePredictor()))


def upload(subject):
    return subject.upload(encoded(Image.new('RGB', (101, 81), 'green')))['upload_id']


def test_baseline_immutable_and_focus_is_separate_with_history_export():
    subject = session()
    uid = upload(subject)
    baseline = subject.predict_baseline(uid)
    baseline['result']['scores'][0] = 0
    focus = subject.predict_focus(uid, baseline['event_id'], [.1, .1, .9, .9])
    assert focus['disagreement'] is True
    assert subject.export_record()['baseline']['result']['scores'] == [.7, .2, .1]
    subject.undo(uid)
    history = subject.export_record()
    assert [event['kind'] for event in history['events']] == ['baseline', 'focus', 'undo']
    assert history['active_event_id'] == baseline['event_id']
    assert history['reference_status'] == 'unavailable'
    serialized = json.dumps(history)
    assert not any(x in serialized for x in ('data:image', 'GPSLatitude', 'filename', '/Users/'))


def test_two_focus_attempts_include_failures_and_duplicate_baseline_is_idempotent():
    predictor = FakePredictor()
    subject = session(predictor)
    uid = upload(subject)
    baseline = subject.predict_baseline(uid)
    assert subject.predict_baseline(uid) == baseline
    assert len(predictor.calls) == 1
    with pytest.raises(ValueError):
        subject.predict_focus(uid, baseline['event_id'], [0, 0, 0, 1])
    failed = subject.export_record()['events'][-1]
    assert failed['status'] == 'failed'
    assert failed['box'] == [0, 0, 0, 1]
    focus = subject.predict_focus(uid, failed['event_id'], [0, 0, .5, .5])
    with pytest.raises(ValueError, match='Two'):
        subject.predict_focus(uid, focus['event_id'], [0, 0, .5, .5])
    assert subject.export_record()['focus_attempts'] == 2


def test_stale_parent_and_upload_refused_without_inference():
    predictor = FakePredictor()
    subject = session(predictor)
    uid = upload(subject)
    baseline = subject.predict_baseline(uid)
    subject.predict_focus(uid, baseline['event_id'], [0, 0, .5, .5])
    with pytest.raises(ValueError, match='Stale'):
        subject.predict_focus(uid, baseline['event_id'], [0, 0, .5, .5])
    subject.reset()
    with pytest.raises(ValueError, match='Stale'):
        subject.predict_baseline(uid)
    assert len(predictor.calls) == 2


def test_reset_during_work_discards_late_completion_and_busy_refuses():
    started, release = threading.Event(), threading.Event()
    predictor = FakePredictor()
    original = predictor.predict
    def blocked(*args, **kwargs):
        started.set()
        release.wait(3)
        return original(*args, **kwargs)
    predictor.predict = blocked
    subject = session(predictor)
    uid = upload(subject)
    errors = []
    def work():
        try:
            subject.predict_baseline(uid)
        except ValueError as error:
            errors.append(str(error))
    thread = threading.Thread(target=work)
    thread.start()
    assert started.wait(2)
    with pytest.raises(ValueError, match='Busy'):
        subject.predict_baseline(uid)
    subject.reset()
    release.set()
    thread.join(3)
    assert errors == ['Stale completion discarded.']
    assert subject.export_record()['events'] == []


def test_invalid_upload_then_valid_and_sanitized_runtime_failure():
    predictor = FakePredictor()
    subject = session(predictor)
    with pytest.raises(ValueError):
        subject.upload('invalid')
    uid = upload(subject)
    baseline = subject.predict_baseline(uid)
    def failure(*args, **kwargs):
        raise RuntimeError('/private/secret-file EXIF GPS')
    predictor.predict = failure
    with pytest.raises(ValueError) as error:
        subject.predict_focus(uid, baseline['event_id'], [0, 0, .5, .5])
    assert error.value.__context__ is None
    assert 'secret' not in json.dumps(subject.export_record())


def test_worker_stays_locked_until_atomic_publication():
    subject = session()
    uid = upload(subject)
    acquired, release = threading.Event(), threading.Event()
    original = subject.adapter.predict
    def prediction(*args, **kwargs):
        result = original(*args, **kwargs)
        acquired.set()
        release.wait(3)
        return result
    subject.adapter.predict = prediction
    thread = threading.Thread(target=lambda: subject.predict_baseline(uid))
    thread.start()
    assert acquired.wait(2)
    # Hold publication lock while runtime returns. Worker must remain acquired.
    with subject._lock:
        release.set()
        import time
        time.sleep(.03)
        assert subject._work.locked()
    thread.join(3)
    assert len(subject.export_record()['events']) == 1


def test_references_do_not_change_prediction_and_corrupt_bank_is_visible():
    from experiments.leaf_interactive.references import ReferenceBank
    from tests.leaf_interactive._support import fixtures
    rows, vectors = fixtures()
    bank = ReferenceBank(rows[::-1], vectors, identity={'recipe': 'generated'})
    with_bank = Session(ModelAdapter(FakePredictor()), bank)
    without = session()
    a = with_bank.predict_baseline(upload(with_bank))['result']
    b = without.predict_baseline(upload(without))['result']
    assert a == b
    exposed = with_bank.export_record()
    exposed['references'].clear()
    assert len(with_bank.export_record()['references']) == 4
    bank.query = lambda *args, **kwargs: (_ for _ in ()).throw(ValueError('corrupt private path'))
    uid = upload(with_bank)
    assert with_bank.predict_baseline(uid)['result'] == b
    assert with_bank.export_record()['reference_status'] == 'error'


def test_baseline_rechecked_at_execution_boundary():
    subject = session()
    uid = upload(subject)
    first = subject.predict_baseline(uid)
    assert subject._predict(uid, None, None) == first
    assert len(subject.export_record()['events']) == 1


def test_export_binds_oriented_pixels_crop_and_actual_input_without_pixels():
    import hashlib
    from experiments.leaf_interactive.adapter import crop_image, model_preview
    subject = session()
    image = Image.new('RGB', (101, 81), 'green')
    uid = subject.upload(encoded(image))['upload_id']
    original = {'mode': 'RGB', 'width': 101, 'height': 81,
                'pixel_sha256': hashlib.sha256(image.tobytes()).hexdigest()}
    assert subject.export_record()['oriented_image'] == original
    baseline = subject.predict_baseline(uid)
    assert baseline['oriented_image'] == original
    assert baseline['upload_id'] == uid
    assert baseline['model_input_pixel_sha256'] == hashlib.sha256(model_preview(image).tobytes()).hexdigest()
    focus = subject.predict_focus(uid, baseline['event_id'], [.1, .1, .9, .9])
    cropped = crop_image(image, [.1, .1, .9, .9])
    assert focus['crop_bounds'] == [10, 8, 91, 73]
    assert focus['crop_pixel_sha256'] == hashlib.sha256(cropped.tobytes()).hexdigest()
    assert focus['model_input_pixel_sha256'] == hashlib.sha256(model_preview(cropped).tobytes()).hexdigest()
    assert focus['oriented_image'] == original and focus['upload_id'] == uid
    assert subject.export_record()['baseline'] == baseline
    assert 'data:image' not in json.dumps(subject.export_record())


def test_failed_crop_has_timing_and_no_invented_pixels(monkeypatch):
    from datetime import datetime, timezone
    import experiments.leaf_interactive.session as module
    subject = session()
    uid = upload(subject)
    baseline = subject.predict_baseline(uid)
    ticks = iter([1_000_000_000, 1_250_000_000])
    monkeypatch.setattr(module.time, 'monotonic_ns', lambda: next(ticks))
    with pytest.raises(ValueError):
        subject.predict_focus(uid, baseline['event_id'], [-.1, 0, .8, 1])
    event = subject.export_record()['events'][-1]
    assert event['duration_ms'] == 250.0
    assert datetime.fromisoformat(event['started_at_utc']).utcoffset() == timezone.utc.utcoffset(None)
    assert event['box'] == [-.1, 0, .8, 1]
    assert event['crop_bounds'] is None and event['crop_pixel_sha256'] is None
    assert event['model_input_pixel_sha256'] is None


def test_assistance_flags_survive_undo_but_reset_clears():
    subject = session()
    uid = upload(subject)
    baseline = subject.predict_baseline(uid)
    assert subject.export_record()['user_assisted'] is False
    with pytest.raises(ValueError):
        subject.predict_focus(uid, baseline['event_id'], [0, 0, 0, 0])
    subject.undo(uid)
    record = subject.export_record()
    assert record['user_assisted'] is True
    assert record['not_an_automatic_benchmark_result'] is True
    assert all(event['duration_ms'] >= 0 and event['started_at_utc'] for event in record['events'])
    subject.reset()
    assert subject.export_record()['user_assisted'] is False
    assert subject.export_record()['oriented_image'] is None


def test_references_alone_mark_record_as_assisted():
    from experiments.leaf_interactive.references import ReferenceBank
    from tests.leaf_interactive._support import fixtures
    rows, vectors = fixtures()
    subject = Session(ModelAdapter(FakePredictor()), ReferenceBank(rows, vectors, identity={'recipe': 'test'}))
    subject.predict_baseline(upload(subject))
    record = subject.export_record()
    assert record['focus_attempts'] == 0 and len(record['references']) == 4
    assert record['user_assisted'] is True
    assert record['not_an_automatic_benchmark_result'] is True
