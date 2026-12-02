"""Generated pixels/processes and model doubles only; no retained image or ML load."""
import base64
from contextlib import contextmanager
import copy
import hashlib
import io
import json
import math
import os
import time
from types import SimpleNamespace

import pytest
from PIL import Image, ImageOps

from leaflab.demo import runtime
from leaflab.app.demo import DemoRecognitionService
from leaflab.app.server import RequestError
from test_demo_service import generated_readiness, generated_validate
from test_demo_runtime import FakeTensor, fake_dependencies

REQUEST = 'c' * 32
PATH = '/api/demo/tomato-experiments'


def image_bytes(orientation=None):
    image = Image.new('RGB', (96, 64))
    image.putdata([(x * 2, y * 3, (x + y) % 256) for y in range(64) for x in range(96)])
    stream = io.BytesIO()
    options = {}
    if orientation is not None:
        exif = Image.Exif(); exif[274] = orientation; options['exif'] = exif
    image.save(stream, format='PNG', **options)
    image.close()
    return stream.getvalue()


def diagnostic_predict(root, task, raw, request_id):
    """A picklable child double with a real closed, source-bound result contract."""
    assert task == 'tomato'
    with Image.open(io.BytesIO(raw)) as opened:
        oriented = ImageOps.exif_transpose(opened).convert('RGB')
    try:
        width, height = oriented.size
    finally:
        oriented.close()
    over, detail = [.2, .6, .2], [.4, .4, .2]
    tile = Image.new('RGB', (224, 224), (17, 29, 43))
    stream = io.BytesIO(); tile.save(stream, format='PNG')
    encoded = base64.b64encode(stream.getvalue()).decode()
    rgb_sha = hashlib.sha256(tile.tobytes()).hexdigest(); tile.close()
    return dict(schema='leaflab_demo_prediction_v1', origin='live_inference', request_id=request_id,
        task_id=task, input=dict(sha256=hashlib.sha256(raw).hexdigest(), width=width, height=height),
        prediction=dict(class_id=1, label='late_blight', display_name='Late blight',
                        probabilities=[.3, .5, .2]),
        branches=dict(overview_probabilities=over, detail_probabilities=detail,
            overview_logits=[math.log(x) for x in over], detail_logits=[math.log(x) for x in detail],
            unavailable_reason=None),
        views=[dict(id=f'{request_id}:{i}', index=i, kind='overview' if i == 0 else 'detail',
            bounds=box, width=224, height=224, mime='image/png', data_base64=encoded,
            origin='live_preprocessing', rgb_sha256=rgb_sha)
            for i, box in enumerate(runtime.view_bounds(width, height))],
        model=runtime.assets.model_identity('tomato'),
        runtime=dict(python='3.11.15', torch='2.11.0', device='cpu', dtype='float32', threads=2,
                     worker_pid=os.getpid()),
        timing=dict(total_seconds=.001, scope='Generated double; not a native result'),
        execution=dict(student_forward_calls=1, teacher_forward_calls=0, controller_calls=0),
        uncertainty=dict(status='not_calibrated', score_semantics='uncalibrated_closed_set'),
        limitations=['Generated pixels/model double; no scientific result.'])


def slow_predict(*args):
    time.sleep(20)
    return diagnostic_predict(*args)


def failed_predict(*args):
    raise RuntimeError('/private/test-secret/never-return-this')


def wrong_predict(*args):
    value = diagnostic_predict(*args); value['request_id'] = '0' * 32
    return value


def service(root, predictor=diagnostic_predict, **kwargs):
    return DemoRecognitionService(root, predictor=predictor,
        readiness_provider=generated_readiness, validator=generated_validate, **kwargs)


def body(raw=None, region=None, command=REQUEST):
    return dict(command_id=command, data_base64=base64.b64encode(raw or image_bytes()).decode(), region=region)


def terminal(s, identifier=REQUEST):
    until = time.monotonic() + 8
    while time.monotonic() < until:
        value = s.handle('GET', PATH + '/' + identifier, {}, None)[1]
        if value['status'] in ('completed', 'failed'):
            return value
        time.sleep(.01)
    pytest.fail('Generated experiment worker did not close')


