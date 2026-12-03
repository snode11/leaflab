from __future__ import annotations

import hashlib
import json
import subprocess
import sys

import numpy as np
import pytest

from experiments.ravd import neighbor_confusion as confusion, teacher, views


@pytest.fixture
def validation(tmp_path):
    directory = tmp_path / "teacher"
    directory.mkdir()
    classes = ["A", "B", "C", "D"]
    ids = ["41", "11", "23", "7"]
    manifest = tmp_path / "manifest.json"
    rows = [{"image_id": image_id, "label": i, "split": "val"} for i, image_id in enumerate(ids)]
    rows.insert(1, {"image_id": "train", "label": 1, "split": "train"})
    manifest.write_text(json.dumps({"dataset": "cub", "schema": "ravd_split_manifest_v1",
                                    "class_names": classes, "records": rows}))
    predicted = np.array([
        [2, 1, 1, 1, 2, 3, 0, 0, 0, 0],
        [0, 0, 2, 2, 1, 1, 1, 1, 1, 1],
        [0, 1, 3, 2, 2, 2, 2, 2, 2, 2],
        [1, 1, 1, 2, 3, 3, 3, 3, 3, 3],
    ])
    logits = np.eye(4)[predicted]
    logits[1, 0, 1] = 1  # Class 0 wins a tie with the true class.
    W, b = -np.eye(4)[:, ::-1], np.array([0., 6., -4., 2.])
    features = (b - logits)[..., ::-1].astype(np.float32)
    np.savez(directory / "formal_head.npz", W=W, b=b)
    meta = {"dataset": "cub", "split": "val", "image_ids": ids, "labels": list(range(4)),
            "view_boxes": [views.grid_boxes(8, 8)] * 4, "oriented_sizes": [(8, 8)] * 4,
            "class_order_sha256": hashlib.sha256(json.dumps(classes, separators=(",", ":")).encode()).hexdigest(),
            "split_manifest_sha256": hashlib.sha256(manifest.read_bytes()).hexdigest(),
            "encoder_sha256": hashlib.sha256(b"synthetic").hexdigest(), "head_sha256": "none", "code_sha256": {}}
    teacher.save_cache(directory / "val_views.npz", {"features": features, "logits": np.zeros_like(logits)}, meta)
    return directory, manifest


def test_lock_directed_counts_symmetry_ties_filter_and_k(validation, tmp_path):
    directory, manifest = validation
    expected = [
        {"a": 0, "b": 1, "S": 5, "M_ab": 3, "M_ba": 2},
        {"a": 0, "b": 2, "S": 3, "M_ab": 2, "M_ba": 1},
        {"a": 1, "b": 2, "S": 3, "M_ab": 2, "M_ba": 1},
        {"a": 1, "b": 3, "S": 3, "M_ab": 0, "M_ba": 3},
        {"a": 2, "b": 3, "S": 2, "M_ab": 1, "M_ba": 1},
    ]
    full = confusion.lock_pairs(directory, manifest)
    assert full == {"pairs": expected, "k": 50, "n_pairs": 5, "n_views": 40,
                    "class_names": ["A", "B", "C", "D"], "manifest_path": str(manifest.resolve())}
    out = tmp_path / "locks" / "pairs.json"
    subprocess.run([sys.executable, "-m", "experiments.ravd.neighbor_confusion", "lock",
                    "--teacher-dir", directory, "--manifest", manifest, "--k", "3", "--out", out], check=True)
    assert json.loads(out.read_bytes()) == {**full, "pairs": expected[:3], "k": 3, "n_pairs": 3}
    assert confusion.lock_pairs(directory, manifest, 0)["pairs"] == []


@pytest.mark.parametrize("field", ["image_id", "label"])
def test_lock_verifies_validation_cache_alignment(validation, field):
    directory, manifest = validation
    content = json.loads(manifest.read_bytes())
    content["records"][0][field] = "unmatched" if field == "image_id" else 3
    manifest.write_text(json.dumps(content))
    with pytest.raises(ValueError, match="image_ids" if field == "image_id" else "labels"):
        confusion.lock_pairs(directory, manifest)


@pytest.fixture
def runs(tmp_path):
    pairs = tmp_path / "pairs.json"
    pairs.write_text(json.dumps({"class_names": ["A", "B", "C", "D"],
                                 "pairs": [{"a": 0, "b": 1}, {"a": 1, "b": 2}]}))
    predictions = {
        "B": {11: [0, 2, 2, 1, 3, 3], 2: [1, 0, 1, 2, 1, 0]},
        "W": {11: [1, 1, 1, 1, 0, 2], 2: [0, 2, 0, 1, 3, 3]},
        "G": {11: [0, 1, 0, 0, 1, 0], 2: [0, 1, 0, 0, 1, 0]},
    }
    specs = []
    for method, by_seed in predictions.items():
        directory = tmp_path / method
        directory.mkdir()
        for seed, chosen in by_seed.items():
            if method == "W":
                path = directory / f"cub_mnv3s_method_s{seed}.npz"
            else:
                path = directory / f"run_s{seed}" / "val_predictions_selected.npz"
                path.parent.mkdir()
            probabilities = np.eye(4)[chosen]
            probabilities[np.array(chosen) == 0] = [.5, .5, 0, 0]
            np.savez(path, image_ids=["19", "3", "14", "21", "11", "2"],
                     labels=[0, 1, 2, 0, 1, 3], fused_probs=probabilities)
        pattern = "*.npz" if method == "W" else "*/val_predictions_selected.npz"
        specs.append(f"{method}={directory / pattern}")
    return pairs, specs


