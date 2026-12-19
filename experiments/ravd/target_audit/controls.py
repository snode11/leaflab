"""Target and coefficient interventions for the registered paired runs."""
import hashlib
import numpy as np
import torch

from .. import losses, perms, single_targets
from ..data.dataset import file_sha256
from ..gcal_plan import check
from .plan import NEW, SEEDS, WORK, load


def inputs(arm):
    if arm.startswith("S"):
        return "S", "S"
    if arm == "Mc":
        return "Mc", "Mc"
    if arm in ("Vr", "Dr", "Dm", "anchor"):
        return "native", "native"
    return tuple("swap" if bit == "1" else "native" for bit in arm[-2:])


def config(source, arm, seed):
    check((arm == "anchor" and seed == 101) or (arm in NEW and seed in SEEDS), "arm or seed")
    target, scale = inputs(arm)
    ref = source[scale]["config"]
    c = dict(ref, seed=seed, run_name=f"audit_{ref['dataset']}_{arm}_s{seed}",
             output_dir=str((WORK / "runs").resolve()),
             region_targets_path=source[target]["config"]["region_targets_path"])
    if arm != "anchor":
        c["audit_arm"] = arm
    if arm in ("Mc", "Sc") or arm.startswith("Rc"):
        c["method_params"] = dict(c["method_params"], global_target="formal_cal")
    return c


def validate(c):
    source = load()[0][c["dataset"]]
    arm = c.get("audit_arm")
    check(arm in NEW, "unregistered audit arm")
    check(c == config(source, arm, c["seed"]), "audit configuration differs from registration")
    return source


def calibration_target(c):
    """Bind lambda to its archived calibration table, independently checking the actual training table."""
    source = validate(c)
    target, scale = inputs(c["audit_arm"])
    for key, owner in (("region_targets_path", target), ("gradient_scale_path", scale)):
        check(file_sha256(c[key]) == source[owner]["inputs"][key], "audit input mismatch: " + key)
    return source[scale]["config"]["region_targets_path"]


def donors(ids, labels, folds, seed, confidence=None):
    ids = list(map(str, ids))
    labels, folds = np.asarray(labels), np.asarray(folds)
    check(len(ids) == len(set(ids)) and labels.shape == folds.shape == (len(ids),), "training identities")
    if confidence is not None:
        confidence = np.asarray(confidence, dtype=np.float64)
        check(confidence.shape == labels.shape and np.isfinite(confidence).all(), "invalid confidence")
    out = []
    for i, receiver in enumerate(ids):
        pool = np.flatnonzero((labels == labels[i]) & (folds != folds[i]))
        check(len(pool) > 0, "missing same-class cross-fold donor")

        def rank(j):
            gap = 0 if confidence is None else abs(confidence[j] - confidence[i])
            key = f"target-audit-D|{seed}|{receiver}|{ids[j]}"
            return gap, hashlib.sha256(key.encode()).digest(), ids[j]

        out.append(min(pool, key=rank))
    return np.asarray(out, dtype=np.int64)


def confidence(q):
    return q.detach().numpy().max(axis=2).mean(axis=1, dtype=np.float64)


def substitute(arm, seed, ids, labels, folds, q):
    """Apply in original image coordinates. The flip transform mirrors all site-indexed tensors together."""
    check(arm in NEW and seed in SEEDS, "unregistered substitution")
    if arm == "SV" or arm.startswith("V"):
        salt = f"target-audit-V|{seed}" if arm == "Vr" else perms.SALT_VFIXED
        idx = torch.from_numpy(perms.cycle_table(ids, salt)).unsqueeze(-1).expand_as(q)
        return q.gather(1, idx)
    if arm == "SD" or arm.startswith("D"):
        rows = (donors(ids, labels, folds, seed, confidence(q) if arm == "Dm" else None)
                if arm in ("Dr", "Dm") else single_targets.select_donors(ids, labels, folds))
        return q[rows]
    if arm == "SM":
        mean, _ = single_targets.compute_crop_class_mean(q.numpy(), labels, folds)
        return torch.from_numpy(mean)
    return q


def sdd_targets(arm, center, overview, targets):
    """Keep the released RegSDD overview gate except when Sc explicitly calibrates it."""
    if arm == "S9":
        targets = torch.softmax(center / losses.TEMPERATURE, -1)[:, None].expand_as(targets)
    return targets, center if arm == "Sc" else overview
