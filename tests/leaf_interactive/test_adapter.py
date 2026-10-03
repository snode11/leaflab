import base64
import io

import pytest
from PIL import Image

from experiments.leaf_interactive.adapter import decode_image, crop_image, model_preview


class FakePredictor:
    """Generated boundary only; not a trained model or performance evidence."""
    def __init__(self, engineering_only=False):
        self.calls = []
        self.engineering_only = engineering_only

    def describe(self):
        return dict(schema_version=1, model_identity=dict(schema_version=1,
                    encoder={'sha256': 'a' * 64}, head={'status': 'trained', 'arm': 'P'},
                    labels=['early_blight', 'late_blight', 'leaf_mold']),
                    preprocess_identity={'schema_version': 1, 'recipe': 'leaf_dino280_v1', 'image_size': 280},
                    labels=['early_blight', 'late_blight', 'leaf_mold'],
                    device='cpu', dtype='float32', engineering_only=self.engineering_only)

    def predict(self, image, *, mode='automatic', focus_box=None):
        self.calls.append((image.size, mode, focus_box))
        scores = [0.7, 0.2, 0.1] if mode == 'automatic' else [0.1, 0.8, 0.1]
        return dict(self.describe(), scores=scores, predicted_label=('early_blight' if mode == 'automatic' else 'late_blight'),
                    mode=mode, timing_ms=1.0)

    def reference_features(self, image):
        return [1.0] + [0.0] * 767


def test_adapter_parity_and_focus_coordinates():
    from experiments.leaf_interactive.adapter import ModelAdapter
    predictor = FakePredictor()
    adapter = ModelAdapter(predictor)
    image = Image.new('RGB', (101, 81))
    box = [.1, .1, .9, .9]
    assert crop_image(image, box).size == (81, 65)
    response = adapter.predict(image, mode='focus', focus_box=box)
    assert response['scores'] == [.1, .8, .1]
    assert predictor.calls == [((101, 81), 'focus', box)]
    assert response['model_identity'] == predictor.describe()['model_identity']


def test_engineering_head_never_offered_as_disease_result():
    from experiments.leaf_interactive.adapter import ModelAdapter
    with pytest.raises(ValueError, match='trained'):
        ModelAdapter(FakePredictor(engineering_only=True))


@pytest.mark.parametrize('field,value', [('scores', [float('nan'), 0, 1]),
    ('scores', [.2, .2, .2]), ('predicted_label', 'healthy'), ('mode', 'wrong'),
    ('model_identity', {}), ('engineering_only', True), ('timing_ms', -1)])
def test_invalid_runtime_result_refused(field, value):
    from experiments.leaf_interactive.adapter import ModelAdapter
    predictor = FakePredictor()
    original = predictor.predict
    predictor.predict = lambda *a, **kw: dict(original(*a, **kw), **{field: value})
    adapter = ModelAdapter(predictor)
    with pytest.raises(ValueError):
        adapter.predict(Image.new('RGB', (50, 50)))


def encoded(image, format='PNG'):
    output = io.BytesIO()
    image.save(output, format=format)
    return base64.b64encode(output.getvalue()).decode('ascii')


def test_decode_rgb_and_exact_crop_preview():
    original = Image.new('RGB', (100, 80), 'green')
    image, digest = decode_image(encoded(original))
    assert image.mode == 'RGB' and image.size == (100, 80)
    assert len(digest) == 64
    crop = crop_image(image, [0.25, 0.25, 0.75, 0.75])
    assert crop.size == (50, 40)
    assert model_preview(crop).size == (280, 280)


@pytest.mark.parametrize('value', ['', 'notbase64', 123, 'a' * (12 * 1024 * 1024)])
def test_decode_rejects_invalid(value):
    with pytest.raises(ValueError):
        decode_image(value)


@pytest.mark.parametrize('box', [[0, 0, 0, 1], [-1, 0, 1, 1], [0, 0, float('nan'), 1], [True, 0, 1, 1]])
def test_crop_refuses_invalid_box(box):
    with pytest.raises(ValueError):
        crop_image(Image.new('RGB', (100, 100)), box)


def test_orientation_once():
    original = Image.new('RGB', (40, 80))
    exif = original.getexif()
    exif[274] = 6
    output = io.BytesIO()
    original.save(output, format='JPEG', exif=exif)
    image, _ = decode_image(base64.b64encode(output.getvalue()).decode())
    assert image.size == (80, 40)
    assert not image.getexif()
