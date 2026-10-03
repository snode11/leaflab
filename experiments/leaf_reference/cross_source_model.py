"""Matched whole/detail classifiers with auxiliary bag-level contrastive learning.

Only encoder freeze and training objective differ between arms. Prediction is
always equal probability fusion; crop attention is not a crop disease label.
All ML imports are lazy, and no initializer is acquired implicitly.
"""
import io
from itertools import chain
import math

from .challenger import _tensor
from .investigator import _initializer_bytes

ARMS = ('frozen', 'finetune', 'supcon', 'cross_source')
FEATURE_DIM = 576
EMBEDDING_DIM = 128


def build_cross_source_model(encoder_weights, *, arm, synthetic=False, seed=20260926):
    """Build identical heads/projection; tune only encoder feature blocks 8+.

    Real fitting requires the pinned local initializer. An authenticated loader
    may construct with synthetic=True/None then strictly replace the COMPLETE
    state; its receipt and real image-size checks remain the loader's authority.
    The factory preserves caller CPU RNG state and never downloads weights.
    """
    if type(arm) is not str or arm not in ARMS or type(synthetic) is not bool:
        raise ValueError('known cross-source arm and explicit synthetic flag required')
    if type(seed) is not int or not 0 <= seed < 2**63:
        raise ValueError('nonnegative bounded integer seed required')
    if encoder_weights is None and not synthetic:
        raise ValueError('real fitting requires the pinned local initializer')
    raw = _initializer_bytes(encoder_weights) if encoder_weights is not None else None
    import torch
    from torch import nn
    from torch.nn import functional as F
    from torchvision.models import mobilenet_v3_small

    class CrossSourceModel(nn.Module):
        def __init__(self):
            super().__init__()
            self.arm = arm
            self.synthetic = synthetic
            backbone = mobilenet_v3_small(weights=None)
            if raw is not None:
                backbone.load_state_dict(torch.load(io.BytesIO(raw), map_location='cpu',
                                                    weights_only=True), strict=True)
            self.encoder = nn.Sequential(backbone.features, nn.AdaptiveAvgPool2d(1), nn.Flatten())
            self.encoder.requires_grad_(False)
            if arm != 'frozen':
                self.encoder[0][8:].requires_grad_(True)
            # Same independent preview/detail architecture as Challenger, no gate.
            self.preview_head = nn.Sequential(nn.Linear(FEATURE_DIM, 128), nn.SiLU(), nn.Linear(128, 3))
            self.detail_features = nn.Sequential(nn.Linear(FEATURE_DIM, 128), nn.SiLU())
            self.detail_classifier = nn.Linear(128, 3)
            self.detail_attention = nn.Linear(128, 3)
            self.projection = nn.Linear(2*FEATURE_DIM, EMBEDDING_DIM)
            self.train()

        def train(self, mode=True):
            super().train(mode)
            if self.arm == 'frozen':
                self.encoder.eval()
            # Late BN affine coefficients can train; running statistics cannot.
            for layer in self.modules():
                if isinstance(layer, nn.modules.batchnorm._BatchNorm):
                    layer.eval()
            return self

        def encoder_parameters(self):
            return (p for p in self.encoder.parameters() if p.requires_grad)

        def head_parameters(self):
            modules = (self.preview_head, self.detail_features, self.detail_classifier,
                       self.detail_attention, self.projection)
            return (p for p in chain.from_iterable(layer.parameters() for layer in modules)
                    if p.requires_grad)

        def forward(self, views):
            _tensor(views, (None, 10, 3, None, None), 'normalized views',
                    device=self.projection.weight.device)
            height, width = views.shape[-2:]
            if (not 64 <= min(height, width) <= max(height, width) <= 512
                    or (not self.synthetic and (height, width) != (224, 224))):
                raise ValueError('real views require224 square; synthetic spatial bounds64..512')
            batch = views.shape[0]
            features = self.encoder(views.flatten(0, 1)).reshape(batch, 10, FEATURE_DIM)
            _tensor(features, (batch, 10, FEATURE_DIM), 'encoded views')
            whole, crops = features[:, 0], features[:, 1:]
            preview = self.preview_head(whole)
            crop_features = self.detail_features(crops)
            attention = self.detail_attention(crop_features).softmax(dim=1)
            detail = (attention*self.detail_classifier(crop_features)).sum(1)
            # Pool ORIGINAL 576-dimensional crop features with mean class attention.
            pooled = (crops*attention.mean(-1, keepdim=True)).sum(1)
            projected = self.projection(torch.cat((whole, pooled), 1))
            _tensor(projected, (batch, EMBEDDING_DIM), 'bag projection')
            if (projected.norm(dim=1) <= 1e-12).any():
                raise ValueError('nonzero bag projection required for L2 normalization')
            embedding = F.normalize(projected, dim=1)
            _tensor(preview, (batch, 3), 'preview logits')
            _tensor(detail, (batch, 3), 'detail logits')
            return dict(preview_logits=preview, detail_logits=detail,
                        fusion_probs=(preview.softmax(-1)+detail.softmax(-1))*.5,
                        embedding=embedding)

    with torch.random.fork_rng(devices=[]):
        torch.random.default_generator.manual_seed(seed)
        return CrossSourceModel()


