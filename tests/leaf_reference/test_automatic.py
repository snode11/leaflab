"""Automatic image-only method; generated pixels, no dataset observations."""
import importlib
import inspect
import numpy as np
from PIL import Image
import pytest


def module():
    return importlib.import_module("experiments.leaf_reference.automatic")


def photo():
    return Image.fromarray(np.arange(64 * 80 * 3, dtype=np.uint8).reshape(64, 80, 3))


def test_views_deterministic_and_inference_single():
    m = module()
    kwargs = dict(size=32, seed=12, image_id="opaque1", epoch=2, training=True)
    first = m.prepare_views(photo(), **kwargs)
    assert first.shape == (2, 3, 32, 32) and first.dtype == np.float32
    np.testing.assert_array_equal(first, m.prepare_views(photo(), **kwargs))
    assert not np.array_equal(first[0], first[1])
    a = m.prepare_views(photo(), size=32, seed=1, image_id="a", epoch=1, training=False)
    b = m.prepare_views(photo(), size=32, seed=90, image_id="b", epoch=40, training=False)
    assert a.shape == (1, 3, 32, 32)
    np.testing.assert_array_equal(a, b)
    assert not {"label", "source", "mask", "prediction"} & set(inspect.signature(m.prepare_views).parameters)


def test_constant_rgb_normalization_orientation_and_config():
    m = module()
    image = Image.new("RGB", (40, 60), (128, 64, 255))
    image.getexif()[274] = 6
    views = m.prepare_views(image, size=32, seed=1, image_id="a", epoch=0, training=True)
    expected = (np.array([128, 64, 255]) / 255 - [.485, .456, .406]) / [.229, .224, .225]
    np.testing.assert_allclose(views[:, :, 0, 0], np.tile(expected, (2, 1)), atol=1e-6)
    c = m.automatic_config()
    assert c["method_id"] == "automatic_leaf_consistency_v1"
    assert c["crop_fraction"] == .8 and c["js_weight"] == .1


@pytest.mark.parametrize("change", [dict(size=0), dict(training=1), dict(seed=True), dict(epoch=-1),
                                     dict(image_id=""), dict(crop_fraction=.2)])
def test_invalid_view_contract(change):
    kw = dict(size=32, seed=1, image_id="a", epoch=0, training=True)
    kw.update(change)
    with pytest.raises(ValueError): module().prepare_views(photo(), **kw)


def test_loss_exact_ce_js_and_gradients():
    import torch
    m = module()
    a = torch.tensor([[2., -1., .5], [0., 2., -1.]], requires_grad=True)
    b = torch.tensor([[-1., 1., .5], [2., 0., -1.]], requires_grad=True)
    labels = torch.tensor([0, 1])
    ce = .5 * (torch.nn.functional.cross_entropy(a, labels) + torch.nn.functional.cross_entropy(b, labels))
    p, q = a.softmax(1), b.softmax(1)
    mid = (p + q) / 2
    js = .5 * ((p * (p.log() - mid.log())).sum(1) + (q * (q.log() - mid.log())).sum(1)).mean()
    actual = m.classification_loss(a, labels, logits_local=b, condition="two_view_js")
    torch.testing.assert_close(actual, ce + .1 * js)
    torch.testing.assert_close(m.classification_loss(a, labels, logits_local=b, condition="two_view_ce"), ce)
    same = m.classification_loss(a, labels, logits_local=a, condition="two_view_js")
    torch.testing.assert_close(same, torch.nn.functional.cross_entropy(a, labels))
    actual.backward()
    assert a.grad.abs().sum() > 0 and b.grad.abs().sum() > 0
    extreme = torch.tensor([[10000., -10000., 0.]])
    assert torch.isfinite(m.classification_loss(extreme, labels[:1], logits_local=-extreme, condition="two_view_js"))


@pytest.mark.parametrize("case", ["missing", "shape", "nonfinite", "unknown", "extra"])
def test_loss_rejects_invalid(case):
    import torch
    a = torch.zeros(2, 3)
    b = a.clone()
    condition = "two_view_js"
    if case == "missing": b = None
    if case == "shape": b = torch.zeros(1, 3)
    if case == "nonfinite": a[0, 0] = float("nan")
    if case == "unknown": condition = "other"
    if case == "extra": condition = "whole_ce"
    with pytest.raises(ValueError): module().classification_loss(a, torch.tensor([0, 1]), logits_local=b, condition=condition)
