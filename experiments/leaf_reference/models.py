"""One compact encoder; raw_pair shares its weights across two forward passes."""
from .transforms import MODES


def build_model(mode, num_classes=3, pretrained=False):
    if mode not in MODES or type(num_classes) is not int or num_classes != 3:
        raise ValueError("expected one of five modes and the three supported classes")
    if pretrained is not False:
        raise ValueError("automatic weights download disabled; load a declared local checkpoint")
    import torch
    from torch import nn
    from torchvision.models import mobilenet_v3_small

    class CompactModel(nn.Module):
        def __init__(self):
            super().__init__()
            backbone = mobilenet_v3_small(weights=None)
            self.encoder = backbone.features
            self.pool = nn.AdaptiveAvgPool2d(1)
            self.mode = mode
            dimension = 576 * (2 if mode == "raw_pair" else 1)
            self.head = nn.Sequential(nn.Linear(dimension, 1024), nn.Hardswish(),
                                      nn.Dropout(p=0.2), nn.Linear(1024, num_classes))

        def forward(self, inputs):
            channels = 6 if self.mode == "raw_pair" else 3
            if inputs.ndim != 4 or inputs.shape[1] != channels:
                raise ValueError("model input channels do not match mode")
            concern = self.pool(self.encoder(inputs[:, :3])).flatten(1)
            if self.mode == "raw_pair":
                reference = self.pool(self.encoder(inputs[:, 3:])).flatten(1)
                concern = torch.cat((concern, reference), dim=1)
            return self.head(concern)

    return CompactModel()
