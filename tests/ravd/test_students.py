from __future__ import annotations

from importlib.util import find_spec
from unittest import TestCase

if find_spec("pytest") is not None:
    import pytest

    pytest.importorskip("torchvision")

import torch
import torch.nn.functional as F
from torchvision import models

from experiments.ravd import losses
from experiments.ravd.students import ViewStudent, fused_probs, predict


BACKBONES = (
    ("mobilenet_v3_small", {}, 576),
    ("resnet18", {"trainable_stages": ("layer4",)}, 512),
)


class TestViewStudent(TestCase):
    def setUp(self):
        self.addCleanup(torch.set_rng_state, torch.get_rng_state())
        torch.manual_seed(17)

    def test_mobilenet_flowers_parameter_counts(self):
        model = ViewStudent(102, "mobilenet_v3_small")
        self.assertEqual(sum(p.numel() for p in model.parameters()), 1_114_194)
        self.assertEqual(sum(p.numel() for p in model.parameters() if p.requires_grad), 953_474)
        for index, block in enumerate(model.encoder.features):
            for name, param in block.named_parameters():
                self.assertEqual(param.requires_grad, index >= 8, (index, name))
        for name, param in model.named_parameters():
            if not name.startswith("encoder."):
                self.assertTrue(param.requires_grad, name)

    def test_resnet_parameter_counts_by_stage(self):
        classes = 102
        reference = models.resnet18(weights=None)
        counts = {
            name: sum(p.numel() for p in module.parameters())
            for name, module in reference.named_children() if name != "fc"
        }
        heads = 2 * (512 + 1) * 128 + 3 * (128 + 1) * classes
        for stages in (("layer4",), ("layer3", "layer4"), ()):
            with self.subTest(stages=stages):
                model = ViewStudent(classes, "resnet18", trainable_stages=stages)
                self.assertEqual(sum(p.numel() for p in model.parameters()), sum(counts.values()) + heads)
                self.assertEqual(
                    sum(p.numel() for p in model.parameters() if p.requires_grad),
                    sum(counts[name] for name in stages) + heads,
                )
                for name, param in model.named_parameters():
                    trainable = not name.startswith("encoder.") or name.split(".")[1] in stages
                    self.assertEqual(param.requires_grad, trainable, name)

    def test_configuration_and_view_shape_errors(self):
        with self.assertRaisesRegex(TypeError, "trainable_stages"):
            ViewStudent(3, "resnet18")
        for stages in (("conv1",), ("bn1",), ("layer5",), "layer4"):
            with self.assertRaisesRegex(ValueError, "trainable_stages"):
                ViewStudent(3, "resnet18", trainable_stages=stages)
        with self.assertRaises(ValueError):
            ViewStudent(3, "mobilenet_v3_small", trainable_stages=("layer4",))
        with self.assertRaises(ValueError):
            ViewStudent(3, "resnet50")
        with self.assertRaises(ValueError):
            ViewStudent(0, "mobilenet_v3_small")
        model = ViewStudent(3, "mobilenet_v3_small")
        for shape in ((10, 3, 224, 224), (1, 9, 3, 224, 224), (1, 10, 1, 224, 224), (1, 10, 3, 112, 224)):
            with self.assertRaisesRegex(ValueError, "shape"):
                model(torch.empty(1).expand(shape))

    @torch.no_grad()
    def test_forward_heads_attention_pooling_and_fusion(self):
        batch, classes = 2, 5
        views = torch.randn(batch, 10, 3, 224, 224)
        for name, kwargs, dim in BACKBONES:
            with self.subTest(backbone=name):
                model = ViewStudent(classes, name, **kwargs).eval()
                model.detail_scores.bias.copy_(torch.linspace(-1000, 1000, classes))
                encoded = []

                def capture(_encoder, inputs, features):
                    self.assertTrue(torch.equal(inputs[0], views.flatten(0, 1)))
                    encoded.append(features)

                with model.encoder.register_forward_hook(capture):
                    out = model(views)
                self.assertEqual(len(encoded), 1)
                self.assertEqual(encoded[0].shape, (batch * 10, dim))
                self.assertEqual(set(out), {"s_over", "s_det", "pooled", "attention"})
                for key in ("s_over", "pooled"):
                    self.assertEqual(out[key].shape, (batch, classes))
                for key in ("s_det", "attention"):
                    self.assertEqual(out[key].shape, (batch, 9, classes))

                features = encoded[0].reshape(batch, 10, dim)
                overview = model.overview_head[2](F.silu(model.overview_head[0](features[:, 0])))
                hidden = F.silu(model.detail_features[0](features[:, 1:]))
                values, scores = model.detail_values(hidden), model.detail_scores(hidden)
                weights = torch.stack([scores[:, :, c].double().softmax(dim=1) for c in range(classes)], dim=2)
                pooled = sum(weights[:, j] * values[:, j] for j in range(9)).float()
                torch.testing.assert_close(out["s_over"], overview)
                torch.testing.assert_close(out["s_det"], values)
                torch.testing.assert_close(out["attention"], weights.float())
                torch.testing.assert_close(out["attention"].sum(dim=1), torch.ones(batch, classes))
                torch.testing.assert_close(out["pooled"], pooled)
                expected_probs = (overview.softmax(dim=1) + pooled.softmax(dim=1)) / 2
                torch.testing.assert_close(fused_probs(out), expected_probs)
                torch.testing.assert_close(fused_probs(out).sum(dim=1), torch.ones(batch))

    def test_fusion_predicts_first_class_in_a_tie(self):
        out = {"s_over": torch.tensor([[0., 1000., -1000.], [1000., -1000., -1000.]]),
               "pooled": torch.tensor([[0., -1000., 1000.], [-1000., -1000., 1000.]])}
        expected = torch.tensor([[0., 0.5, 0.5], [0.5, 0., 0.5]])
        self.assertTrue(torch.equal(fused_probs(out), expected))
        self.assertTrue(torch.equal(predict(out), torch.tensor([1, 0])))
        self.assertTrue(torch.equal(ViewStudent.fused_probs(out), expected))
        self.assertTrue(torch.equal(ViewStudent.predict(out), predict(out)))

    @torch.no_grad()
    def test_identical_views_have_identical_local_features(self):
        images = torch.randn(2, 1, 3, 224, 224)
        views = images.expand(-1, 10, -1, -1, -1)
        for name, kwargs, dim in BACKBONES:
            with self.subTest(backbone=name):
                model = ViewStudent(3, name, **kwargs)
                crops = []
                with model.detail_features.register_forward_pre_hook(lambda _, args: crops.append(args[0])):
                    model(views)
                self.assertEqual(len(crops), 1)
                self.assertEqual(crops[0].shape, (2, 9, dim))
                self.assertTrue(torch.equal(crops[0], crops[0][:, :1].expand_as(crops[0])))

    def test_adamw_step_preserves_frozen_parameters_and_bn_buffers(self):
        views = torch.randn(1, 10, 3, 224, 224)
        teacher = torch.randn(1, 10, 5)
        for name, kwargs, _ in BACKBONES:
            with self.subTest(backbone=name):
                model = ViewStudent(5, name, **kwargs)
                batch_norms = [m for m in model.modules() if isinstance(m, torch.nn.BatchNorm2d)]
                self.assertTrue(batch_norms)
                self.assertTrue(all(not m.training for m in batch_norms))
                self.assertIs(model.eval().train(), model)
                self.assertTrue(model.training)
                self.assertTrue(all(not m.training for m in batch_norms))
                frozen = {n: p.detach().clone() for n, p in model.named_parameters() if not p.requires_grad}
                buffers = {n: b.clone() for n, b in model.named_buffers()}
                head_before = model.overview_head[-1].weight.detach().clone()

                optimizer = torch.optim.AdamW(model.parameters(), lr=1e-3, weight_decay=0.01)
                out = model(views)
                loss = losses.hard_loss(out["s_over"], out["pooled"], torch.tensor([2]))
                loss = loss + losses.view_kd(teacher, out["s_over"], out["s_det"])
                loss.backward()
                late = model.encoder.features[8:] if name == "mobilenet_v3_small" else model.encoder.layer4
                groups = {"encoder": late, "overview": model.overview_head, "detail": model.detail_features,
                          "values": model.detail_values, "scores": model.detail_scores}
                for group_name, group in groups.items():
                    grads = [p.grad for p in group.parameters()]
                    self.assertTrue(all(g is not None and g.isfinite().all() for g in grads), group_name)
                    self.assertTrue(any(g.count_nonzero().item() > 0 for g in grads), group_name)
                optimizer.step()

                for n, p in model.named_parameters():
                    if n in frozen:
                        self.assertIsNone(p.grad, n)
                        self.assertTrue(torch.equal(p, frozen[n]), n)
                for n, b in model.named_buffers():
                    self.assertTrue(torch.equal(b, buffers[n]), n)
                self.assertFalse(torch.equal(model.overview_head[-1].weight, head_before))

    def test_seed_reproduces_every_initial_parameter(self):
        for name, kwargs, _ in BACKBONES:
            with self.subTest(backbone=name):
                torch.manual_seed(43)
                first = dict(ViewStudent(5, name, **kwargs).named_parameters())
                torch.manual_seed(43)
                second = dict(ViewStudent(5, name, **kwargs).named_parameters())
                self.assertEqual(first.keys(), second.keys())
                for key in first:
                    self.assertTrue(torch.equal(first[key], second[key]), key)
