"""Shared ten-view student encoders and class-specific detail pooling."""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from os import PathLike

import torch
from torch import nn

from .losses import N_VIEWS


def fused_probs(out: Mapping[str, torch.Tensor]) -> torch.Tensor:
    """Average the overview and pooled-detail class probabilities."""
    return (out["s_over"].softmax(dim=-1) + out["pooled"].softmax(dim=-1)) / 2


def predict(out: Mapping[str, torch.Tensor]) -> torch.Tensor:
    """Return the first class index attaining the largest fused probability."""
    return fused_probs(out).argmax(dim=-1)


class ViewStudent(nn.Module):
    """Encode one overview and nine crops with the same torchvision backbone.

    pretrained_state accepts a complete torchvision model state dict, in memory
    or in a local file. ResNet-18 requires an explicit sequence of residual
    stages to train. MobileNetV3-Small always trains feature blocks 8 onward.
    """

    fused_probs = staticmethod(fused_probs)
    predict = staticmethod(predict)

    def __init__(
        self,
        num_classes: int,
        backbone: str,
        pretrained_state: Mapping[str, torch.Tensor] | str | PathLike[str] | None = None,
        *,
        trainable_stages: Sequence[str] | None = None,
    ) -> None:
        super().__init__()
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

        if pretrained_state is not None:
            if isinstance(pretrained_state, (str, PathLike)):
                pretrained_state = torch.load(pretrained_state, map_location="cpu", weights_only=True)
            encoder.load_state_dict(pretrained_state, strict=True)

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
        self.overview_head = nn.Sequential(
            nn.Linear(feature_dim, 128), nn.SiLU(), nn.Linear(128, num_classes)
        )
        self.detail_features = nn.Sequential(nn.Linear(feature_dim, 128), nn.SiLU())
        self.detail_values = nn.Linear(128, num_classes)
        self.detail_scores = nn.Linear(128, num_classes)
        self.train()

    def train(self, mode: bool = True) -> ViewStudent:
        super().train(mode)
        if mode:
            for module in self.modules():
                if isinstance(module, nn.modules.batchnorm._BatchNorm):
                    module.eval()
        return self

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
