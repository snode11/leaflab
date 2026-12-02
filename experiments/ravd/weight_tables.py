"""Manifest-ordered local distillation weights and their matched controls.

Each index entry's CV describes its own archive. JS Wm and Ws entries carry
the base JS match. Wraw entries record the match to their paired base table.
"""
from __future__ import annotations

import argparse
from contextlib import contextmanager
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from . import losses, perms, teacher, weights
from .data.dataset import file_sha256
from .evaluate import write_json


@contextmanager
def hashed_npz(path):
    """Read arrays and hash from the same open archive."""
    with path.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
        stream.seek(0)
        with np.load(stream, allow_pickle=False) as archive:
            yield archive, digest


def split_arrays(manifest, split):
    rows = [row for row in manifest["records"] if row["split"] == split]
    if not rows:
        raise ValueError(f"the manifest has no {split} images")
    ids = [row["image_id"] for row in rows]
    if not all(isinstance(i, str) for i in ids) or len(set(ids)) != len(ids):
        raise ValueError(f"{split} image_ids must be unique strings")
    labels = np.asarray([row["label"] for row in rows])
    if labels.dtype.kind not in "iu" or np.any(labels < 0) or np.any(labels >= len(manifest["class_names"])):
        raise ValueError(f"{split} labels must index the manifest class catalog")
    return rows, np.asarray(ids), labels


def check_ids(actual, expected, filename):
    if actual.dtype.kind != "U" or not np.array_equal(actual, expected):
        raise ValueError(f"{filename}: image_ids differ from the manifest in identity or order")


@dataclass
class TrainingInputs:
    manifest: dict
    ids: np.ndarray
    labels: np.ndarray
    folds: np.ndarray
    heads: list[dict]
    tau: np.ndarray
    tau_per_image: np.ndarray
    formal_temperature: float
    oof_logits: np.ndarray
    formal_logits: np.ndarray
    input_sha256: dict[str, str]


def load_training_inputs(teacher_dir, manifest_path) -> TrainingInputs:
    teacher_dir = Path(teacher_dir)
    raw = Path(manifest_path).read_bytes()
    manifest = json.loads(raw)
    if manifest["schema"] != "ravd_split_manifest_v1":
        raise ValueError("expected ravd_split_manifest_v1")
    hashes = {"manifest": hashlib.sha256(raw).hexdigest()}
    rows, ids, labels = split_arrays(manifest, "train")
    folds = np.asarray([row["fold"] for row in rows])
    if folds.dtype.kind not in "iu" or np.any(folds < 0) or np.any(folds >= 5):
        raise ValueError("manifest train folds must be integer indices in 0..4")

    name = "oof_heads.npz"
    with hashed_npz(teacher_dir / name) as (archive, digest):
        hashes[name] = digest
        tau = archive["tau"]
        if tau.shape != (5,) or tau.dtype != np.float64:
            raise ValueError(f"{name}: expected five float64 fold temperatures")
        heads = [{"fold": k, "tau": t, "train_indices": archive[f"train_indices_{k}"]}
                 for k, t in enumerate(tau)]
    formal_temperature = teacher.formal_raw_temperature(heads)

    def read_logits(archive, filename):
        check_ids(archive["image_ids"], ids, filename)
        logits = archive["logits"]
        shape = (len(ids), losses.N_VIEWS, len(manifest["class_names"]))
        if logits.shape != shape or logits.dtype != np.float64 or not np.isfinite(logits).all():
            raise ValueError(f"{filename}: expected finite float64 logits of shape {shape}")
        return logits

    name = "oof_view_logits.npz"
    with hashed_npz(teacher_dir / name) as (archive, digest):
        hashes[name] = digest
        oof_logits = read_logits(archive, name)
        scoring_folds = archive["folds"]
        if scoring_folds.dtype != np.int64 or not np.array_equal(scoring_folds, folds):
            raise ValueError(f"{name}: expected int64 folds matching the training manifest")
        tau_per_image = archive["tau_per_image"]
        if tau_per_image.dtype != np.float64 or not np.array_equal(tau_per_image, tau[folds]):
            raise ValueError(f"{name}: tau_per_image differs from the temperature of the scoring fold")
    name = "formal_view_logits.npz"
    with hashed_npz(teacher_dir / name) as (archive, digest):
        hashes[name] = digest
        formal_logits = read_logits(archive, name)
    return TrainingInputs(manifest, ids, labels, folds, heads, tau, tau_per_image,
                          formal_temperature, oof_logits, formal_logits, hashes)


def table_filename(kind, gamma):
    return f"{kind}_g{gamma:g}.npz"


