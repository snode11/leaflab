"""Bounded synthetic CPU training; no scientific sweep or pretrained loading."""
from dataclasses import dataclass
import math
import numpy as np
import torch
from torch.nn import functional as F

from leaflab.reliability.contracts import ReliabilityError, validate_roles
from leaflab.reliability.network import ReliabilityStudent


def correctness_targets(records, outputs):
    records, outputs = tuple(records), tuple(outputs)
    validate_roles(records)
    if len(records) != len(outputs) or any(r.role not in ('fit', 'tune') for r in records):
        raise ReliabilityError('correctness supervision requires fitting or tuning rows')
    if any((r.sample_id, r.group_id) != (o.sample_id, o.group_id) for r, o in zip(records, outputs)):
        raise ReliabilityError('correctness record/output identity mismatch')
    return np.array([int(o.decision != r.label) for r, o in zip(records, outputs)], dtype=np.float32)


def loss_terms(logits, errors, auxiliary, targets, valid, auxiliary_weight):
    if isinstance(auxiliary_weight, bool) or not math.isfinite(auxiliary_weight) or auxiliary_weight < 0:
        raise ReliabilityError('invalid auxiliary weight')
    if logits.ndim != 1 or logits.shape != errors.shape or len(logits) == 0:
        raise ReliabilityError('invalid correctness loss shape')
    if auxiliary.shape != (len(logits), 4) or targets.shape != auxiliary.shape or valid.shape != auxiliary.shape:
        raise ReliabilityError('invalid auxiliary loss shape')
    if valid.dtype != torch.bool or any(t.device.type != 'cpu' for t in (logits, errors, auxiliary, targets, valid)):
        raise ReliabilityError('loss requires CPU tensors and boolean validity')
    if not all(torch.isfinite(t).all() for t in (logits, errors, auxiliary, targets)):
        raise ReliabilityError('nonfinite loss input')
    if not torch.all((errors == 0) | (errors == 1)):
        raise ReliabilityError('correctness target must be binary')
    bce = F.binary_cross_entropy_with_logits(logits, errors)
    aux = F.smooth_l1_loss(auxiliary[valid], targets[valid]) if valid.any() else auxiliary.sum() * 0
    return bce + auxiliary_weight * aux, bce, aux


@dataclass(frozen=True)
class TrainingResult:
    model: ReliabilityStudent
    seed: int
    best_epoch: int
    fit_rows: int
    tune_bce: float


def _array(value, shape, *, binary=False):
    a = np.array(value, dtype=np.float32, copy=True)
    if a.shape != shape or not np.isfinite(a).all() or (binary and not np.isin(a, (0, 1)).all()):
        raise ReliabilityError('invalid training array')
    return torch.from_numpy(a)


def train_student(fit_x, fit_errors, fit_targets, fit_valid, tune_x, tune_errors, *,
                  fit_records, tune_records, seed=17, auxiliary_weight=.3, epochs=200,
                  weight_decay=.0001, stop_gradient=False):
    """One specified fit, selected by tuning BCE. No refit on tuning/calibration."""
    fit_records, tune_records = tuple(fit_records), tuple(tune_records)
    validate_roles(fit_records + tune_records)
    if any(r.role != 'fit' for r in fit_records) or any(r.role != 'tune' for r in tune_records):
        raise ReliabilityError('training/tuning roles must be separate')
    if type(seed) is not int or seed not in (17, 29, 43) or type(epochs) is not int or not 1 <= epochs <= 200:
        raise ReliabilityError('training settings outside bounded recipe')
    if not math.isfinite(weight_decay) or weight_decay <= 0 or type(stop_gradient) is not bool:
        raise ReliabilityError('invalid training configuration')
    n, m = len(fit_records), len(tune_records)
    if min(n, m) == 0:
        raise ReliabilityError('empty fit or tuning partition')
    x, e = _array(fit_x, (n, 72)), _array(fit_errors, (n,), binary=True)
    t = _array(fit_targets, (n, 4))
    mask = np.asarray(fit_valid)
    if mask.shape != (n, 4) or mask.dtype != np.bool_:
        raise ReliabilityError('invalid auxiliary mask')
    mask = torch.from_numpy(mask.copy())
    tx, te = _array(tune_x, (m, 72)), _array(tune_errors, (m,), binary=True)
    # Isolate only the CPU RNG. No CUDA device enumeration or seed operation.
    with torch.random.fork_rng(devices=[]):
        torch.default_generator.manual_seed(seed)
        model = ReliabilityStudent()
        optimizer = torch.optim.AdamW(model.parameters(), lr=.001, weight_decay=weight_decay)
        generator = torch.Generator(device='cpu').manual_seed(seed)
        best, best_state, best_epoch, stale = math.inf, None, 0, 0
        for epoch in range(1, epochs + 1):
            model.train()
            order = torch.randperm(n, generator=generator)
            for ids in order.split(32):
                optimizer.zero_grad(set_to_none=True)
                logits, auxiliary = model(x[ids], stop_gradient=stop_gradient)
                loss, _, _ = loss_terms(logits, e[ids], auxiliary, t[ids], mask[ids], auxiliary_weight)
                loss.backward()
                optimizer.step()
            model.eval()
            with torch.inference_mode():
                tune_bce = float(F.binary_cross_entropy_with_logits(model(tx)[0], te))
            if not math.isfinite(tune_bce):
                raise ReliabilityError('nonfinite tuning score')
            if tune_bce < best:
                best, best_epoch, stale = tune_bce, epoch, 0
                best_state = {k: v.detach().clone() for k, v in model.state_dict().items()}
            else:
                stale += 1
                if stale >= 20:
                    break
        model.load_state_dict(best_state)
    model.eval()
    model.provenance = {'seed': seed, 'best_epoch': best_epoch, 'fit_rows': n}
    return TrainingResult(model, seed, best_epoch, n, best)
