"""Development-only CPU student. Exported inference does not import this module."""
import torch
from torch import nn

from .contracts import ReliabilityError


class ReliabilityStudent(nn.Module):
    def __init__(self):
        super().__init__()
        self.body = nn.Sequential(nn.Linear(72, 64, device='cpu'), nn.ReLU(),
                                  nn.Linear(64, 32, device='cpu'), nn.ReLU())
        self.error_head = nn.Linear(32, 1, device='cpu')
        self.auxiliary_head = nn.Linear(32, 4, device='cpu')
        self.provenance = {'seed': 17, 'best_epoch': 0, 'fit_rows': 0}

    def forward(self, x, *, stop_gradient=False):
        if x.device.type != 'cpu' or x.ndim != 2 or x.shape[1] != 72 or not torch.isfinite(x).all():
            raise ReliabilityError('student expects finite CPU original-image features')
        shared = self.body(x)
        auxiliary_input = shared.detach() if stop_gradient else shared
        return self.error_head(shared).squeeze(-1), self.auxiliary_head(auxiliary_input)
