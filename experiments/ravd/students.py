"""Ten-view and single-view students for RAVD."""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from os import PathLike

import torch
from torch import nn

from .losses import N_VIEWS


# Number of indexed feature blocks in the supported torchvision architectures.
SINGLE_VIEW_BLOCKS = {"mobilenet_v3_large": 17, "efficientnet_b0": 9, "swin_t": 8}


def fused_probs(out: Mapping[str, torch.Tensor]) -> torch.Tensor:
    """Average the overview and pooled-detail class probabilities."""
    return (out["s_over"].softmax(dim=-1) + out["pooled"].softmax(dim=-1)) / 2


def predict(out: Mapping[str, torch.Tensor]) -> torch.Tensor:
    """Return the first class index attaining the largest fused probability."""
    return fused_probs(out).argmax(dim=-1)


def _load_pretrained(encoder, pretrained_state):
    if pretrained_state is not None:
        if isinstance(pretrained_state, (str, PathLike)):
            pretrained_state = torch.load(pretrained_state, map_location="cpu", weights_only=True)
        encoder.load_state_dict(pretrained_state, strict=True)


def _overview_head(feature_dim: int, num_classes: int) -> nn.Sequential:
    return nn.Sequential(nn.Linear(feature_dim, 128), nn.SiLU(), nn.Linear(128, num_classes))


class _Student(nn.Module):
    fused_probs = staticmethod(fused_probs)
    predict = staticmethod(predict)

    def __init__(self, *, freeze_bn: bool = True):
        super().__init__()
        self.freeze_bn = freeze_bn

    def train(self, mode: bool = True) -> _Student:
        super().train(mode)
        if mode and self.freeze_bn:
            for module in self.modules():
                if isinstance(module, nn.modules.batchnorm._BatchNorm):
                    module.eval()
        return self


class ViewStudent(_Student):
    """Encode one overview and nine crops with the same torchvision backbone.

    pretrained_state accepts a complete torchvision model state dict, in memory
    or in a local file. ResNet-18 requires an explicit sequence of residual
    stages to train. MobileNetV3-Small always trains feature blocks 8 onward.
    """

    def __init__(
        self,
        num_classes: int,
        backbone: str,
        pretrained_state: Mapping[str, torch.Tensor] | str | PathLike[str] | None = None,
        *,
        trainable_stages: Sequence[str] | None = None,
        freeze_bn: bool = True,
    ) -> None:
        super().__init__(freeze_bn=freeze_bn)
        from torchvision import models

        if num_classes < 1:
            raise ValueError("num_classes must be positive")
        if backbone == "mobilenet_v3_small":
            if trainable_stages is not None:
                raise ValueError("mobilenet_v3_small has a fixed trainable range")
            encoder = models.mobilenet_v3_small(weights=None)
        elif backbone == "resnet18":
            if trainable_stages is None:
                raise TypeError("resnet18 requires an explicit trainable_stages sequence")
            selected_stages = frozenset(trainable_stages)
            if isinstance(trainable_stages, str) or not selected_stages.issubset(
                ("layer1", "layer2", "layer3", "layer4")
            ):
                raise ValueError("trainable_stages must be a sequence of layer1 through layer4 names")
            encoder = models.resnet18(weights=None)
        else:
            raise ValueError(f"unsupported backbone: {backbone!r}")

        _load_pretrained(encoder, pretrained_state)

        if backbone == "mobilenet_v3_small":
            feature_dim = encoder.classifier[0].in_features
            encoder.classifier = nn.Identity()
            encoder.features[:8].requires_grad_(False)
        else:
            feature_dim = encoder.fc.in_features
            encoder.fc = nn.Identity()
            for name, stage in encoder.named_children():
                stage.requires_grad_(name in selected_stages)

        self.encoder = encoder
        self.overview_head = _overview_head(feature_dim, num_classes)
        self.detail_features = nn.Sequential(nn.Linear(feature_dim, 128), nn.SiLU())
        self.detail_values = nn.Linear(128, num_classes)
        self.detail_scores = nn.Linear(128, num_classes)
        self.train()

    def forward(self, views: torch.Tensor) -> dict[str, torch.Tensor]:
        if views.shape[1:] != (N_VIEWS, 3, 224, 224):
            raise ValueError("expected views with shape (B, 10, 3, 224, 224)")
        features = self.encoder(views.flatten(0, 1)).unflatten(0, (views.shape[0], N_VIEWS))
        s_over = self.overview_head(features[:, 0])
        details = self.detail_features(features[:, 1:])
        values = self.detail_values(details)
        attention = self.detail_scores(details).softmax(dim=1)
        pooled = (attention * values).sum(dim=1)
        return {"s_over": s_over, "s_det": values, "pooled": pooled, "attention": attention}


