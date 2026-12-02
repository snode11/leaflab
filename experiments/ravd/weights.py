"""Reliability scores and fixed crop weights for RAVD and its matched controls.

All functions are NumPy float64 and run once per dataset/configuration before
training; the resulting (N, 9) weight table is looked up during training and
never receives gradients.

Scores come from cross-fitted (out-of-fold) teacher heads. Each out-of-fold
head k carries its own scalar temperature tau_k fitted on its held-out fold's
overview view. Distillation targets always come from the formal head instead.
"""
from __future__ import annotations

import numpy as np
from scipy.optimize import minimize_scalar
from scipy.special import log_softmax

N_LOCAL = 9


def fit_temperature(logits: np.ndarray, labels: np.ndarray, bounds=(1e-2, 1e3)) -> float:
    """Scalar tau > 0 minimising mean NLL of softmax(logits / tau); searched over log tau."""
    logits = np.asarray(logits, dtype=np.float64)
    labels = np.asarray(labels)
    rows = np.arange(len(labels))

    def nll(log_tau):
        return -log_softmax(logits / np.exp(log_tau), axis=-1)[rows, labels].mean()

    result = minimize_scalar(nll, bounds=tuple(np.log(bounds)), method="bounded",
                             options={"xatol": 1e-10, "maxiter": 500})
    tau = float(np.exp(result.x))
    if not result.success or np.isclose(tau, bounds[0]) or np.isclose(tau, bounds[1]):
        raise RuntimeError(f"temperature fit failed or hit a bound: tau={tau}")
    return tau


def scaled_log_probs(logits: np.ndarray, tau: np.ndarray) -> np.ndarray:
    """log softmax(logits / tau) with a per-photograph temperature tau of shape (N,)."""
    logits = np.asarray(logits, dtype=np.float64)
    tau = np.asarray(tau, dtype=np.float64).reshape((-1,) + (1,) * (logits.ndim - 1))
    return log_softmax(logits / tau, axis=-1)


def true_class_scores(local_logits: np.ndarray, tau: np.ndarray, labels: np.ndarray) -> np.ndarray:
    """r_ij = softmax(l_ij / tau_k(i))[y_i] for the nine crops; local_logits has shape (N, 9, C)."""
    log_p = scaled_log_probs(local_logits, tau)
    labels = np.asarray(labels)
    return np.exp(log_p[np.arange(len(labels)), :, labels])


def js_consistency_scores(view_logits: np.ndarray, tau: np.ndarray) -> np.ndarray:
    """exp(-JS(q_ij, q_i0)) with natural logs, in [1/2, 1]; view_logits has shape (N, 10, C)."""
    log_q = scaled_log_probs(view_logits, tau)
    log_over, log_local = log_q[:, :1], log_q[:, 1:]
    log_mid = np.logaddexp(log_over, log_local) - np.log(2.0)
    q_over, q_local = np.exp(log_over), np.exp(log_local)
    js = 0.5 * (q_local * (log_local - log_mid)).sum(-1) + 0.5 * (q_over * (log_over - log_mid)).sum(-1)
    return np.exp(-np.clip(js, 0.0, np.log(2.0)))


def normalise(scores: np.ndarray, gamma: float) -> np.ndarray:
    """w_ij = r_ij^gamma / mean over every training crop of r^gamma, so the crop weights average to 1."""
    scores = np.asarray(scores, dtype=np.float64)
    if scores.ndim != 2 or scores.shape[1] != N_LOCAL:
        raise ValueError("scores must have shape (N, 9)")
    if not np.all(np.isfinite(scores)) or np.any(scores <= 0):
        raise ValueError("scores must be finite and strictly positive")
    powered = scores ** gamma
    return powered / powered.mean()


def coefficient_of_variation(weights: np.ndarray) -> float:
    """Population standard deviation over mean, across every crop weight."""
    weights = np.asarray(weights, dtype=np.float64)
    return float(weights.std() / weights.mean())


def match_gamma(scores: np.ndarray, target_cv: float, lo: float = 1e-3, hi: float = 64.0,
                tol: float = 1e-10) -> tuple[float, float]:
    """gamma whose normalised weights reach target_cv; returns (gamma, achieved_cv).

    Requires the CV to be increasing on a check grid over [lo, hi] and the target to lie
    inside the bracket; otherwise raises instead of returning an approximate value.
    """
    grid = np.geomspace(lo, hi, 64)
    cvs = np.array([coefficient_of_variation(normalise(scores, g)) for g in grid])
    if np.any(np.diff(cvs) <= 0):
        raise RuntimeError("weight CV is not increasing in gamma on the check grid")
    if not cvs[0] <= target_cv <= cvs[-1]:
        raise RuntimeError(f"target CV {target_cv} outside reachable range [{cvs[0]}, {cvs[-1]}]")
    low, high = lo, hi
    while high - low > tol * max(1.0, low):
        mid = 0.5 * (low + high)
        if coefficient_of_variation(normalise(scores, mid)) < target_cv:
            low = mid
        else:
            high = mid
    gamma = 0.5 * (low + high)
    return gamma, coefficient_of_variation(normalise(scores, gamma))


def image_mean_weights(weights: np.ndarray) -> np.ndarray:
    """Wm: every crop of a photograph receives that photograph's mean crop weight."""
    weights = np.asarray(weights, dtype=np.float64)
    return np.repeat(weights.mean(1, keepdims=True), N_LOCAL, axis=1)


def permute_weights(weights: np.ndarray, mapping: np.ndarray) -> np.ndarray:
    """Ws: crop j receives the weight of crop mapping[i, j]; teacher targets stay correctly matched."""
    weights = np.asarray(weights, dtype=np.float64)
    mapping = np.asarray(mapping)
    return np.take_along_axis(weights, mapping, axis=1)