def _match_raw(scores, paired_weights):
    target_cv = weights.coefficient_of_variation(paired_weights)
    try:
        gamma, _ = weights.match_gamma(scores, target_cv)
    except (RuntimeError, ValueError) as exc:
        reason = str(exc)
        endpoints = [(g, weights.normalise(scores, g)) for g in (1e-3, 64.0)]
        gamma, values = min(endpoints, key=lambda item: abs(weights.coefficient_of_variation(item[1]) - target_cv))
    else:
        values = weights.normalise(scores, gamma)
        reason = None
    achieved_cv = weights.coefficient_of_variation(values)
    return values, {"gamma_raw": gamma, "target_cv": target_cv, "achieved_cv": achieved_cv,
                    "residual": achieved_cv - target_cv, "reachable": reason is None, "reason": reason}


def generate_weight_tables(teacher_dir, manifest_path, out, gammas):
    """Publish a complete directory, with a failure entry for each unreachable JS control."""
    out = Path(out).resolve()
    if out.exists() and (not out.is_dir() or any(out.iterdir())):
        raise ValueError(f"output directory must be absent or empty: {out}")
    gammas = [float(g) for g in gammas]
    if not gammas or not np.isfinite(gammas).all():
        raise ValueError("gammas must be a nonempty sequence of finite numbers")
    if len({format(g, "g") for g in gammas}) != len(gammas):
        raise ValueError("gammas have duplicate formatted filenames")

    data = load_training_inputs(teacher_dir, manifest_path)
    r = weights.true_class_scores(data.oof_logits[:, 1:], data.tau_per_image, data.labels)
    s_js = weights.js_consistency_scores(data.oof_logits, data.tau_per_image)
    raw_tau = np.full(len(data.ids), data.formal_temperature)
    r_raw = weights.true_class_scores(data.formal_logits[:, 1:], raw_tau, data.labels)
    s_js_raw = None
    ws_mapping = perms.cycle_table(data.ids, perms.SALT_WS)
    index = {"input_sha256": data.input_sha256, "tables": [], "failed_tables": []}
    out.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=out.parent) as work:
        stage = Path(work) / "tables"
        stage.mkdir()

        def save(table_type, gamma, values, **match):
            name = table_filename(table_type, gamma)
            mean = float(values.mean())
            if not np.isfinite(values).all() or abs(mean - 1.0) > 1e-12:
                raise ValueError(f"{name}: expected finite weights of unit mean, got mean {mean}")
            np.savez(stage / name, image_ids=data.ids, weights=values)
            index["tables"].append({
                "filename": name, "sha256": file_sha256(stage / name), "type": table_type,
                "gamma": gamma, **match, "mean": mean, "cv": weights.coefficient_of_variation(values),
                "min": float(values.min()), "max": float(values.max()),
            })

        def save_raw(kind, gamma, scores, paired_kind, paired_weights):
            try:
                values, match = _match_raw(scores, paired_weights)
            except ValueError as exc:
                raise ValueError(f"Wraw scores: {exc}") from exc
            save(kind, gamma, values, kind=kind, paired_table=table_filename(paired_kind, gamma), **match)

        for gamma in gammas:
            bw = weights.normalise(r, gamma)
            save("bw_tc", gamma, bw)
            save_raw("wraw_match", gamma, r_raw, "bw_tc", bw)
            save("wm_tc", gamma, weights.image_mean_weights(bw))
            save("ws_tc", gamma, weights.permute_weights(bw, ws_mapping))

            target_cv = weights.coefficient_of_variation(bw)
            try:
                gamma_js, achieved_cv = weights.match_gamma(s_js, target_cv=target_cv)
                if not np.isclose(achieved_cv, target_cv, rtol=0, atol=1e-9):
                    raise ValueError(f"gamma_js {gamma_js} achieved CV {achieved_cv}, "
                                     f"outside target CV {target_cv} +/- 1e-9")
            except (RuntimeError, ValueError) as exc:
                for kind in ("js_match", "wm_js_match", "ws_js_match"):
                    index["failed_tables"].append({
                        "filename": table_filename(kind, gamma), "type": kind, "gamma": gamma,
                        "target_cv": target_cv, "reason": str(exc),
                    })
                continue
            match = {"gamma_js": gamma_js, "target_cv": target_cv, "achieved_cv": achieved_cv}
            js = weights.normalise(s_js, gamma_js)
            save("js_match", gamma, js, **match)
            if s_js_raw is None:
                s_js_raw = weights.js_consistency_scores(data.formal_logits, raw_tau)
            save_raw("wraw_js_match", gamma, s_js_raw, "js_match", js)
            save("wm_js_match", gamma, weights.image_mean_weights(js), **match)
            save("ws_js_match", gamma, weights.permute_weights(js, ws_mapping), **match)

        write_json(stage / "index.json", index)
        stage.replace(out)
    return index


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--teacher-dir", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--gammas", type=float, nargs="+", required=True)
    args = parser.parse_args(argv)
    generate_weight_tables(args.teacher_dir, args.manifest, args.out, args.gammas)


if __name__ == "__main__":
    main()