@pytest.mark.parametrize('orientation', [None, 2, 3, 4, 5, 6, 7, 8])
def test_exact_exif_oriented_pixel_slice_and_identity(tmp_path, orientation):
    raw = image_bytes(orientation); region = [3, 5, 43, 45]; seen = []
    def predict(root, task, selected, request_id):
        seen.append(selected)
        return diagnostic_predict(root, task, selected, request_id)
    result = runtime.predict_tomato_experiment(tmp_path, raw, REQUEST, region, predictor=predict)
    assert result['schema'] == 'leaflab_tomato_experiment_v1'
    assert result['origin'] == 'live_inference' and result['request_id'] == REQUEST
    assert result['original']['sha256'] == hashlib.sha256(raw).hexdigest()
    with Image.open(io.BytesIO(raw)) as opened:
        original = ImageOps.exif_transpose(opened).convert('RGB')
    expected = original.crop(region)
    try:
        assert result['original'] == dict(sha256=hashlib.sha256(raw).hexdigest(),
                                           width=original.width, height=original.height)
        selected = base64.b64decode(result['input']['data_base64'])
        assert seen == [selected] and len(seen) == 1
        assert result['input']['sha256'] == hashlib.sha256(selected).hexdigest()
        assert result['input']['mime'] == 'image/png'
        assert result['region'] == region
        with Image.open(io.BytesIO(selected)) as cropped:
            assert cropped.size == (40, 40) and cropped.mode == 'RGB'
            assert cropped.tobytes() == expected.tobytes()
            assert 274 not in cropped.getexif()
        assert result['demo_result']['input'] == dict(sha256=result['input']['sha256'], width=40, height=40)
        runtime.validate_tomato_experiment(result, REQUEST, hashlib.sha256(raw).hexdigest(), region)
    finally:
        expected.close(); original.close()


def test_null_region_preserves_original_encoded_bytes_and_oriented_geometry(tmp_path):
    raw = image_bytes(6)
    value = runtime.predict_tomato_experiment(tmp_path, raw, REQUEST, None, predictor=diagnostic_predict)
    assert value['region'] is None
    assert base64.b64decode(value['input']['data_base64']) == raw
    assert value['input']['sha256'] == value['original']['sha256'] == hashlib.sha256(raw).hexdigest()
    assert (value['input']['width'], value['input']['height']) == (64, 96)
    assert value['demo_result']['execution']['student_forward_calls'] == 1


@pytest.mark.parametrize('region', [[64, 32, 96, 64], [0, 0, 96, 64]])
def test_exclusive_edge_and_full_region_keep_exact_pixels(tmp_path, region):
    raw = image_bytes()
    value = runtime.predict_tomato_experiment(tmp_path, raw, REQUEST, region, predictor=diagnostic_predict)
    with Image.open(io.BytesIO(raw)) as original, Image.open(io.BytesIO(base64.b64decode(value['input']['data_base64']))) as selected:
        expected = original.crop(region)
        try:
            assert selected.size == (region[2] - region[0], region[3] - region[1])
            assert selected.tobytes() == expected.tobytes()
        finally:
            expected.close()


def test_parent_experiment_validation_imports_no_image_decoder_or_ml(tmp_path, monkeypatch):
    import builtins
    raw = image_bytes()
    value = runtime.predict_tomato_experiment(tmp_path, raw, REQUEST, None, predictor=diagnostic_predict)
    original_import = builtins.__import__
    def guarded(name, *args, **kwargs):
        assert name.split('.')[0] not in ('PIL', 'torch', 'torchvision', 'numpy', 'experiments')
        return original_import(name, *args, **kwargs)
    monkeypatch.setattr(builtins, '__import__', guarded)
    runtime.validate_tomato_experiment(value, REQUEST, hashlib.sha256(raw).hexdigest(), None)


@pytest.mark.parametrize('region', [[True, 0, 40, 40], [0., 0, 40, 40], [0, 0, 31, 40],
    [0, 0, 40, 31], [-1, 0, 40, 40], [0, 0, 97, 40], [0, 0, 40, 65], [20, 0, 10, 40],
    [0, 0, 40], {'left': 0}, 'all'])
def test_bad_crop_never_calls_predictor(tmp_path, region):
    def forbidden(*args):
        pytest.fail('Invalid crop reached predictor')
    with pytest.raises(runtime.DemoError):
        runtime.predict_tomato_experiment(tmp_path, image_bytes(), REQUEST, region, predictor=forbidden)


