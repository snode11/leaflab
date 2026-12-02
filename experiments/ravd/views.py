"""Pixel geometry and tensor preprocessing for the aligned and global RAVD views."""
from __future__ import annotations

from operator import index
from pathlib import Path

from PIL import Image, ImageOps
import torch
import torch.nn.functional as F


_MEAN = (0.485, 0.456, 0.406)
_STD = (0.229, 0.224, 0.225)


def preprocessing_id(teacher_size: int) -> str:
    return (
        "ravd-exif-transpose-rgb-uint8/255-float32;overview+row-major-3x3;"
        "origins=0,1/4,1/2;extent=1/2;left,top=floor;right,bottom=ceil;"
        f"direct-square-bilinear-student224-teacher{teacher_size};"
        f"global-bicubic-short{teacher_size}-long=floor-clamp[0,1]-center=round-half-even;"
        f"align_corners=False;antialias=True;mean={_MEAN};std={_STD}"
    )


PREPROCESSING_ID = preprocessing_id(448)


def load_oriented_rgb(path: str | Path) -> Image.Image:
    with Image.open(path) as image:
        return ImageOps.exif_transpose(image).convert("RGB")


def grid_boxes(width: int, height: int) -> list[tuple[int, int, int, int]]:
    """Half-open boxes in oriented source pixels, with the full image first."""
    width, height = index(width), index(height)
    if width <= 0 or height <= 0:
        raise ValueError("image dimensions must be positive")
    return [(0, 0, width, height)] + [
        (x * width // 4, y * height // 4,
         ((x + 2) * width + 3) // 4, ((y + 2) * height + 3) // 4)
        for y in range(3) for x in range(3)
    ]


def to_float_tensor(img: Image.Image) -> torch.Tensor:
    """Convert a Pillow image to float32 RGB in CHW order."""
    if img.mode != "RGB":
        img = img.convert("RGB")
    pixels = torch.frombuffer(bytearray(img.tobytes()), dtype=torch.uint8)
    return pixels.reshape(img.height, img.width, 3).permute(2, 0, 1).float().div_(255)


def direct_view(img_tensor: torch.Tensor, box: tuple[int, int, int, int],
                size: int) -> torch.Tensor:
    """Return the bilinear interpolation of the whole oriented pixel rectangle."""
    left, top, right, bottom = box
    height, width = img_tensor.shape[-2:]
    if not (0 <= left < right <= width and 0 <= top < bottom <= height):
        raise ValueError("box must be a nonempty rectangle inside the image")
    crop = img_tensor[:, top:bottom, left:right]
    return F.interpolate(crop.unsqueeze(0), size=(size, size), mode="bilinear",
                         align_corners=False, antialias=True).squeeze(0)


def teacher_center_crop(img_tensor: torch.Tensor, size: int = 448) -> torch.Tensor:
    """Return the global teacher crop in [0, 1]. Apply normalize before encoding."""
    height, width = img_tensor.shape[-2:]
    short = min(height, width)
    resized_h, resized_w = height * size // short, width * size // short
    resized = F.interpolate(img_tensor.unsqueeze(0), size=(resized_h, resized_w),
                            mode="bicubic", align_corners=False, antialias=True)
    top = round((resized_h - size) / 2.0)
    left = round((resized_w - size) / 2.0)
    return resized.squeeze(0).clamp_(0, 1)[:, top:top + size, left:left + size]


def normalize(x: torch.Tensor) -> torch.Tensor:
    """Normalize RGB channels of a floating tensor with trailing (3, H, W)."""
    mean = x.new_tensor(_MEAN).view(3, 1, 1)
    std = x.new_tensor(_STD).view(3, 1, 1)
    return (x - mean) / std


def _aligned_views(img: Image.Image, size: int) -> torch.Tensor:
    pixels = to_float_tensor(img)
    boxes = grid_boxes(*img.size)
    return normalize(torch.stack([direct_view(pixels, box, size) for box in boxes]))


def student_views(img: Image.Image) -> torch.Tensor:
    """Return ten normalized, aligned views of an oriented Pillow image."""
    return _aligned_views(img, 224)


def teacher_views(img: Image.Image, size: int = 448) -> torch.Tensor:
    """Return ten normalized, aligned views of an oriented Pillow image."""
    return _aligned_views(img, size)
