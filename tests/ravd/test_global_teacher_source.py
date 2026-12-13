"""Tests for selecting the global teacher target source (center_crop vs full_frame)."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest
import torch

from experiments.ravd import single_flip, single_training as training, teacher, train, views
from experiments.ravd.data.dataset import (
    RAVDDataset,
    _global_teacher_logits,
    file_sha256,
    global_teacher_source,
)
from tests.ravd._support import make_job
from tests.ravd.test_single_diag_training import SpatialStudent, _config, _tables


def _make_dev_setup(tmp_path):
    g = make_job(tmp_path, n_train=6, n_val=3, n_test=0)
    g.update(
        method="A",
        method_params={"kd_weight": 0.25},
        student_backbone="mobilenet_v3_large",
        trainable_stages=12,
        input_resolution=24,
        coef_a=0,
        coef_b=0,
        epochs=1,
    )
    path = Path(g["manifest_path"])
    path.write_text(json.dumps({**json.loads(path.read_text()), "scope": "development", "test_sealed": True}))
    tables = _tables(tmp_path, g)
    scale_path = tmp_path / "region_uniform.json"
    scale_path.write_text(json.dumps({
        "method": "region_uniform",
        "kd_weight": 0.25,
        "seed": 17,
        "ratio": 1.0,
        "scale_inputs": training._scale_inputs(g),
        "target_sha256": file_sha256(tmp_path / "crop.npz"),
    }))
    return g, tables


def _equal_sample(a, b):
    assert set(a) == set(b)
    for key, value in a.items():
        if torch.is_tensor(value):
            assert value.dtype == b[key].dtype and torch.equal(value, b[key]), key
        else:
            assert value == b[key], key


def _data(cfg):
    cfg = train.validate_config(cfg)
    data = RAVDDataset(cfg, "train") if cfg["method"] == "A" else training.SingleImageTrainingData(cfg)
    return single_flip.training_data(cfg, data)


def test_default_is_center_crop_and_full_frame_reproduces_center_crop_when_fed_same_features(tmp_path):
    g = make_job(tmp_path, n_train=6, n_val=3, n_test=0)
    g.update(
        method="A",
        method_params={"kd_weight": 0.25},
        student_backbone="mobilenet_v3_large",
        trainable_stages=12,
        input_resolution=24,
        coef_a=0,
        coef_b=0,
        epochs=1,
    )
    assert global_teacher_source(g) == "center_crop"
    default_data = RAVDDataset(train.validate_config(g), "train")
    explicit_cc = RAVDDataset(train.validate_config({**g, "global_teacher_source": "center_crop"}), "train")
    assert torch.equal(default_data.t_glob, explicit_cc.t_glob)

    # Self-check: feeding the exact center-crop features into view slot 0 through the new
    # full_frame code path must reproduce the existing train_global logits bit-for-bit.
    g_arrays, _ = teacher.load_cache(g["teacher_global_cache"])
    v_arrays, v_meta = teacher.load_cache(g["teacher_view_cache"])
    swapped_views = v_arrays["features"].copy()
    swapped_views[:, 0, :] = g_arrays["features"]
    swapped_path = tmp_path / "view_with_cc_slot0.npz"
    teacher.save_cache(swapped_path, {**v_arrays, "features": swapped_views}, v_meta)

    swapped_cfg = train.validate_config({
        **g,
        "teacher_view_cache": str(swapped_path),
        "global_teacher_source": "full_frame",
    })
    with np.load(g["formal_head_path"], allow_pickle=False) as head:
        labels = [row["label"] for _, row in default_data.rows]
        reproduced = _global_teacher_logits(
            swapped_cfg, g["dataset"], default_data.image_ids, labels, head["W"], head["b"]
        )
    assert reproduced.dtype == default_data.t_glob.dtype
    assert torch.equal(reproduced, default_data.t_glob)


def test_full_frame_replaces_only_t_glob_for_A_and_region_uniform(tmp_path):
    g, _ = _make_dev_setup(tmp_path)
    with np.load(g["formal_head_path"], allow_pickle=False) as head:
        W, b = head["W"], head["b"]
    v_arrays, _ = teacher.load_cache(g["teacher_view_cache"])
    expected_ff = torch.from_numpy(teacher.head_logits(v_arrays["features"][:, 0], W, b).astype(np.float32))

    # Method A (G vs G')
    cfg_g = _config(tmp_path, g, "A")
    cfg_g_prime = {**cfg_g, "global_teacher_source": "full_frame"}
    data_g = _data(cfg_g)
    data_g_prime = _data(cfg_g_prime)
    assert torch.equal(data_g_prime.t_glob, expected_ff)
    assert not torch.equal(data_g.t_glob, data_g_prime.t_glob)
    for i in range(len(data_g)):
        _equal_sample(data_g_prime[i], {**data_g[i], "t_glob": expected_ff[i]})

    # Method region_uniform (R vs R'): region_targets and all other fields must remain bit-equal
    cfg_r = _config(tmp_path, g, "region_uniform")
    cfg_r_prime = {**cfg_r, "global_teacher_source": "full_frame"}
    data_r = _data(cfg_r)
    data_r_prime = _data(cfg_r_prime)
    assert torch.equal(data_r_prime.t_glob, expected_ff)
    assert torch.equal(data_r_prime.targets, data_r.targets)
    for i in range(len(data_r)):
        _equal_sample(data_r_prime[i], {**data_r[i], "t_glob": expected_ff[i]})


@pytest.mark.parametrize("method", ["A", "region_uniform"])
def test_default_and_explicit_center_crop_smoke_training_bitwise_identical(tmp_path, method):
    g, _ = _make_dev_setup(tmp_path)
    base = _config(tmp_path, g, method)
    cfg_default = {**base, "run_name": f"smoke_{method}_default", "output_dir": str(tmp_path / "runs")}
    cfg_cc = {
        **base,
        "run_name": f"smoke_{method}_cc",
        "output_dir": str(tmp_path / "runs"),
        "global_teacher_source": "center_crop",
    }

    def factory(num_classes, backbone, pretrained_state, **kwargs):
        return SpatialStudent(num_classes)

    rec_a = train.run_training(cfg_default, num_workers=0, device="cpu", student_factory=factory)
    rec_b = train.run_training(cfg_cc, num_workers=0, device="cpu", student_factory=factory)
    assert rec_a["status"] == rec_b["status"] == "completed"
    assert rec_a["selected_epoch"] == rec_b["selected_epoch"]

    dir_a = tmp_path / "runs" / cfg_default["run_name"]
    dir_b = tmp_path / "runs" / cfg_cc["run_name"]
    hist_a = json.loads((dir_a / "history.json").read_text())
    hist_b = json.loads((dir_b / "history.json").read_text())
    assert hist_a[0]["loss_components"] == hist_b[0]["loss_components"]
    assert hist_a[0]["val_metrics"] == hist_b[0]["val_metrics"]
    with np.load(dir_a / "val_predictions_selected.npz") as pa, np.load(dir_b / "val_predictions_selected.npz") as pb:
        for k in pa.files:
            assert np.array_equal(pa[k], pb[k]), k
    st_a = torch.load(dir_a / "selected.pt", map_location="cpu", weights_only=True)["model_state_dict"]
    st_b = torch.load(dir_b / "selected.pt", map_location="cpu", weights_only=True)["model_state_dict"]
    for k in st_a:
        assert torch.equal(st_a[k], st_b[k]), k


def test_validation_rejects_invalid_source_bad_boxes_and_incompatible_options(tmp_path):
    g, _ = _make_dev_setup(tmp_path)
    for bad in ("unknown", 123, None):
        with pytest.raises(ValueError, match="global_teacher_source"):
            train.validate_config({**g, "global_teacher_source": bad})

    with pytest.raises(ValueError, match="uncalibrated"):
        train.validate_config({
            **g,
            "method_params": {**g["method_params"], "global_target": "formal_cal"},
            "global_teacher_source": "full_frame",
        })

    # Corrupt view_boxes[0] so it does not equal [0, 0, w, h]
    v_arrays, v_meta = teacher.load_cache(g["teacher_view_cache"])
    bad_boxes = [list(boxes) for boxes in v_meta["view_boxes"]]
    bad_boxes[0] = [[1, 0, 24, 24], *bad_boxes[0][1:]]
    bad_view_path = tmp_path / "bad_view_box0.npz"
    teacher.save_cache(bad_view_path, v_arrays, {**v_meta, "view_boxes": bad_boxes})
    bad_cfg = train.validate_config({
        **g,
        "teacher_view_cache": str(bad_view_path),
        "global_teacher_source": "full_frame",
    })
    with pytest.raises(ValueError, match="view_boxes\\[0\\]"):
        RAVDDataset(bad_cfg, "train")

    # Corrupt view_boxes[1] so it differs from views.grid_boxes
    bad_grid = [list(boxes) for boxes in v_meta["view_boxes"]]
    bad_grid[0] = [bad_grid[0][0], [0, 0, 10, 10], *bad_grid[0][2:]]
    bad_grid_path = tmp_path / "bad_view_grid.npz"
    teacher.save_cache(bad_grid_path, v_arrays, {**v_meta, "view_boxes": bad_grid})
    bad_grid_cfg = train.validate_config({
        **g,
        "teacher_view_cache": str(bad_grid_path),
        "global_teacher_source": "full_frame",
    })
    with pytest.raises(ValueError, match="grid_boxes"):
        RAVDDataset(bad_grid_cfg, "train")


@pytest.mark.parametrize("method", ["A", "region_uniform"])
def test_default_matches_direct_head_training(tmp_path, method, monkeypatch):
    """Compare targets and one epoch to direct train_global head evaluation."""
    from experiments.ravd.data import dataset

    g, _ = _make_dev_setup(tmp_path)
    cfg = _config(tmp_path, g, method)

    def direct(config, dataset_name, image_ids, labels, W, b):
        arrays, meta = teacher.load_cache(config["teacher_global_cache"], expected_image_ids=image_ids)
        assert (meta["dataset"], meta["split"], meta["labels"]) == (dataset_name, "train", labels)
        return torch.from_numpy(teacher.head_logits(arrays["features"], W, b).astype(np.float32))

    def snapshot(root):
        data = (RAVDDataset(cfg, "train") if method == "A" else training.SingleImageTrainingData(cfg))
        other = data.t_views if method == "A" else data.targets
        record = train.run_training(cfg, num_workers=0, device="cpu", run_root=root,
                                    student_factory=lambda num_classes, **kwargs: SpatialStudent(num_classes))
        assert record["status"] == "completed"
        path = root / cfg["run_name"]
        row, = json.loads((path / "history.json").read_text())
        metrics = {k: v for k, v in row.items() if not k.endswith("_seconds")}
        state = torch.load(path / "selected.pt", map_location="cpu", weights_only=True)["model_state_dict"]
        with np.load(path / "val_predictions_selected.npz") as pred:
            outputs = {**dict(pred), **{k: v.numpy() for k, v in state.items()},
                       "t_glob": data.t_glob.numpy(), "other": other.numpy()}
        return metrics, {k: (v.shape, v.dtype, v.tobytes()) for k, v in outputs.items()}

    actual = snapshot(tmp_path / "default")
    monkeypatch.setattr(dataset, "_global_teacher_logits", direct)
    monkeypatch.setattr(training, "_global_teacher_logits", direct)
    assert actual == snapshot(tmp_path / "direct")
