import pytest
import torch
import torch.nn.functional as F
from torch import nn

from experiments.ravd import perms, views
from experiments.ravd.single_region import auxiliary_loss, pool_regions
from experiments.ravd.students import SingleViewStudent


def _boxes(sizes, dtype=torch.float64):
    return torch.stack([torch.tensor(views.grid_boxes(w, h)[1:], dtype=dtype) /
                        torch.tensor((w, h, w, h), dtype=dtype) for w, h in sizes])


def _reference_regions(feature_maps, sizes):
    # On this common fine grid, both source-pixel and feature-cell boundaries are integers.
    rows = []
    for features, (width, height) in zip(feature_maps, sizes):
        h, w = features.shape[-2:]
        fine = features.repeat_interleave(height, dim=-2).repeat_interleave(width, dim=-1)
        rows.append(torch.stack([fine[:, t*h:b*h, l*w:r*w].mean((-2, -1))
                                 for l, t, r, b in views.grid_boxes(width, height)[1:]]))
    return torch.stack(rows)


def test_fractional_cell_area_on_odd_rectangles_and_one_pixel_image():
    sizes = ((11, 7), (7, 11), (1, 1))
    features = torch.arange(3 * 2 * 3 * 5, dtype=torch.float64).reshape(3, 2, 3, 5)
    features[:, 1] = 3.25
    got = pool_regions(features, _boxes(sizes))
    torch.testing.assert_close(got, _reference_regions(features, sizes), rtol=1e-14, atol=1e-14)


@pytest.mark.parametrize("coords", [(0.6, 0.2, 0.6, 0.8), (0., -0.1, 1., 1.), (0., 0., float('nan'), 1.)])
def test_region_box_validation(coords):
    boxes = _boxes([(9, 9)])
    boxes[0, 1] = torch.tensor(coords)
    with pytest.raises(ValueError, match="region_boxes"):
        pool_regions(torch.ones(1, 2, 3, 3), boxes)


class _PixelStudent(nn.Module):
    """Each RGB channel is one class feature on every spatial cell."""

    def __init__(self):
        super().__init__()
        self.features = nn.Identity()
        self.overview_head = nn.Identity()

    def forward_with_features(self, pixels):
        features = self.features(pixels[:, 0])
        logits = self.overview_head(features.mean((-2, -1)))
        return {"s_over": logits, "pooled": logits}, features

    def forward(self, pixels):
        return self.forward_with_features(pixels)[0]


@pytest.mark.parametrize("method", ["region_uniform", "region_vfixed", "patch_region", "crop_replay", "crop_replay_vfixed", "whole_ensemble"])
def test_auxiliary_kl_uses_designated_pixels_and_targets(method):
    generator = torch.Generator().manual_seed(13)
    model = _PixelStudent()
    sizes = ((11, 7), (5, 9))
    images = torch.randn(2, 1, 3, 5, 5, generator=generator, dtype=torch.float64).requires_grad_()
    crops = torch.randn(2, 9, 3, 5, 5, generator=generator, dtype=torch.float64).requires_grad_()
    targets = torch.randn(2, 9, 3, generator=generator, dtype=torch.float64).softmax(-1).requires_grad_()
    ensemble = torch.tensor([[0., 0.35, 0.65], [0.55, 0.45, 0.]], dtype=torch.float64, requires_grad=True)
    ids = ["odd-landscape", "odd-portrait"]
    batch = {"views": images, "region_boxes": _boxes(sizes), "crop_views": crops, "region_targets": targets,
             "ensemble_targets": ensemble, "image_ids": ids}
    seen = []
    with model.features.register_forward_pre_hook(lambda _, args: seen.append(args[0].detach())):
        out, aux = auxiliary_loss(model, batch, method)

    global_logits = images[:, 0].mean((-2, -1))
    assert set(out) == {"s_over", "pooled"} and out["s_over"] is out["pooled"]
    torch.testing.assert_close(out["s_over"], global_logits, rtol=0, atol=0)
    assert torch.equal(seen[0], images[:, 0])
    assert len(seen) == (2 if method in ("crop_replay", "crop_replay_vfixed") else 1)
    if method == "whole_ensemble":
        logits, q = global_logits, ensemble
    elif method in ("crop_replay", "crop_replay_vfixed"):
        assert torch.equal(seen[1], crops.flatten(0, 1))
        logits, q = crops.mean((-2, -1)), targets
    else:
        logits, q = _reference_regions(images[:, 0], sizes), targets
    if method in ("region_vfixed", "crop_replay_vfixed"):
        q = torch.stack([targets[i, perms.nine_cycle(image_id, perms.SALT_VFIXED)]
                         for i, image_id in enumerate(ids)])
    expected = 16 * F.kl_div((logits / 4).log_softmax(-1), q, reduction="none").sum(-1).mean()
    torch.testing.assert_close(aux, expected, rtol=1e-12, atol=1e-12)
    aux.backward()
    source = crops if method in ("crop_replay", "crop_replay_vfixed") else images
    assert source.grad is not None and source.grad.isfinite().all() and source.grad.abs().sum() > 0
    assert targets.grad is None and ensemble.grad is None


