"""Pure JSON contracts shared by the worker, saved evidence and UI."""
import json
import math
import re

from leaflab.inference.contracts import LABELS, PredictionResult, canonical

SUITE_ID = 'leaf_upload_checks_v1'
VIEW_IDS = ('original', 'encoding_control', 'darker', 'brighter', 'mild_blur')
MODEL_IDS = ('compact', 'dino')
ERRORS = ('invalid_image', 'preparation_failed', 'model_unavailable', 'prediction_failed',
          'identity_changed', 'invalid_output', 'timeout', 'cancelled', 'process_interrupted')


def _require(value):
    if not value:
        raise ValueError('Invalid test bench evidence contract.')


def _text(value, maximum=256):
    return type(value) is str and 0 < len(value) <= maximum and not any(ord(c) < 32 for c in value)


def _sha(value):
    return type(value) is str and re.fullmatch('[0-9a-f]{64}', value) is not None


def _copy(value, maximum):
    try:
        encoded = canonical(value)
        _require(len(encoded.encode()) <= maximum)
        return json.loads(encoded)
    except Exception:
        raise ValueError('Invalid bounded canonical evidence.') from None


def validate_request(value):
    value = _copy(value, 2**20)
    _require(type(value) is dict and set(value) == {'schema_version', 'suite_id', 'kind',
             'parent_run_id', 'title', 'case_id', 'image_ids', 'models'})
    _require(type(value['schema_version']) is int and value['schema_version'] == 1
             and value['suite_id'] == SUITE_ID and value['kind'] in ('specialist', 'qwen')
             and _text(value['title']) and _text(value['case_id']))
    images, models = value['image_ids'], value['models']
    _require(type(images) is list and 1 <= len(images) <= 8 and all(_text(v) for v in images)
             and len(set(images)) == len(images) and type(models) is list and 1 <= len(models) <= 2)
    for model in models:
        _require(type(model) is dict and set(model) == {'model_id', 'identity'}
                 and type(model['identity']) is dict and bool(model['identity']))
    ids = [m['model_id'] for m in models]
    if value['kind'] == 'specialist':
        _require(value['parent_run_id'] is None and ids in [['compact'], ['dino'], ['compact', 'dino']])
    else:
        _require(_text(value['parent_run_id']) and len(images) == 1 and ids == ['qwen'])
    return value


def validate_step(value):
    value = _copy(value, 64 * 1024)
    _require(type(value) is dict and set(value) == {'image_id', 'model_id', 'view_id',
             'status', 'prediction', 'view', 'error', 'elapsed_seconds'})
    _require(_text(value['image_id']) and value['model_id'] in (*MODEL_IDS, 'qwen')
             and value['view_id'] in VIEW_IDS and value['status'] in ('valid', 'failed')
             and type(value['elapsed_seconds']) in (int, float)
             and math.isfinite(value['elapsed_seconds']) and 0 <= value['elapsed_seconds'] <= 300)
    view, prediction = value['view'], value['prediction']
    if view is not None:
        _require(type(view) is dict and set(view) == {'view_id', 'original_sha256', 'encoded_sha256',
                 'rgb_sha256', 'width', 'height', 'parameters', 'pillow_version'}
                 and view['view_id'] == value['view_id']
                 and all(_sha(view[k]) for k in ('original_sha256', 'encoded_sha256', 'rgb_sha256'))
                 and all(type(view[k]) is int and view[k] > 0 for k in ('width', 'height'))
                 and view['width'] * view['height'] <= 20_000_000
                 and type(view['parameters']) is dict and _text(view['pillow_version']))
        expected = {'original': {}, 'encoding_control': {}, 'darker': {'factor': .85},
                    'brighter': {'factor': 1.15}, 'mild_blur': {
                        'radius': min(4.0, max(.25, min(view['width'],view['height'])/384.0))}}[view['view_id']]
        _require(canonical(view['parameters']) == canonical(expected))
        if view['view_id'] == 'original':
            _require(view['encoded_sha256'] == view['original_sha256'])
    if value['status'] == 'valid':
        _require(view is not None and type(prediction) is dict and value['error'] is None)
    else:
        _require(value['error'] in ERRORS)
    if value['model_id'] != 'qwen' and prediction is not None:
        try:
            record = PredictionResult(prediction['model'], prediction['image_sha256'], prediction['status'],
                tuple(prediction['probabilities']) if prediction['probabilities'] is not None else None,
                prediction['predicted_label'], canonical(prediction['identity']) if prediction['identity'] else None,
                prediction['error'])
            _require(record.to_dict() == prediction and prediction['model'] == value['model_id']
                     and view is not None and prediction['image_sha256'] == view['encoded_sha256']
                     and (value['status'] == 'valid') == (prediction['status'] == 'success'))
        except Exception:
            raise ValueError('Invalid specialist prediction binding.') from None
    if value['model_id'] == 'qwen' and prediction is not None:
        from .qwen import classify_output
        expected = classify_output(prediction['raw_text'], original_sha256=prediction['original_sha256'],
            prepared_sha256=prediction['prepared_sha256'], input_tokens=prediction['input_tokens'],
            output_tokens=prediction['output_tokens'], runtime=prediction['runtime'])
        _require(expected == prediction and (value['status'] == 'valid') == (prediction['parse_status'] == 'valid'))
    return value


def validate_binding(step, request, images):
    step = validate_step(step)
    request = validate_request(request)
    image = next((item for item in images if item['image_id'] == step['image_id']), None)
    model = next((item for item in request['models'] if item['model_id'] == step['model_id']), None)
    _require(image is not None and model is not None and step['image_id'] in request['image_ids'])
    if step['view'] is not None:
        _require(step['view']['original_sha256'] == image['original_sha256'])
    prediction = step['prediction']
    if prediction and step['model_id'] != 'qwen' and prediction.get('identity'):
        actual = prediction['identity']
        for key, expected in model['identity'].items():
            _require(actual.get(key, (actual.get('backend') or {}).get(key)) == expected)
    if prediction and step['model_id'] == 'qwen':
        _require(prediction['original_sha256'] == image['original_sha256']
                 and all(prediction.get(key) == expected for key, expected in model['identity'].items()))


def summarize(steps, images, models):
    indexed = {(s['image_id'], s['model_id'], s['view_id']): s for s in steps}

    def label(image, model, view):
        item = indexed.get((image, model, view), {})
        return (item.get('prediction') or {}).get('predicted_label') if item.get('status') == 'valid' else None

    result = {}
    for image in images:
        details = {}
        for model in models:
            original, control = label(image, model, 'original'), label(image, model, 'encoding_control')
            comparisons = [label(image, model, view) for view in VIEW_IDS[2:]]
            valid = [value for value in comparisons if control is not None and value is not None]
            details[model] = dict(encoding_changed=None if original is None or control is None
                                 else original != control, changed=sum(value != control for value in valid),
                                 valid=len(valid), requested=3, unavailable=3-len(valid))
        originals = [label(image, model, 'original') for model in models]
        agreement = originals[0] == originals[1] if len(originals) == 2 and None not in originals else None
        result[image] = dict(models=details, agreement=agreement)
    return result
