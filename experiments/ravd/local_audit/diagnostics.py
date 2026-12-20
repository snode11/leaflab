"""Measure every registered regional term on a shared, untrained student per dataset and seed."""
from copy import deepcopy
import random

import numpy as np
import torch

from .. import perms, single_flip, single_region, single_targets
from ..data.dataset import epoch_order, make_loader
from ..gcal_plan import check
from . import controls
from .plan import ARMS, TAU, WEIGHT


def tables(c, data):
    src = controls.validate(c)
    ids = data.image_ids
    labels = [r["label"] for _, r in data.rows]
    folds = [r["fold"] for _, r in data.rows]
    with np.load(c["region_targets_path"], allow_pickle=False) as z:
        q = torch.from_numpy(z["region_targets"])
    with np.load(src["Mc"]["config"]["control_targets_path"], allow_pickle=False) as z:
        mean = torch.from_numpy(z["region_targets"])
    donor = single_targets.select_donors(ids, labels, folds)
    cycle = perms.cycle_table(ids, perms.SALT_VFIXED)
    rows = np.arange(len(q))[:, None]
    targets = dict(Rc00=q, D00=q[donor], V00=q[rows, cycle], M=mean, Mc=mean, **dict.fromkeys(WEIGHT, q))
    for arm in (*TAU, "Mh", "DV"):
        cfg = controls.config(src, arm, c["seed"])
        targets[arm] = controls.substitute(cfg, ids, labels, folds, q)
    targets["Mch"] = targets["Mh"]
    check(torch.equal(targets["Rt080"], data.targets), "initial diagnostic targets")
    return targets, src["native"]["coef_a"]


@torch.no_grad()
def initial_losses(c, model, data, device, workers):
    """Run the first training order without updates on an isolated replica, preserving RNG and BN state."""
    targets, coef = tables(c, data.data)
    seed = c["seed"]
    order = epoch_order(len(data), seed, 1)
    loader = make_loader(data, c["batch_size"], order=order, drop_last=True, num_workers=workers)
    totals = dict.fromkeys(targets, 0.)
    python_state, numpy_state = random.getstate(), np.random.get_state()
    try:
        with torch.random.fork_rng(devices=list(range(torch.cuda.device_count())) if device.type == "cuda" else []):
            replica = deepcopy(model).train()
            for step, batch in enumerate(loader):
                start = step * c["batch_size"]
                idx = order[start:start + c["batch_size"]]
                check([data.image_ids[i] for i in idx] == batch["image_ids"], "diagnostic order")
                sites = np.array([single_flip.CROP_PERMUTATION if single_flip.flipped(seed, 1, name)
                                  else tuple(range(9)) for name in batch["image_ids"]])
                _, features = replica.forward_with_features(batch["views"].to(device))
                logits = replica.overview_head(single_region.pool_regions(features, batch["region_boxes"].to(device)))
                for arm, target in targets.items():
                    q = target[idx[:, None], sites].to(device)
                    totals[arm] += single_region._target_kl("region_uniform", logits, q, batch).item()
    finally:
        random.setstate(python_state)
        np.random.set_state(numpy_state)
    check(len(loader) and all(np.isfinite(list(totals.values()))), "invalid initialization diagnostics")
    values = {a: dict(local=v / len(loader), weighted=v / len(loader) * (coef * WEIGHT.get(a, 1)))
              for a, v in totals.items()}
    values.update(G=None, Gcal=None)
    check(set(values) == set(ARMS), "diagnostic arms")
    return values
