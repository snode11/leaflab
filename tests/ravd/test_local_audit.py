import json
from pathlib import Path

import numpy as np
import pytest
from scipy.special import softmax
import torch

from experiments.ravd import perms, single_flip, single_stats, single_targets, single_training, train
from experiments.ravd.data.dataset import RAVDDataset, file_sha256
from experiments.ravd.local_audit import controls, development, diagnostics, evaluation, plan, references
from tests.ravd.test_nine import configs
from tests.ravd.test_single_diag_training import setup
from tests.ravd.test_single_ranking import SpatialStudent


def test_registration_and_queues(tmp_path):
    sources, registered = plan.load()
    assert registered["seeds"] == [101, 211, 307, 401, 503]
    assert registered["statistics"]["root"] == 20270420 and registered["statistics"]["draws"] == 20000
    assert {k: len(v)*2 for k, v in registered["families"].items()} == {"neighborhood": 32, "dispersion": 14}
    assert set(registered["families"]["dispersion"]) == {
        "Mh-M", "Mch-Mc", "Mch-Gcal", "Mh-G", "D00-DV", "DV-Mh", "DV-G"}
    assert registered["families"]["neighborhood"] == {
        f"{a}-{b}": {a: 1, b: -1} for a in plan.NEIGHBORHOOD for b in ("Gcal", "Rc00")}
    development.queues(sources, tmp_path)
    for queue, count in (("anchors", 2), ("paired", 110)):
        jobs = plan.read(tmp_path / (queue + ".json"))["jobs"]
        assert len({j["run_name"] for j in jobs}) == len(jobs) == count
        assert all(train.validate_config(tmp_path / j["config"])["run_name"] == j["run_name"] for j in jobs)
    assert {j["arm"] for j in jobs} == set(plan.NEW)
    for src in sources.values():
        assert set(src["reuse"]) == set(plan.REUSED)
        for a in plan.REUSED:
            assert set(src["reuse"][a]) == set(map(str, plan.SEEDS))
            assert all(("server" in r) == (a in ("Rc00", "Mc")) for r in src["reuse"][a].values())
    with pytest.raises(FileNotFoundError):
        references.check_server(sources, tmp_path)


def test_drift_rejected(monkeypatch):
    sources, registered = plan.load()
    src = sources["cub"]
    cfg = controls.config(src, "Rt111", 211)
    for edit in (dict(coef_a=np.nextafter(cfg["coef_a"], 0.)), dict(local_audit_arm="Rt099"),
                 dict(local_audit_arm="Rt125"), dict(method_params=src["native"]["config"]["method_params"]),
                 dict(selection_source="raw"), dict(seed=307), dict(region_targets_path="another.npz")):
        with pytest.raises(ValueError):
            train.validate_config({**cfg, **edit})
    with pytest.raises(ValueError):
        train.validate_config({k: v for k, v in cfg.items() if k != "local_audit_arm"})
    for arm, seed in (("M", 101), ("Rc00", 101), ("anchor", 211), ("Rt090", 17), ("unknown", 101)):
        with pytest.raises(ValueError):
            controls.config(src, arm, seed)
    src["native"]["config"]["coef_a"] *= .9
    monkeypatch.setattr(plan, "read", lambda p: sources if p.name == "sources.json" else registered)
    with pytest.raises(ValueError, match="plan drift"):
        plan.load()


def test_axes():
    assert plan.TAU == dict(Rt080=.8, Rt090=.9, Rt111=1/.9, Rt125=1/.8)
    assert plan.WEIGHT == dict(Rl067=2/3, Rl080=.8, Rl125=1.25, Rl150=1.5)
    for src in plan.load()[0].values():
        ref = src["native"]["config"]
        for arm in plan.NEW:
            c = controls.config(src, arm, 401)
            assert c["coef_a"].hex() == (ref["coef_a"] * plan.WEIGHT.get(arm, 1)).hex()
            assert c["region_targets_path"] == ref["region_targets_path"]
            assert c["gradient_scale_path"] == ref["gradient_scale_path"]
            assert (c["method_params"].get("global_target") == "formal_cal") == (arm not in ("Mh", "DV"))
    logits = np.random.default_rng(12).normal(size=(10, 10, 6)).astype("f4")
    tau = np.tile(np.linspace(.6, 2., 5), 2)
    native = single_targets._crop_probs(logits, tau).astype("f4")
    assert controls.scaled(logits, tau, 1.).tobytes() == native.tobytes()
    for factor in plan.TAU.values():
        expected = softmax(logits[:, 1:] / (4 * (tau * factor)[:, None, None]), axis=-1)
        np.testing.assert_array_equal(controls.scaled(logits, tau, factor), expected.astype("f4"))


