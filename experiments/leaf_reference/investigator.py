"""Paired active inspection: preview-only action scoring, shared crop encoder.

Regions are acquisition windows, not lesion boundaries or healthy references.
This module never acquires an image while scoring candidate actions. The runtime
owns acquisition/cache/stop policy; the trainer owns detached utility targets.
"""
import hashlib
import io
from itertools import combinations
import math
from pathlib import Path

METHOD_ID = 'leaf_investigator_v1'
BOXES = tuple((x, y, x + .5, y + .5) for y in (0., .25, .5) for x in (0., .25, .5))
PAIRS = tuple(combinations(range(9), 2))
ENCODER_SHA256 = '047dcff4addef86ea5bc2eff13c9614dc11f47ab1160d0a71a25e7db994f4e1f'


def _bounds(box, width, height):
    x0, y0, x1, y1 = box
    return math.floor(x0*width), math.floor(y0*height), math.ceil(x1*width), math.ceil(y1*height)


def _oriented(image):
    from PIL import Image, ImageOps
    if not isinstance(image, Image.Image) or min(image.size) < 1:
        raise ValueError('nonempty PIL image required')
    return ImageOps.exif_transpose(image).convert('RGB')


def _rgb_tensor(image, size):
    if type(size) is not int or not 64 <= size <= 512:
        raise ValueError('investigator image size must be 64..512')
    import numpy as np
    import torch
    from PIL import Image
    resized = image.resize((size, size), Image.Resampling.BILINEAR)
    rgb = np.asarray(resized, dtype=np.float32).transpose(2, 0, 1) / 255.0
    return torch.from_numpy(np.ascontiguousarray(rgb))


def prepare_canvas(image, *, size=224):
    """Oriented whole-image preview, RGB float32 [3,size,size] in [0,1]."""
    return _rgb_tensor(_oriented(image), size)


def prepare_region(image, region_id, *, size=224):
    """Crop ORIGINAL oriented pixels with floor/ceil bounds, then resize.

    Callers must pass the original photograph, never the upsampled preview.
    Normalized boxes overlap and can contain background or multiple leaves.
    """
    if type(region_id) is not int or not 0 <= region_id < len(BOXES):
        raise ValueError('region_id must be an integer in 0..8')
    rgb = _oriented(image)
    crop = rgb.crop(_bounds(BOXES[region_id], *rgb.size))
    return _rgb_tensor(crop, size)


def _initializer_bytes(path):
    path = Path(path).absolute()
    if path.resolve() != path or not path.is_file():
        raise ValueError('initializer must be a real local regular file')
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != ENCODER_SHA256:
        raise ValueError('initializer SHA256 mismatch')
    return raw


def build_investigator_model(*, encoder_weights=None):
    """Build one shared MobileNet encoder; None is generated-test/random init.

    Real fitting requires the pinned local ImageNet initializer in the trainer.
    All selector parameters are in action_head, enabling a frozen classifier and
    encoder during stage 2. Eval mode is also needed to freeze BatchNorm state.
    """
    raw = _initializer_bytes(encoder_weights) if encoder_weights is not None else None
    import torch
    from torch import nn
    from torchvision.models import mobilenet_v3_small

    class Investigator(nn.Module):
        def __init__(self):
            super().__init__()
            backbone = mobilenet_v3_small(weights=None)
            if raw is not None:
                backbone.load_state_dict(torch.load(io.BytesIO(raw), map_location='cpu',
                                                    weights_only=True), strict=True)
            self.encoder = backbone.features
            self.projection = nn.Conv2d(576, 64, kernel_size=1)
            self.preview_state = nn.Linear(64, 64)
            self.pair_fusion = nn.Sequential(nn.Linear(128, 64), nn.SiLU())
            self.state_update = nn.GRUCell(64, 64)
            self.classifier = nn.Linear(64, 3)
            # Full three-class alternatives plus state and symmetric preview-pair
            # features. Unbounded scalar output can represent harmful acquisitions.
            self.action_head = nn.Sequential(nn.Linear(195, 64), nn.SiLU(), nn.Linear(64, 1))
            self.register_buffer('mean', torch.tensor([.485, .456, .406]).reshape(1, 3, 1, 1))
            self.register_buffer('std', torch.tensor([.229, .224, .225]).reshape(1, 3, 1, 1))

        def _check(self, value, shape, name):
            if (not isinstance(value, torch.Tensor) or value.ndim != len(shape)
                    or value.numel() == 0 or any(n is not None and n != actual
                                              for n, actual in zip(shape, value.shape))
                    or not value.is_floating_point() or not torch.isfinite(value).all()
                    or value.device != self.mean.device or value.dtype != self.mean.dtype):
                raise ValueError(f'invalid {name} shape, finite values, dtype or device')

        def _features(self, rgb):
            self._check(rgb, (None, 3, None, None), 'RGB')
            if min(rgb.shape[2:]) < 64 or max(rgb.shape[2:]) > 512 or (rgb < 0).any() or (rgb > 1).any():
                raise ValueError('expected RGB in [0,1], spatial size64..512')
            features = self.projection(self.encoder((rgb - self.mean) / self.std))
            self._check(features, (rgb.shape[0], 64, None, None), 'encoded features')
            return features

        def _decision(self, state):
            self._check(state, (None, 64), 'state')
            logits = self.classifier(state)
            self._check(logits, (state.shape[0], 3), 'logits')
            return {'state': state, 'logits': logits}

        def preview(self, rgb):
            features = self._features(rgb)
            state = self.preview_state(features.mean((2, 3))).tanh()
            height, width = features.shape[2:]
            tokens = []
            for box in BOXES:
                x0, y0, x1, y1 = _bounds(box, width, height)
                tokens.append(features[:, :, y0:y1, x0:x1].mean((2, 3)))
            tokens = torch.stack(tokens, dim=1)
            self._check(tokens, (state.shape[0], 9, 64), 'preview tokens')
            return dict(self._decision(state), tokens=tokens)

        def encode_regions(self, rgb):
            return self._features(rgb).mean((2, 3))

        def update(self, state, pair_features):
            self._check(state, (None, 64), 'state')
            self._check(pair_features, (state.shape[0], 2, 64), 'pair features')
            first, second = pair_features.unbind(dim=1)
            fused = torch.cat(((first + second) * .5, (first - second).abs()), dim=-1)
            next_state = self.state_update(self.pair_fusion(fused), state)
            return self._decision(next_state)

        def score_actions(self, state, tokens, logits):
            """Rank all36 pairs from preview/state only, before crop acquisition.

            No labels, high-resolution inputs, encoding or hidden state mutation.
            Runtime masks already acquired pair IDs; training supplies utility
            supervision separately. All three disease alternatives remain present.
            """
            self._check(state, (None, 64), 'state')
            batch = state.shape[0]
            self._check(tokens, (batch, 9, 64), 'preview tokens')
            self._check(logits, (batch, 3), 'class alternatives')
            first = tokens[:, [i for i, _ in PAIRS]]
            second = tokens[:, [j for _, j in PAIRS]]
            inputs = torch.cat((state[:, None].expand(-1, 36, -1), (first + second) * .5,
                                (first - second).abs(), logits.softmax(-1)[:, None].expand(-1, 36, -1)), dim=-1)
            scores = self.action_head(inputs).squeeze(-1)
            self._check(scores, (batch, 36), 'action utilities')
            return scores

    return Investigator()
