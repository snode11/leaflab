from __future__ import annotations

import json
from pathlib import Path

import pytest

pytest.importorskip("torchvision")

import numpy as np
from PIL import Image
import torch
from torch import nn
import torch.nn.functional as F
from torchvision import models

from experiments.ravd import evaluate, losses, students, train, views
from experiments.ravd.data.dataset import RAVDDataset, make_loader
from tests.ravd.test_evaluate import _build_lock
from tests.ravd.test_jobs import make_queue
from tests.ravd.test_train_integration import make_job


def test_existing_ten_view_config_digest(tmp_path):
    queue = make_queue(tmp_path, ["one"])
    config = train.validate_config(queue.parent / "configs" / "0.json")
    assert "input_resolution" not in config
    assert train.config_sha256(config) == "bfe578668d4587a6e942e39a35a3fcd5a3b6351e55f0b40cdc6c81958fe9a519"


@pytest.mark.parametrize(("backbone", "dim", "start"), [
    ("mobilenet_v3_large", 960, 12), ("efficientnet_b0", 1280, 6),
])
def test_single_view_forward_freezing_and_adamw(backbone, dim, start):
    torch.manual_seed(43)
    model = students.build_student(5, backbone, trainable_stages=start)
    assert isinstance(model, students.SingleViewStudent)
    assert len(model.encoder.features) == students.SINGLE_VIEW_BLOCKS[backbone]
    for index, block in enumerate(model.encoder.features):
        assert all(p.requires_grad == (index >= start) for p in block.parameters())
    head = model.overview_head
    assert tuple(type(layer) for layer in head) == (nn.Linear, nn.SiLU, nn.Linear)
    assert (head[0].in_features, head[0].out_features) == (dim, 128)
    assert (head[2].in_features, head[2].out_features) == (128, 5)
    assert all(p.requires_grad for p in head.parameters())
    x = torch.randn(2, 1, 3, 96, 96)
    with torch.no_grad():
        model.eval()
        out = model(x)
        assert set(out) == {"s_over", "pooled"} and out["s_over"].shape == (2, 5)
        assert out["s_over"] is out["pooled"]
        expected = head(model.encoder.features(x[:, 0]).mean(dim=(-2, -1)))
        torch.testing.assert_close(out["s_over"], expected)
        assert torch.equal(students.fused_probs(out), out["s_over"].softmax(-1))

    assert model.train() is model and model.training
    norms = [m for m in model.modules() if isinstance(m, nn.BatchNorm2d)]
    assert norms and all(not m.training for m in norms)
    before = {n: p.detach().clone() for n, p in model.named_parameters()}
    buffers = {n: b.clone() for n, b in model.named_buffers()}
    optimizer = torch.optim.AdamW(model.parameters(), lr=1e-3, weight_decay=0.01)
    out = model(x)
    loss = losses.base_objective(torch.randn(2, 5), out["s_over"], out["pooled"], torch.tensor([1, 2]))
    loss.backward()
    for group in (model.encoder.features[start:], head):
        grads = [p.grad for p in group.parameters()]
        assert all(g is not None and g.isfinite().all() for g in grads)
        assert any(torch.count_nonzero(g) for g in grads)
    optimizer.step()
    for name, param in model.named_parameters():
        if not param.requires_grad:
            assert param.grad is None and torch.equal(param, before[name]), name
    for prefix in ("encoder.features.", "overview_head."):
        assert any(p.requires_grad and not torch.equal(p, before[n])
                   for n, p in model.named_parameters() if n.startswith(prefix))
    assert all(torch.equal(b, buffers[n]) for n, b in model.named_buffers())


def test_single_output_distillation_value_and_gradient():
    s = torch.tensor([[2., -3., 1.], [-7., 5., 8.]], dtype=torch.float64, requires_grad=True)
    t = torch.tensor([[0., 3., -2.], [2., -4., 8.]], dtype=torch.float64)
    y = torch.tensor([1, 2])
    ce = F.cross_entropy(s, y)
    kd = 16 * F.kl_div((s / 4).log_softmax(-1), (t / 4).softmax(-1), reduction="batchmean")
    reference = 0.75 * ce + 0.25 * kd
    actual = losses.base_objective(t, s, s, y)
    for value, expected in ((losses.hard_loss(s, s, y), ce), (losses.global_kd(t, s, s), kd),
                            (actual, reference), (torch.autograd.grad(actual, s)[0],
                                                  torch.autograd.grad(reference, s)[0])):
        torch.testing.assert_close(value, expected, rtol=1e-13, atol=1e-13)


