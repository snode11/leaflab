"""Deterministic manual selection masks; no learned segmentation or model calls."""
import base64
import binascii
import hashlib
import io

from PIL import Image, ImageOps

GRID = 256
MASK_BYTES = GRID * GRID // 8
PAINT_KINDS = ('paint_keep', 'paint_hide')
MAX_PAINT_BODY = 16384


def decode_mask(value):
    if type(value) is not str or len(value) != 4 * ((MASK_BYTES + 2) // 3):
        raise ValueError('A canonical 256 by256 manual selection is required')
    try:
        packed = base64.b64decode(value, validate=True)
    except (binascii.Error, ValueError) as error:
        raise ValueError('The manual selection encoding is invalid') from error
    if len(packed) != MASK_BYTES or base64.b64encode(packed).decode() != value:
        raise ValueError('The manual selection is not canonical')
    return Image.frombytes('1', (GRID, GRID), packed).convert('L')


def _expanded(value, width, height):
    if (type(width) is not int or type(height) is not int or min(width, height) <= 0
            or width * height > 20_000_000):
        raise ValueError('Bounded source dimensions are required')
    expanded = decode_mask(value).resize((width, height), Image.Resampling.NEAREST)
    selected = expanded.histogram()[255]
    if not 0 < selected < width * height:
        raise ValueError('Paint a non-empty part of the photograph, not the entire canvas')
    return expanded, selected


def mask_metadata(value, width, height, kind):
    if kind not in PAINT_KINDS:
        raise ValueError('Unknown painted intervention')
    _, selected = _expanded(value, width, height)
    total = width * height
    return dict(mask_shape=[GRID, GRID], mask_sha256=hashlib.sha256(base64.b64decode(value)).hexdigest(),
                selected_pixels=selected, source_pixels=total,
                visible_pixels=selected if kind == 'paint_keep' else total-selected)


def paint_input(raw, kind, value):
    if kind not in PAINT_KINDS:
        raise ValueError('Unknown painted intervention')
    with Image.open(io.BytesIO(raw)) as opened:
        source = ImageOps.exif_transpose(opened).convert('RGB')
    mask, _ = _expanded(value, *source.size)
    grey = Image.new('RGB', source.size, (128,128,128))
    result = Image.composite(source, grey, mask) if kind == 'paint_keep' else Image.composite(grey, source, mask)
    stream = io.BytesIO(); result.save(stream, format='PNG')
    return stream.getvalue()