def test_selected_png_and_original_pixel_limits_refuse_before_prediction(tmp_path, monkeypatch):
    monkeypatch.setattr(runtime, 'MAX_PIXELS', 100)
    with pytest.raises(runtime.DemoError):
        runtime.predict_tomato_experiment(tmp_path, image_bytes(), REQUEST, None, predictor=failed_predict)


def test_selected_png_byte_limit_closes_generated_images_before_predictor(tmp_path, monkeypatch):
    raw = image_bytes(); closed = []
    monkeypatch.setattr(runtime, 'MAX_INPUT', len(raw) + 1)
    class Crop:
        width = height = 40
        info = {}
        def save(self, stream, format): stream.write(b'x' * (runtime.MAX_INPUT + 1))
        def close(self): closed.append('crop')
    class Original:
        width = 96; height = 64
        def crop(self, bounds): return Crop()
        def close(self): closed.append('original')
    monkeypatch.setattr(runtime, '_decode', lambda *_: Original())
    with pytest.raises(runtime.DemoError, match='byte bound'):
        runtime.predict_tomato_experiment(tmp_path, raw, REQUEST, [0, 0, 40, 40], predictor=failed_predict)
    assert closed == ['crop', 'original']


@pytest.mark.parametrize('field', ['width', 'height'])
def test_capture_dimensions_are_integer_pixels_not_equal_floats(tmp_path, field):
    raw = image_bytes()
    value = runtime.predict_tomato_experiment(tmp_path, raw, REQUEST, None, predictor=diagnostic_predict)
    value['demo_result']['views'][1][field] = 224.0
    with pytest.raises(runtime.DemoError):
        runtime.validate_tomato_experiment(value, REQUEST, hashlib.sha256(raw).hexdigest(), None)


def test_experiment_result_is_closed_and_bound_to_every_identity(tmp_path):
    raw = image_bytes(); region = [0, 0, 40, 40]
    good = runtime.predict_tomato_experiment(tmp_path, raw, REQUEST, region, predictor=diagnostic_predict)
    changes = [lambda v: v.update(reference_label='late_blight'),
        lambda v: v['original'].update(sha256='0' * 64),
        lambda v: v.update(region=None), lambda v: v['input'].update(sha256='0' * 64),
        lambda v: v['input'].update(data_base64='not base64'),
        lambda v: v['input'].update(width=41), lambda v: v['demo_result'].update(request_id='0' * 32),
        lambda v: v['demo_result']['input'].update(sha256='0' * 64),
        lambda v: v['demo_result']['model'].update(checkpoint_sha256='0' * 64),
        lambda v: v['demo_result']['branches'].update(overview_probabilities=[.8, .1, .1]),
        lambda v: v['demo_result'].update(views=[]),
        lambda v: v['demo_result']['views'][1].update(bounds=[0, 0, 99, 99])]
    for change in changes:
        bad = copy.deepcopy(good); change(bad)
        with pytest.raises(runtime.DemoError):
            runtime.validate_tomato_experiment(bad, REQUEST, hashlib.sha256(raw).hexdigest(), region)


def test_new_route_uses_child_get_is_observation_and_repeats_do_not_rerun(tmp_path):
    s = service(tmp_path); request = body(region=[1, 2, 41, 42])
    try:
        code, queued, _, _ = s.handle('POST', PATH, {}, request)
        assert code == 202 and queued['id'] == REQUEST and queued['task_id'] == 'tomato'
        done = terminal(s)
        assert done['status'] == 'completed', done
        assert done['result']['demo_result']['runtime']['worker_pid'] != os.getpid()
        before = copy.deepcopy(s.jobs)
        assert s.handle('GET', PATH + '/' + REQUEST, {}, None)[1] == done
        assert s.jobs == before
        assert s.handle('POST', PATH, {}, request)[1] == done
        assert set(done) == {'id', 'task_id', 'status', 'result', 'wall_seconds'}
        with pytest.raises(RequestError) as error:
            s.handle('GET', '/api/demo/jobs/' + REQUEST, {}, None)
        assert error.value.status == 404
    finally:
        assert s.shutdown() and s._process is None