def validate_single_view_stages(backbone: str, trainable_stages: int) -> None:
    blocks = SINGLE_VIEW_BLOCKS[backbone]
    if type(trainable_stages) is not int or not 0 <= trainable_stages < blocks:
        raise ValueError(f"{backbone} trainable_stages must be an integer from 0 to {blocks - 1}")


class SingleViewStudent(_Student):
    """Encode one square overview. trainable_stages indexes the first trainable feature block."""

    def __init__(
        self,
        num_classes: int,
        backbone: str,
        pretrained_state: Mapping[str, torch.Tensor] | str | PathLike[str] | None = None,
        *,
        trainable_stages: int,
        freeze_bn: bool = True,
    ) -> None:
        super().__init__(freeze_bn=freeze_bn)
        from torchvision import models

        if num_classes < 1:
            raise ValueError("num_classes must be positive")
        if backbone not in SINGLE_VIEW_BLOCKS:
            raise ValueError(f"unsupported single-view backbone: {backbone!r}")
        validate_single_view_stages(backbone, trainable_stages)
        encoder = getattr(models, backbone)(weights=None)
        _load_pretrained(encoder, pretrained_state)
        self.backbone = backbone
        if backbone == "swin_t":
            feature_dim = encoder.head.in_features
            encoder.head = nn.Identity()
        else:
            feature_dim = encoder.features[-1].out_channels
            encoder.classifier = nn.Identity()
        encoder.features[:trainable_stages].requires_grad_(False)
        self.encoder = encoder
        self.overview_head = _overview_head(feature_dim, num_classes)
        self.train()

    @staticmethod
    def _overview_pixels(views: torch.Tensor) -> torch.Tensor:
        if (views.ndim != 5 or views.shape[1:3] != (1, 3)
                or views.shape[-1] != views.shape[-2] or views.shape[-1] < 1):
            raise ValueError("expected views with shape (B, 1, 3, r, r) and positive resolution")
        return views[:, 0]

    def forward_with_features(self, views: torch.Tensor) -> tuple[dict[str, torch.Tensor], torch.Tensor]:
        """Return overview logits and their final BCHW feature map in one encoding."""
        features = self.encoder.features(self._overview_pixels(views))
        if self.backbone == "swin_t":
            features = self.encoder.permute(self.encoder.norm(features))
        logits = self.overview_head(self.encoder.avgpool(features).flatten(1))
        return {"s_over": logits, "pooled": logits}, features

    def forward(self, views: torch.Tensor) -> dict[str, torch.Tensor]:
        logits = self.overview_head(self.encoder(self._overview_pixels(views)))
        return {"s_over": logits, "pooled": logits}


def build_student(num_classes: int, backbone: str,
                  pretrained_state: Mapping[str, torch.Tensor] | str | PathLike[str] | None = None,
                  *, trainable_stages: int | Sequence[str] | None = None, freeze_bn: bool = True) -> _Student:
    """Build the configured student with its backbone-specific trainable range."""
    student = SingleViewStudent if backbone in SINGLE_VIEW_BLOCKS else ViewStudent
    return student(num_classes, backbone, pretrained_state, trainable_stages=trainable_stages, freeze_bn=freeze_bn)
