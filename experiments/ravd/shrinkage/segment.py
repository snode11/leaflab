"""Calibrated validation loss along the segment between the two endpoint students, and the rule for rho."""
from pathlib import Path

import numpy as np
import torch
import torch.nn.functional as F

from .. import bn_recal, students, train
from ..data.dataset import RAVDDataset, epoch_order, make_loader
from ..evaluate import evaluate_model
from ..gcal_plan import check, read
from .controls import run_name
from .plan import GRID, SEEDS, WORK, XI, endpoints


def inverse_temperature(z, y):
    """Minimize the mean cross-entropy of b * z over b in [1e-3, 1e2]. The loss is convex in b."""
    low, high = np.log(1e-3), np.log(1e2)
    correct = z.gather(1, y[:, None])[:, 0]
    for _ in range(60):
        middle = (low + high) / 2
        slope = ((np.exp(middle) * z).softmax(-1) * z).sum(1).sub(correct).mean().item()
        low, high = (middle, high) if slope < 0 else (low, middle)
    return float(np.exp((low + high) / 2))


def calibrated_loss(logits, labels):
    z, y = torch.as_tensor(logits).double(), torch.as_tensor(labels).long()
    b = inverse_temperature(z, y)
    return F.cross_entropy(b * z, y).item(), b


def blend(state0, state1, rho):
    """theta0 + rho * v on floating tensors. Integer buffers come from theta0."""
    check(state0.keys() == state1.keys(), "endpoint state keys differ")
    return {k: ((1 - rho) * a.double() + rho * state1[k].double()).to(a.dtype) if a.is_floating_point() else a
            for k, a in state0.items()}


def slopes(loss):
    """loss maps a position on the segment to the calibrated loss of one seed."""
    return tuple(-(loss[k + XI] - loss[k - XI]) / (2 * XI) for k in (0., 1.))


def propose(a0, a1):
    """None marks a nonconvex segment, where only the endpoints are compared."""
    return None if a0 - a1 <= 0 else round(min(1., max(0., a0 / (a0 - a1))), 3)


def folder(student, dataset, seed, arm):
    """Archived endpoint, or its retrained copy when the archive has no final weights."""
    archived = Path(endpoints()[student, dataset, seed, arm]["folder"])
    if (archived / "last.pt").is_file():
        return archived
    return WORK / "runs" / run_name(student, dataset, float(arm == "R"), seed)


def final_state(path, epochs=60):
    saved = torch.load(path / "last.pt", map_location="cpu", weights_only=True)
    history = read(path / "history.json")
    check(saved["epoch"] == len(history) == epochs and saved["history"] == history, f"{path} final epoch")
    return saved["model_state_dict"], history[-1]


def cached(loader):
    # Clone out of the workers' shared memory, which would otherwise hold every batch open.
    return [{k: v.clone() if isinstance(v, torch.Tensor) else v for k, v in batch.items()} for batch in loader]


class Segment:
    """Evaluate weight vectors with the images of one pair held in memory."""

    def __init__(self, c, device, workers=4):
        self.device, self.recal = device, c["val_bn_recal"]
        data = RAVDDataset(c, "val")
        self.val = cached(make_loader(data, c["batch_size"], num_workers=workers))
        if self.recal:
            images = bn_recal.development_images(c, "train")
            order = epoch_order(len(images), bn_recal.ORDER_SEED, 1)
            self.train = cached(make_loader(images, bn_recal.BATCH, order=order, drop_last=True, num_workers=workers))
            self.ids = [images.image_ids[i] for i in order]
        self.model = students.build_student(data.num_classes, c["student_backbone"], None,
                                            trainable_stages=c["trainable_stages"], freeze_bn=False).float().to(device)

    def __call__(self, state):
        self.model.load_state_dict(state, strict=True)
        if self.recal:
            bn_recal.recalibrate(self.model, self.train, self.ids, self.device)
        out, metrics = evaluate_model(self.model, self.val, self.device)
        loss, b = calibrated_loss(out["s_over"], out["labels"])
        return dict(metrics, loss=loss, b=b)


def measure(student, dataset, device, *, seeds=SEEDS, epochs=60):
    """Compute rho for one pair and record the interpolated students for description."""
    evaluate = None
    curves = {}

    def states(seed):
        return [final_state(folder(student, dataset, seed, arm), epochs) for arm in "MR"]

    for seed in seeds:
        if evaluate is None:
            evaluate = Segment(train.validate_config(folder(student, dataset, seed, "M") / "config.json"), device)
        (s0, h0), (s1, h1) = states(seed)
        curve = curves[seed] = {rho: evaluate(blend(s0, s1, rho))
                                for rho in sorted({*GRID, -XI, XI, 1 - XI, 1 + XI})}
        for rho, last in ((0., h0), (1., h1)):
            got, want = curve[rho], last["val_metrics"]
            check(got["macro_recall"] == want["macro_recall"] and got["accuracy"] == want["accuracy"]
                  and abs(got["nll"] - want["nll"]) < 1e-6, f"{student} {dataset} s{seed} rho={rho} differs from training")
    per_seed = {s: slopes({k: v["loss"] for k, v in c.items()}) for s, c in curves.items()}
    a0, a1 = (float(np.mean([a[k] for a in per_seed.values()])) for k in (0, 1))
    raw = propose(a0, a1)
    if raw is not None and raw not in curves[seeds[0]]:
        for seed in seeds:
            (s0, _), (s1, _) = states(seed)
            curves[seed][raw] = evaluate(blend(s0, s1, raw))

    def mean(rho, key="loss"):
        return float(np.mean([c[rho][key] for c in curves.values()]))

    candidates = sorted({0., 1.} | ({raw} if raw is not None else set()))
    rho = min(candidates, key=mean)
    return dict(student=student, dataset=dataset, a0=a0, a1=a1, proposed=raw, rho=rho,
                scale_ratio=mean(0., "b") / mean(1., "b"),
                loss={str(k): mean(k) for k in candidates},
                interpolated_macro_recall={str(k): mean(k, "macro_recall") for k in sorted(curves[seeds[0]])
                                           if 0 <= k <= 1},
                per_seed={str(s): dict(a0=per_seed[s][0], a1=per_seed[s][1],
                                       curve=[dict(v, rho=k) for k, v in sorted(c.items())])
                          for s, c in curves.items()})
