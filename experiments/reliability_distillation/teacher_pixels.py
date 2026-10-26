"""Deterministic bound RGB edits, no decoder/source/model/native import.

The NumPy float64 half-pixel bilinear implementation is the versioned pixel
recipe, not a claim of byte parity with Pillow or an uninspected native decoder.
"""
from dataclasses import dataclass, replace
import hashlib
import numpy as np

from leaflab.reliability import native_contracts as n
from leaflab.reliability.contracts import ReliabilityError, identifier

RECIPE = 'visible224-crop56-halfpixel-bilinear-f64-reflect-gauss5-sigma1-rint-v1'
RECIPE_ID = n.canonical_digest(dict(recipe=RECIPE, kernel=5, sigma=1., outside='unchanged',
                                   rgb='uint8', shape=[224, 224, 3], numpy_arithmetic='float64',
                                   numpy_version=np.__version__))
VIEWS = ('original', 'crop', 'target', 'control')


def rgb_digest(data, width, height):
    if (type(data) is not bytes or type(width) is not int or type(height) is not int
            or width != 224 or height != 224 or len(data) != 224 * 224 * 3):
        raise ReliabilityError('bounded RGB224 bytes required')
    return hashlib.sha256(b'RGB:uint8:224:224\0' + data).hexdigest()


@dataclass(frozen=True)
class RGBView:
    sample_id: str
    view: str
    source_sha256: str
    frame_id: str
    geometry_id: str
    recipe_id: str
    width: int
    height: int
    rgb_bytes_sha256: str
    rgb_bytes: bytes

    def __post_init__(self):
        identifier(self.sample_id)
        if type(self.view) is not str or self.view not in VIEWS + ('reference',):
            raise ReliabilityError('invalid RGB view')
        for value in (self.source_sha256, self.frame_id, self.geometry_id, self.recipe_id, self.rgb_bytes_sha256):
            n._hex(value)
        if self.recipe_id != RECIPE_ID or self.rgb_bytes_sha256 != rgb_digest(self.rgb_bytes, self.width, self.height):
            raise ReliabilityError('RGB recipe/byte identity mismatch')

    def metadata(self):
        return {name: getattr(self, name) for name in self.__dataclass_fields__ if name != 'rgb_bytes'}


def _array(value, shape):
    if type(value) is not np.ndarray or value.dtype != np.uint8 or value.shape != shape:
        raise ReliabilityError('fixed uint8 pixel shape required')


def gaussian_blur(rgb):
    _array(rgb, (224, 224, 3))
    kernel = np.exp(-np.arange(-2, 3, dtype=np.float64)**2 / 2.)
    kernel /= kernel.sum()
    horizontal = np.pad(rgb.astype(np.float64), ((0, 0), (2, 2), (0, 0)), mode='reflect')
    horizontal = sum(kernel[i] * horizontal[:, i:i+224] for i in range(5))
    vertical = np.pad(horizontal, ((2, 2), (0, 0), (0, 0)), mode='reflect')
    result = sum(kernel[i] * vertical[i:i+224] for i in range(5))
    return np.clip(np.rint(result), 0, 255).astype(np.uint8)


def resize_crop(rgb):
    _array(rgb, (56, 56, 3))
    coordinates = np.clip((np.arange(224, dtype=np.float64) + .5) / 4 - .5, 0, 55)
    left = np.floor(coordinates).astype(int)
    right = np.minimum(left + 1, 55)
    weight = coordinates - left
    values = rgb.astype(np.float64)
    horizontal = values[:, left] * (1 - weight)[None, :, None] + values[:, right] * weight[None, :, None]
    result = horizontal[left] * (1 - weight)[:, None, None] + horizontal[right] * weight[:, None, None]
    return np.clip(np.rint(result), 0, 255).astype(np.uint8)


def prepare_teacher_views(rgb_bytes, *, frame, observation):
    # Contextual manifest/profile admission occurs in the caller before this seam.
    # Reconstruct internal contracts here; no caller geometry/metadata shortcut.
    if type(frame) is not n.PreparedFrame or type(observation) is not n.ObservationEnvelope:
        raise ReliabilityError('typed prepared field and observation required')
    n.decode_frame(n.to_document(frame))
    observation = replace(observation)
    if frame != observation.frame:
        raise ReliabilityError('pixel frame/observation mismatch')
    rgb_digest(rgb_bytes, 224, 224)
    rgb = np.frombuffer(rgb_bytes, dtype=np.uint8).reshape((224, 224, 3))
    target, control = observation.geometry.target, observation.geometry.control
    x, y, right, bottom = target
    crop = resize_crop(rgb[y:bottom, x:right].copy())
    blurred = gaussian_blur(rgb)
    arrays = [rgb, crop]
    for x, y, right, bottom in (target, control):
        edited = rgb.copy()
        edited[y:bottom, x:right] = blurred[y:bottom, x:right]
        arrays.append(edited)
    result = []
    for name, array in zip(VIEWS, arrays):
        data = array.tobytes()
        result.append(RGBView(frame.sample_id, name, frame.content_sha256,
                               n.canonical_digest(n.to_document(frame)),
                               n.canonical_digest(n.to_document(observation.geometry)), RECIPE_ID,
                               224, 224, rgb_digest(data, 224, 224), data))
    return tuple(result)
