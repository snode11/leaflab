"""Detached crop-stability features and a small preview/detail probability mixer.

Crop removal changes the aggregation bag, not physical pixels. Its outputs are
bag predictions, not independently supervised crop labels or causal evidence.
Torch is imported only when these generated-tensor operations are called.
"""
import math

from .challenger import _tensor

FEATURE_DIM = 21


def _log_probabilities(value, batch=None, *, device=None):
    import torch
    _tensor(value, (batch, 3), 'log probabilities', device=device)
    if not torch.allclose(value.logsumexp(-1), torch.zeros_like(value[:, 0]), atol=1e-5):
        raise ValueError('normalized log probabilities required')


def probe_evidence(base, overview, regions):
    """Return six detached tensors from the full nine-region frozen base.

    log_p/log_d:[B,3]; confidence:[B,12]; stress:[B,9];
    removal_delta/leave_one_out:[B,9,3]. Every exclusion recomputes the
    existing masked detail head. No labels or training statistics enter here.
    """
    import torch
    if base.training:
        raise ValueError('base must be in evaluation mode')
    _tensor(overview, (None, base.feature_dim), 'overview')
    batch = overview.shape[0]
    _tensor(regions, (batch, 9, base.feature_dim), 'regions', device=overview.device)
    # no_grad produces ordinary detached tensors usable in policy training.
    with torch.no_grad():
        log_p = base.preview(overview).log_softmax(-1)
        log_d = base.detail(regions)['logits'].log_softmax(-1)
        _log_probabilities(log_p)
        _log_probabilities(log_d, batch, device=overview.device)
        p, d = log_p.exp(), log_d.exp()
        omitted = []
        for index in range(9):
            mask = torch.ones(batch, 9, dtype=torch.bool, device=regions.device)
            mask[:, index] = False
            omitted.append(base.detail(regions, mask)['logits'].softmax(-1))
        leave_one_out = torch.stack(omitted, 1)
        delta = d[:, None] - leave_one_out
        stress = torch.cat((delta.mean(1), delta.std(1, unbiased=False),
                            delta.abs().amax(1)), 1)
        log_f = torch.logaddexp(log_p, log_d) - math.log(2)
        hp = -(p * log_p).sum(-1, keepdim=True) / math.log(3)
        hd = -(d * log_d).sum(-1, keepdim=True) / math.log(3)
        js = .5 * (p * (log_p-log_f) + d * (log_d-log_f)).sum(-1, keepdim=True) / math.log(2)
        confidence = torch.cat((p, d, (p-d).abs(), hp, hd, js), 1)
        _tensor(confidence, (batch, 12), 'confidence')
        _tensor(stress, (batch, 9), 'stress')
        return dict(log_p=log_p.detach(), log_d=log_d.detach(),
                    confidence=confidence.detach(), stress=stress.detach(),
                    removal_delta=delta.detach(), leave_one_out=leave_one_out.detach())


def build_referee(*, use_stress=True):
    """22 nominal parameters; confidence-only has 13 effective parameters.

    Forward returns log_probs/probabilities:[B,3], alpha/logit:[B]. The
    probability path starts at exact equal fusion; stable logaddexp supplies
    the unclipped training loss even when float32 probabilities underflow.
    """
    if type(use_stress) is not bool:
        raise ValueError('use_stress must be a built-in bool')
    import torch
    from torch import nn
    from torch.nn import functional as functional

    class Referee(nn.Module):
        def __init__(self):
            super().__init__()
            self.use_stress = use_stress
            self.linear = nn.Linear(FEATURE_DIM, 1)
            nn.init.zeros_(self.linear.weight)
            nn.init.zeros_(self.linear.bias)

        def forward(self, pack):
            if not isinstance(pack, dict) or not all(
                    key in pack for key in ('log_p', 'log_d', 'confidence', 'stress')):
                raise ValueError('complete detached evidence pack required')
            device = self.linear.weight.device
            _log_probabilities(pack['log_p'], device=device)
            batch = pack['log_p'].shape[0]
            _log_probabilities(pack['log_d'], batch, device=device)
            _tensor(pack['confidence'], (batch, 12), 'confidence', device=device)
            _tensor(pack['stress'], (batch, 9), 'stress', device=device)
            confidence, stress = pack['confidence'].detach(), pack['stress'].detach()
            if not self.use_stress:
                stress = torch.zeros_like(stress)
            logit = self.linear(torch.cat((confidence, stress), 1)).squeeze(-1)
            _tensor(logit, (batch,), 'referee logit')
            alpha = logit.sigmoid()
            log_p, log_d = pack['log_p'].detach(), pack['log_d'].detach()
            log_probs = torch.logaddexp(functional.logsigmoid(-logit)[:, None] + log_p,
                                        functional.logsigmoid(logit)[:, None] + log_d)
            probabilities = (1-alpha[:, None])*log_p.exp() + alpha[:, None]*log_d.exp()
            return dict(log_probs=log_probs, probabilities=probabilities,
                        alpha=alpha, logit=logit)

    return Referee()


def referee_loss(output, truth, weights):
    """Normalized weighted NLL only: no shrinkage, probability floor or penalty.

    Reported metrics may separately use their documented probability floor.
    Weight construction/OOF ancestry belongs to the training owner, not here.
    """
    import torch
    if not isinstance(output, dict) or not all(
            key in output for key in ('log_probs', 'probabilities', 'alpha', 'logit')):
        raise ValueError('complete referee output required')
    log_probs = output['log_probs']
    _log_probabilities(log_probs)
    batch, device = log_probs.shape[0], log_probs.device
    _tensor(output['probabilities'], (batch, 3), 'probabilities', device=device)
    _tensor(output['alpha'], (batch,), 'alpha', device=device)
    _tensor(output['logit'], (batch,), 'logit', device=device)
    if (not torch.allclose(output['probabilities'], log_probs.exp(), atol=1e-6, rtol=1e-5)
            or (output['probabilities'] < 0).any() or (output['probabilities'] > 1).any()
            or (output['alpha'] < 0).any() or (output['alpha'] > 1).any()):
        raise ValueError('inconsistent probabilities or invalid mixture weight')
    if (not isinstance(truth, torch.Tensor) or truth.dtype != torch.int64
            or truth.shape != (batch,) or truth.device != device
            or (truth < 0).any() or (truth > 2).any()):
        raise ValueError('true labels must be int64 [B] in 0..2')
    _tensor(weights, (batch,), 'weights', device=device)
    if (weights < 0).any() or weights.sum() <= 0 or not torch.isfinite(weights.sum()):
        raise ValueError('nonnegative weights with finite positive sum required')
    nll = -log_probs.gather(1, truth[:, None]).squeeze(1)
    weights = weights.detach()
    return (weights*nll).sum() / weights.sum()
