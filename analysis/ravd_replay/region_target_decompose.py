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
mechanism-run or generated VFixed configs.
"""
import argparse
import json
import math
from pathlib import Path

import numpy as np

from experiments.ravd import perms
from experiments.ravd.data.dataset import file_sha256
from experiments.ravd.evaluate import write_json

N_BOOT = 20_000


def _kl_terms(p, q):
    with np.errstate(divide="ignore", invalid="ignore"):
        return np.where(p == 0, 0.0, p * np.log(p / q))


def kl(p, q):
    return _kl_terms(p, q).sum(-1)


def analyze(directory):
    with np.load(directory / "crop.npz") as z:
        labels, ids, q = z["labels"], z["image_ids"], z["region_targets"].astype(np.float64)
        tau = z["tau"]
    with np.load(directory / "crop_donor.npz") as z:
        donor = z["donor_rows"]
        if (("image_ids" in z and not np.array_equal(ids, z["image_ids"]))
                or ("labels" in z and not np.array_equal(labels, z["labels"]))
                or donor.shape != labels.shape or donor.dtype.kind not in "iu"
                or np.any(donor < 0) or np.any(donor >= len(ids))
                or ("donor_ids" in z and not np.array_equal(ids[donor], z["donor_ids"]))
                or not np.array_equal(labels[donor], labels)
                or np.any(donor == np.arange(len(ids)))):
            raise ValueError("donor table does not match the crop rows")
    n, _, c = q.shape
    mean_img = q.mean(1, keepdims=True)
    total = kl(q, np.full(c, 1 / c)).mean(1)
    image = kl(mean_img[:, 0], np.full(c, 1 / c))
    positional = kl(q, mean_img).mean(1)
    assert np.allclose(total, image + positional, atol=1e-9)
    classes = np.unique(labels)
    class_pos = np.empty((c, *q.shape[1:]))
    for k in classes:
        class_pos[k] = q[labels == k].mean(0)
    specific = kl(q, class_pos[labels]).mean(1)                       # vs class-position mean
    mapping = perms.cycle_table(ids.tolist(), perms.SALT_VFIXED)
    vfixed = np.take_along_axis(q, mapping[..., None], axis=1)
    values = {
        "total": total, "image_level": image, "positional": positional, "image_specific": specific,
        "kl_vfixed": kl(vfixed, q).mean(1), "kl_donor": kl(q[donor], q).mean(1),
        "true_prob": q[np.arange(n), :, labels].mean(1),
        "true_top1": (q.argmax(-1) == labels[:, None]).mean(1),
    }
    values["true_positional"] = _kl_terms(q[np.arange(n), :, labels], mean_img[np.arange(n), :, labels]).mean(1)
    values["l1_vfixed"] = np.abs(vfixed - q).sum(-1).mean(1)
    values["mean_target_top1"] = (mean_img[:, 0].argmax(-1) == labels).astype(float)
    values["tau"] = tau.astype(float)
    names = list(values)
    matrix = np.column_stack([values[k] for k in names])
    rng = np.random.default_rng(20261209)
    draws = np.zeros((N_BOOT, len(names)))
    for k in classes:
        group = matrix[labels == k]
        for s in range(0, N_BOOT, 1000):
            idx = rng.integers(len(group), size=(min(1000, N_BOOT - s), len(group)))
            draws[s:s + 1000] += group[idx].sum(1)
    draws /= n
    point = matrix.mean(0)

    def summary(est, samples):
        return {"mean": float(est), "interval": [float(np.percentile(samples, 2.5)), float(np.percentile(samples, 97.5))]}

    def share(numerator, denominator):
        i, j = names.index(numerator), names.index(denominator)
        if point[j] == 0 or np.any(draws[:, j] == 0):
            mean = float(point[i] / point[j]) if point[j] != 0 else None
            return {"mean": mean, "interval": [None, None]}
        return summary(point[i] / point[j], draws[:, i] / draws[:, j])

    out = {k: summary(point[i], draws[:, i]) for i, k in enumerate(names)}
    for k in ("image_level", "positional", "image_specific"):
        out[f"share_{k}"] = share(k, "total")
    out["share_true_in_positional"] = share("true_positional", "positional")
    out["n_images"] = int(n)
    out["classes"] = int(c)
    # Check the class-average identity behind image_specific.
    assert np.isclose(np.mean([total[labels == k].mean() - specific[labels == k].mean()
                               - kl(class_pos[k], np.full(c, 1 / c)).mean() for k in classes]), 0, atol=1e-9)
    return out


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tables", type=Path, help="parent of the per-dataset target directories")
    parser.add_argument("runs", type=Path, nargs="?", help="mechanism run root with a seed-101 VFixed config per dataset")
    parser.add_argument("--dataset", "--datasets", nargs="+", default=["aircraft", "cub"])
    parser.add_argument("--coef-config", type=Path, help="generated VFixed training config for a single dataset")
    parser.add_argument("--out", type=Path)
    args = parser.parse_args(argv)
    if (args.runs is None) == (args.coef_config is None) or (args.coef_config and len(args.dataset) != 1):
        parser.error("provide either a mechanism run root or --coef-config for one dataset")
    result = {}
    for ds in args.dataset:
        directory = args.tables / ds
        path = args.coef_config
        if path is None:
            matches = list(args.runs.glob(f"*_{ds}_dinov2_mnv3l_region_uniform_vfixed_s101/config.json"))
            if len(matches) != 1:
                raise ValueError(f"expected one {ds} VFixed seed-101 run, found {len(matches)}; use --coef-config")
            path = matches[0]
        cfg = json.loads(path.read_bytes())
        if cfg.get("dataset", ds) != ds or cfg.get("method", "region_uniform_vfixed") != "region_uniform_vfixed":
            raise ValueError(f"{path} must configure {ds}/region_uniform_vfixed")
        if args.coef_config:
            scale = json.loads(Path(cfg["gradient_scale_path"]).read_bytes())
            if (scale["method"] != "region_uniform" or scale["target_sha256"] != file_sha256(directory / "crop.npz")
                    or cfg["coef_a"] != scale["ratio"] * cfg["method_params"]["scale_multiplier"]):
                raise ValueError("VFixed calibration differs from the analyzed targets")
        coef = cfg["coef_a"]
        if type(coef) not in (int, float) or not math.isfinite(coef) or coef <= 0:
            raise ValueError(f"invalid VFixed coefficient in {path}")
        out = analyze(directory)
        out.update(coef_a=coef, lambda_l1_vfixed=coef * out["l1_vfixed"]["mean"])
        result[ds] = out
    dest = args.out or args.tables / "decomposition.json"
    write_json(dest, result)
    for ds, row in result.items():
        print(ds, {k: v["mean"] if isinstance(v, dict) else v for k, v in row.items()})
    print(dest)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
