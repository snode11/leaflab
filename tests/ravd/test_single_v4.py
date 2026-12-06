from copy import deepcopy
import json
from pathlib import Path
import sys

import numpy as np
import pytest
import torch

from experiments.ravd import perms, single_targets, single_training as training, single_v4 as v4, train
from experiments.ravd.data.dataset import make_loader
from tests.ravd.test_single_mechanism import _control, mech
from tests.ravd.test_single_ranking import SpatialStudent


def config(mech, method, donor=None):
    cfg = _control(mech, "control_region_ret", "replay_region_rank", 0.25)
    cfg.update(method=method, seed=613, run_name=f"{method}_x25_s613")
    if donor is not None:
        cfg["control_targets_path"] = str(donor)
    return train.validate_config(cfg)


def batch(cfg, order=None):
    data = training.SingleImageTrainingData(cfg)
    return next(iter(make_loader(data, len(data), order=order, num_workers=0)))


def assert_tensor_bytes(left, right):
    assert (left.shape, left.dtype) == (right.shape, right.dtype)
    assert left.detach().contiguous().numpy().tobytes() == right.detach().contiguous().numpy().tobytes()


def assert_batch_equal(left, right):
    assert left.keys() == right.keys()
    for key, value in left.items():
        if torch.is_tensor(value):
            assert_tensor_bytes(value, right[key])
        else:
            assert value == right[key]


def test_ret_matches_v3_components_and_adamw_update_bit_for_bit(mech):
    train.apply_determinism("cpu")
    torch.manual_seed(613)
    reference = config(mech, "control_region_ret")
    main = config(mech, v4.MAIN)
    inputs = batch(reference)
    assert_batch_equal(inputs, batch(main))
    original = SpatialStudent(3).train()
    results = []
    for cfg in (reference, main):
        model = deepcopy(original)
        optimizer = train._optimizer(model, cfg)
        total, parts = training.training_objective(cfg)(model, inputs, 1)
        total.backward()
        optimizer.step()
        results.append((total, parts, model.state_dict()))
    (loss1, parts1, state1), (loss2, parts2, state2) = results
    assert_tensor_bytes(loss1, loss2)
    assert {"G", "replay", "control_region_ret"} <= parts1.keys() == parts2.keys()
    assert np.array(list(parts1.values())).tobytes() == np.array([parts2[k] for k in parts1]).tobytes()
    assert any(not torch.equal(state1[k], value) for k, value in original.state_dict().items())
    assert state1.keys() == state2.keys()
    for key in state1:
        assert_tensor_bytes(state1[key], state2[key])


def assert_ret_inputs(cfg, original, actual, expected, epoch):
    """Compare against v3 on the specified teacher inputs, including the student's gradients."""
    model = SpatialStudent(3).train()
    reference = {**cfg, "method": "control_region_ret"}
    reference.pop("control_targets_path", None)
    objective = training.training_objective(reference)
    _, own_parts = objective(model, original, epoch)
    wanted, parts = objective(model, expected, epoch)
    loss, actual_parts = training.training_objective(cfg)(model, actual, epoch)
    assert actual_parts == parts
    assert own_parts["control_region_ret"] != parts["control_region_ret"]
    assert {k: v for k, v in own_parts.items() if k != "control_region_ret"} == {
        k: v for k, v in parts.items() if k != "control_region_ret"}
    assert_tensor_bytes(loss, wanted)
    for a, b in zip(torch.autograd.grad(loss, model.parameters()), torch.autograd.grad(wanted, model.parameters())):
        assert_tensor_bytes(a, b)


def test_vfixed_uses_the_image_cycle_only_for_ret(mech):
    main, fixed = config(mech, v4.MAIN), config(mech, v4.VFIXED)
    original = batch(main)
    ids = original["image_ids"]
    cycles = dict(zip(ids, perms.cycle_table(ids, perms.SALT_VFIXED)))
    for mapping in cycles.values():
        assert perms.is_single_nine_cycle(mapping)
        assert (mapping != np.arange(9)).all()
    for epoch, order in ((1, np.arange(len(ids))), (7, np.arange(len(ids))[::-1])):
        inputs = batch(main, order)
        actual = batch(fixed, order)
        expected_local = torch.stack([local[cycles[i]] for local, i in zip(inputs["teacher_region_logits"],
                                                                           inputs["image_ids"])])
        assert_ret_inputs(fixed, inputs, actual, {**inputs, "teacher_region_logits": expected_local}, epoch)
        assert_batch_equal(inputs, actual)
    with pytest.raises(ValueError, match="one image ID per row"):
        training.training_objective(fixed)(SpatialStudent(3), {**original, "image_ids": ids[:1]}, 1)


def test_donor_cli_selects_other_folds_and_changes_only_ret_teachers(mech, tmp_path, monkeypatch):
    path = tmp_path / "ret_donor.npz"
    monkeypatch.setattr(sys, "argv", ["single_targets", "ret_donor", "--manifest", mech.g["manifest_path"],
                                     "--teacher-dir", str(mech.root), "--out", str(path)])
    single_targets.main()
    rows = [r for r in json.loads(Path(mech.g["manifest_path"]).read_bytes())["records"] if r["split"] == "train"]
    ids = [r["image_id"] for r in rows]
    labels, folds = (np.array([r[k] for r in rows]) for k in ("label", "fold"))
    with np.load(path, allow_pickle=False) as table:
        arrays = dict(table)
    donors = arrays["donor_rows"]
    assert arrays["image_ids"].tolist() == ids
    assert json.loads(str(arrays["metadata"]))["salt"] == single_targets.SALT_DONOR
    np.testing.assert_array_equal(donors, single_targets.select_donors(ids, labels, folds))
    assert (labels[donors] == labels).all() and (folds[donors] != folds).all()
    main, donor = config(mech, v4.MAIN), config(mech, v4.DONOR, path)
    order = np.random.default_rng(613).permutation(len(ids))
    own = batch(main, order)
    actual = batch(donor, order)
    raw = torch.from_numpy(mech.raw).float()[donors[order]]
    expected = {**own, "teacher_overview_logits": raw[:, 0], "teacher_region_logits": raw[:, 1:]}
    assert_batch_equal(actual, expected)
    assert_ret_inputs(donor, own, actual, expected, 3)

    donors[0] = 0
    np.savez(path, **arrays)
    with pytest.raises(ValueError, match="RET donor rows"):
        training.SingleImageTrainingData(donor)


def test_ret_configs_require_the_paired_quarter_scales_and_only_donor_takes_a_table(mech):
    cfg = config(mech, v4.MAIN)
    for key in ("coef_a", "coef_b"):
        with pytest.raises(ValueError, match="calibration"):
            training.training_objective({**cfg, key: np.nextafter(cfg[key], np.inf)})
    for changes in ({"main": "replay_edge_rank"}, {"rank_scale_multiplier": 1.0}, {"scale_multiplier": 1.0}):
        with pytest.raises(ValueError):
            train.validate_config({**cfg, "method_params": {**cfg["method_params"], **changes}})
    for method in (v4.MAIN, v4.VFIXED):
        with pytest.raises(ValueError, match="control_targets_path"):
            config(mech, method, mech.root / "edges_donor.npz")
    with pytest.raises(ValueError, match="control_targets_path"):
        config(mech, v4.DONOR)
    with pytest.raises(ValueError, match="provenance"):
        training.SingleImageTrainingData(config(mech, v4.DONOR, mech.root / "edges_donor.npz"))
