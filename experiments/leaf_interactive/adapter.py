"""Image and predictor boundary, independent of the model implementation."""

import base64
import hashlib
import io
import math
import warnings
from copy import deepcopy

from PIL import Image, ImageOps

LABELS = ('early_blight', 'late_blight', 'leaf_mold')
MAX_IMAGE_BYTES = 8 * 1024 * 1024
MAX_PIXELS = 20_000_000


def decode_image(encoded):
    """Decode an in-memory upload, orient exactly once, discard metadata."""
    result = None
    try:
        if type(encoded) is not str or not encoded or len(encoded) > 4 * ((MAX_IMAGE_BYTES + 2) // 3):
            raise ValueError
        raw = base64.b64decode(encoded, validate=True)
        if not raw or len(raw) > MAX_IMAGE_BYTES:
            raise ValueError
        with warnings.catch_warnings():
            warnings.simplefilter('error', Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(raw)) as source:
                if source.format not in ('JPEG', 'PNG', 'WEBP') or getattr(source, 'n_frames', 1) != 1:
                    raise ValueError
                if min(source.size) < 32 or source.width * source.height > MAX_PIXELS:
                    raise ValueError
                oriented = ImageOps.exif_transpose(source).convert('RGB')
                # A fresh pixel image drops EXIF, filenames and other image info.
                result = Image.frombytes('RGB', oriented.size, oriented.tobytes())
        digest = hashlib.sha256(raw).hexdigest()
    except Exception:
        pass
    if result is None:
        raise ValueError('Use a single JPEG, PNG or WebP image, at most 8 MiB and 20 MP.')
    return result, digest


def crop_image(image, box):
    """Normalized left/top/right/bottom on the already oriented original."""
    if type(box) not in (list, tuple) or len(box) != 4:
        raise ValueError('Choose a nonempty normalized crop.')
    if any(type(x) not in (int, float) or not math.isfinite(x) for x in box):
        raise ValueError('Choose a nonempty normalized crop.')
    left, top, right, bottom = box
    if not (0 <= left < right <= 1 and 0 <= top < bottom <= 1):
        raise ValueError('Choose a nonempty normalized crop.')
    bounds = (math.floor(left * image.width), math.floor(top * image.height),
              math.ceil(right * image.width), math.ceil(bottom * image.height))
    if bounds[2] <= bounds[0] or bounds[3] <= bounds[1]:
        raise ValueError('Crop must contain pixels.')
    return image.crop(bounds)


def model_preview(image):
    """Actual RGB input before the fixed ImageNet tensor normalization."""
    return image.resize((280, 280), Image.Resampling.BICUBIC)


def image_uri(image):
    output = io.BytesIO()
    image.save(output, format='PNG')
    return 'data:image/png;base64,' + base64.b64encode(output.getvalue()).decode('ascii')


class ModelAdapter:
    """Validate the admitted predictor without changing its classification.

    Runtime construction/admission belongs to Member A and the explicit Main
    launcher. There is intentionally no engineering-head bypass here.
    """
    recipe = 'leaf_dino280_v1'
    image_size = 280

    def __init__(self, predictor):
        description = predictor.describe()
        if type(description) is not dict or description.get('engineering_only') is not False:
            raise ValueError('An admitted trained predictor is required.')
        if (description.get('schema_version') != 1 or description.get('labels') != list(LABELS)
                or description.get('device') != 'cpu' or description.get('dtype') != 'float32'):
            raise ValueError('Predictor identity or label order is incompatible.')
        for key in ('model_identity', 'preprocess_identity'):
            if type(description.get(key)) is not dict or description[key].get('schema_version') != 1:
                raise ValueError('Versioned predictor identities required.')
        if description['model_identity'].get('labels') != list(LABELS):
            raise ValueError('Model label order differs.')
        if (description['preprocess_identity'].get('recipe') != self.recipe
                or description['preprocess_identity'].get('image_size') != self.image_size):
            raise ValueError('Model input recipe differs.')
        self._description = deepcopy(description)
        self._predictor = predictor

    def describe(self):
        return deepcopy(self._description)

    def predict(self, image, *, mode='automatic', focus_box=None):
        if mode == 'focus':
            crop_image(image, focus_box)
        elif mode != 'automatic' or focus_box is not None:
            raise ValueError('Invalid prediction mode.')
        result = self._predictor.predict(image, mode=mode, focus_box=focus_box)
        if type(result) is not dict:
            raise ValueError('Invalid predictor response.')
        for key, expected in self._description.items():
            if result.get(key) != expected:
                raise ValueError('Predictor identity changed.')
        scores = result.get('scores')
        if (type(scores) is not list or len(scores) != 3
                or any(type(x) not in (int, float) or not math.isfinite(x) or not 0 <= x <= 1 for x in scores)
                or abs(sum(scores) - 1) > 1e-5):
            raise ValueError('Invalid classifier scores.')
        if result.get('predicted_label') != LABELS[max(range(3), key=scores.__getitem__)]:
            raise ValueError('Prediction does not match score order.')
        timing = result.get('timing_ms')
        if (result.get('mode') != mode or type(timing) not in (int, float)
                or not math.isfinite(timing) or timing < 0):
            raise ValueError('Invalid prediction metadata.')
        # Closed response: do not export arbitrary runtime fields.
        return dict(self.describe(), scores=list(scores), predicted_label=result['predicted_label'],
                    mode=mode, timing_ms=timing)

    def reference_features(self, image):
        return self._predictor.reference_features(image)

    def input_views(self, image):
        preview = model_preview(image)
        return [dict(kind='whole_image', region_id=None, box=[0, 0, 1, 1],
                     width=280, height=280, pixel_sha256=hashlib.sha256(preview.tobytes()).hexdigest(),
                     image_data_url=image_uri(preview))]