def test_vfixed_is_id_stable_under_batch_reordering_and_breaks_matched_targets():
    sizes = [(9, 13), (7, 11)]
    images = 5 * torch.randn(2, 1, 3, 5, 5, dtype=torch.float64, generator=torch.Generator().manual_seed(5))
    targets = (_reference_regions(images[:, 0], sizes) / 4).softmax(-1)
    batch = {"views": images, "region_boxes": _boxes(sizes), "region_targets": targets,
             "image_ids": ["ordered-01", "ordered-02"]}
    model = _PixelStudent()
    _, matched = auxiliary_loss(model, batch, "region_uniform")
    _, mismatch = auxiliary_loss(model, batch, "region_vfixed")
    reversed_batch = {k: (v.flip(0) if isinstance(v, torch.Tensor) else v[::-1]) for k, v in batch.items()}
    _, reordered = auxiliary_loss(model, reversed_batch, "region_vfixed")
    assert abs(matched.item()) < 1e-13 and mismatch > 0
    torch.testing.assert_close(mismatch, reordered, rtol=1e-14, atol=1e-14)


@pytest.mark.parametrize("backbone,stages,resolution", [("mobilenet_v3_large", 12, 352), ("efficientnet_b0", 6, 256)])
def test_backbone_deployment_logits_and_frozen_bn_gradient(backbone, stages, resolution):
    pytest.importorskip("torchvision")
    with torch.random.fork_rng(devices=[]):
        torch.manual_seed(17)
        model = SingleViewStudent(5, backbone, trainable_stages=stages).eval()
        batch = {"views": torch.randn(1, 1, 3, resolution, resolution),
                 "region_boxes": _boxes([(211, 187)], torch.float32),
                 "region_targets": torch.rand(1, 9, 5).softmax(-1)}
        parameter_ids = [(name, id(p)) for name, p in model.named_parameters()]
        with torch.no_grad():
            deployed = model(batch["views"])
            feature_calls, head_calls = [], []
            with model.encoder.features.register_forward_hook(lambda _, args, result: feature_calls.append(result.shape)), \
                 model.overview_head.register_forward_pre_hook(lambda _, args: head_calls.append(args[0].shape)):
                out, aux = auxiliary_loss(model, batch, "region_uniform")
            assert len(feature_calls) == 1 and feature_calls[0][-2:] == (resolution // 32, resolution // 32)
            channels = feature_calls[0][1]
            assert head_calls == [(1, channels), (1, 9, channels)]
            assert set(out) == set(deployed) == {"s_over", "pooled"}
            torch.testing.assert_close(out["s_over"], deployed["s_over"], rtol=0, atol=0)
            assert out["s_over"] is out["pooled"] and torch.isfinite(aux)
        model.train()
        bn_modules = [m for m in model.modules() if isinstance(m, nn.BatchNorm2d)]
        assert bn_modules and all(not m.training for m in bn_modules)
        buffers = {k: v.clone() for k, v in model.named_buffers()}
        batch["views"] = torch.randn(1, 1, 3, 96, 96)
        _, aux = auxiliary_loss(model, batch, "region_uniform")
        aux.backward()
        assert all(p.grad is None for p in model.encoder.features[:stages].parameters())
        for module in (model.encoder.features[stages:], model.overview_head):
            gradients = [p.grad for p in module.parameters()]
            assert all(g is not None and g.isfinite().all() for g in gradients)
            assert any(g.count_nonzero() > 0 for g in gradients)
        assert all(torch.equal(v, buffers[k]) for k, v in model.named_buffers())
        assert parameter_ids == [(name, id(p)) for name, p in model.named_parameters()]
