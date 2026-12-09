"""Exact KL decomposition of the T=4 region targets into image-level and positional parts.

With u uniform, q̄_i the mean of image i's nine region targets and q̄_{c,j} the mean target of
class c at position j:

  mean_j KL(q_ij || u) = KL(q̄_i || u) + mean_j KL(q_ij || q̄_i)            (per image, exact)
  class average of mean_j KL(q_ij || u)
      = mean_j KL(q̄_{c,j} || u) + class average of mean_j KL(q_ij || q̄_{c,j})   (exact)

The fixed mismatch keeps q̄_i and changes only the positional part. A same-class donor keeps
q̄_{c,j} in expectation and replaces only the image-specific part. Also reports the loss-unit
distance KL(a || q) of each control, the true-class share of the positional part, the local
temperature, and the mismatch perturbation λ·||a − q||_1 with λ (coef_a) read from the returned
mechanism-run configs.

Usage: python -m analysis.ravd_replay.region_target_decompose TABLES MECH_RUNS
  TABLES     directory with {aircraft,cub}/{crop,crop_donor}.npz; decomposition.json is written there
  MECH_RUNS  returned E4 mechanism runs directory (for coef_a)
"""
import json
import sys
from pathlib import Path

import numpy as np

from experiments.ravd import perms

N_BOOT = 20_000


def kl(p, q):
    return (p * np.log(p / q)).sum(-1)


def analyze(directory):
    with np.load(directory / "crop.npz") as z:
        labels, ids, q = z["labels"], z["image_ids"], z["region_targets"].astype(np.float64)
        tau = z["tau"]
    with np.load(directory / "crop_donor.npz") as z:
        donor = z["donor_rows"]
    n, _, c = q.shape
    mean_img = q.mean(1, keepdims=True)
    total = kl(q, np.full(c, 1 / c)).mean(1)
    image = kl(mean_img[:, 0], np.full(c, 1 / c))
    positional = kl(q, mean_img).mean(1)
    assert np.allclose(total, image + positional, atol=1e-9)
    class_pos = np.stack([q[labels == k].mean(0) for k in range(c)])  # (C, 9, C)
    specific = kl(q, class_pos[labels]).mean(1)                       # vs class-position mean
    mapping = perms.cycle_table(ids.tolist(), perms.SALT_VFIXED)
    vfixed = np.take_along_axis(q, mapping[..., None], axis=1)
    values = {
        "total": total, "image_level": image, "positional": positional, "image_specific": specific,
        "kl_vfixed": kl(vfixed, q).mean(1), "kl_donor": kl(q[donor], q).mean(1),
        "true_prob": q[np.arange(n), :, labels].mean(1),
        "true_top1": (q.argmax(-1) == labels[:, None]).mean(1),
    }
    values["true_positional"] = (q[np.arange(n), :, labels]
                                 * np.log(q[np.arange(n), :, labels] / mean_img[np.arange(n), :, labels])).mean(1)
    values["l1_vfixed"] = np.abs(vfixed - q).sum(-1).mean(1)
    values["mean_target_top1"] = (mean_img[:, 0].argmax(-1) == labels).astype(float)
    values["tau"] = tau.astype(float)
    names = list(values)
    matrix = np.column_stack([values[k] for k in names])
    rng = np.random.default_rng(20261209)
    draws = np.zeros((N_BOOT, len(names)))
    for k in np.unique(labels):
        group = matrix[labels == k]
        for s in range(0, N_BOOT, 1000):
            idx = rng.integers(len(group), size=(1000, len(group)))
            draws[s:s + 1000] += group[idx].sum(1)
    draws /= n
    point = matrix.mean(0)

    def summary(est, samples):
        return {"mean": float(est), "interval": [float(np.percentile(samples, 2.5)), float(np.percentile(samples, 97.5))]}

    out = {k: summary(point[i], draws[:, i]) for i, k in enumerate(names)}
    t = names.index("total")
    for k in ("image_level", "positional", "image_specific"):
        i = names.index(k)
        out[f"share_{k}"] = summary(point[i] / point[t], draws[:, i] / draws[:, t])
    i = names.index("true_positional")
    out["share_true_in_positional"] = summary(point[i] / point[names.index("positional")],
                                              draws[:, i] / draws[:, names.index("positional")])
    out["n_images"] = int(n)
    out["classes"] = int(c)
    # Check the class-average identity behind image_specific.
    assert np.isclose(np.mean([total[labels == k].mean() - specific[labels == k].mean()
                               - kl(class_pos[k], np.full(c, 1 / c)).mean() for k in range(c)]), 0, atol=1e-9)
    return out


if __name__ == "__main__":
    root, runs = Path(sys.argv[1]), Path(sys.argv[2])
    result = {ds: analyze(root / ds) for ds in ("aircraft", "cub")}
    for ds in result:
        coef = json.loads((runs / f"e4_mech_val_recal_{ds}_dinov2_mnv3l_region_uniform_vfixed_s101" / "config.json")
                          .read_text())["coef_a"]
        result[ds]["coef_a"] = coef
        result[ds]["lambda_l1_vfixed"] = coef * result[ds]["l1_vfixed"]["mean"]
    (root / "decomposition.json").write_text(json.dumps(result, indent=2) + "\n")
    for ds, r in result.items():
        print(ds, {k: round(v["mean"], 4) if isinstance(v, dict) else v for k, v in r.items()})
