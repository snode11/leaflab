"""Lazy fixed view preparation. Never reads paths, writes images, or imports ML."""
from dataclasses import dataclass
import io

from .contracts import CollectionError, canonical_bytes, require, sha


@dataclass(frozen=True)
class PreparedView:
    data: bytes
    metadata_json: bytes


def prepare_source_views(data, item, *, original_only=False):
    require(type(original_only) is bool, "invalid view preparation mode")
    require(type(data) is bytes and 0 < len(data) <= 8*2**20
            and sha(data) == item.image_sha256, "source image bytes differ")
    try:
        from PIL import Image
        from leaflab.testbench.transforms import prepare_original, prepare_views
        with Image.open(io.BytesIO(data)) as image:
            require(image.format == "JPEG" and image.mode == "RGB" and image.size == (448, 448)
                    and getattr(image, "n_frames", 1) == 1 and image.getexif().get(274, 1) == 1,
                    "canonical source JPEG required")
        prepared = (prepare_original(data),) if original_only else prepare_views(data)
        return tuple(PreparedView(v["data"], canonical_bytes(v["view"])) for v in prepared)
    except (ValueError, OSError):
        raise CollectionError("source view preparation refused") from None
