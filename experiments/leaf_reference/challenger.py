"""Independent fixed-feature detail reader and source-trained correction gate.

Attention weights describe aggregation, not lesion labels or causal evidence.
The encoder/cache and group-out-of-fold gate targets are owned by other modules.
"""
from itertools import chain
import math

METHOD_ID = 'leaf_challenger_v1'
CONDITIONS = ('preview', 'detail', 'fusion', 'correction')
GATE_FEATURE_DIM = 12


def _tensor(value, shape, name, *, device=None):
    import torch
    if (not isinstance(value, torch.Tensor) or value.ndim != len(shape)
            or value.numel() == 0 or value.dtype != torch.float32
            or any(n is not None and n != actual for n, actual in zip(shape, value.shape))
            or (device is not None and value.device != device)
            or not torch.isfinite(value).all()):
        raise ValueError(f'{name} requires finite float32 tensor with matching shape/device')


def build_challenger(*, feature_dim=576, hidden_dim=128):
    """Head-only model. No encoder, overview-conditioned detail, or hidden labels.

    mask[B,9] is boolean: True includes a region. The all-False bag returns
    zero detail logits/attention plus detail_available=False; forward/decide
    use preview fallback explicitly, without restoring any excluded region.
    """
    if any(type(n) is not int or n <= 0 for n in (feature_dim, hidden_dim)):
        raise ValueError('positive built-in integer feature/hidden dimensions required')
    import torch
    from torch import nn

    class Challenger(nn.Module):
        def __init__(self):
            super().__init__()
            self.feature_dim = feature_dim
            self.hidden_dim = hidden_dim
            self.preview_head = nn.Sequential(nn.Linear(feature_dim, hidden_dim), nn.SiLU(), nn.Linear(hidden_dim, 3))
            self.detail_features = nn.Sequential(nn.Linear(feature_dim, hidden_dim), nn.SiLU())
            self.detail_classifier = nn.Linear(hidden_dim, 3)
            self.detail_attention = nn.Linear(hidden_dim, 3)
            self.gate_head = nn.Sequential(nn.Linear(GATE_FEATURE_DIM, hidden_dim), nn.SiLU(), nn.Linear(hidden_dim, 1))

        def base_parameters(self):
            return chain(self.preview_head.parameters(), self.detail_features.parameters(),
                         self.detail_classifier.parameters(), self.detail_attention.parameters())

        def gate_parameters(self):
            return self.gate_head.parameters()

        def _check(self, value, shape, name):
            _tensor(value, shape, name, device=next(self.parameters()).device)

        def preview(self, overview):
            self._check(overview, (None, feature_dim), 'overview')
            logits = self.preview_head(overview)
            self._check(logits, (overview.shape[0], 3), 'preview logits')
            return logits

        def detail(self, regions, mask=None):
            self._check(regions, (None, 9, feature_dim), 'regions')
            batch = regions.shape[0]
            if mask is None:
                mask = torch.ones(batch, 9, dtype=torch.bool, device=regions.device)
            if (not isinstance(mask, torch.Tensor) or mask.dtype != torch.bool
                    or mask.shape != (batch, 9) or mask.device != regions.device):
                raise ValueError('region mask must be boolean [B,9] on the feature device')
            available = mask.any(1)
            features = self.detail_features(regions)
            region_logits = self.detail_classifier(features)
            attention_logits = self.detail_attention(features)
            self._check(region_logits, (batch, 9, 3), 'region logits')
            self._check(attention_logits, (batch, 9, 3), 'attention logits')
            # Avoid softmax(all -inf): the sentinel row is then multiplied by
            # the original all-zero mask, so it contributes neither data nor grad.
            scores = attention_logits.masked_fill(~mask[:, :, None], -torch.inf)
            scores = torch.where(available[:, None, None], scores, torch.zeros_like(scores))
            attention = scores.softmax(dim=1) * mask[:, :, None]
            logits = (attention * region_logits).sum(dim=1)
            self._check(logits, (batch, 3), 'detail logits')
            return dict(logits=logits, attention=attention, region_logits=region_logits,
                        detail_available=available, included_fraction=mask.float().mean(1))

        def forward(self, overview, regions, mask=None):
            preview_logits = self.preview(overview)
            self._check(regions, (overview.shape[0], 9, feature_dim), 'regions')
            detail = self.detail(regions, mask)
            p = preview_logits.softmax(-1)
            d = detail['logits'].softmax(-1)
            d = torch.where(detail['detail_available'][:, None], d, p)
            fusion = torch.where(detail['detail_available'][:, None], (p + d) * .5, p)
            entropy = lambda probabilities: -(probabilities * probabilities.clamp_min(1e-30).log()).sum(-1, keepdim=True)
            # Fixed order: p[3],d[3],|p-d|[3],H(p),H(d),included_fraction.
            gate_features = torch.cat((p, d, (p-d).abs(), entropy(p), entropy(d),
                                       detail['included_fraction'][:, None]), dim=1).detach()
            self._check(gate_features, (overview.shape[0], GATE_FEATURE_DIM), 'gate features')
            return dict(preview_logits=preview_logits, detail_logits=detail['logits'],
                        attention=detail['attention'], region_logits=detail['region_logits'],
                        fusion_probs=fusion, gate_features=gate_features,
                        detail_available=detail['detail_available'])

        def gate(self, gate_features):
            self._check(gate_features, (None, GATE_FEATURE_DIM), 'gate features')
            values = self.gate_head(gate_features.detach()).squeeze(-1)
            self._check(values, (gate_features.shape[0],), 'gate values')
            return values

    return Challenger()


def decide(outputs, gate_values, *, threshold=0.0):
    """Label-free first-index argmax; signed gate>threshold chooses fusion.

    Returns four {predictions:[B], scores:[B,3]} entries, gate_values:[B],
    actions:bool[B] (True=fusion), and detail_available:bool[B]. All excluded
    means all four reported scores use preview, with action False. Detail is
    explicitly unavailable in this case, not a standalone crop prediction.
    """
    import torch
    if type(threshold) not in (int, float) or not math.isfinite(threshold):
        raise ValueError('finite built-in threshold required')
    if not isinstance(outputs, dict) or not all(k in outputs for k in
            ('preview_logits', 'detail_logits', 'fusion_probs', 'detail_available')):
        raise ValueError('complete Challenger outputs required')
    preview = outputs['preview_logits']
    _tensor(preview, (None, 3), 'preview logits')
    batch, device = preview.shape[0], preview.device
    _tensor(outputs['detail_logits'], (batch, 3), 'detail logits', device=device)
    _tensor(outputs['fusion_probs'], (batch, 3), 'fusion probabilities', device=device)
    _tensor(gate_values, (batch,), 'gate values', device=device)
    available = outputs['detail_available']
    if (not isinstance(available, torch.Tensor) or available.dtype != torch.bool
            or available.shape != (batch,) or available.device != device):
        raise ValueError('detail availability must be boolean [B]')
    p = preview.softmax(-1)
    d = torch.where(available[:, None], outputs['detail_logits'].softmax(-1), p)
    fusion = torch.where(available[:, None], (p+d)*.5, p)
    if not torch.allclose(fusion, outputs['fusion_probs'], rtol=1e-5, atol=1e-6):
        raise ValueError('fusion probabilities differ from equal probability mean')
    actions = (gate_values > threshold) & available
    corrected = torch.where(actions[:, None], fusion, p)
    result = {name: dict(predictions=scores.argmax(-1), scores=scores)
              for name, scores in zip(CONDITIONS, (p, d, fusion, corrected))}
    return dict(result, gate_values=gate_values, actions=actions, detail_available=available)
