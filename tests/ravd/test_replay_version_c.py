"""Version C replay geometry, calibration and online distillation contracts."""
import json
import math
import sys
from pathlib import Path

import numpy as np
import pytest
import torch
from torch import nn

from analysis.ravd_replay import jobs_c
from experiments.ravd import losses, single_diag, single_flip, single_region, single_rrc, single_training
from experiments.ravd import students, teacher, train, views
from experiments.ravd.data.dataset import epoch_order
from tests.ravd._support import make_job
from tests.ravd.test_ravd_replay_jobs_eval import d1_d3_env, diag_spec_fixture
from tests.ravd.test_single_diag_training import _config, _tables
from tests.ravd.test_single_ranking import SpatialStudent


class BNStudent(SpatialStudent):
    def __init__(self, *args, freeze_bn=True, **kwargs):
        super().__init__(*args, **kwargs)
        self.freeze_bn = freeze_bn
        self.encoder = nn.Sequential(self.encoder, nn.BatchNorm2d(4))


def _base(root, n_train):
    config = make_job(root, n_train=n_train, n_test=0)
    config.update(method="A", method_params={"kd_weight": 0.25}, coef_a=0, coef_b=0,
                  student_backbone="mobilenet_v3_large", trainable_stages=12, input_resolution=24)
    path = Path(config["manifest_path"])
    path.write_text(json.dumps({**json.loads(path.read_text()), "scope": "development", "test_sealed": True}))
    return config


def test_job_generator_training_schema(d1_d3_env):
    spec = jobs_c.SpecC(d1_d3_env[2])
    jobs_c.write_jobs(spec)
    configs = json.loads((spec.work / "replay_c_job_configs.json").read_text())
    assert len(configs) == 70
    for path in [*configs, jobs_c.write_smoke_rrc(spec)["smoke_config"]]:
        train.validate_config(path)


def test_modern_rejects_inconsistent_recipe_fields(tmp_path):
    standard = _base(tmp_path, 12)
    modern = jobs_c._apply_modern_recipe(standard.copy())
    for override in ({"epochs": 1}, {"drop_last": False}, {"trainable_stages": 1}, {"batch_size": 11},
                     {"bn_mode": {"overview": "train", "crops": "train"}},
                     {"lr_scheduler": {"name": "cosine", "T_max": 59, "eta_min": 1e-6}}):
        with pytest.raises(ValueError, match="modern_ft"):
            train.validate_config({**modern, **override})
    for field in ("bn_mode", "lr_scheduler"):
        with pytest.raises(ValueError, match="modern_ft"):
            train.validate_config({**standard, field: modern[field]})


def test_deploy_grid_176_rounds_before_resizing():
    w, h, size = 71, 53, 352
    overview = torch.rand(3, size, size)
    boxes = views.grid_boxes(w, h)[1:]
    expected = []
    for l, t, r, b in boxes:
        mapped = (math.floor(l * size / w), math.floor(t * size / h),
                  math.ceil(r * size / w), math.ceil(b * size / h))
        expected.append(views.normalize(views.direct_view(overview, mapped, 176)))
    actual = single_diag.deploy_grid(overview, boxes, w, h, crop_size=176)
    assert actual.shape == (9, 3, 176, 176) and torch.equal(actual, torch.stack(expected))
    for crop_size in (176, 352):
        params = {"deploy_crop_size": crop_size, "replay_source": "deploy_grid"}
        single_diag.validate_options("crop_replay", params)
        suffix = "176" if crop_size == 176 else "grid"
        assert single_diag.replay_variant(params) == f"crop_replay_deploy_{suffix}"
    for method, source, size in [("crop_replay", "native", 176), ("region_uniform", "deploy_grid", 352),
                                 ("crop_replay", "deploy_grid", False), ("crop_replay", "deploy_grid", 0)]:
        with pytest.raises(ValueError, match="deploy_crop_size"):
            single_diag.validate_options(method, {"replay_source": source, "deploy_crop_size": size})


