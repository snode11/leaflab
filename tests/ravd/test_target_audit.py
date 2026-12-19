import json
from pathlib import Path

import numpy as np
import pytest
import torch

from experiments.ravd import losses, single_flip, single_region, single_training, train
from experiments.ravd.target_audit import controls, development, plan
from tests.ravd.test_nine import configs
from tests.ravd.test_single_diag_training import setup
from tests.ravd.test_single_ranking import SpatialStudent


def test_registered_matrix(tmp_path):
    sources, registered = plan.load()
    assert registered["seeds"] == [101, 211, 307, 401, 503]
    assert {key: len(v) * 2 for key, v in registered["families"].items()} == {
        "sdd": 22, "assignment": 18, "recipe": 28, "recipe_controls": 28, "calibrated_mean": 4}
    for rows in registered["families"].values():
        for coefficients in rows.values():
            assert not sum(coefficients.values()) and set(coefficients) <= set(plan.ARMS)
    development.queues(sources, tmp_path)
    for kind, n in (("anchors", 2), ("paired", 180)):
        jobs = json.loads((tmp_path / (kind + ".json")).read_text())["jobs"]
        assert len(set(j["run_name"] for j in jobs)) == len(jobs) == n
    assert set(plan.NEW).isdisjoint(plan.REUSED)
    assert {j["arm"] for j in jobs} == set(plan.NEW)
    assert len({(j["arm"], j["run_name"].split("_")[1], j["run_name"].split("_")[-1]) for j in jobs}) == 180
    for src in sources.values():
        assert set(src["reuse"]) == set(plan.REUSED)
        for a in plan.REUSED:
            with pytest.raises(ValueError):
                controls.config(src, a, 101)
        for arm in ("SV", "SD", "SM", "S9", "Sc"):
            cfg = controls.config(src, arm, 211)
            assert cfg["method"] == "region_sdd"
            assert cfg["coef_a"].hex() == src["S"]["config"]["coef_a"].hex()
            assert cfg["region_targets_path"] == src["native"]["config"]["region_targets_path"]
        mc = controls.config(src, "Mc", 211)
        assert mc["method"] == "region_uniform_class_mean" and mc["method_params"]["global_target"] == "formal_cal"
        assert mc["coef_a"].hex() == src["native"]["coef_a"].hex()
        c = {cell: controls.config(src, "Rc" + cell, 101) for cell in ("10", "01", "11")}
        for cell, cfg in c.items():
            assert cfg["method_params"]["global_target"] == "formal_cal"
            assert cfg["coef_a"].hex() == src["swap" if cell[1] == "1" else "native"]["coef_a"].hex()
            assert cfg["region_targets_path"] == src["swap" if cell[0] == "1" else "native"]["config"]["region_targets_path"]
        with pytest.raises(ValueError, match="registration"):
            train.validate_config(dict(c["10"], coef_a=c["11"]["coef_a"]))
        with pytest.raises(ValueError):
            controls.config(src, "R01", 17)


def test_assignments_and_confidence():
    ids = list(map(str, range(20)))
    labels, folds = np.arange(20) // 10, np.arange(20) % 5
    conf = np.linspace(.3, .95, len(ids))
    original = controls.donors(ids, labels, folds, 101)
    assert np.array_equal(original, controls.donors(ids, labels, folds, 101))
    assert not np.array_equal(original, controls.donors(ids, labels, folds, 211))
    for seed in plan.SEEDS:
        chosen = controls.donors(ids, labels, folds, seed, conf)
        assert np.all(labels[chosen] == labels) and np.all(folds[chosen] != folds)
        for i, j in enumerate(chosen):
            candidates = (labels == labels[i]) & (folds != folds[i])
            assert abs(conf[i] - conf[j]) == min(abs(conf[candidates] - conf[i]))
        reverse = controls.donors(ids[::-1], labels[::-1], folds[::-1], seed, conf[::-1])
        np.testing.assert_array_equal(chosen, len(ids) - 1 - reverse[::-1])
    with pytest.raises(ValueError, match="missing"):
        controls.donors(ids, labels, labels, 101)
    q = torch.arange(180).reshape(20, 9, 1)
    perm = lambda s: controls.substitute("Vr", s, ids, labels, folds, q)
    assert torch.all(perm(101) != q) and torch.equal(perm(101).sort(1).values, q)
    assert not torch.equal(perm(101), perm(211))
    assert torch.equal(controls.substitute("Dr", 101, ids, labels, folds, q), q[original])


