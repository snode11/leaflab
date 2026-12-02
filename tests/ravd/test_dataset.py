from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
import pytest
import torch

from experiments.ravd import teacher, views
from experiments.ravd.data.dataset import RAVDDataset, epoch_order, make_loader, order_sha256
from tests.ravd.test_train_integration import make_job


def test_public_dataset_rejects_test_before_manifest_access():
    for split in ("test", "validation", ""):
        with pytest.raises(ValueError, match="train or val"):
            RAVDDataset({}, split)


def test_training_views_row_numbers_and_float64_formal_head(tmp_path):
    config = make_job(tmp_path)
    dataset = RAVDDataset(config, "train")
    records = json.loads(Path(config["manifest_path"]).read_text())["records"]
    rows = [(i, r) for i, r in enumerate(records) if r["split"] == "train"]
    assert dataset.image_ids == [r["image_id"] for _, r in rows]
    assert dataset.image_ids != sorted(dataset.image_ids)
    with np.load(config["formal_head_path"]) as head:
        W, b = head["W"], head["b"]
    for key, actual in (("teacher_global_cache", dataset.t_glob), ("teacher_view_cache", dataset.t_views)):
        with np.load(config[key]) as cache:
            features = cache["features"]
            expected = (features.astype(np.float64) @ W.T + b).astype(np.float32)
            assert np.any(expected != features @ W.T.astype(np.float32) + b.astype(np.float32))
            assert not np.array_equal(expected, cache["logits"])
        assert actual.device.type == "cpu" and actual.dtype == torch.float32
        np.testing.assert_array_equal(actual.numpy(), expected)
    for position, (row_index, row) in enumerate(rows):
        sample = dataset[position]
        assert (sample["row_index"], sample["image_id"], sample["y"]) == (row_index, row["image_id"], row["label"])
        with views.load_oriented_rgb(Path(config["image_root"]) / row["path"]) as image:
            expected_views = views.student_views(image)
        assert sample["views"].shape == (10, 3, 224, 224) and torch.equal(sample["views"], expected_views)
        assert torch.equal(sample["t_glob"], dataset.t_glob[position])
        assert torch.equal(sample["t_views"], dataset.t_views[position])


def test_validation_reads_only_its_own_images(tmp_path):
    config = make_job(tmp_path)
    for key in ("teacher_view_cache", "teacher_global_cache", "formal_head_path", "weight_table_path",
                "view_target_logits_path"):
        config[key] = str(tmp_path / "absent")
    dataset = RAVDDataset(config, "val")
    assert dataset.t_glob is dataset.t_views is dataset.weights is None
    assert set(dataset[0]) == {"image_id", "views", "row_index", "y"}
    assert dataset[0]["image_id"].startswith("val-")


def test_oof_targets_replace_all_ten_views_and_preserve_global_target(tmp_path):
    config = make_job(tmp_path)
    formal = RAVDDataset(config, "train")
    path = tmp_path / "oof_view_logits.npz"
    logits = np.arange(formal.t_views.numel(), dtype=np.float64).reshape(formal.t_views.shape) / 7
    np.savez(path, image_ids=formal.image_ids, logits=logits, tau_per_image=np.full(len(formal), 3.5))
    oof = RAVDDataset({**config, "view_target_logits_path": str(path), "teacher_view_cache": "unused"}, "train")
    assert torch.equal(oof.t_glob, formal.t_glob) and not torch.equal(oof.t_views, formal.t_views)
    assert oof.t_views.dtype == torch.float32 and oof.weights is None
    np.testing.assert_array_equal(oof.t_views.numpy(), logits.astype(np.float32))
    for i in range(len(oof)):
        assert torch.equal(oof[i]["t_views"], oof.t_views[i])


@pytest.mark.parametrize("damage,error", [
    ("order", "image_ids"), ("missing_image", "shape"), ("overview", "shape"), ("classes", "shape"),
    ("nan", "finite"), ("inf", "finite"), ("overflow", "finite"),
])
def test_oof_view_target_archive_checks(tmp_path, damage, error):
    config = make_job(tmp_path)
    formal = RAVDDataset(config, "train")
    ids = formal.image_ids
    logits = np.ones(formal.t_views.shape, dtype=np.float64)
    if damage == "order":
        ids = ids[::-1]
    elif damage == "missing_image":
        logits = logits[:-1]
    elif damage == "overview":
        logits = logits[:, 1:]
    elif damage == "classes":
        logits = logits[..., :-1]
    else:
        logits[-1, -1, -1] = {"nan": np.nan, "inf": np.inf, "overflow": 1e100}[damage]
    path = tmp_path / "oof_view_logits.npz"
    np.savez(path, image_ids=ids, logits=logits)
    with pytest.raises(ValueError, match=error):
        RAVDDataset({**config, "view_target_logits_path": str(path)}, "train")