def test_deploy_size_bound_to_calibration(tmp_path, monkeypatch):
    cfg = _base(tmp_path, 16)
    _tables(tmp_path, cfg)
    monkeypatch.setattr(students, "build_student", SpatialStudent)
    options = {"replay_source": "deploy_grid", "deploy_crop_size": 176}
    report = tmp_path / "crop_replay_deploy_176.json"
    base = tmp_path / "base.json"
    base.write_text(json.dumps(cfg))
    monkeypatch.setattr(sys, "argv", ["single_training", "--base", str(base), "--method", "crop_replay",
                                     "--replay-source", "deploy_grid", "--deploy-crop-size", "176",
                                     "--targets", str(tmp_path / "crop.npz"), "--out", str(report),
                                     "--device", "cpu", "--num-workers", "0"])
    single_training.main()
    assert json.loads(report.read_text())["deploy_crop_size"] == 176
    regional = _config(tmp_path, cfg, "crop_replay", **options)
    assert single_training.SingleImageTrainingData(regional)[0]["crop_views"].shape == (9, 3, 176, 176)
    single_training.check_calibrations(regional)
    regional["method_params"]["deploy_crop_size"] = 352
    with pytest.raises(ValueError, match="calibration"):
        single_training.check_calibrations(regional)


def test_crop_bn_updates_only_on_overview_and_restores_on_error():
    model = students.build_student(3, "mobilenet_v3_large", trainable_stages=0, freeze_bn=False).train()
    bn = model.encoder.features[0][1]
    assert all(p.requires_grad for p in model.encoder.parameters())
    batch = {"views": torch.randn(2, 1, 3, 48, 48), "crop_views": torch.randn(2, 9, 3, 24, 24),
             "region_targets": torch.rand(2, 9, 3).softmax(-1)}
    modes = []
    hook = bn.register_forward_pre_hook(lambda module, args: modes.append(module.training))
    _, aux = single_region.replay_loss(model, batch)
    aux.backward()
    assert modes == [True, False] and bn.num_batches_tracked.item() == 1
    assert bn.training and bn.weight.grad.abs().sum().item() > 0
    hook.remove()
    other = model.encoder.features[-1][1]
    other.eval()

    def fail_crop(module, args):
        if not module.training:
            raise RuntimeError("crop failure")

    hook = bn.register_forward_pre_hook(fail_crop)
    with pytest.raises(RuntimeError, match="crop failure"):
        single_region.replay_loss(model, batch)
    hook.remove()
    assert bn.training and not other.training


@pytest.mark.parametrize("method", ["region_uniform", "crop_replay"])
def test_modern_calibration_uses_training_bn_and_flips(tmp_path, monkeypatch, method):
    cfg = jobs_c._apply_modern_recipe(_base(tmp_path, 96))
    _tables(tmp_path, cfg)
    modes, flips = [], []
    original_flip = single_flip.flipped

    def student(*args, freeze_bn, trainable_stages, **kwargs):
        assert not freeze_bn and trainable_stages == 0
        model = BNStudent(*args, freeze_bn=freeze_bn, trainable_stages=trainable_stages, **kwargs)
        model.encoder[1].register_forward_pre_hook(lambda bn, x: modes.append(bn.training))
        return model

    def flipped(seed, epoch, image_id):
        flips.append((seed, epoch, image_id))
        return original_flip(seed, epoch, image_id)

    monkeypatch.setattr(students, "build_student", student)
    monkeypatch.setattr(single_flip, "flipped", flipped)
    path = tmp_path / f"{method}.json"
    single_training.calibrate(cfg, method, tmp_path / "crop.npz", path, "cpu", 0)
    report = json.loads(path.read_text())
    assert modes == ([True, False] if method == "crop_replay" else [True]) * 8
    assert flips == [(17, 1, i) for batch in report["image_ids"] for i in batch]
    assert report["scale_inputs"]["recipe"] == "modern_ft"
    regional = _config(tmp_path, cfg, method)
    single_training.check_calibrations(regional)
    with pytest.raises(ValueError, match="calibration"):
        single_training.check_calibrations({k: v for k, v in regional.items() if k != "recipe"})


def test_modern_epoch_rates(tmp_path):
    cfg = jobs_c._apply_modern_recipe(_base(tmp_path, 13))
    record = train.run_training(cfg, device="cpu", num_workers=0, student_factory=BNStudent)
    hist = json.loads((Path(cfg["output_dir"]) / cfg["run_name"] / "history.json").read_text())
    assert record["status"] == "completed" and len(hist) == 60
    for epoch, row in enumerate(hist):
        assert row["steps"] == 1 and row["samples"] == 12
        for group in ("lr_head", "lr_encoder"):
            expected = 1e-6 + (cfg[group] - 1e-6) * (1 + math.cos(math.pi * epoch / 60)) / 2
            assert row[group] == pytest.approx(expected, rel=1e-12)