@pytest.mark.parametrize('change', [{'region': [False, 0, 40, 40]}, {'region': [0., 0, 40, 40]},
    {'region': [0, 0, 31, 40]}, {'region': []}, {'truth': 'late_blight'}, {'model': '/tmp/model'},
    {'task_id': 'tomato'}, {'command_id': 'not hex'}, {'data_base64': 'eA==\n'}])
def test_closed_route_invalid_request_is_400_without_job_or_child(tmp_path, change):
    s = service(tmp_path)
    try:
        with pytest.raises(RequestError) as error:
            s.handle('POST', PATH, {}, dict(body(), **change))
        assert error.value.status == 400 and not s.jobs and s._process is None
    finally:
        s.shutdown()


def test_changed_box_or_original_or_kind_conflicts_even_after_completion(tmp_path):
    s = service(tmp_path)
    try:
        s.handle('POST', PATH, {}, body()); assert terminal(s)['status'] == 'completed'
        for request in [body(region=[0, 0, 40, 40]), body(raw=image_bytes(6))]:
            with pytest.raises(RequestError) as error:
                s.handle('POST', PATH, {}, request)
            assert error.value.status == 409
        with pytest.raises(RequestError) as error:
            s.handle('POST', '/api/demo/jobs', {}, dict(command_id=REQUEST, task_id='tomato',
                data_base64=body()['data_base64']))
        assert error.value.status == 409
    finally:
        s.shutdown()


@pytest.mark.parametrize('first', ['legacy', 'experiment'])
def test_ordinary_and_experiment_jobs_share_serial_admission_and_shutdown(tmp_path, first):
    s = service(tmp_path, slow_predict)
    ordinary = dict(command_id='d' * 32, task_id='tomato', data_base64=body()['data_base64'])
    try:
        if first == 'legacy':
            s.handle('POST', '/api/demo/jobs', {}, ordinary)
            with pytest.raises(RequestError) as error: s.handle('POST', PATH, {}, body())
        else:
            s.handle('POST', PATH, {}, body())
            with pytest.raises(RequestError) as error: s.handle('POST', '/api/demo/jobs', {}, ordinary)
        assert error.value.status == 409
    finally:
        assert s.shutdown() and s._process is None and not s._active
    if first == 'experiment': assert terminal(s)['status'] == 'failed'
    with pytest.raises(RequestError) as error: s.handle('POST', PATH, {}, body(command='e' * 32))
    assert error.value.status == 503


@pytest.mark.parametrize('predictor', [slow_predict, failed_predict, wrong_predict])
def test_timeout_failure_identity_mismatch_reap_without_retry_or_private_errors(tmp_path, predictor):
    s = service(tmp_path, predictor, worker_timeout=.2 if predictor is slow_predict else 3)
    try:
        s.handle('POST', PATH, {}, body())
        done = terminal(s)
        assert done['status'] == 'failed' and 'result' not in done and s._process is None
        assert 'private' not in json.dumps(done) and 'never-return' not in json.dumps(done)
        assert s.handle('POST', PATH, {}, body())[1] == done
    finally:
        assert s.shutdown()


def test_decoded_out_of_bounds_is_retained_failed_not_another_request(tmp_path):
    s = service(tmp_path)
    try:
        s.handle('POST', PATH, {}, body(region=[0, 0, 97, 40]))
        assert terminal(s)['status'] == 'failed'
        assert list(s.jobs) == [REQUEST]
    finally:
        assert s.shutdown()


def test_experiment_shares_sixteen_job_bound_and_unknown_get_cannot_create(tmp_path):
    s = service(tmp_path)
    try:
        with pytest.raises(RequestError) as error: s.handle('GET', PATH + '/' + REQUEST, {}, None)
        assert error.value.status == 404 and not s.jobs
        for n in range(16): s.jobs[f'{n:032x}'] = dict(id=f'{n:032x}', task_id='tomato', status='failed')
        with pytest.raises(RequestError) as error: s.handle('POST', PATH, {}, body())
        assert error.value.status == 409 and len(s.jobs) == 16 and s._process is None
    finally:
        s.shutdown()


