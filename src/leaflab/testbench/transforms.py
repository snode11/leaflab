"""Fixed pixels-only views with distinct encoded and decoded identities."""
import hashlib
import io

from leaflab.evidence.robustness import _decode_preview
from leaflab.inference.contracts import bounded_bytes, canonical


def _prepared(image, encoded, original_sha, name, parameters):
    from PIL import __version__
    return dict(data=encoded, view=dict(
        view_id=name, original_sha256=original_sha,
        encoded_sha256=hashlib.sha256(encoded).hexdigest(),
        rgb_sha256=hashlib.sha256(image.tobytes()).hexdigest(),
        width=image.width, height=image.height, parameters=parameters,
        pillow_version=__version__))


def prepare_original(data):
    """Authenticate original metadata without preparing unrelated specialist views."""
    image=_decode_preview(data)
    return _prepared(image,data,hashlib.sha256(data).hexdigest(),'original',{})


def prepare_views(data):
    from PIL import Image, ImageEnhance, ImageFilter
    image = _decode_preview(data)
    original_sha = hashlib.sha256(data).hexdigest()
    radius = min(4.0, max(.25, min(image.size) / 384.0))
    recipes = [('original', image, {}), ('encoding_control', image, {}),
               ('darker', ImageEnhance.Brightness(image).enhance(.85), {'factor': .85}),
               ('brighter', ImageEnhance.Brightness(image).enhance(1.15), {'factor': 1.15}),
               ('mild_blur', image.filter(ImageFilter.GaussianBlur(radius)), {'radius': radius})]
    result = []
    for name, pixels, parameters in recipes:
        clean = Image.frombytes('RGB', pixels.size, pixels.tobytes())
        encoded = data
        if name != 'original':
            stream = io.BytesIO()
            clean.save(stream, format='PNG')
            encoded = stream.getvalue()
        if not bounded_bytes(encoded):
            raise ValueError('Prepared view exceeds 8 MiB; no resizing permitted.')
        result.append(_prepared(clean,encoded,original_sha,name,parameters))
    if result[0]['view']['rgb_sha256'] != result[1]['view']['rgb_sha256']:
        raise ValueError('Encoding control changed pixels.')
    return result


def preview_view(data, recorded_view):
    """Thumbnail only; reject a recipe/runtime which cannot reproduce the evidence."""
    from PIL import Image
    items = [prepare_original(data)] if recorded_view.get('view_id')=='original' else prepare_views(data)
    item = next((v for v in items if v['view']['view_id'] == recorded_view.get('view_id')), None)
    if item is None or canonical(item['view']) != canonical(recorded_view):
        raise ValueError('Recorded view cannot be reproduced.')
    image = _decode_preview(item['data'])
    image.thumbnail((512, 512), Image.Resampling.LANCZOS)
    clean = Image.frombytes('RGB', image.size, image.tobytes())
    stream = io.BytesIO()
    clean.save(stream, format='JPEG', quality=75)
    result = stream.getvalue()
    if len(result) > 256 * 1024:
        raise ValueError('Preview exceeds 256 KiB.')
    return result
