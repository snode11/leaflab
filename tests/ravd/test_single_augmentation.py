import math
import random
from unittest.mock import Mock, call

import numpy as np
from PIL import Image
import pytest
import torch
import torch.nn.functional as F

from experiments.ravd import single_augmentation as augmentation
from experiments.ravd import views
from experiments.ravd.data.dataset import epoch_order


def _image(width, height):
    y, x = np.indices((height, width))
    return Image.fromarray(np.stack((7 * x, 11 * y, 13 * x + 17 * y), -1).astype(np.uint8))


@pytest.mark.parametrize("draw,flipped", [(0.49999, True), (0.5, False)])
def test_crop_uses_source_geometry_and_horizontal_flip(monkeypatch, draw, flipped):
    source = _image(19, 13)
    rng = Mock()
    rng.uniform.side_effect = [0.7, math.log(4 / 3)]
    rng.integers.side_effect = [2, 1]
    rng.random.return_value = draw
    monkeypatch.setattr(augmentation, "_generator", lambda *args: rng)
    actual = augmentation.augmented_overview(source, 9, 17, 1, "a")

    assert rng.uniform.call_args_list == [call(0.6, 1), call(math.log(0.75), math.log(4 / 3))]
    crop = views.direct_view(views.to_float_tensor(source), (2, 1, 17, 12), 9)
    expected = views.normalize(crop.flip(-1) if flipped else crop)
    assert actual.shape == (1, 3, 9, 9) and actual.dtype == torch.float32
    torch.testing.assert_close(actual[0], expected, atol=0, rtol=0)


@pytest.mark.parametrize("source,expected", [
    ((101, 11), (43, 0, 58, 11)),
    ((11, 101), (0, 43, 11, 58)),
    ((1, 1), (0, 0, 1, 1)),
])
def test_extreme_aspect_and_single_pixel_crops(source, expected):
    assert augmentation._crop_box(*source, np.random.default_rng(123)) == expected


def _batch(n=3):
    labels = torch.tensor([2, 0, 1])[:n]
    pixels = F.one_hot(labels, 3).to(torch.float64)
    return {"views": pixels[:, None, :, None, None].expand(-1, 1, -1, 6, 6).clone(),
            "y": labels, "image_ids": ["a", "b", "c"][:n]}


class _RecordingStudent(torch.nn.Module):
    def __init__(self, n):
        super().__init__()
        self.logits = torch.nn.Parameter(torch.arange(3 * n, dtype=torch.float64).reshape(n, 3) / 7)
        self.inputs = []

    def forward(self, pixels):
        self.inputs.append(pixels.detach().clone())
        return {"s_over": self.logits, "pooled": self.logits}


@pytest.mark.parametrize("variant,alpha", [("mixup", 0.2), ("cutmix", 1.0)])
def test_mixing_labels_match_actual_pixels_and_forward_once(monkeypatch, variant, alpha):
    batch = _batch()
    source = batch["views"].clone()
    rng = Mock()
    rng.random.return_value = 0.49999
    rng.beta.return_value = 0.36
    rng.integers.side_effect = [1, 0, 0]
    monkeypatch.setattr(augmentation, "_generator", lambda *args: rng)
    model = _RecordingStudent(3)
    loss = augmentation.mixed_loss(model, batch, variant, 17, 1)
    loss.backward()

    rng.beta.assert_called_once_with(alpha, alpha)
    assert len(model.inputs) == 1
    assert torch.equal(source, batch["views"])
    if variant == "mixup":
        expected = 0.36 * source + 0.64 * source.roll(1, 0)
    else:
        # A centered 4x4 proposal at (0, 0) replaces only the top-left 2x2 pixels.
        expected = source.clone()
        expected[..., :2, :2] = source.roll(1, 0)[..., :2, :2]
    torch.testing.assert_close(model.inputs[0], expected)

    # Each input channel encodes one class, so its spatial mean gives the target.
    target = expected[:, 0].mean(dim=(-2, -1))
    torch.testing.assert_close(loss, -(target * model.logits.log_softmax(-1)).sum(1).mean())
    inferred_target = model.logits.detach().softmax(-1) - len(target) * model.logits.grad
    torch.testing.assert_close(inferred_target, target)


@pytest.mark.parametrize("variant", ["mixup", "cutmix"])
@pytest.mark.parametrize("n,draw", [(3, 0.5), (1, 0.0)])
def test_unmixed_and_singleton_batches_use_plain_ce(monkeypatch, variant, n, draw):
    batch = _batch(n)
    rng = Mock()
    rng.random.return_value = draw
    monkeypatch.setattr(augmentation, "_generator", lambda *args: rng)
    model = _RecordingStudent(n)
    actual = augmentation.mixed_loss(model, batch, variant, 29, 2)
    rng.beta.assert_not_called()
    assert len(model.inputs) == 1 and torch.equal(model.inputs[0], batch["views"])
    torch.testing.assert_close(actual, F.cross_entropy(model.logits, batch["y"]), rtol=0, atol=0)


def test_reproducible_by_image_and_batch_without_consuming_order_or_initialization_rng():
    source, batch = _image(59, 41), _batch()
    original_pixels = source.tobytes()
    torch_state = torch.get_rng_state()
    numpy_state = np.random.get_state()
    python_state = random.getstate()
    order = epoch_order(19, 17, 1)
    first = augmentation.augmented_overview(source, 24, 17, 1, "bird")
    for seed, epoch, image_id in [(29, 1, "bird"), (17, 2, "bird"), (17, 1, "other")]:
        assert not torch.equal(first, augmentation.augmented_overview(source, 24, seed, epoch, image_id))
    assert torch.equal(first, augmentation.augmented_overview(source, 24, 17, 1, "bird"))
    assert source.tobytes() == original_pixels

    for variant in ("mixup", "cutmix"):
        first_model, second_model = _RecordingStudent(3), _RecordingStudent(3)
        for epoch in range(1, 11):
            actual = augmentation.mixed_loss(first_model, batch, variant, 17, epoch)
            repeat = augmentation.mixed_loss(second_model, batch, variant, 17, epoch)
            assert torch.equal(actual, repeat) and torch.equal(first_model.inputs[-1], second_model.inputs[-1])
        assert any(not torch.equal(pixels, batch["views"]) for pixels in first_model.inputs)
        assert any(torch.equal(pixels, batch["views"]) for pixels in first_model.inputs)
    assert torch.equal(torch.get_rng_state(), torch_state)
    np.testing.assert_equal(np.random.get_state(), numpy_state)
    assert random.getstate() == python_state
    np.testing.assert_array_equal(epoch_order(19, 17, 1), order)