def test_regsdd_and_calibrated_mean(tmp_path, setup, monkeypatch):
    from experiments.ravd import single_targets
    from experiments.ravd.data.dataset import file_sha256
    c, gc, _ = configs(tmp_path, setup)
    native = single_training.SingleImageTrainingData(c)
    labels = [row["label"] for _, row in native.rows]
    folds = [row["fold"] for _, row in native.rows]
    mean, counts = single_targets.compute_crop_class_mean(native.targets.numpy(), labels, folds)
    with np.load(c["region_targets_path"]) as z:
        meta = json.loads(str(z["metadata"]))
    meta.update(kind="crop_class_mean", label_source=single_targets.CLASS_MEAN_LABEL_SOURCE,
                min_donor_count=int(min(counts)), n_train=len(labels))
    path = tmp_path / "class.npz"
    np.savez(path, image_ids=native.image_ids, labels=labels, metadata=json.dumps(meta),
             donor_counts=counts, region_targets=mean)
    source = {"native": {"config": c}}
    for key, method in (("S", "region_sdd"), ("Mc", "region_uniform_class_mean")):
        scale = tmp_path / (key + ".json")
        cfg = dict(c, method=method, gradient_scale_path=str(scale))
        if key == "Mc":
            cfg["control_targets_path"] = str(path)
        scale.write_text(json.dumps(dict(method="region_sdd" if key == "S" else "region_uniform",
             seed=17, kd_weight=.25, ratio=cfg["coef_a"]*4, scale_inputs=single_training._scale_inputs(cfg),
             target_sha256=file_sha256(cfg["region_targets_path"]))))
        source[key] = dict(config=cfg, inputs={k: file_sha256(cfg[k]) for k in
                           ("region_targets_path", "gradient_scale_path")})
    monkeypatch.setattr(controls, "load", lambda: ({"aircraft": source}, None))
    model = SpatialStudent(3)
    ref = single_flip.training_data(gc, development.ds.RAVDDataset(gc, "train")).data
    original = single_training.SingleImageTrainingData(source["S"]["config"])
    for arm in ("SV", "SD", "SM", "Sc", "S9", "Mc", "Vr", "Dr", "Dm"):
        cfg = train.validate_config(controls.config(source, arm, 101))
        data = single_training.SingleImageTrainingData(cfg)
        sample = data[0]
        flip = single_flip.mirror_sample(sample)
        assert torch.equal(flip["region_targets"], sample["region_targets"][list(single_flip.CROP_PERMUTATION)])
        if arm in ("SM", "Mc"):
            assert torch.equal(data.targets, torch.from_numpy(mean))
        if arm in ("Sc", "Mc"):
            assert torch.equal(data.t_glob, ref.t_glob)
        else:
            assert torch.equal(data.t_glob, native.t_glob)
        if arm == "Mc":
            single_training.check_calibrations(cfg)
        if not arm.startswith("S"):
            continue
        if arm == "S9":
            assert torch.equal(data.targets[:, 0], torch.softmax(data.t_glob / 4, -1))
        if arm == "Sc":
            assert torch.equal(data.targets, native.targets)
        overview = ref.t_glob if arm == "Sc" else original.extra_targets["teacher_overview_logits"]
        assert torch.equal(data.extra_targets["teacher_overview_logits"], overview)
        assert torch.equal(flip["teacher_region_logits"].argmax(-1), flip["region_targets"].argmax(-1))
        batch = {k: torch.stack([data[i][k] for i in range(4)]) for k in sample if torch.is_tensor(sample[k])}
        batch["y"] = torch.tensor(labels[:4])
        value, terms = single_training.training_objective(cfg)(model, batch, 1)
        out, feat = model.forward_with_features(batch["views"])
        local = model.overview_head(single_region.pool_regions(feat, batch["region_boxes"]))
        base = losses.base_objective(batch["t_glob"], out["s_over"], out["pooled"], batch["y"])
        q = batch["region_targets"]
        right = q.argmax(-1) == batch["y"][:, None]
        gate = overview[:4].argmax(-1) == batch["y"]
        weight = torch.where(right == gate[:, None], 1., 2.)
        expected = base + cfg["coef_a"] * (weight * losses.kl_from_probs(q, local, 4)).mean() * 16
        torch.testing.assert_close(value, expected)
        assert terms["G"] == pytest.approx(base.item())
        value.backward()
        assert all(p.grad is not None and torch.isfinite(p.grad).all() for p in model.parameters())