@pytest.mark.parametrize("key", ["teacher_global_cache", "teacher_view_cache"])
def test_cache_image_ids_must_match_in_order(tmp_path, key):
    config = make_job(tmp_path)
    path = Path(config[key]).with_suffix(".json")
    sidecar = json.loads(path.read_text())
    sidecar["meta"]["image_ids"].reverse()
    path.write_text(json.dumps(sidecar))
    with pytest.raises(ValueError, match="image_ids"):
        RAVDDataset(config, "train")


def test_cache_features_require_all_ten_views(tmp_path):
    config = make_job(tmp_path)
    path = config["teacher_view_cache"]
    arrays, meta = teacher.load_cache(path)
    teacher.save_cache(path, {"features": arrays["features"][:, 1:]}, meta)
    with pytest.raises(ValueError, match="shape"):
        RAVDDataset(config, "train")


def test_weight_rows_follow_ids_and_manifest_positions(tmp_path):
    config = make_job(tmp_path)
    ids = RAVDDataset(config, "train").image_ids
    weights = np.arange(len(ids) * 9, dtype=np.float64).reshape(-1, 9) / 3
    path = tmp_path / "weights.npz"
    config.update(method="weighted", weight_table_path=str(path))
    np.savez(path, image_ids=ids, weights=weights)
    data = RAVDDataset(config, "train")
    order = epoch_order(len(data), 19, 1)
    loader = make_loader(data, 3, order=order, num_workers=0)
    batch = next(iter(loader))
    assert batch["image_ids"] == [ids[i] for i in order[:3]]
    np.testing.assert_array_equal(batch["weights"].numpy(), weights[order[:3]].astype(np.float32))
    for bad_ids in (ids[:-1], ids[::-1], [*ids[:-1], ids[0]]):
        np.savez(path, image_ids=bad_ids, weights=weights)
        with pytest.raises(ValueError, match="image_ids"):
            RAVDDataset(config, "train")
    np.savez(path, image_ids=ids, weights=weights[:, :-1])
    with pytest.raises(ValueError, match="shape"):
        RAVDDataset(config, "train")


def test_epoch_order_uses_only_seed_epoch_and_train_positions():
    for seed in (17, 29):
        for epoch in (1, 2):
            expected = np.random.Generator(np.random.PCG64(np.random.SeedSequence([seed, epoch]))).permutation(19)
            actual = epoch_order(19, seed, epoch)
            np.testing.assert_array_equal(actual, expected)
            assert actual.dtype == np.int64
            assert order_sha256(actual) == hashlib.sha256(expected.astype("<i8").tobytes()).hexdigest()
    assert not np.array_equal(epoch_order(19, 17, 1), epoch_order(19, 17, 2))
    assert not np.array_equal(epoch_order(19, 17, 1), epoch_order(19, 29, 1))
    with pytest.raises(ValueError, match="epoch"):
        epoch_order(19, 17, 0)


@pytest.mark.parametrize(("drop_last", "sizes"), [(False, [2, 2, 1]), (True, [2, 2])])
def test_ordered_batches_and_tail(tmp_path, drop_last, sizes):
    config = make_job(tmp_path)
    rng_before = torch.get_rng_state()
    for method in ("L", "B"):
        data = RAVDDataset({**config, "method": method}, "train")
        order = epoch_order(len(data), config["seed"], 2)
        assert make_loader(data, 2).num_workers == 4
        batches = list(make_loader(data, 2, order=order, drop_last=drop_last, num_workers=0))
        assert [len(b["y"]) for b in batches] == sizes
        assert [i for b in batches for i in b["image_ids"]] == [data.image_ids[i] for i in order[:sum(sizes)]]
    assert torch.equal(torch.get_rng_state(), rng_before)