def test_online_smoke_uses_paired_pixels_formal_logits_and_only_train_rows(tmp_path, monkeypatch):
    cfg = jobs_c._apply_modern_recipe(_base(tmp_path, 13), epochs=1)
    cfg.update(input_resolution=352, teacher_global_cache="unused-global.npz", teacher_view_cache="unused-views.npz")
    cfg["method_params"]["online_rrc"] = {
        "scale": [0.6, 1.0], "ratio": [0.75, 4 / 3], "hflip": True, "temperature": 4.0,
        "teacher_backbone": "dinov2_vitb14", "teacher_resolution": 448,
        "teacher_weights_path": cfg["pretrained_state_path"], "hub_dir": str(tmp_path)}
    spec = cfg["method_params"]["online_rrc"]
    for override in ({"scale": [0.5, 1.0]}, {"ratio": [1, 1]}, {"hflip": False},
                     {"temperature": 2}, {"teacher_resolution": 352}, {"teacher_backbone": "tv_vit_b16"}):
        with pytest.raises(ValueError, match="online_rrc"):
            train.validate_config({**cfg, "method_params": {"kd_weight": 0.25, "online_rrc": {**spec, **override}}})
    unsealed = tmp_path / "unsealed_manifest.json"
    unsealed.write_text(json.dumps({**json.loads(Path(cfg["manifest_path"]).read_text()), "test_sealed": False}))
    with pytest.raises(ValueError, match="sealed development manifest"):
        single_rrc.OnlineCropData({**cfg, "manifest_path": str(unsealed)})
    data = single_rrc.OnlineCropData(cfg)
    for epoch in (1, 2):
        data.epoch = epoch
        sample = data[0]
        _, row = data.rows[0]
        with views.load_oriented_rgb(data.image_root / row["path"]) as image:
            rng = single_rrc._generator("online-rrc", cfg["seed"], epoch, [row["image_id"]])
            box = single_rrc._crop_box(*image.size, rng)
            flip = rng.random() < 0.5
            pixels = views.to_float_tensor(image)
        for size, actual in [(352, sample["views"][0]), (448, sample["teacher_view"])]:
            crop = views.direct_view(pixels, box, size)
            assert torch.equal(actual, views.normalize(crop.flip(-1) if flip else crop))
        if epoch == 1:
            first = sample["views"]
        else:
            assert not torch.equal(first, sample["views"])

    class Encoder(nn.Module):
        def __init__(self, hub, weights):
            super().__init__()
            assert hub == str(tmp_path) and weights == cfg["pretrained_state_path"]
            self.offset = nn.Parameter(torch.ones(1))

        def forward_features(self, x):
            assert not self.training and not self.offset.requires_grad and not torch.is_grad_enabled()
            assert x.shape == (12, 3, 448, 448)
            channels = x.mean((-2, -1))
            return {"x_norm_clstoken": torch.cat((channels, self.offset.expand(len(x), 1)), dim=1)}

    data.epoch = 1
    order = epoch_order(len(data), cfg["seed"], 1)[:12]
    channels = torch.stack([data[i]["teacher_view"].mean((-2, -1)) for i in order])
    with np.load(cfg["formal_head_path"]) as head:
        expected = teacher.head_logits(torch.cat((channels, torch.ones(12, 1)), dim=1), head["W"], head["b"])
    actual_targets = []
    real_kd = losses.global_kd

    def capture(target, *args):
        actual_targets.append(target.clone())
        return real_kd(target, *args)

    monkeypatch.setattr(losses, "global_kd", capture)
    runs = []
    for name in ("first", "repeat"):
        rec = train.run_training({**cfg, "run_name": name}, device="cpu", num_workers=0,
                                 student_factory=BNStudent, teacher_factory=Encoder)
        assert rec["status"] == "completed" and rec["selected_epoch"] == 1
        directory = Path(cfg["output_dir"]) / name
        history = json.loads((directory / "history.json").read_text())
        assert history[0]["samples"] == 12
        with np.load(directory / "val_predictions_selected.npz") as predictions:
            runs.append(predictions["fused_probs"].copy())
    assert len(actual_targets) == 2
    for logits in actual_targets:
        torch.testing.assert_close(logits, torch.tensor(expected, dtype=torch.float32))
    np.testing.assert_array_equal(*runs)
