"""Generated-pixel tests for the frozen blindfold mechanism."""
import importlib
import numpy as np
from PIL import Image
import pytest

CONDITIONS = ("whole_ce", "tile_ce", "blindfold_reconstruction", "blindfold_discriminative", "blindfold_combined")


def mod():
    return importlib.import_module("experiments.leaf_reference.blindfold")


def test_prepare_rgb_determinism_and_orientation():
    m = mod()
    image = Image.fromarray(np.arange(40 * 60 * 3, dtype=np.uint8).reshape(40, 60, 3))
    image.getexif()[274] = 6
    kw = dict(seed=2, image_id="opaque", epoch=3, training=True)
    a = m.prepare_image(image, **kw)
    np.testing.assert_array_equal(a, m.prepare_image(image, **kw))
    assert a.shape == (3, 224, 224) and a.dtype == np.float32 and 0 <= a.min() <= a.max() <= 1
    from PIL import ImageOps
    expected = np.asarray(ImageOps.exif_transpose(image).convert("RGB").resize((224, 224), Image.Resampling.BILINEAR)) / 255
    np.testing.assert_allclose(m.prepare_image(image, seed=9, image_id="other", epoch=30, training=False),
                               expected.transpose(2, 0, 1), atol=1e-7)


def test_geometry_order_and_no_hidden_center_leakage():
    import torch
    torch.set_num_threads(1)
    m = mod()
    rgb = torch.zeros(2, 3, 224, 224)
    for tile in range(16):
        y, x = divmod(tile, 4)
        rgb[:, :, y*56:(y+1)*56, x*56:(x+1)*56] = tile / 16
    masked, targets = m.mask_and_targets(rgb)
    assert masked.shape == (2, 16, 3, 56, 56) and targets.shape == (2, 16, 3, 16, 16)
    torch.testing.assert_close(targets[0, :, 0, 0, 0], torch.arange(16) / 16)
    assert (masked[:, :, :, 14:42, 14:42] == .5).all()
    changed = rgb.clone()
    for y in range(4):
        for x in range(4): changed[:, :, y*56+14:y*56+42, x*56+14:x*56+42] = 1
    masked2, targets2 = m.mask_and_targets(changed)
    torch.testing.assert_close(masked, masked2, rtol=0, atol=0)
    assert not torch.equal(targets, targets2)
    model = m.build_blindfold_model("blindfold_combined").eval()
    seen = []
    hook = model.encoder.register_forward_pre_hook(lambda model, args: seen.append(args[0].clone()))
    with torch.inference_mode():
        p = model.predict_patches(masked)
        p2 = model.predict_patches(masked2)
    hook.remove()
    torch.testing.assert_close(p, p2, rtol=0, atol=0)
    torch.testing.assert_close(seen[0], seen[1], rtol=0, atol=0)
    assert p.shape == (2, 16, 3, 3, 16, 16) and 0 <= p.min() <= p.max() <= 1
    assert not torch.equal(m.score_patches(p, targets)["class_errors"], m.score_patches(p, targets2)["class_errors"])


def test_score_only_errors_ties_and_mean_arithmetic():
    import torch
    m = mod()
    target = torch.zeros(2, 16, 3, 16, 16)
    predictions = torch.ones(2, 16, 3, 3, 16, 16) * .4
    predictions[:, :, 1] = .1
    predictions[:, :, 2] = .1
    output = m.score_patches(predictions, target)
    torch.testing.assert_close(output["class_errors"], output["tile_errors"].mean(1))
    torch.testing.assert_close(output["logits"], -output["class_errors"] / .05)
    assert output["logits"].argmax(1).tolist() == [1, 1]


@pytest.mark.parametrize("condition", CONDITIONS)
def test_actual_model_backward_and_loss_contract(condition):
    import torch
    torch.set_num_threads(1)
    m = mod()
    model = m.build_blindfold_model(condition)
    assert sum(p.numel() for p in model.parameters()) < 3_000_000
    output = model(torch.rand(2, 3, 224, 224))
    labels = torch.tensor([0, 2])
    loss = m.classification_loss(output, labels, condition=condition)
    assert torch.isfinite(loss)
    if condition.startswith("blindfold"):
        e = output["class_errors"]
        correct = e.gather(1, labels[:, None]).mean()
        ce = torch.nn.functional.cross_entropy(-e / .05, labels)
        expected = correct if condition.endswith("reconstruction") else ce if condition.endswith("discriminative") else correct + .1 * ce
        torch.testing.assert_close(loss, expected)
    else:
        assert output["class_errors"] is None and output["tile_errors"] is None
    loss.backward()
    assert any(p.grad is not None and p.grad.abs().sum() > 0 for p in model.encoder.parameters())
    if condition.startswith("blindfold"):
        assert any(p.grad is not None and p.grad.abs().sum() > 0 for p in model.decoder.parameters())


def test_context_shift_within_each_image_only():
    import torch
    torch.set_num_threads(1)
    m = mod()
    rgb = torch.rand(2, 3, 224, 224)
    model = m.build_blindfold_model("blindfold_combined").eval()
    masked, target = m.mask_and_targets(rgb)
    with torch.inference_mode():
        expected = m.score_patches(model.predict_patches(masked.roll(1, 1)), target)
        actual = model(rgb, context_shift=True)
    for key in expected: torch.testing.assert_close(actual[key], expected[key])


def test_override_logits_and_bad_rgb_refused():
    import torch
    m = mod()
    output = m.score_patches(torch.zeros(1, 16, 3, 3, 16, 16), torch.zeros(1, 16, 3, 16, 16))
    output["logits"] = torch.tensor([[99., 0., 0.]])
    with pytest.raises(ValueError): m.classification_loss(output, torch.tensor([0]), condition="blindfold_combined")
    with pytest.raises(ValueError): m.mask_and_targets(torch.ones(1, 3, 224, 224) * 2)


def test_initializer_wrong_file_refuses_before_encoder(tmp_path, monkeypatch):
    from torchvision import models
    path = tmp_path / "not_the_frozen_weights.pth"
    path.write_bytes(b"generated invalid initializer")
    monkeypatch.setattr(models, "mobilenet_v3_small", lambda *a, **kw: pytest.fail("encoder before initializer validation"))
    with pytest.raises(ValueError, match="initializer"):
        mod().build_blindfold_model("blindfold_combined", encoder_weights=path)


def test_mask_rejection_and_control_tile_mean():
    import torch
    torch.set_num_threads(1)
    m = mod()
    rgb = torch.rand(1, 3, 224, 224)
    recon = m.build_blindfold_model("blindfold_combined").eval()
    assert not hasattr(recon, "head")
    with pytest.raises(ValueError, match="masked"):
        recon.predict_patches(m.split_tiles(rgb))
    model = m.build_blindfold_model("tile_ce").eval()
    with torch.inference_mode():
        expected = model.head(model.features(m.split_tiles(rgb).reshape(16, 3, 56, 56))).mean(0)
        output = model(rgb)
    torch.testing.assert_close(output["logits"][0], expected)
