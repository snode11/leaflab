"""Version-two math. Fit-only class weights and context-preserving detail gates."""
from collections import Counter
import math
import random
import torch

from .data import LABELS, fit_rows
from .model import GatedLoRA

METHOD = 'leaflab_balanced_context_guidance_v2'
SEEDS = (17, 29, 43)
CONDITIONS = {
    'equal_uniform': ('uniform', False),
    'balanced_uniform': ('uniform', True),
    'equal_guided': ('guided', False),
    'balanced_guided': ('guided', True),
    'balanced_shuffled': ('shuffled', True),
}


def class_weights(manifest):
    rows = fit_rows(manifest)
    counts = Counter(row['label_id'] for row in rows)
    if set(counts) != set(LABELS):
        raise ValueError('all and only three Fit classes required')
    return {label: len(rows)/(len(LABELS)*counts[label]) for label in LABELS}


def view_gates(scores, mode, shuffle_seeds):
    scores = torch.as_tensor(scores, dtype=torch.float32).detach()
    if (scores.ndim != 2 or not 1 <= scores.shape[0] <= 8 or scores.shape[1] != 432
            or mode not in ('uniform', 'guided', 'shuffled')
            or len(shuffle_seeds) != scores.shape[0]
            or any(type(seed) is not int for seed in shuffle_seeds)
            or not torch.isfinite(scores).all() or (scores < 0).any() or (scores > 1).any()):
        raise ValueError('invalid three-view score geometry or mode')
    out = torch.ones_like(scores).reshape(-1, 3, 144)
    if mode != 'uniform':
        details = scores.reshape(-1, 3, 144)[:, 1:]
        out[:, 1:] = 1 + .5*(details-details.mean(-1, keepdim=True))
        if mode == 'shuffled':
            for row, seed in enumerate(shuffle_seeds):
                rng = random.Random(seed)
                for view in (1, 2):
                    order = list(range(144)); rng.shuffle(order)
                    out[row, view] = out[row, view, order]
    return out.reshape(-1, 432)


def weighted_loss(losses, labels, weights):
    if (losses.ndim != 1 or not 1 <= len(labels) <= 8 or len(losses) != len(labels)
            or set(weights) != set(LABELS)
            or any(label not in LABELS for label in labels)
            or any(not math.isfinite(w) or w <= 0 for w in weights.values())
            or not torch.isfinite(losses).all()):
        raise ValueError('invalid per-image class-weighted objective')
    return (losses*losses.new_tensor([weights[label] for label in labels])).mean()


class BalancedLoRA(GatedLoRA):
    """Same parameters/rank as v1; separate gate range, never a relaxed v1 loader."""
    def set_gate(self, gate):
        if (gate.ndim != 2 or not torch.isfinite(gate).all()
                or (gate < 0).any() or (gate > 1.5).any()):
            raise ValueError('invalid v2 token gate')
        self._gate = gate.detach()
