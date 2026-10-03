"""One-pass relative evidence and matched controls, without tissue-health claims.

Inputs are RGB floats in [0,1]; ImageNet normalization happens inside the model.
Imports stay lightweight until preprocessing/model construction is requested.
"""
from functools import lru_cache
import hashlib
import io
import json
from pathlib import Path

CONDITIONS = ('attention', 'uniform', 'shuffled', 'learned')
METHOD_ID = 'relative_leaf_evidence_v1'
ENCODER_SHA256 = '047dcff4addef86ea5bc2eff13c9614dc11f47ab1160d0a71a25e7db994f4e1f'
SHUFFLE_SEED = 20260923


def prepare_image(image, *, size, seed, image_id, epoch, training):
    """Orient/resize the admitted canvas; training adds only a 50% horizontal flip.

    The first SHA256 bit of JSON [seed,image_id,epoch] selects the flip, without
    consuming global RNG or depending on batch membership/condition/labels.
    """
    if (type(size) is not int or not 64 <= size <= 512 or type(seed) is not int or seed < 0
            or type(epoch) is not int or epoch < 0 or type(training) is not bool
            or type(image_id) is not str or not image_id):
        raise ValueError('invalid relative image configuration')
    import numpy as np
    import torch
    from PIL import Image, ImageOps

    if not isinstance(image, Image.Image) or min(image.size) < 1:
        raise ValueError('nonempty PIL image required')
    rgb = ImageOps.exif_transpose(image).convert('RGB')
    if training:
        identity = json.dumps([seed, image_id, epoch], ensure_ascii=True, separators=(',', ':'))
        if hashlib.sha256(identity.encode('ascii')).digest()[0] & 1:
            rgb = ImageOps.mirror(rgb)
    rgb = rgb.resize((size, size), Image.Resampling.BILINEAR)
    array = np.asarray(rgb, dtype=np.float32).transpose(2, 0, 1) / 255.0
    return torch.from_numpy(np.ascontiguousarray(array))


@lru_cache(maxsize=32)
def _neighbor_table(height, width, *, shuffled):
    """Eight-neighbor graph; -1 slots are masked, not counted as zero features.

    Shuffling relabels the *vertices* of the grid graph using SHA256-sorted flat
    indices (seed, height, width, index). It preserves the degree distribution,
    undirected edges and absence of self edges, but rewires spatial adjacency.
    It is not merely a permutation of eight slots (which would change nothing).
    Complete tiny graphs, e.g. 2x2, cannot be rewired this way; the 448px model
    uses a 14x14 graph. Tiny grids are useful only for numerical/software tests.
    """
    if (type(height) is not int or type(width) is not int or min(height, width) < 1
            or height * width < 2 or type(shuffled) is not bool):
        raise ValueError('at least two spatial cells required')
    rows = []
    for y in range(height):
        for x in range(width):
            rows.append(tuple((y + dy) * width + x + dx
                if 0 <= y + dy < height and 0 <= x + dx < width else -1
                for dy in (-1, 0, 1) for dx in (-1, 0, 1) if (dy, dx) != (0, 0)))
    if not shuffled:
        return tuple(rows)
    count = height * width
    permutation = sorted(range(count), key=lambda i: hashlib.sha256(
        f'{SHUFFLE_SEED}:{height}:{width}:{i}'.encode('ascii')).digest())

    def relabel(order):
        result = [None] * count
        for i, row in enumerate(rows):
            result[order[i]] = tuple(order[j] if j >= 0 else -1 for j in row)
        return tuple(result)

    result = relabel(permutation)
    if all(set(a) == set(b) for a, b in zip(rows, result)):
        # Deterministic fallback for a chance graph symmetry: exchange vertices
        # with different degree. Complete graphs have no such pair.
        other = next((i for i in range(1, count)
                      if sum(j >= 0 for j in rows[i]) != sum(j >= 0 for j in rows[0])), None)
        if other is not None:
            permutation = list(range(count))
            permutation[0], permutation[other] = permutation[other], permutation[0]
            result = relabel(permutation)
    return result


