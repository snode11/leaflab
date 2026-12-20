"""Training-only interventions in original image coordinates."""
import hashlib
import json
from pathlib import Path

import numpy as np
from scipy.special import softmax, xlogy
import torch

from .. import perms, single_targets
from ..data.dataset import file_sha256
from ..gcal_plan import check, read
from .plan import NEIGHBORHOOD, NEW, SEEDS, TAU, WEIGHT, WORK, load


def config(source, arm, seed):
    check((arm == "anchor" and seed == 101) or (arm in NEW and seed in SEEDS), "unregistered arm or seed")
    ref = source["native"]["config"]
    c = dict(ref, seed=seed, run_name=f"local_audit_{ref['dataset']}_{arm}_s{seed}",
             output_dir=str((WORK / "runs").resolve()), coef_a=ref["coef_a"] * WEIGHT.get(arm, 1))
    if arm != "anchor":
        c["local_audit_arm"] = arm
    if arm in NEIGHBORHOOD or arm == "Mch":
        c["method_params"] = dict(ref["method_params"], global_target="formal_cal")
    return c


def validate(c):
    source = load()[0][c["dataset"]]
    arm = c.get("local_audit_arm")
    if arm is None and c["run_name"] == f"local_audit_{c['dataset']}_anchor_s101":
        arm = "anchor"
    check(arm in NEW or (arm == "anchor" and "local_audit_arm" not in c), "unregistered local audit arm")
    check(c == config(source, arm, c["seed"]), "local audit configuration differs from registration")
    return source


def calibration_factor(c):
    source = validate(c)
    for key in ("gradient_scale_path", "region_targets_path"):
        check(file_sha256(c[key]) == source["native"]["inputs"][key], "local audit input mismatch: " + key)
    return WEIGHT.get(c["local_audit_arm"], 1)


def digest(x):
    return hashlib.sha256(np.ascontiguousarray(x).view(np.uint8)).hexdigest()


def scaled(logits, tau, factor):
    tau = np.asarray(tau, dtype=np.float64) * factor
    check(tau.shape == (len(logits),) and np.isfinite(tau).all() and (tau > 0).all(), "invalid temperature")
    return single_targets._crop_probs(logits, tau).astype(np.float32)


def dv(ids, labels, folds, q):
    donor = single_targets.select_donors(ids, labels, folds)
    cycle = perms.cycle_table(ids, perms.SALT_VFIXED)
    return q[donor[:, None], cycle]


def entropy(q):
    return -xlogy(q, q).sum(axis=-1)


def match_entropy(means, goal):
    """Solve one temperature per row, retaining the tau=1 boundary explicitly."""
    m = np.asarray(means, dtype=np.float64)
    check(m.ndim == 2 and np.isfinite(m).all() and (m >= 0).all() and (m.sum(1) > 0).all(), "invalid mean")
    m = m / m.sum(axis=1, keepdims=True)
    goal = np.asarray(goal, dtype=np.float64)
    check(goal.shape == (len(m),) and np.isfinite(goal).all() and (goal >= 0).all(), "invalid entropy")
    with np.errstate(divide="ignore"):
        logits = np.log(m)
    boundary = goal >= entropy(m)
    lo, hi = np.zeros(len(m)), np.ones(len(m))
    for _ in range(64):
        tau = np.where(boundary, 1., (lo + hi) / 2)
        matched = softmax(logits / tau[:, None], axis=1)
        diff = entropy(matched) - goal
        if np.all(boundary | (abs(diff) <= 1e-10)):
            return matched, tau, boundary, abs(diff)
        hi = np.where(diff > 0, tau, hi)
        lo = np.where(diff <= 0, tau, lo)
    raise ValueError("entropy match did not converge")


def sharpen(q, means, labels, folds):
    labels, folds = np.asarray(labels), np.asarray(folds)
    keys, first, inverse = np.unique(np.column_stack((labels, folds)), axis=0,
                                     return_index=True, return_inverse=True)
    ent = entropy(q.astype(np.float64))
    goals = [ent[(labels == y) & (folds != k)].mean() for y, k in keys]
    matched, tau, boundary, error = match_entropy(means[first, 0], goals)
    check(error.max() <= 1e-8, "maximum entropy error")
    stats = dict(max_abs_error=float(error.max()), boundary_count=int(boundary.sum()),
                 groups=[dict(label=int(y), fold=int(k), tau_match=float(t), boundary=bool(b))
                         for (y, k), t, b in zip(keys, tau, boundary, strict=True)])
    return np.repeat(matched[inverse.reshape(-1), None], 9, axis=1), stats


def teacher_logits(directory, meta, ids):
    report = directory / "teacher_report.json"
    check(file_sha256(report) == meta["teacher_report_sha256"], "teacher report")
    path = single_targets._checked_file(directory, "formal_view_logits.npz", read(report))
    with np.load(path, allow_pickle=False) as z:
        check(np.array_equal(z["image_ids"], ids), "formal training IDs")
        return z["logits"]


def substitute(c, ids, labels, folds, targets):
    source = validate(c)
    arm, q = c["local_audit_arm"], targets.numpy()
    if arm in WEIGHT:
        return targets
    if arm == "DV":
        value = dv(ids, labels, folds, q)
    elif arm in TAU:
        with np.load(c["region_targets_path"], allow_pickle=False) as z:
            logits = teacher_logits(Path(c["formal_head_path"]).parent, json.loads(str(z["metadata"])), ids)
            value = scaled(logits, z["tau"], TAU[arm])
    else:
        path = source["Mc"]["config"]["control_targets_path"]
        check(file_sha256(path) == source["Mc"]["inputs"]["control_targets_path"], "ClassMean input")
        with np.load(path, allow_pickle=False) as z:
            check(np.array_equal(z["image_ids"], ids) and np.array_equal(z["labels"], labels), "ClassMean rows")
            value, _ = sharpen(q, z["region_targets"], labels, folds)
        return torch.from_numpy(value)
    check(digest(value) == source["targets"]["tables"][arm], "local target drift")
    return torch.from_numpy(value)