def test_entropy_crossfold_and_boundary():
    y, k = np.arange(40) // 20, np.arange(40) % 5
    q = softmax(np.random.default_rng(8).normal(size=(40, 9, 4)), axis=-1).astype("f4")
    mean, _ = single_targets.compute_crop_class_mean(q, y, k)
    out, report = controls.sharpen(q, mean, y, k)
    assert report["max_abs_error"] <= 1e-10 and len(report["groups"]) == 10
    assert out.dtype == np.float64 and np.all(out == out[:, :1])
    for g in report["groups"]:
        label, fold, tau = g["label"], g["fold"], g["tau_match"]
        own = (y == label) & (k == fold)
        donors = q[(y == label) & (k != fold)].astype(float)
        assert 0 < tau < 1 and not g["boundary"]
        target = -(donors * np.log(donors)).sum(-1).mean()
        assert abs(controls.entropy(out[own][0, 0]) - target) <= 1e-10
        np.testing.assert_allclose(out[own], softmax(np.log(mean[own].astype(float)) / tau, axis=-1))
    uniform = np.full((2, 4), .25)
    _, tau, boundary, _ = controls.match_entropy(uniform, [np.log(4), np.log(4) + 1e-12])
    assert np.all(tau == 1) and np.all(boundary)
    with pytest.raises(ValueError, match="converge"):
        controls.match_entropy(uniform, [.1, .2])


def test_dv_uses_receiver_cycle_after_donor():
    ids = [f"id_{i}" for i in range(30)]
    y, k = np.arange(30) // 15, np.arange(30) % 5
    q = np.arange(30 * 9 * 3).reshape(30, 9, 3)
    rows = single_targets.select_donors(ids, y, k)
    cycle = perms.cycle_table(ids, perms.SALT_VFIXED)
    expected = np.take_along_axis(q[rows], cycle[:, :, None], axis=1)
    assert controls.dv(ids, y, k, q).tobytes() == expected.tobytes()
    assert not np.array_equal(expected, q[rows[:, None], cycle[rows]])
    assert all(perms.is_single_nine_cycle(row) for row in cycle)


def test_training_path_and_initialization(tmp_path, setup, monkeypatch):
    c, gc, _ = configs(tmp_path, setup)
    native = single_training.SingleImageTrainingData(c)
    calibrated = single_flip.training_data(gc, RAVDDataset(gc, "train")).data
    q = native.targets.numpy()
    labels = [r["label"] for _, r in native.rows]
    folds = [r["fold"] for _, r in native.rows]
    ids = native.image_ids
    mean, _ = single_targets.compute_crop_class_mean(q, labels, folds)
    path = tmp_path / "mean.npz"
    np.savez(path, image_ids=ids, labels=labels, region_targets=mean)
    scale = Path(c["gradient_scale_path"])
    scale.write_text(json.dumps(dict(method="region_uniform", kd_weight=.25, seed=17, ratio=c["coef_a"]*4,
                                     target_sha256=file_sha256(c["region_targets_path"]),
                                     scale_inputs=single_training._scale_inputs(c))))
    with np.load(tmp_path / "formal_view_logits.npz") as z:
        logits = z["logits"]
    tables = {a: controls.digest(controls.scaled(logits, np.full(len(q), 1.75), t)) for a, t in plan.TAU.items()}
    tables["DV"] = controls.digest(controls.dv(ids, labels, folds, q))
    src = dict(native=dict(config=c, coef_a=c["coef_a"], inputs={k: file_sha256(c[k]) for k in
                    ("region_targets_path", "gradient_scale_path")}), targets=dict(tables=tables),
               Mc=dict(config=dict(control_targets_path=str(path)), inputs=dict(control_targets_path=file_sha256(path))))
    monkeypatch.setattr(controls, "load", lambda: ({"aircraft": src}, None))
    model = SpatialStudent(3)
    for a in plan.NEW:
        cfg = train.validate_config(controls.config(src, a, 101))
        data = single_training.SingleImageTrainingData(cfg)
        assert torch.equal(data.t_glob, (native if a in ("Mh", "DV") else calibrated).t_glob)
        if a in plan.WEIGHT:
            assert torch.equal(data.targets, native.targets)
        if a in ("Mh", "Mch"):
            assert np.array_equal(data.targets.numpy(), controls.sharpen(q, mean, labels, folds)[0])
        if a == "DV":
            mirrored = single_flip.mirror_sample(data[0])
            assert torch.equal(mirrored["region_targets"], data.targets[0, list(single_flip.CROP_PERMUTATION)])
        objective = single_training.training_objective(cfg)
        batch = next(iter(train.make_loader(data, 4, num_workers=0)))
        value, terms = objective(model, batch, 1)
        assert value.item() == pytest.approx(terms["H"]*.75 + terms["K"]*.25 + cfg["coef_a"]*terms["local"])
        if a == "Rt080":
            state = train._state_sha256(model)
            rng = torch.get_rng_state()
            losses = diagnostics.initial_losses(cfg, model, single_flip.training_data(cfg, data), torch.device("cpu"), 0)
            assert state == train._state_sha256(model) and torch.equal(torch.get_rng_state(), rng)
            assert losses["M"] == losses["Mc"] and losses["Mh"] == losses["Mch"]
            assert losses["Rl150"]["weighted"] == pytest.approx(losses["Rc00"]["weighted"] * 1.5)
    scale.write_text("{}")
    with pytest.raises(ValueError, match="input mismatch"):
        single_training.check_calibrations(cfg)