@pytest.mark.parametrize("backbone", ["mobilenet_v3_large", "efficientnet_b0"])
def test_strict_backbone_state_and_required_stage(backbone):
    with pytest.raises(TypeError, match="trainable_stages"):
        students.SingleViewStudent(3, backbone)
    state = getattr(models, backbone)(weights=None).state_dict()
    model = students.SingleViewStudent(3, backbone, state, trainable_stages=0)
    assert all(p.requires_grad for p in model.parameters())
    for name, value in model.encoder.features.state_dict().items():
        assert torch.equal(value, state["features." + name])
    del state[next(key for key in state if key.startswith("classifier."))]
    with pytest.raises(RuntimeError, match="Missing key"):
        students.SingleViewStudent(3, backbone, state, trainable_stages=0)


def test_single_view_shape_and_backbone_contract():
    with pytest.raises(ValueError, match="backbone"):
        students.SingleViewStudent(3, "resnet18", trainable_stages=0)
    model = students.SingleViewStudent(3, "efficientnet_b0", trainable_stages=0)
    for shape in ((1, 3, 96, 96), (1, 10, 3, 96, 96), (1, 1, 1, 96, 96), (1, 1, 3, 80, 96),
                  (1, 1, 3, 0, 0)):
        with pytest.raises(ValueError, match="shape"):
            model(torch.empty(shape))


@pytest.mark.parametrize("backbone", ["mobilenet_v3_large", "efficientnet_b0"])
def test_single_view_schema(tmp_path, backbone):
    queue = make_queue(tmp_path, ["one"])
    legacy = train.validate_config(queue.parent / "configs" / "0.json")
    for ten_view, stages in (("mobilenet_v3_small", None), ("resnet18", ["layer4"])):
        for size in (None, 224):
            with pytest.raises(ValueError, match="input_resolution"):
                train.validate_config({**legacy, "student_backbone": ten_view, "trainable_stages": stages,
                                       "input_resolution": size})
    config = {**legacy, "student_backbone": backbone, "trainable_stages": 0, "input_resolution": 111}
    end = students.SINGLE_VIEW_BLOCKS[backbone] - 1
    for method in ("L", "A"):
        assert train.validate_config({**config, "method": method, "trainable_stages": end})["method"] == method
    with pytest.raises(ValueError, match="input_resolution"):
        train.validate_config({k: v for k, v in config.items() if k != "input_resolution"})
    assert train.config_sha256(config) != train.config_sha256({**config, "input_resolution": 112})
    for size in (None, 0, -1, True, 96.5):
        with pytest.raises(ValueError, match="input_resolution"):
            train.validate_config({**config, "input_resolution": size})
    with pytest.raises(ValueError, match="trainable_stages"):
        train.validate_config({k: v for k, v in config.items() if k != "trainable_stages"})
    for start in (None, -1, True, 1.5, ["layer4"], end + 1):
        with pytest.raises(ValueError, match="trainable_stages"):
            train.validate_config({**config, "trainable_stages": start})
        with pytest.raises(ValueError, match="trainable_stages"):
            students.SingleViewStudent(3, backbone, trainable_stages=start)
    for method in ("B", "weighted", "C_w", "D", "sdd"):
        with pytest.raises(ValueError, match="single-view method"):
            train.validate_config({**config, "method": method, "weight_table_path": "weights.npz"})


