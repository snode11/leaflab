"""Decode on explicit import only; retain original bytes, strip preview metadata."""
import io
import warnings

from .errors import StorageError, require

MAX_IMAGE = 8 * 1024**2
MAX_PREVIEW = 256 * 1024


def inspect_image(data, make_preview=True):
    require(type(data) is bytes and 0 < len(data) <= MAX_IMAGE,
            'Choose a nonempty JPEG, PNG or WebP up to 8 MiB.', 'invalid_image')
    try:
        from PIL import Image, ImageOps
    except ImportError as exc:
        raise StorageError('Image decoding is unavailable; saved metadata remains accessible.', 'image_runtime_missing') from exc
    try:
        with warnings.catch_warnings():
            warnings.simplefilter('error', Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(data)) as original:
                require(original.format in ('JPEG', 'PNG', 'WEBP')
                        and 0 < original.width * original.height <= 20_000_000
                        and getattr(original, 'n_frames', 1) == 1,
                        'Choose a single JPEG, PNG or WebP up to 20 megapixels.', 'invalid_image')
                media_type = {'JPEG': 'image/jpeg', 'PNG': 'image/png', 'WEBP': 'image/webp'}[original.format]
                original.load()
                width, height = original.size
                if not make_preview:
                    return media_type, width, height, None
                oriented = ImageOps.exif_transpose(original).convert('RGB')
                oriented.thumbnail((512, 512))
                # New pixels-only image prevents inherited EXIF/ICC/comment metadata.
                clean = Image.new('RGB', oriented.size)
                clean.paste(oriented)
                output = io.BytesIO()
                clean.save(output, format='JPEG', quality=75)
                preview = output.getvalue()
                require(len(preview) <= MAX_PREVIEW, 'Preview exceeds its size limit.', 'invalid_image')
                return media_type, width, height, preview
    except StorageError:
        raise
    except Exception as exc:
        raise StorageError('The image could not be decoded safely.', 'invalid_image') from exc