def test_analysis_no_equivalence():
    labels = np.array([0, 0, 1, 1, 1])
    correct = single_stats.Predictions(np.arange(5), labels, np.eye(2)[labels])
    wrong = single_stats.Predictions(np.arange(5), labels, np.eye(2)[1 - labels])
    runs = {d: {a: dict.fromkeys(plan.SEEDS, correct) for a in plan.ARMS} for d in plan.DATASETS}
    runs["aircraft"]["Gcal"] = dict.fromkeys(plan.SEEDS, wrong)
    runs["aircraft"]["Rl150"] = dict.fromkeys(plan.SEEDS, wrong)
    result = evaluation.analyze(runs)
    assert result["aircraft"] == dict(stable=False, supported=7, unsupported=["Rl150"])
    assert {f: len(v) for f, v in result["families"].items()} == {"neighborhood": 32, "dispersion": 14}
    for rows in result["families"].values():
        for r in rows:
            assert r["p"] <= r["holm"] and r["q"] <= r["by"]
            assert r["decision"] in ("positive", "negative", "unresolved")
            if r["dataset"] == "cub":
                assert r["decision"] == "unresolved" and r["q"] == 1 and r["zero_draws"] == 20000
    del runs["cub"]["M"][101]
    with pytest.raises(ValueError, match="coverage"):
        evaluation.analyze(runs)


def test_anchor_drift_stops_before_paired(monkeypatch, tmp_path):
    sources, registered = plan.load()
    calls = []
    monkeypatch.setattr(development, "WORK", tmp_path)
    monkeypatch.setattr(development, "LOCKS", tmp_path)
    monkeypatch.setattr(development, "FREEZE", tmp_path / "frozen.json")
    (tmp_path / "gpu0.lock").touch()
    monkeypatch.setenv("CUBLAS_WORKSPACE_CONFIG", ":4096:8")
    monkeypatch.setattr(development, "publish_gate", lambda: "published")
    monkeypatch.setattr(development.subprocess, "check_output", lambda *args, **kw: "NVIDIA L40")
    monkeypatch.setattr(development.subprocess, "run", lambda args, **kw: calls.append(args))
    monkeypatch.setattr(development, "precheck", lambda s: {})
    monkeypatch.setattr(train, "_provenance", lambda *args: {"code_sha256": "code"})
    def drift(sources, queue):
        raise ValueError("bitwise anchor drift")
    monkeypatch.setattr(development, "audit", drift)
    with pytest.raises(ValueError, match="drift"):
        development.train_pairs(sources, registered, "0")
    assert len(calls) == 1 and calls[0][2:4] == ["tools.gpu_pool", "run"]
    assert str(tmp_path / "anchors.json") in calls[0]
    monkeypatch.setattr(evaluation, "verify", lambda: ("published", {}))
    monkeypatch.setattr(evaluation, "read", lambda path: {"commit": "other"})
    with pytest.raises(ValueError, match="receipt"):
        evaluation.authorize()
