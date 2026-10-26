"""Trainable scorer and spatially gated value-projection LoRA; no model downloads."""
import math
import torch
from torch import nn
from torch.nn import functional as F

CONDITIONS = ('whole_lora', 'grid_lora', 'random_lora', 'visual_lora', 'region_lora')


class RegionScorer(nn.Module):
    def __init__(self):
        super().__init__()
        self.network = nn.Sequential(nn.Conv2d(3,16,3,2,1), nn.ReLU(),
            nn.Conv2d(16,32,3,2,1), nn.ReLU(), nn.Conv2d(32,64,3,2,1), nn.ReLU(),
            nn.AdaptiveAvgPool2d((12,12)), nn.Conv2d(64,1,1))

    def forward(self, pixels):
        return self.network(pixels).squeeze(1)


def scorer_loss(logits, target):
    if logits.shape != target.shape or not torch.isfinite(target).all() or (target < 0).any() or (target > 1).any():
        raise ValueError('invalid annotation target')
    probability = logits.sigmoid()
    dice = 1 - (2*(probability*target).sum((-2,-1))+1)/(probability.sum((-2,-1))+target.sum((-2,-1))+1)
    return F.binary_cross_entropy_with_logits(logits, target) + dice.mean()


class GatedLoRA(nn.Module):
    def __init__(self, base, rank=8, alpha=16):
        super().__init__()
        if not isinstance(base, nn.Linear) or rank <= 0 or alpha <= 0:
            raise ValueError('invalid adapter')
        self.base = base
        base.requires_grad_(False)
        self.a = nn.Parameter(base.weight.new_empty(rank, base.in_features))
        self.b = nn.Parameter(base.weight.new_zeros(base.out_features, rank))
        nn.init.kaiming_uniform_(self.a, a=math.sqrt(5))
        self.scale = alpha/rank
        self._gate = None

    def set_gate(self, gate):
        if gate.ndim != 2 or not torch.isfinite(gate).all() or (gate < 0).any() or (gate > 1).any():
            raise ValueError('invalid token gate')
        self._gate = gate.detach()

    def clear_gate(self):
        self._gate = None

    def forward(self, value):
        if self._gate is None or value.ndim != 3 or self._gate.shape != value.shape[:2]:
            raise ValueError('explicit token-aligned gate required')
        residual = F.linear(F.linear(value, self.a), self.b)
        return self.base(value) + residual * self._gate.to(value).unsqueeze(-1) * self.scale


def token_gate(ids, image_token_id, scores, condition):
    if condition not in CONDITIONS or ids.ndim != 2:
        raise ValueError('unknown condition or input geometry')
    positions = ids == image_token_id
    scores = torch.as_tensor(scores, device=ids.device, dtype=torch.float32).reshape(-1)
    if scores.numel() != positions.sum().item() or not torch.isfinite(scores).all() or (scores < 0).any() or (scores > 1).any():
        raise ValueError('image score/token mismatch')
    gate = torch.ones_like(ids, dtype=torch.float32) if condition == 'whole_lora' else positions.float()
    if condition == 'region_lora':
        gate[positions] = .25 + .75*scores
    return gate


def install_adapters(model, *, seed=17, layers=36):
    expected = [f'model.language_model.layers.{i}.self_attn.v_proj' for i in range(layers)]
    actual = [n for n, m in model.named_modules() if n.startswith('model.language_model.layers.') and n.endswith('.self_attn.v_proj')]
    if set(actual) != set(expected):
        raise ValueError('Qwen language value-projection identity mismatch')
    model.requires_grad_(False)
    torch.manual_seed(seed)
    adapters = []
    for name in expected:
        parent_name, child = name.rsplit('.', 1)
        parent = model.get_submodule(parent_name)
        adapter = GatedLoRA(getattr(parent, child))
        setattr(parent, child, adapter); adapters.append(adapter)
    return adapters