def contrastive_loss(embedding, labels, sources, groups, *, mode, temperature=.1):
    """Mean anchor loss of mean positive log probabilities, with no detach.

    Self/same-group pairs are never candidates. Supcon uses all other groups;
    cross_source uses only different-source same-class positives and same-source
    different-class negatives. Every anchor must have both kinds of support.
    Caller uses balanced batches, so no inverse-cell weights are applied here.
    """
    import torch
    if type(mode) is not str or mode not in ('supcon', 'cross_source'):
        raise ValueError('contrastive mode must be supcon or cross_source')
    if (type(temperature) not in (int, float) or not math.isfinite(temperature)
            or temperature <= 0):
        raise ValueError('positive finite temperature required')
    _tensor(embedding, (None, EMBEDDING_DIM), 'normalized bag embedding')
    batch, device = embedding.shape[0], embedding.device
    if not torch.allclose(embedding.norm(dim=1), torch.ones(batch, device=device), atol=1e-4):
        raise ValueError('L2-normalized bag embeddings required')
    for value, name, upper in ((labels, 'labels', 3), (sources, 'sources', 2)):
        if (not isinstance(value, torch.Tensor) or value.dtype != torch.int64
                or value.shape != (batch,) or value.device != device
                or (value < 0).any() or (value >= upper).any()):
            raise ValueError(f'{name} require ordered integer identities on embedding device')
    if (type(groups) is not list or len(groups) != batch
            or any(type(group) is not str or not group.strip() for group in groups)):
        raise ValueError('nonempty group-string list aligned to embeddings required')
    different_group = torch.tensor([[a != b for b in groups] for a in groups],
                                   dtype=torch.bool, device=device)
    same_class = labels[:, None] == labels[None, :]
    same_source = sources[:, None] == sources[None, :]
    positive = different_group & same_class
    negative = different_group & ~same_class
    if mode == 'cross_source':
        positive = positive & ~same_source
        negative = negative & same_source
    if not positive.any(1).all() or not negative.any(1).all():
        raise ValueError('each anchor requires positive and negative pair support')
    logits = (embedding @ embedding.T)/temperature
    _tensor(logits, (batch, batch), 'contrastive similarities')
    normalizer = logits.masked_fill(~(positive | negative), -torch.inf).logsumexp(1)
    # Mask after subtraction; never multiply zero by an excluded -infinity.
    positive_nll = (normalizer[:, None]-logits).masked_fill(~positive, 0)
    return (positive_nll.sum(1)/positive.sum(1)).mean()