def test_dataset_resizes_only_the_oriented_full_image(tmp_path, monkeypatch):
    pixels = np.arange(7 * 13 * 3, dtype=np.uint8).reshape(7, 13, 3)
    image = Image.fromarray(pixels)
    exif = image.getexif()
    exif[274] = 6
    path = tmp_path / "oriented.png"
    image.save(path, exif=exif)
    row = {"image_id": "oriented", "label": 0, "path": path.name, "split": "val"}
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps({"schema": "ravd_split_manifest_v1", "dataset": "synthetic",
                                    "class_names": ["a"], "records": [row]}))
    config = {"manifest_path": str(manifest), "dataset": "synthetic", "image_root": str(tmp_path),
              "student_backbone": "efficientnet_b0"}
    legacy = RAVDDataset({**config, "student_backbone": "mobilenet_v3_small"}, "val")[0]["views"][0]
    oriented = torch.from_numpy(np.rot90(pixels, -1).copy()).permute(2, 0, 1).float().div(255)
    resize = views.direct_view
    calls = []

    def observe(tensor, box, size):
        calls.append((box, size))
        return resize(tensor, box, size)

    monkeypatch.setattr(views, "direct_view", observe)
    for size in (224, 99):
        data = RAVDDataset({**config, "input_resolution": size}, "val")
        batch = next(iter(make_loader(data, 1, num_workers=0)))
        assert batch["views"].shape == (1, 1, 3, size, size)
        expected = F.interpolate(oriented[None], size=(size, size), mode="bilinear",
                                 align_corners=False, antialias=True)
        assert torch.equal(batch["views"][0], views.normalize(expected))
        if size == 224:
            assert torch.equal(batch["views"][0, 0], legacy)
    assert calls == [((0, 0, 7, 13), 224), ((0, 0, 7, 13), 99)]


@pytest.mark.parametrize(("backbone", "start"), [("mobilenet_v3_large", 16), ("efficientnet_b0", 8)])
def test_single_view_a_training_and_checkpoint_roundtrip(tmp_path, backbone, start):
    legacy = make_job(tmp_path, n_train=2, n_val=2, n_test=1)
    config = {**legacy, "method": "A", "student_backbone": backbone, "trainable_stages": start,
              "input_resolution": 96, "epochs": 1, "batch_size": 1}
    torch.save(getattr(models, backbone)(weights=None).state_dict(), config["pretrained_state_path"])
    ten, single = RAVDDataset(legacy, "train"), RAVDDataset(config, "train")
    batch = next(iter(make_loader(single, 2, num_workers=0)))
    assert batch["views"].shape == (2, 1, 3, 96, 96)
    assert batch["image_ids"] == ten.image_ids
    assert batch["y"].tolist() == [row["label"] for _, row in ten.rows]
    assert torch.equal(batch["t_glob"], ten.t_glob) and torch.equal(batch["t_views"], ten.t_views)
    assert "weights" not in batch

    run = train.run_training(config, device="cpu", num_workers=0)
    directory = Path(config["output_dir"]) / config["run_name"]
    assert run["status"] == "completed" and run["selected_epoch"] == 1
    assert json.loads((directory / "run_record.json").read_bytes()) == run
    epoch, = json.loads((directory / "history.json").read_bytes())
    assert epoch["steps"] == 2 and epoch["samples"] == 2
    assert set(epoch["loss_components"]) == {"total", "H", "K"}
    prediction_path = directory / "val_predictions_selected.npz"
    with np.load(prediction_path, allow_pickle=False) as saved:
        trained = dict(saved)
    assert set(trained) == {"image_ids", "labels", "s_over", "pooled", "fused_probs"}
    np.testing.assert_array_equal(trained["image_ids"], ["val-00", "val-01"])
    np.testing.assert_array_equal(trained["labels"], [0, 1])
    np.testing.assert_array_equal(trained["s_over"], trained["pooled"])
    np.testing.assert_array_equal(trained["fused_probs"], torch.tensor(trained["s_over"]).softmax(-1).numpy())
    checkpoint = directory / "selected.pt"
    metrics = evaluate.evaluate_checkpoint(config, checkpoint, split="val", device="cpu", num_workers=0)
    assert metrics == epoch["val_metrics"] == json.loads((directory / "val_metrics_selected.json").read_bytes())
    with np.load(prediction_path, allow_pickle=False) as reread:
        for key, array in trained.items():
            np.testing.assert_array_equal(reread[key], array)

    frozen, unlock = _build_lock(tmp_path, config, checkpoint)
    with pytest.raises(PermissionError, match="config_sha256"):
        evaluate.evaluate_checkpoint({**config, "input_resolution": 97}, checkpoint, "test", frozen, unlock,
                                     device="cpu", num_workers=0)
    evaluate.evaluate_checkpoint(config, checkpoint, "test", frozen, unlock, device="cpu", num_workers=0)
    with np.load(directory / "test_predictions_selected.npz", allow_pickle=False) as test:
        np.testing.assert_array_equal(test["image_ids"], ["test-00"])
        # The fixture uses identical pixels for the first photograph of each split.
        np.testing.assert_array_equal(test["s_over"], trained["s_over"][:1])
