"""Rectangles refer to the EXIF-oriented displayed photograph, not raw storage."""
import math

from PIL import Image, ImageOps

MIN_SIDE = 16


def oriented_rgb(image):
    if not isinstance(image, Image.Image):
        raise ValueError("expected a Pillow image")
    return ImageOps.exif_transpose(image).convert("RGB")


def pixel_box(box, image_size):
    if (not isinstance(box, (list, tuple)) or len(box) != 4
            or any(type(x) not in (int, float) or not math.isfinite(x) for x in box)):
        raise ValueError("box requires four finite numeric coordinates")
    left, top, right, bottom = box
    if not (0 <= left < right <= 1 and 0 <= top < bottom <= 1):
        raise ValueError("box must have positive area inside the image")
    width, height = image_size
    pixels = (math.floor(left * width), math.floor(top * height),
              math.ceil(right * width), math.ceil(bottom * height))
    if pixels[2] - pixels[0] < MIN_SIDE or pixels[3] - pixels[1] < MIN_SIDE:
        raise ValueError("each region must be at least 16 pixels on each side")
    return pixels


def selected_regions(image, concern_box, reference_box=None):
    display = oriented_rgb(image)
    concern = pixel_box(concern_box, display.size)
    reference = None if reference_box is None else pixel_box(reference_box, display.size)
    if reference is not None:
        if (max(concern[0], reference[0]) < min(concern[2], reference[2])
                and max(concern[1], reference[1]) < min(concern[3], reference[3])):
            raise ValueError("concern and reference regions must not overlap")
    return display.crop(concern), None if reference is None else display.crop(reference)