@pytest.mark.parametrize('fault', [None, 'predict_error', 'two_forwards', 'bad_tensor', 'bad_fusion'])
def test_capture_hook_observes_one_forward_and_removes_itself_without_legacy_change(tmp_path, monkeypatch, fault):
    m, document, events, _, torch = fake_dependencies(tmp_path, monkeypatch)
    files = document['tasks']['tomato']['files']
    hooks = []; actual_inputs = FakeTensor(shape=(10, 3, 224, 224))
    class Batch(FakeTensor):
        def __getitem__(self, index):
            assert index == 0
            return actual_inputs
    normalized = Batch(shape=(1, 10, 3, 224, 224))
    over, detail = [.2, .6, .2], [.4, .4, .2]
    outputs = dict(preview_logits=FakeTensor([[math.log(x) for x in over]], (1, 3)),
        detail_logits=FakeTensor([[math.log(x) for x in detail]], (1, 3)),
        fusion_probs=FakeTensor([[.3, .5, .2]], (1, 3)))
    class Model:
        def register_forward_hook(self, fn):
            hooks.append(fn); return SimpleNamespace(remove=lambda: hooks.remove(fn))
    class Backend:
        model = Model()
        identity = dict(checkpoint_sha256=m.assets.CHECKPOINTS['tomato'],
            checkpoint_receipt_sha256=files['receipt']['sha256'], selection_sha256=files['selection']['sha256'],
            source_manifest_sha256=m.assets.SOURCE_SHA['tomato'], arm='cross_source', primary_seed=20260926,
            preprocess_identity=m.assets.TOMATO_RECIPE, device='cpu', dtype='float32')
        def predict_bytes(self, raw):
            events.append('forward')
            if fault == 'predict_error': raise RuntimeError('Generated backend failure')
            if fault == 'bad_tensor': outputs['preview_logits'].shape = (2, 3)
            if fault == 'bad_fusion': outputs['fusion_probs'].values = [[.2, .6, .2]]
            for hook in hooks: hook(self.model, (normalized,), outputs)
            if fault == 'two_forwards':
                events.append('forward')
                for hook in hooks: hook(self.model, (normalized,), outputs)
            return dict(labels=list(m.assets.TOMATO_LABELS), probabilities=[.3, .5, .2], predicted_label='late_blight')
    @contextmanager
    def backend(root): yield Backend()
    def render_views(fake_torch, observed, width, height, request_id):
        assert observed is actual_inputs and observed.shape == (10, 3, 224, 224) and request_id == REQUEST
        events.append('capture')
        views = diagnostic_predict(tmp_path, 'tomato', image_bytes(), request_id)['views']
        for view, bounds in zip(views, m.view_bounds(width, height)): view['bounds'] = bounds
        return views
    monkeypatch.setattr(m, '_tomato_backend', backend)
    monkeypatch.setattr(m, '_render_views', render_views)
    if fault is not None:
        with pytest.raises(m.DemoError): m.predict_demo(tmp_path, 'tomato', b'generated input', REQUEST, capture_tomato=True)
        assert not hooks and torch.threads == 7 and torch.determinism is False and 'capture' not in events
        return
    value = m.predict_demo(tmp_path, 'tomato', b'generated input', REQUEST, capture_tomato=True)
    assert events.count('forward') == 1 and events.count('capture') == 1 and not hooks
    assert value['branches']['overview_logits'] == [math.log(x) for x in over]
    assert value['branches']['detail_probabilities'] == pytest.approx(detail)
    assert len(value['views']) == 10 and value['branches']['unavailable_reason'] is None
    assert torch.threads == 7
    events.clear()
    legacy = m.predict_demo(tmp_path, 'tomato', b'generated input', REQUEST)
    assert events.count('forward') == 1 and 'capture' not in events and not hooks
    assert legacy['views'] == [] and legacy['branches']['overview_probabilities'] is None


def test_experiment_routes_reuse_existing_auth_without_native_calls(tmp_path):
    from test_app_server import running, request, login
    from test_demo_http import GeneratedDemo
    with running(tmp_path) as (server, _):
        fake = GeneratedDemo(); server.demo_service = fake
        assert request(server, PATH)[0] == 401
        cookie = login(server)
        assert request(server, PATH, 'POST', body(), cookie=cookie)[0] == 200
        assert fake.calls[-1][1] == PATH
        assert request(server, PATH, 'POST', body(), cookie=cookie, origin=False)[0] == 403