def test_reuse_requires_training_records(tmp_path):
    from experiments.ravd.target_audit import references
    sources, _ = plan.load()
    with pytest.raises(FileNotFoundError):
        references.check_server(sources, tmp_path, tmp_path)
    c = sources["cub"]["S"]["config"]
    ref = sources["cub"]["reuse"]["S"]["101"]
    rec = dict(ref, selected_epoch=ref["epoch"], status="completed")
    references.match(c, rec, ref)
    for key in ("config_sha256", "input_sha256", "initial_state_sha256", "selected_epoch", "status"):
        with pytest.raises(ValueError):
            references.match(c, {**rec, key: None}, ref)


def test_anchor_and_publication_gate(monkeypatch):
    rows = [dict(epoch=e, order_sha256=str(e), val_metrics={"x": .5}, val_metrics_raw={"x": .125})
            for e in range(1, 61)]
    digest = plan.history_digest(rows)
    rows[-1]["val_metrics_raw"]["x"] = float(np.nextafter(.125, 1))
    assert plan.history_digest(rows) != digest
    with pytest.raises(ValueError):
        plan.history_digest(rows[:-1])
    monkeypatch.setattr(development, "git", lambda *args: args[-1])
    with pytest.raises(ValueError, match="publish"):
        development.verify()


def test_crossed_calibration_archives(tmp_path, monkeypatch):
    from copy import deepcopy
    from experiments.ravd.data.dataset import file_sha256
    src = deepcopy(plan.load()[0]["cub"])
    for key in ("native", "swap"):
        for field in ("region_targets_path", "gradient_scale_path"):
            path = tmp_path / (key + field)
            path.write_text(key + field)
            src[key]["config"][field] = str(path)
            src[key]["inputs"][field] = file_sha256(path)
    monkeypatch.setattr(controls, "load", lambda: ({"cub": src}, None))
    for arm in ("R10", "R01"):
        c = controls.config(src, arm, 101)
        scale = src["swap" if arm[-1] == "1" else "native"]
        assert controls.calibration_target(c) == scale["config"]["region_targets_path"]
        assert controls.calibration_target(c) != c["region_targets_path"]
    Path(c["region_targets_path"]).write_text("changed")
    with pytest.raises(ValueError, match="input mismatch"):
        controls.calibration_target(c)


def test_missing_verification_blocks_official_access(monkeypatch):
    from experiments.ravd.target_audit import evaluation
    monkeypatch.setattr(evaluation, "verify", lambda: ("commit", {}))
    monkeypatch.setattr(evaluation, "read", lambda path: {"commit": "unpublished"})
    with pytest.raises(ValueError, match="verification receipt"):
        evaluation.authorize()
    monkeypatch.setattr(evaluation, "verify", lambda: ("commit", {"runs": []}))
    monkeypatch.setattr(evaluation, "read", lambda path: {"commit": "commit"})
    with pytest.raises(ValueError, match="coverage"):
        evaluation.authorize()
