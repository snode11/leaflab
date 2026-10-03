"""Generated pixels only; no model weights or dataset access."""
import importlib
from pathlib import Path
import sys

import numpy as np
from PIL import Image
import pytest

ROOT = Path(__file__).parents[2]
sys.path.insert(0, str(ROOT))
MODES = ("raw_crop", "gray_world", "raw_pair", "rgb_relative", "log_relative")
C = [0, 0, .5, 1]
R = [.5, 0, 1, 1]


def normalized(rgb):
    return (np.array(rgb) - [.485, .456, .406]) / [.229, .224, .225]


def load(name):
    assert (ROOT / "experiments/leaf_reference" / (name + ".py")).exists(), f"{name} missing"
    return importlib.import_module("experiments.leaf_reference." + name)


def photograph():
    pixels = np.full((64, 64, 3), [60, 100, 40], dtype=np.uint8)
    pixels[:, :32] = [120, 80, 50]
    return Image.fromarray(pixels)


@pytest.mark.parametrize("mode", MODES)
def test_shapes_finite_dtype_and_reference_effect(mode):
    transforms = load("transforms")
    result = transforms.prepare_inputs(photograph(), C, R, mode, size=32)
    assert result.shape == (6 if mode == "raw_pair" else 3, 32, 32)
    assert result.dtype == np.float32 and np.isfinite(result).all()
    if mode == "raw_pair":
        np.testing.assert_allclose(result[:3, 0, 0], normalized(np.array([120, 80, 50]) / 255), atol=1e-6)
        np.testing.assert_allclose(result[3:, 0, 0], normalized(np.array([60, 100, 40]) / 255), atol=1e-6)


def test_relative_values_have_independent_numeric_oracle():
    t = load("transforms")
    a = np.array([120, 80, 50], dtype=np.float64) / 255
    b = np.array([60, 100, 40], dtype=np.float64) / 255
    config = t.transform_config()
    expected = np.clip((a-b) / config["rgb_mad_floor"], -config["clip"], config["clip"])
    np.testing.assert_allclose(t.prepare_inputs(photograph(), C, R, "rgb_relative", 32)[:, 0, 0], expected, rtol=1e-5)
    eps = config["log_epsilon"]
    def log(x):
        return np.array([np.log((x[0]+eps)/(x[1]+eps)), np.log((x[2]+eps)/(x[1]+eps)),
                         np.log(np.dot(x, [.2126, .7152, .0722])+eps)])
    expected = np.clip((log(a)-log(b)) / config["log_mad_floor"], -config["clip"], config["clip"])
    np.testing.assert_allclose(t.prepare_inputs(photograph(), C, R, "log_relative", 32)[:, 0, 0], expected, rtol=1e-5)


@pytest.mark.parametrize("box", [[0, 0, .01, .01], [0, 0, 2, 1], [0, 0, float("nan"), 1], [True, 0, 1, 1]])
def test_bad_geometry(box):
    with pytest.raises(ValueError): load("transforms").prepare_inputs(photograph(), box, R, "log_relative")


def test_overlap_missing_and_orientation():
    t = load("transforms")
    with pytest.raises(ValueError): t.prepare_inputs(photograph(), C, C, "rgb_relative")
    with pytest.raises(ValueError): t.prepare_inputs(photograph(), C, None, "raw_pair")
    assert t.prepare_inputs(photograph(), C, None, "raw_crop").shape == (3, 224, 224)
    image = Image.new("RGB", (32, 64))
    exif = image.getexif()
    exif[274] = 6
    image.info["exif"] = exif.tobytes()
    assert load("regions").oriented_rgb(image).size == (64, 32)


def test_gray_world_and_black_reference_stay_finite():
    t = load("transforms")
    value = t.prepare_inputs(photograph(), C, R, "gray_world", 32)
    np.testing.assert_allclose(value[:, 0, 0], normalized([250/3/255]*3), rtol=1e-5)
    for mode in ("rgb_relative", "log_relative"):
        assert np.isfinite(t.prepare_inputs(Image.new("RGB", (64, 64)), C, R, mode)).all()


def test_rgb_controls_match_installed_imagenet_channel_contract():
    from torchvision.models import MobileNet_V3_Small_Weights
    t = load("transforms")
    official = MobileNet_V3_Small_Weights.IMAGENET1K_V1.transforms()
    config = t.transform_config()
    assert config["rgb_mean"] == official.mean
    assert config["rgb_std"] == official.std
    assert config["rgb_normalized_modes"] == ["raw_crop", "gray_world", "raw_pair"]
    np.testing.assert_allclose(t.prepare_inputs(photograph(), C, R, "raw_crop", 32)[:, 0, 0],
                              normalized(np.array([120, 80, 50]) / 255), atol=1e-6)


@pytest.mark.parametrize("mode", MODES)
def test_compact_model_no_download_and_shared_pair_encoder(mode):
    import torch
    torch.set_num_threads(1)
    model = load("models").build_model(mode)
    model.eval()
    calls = []
    handle = model.encoder.register_forward_hook(lambda *args: calls.append(1))
    with torch.inference_mode():
        result = model(torch.zeros(2, 6 if mode == "raw_pair" else 3, 32, 32))
    handle.remove()
    assert result.shape == (2, 3)
    assert len(calls) == (2 if mode == "raw_pair" else 1)
    with pytest.raises(ValueError, match="download"):
        load("models").build_model(mode, pretrained=True)