def _reference_layer(condition, *, channels):
    """Return context and normalized weights; weights are not lesion annotations."""
    if condition not in ('uniform', 'learned', 'shuffled'):
        raise ValueError('unknown reference operation')
    import torch
    from torch import nn

    class Reference(nn.Module):
        def __init__(self):
            super().__init__()
            if condition != 'uniform':
                self.query = nn.Linear(channels, channels, bias=False)
                self.key = nn.Linear(channels, channels, bias=False)

        def forward(self, features):
            batch, depth, height, width = features.shape
            table = torch.tensor(_neighbor_table(height, width, shuffled=condition == 'shuffled'),
                                 device=features.device, dtype=torch.long)
            valid = table >= 0
            cells = features.flatten(2).transpose(1, 2)
            neighbors = cells[:, table.clamp_min(0)]
            if condition == 'uniform':
                weights = valid.to(features.dtype)
                weights = (weights / weights.sum(-1, keepdim=True)).expand(batch, -1, -1)
            else:
                queries = self.query(cells).unsqueeze(2)
                keys = self.key(cells)[:, table.clamp_min(0)]
                scores = (queries * keys).sum(-1) / (depth ** .5)
                weights = scores.masked_fill(~valid, float('-inf')).softmax(-1)
            context = (weights.unsqueeze(-1) * neighbors).sum(2)
            return context.transpose(1, 2).reshape(batch, depth, height, width), weights

    return Reference()


def _initializer_bytes(path):
    """Authenticate the exact local initializer before deserializing its bytes."""
    path = Path(path).absolute()
    if path.resolve() != path or not path.is_file():
        raise ValueError('initializer must be a real local regular file')
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != ENCODER_SHA256:
        raise ValueError('initializer SHA256 mismatch')
    return raw


def build_relative_model(condition, *, encoder_weights=None):
    """Build a three-logit compact model; never fetch weights automatically.

    None is random initialization for generated tests/checkpoint reconstruction.
    Real fitting must supply the pinned initializer at its trainer boundary.
    Reset torch's seed before each mode to match shared-layer initialization.
    Normal valid operation produces finite logits. Return completed tensors even
    if nonfinite: training rejects them; prediction retains per-row error outcomes.
    Input validation and runtime exceptions still propagate unchanged.
    """
    if condition not in CONDITIONS:
        raise ValueError('unknown relative condition')
    raw = _initializer_bytes(encoder_weights) if encoder_weights is not None else None
    import torch
    from torch import nn
    from torchvision.models import mobilenet_v3_small

    class RelativeModel(nn.Module):
        def __init__(self):
            super().__init__()
            backbone = mobilenet_v3_small(weights=None)
            if raw is not None:
                backbone.load_state_dict(torch.load(io.BytesIO(raw), map_location='cpu',
                                                    weights_only=True), strict=True)
            self.encoder = backbone.features
            self.projection = nn.Conv2d(576, 64, kernel_size=1)
            self.evidence = nn.Sequential(nn.Linear(128, 64), nn.ReLU(), nn.Linear(64, 64), nn.ReLU())
            self.attention = nn.Linear(64, 1)
            self.classifier = nn.Linear(128, 3)
            # Construct optional parameters last: shared layers see the same RNG
            # sequence across modes. Uniform/attention have fewer active parameters.
            self.reference = None if condition == 'attention' else _reference_layer(condition, channels=64)
            self.condition = condition
            self.register_buffer('mean', torch.tensor([.485, .456, .406]).reshape(1, 3, 1, 1))
            self.register_buffer('std', torch.tensor([.229, .224, .225]).reshape(1, 3, 1, 1))

        def forward(self, rgb):
            if (not isinstance(rgb, torch.Tensor) or rgb.ndim != 4 or rgb.shape[0] < 1
                    or rgb.shape[1] != 3 or min(rgb.shape[2:]) < 64 or max(rgb.shape[2:]) > 512
                    or not rgb.is_floating_point() or not torch.isfinite(rgb).all()
                    or (rgb < 0).any() or (rgb > 1).any()):
                raise ValueError('expected finite RGB [B,3,H,W] in [0,1], spatial size 64..512')
            normalized = (rgb.to(dtype=self.mean.dtype) - self.mean) / self.std
            features = self.projection(self.encoder(normalized))
            absolute = features.flatten(2).mean(-1)
            if self.reference is None:
                local = features
            else:
                context, _ = self.reference(features)
                local = features - context
            cells = local.flatten(2).transpose(1, 2)
            evidence = self.evidence(torch.cat((cells, cells.abs()), dim=-1))
            attention = self.attention(evidence).softmax(dim=1)
            pooled = (attention * evidence).sum(dim=1)
            logits = self.classifier(torch.cat((pooled, absolute), dim=1))
            return logits

    return RelativeModel()
