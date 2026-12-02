from __future__ import annotations

import json

import pytest

pytest.importorskip("torchvision")

import torch
from torch import nn
from torchvision import models

from experiments.ravd.efficiency import count_macs, count_params, match_resolution, ten_view_macs
from experiments.ravd.students import ViewStudent


class SpatialReadout(nn.Module):
    def __init__(self):
        super().__init__()
        self.conv = nn.Conv2d(2, 4, (3, 2))
        self.grouped = nn.Conv2d(4, 6, 1, groups=2, bias=False).requires_grad_(False)
        self.depthwise = nn.Conv2d(6, 6, 3, padding=1, groups=6, bias=False)
        self.bn = nn.BatchNorm2d(6, affine=False)
        self.readout = nn.Linear(6, 5)

    def forward(self, x):
        x = self.depthwise(self.grouped(self.conv(x)))
        return self.readout(self.bn(x).relu().permute(0, 2, 3, 1))


def test_hand_counted_spatial_network():
    model = SpatialReadout()
    # The 3 x 4 spatial grid has 12 positions at every layer.
    # MACs per position are 4*2*3*2, 6*(4/2), 6*3*3, and 6*5.
    for batch_size in (1, 3):
        count = count_macs(model, torch.zeros(batch_size, 2, 5, 5))
        assert count["by_type"] == {"Conv2d": 1368, "Linear": 360}
        assert count["total"] == 1728
        assert "SE channel scaling" in count["excluded_ops"]
    # 52, 12, 54 and 35 parameters. Only the 12 grouped weights are frozen.
    assert count_params(model) == {"total": 153, "trainable": 141}
    assert model.bn.training and model.bn.num_batches_tracked.item() == 0


def test_hooks_and_mixed_training_modes_are_restored_on_failure():
    model = nn.Sequential(nn.Linear(3, 5), nn.Linear(4, 2))
    model[0].eval()
    before = [module.training for module in model.modules()]
    with pytest.raises(RuntimeError):
        count_macs(model, torch.zeros(1, 3))
    assert [module.training for module in model.modules()] == before
    assert all(not module._forward_hooks for module in model.modules())
    with pytest.raises(ValueError, match="batch"):
        count_macs(model, torch.empty(0, 3))


def test_flowers_ten_view_parameter_counts():
    assert count_params(ViewStudent(102, "mobilenet_v3_small")) == {"total": 1_114_194, "trainable": 953_474}


@pytest.mark.parametrize(("backbone", "feature_dim", "expected"), [
    ("mobilenet_v3_small", 576, 550_189_440),
    ("resnet18", 512, 18_136_755_200),
])
def test_ten_view_encoder_and_heads(backbone, feature_dim, expected):
    encoder = getattr(models, backbone)(weights=None)
    if backbone == "resnet18":
        encoder.fc = nn.Identity()
    else:
        encoder.classifier = nn.Identity()
    one_encoder = count_macs(encoder, torch.zeros(1, 3, 224, 224))["total"]
    overview = feature_dim * 128 + 128 * 200
    one_detail = feature_dim * 128 + 2 * 128 * 200
    assert ten_view_macs(200, backbone) == 10 * one_encoder + overview + 9 * one_detail == expected


# C=200, one original photograph, Conv2d and Linear MACs in torchvision 0.23.
# Columns are square side length, MobileNetV3-Large and EfficientNet-B0.
_CANDIDATE_MACS = (
    (96, 40_699_840, 71_330_272),
    (128, 71_067_520, 126_174_208),
    (160, 110_111_680, 196_687_840),
    (192, 157_832_320, 282_871_168),
    (224, 214_229_440, 384_724_192),
    (256, 279_303_040, 502_246_912),
    (288, 353_053_120, 635_439_328),
    (320, 435_479_680, 784_301_440),
    (352, 526_582_720, 948_833_248),
    (384, 626_362_240, 1_129_034_752),
    (416, 734_818_240, 1_324_905_952),
    (448, 851_950_720, 1_536_446_848),
    (480, 977_759_680, 1_763_657_440),
    (512, 1_112_245_120, 2_006_537_728),
    (544, 1_255_407_040, 2_265_087_712),
    (576, 1_407_245_440, 2_539_307_392),
    (608, 1_567_760_320, 2_829_196_768),
    (640, 1_736_951_680, 3_134_755_840),
)


@pytest.mark.parametrize(("single_backbone", "column", "small_match"), [
    ("mobilenet_v3_large", 1, 352),
    ("efficientnet_b0", 2, 256),
])
def test_cub_resolution_report(single_backbone, column, small_match):
    for backbone, expected_resolution in (("mobilenet_v3_small", small_match), ("resnet18", 640)):
        target = ten_view_macs(200, backbone)
        result = match_resolution(single_backbone, 200, target)
        table = [{"resolution": row[0], "macs": row[column], "relative_diff": abs(row[column] - target) / target}
                 for row in _CANDIDATE_MACS]
        best = min(table, key=lambda row: (abs(row["macs"] - target), row["resolution"]))
        assert result == {"target_macs": target, **best, "candidates": table}
        assert result["resolution"] == expected_resolution
        print(json.dumps({"num_classes": 200, "ten_view_backbone": backbone,
                          "single_backbone": single_backbone, **result}))


def test_match_selects_smaller_resolution_on_exact_tie():
    low, high = _CANDIDATE_MACS[:2]
    midpoint = (low[1] + high[1]) // 2
    result = match_resolution("mobilenet_v3_large", 200, midpoint, candidates=iter([high[0], low[0], high[0]]))
    rows = result["candidates"]
    assert [row["resolution"] for row in rows] == [low[0], high[0]]
    assert rows[0]["relative_diff"] == rows[1]["relative_diff"] > 0
    assert result["resolution"] == low[0] and result["macs"] == low[1]


@pytest.mark.parametrize(("target", "sizes"), [(0, [96]), (float("nan"), [96]), (500, []),
                                               (500, [-32]), (500, [True]), (500, [96.5])])
def test_invalid_match_inputs(target, sizes):
    with pytest.raises(ValueError):
        match_resolution("efficientnet_b0", 3, target, sizes)
