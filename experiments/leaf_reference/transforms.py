"""Five matched controls; no healthy-tissue or camera-invariance claim.

Relative statistics use native reference pixels, before resizing. Values remain
clipped to [-5,5]; RGB controls use pinned ImageNet channel normalization.
No hidden raw branch/geometric side input.
These initial engineering constants must be locked before the scientific screen.
"""
import numpy as np
from PIL import Image

from .regions import selected_regions

MODES = ("raw_crop", "gray_world", "raw_pair", "rgb_relative", "log_relative")


def transform_config():
    return {"schema_version": 2, "rgb_mad_floor": 0.02, "log_mad_floor": 0.05,
            "rgb_mean": [0.485, 0.456, 0.406], "rgb_std": [0.229, 0.224, 0.225],
            "rgb_normalized_modes": ["raw_crop", "gray_world", "raw_pair"],
            "log_epsilon": 1e-6, "clip": 5.0, "min_region_side": 16,
            "orientation": "exif_transpose_rgb", "resize": "bilinear",
            "gray_world": "concern_channel_mean", "relative_stats": "native_reference_median_mad",
            "luminance_weights": [0.2126, 0.7152, 0.0722], "geometry_side_channel": False}


def _rgb(image):
    return np.asarray(image, dtype=np.float64) / 255.0


def _log_channels(rgb):
    eps = transform_config()["log_epsilon"]
    return np.stack((np.log((rgb[..., 0] + eps) / (rgb[..., 1] + eps)),
                     np.log((rgb[..., 2] + eps) / (rgb[..., 1] + eps)),
                     np.log(rgb @ np.array([.2126, .7152, .0722]) + eps)), axis=-1)


def _resize_float(value, size):
    return np.stack([np.asarray(Image.fromarray(value[..., i].astype(np.float32)).resize(
        (size, size), Image.Resampling.BILINEAR)) for i in range(value.shape[2])])


def prepare_inputs(image, concern_box, reference_box, mode, size=224):
    if mode not in MODES or type(size) is not int or not 32 <= size <= 1024:
        raise ValueError("invalid mode or input size (32..1024)")
    concern, reference = selected_regions(image, concern_box, reference_box)
    if mode in ("raw_pair", "rgb_relative", "log_relative") and reference is None:
        raise ValueError("this mode requires a comparison region")
    rgb = _rgb(concern)
    if mode == "raw_crop":
        value = _resize_float(rgb, size)
    elif mode == "gray_world":
        means = rgb.mean(axis=(0, 1))
        gains = means.mean() / np.maximum(means, 1e-6)
        value = _resize_float(np.clip(rgb * gains, 0, 1), size)
    elif mode == "raw_pair":
        value = np.concatenate((_resize_float(rgb, size), _resize_float(_rgb(reference), size)), axis=0)
    else:
        config = transform_config()
        target, ref = (rgb, _rgb(reference)) if mode == "rgb_relative" else (
            _log_channels(rgb), _log_channels(_rgb(reference)))
        median = np.median(ref, axis=(0, 1))
        mad = np.median(np.abs(ref - median), axis=(0, 1))
        floor = config["rgb_mad_floor" if mode == "rgb_relative" else "log_mad_floor"]
        relative = np.clip((target - median) / np.maximum(mad, floor), -config["clip"], config["clip"])
        value = _resize_float(relative, size)
    # Match pretrained RGB channel scaling without silently center-cropping the
    # human-selected regions. Relative maps keep their defined MAD coordinates.
    config = transform_config()
    if mode in config["rgb_normalized_modes"]:
        repeats = 2 if mode == "raw_pair" else 1
        mean = np.array(config["rgb_mean"] * repeats)[:, None, None]
        std = np.array(config["rgb_std"] * repeats)[:, None, None]
        value = (value - mean) / std
    if not np.isfinite(value).all():
        raise ValueError("preprocessing produced nonfinite values")
    return np.ascontiguousarray(value, dtype=np.float32)