def test_compare_counts_paired_differences_and_bootstrap(runs, tmp_path):
    pairs, specs = runs
    out = tmp_path / "comparisons" / "result.json"
    subprocess.run([sys.executable, "-m", "experiments.ravd.neighbor_confusion", "compare",
                    "--pairs", pairs, "--runs", *reversed(specs), "--reference", "B", "--out", out], check=True)
    result = json.loads(out.read_bytes())
    assert result == confusion.compare_runs(pairs, specs, "B")
    assert (result["reference"], result["seed_ids"], result["n_images"]) == ("B", [2, 11], 6)
    assert (result["n_boot"], result["rng_seed"]) == (10000, 20261210)
    assert result["per_pair"] == [
        {"a": 0, "b": 1, "mean_counts": {"B": 1.5, "W": 2., "G": 0.}},
        {"a": 1, "b": 2, "mean_counts": {"B": 1., "W": 1., "G": 0.}},
    ]
    # Each tuple is (neighbor errors, all errors, neighbor errors minus B).
    expected = {"B": [(3, 5, 0), (2, 3, 0)], "W": [(2, 4, -1), (4, 5, 2)],
                "G": [(0, 2, -3), (0, 2, -2)]}
    for method, per_seed in expected.items():
        summary = result["methods"][method]
        assert summary["per_seed"] == {seed: {"neighbor_errors": count, "total_errors": total,
                                             "neighbor_difference": diff}
                                       for seed, (count, total, diff) in zip(["2", "11"], per_seed)}
        assert [summary[key] for key in ("mean_neighbor_errors", "mean_total_errors",
                                        "mean_neighbor_difference")] == np.mean(per_seed, axis=0).tolist()

    # Independent reference draws keep both seed rows for every sampled image.
    baseline = np.array([[1, 1, 1, 0, 0, 0], [0, 1, 0, 1, 0, 0]])
    weighted = np.array([[0, 1, 0, 1, 0, 0], [1, 0, 1, 1, 1, 0]])
    indices = np.random.default_rng(20261210).choice(6, (10000, 6), replace=True)
    for method, flags in (("W", weighted), ("B", baseline), ("G", np.zeros_like(baseline))):
        differences = (flags - baseline)[:, indices].sum(axis=2).mean(axis=0)
        assert result["methods"][method]["neighbor_difference_ci95"] == np.quantile(
            differences, [.025, .975]).tolist()


def test_empty_lock_keeps_total_errors(runs):
    pairs, specs = runs
    locked = json.loads(pairs.read_bytes())
    locked["pairs"] = []
    pairs.write_text(json.dumps(locked))
    result = confusion.compare_runs(pairs, specs, "B")
    assert result["per_pair"] == []
    for method, total in (("B", 4.), ("W", 4.5), ("G", 2.)):
        summary = result["methods"][method]
        assert summary["mean_neighbor_errors"] == summary["mean_neighbor_difference"] == 0
        assert summary["neighbor_difference_ci95"] == [0., 0.]
        assert summary["mean_total_errors"] == total


@pytest.mark.parametrize("field", ["image_ids", "labels"])
def test_compare_rejects_unaligned_predictions(runs, tmp_path, field):
    pairs, specs = runs
    path = tmp_path / "W" / "cub_mnv3s_method_s11.npz"
    with np.load(path, allow_pickle=False) as archive:
        arrays = dict(archive)
    arrays[field] = arrays[field][::-1]
    np.savez(path, **arrays)
    with pytest.raises(ValueError, match=field):
        confusion.compare_runs(pairs, specs, "B")


def test_glob_cannot_mix_selected_validation_and_other_checkpoints(runs, tmp_path):
    pairs, specs = runs
    path = tmp_path / "B" / "run_s2" / "val_predictions_selected.npz"
    path.rename(path.with_name("val_predictions_last.npz"))
    specs[0] = f"B={tmp_path / 'B' / '*' / '*.npz'}"
    with pytest.raises(ValueError, match="expected val_predictions_selected.npz"):
        confusion.compare_runs(pairs, specs, "B")


@pytest.mark.parametrize("filename, message", [
    ("another_s3.npz", "seed sets"), ("another_s2.npz", "duplicate seed"),
    ("another_s2_s11.npz", "unambiguous"), ("another.npz", "unambiguous"),
])
def test_compare_requires_unique_paired_seeds(runs, tmp_path, filename, message):
    pairs, specs = runs
    path = tmp_path / "W" / "cub_mnv3s_method_s11.npz"
    path.rename(path.with_name(filename))
    with pytest.raises(ValueError, match=message):
        confusion.compare_runs(pairs, specs, "B")
