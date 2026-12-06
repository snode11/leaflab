"""Preregistration and test-unlock checks for the v3 single-image confirmation, and the unchanged v0-v2 labels."""
from __future__ import annotations

import copy
import hashlib
import json
import os
from pathlib import Path

import pytest
import torch

from experiments.ravd import evaluate, freeze, single_stats, train
from tests.ravd._support import make_job, write_spec
from tests.ravd.test_train import StubStudent


SEEDS = [101, 211, 307, 401, 503]
RATIOS = {"crop_replay": 0.8, "region_rank": 1.2, "edge_rank": 2.0}


@pytest.fixture
def code_root(tmp_path, monkeypatch):
    """A synthetic code tree holding the statistics script, used for snapshots and verification."""
    root = tmp_path / "code"
    root.mkdir()
    (root / "stats.py").write_text("# legacy statistics\n", encoding="utf-8")
    (root / "single_stats.py").write_text("# confirmation statistics\n", encoding="utf-8")
    monkeypatch.setattr(freeze, "_CODE_ROOT", root)
    return root


def _checkpoint(config, path):
    torch.manual_seed(29)
    model = StubStudent(3, config["student_backbone"], config["pretrained_state_path"])
    torch.save({"model_state_dict": model.state_dict(), "epoch": 3}, path)


@pytest.fixture
def job(tmp_path):
    config = make_job(tmp_path)
    checkpoint = tmp_path / "selected.pt"
    _checkpoint(config, checkpoint)
    return config, checkpoint


def _read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _write(path, obj):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False), encoding="utf-8")
    return path


def _edit(path, change):
    obj = _read(path)
    change(obj)
    _write(path, obj)


def _sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _statistics(h2_confidence):
    return {"metric": "macro_recall", "n_boot": 20000, "rng_seed": single_stats.RNG_SEED, "image_resampling": "class_stratified",
            "seed_resampling": "paired", "shared_indices": True, "interval": "percentile", "sides": "two_sided",
            "familywise_alpha": 0.05, "correction": "bonferroni",
            "h1": {"confidence": 0.975, "min_effect_pp": 0.5},
            "h2": {"confidence": h2_confidence, "requires": "h1"},
            "fixed_models_interval": {"image_resampling": "class_stratified", "seed_resampling": "none"},
            "script": "single_stats.py"}


def _main_method(edge):
    return "replay_edge_rank" if edge else "replay_region_rank"


def _audited_configs(edge):
    ranking = "edge_rank" if edge else "region_rank"
    replay = {"kd_weight": 0.25, "scale_multiplier": 0.25}
    return {
        f"{_main_method(edge)}_x25": {"method": _main_method(edge), "coef_a": RATIOS["crop_replay"] * 0.25,
                                      "coef_b": RATIOS[ranking] * 0.25,
                                      "method_params": {**replay, "rank_scale_multiplier": 0.25}},
        "crop_replay_x25": {"method": "crop_replay", "coef_a": RATIOS["crop_replay"] * 0.25, "coef_b": 0,
                            "method_params": replay},
    }


def _write_audits(root, edge):
    """Calibration files and the two server audits, as single_dev_audit writes them."""
    ranking = "edge_rank" if edge else "region_rank"
    scales = {m: _write(root / "scales" / f"{m}.json", {"method": m, "ratio": RATIOS[m]})
              for m in ("crop_replay", ranking)}
    configs = _audited_configs(edge)
    groups = {}
    for name, cfg in configs.items():
        inputs = {"gradient_scale_path": _sha(scales["crop_replay"])}
        if cfg["coef_b"]:
            inputs["rank_gradient_scale_path"] = _sha(scales[ranking])
        groups[name] = [{"directory": f"/runs/{name}_s{s}", "seed": s, "method": cfg["method"],
                         "coef_a": cfg["coef_a"], **({"coef_b": cfg["coef_b"]} if cfg["coef_b"] else {}),
                         "method_params": cfg["method_params"], "config_sha256": "0" * 64,
                         "input_sha256": inputs, "macro_recall": 0.7} for s in (17, 29)]
    groups["G_025"] = []
    main = f"{_main_method(edge)}_x25"
    cstar = {"seeds": [17, 29], "valid_runs": 4, "groups": groups, "main_candidate": main,
             "baselines": {"G": {"selected_candidate": "G_025", "macro_recall_by_seed": [0.6, 0.6],
                                 "mean_macro_recall": 0.6},
                           "crop_replay": {"selected_candidate": "crop_replay_x25",
                                           "macro_recall_by_seed": [0.7, 0.7], "mean_macro_recall": 0.7}},
             "cstar": "crop_replay"}
    step2 = {"main_method": "replay_combo", "selected_method": _main_method(edge),
             "methods": {cfg["method"]: {"selected_candidate": name, "coef_a": cfg["coef_a"], "coef_b": cfg["coef_b"],
                                         "method_params": cfg["method_params"]} for name, cfg in configs.items()}}
    _write(root / "audits" / "cstar_audit.json", cstar)
    _write(root / "audits" / "step2_audit.json", step2)


def _refresh_audit_digests(root):
    """Re-point the audited calibration digests after a calibration file is edited."""
    def change(cstar):
        for rows in cstar["groups"].values():
            for row in rows:
                for key, name in (("gradient_scale_path", "crop_replay"), ("rank_gradient_scale_path", None)):
                    if key in row["input_sha256"]:
                        path = root / "scales" / f"{name or row['method'].removeprefix('replay_')}.json"
                        row["input_sha256"][key] = _sha(path)
    _edit(root / "audits" / "cstar_audit.json", change)


def _single_image(base, **changes):
    single = {**base, "student_backbone": "mobilenet_v3_large", "trainable_stages": 12, "input_resolution": 352,
              "coef_a": 0, "coef_b": 0, "method": "A", "method_params": {"kd_weight": 0.25}}
    return {**single, **changes}


def _control_job_methods(edge):
    """The method each H2 control role trains."""
    methods = {"fixed_mismatch": "control_rank_vfixed", "cross_image_donor": "control_cross_image_donor"}
    if edge:
        methods.update(direct_region_ranking="replay_region_rank", same_strip_ranking="control_strip_rank")
    return methods


def _jobs(root, base, edge):
    """Fixture jobs built from methods that exist on main and pass train.validate_config."""
    runs = str(root / "runs")
    base = {**base, "epochs": 20, "output_dir": runs}
    targets = {"region_targets_path": "/work/targets/crop.npz", "gradient_scale_path": "/work/scales/crop_replay.json"}
    configs = _audited_configs(edge)
    main_cfg, replay_cfg = configs[f"{_main_method(edge)}_x25"], configs["crop_replay_x25"]
    ranking = "edge_rank" if edge else "region_rank"
    jobs = [{**base, "run_name": "synthetic_b_s101", "seed": 101}]
    for dataset in ("cub", "aircraft"):
        for seed in SEEDS:
            jobs.append(_single_image(base, run_name=f"{dataset}_main_s{seed}", dataset=dataset, seed=seed, **main_cfg,
                                      **targets, edge_targets_path="/work/targets/edges.npz",
                                      rank_gradient_scale_path=f"/work/scales/{ranking}.json"))
            jobs.append(_single_image(base, run_name=f"{dataset}_cstar_s{seed}", dataset=dataset, seed=seed,
                                      **replay_cfg, **targets))
    main_job = _single_image(base, dataset="cub", **main_cfg, **targets, edge_targets_path="/work/targets/edges.npz",
                             rank_gradient_scale_path=f"/work/scales/{ranking}.json")
    for seed in SEEDS:
        for role, method in _control_job_methods(edge).items():
            if role == "direct_region_ranking":
                cfg = {**main_job, "method": method, "rank_gradient_scale_path": "/work/scales/region_rank.json"}
            else:
                cfg = {**main_job, "method": method,
                       "method_params": {"main": _main_method(edge), **main_cfg["method_params"]}}
                if role == "cross_image_donor":
                    cfg["control_targets_path"] = "/work/targets/donor.npz"
            jobs.append({**cfg, "run_name": f"cub_{role}_s{seed}", "seed": seed})
    jobs.append(_single_image(base, run_name="cub_g_wall_s101", dataset="cub", seed=101, epochs=200))
    paths = []
    for cfg in jobs:
        train.validate_config(cfg)
        paths.append(_write(root / "configs" / f"{cfg['run_name']}.json", cfg))
    return [os.path.relpath(p, root) for p in paths]


def _families(edge):
    main = f"{_main_method(edge)}_x25"
    secondary = [{"name": "H2-mismatch", "a": main, "b": "control_rank_vfixed", "dataset": "cub"},
                 {"name": "H2-donor", "a": main, "b": "control_cross_image_donor", "dataset": "cub"}]
    if edge:
        secondary += [{"name": "H2-direct", "a": main, "b": "replay_region_rank_x25", "dataset": "cub"},
                      {"name": "H2-strip", "a": main, "b": "control_strip_rank", "dataset": "cub"}]
    primary = [{"name": f"H1-{d}", "a": main, "b": "crop_replay_x25", "dataset": d} for d in ("cub", "aircraft")]
    return primary, secondary


def _control_methods(edge):
    methods = {
        "fixed_mismatch": {"name": "control_rank_vfixed",
                           "config": {"method": "control_rank_vfixed", "main": _main_method(edge)}},
        "cross_image_donor": {"name": "control_cross_image_donor",
                              "config": {"method": "control_cross_image_donor", "main": _main_method(edge),
                                         "label_source": "cross_image_donor"}},
    }
    if edge:
        methods["direct_region_ranking"] = {"name": "replay_region_rank_x25",
                                            "config": {"method": "replay_region_rank"}}
        methods["same_strip_ranking"] = {"name": "control_strip_rank",
                                         "config": {"method": "control_strip_rank", "main": _main_method(edge)}}
    return methods


def _prereg_spec(root, config, *, edge=False):
    (root / "runs").mkdir(exist_ok=True)
    _write_audits(root, edge)
    manifest = os.path.relpath(config["manifest_path"], root)
    primary, secondary = _families(edge)
    ranking = "edge_rank" if edge else "region_rank"
    spec = {
        "label": "v3",
        "manifests": {name: manifest for name in ("cub", "aircraft", config["dataset"])},
        "run_roots": ["runs"],
        "audits": {"cstar": "audits/cstar_audit.json", "step2": "audits/step2_audit.json"},
        "calibration": {"main": {"coef_a": "scales/crop_replay.json", "coef_b": f"scales/{ranking}.json"},
                        "comparator": {"coef_a": "scales/crop_replay.json"}},
        "methods": {"main": {"name": f"{_main_method(edge)}_x25"}, "comparator": {"name": "crop_replay_x25"},
                    **_control_methods(edge)},
        "job_configs": _jobs(root, config, edge),
        "selection_rules": {"main_method": "两种子平均验证宏召回最高"},
        "primary_family": primary,
        "secondary_family": secondary,
        "seeds": SEEDS,
        "time_limit": {"epochs": 20},
        "statistics": _statistics(0.9875 if edge else 0.975),
    }
    return _write(root / "prereg_spec.json", spec)


def _finish_main_run(root, name="cub_main_s101", seconds=(10.0, 2.5, 11.0, 2.5)):
    directory = root / "runs" / name
    _write(directory / "run_record.json", {"status": "completed", "selected_epoch": 2})
    _write(directory / "history.json", [{"epoch": 1, "train_seconds": seconds[0], "val_seconds": seconds[1]},
                                        {"epoch": 2, "train_seconds": seconds[2], "val_seconds": seconds[3]}])
    return sum(seconds)


def _unlock_spec(root, config, checkpoint, *, limit=26.0, **extra):
    prereg_spec = _read(root / "prereg_spec.json")
    paths = list(prereg_spec["job_configs"])
    wall = _read(root / "configs" / "cub_g_wall_s101.json")
    if limit is not None:
        wall["wall_clock_limit_seconds"] = limit
    paths[paths.index("configs/cub_g_wall_s101.json")] = os.path.relpath(
        _write(root / "unlock_configs" / "cub_g_wall_s101.json", wall), root)
    spec = {"label": "v3", "preregistration": "prereg.json", "manifests": prereg_spec["manifests"],
            "job_configs": paths,
            "test_checkpoints": [{"config": "configs/synthetic_b_s101.json",
                                  "checkpoint": os.path.relpath(checkpoint, root)}], **extra}
    return _write(root / "unlock_spec.json", spec)


@pytest.fixture
def prereg(tmp_path, code_root, job):
    freeze.build_preregistration(_prereg_spec(tmp_path, job[0]), tmp_path / "prereg.json")
    return tmp_path / "prereg.json"


@pytest.fixture
def unlocked(tmp_path, prereg, job):
    _finish_main_run(tmp_path)
    frozen = tmp_path / "frozen_v3.json"
    freeze.build_frozen(_unlock_spec(tmp_path, *job), frozen)
    return frozen


# Normal flow ---------------------------------------------------------------------------------------------


@pytest.mark.parametrize("edge", [False, True])
def test_v3_preregister_unlock_verify(tmp_path, code_root, job, edge):
    spec = _prereg_spec(tmp_path, job[0], edge=edge)
    # Development runs with other seeds on CUB may already exist.
    _write(tmp_path / "runs" / "cub_dev_s17" / "config.json", {"dataset": "cub", "seed": 17})
    _write(tmp_path / "runs" / "cub_dev_s17" / "history.json", [])
    _write(tmp_path / "runs" / "cub_dev_s17" / "val_predictions_selected.npz", {})
    prereg = tmp_path / "prereg.json"
    assert freeze.main(["preregister", "--spec", str(spec), "--out", str(prereg)]) == 0
    record, digest = freeze.load_preregistration(prereg)
    assert record["schema"] == "ravd_single_preregistration_v1" and "test_checkpoints" not in record
    main = record["methods"]["main"]
    assert main["name"] == f"{_main_method(edge)}_x25" and main["edge_ranking"] is edge
    assert main["coefficients"]["coef_a"]["value"] == RATIOS["crop_replay"] * 0.25
    ranking = "edge_rank" if edge else "region_rank"
    assert main["coefficients"]["coef_b"]["calibration"] == {
        "path": f"scales/{ranking}.json", "sha256": _sha(tmp_path / "scales" / f"{ranking}.json"),
        "method": ranking, "ratio": RATIOS[ranking]}
    assert set(record["methods"]["comparator"]["coefficients"]) == {"coef_a"}
    roles = {"main", "comparator", "fixed_mismatch", "cross_image_donor"}
    assert set(record["methods"]) == roles | ({"direct_region_ranking", "same_strip_ranking"} if edge else set())
    assert len(record["secondary_family"]) == (4 if edge else 2)
    assert record["time_limit"] == {"epochs": 20} and record["seeds"] == SEEDS
    assert record["wall_clock"]["epochs"] == 200 and record["wall_clock"]["seeds"] == [101, 211, 307]
    assert all("wall_clock_limit_seconds" not in j["train_config"] for j in record["jobs"])
    script = _sha(code_root / "single_stats.py")
    assert record["statistics"]["script_sha256"] == script == record["code"]["files"]["single_stats.py"]
    assert record["audits"]["cstar"]["sha256"] == _sha(tmp_path / "audits" / "cstar_audit.json")
    assert freeze.verify_preregistration(prereg) == {"ok": True, "code_mismatch": [], "digest": digest,
                                                     "stats_match": True}
    assert freeze.main(["verify-preregistration", "--preregistration", str(prereg)]) == 0

    limit = _finish_main_run(tmp_path)
    frozen, unlock = tmp_path / "frozen_v3.json", tmp_path / "TEST_UNLOCK.sha256"
    unlock_spec = _unlock_spec(tmp_path, *job, limit=limit, primary_family=record["primary_family"])
    assert freeze.main(["build", "--spec", str(unlock_spec), "--out", str(frozen)]) == 0
    frozen_record, frozen_digest = freeze.load_frozen(frozen)
    assert frozen_record["schema"] == "ravd_single_frozen_config_v1" and frozen_record["label"] == "v3"
    assert frozen_record["preregistration"] == {"sha256": digest, "record": record}
    assert frozen_record["methods"] == record["methods"] and frozen_record["statistics"] == record["statistics"]
    wall = {j["train_config"]["run_name"]: j["train_config"] for j in frozen_record["jobs"]}["cub_g_wall_s101"]
    assert wall["wall_clock_limit_seconds"] == limit
    assert frozen_record["test_checkpoints"][0]["run_name"] == "synthetic_b_s101"
    assert freeze.verify_frozen(frozen) == {"ok": True, "code_mismatch": [], "stats_match": True}
    assert freeze.write_unlock(frozen, unlock) == frozen_digest
    assert unlock.read_text() == frozen_digest + "\n"


def test_v3_unlock_admits_test_evaluation(tmp_path, unlocked, job, prereg, monkeypatch):
    """Once the validation stop rule proceeds (tests/ravd/test_evaluate.py covers the rule itself), the
    unlock admits evaluation of the registered selected checkpoint."""
    config, checkpoint = job
    config = {**_read(tmp_path / "configs" / "synthetic_b_s101.json")}
    unlock = tmp_path / "TEST_UNLOCK.sha256"
    digest = freeze.write_unlock(unlocked, unlock)
    gate = []
    monkeypatch.setattr(evaluate, "_require_stop_rule_proceeds", lambda *args: gate.append(args))
    metrics = evaluate.evaluate_checkpoint(config, checkpoint, "test", unlocked, unlock, device="cpu",
                                           num_workers=0, student_factory=StubStudent, work=tmp_path,
                                           preregistration=prereg)
    assert gate == [(unlocked, unlock, tmp_path, prereg)]
    assert metrics["frozen_config_sha256"] == digest
    assert Path(config["output_dir"], config["run_name"], "test_metrics_selected.json").exists()
    unlock.write_text("0" * 64 + "\n")
    with pytest.raises(PermissionError, match="test unlock SHA256"):
        evaluate.evaluate_checkpoint(config, checkpoint, "test", unlocked, unlock, device="cpu",
                                     num_workers=0, student_factory=StubStudent)


def test_v3_test_evaluation_without_validation_results_is_refused(tmp_path, unlocked, job, prereg):
    """The confirmation matrix has no validation predictions, so the stop rule cannot clear the test."""
    _, checkpoint = job
    config = _read(tmp_path / "configs" / "synthetic_b_s101.json")
    unlock = tmp_path / "TEST_UNLOCK.sha256"
    freeze.write_unlock(unlocked, unlock)
    assert not list(tmp_path.rglob("val_predictions*"))
    for locations in ({}, {"work": tmp_path, "preregistration": prereg}):
        with pytest.raises(PermissionError, match="validation"):
            evaluate.evaluate_checkpoint(config, checkpoint, "test", unlocked, unlock, device="cpu", num_workers=0,
                                         student_factory=StubStudent, **locations)
    assert not list(tmp_path.rglob("test_*"))


def test_v3_unlock_accepts_only_selected_checkpoints(tmp_path, prereg, job):
    config, checkpoint = job
    _finish_main_run(tmp_path)
    last = tmp_path / "last.pt"
    last.write_bytes(checkpoint.read_bytes())
    frozen = tmp_path / "frozen_v3.json"
    with pytest.raises(ValueError, match=r"checkpoint_name must be 'selected.pt'"):
        freeze.build_frozen(_unlock_spec(tmp_path, config, last), frozen)
    assert not frozen.exists()


def test_v3_test_evaluation_refuses_a_recorded_last_checkpoint(tmp_path, prereg, job, monkeypatch):
    """A record naming last.pt (written by a build that admitted it) does not unlock evaluation."""
    config, checkpoint = job
    _finish_main_run(tmp_path)
    last = tmp_path / "last.pt"
    last.write_bytes(checkpoint.read_bytes())
    frozen, unlock = tmp_path / "frozen_v3.json", tmp_path / "TEST_UNLOCK.sha256"
    with monkeypatch.context() as patch:
        patch.setattr(freeze, "_V3_TEST_CHECKPOINT", "last.pt", raising=False)
        freeze.build_frozen(_unlock_spec(tmp_path, config, last), frozen)
        freeze.write_unlock(frozen, unlock)
    config = _read(tmp_path / "configs" / "synthetic_b_s101.json")
    with pytest.raises(PermissionError, match="selected.pt"):
        evaluate.evaluate_checkpoint(config, last, "test", frozen, unlock, device="cpu", num_workers=0,
                                     student_factory=StubStudent)
    assert not list(tmp_path.rglob("test_*"))


def test_v3_verify_detects_a_changed_statistics_script(prereg, unlocked, code_root):
    (code_root / "single_stats.py").write_text("# edited\n", encoding="utf-8")
    report = freeze.verify_preregistration(prereg)
    assert report["ok"] is False and report["code_mismatch"] == ["single_stats.py"] and not report["stats_match"]
    assert freeze.main(["verify-preregistration", "--preregistration", str(prereg)]) == 1
    assert freeze.verify_frozen(unlocked) == {"ok": False, "code_mismatch": ["single_stats.py"], "stats_match": False}
    assert freeze.main(["verify", "--frozen", str(unlocked)]) == 1


# Freeze-first refusals -----------------------------------------------------------------------------------


def _results(name, dataset, seed, files):
    def apply(root):
        directory = root / "runs" / "single_image_step3" / name
        _write(directory / "config.json", {"dataset": dataset, "seed": seed, "run_name": name})
        for file in files:
            _write(directory / file, [])
    return apply


def _loose(file):
    return lambda root: _write(root / "runs" / "elsewhere" / file, [])


_ALREADY_RUN = {
    "aircraft history": (_results("aircraft_dev_s17", "aircraft", 17, ["history.json"]), "Aircraft run"),
    "aircraft predictions": (_results("aircraft_dev_s29", "aircraft", 29, ["val_predictions_selected.npz"]),
                             "Aircraft run"),
    "confirmation seed history": (_results("cub_main_s307", "cub", 307, ["history.json"]), "confirmation seed 307"),
    "confirmation seed predictions": (_results("flowers_s101", "flowers", 101, ["val_predictions_selected.npz"]),
                                      "confirmation seed 101"),
    "test predictions": (_loose("test_predictions_selected.npz"), "test output"),
    "test metrics": (_loose("test_metrics_selected.json"), "test output"),
    "results without config": (_loose("history.json"), "no readable config.json"),
}


@pytest.mark.parametrize("case", list(_ALREADY_RUN))
def test_v3_preregistration_refuses_existing_results(tmp_path, code_root, job, case):
    spec = _prereg_spec(tmp_path, job[0])
    plant, reason = _ALREADY_RUN[case]
    plant(tmp_path)
    with pytest.raises(ValueError, match=reason):
        freeze.build_preregistration(spec, tmp_path / "prereg.json")
    assert not (tmp_path / "prereg.json").exists()


def test_v3_preregistration_requires_jobs_inside_run_roots(tmp_path, code_root, job):
    spec = _prereg_spec(tmp_path, job[0])
    _edit(tmp_path / "configs" / "cub_main_s101.json", lambda c: c.update(output_dir=str(tmp_path / "other")))
    with pytest.raises(ValueError, match="outside every run root"):
        freeze.build_preregistration(spec, tmp_path / "prereg.json")


def test_v3_preregistration_requires_existing_run_roots(tmp_path, code_root, job):
    spec = _prereg_spec(tmp_path, job[0])
    _edit(spec, lambda s: s["run_roots"].append("missing"))
    with pytest.raises(ValueError, match="is not a directory"):
        freeze.build_preregistration(spec, tmp_path / "prereg.json")


# Audit cross-checks ---------------------------------------------------------------------------------------


def _cstar(change):
    return lambda root: _edit(root / "audits" / "cstar_audit.json", change)


def _step2(change):
    return lambda root: _edit(root / "audits" / "step2_audit.json", change)


def _spec(change):
    return lambda root: _edit(root / "prereg_spec.json", change)


def _ratio(name, value):
    def apply(root):
        _edit(root / "scales" / f"{name}.json", lambda c: c.update(ratio=value))
        _refresh_audit_digests(root)
    return apply


def _both_multipliers(value):
    def change(obj, rows):
        for row in rows:
            row["method_params"]["rank_scale_multiplier"] = value
            row["coef_b"] = RATIOS["region_rank"] * value
    return lambda root: (_cstar(lambda c: change(c, c["groups"]["replay_region_rank_x25"]))(root),
                         _step2(lambda s: change(s, [s["methods"]["replay_region_rank"]]))(root))


_AUDIT_FAULTS = {
    "spec main differs": (_spec(lambda s: s["methods"]["main"].update(name="replay_edge_rank_x25")),
                          "differs from the audited selection"),
    "spec C* differs": (_spec(lambda s: s["methods"]["comparator"].update(name="region_uniform_x25")),
                        "differs from the audited selection"),
    "step2 selected another candidate": (_step2(lambda s: s["methods"]["replay_region_rank"].update(
        selected_candidate="replay_region_rank_x100")), "step2 audit selected"),
    "step2 selected another method": (_step2(lambda s: s.update(selected_method="replay_edge_rank")),
                                      "differs from step2 selected_method"),
    "step2 stopped": (_step2(lambda s: s.update(main_method="analysis_paper", selected_method=None)),
                      "selected no main method"),
    "C* is not the best baseline": (_cstar(lambda c: c["baselines"]["G"].update(mean_macro_recall=0.9)),
                                    "highest mean_macro_recall"),
    "C* candidate differs from step2": (_step2(lambda s: s["methods"]["crop_replay"].update(
        selected_candidate="crop_replay_x100")), "step2 audit selected"),
    "audited seeds disagree": (_cstar(lambda c: c["groups"]["replay_region_rank_x25"][1].update(coef_a=0.5)),
                               "records disagree"),
    "audited seed missing": (_cstar(lambda c: c["groups"]["crop_replay_x25"].pop()), "seeds differ"),
    "step2 coefficient differs": (_step2(lambda s: s["methods"]["replay_region_rank"].update(coef_b=0.31)),
                                  "coef_b differs between the step2 and cstar audits"),
    "coefficient is not ratio x 0.25": (_ratio("region_rank", 1.0), r"coef_b must equal the calibration ratio"),
    "C* coefficient is not ratio x 0.25": (_ratio("crop_replay", 0.4), r"coef_a must equal the calibration ratio"),
    "ranking multiplier 1": (_both_multipliers(1.0), "rank_scale_multiplier must be 0.25"),
    "calibration file differs from audit": (lambda root: _edit(root / "scales" / "region_rank.json",
                                                               lambda c: c.update(note="edited")),
                                            "differs from the audited rank_gradient_scale_path"),
    "calibration swapped": (_spec(lambda s: s["calibration"]["main"].update(coef_b="scales/crop_replay.json")),
                            "differs from the audited rank_gradient_scale_path"),
    "calibration missing": (_spec(lambda s: s["calibration"]["main"].pop("coef_b")), r"calibration.main: missing"),
}


@pytest.mark.parametrize("fault", list(_AUDIT_FAULTS))
def test_v3_preregistration_cross_checks_the_audits(tmp_path, code_root, job, fault):
    spec = _prereg_spec(tmp_path, job[0])
    mutate, reason = _AUDIT_FAULTS[fault]
    mutate(tmp_path)
    with pytest.raises(ValueError, match=reason):
        freeze.build_preregistration(spec, tmp_path / "prereg.json")


# Families, roles and jobs ---------------------------------------------------------------------------------


def _drop_family(name):
    return lambda s: s.update(secondary_family=[p for p in s["secondary_family"] if p["name"] != name])


_SPEC_FAULTS = {
    "secondary without donor": (False, _drop_family("H2-donor"), "secondary_family must contain exactly 2"),
    "donor role missing": (False, lambda s: s["methods"].pop("cross_image_donor"), r"methods: missing"),
    "edge without same-strip role": (True, lambda s: s["methods"].pop("same_strip_ranking"),
                                     r"methods: missing \['same_strip_ranking'\]"),
    "edge without direct-ranking role": (True, lambda s: s["methods"].pop("direct_region_ranking"),
                                         r"methods: missing \['direct_region_ranking'\]"),
    "edge without same-strip comparison": (True, _drop_family("H2-strip"), "secondary_family must contain exactly 4"),
    "edge without direct-ranking comparison": (True, _drop_family("H2-direct"),
                                               "secondary_family must contain exactly 4"),
    "edge roles without edge ranking": (False, lambda s: s["methods"].update(
        same_strip_ranking={"name": "control_strip_rank", "config": {"method": "control_strip_rank"}}),
        r"unexpected \['same_strip_ranking'\]"),
    "edge h2 confidence": (True, lambda s: s["statistics"]["h2"].update(confidence=0.975),
                           "h2.confidence must be 0.9875"),
    "epochs": (False, lambda s: s.update(time_limit={"epochs": 30}), "time_limit.epochs must be 20"),
    "seeds": (False, lambda s: s.update(seeds=[17, 29, 101, 211, 307]), "seeds must be"),
    "checkpoints in preregistration": (False, lambda s: s.update(test_checkpoints=[]),
                                       r"unexpected \['test_checkpoints'\]"),
    "statistics script missing": (False, lambda s: s["statistics"].update(script="missing_stats.py"),
                                  "not in the code snapshot"),
}


@pytest.mark.parametrize("fault", list(_SPEC_FAULTS))
def test_v3_preregistration_rejects_specs_that_depart_from_the_plan(tmp_path, code_root, job, fault):
    edge, change, reason = _SPEC_FAULTS[fault]
    spec = _prereg_spec(tmp_path, job[0], edge=edge)
    _edit(spec, change)
    with pytest.raises(ValueError, match=reason):
        freeze.build_preregistration(spec, tmp_path / "prereg.json")


def _role_method(role, method):
    def change(spec):
        spec["methods"][role]["config"]["method"] = method
    return change


@pytest.mark.parametrize("edge, role, method", [
    (False, "fixed_mismatch", "control_formal_confuser"),
    (False, "cross_image_donor", "control_rank_vfixed"),
    (True, "fixed_mismatch", "control_cross_image_donor"),
    (True, "direct_region_ranking", "replay_edge_rank"),
    (True, "same_strip_ranking", "control_rank_vfixed"),
])
def test_v3_preregistration_checks_the_h2_role_methods(tmp_path, code_root, job, edge, role, method):
    spec = _prereg_spec(tmp_path, job[0], edge=edge)
    _edit(spec, _role_method(role, method))
    expected = _control_job_methods(edge)[role]
    with pytest.raises(ValueError, match=rf"methods.{role}.config.method must be '{expected}'"):
        freeze.build_preregistration(spec, tmp_path / "prereg.json")
    assert not (tmp_path / "prereg.json").exists()


@pytest.mark.parametrize("edge", [False, True])
def test_v3_preregistration_requires_jobs_for_every_h2_role(tmp_path, code_root, job, edge):
    for role, method in _control_job_methods(edge).items():
        spec = _prereg_spec(tmp_path, job[0], edge=edge)
        _edit(spec, lambda s: s.update(job_configs=[p for p in s["job_configs"] if f"cub_{role}_s" not in p]))
        with pytest.raises(ValueError, match=rf"methods.{role}: no frozen job trains '{method}' on 'cub'"):
            freeze.build_preregistration(spec, tmp_path / "prereg.json")
        assert not (tmp_path / "prereg.json").exists()


def _job(name, change):
    return lambda root: _edit(root / "configs" / f"{name}.json", change)


_JOB_FAULTS = {
    "limit recorded": (_job("cub_g_wall_s101", lambda c: c.update(wall_clock_limit_seconds=10.0)), "rule only"),
    "development seed": (_job("cub_cstar_s101", lambda c: c.update(seed=17)), "confirmation seeds"),
    "wall-clock seed": (_job("cub_g_wall_s101", lambda c: c.update(seed=401)), "wall-clock seeds"),
    "wall-clock without main run": (_job("cub_g_wall_s101", lambda c: c.update(teacher_global_cache="/vit.npz")),
                                    "exactly one 'replay_region_rank' job"),
    "standard epochs": (_job("cub_cstar_s211", lambda c: c.update(epochs=30)), "epochs must be 20"),
    "invalid job": (_job("cub_cstar_s211", lambda c: c.update(coef_b=1.0)), "job config"),
}


@pytest.mark.parametrize("fault", list(_JOB_FAULTS))
def test_v3_preregistration_checks_jobs(tmp_path, code_root, job, fault):
    spec = _prereg_spec(tmp_path, job[0])
    mutate, reason = _JOB_FAULTS[fault]
    mutate(tmp_path)
    with pytest.raises(ValueError, match=reason):
        freeze.build_preregistration(spec, tmp_path / "prereg.json")


def _set(path, value):
    def apply(record):
        *parents, last = path
        target = record
        for key in parents:
            target = target[key]
        target[last] = value
    return apply


_RECORD_FAULTS = {
    "h1 one comparison": (lambda r: r["primary_family"].pop(), "primary_family must contain exactly 2"),
    "h1 same dataset twice": (_set(("primary_family", 1, "dataset"), "cub"), "primary_family must list"),
    "h1 wrong comparator": (_set(("primary_family", 0, "b"), "control_rank_vfixed"), "primary_family must list"),
    "h1 unknown dataset": (lambda r: r["datasets"].pop("aircraft"), "missing from datasets"),
    "h2 wrong control": (_set(("secondary_family", 0, "b"), "crop_replay_x25"), "secondary_family must list"),
    "h2 dataset": (_set(("secondary_family", 0, "dataset"), "aircraft"), "secondary_family must list"),
    "duplicate comparison name": (_set(("secondary_family", 0, "name"), "H1-cub"), "unique across both families"),
    "edge flag": (_set(("methods", "main", "edge_ranking"), True), "edge_ranking must be false"),
    "duplicate method name": (_set(("methods", "fixed_mismatch", "name"), "crop_replay_x25"), "duplicates"),
    "empty control config": (_set(("methods", "cross_image_donor", "config"), {}), "must not be empty"),
    "coefficient value": (_set(("methods", "main", "coefficients", "coef_a", "value"), 0.3), "calibration ratio"),
    "config coefficient": (_set(("methods", "main", "config", "coef_a"), 0.3), "calibration ratio"),
    "calibration method": (_set(("methods", "main", "coefficients", "coef_b", "calibration", "method"), "edge_rank"),
                           "calibration.method must be 'region_rank'"),
    "uncalibrated coefficient": (lambda r: r["methods"]["comparator"]["coefficients"].pop("coef_a"),
                                 r"comparator.coefficients: missing \['coef_a'\]"),
    "n_boot 10000": (_set(("statistics", "n_boot"), 10000), "n_boot must be 20000"),
    "rng_seed": (_set(("statistics", "rng_seed"), single_stats.RNG_SEED + 1), "statistics.rng_seed must be"),
    "holm": (_set(("statistics", "correction"), "holm"), "correction must be"),
    "h1 95%": (_set(("statistics", "h1", "confidence"), 0.95), "h1.confidence must be 0.975"),
    "h2 not gated": (_set(("statistics", "h2", "requires"), "none"), "h2.requires must be"),
    "script digest": (_set(("statistics", "script_sha256"), "0" * 64), "script_sha256 does not match"),
    "wall-clock rule": (_set(("wall_clock", "epochs"), 100), "wall_clock must be"),
    "time limit with a cap": (_set(("time_limit", "wall_clock_seconds"), 3600), r"time_limit: missing \[\]"),
    "no run roots": (_set(("run_roots",), []), "run_roots must not be empty"),
    "old schema": (_set(("schema",), "ravd_single_frozen_config_v1"), "schema must be ravd_single_preregistration_v1"),
}


@pytest.mark.parametrize("fault", list(_RECORD_FAULTS))
def test_v3_preregistration_record_rejects_departures(prereg, fault):
    mutate, reason = _RECORD_FAULTS[fault]
    record = copy.deepcopy(freeze.load_preregistration(prereg)[0])
    mutate(record)
    with pytest.raises(ValueError, match=reason):
        freeze.validate_preregistration(record)


@pytest.mark.parametrize("key", freeze._V3_STAT_FIELDS)
def test_v3_requires_every_statistics_field(prereg, key):
    record = copy.deepcopy(freeze.load_preregistration(prereg)[0])
    record["statistics"].pop(key)
    with pytest.raises(ValueError, match=f"statistics: missing \\['{key}'\\]"):
        freeze.validate_preregistration(record)


# Unlock consistency ---------------------------------------------------------------------------------------


def _unlock_job(name, change):
    def apply(root, job):
        path = root / "unlock_configs" / f"{name}.json"
        _write(path, {**_read(root / "configs" / f"{name}.json"), **change})
        _edit(root / "unlock_spec.json",
              lambda s: s.update(job_configs=[os.path.relpath(path, root) if p == f"configs/{name}.json" else p
                                              for p in s["job_configs"]]))
    return apply


_UNLOCK_FAULTS = {
    "job changed": (_unlock_job("cub_main_s211", {"lr_head": 0.01}), "'cub_main_s211' differs"),
    "job added": (lambda root, job: _edit(root / "unlock_spec.json", lambda s: s["job_configs"].append(
        os.path.relpath(_write(root / "unlock_configs" / "extra.json",
                               {**_read(root / "configs" / "cub_cstar_s101.json"), "run_name": "extra"}), root))),
                  r"unexpected \['extra'\]"),
    "job dropped": (lambda root, job: _edit(root / "unlock_spec.json", lambda s: s["job_configs"].remove(
        "configs/aircraft_cstar_s503.json")), r"missing \['aircraft_cstar_s503'\]"),
    "standard job with a limit": (_unlock_job("cub_cstar_s101", {"wall_clock_limit_seconds": 26.0}),
                                  "'cub_cstar_s101' differs"),
    "wall-clock limit missing": (lambda root, job: _unlock_spec(root, *job, limit=None),
                                 "must set wall_clock_limit_seconds"),
    "wall-clock limit wrong": (lambda root, job: _unlock_spec(root, *job, limit=30.0),
                               "to 26.0, the training wall seconds"),
    "reference run unfinished": (lambda root, job: (root / "runs" / "cub_main_s101" / "history.json").unlink(),
                                 "reference run"),
    "family differs": (lambda root, job: _edit(root / "unlock_spec.json", lambda s: s.update(
        primary_family=_families(False)[0][:1])), "spec primary_family differs"),
    "statistics differ": (lambda root, job: _edit(root / "unlock_spec.json", lambda s: s.update(
        statistics={**_statistics(0.975), "n_boot": 10000})), "spec statistics differs"),
    "time limit differs": (lambda root, job: _edit(root / "unlock_spec.json", lambda s: s.update(
        time_limit={"epochs": 20, "wall_clock_seconds": None})), "spec time_limit differs"),
    "methods differ": (lambda root, job: _edit(root / "unlock_spec.json", lambda s: s.update(
        methods=_control_methods(False))), "spec methods differs"),
    "manifest changed": (lambda root, job: _edit(Path(job[0]["manifest_path"]),
                                            lambda m: m.update(note="edited")), "datasets differ"),
    "statistics script changed": (lambda root, job: (root / "code" / "single_stats.py").write_text("# edited\n"),
                                  r"code differs from the preregistration: \['single_stats.py'\]"),
    "training code changed": (lambda root, job: (root / "code" / "stats.py").write_text("# edited\n"),
                              r"code differs from the preregistration: \['stats.py'\]"),
    "training code added": (lambda root, job: (root / "code" / "losses.py").write_text("# new\n"),
                            r"code differs from the preregistration: \['losses.py'\]"),
    "preregistration edited": (lambda root, job: (root / "prereg.json").write_bytes(
        (root / "prereg.json").read_bytes() + b"\n"), "canonical"),
    "unknown spec field": (lambda root, job: _edit(root / "unlock_spec.json", lambda s: s.update(wall_clock={})),
                           r"unexpected \['wall_clock'\]"),
    "no checkpoints": (lambda root, job: _edit(root / "unlock_spec.json", lambda s: s.update(test_checkpoints=[])),
                       "test_checkpoints must be nonempty for v3"),
}


@pytest.mark.parametrize("fault", list(_UNLOCK_FAULTS))
def test_v3_unlock_must_match_the_preregistration(tmp_path, prereg, job, fault):
    _finish_main_run(tmp_path)
    _unlock_spec(tmp_path, *job)
    _UNLOCK_FAULTS[fault][0](tmp_path, job)
    with pytest.raises(ValueError, match=_UNLOCK_FAULTS[fault][1]):
        freeze.build_frozen(tmp_path / "unlock_spec.json", tmp_path / "frozen_v3.json")
    assert not (tmp_path / "frozen_v3.json").exists()


def _tamper_prereg(record):
    record["preregistration"]["record"]["statistics"]["n_boot"] = 10000


def _tamper_code(record):
    files = {**record["code"]["files"], "stats.py": "1" * 64}
    record["code"] = {"files": files, "sha256": train._json_sha256(files)}


def _consistent(change):
    """Apply a change to the record and its embedded preregistration, keeping the digest valid."""
    def apply(record):
        for target in (record, record["preregistration"]["record"]):
            change(target)
        record["preregistration"]["sha256"] = hashlib.sha256(
            freeze.canonical_bytes(record["preregistration"]["record"])).hexdigest()
    return apply


def _tamper_both(record):
    for target in (record, record["preregistration"]["record"]):
        target["methods"]["fixed_mismatch"]["name"] = "other_control"
        target["secondary_family"][0]["b"] = "other_control"


def _change_job(record):
    entry = record["jobs"][1]
    entry["train_config"]["lr_head"] = 0.01
    entry["config_sha256"] = train.config_sha256(entry["train_config"])


_FROZEN_FAULTS = {
    "methods differ": (_set(("methods", "fixed_mismatch", "config"), {"method": "other"}), "methods differs"),
    "family differs": (_set(("secondary_family", 0, "name"), "H2-other"), "secondary_family differs"),
    "seeds differ": (_set(("seeds",), [101, 211, 307, 401, 509]), "seeds differs"),
    "wall clock differs": (_set(("wall_clock", "seeds"), [101]), "wall_clock differs"),
    "statistics differ": (_set(("statistics", "n_boot"), 10000), "statistics differs"),
    "rng_seed differs from single_stats": (_consistent(_set(("statistics", "rng_seed"), single_stats.RNG_SEED + 1)),
                                           "statistics.rng_seed must be"),
    "code differs": (_tamper_code, r"code differs from the preregistration: \['stats.py'\]"),
    "job differs": (_change_job, "differs from the preregistered"),
    "datasets differ": (lambda r: r["datasets"].pop("synthetic"), "datasets differ"),
    "embedded preregistration edited": (_tamper_prereg, "n_boot must be 20000"),
    "preregistration digest": (_tamper_both, "preregistration.sha256 does not match"),
    "missing preregistration": (lambda r: r.pop("preregistration"), r"frozen config: missing \['preregistration'\]"),
    "empty test_checkpoints": (_set(("test_checkpoints",), []), "test_checkpoints must be nonempty for v3"),
}


@pytest.mark.parametrize("fault", list(_FROZEN_FAULTS))
def test_v3_unlock_record_rejects_departures_from_the_preregistration(unlocked, fault):
    mutate, reason = _FROZEN_FAULTS[fault]
    record = copy.deepcopy(freeze.load_frozen(unlocked)[0])
    mutate(record)
    with pytest.raises(ValueError, match=reason):
        freeze.validate_frozen(record)


def test_v3_rng_seed_must_be_the_single_stats_seed(tmp_path, code_root, job, monkeypatch):
    spec = _prereg_spec(tmp_path, job[0])
    _edit(spec, lambda s: s["statistics"].update(rng_seed=single_stats.RNG_SEED + 1))
    with pytest.raises(ValueError, match=f"statistics.rng_seed must be {single_stats.RNG_SEED}"):
        freeze.build_preregistration(spec, tmp_path / "prereg.json")
    assert not (tmp_path / "prereg.json").exists()
    _edit(spec, lambda s: s["statistics"].update(rng_seed=single_stats.RNG_SEED))
    freeze.build_preregistration(spec, tmp_path / "prereg.json")
    _finish_main_run(tmp_path)
    unlock_spec = _unlock_spec(tmp_path, *job)
    monkeypatch.setattr(single_stats, "RNG_SEED", single_stats.RNG_SEED + 1)
    with pytest.raises(ValueError, match="statistics.rng_seed must be"):
        freeze.build_frozen(unlock_spec, tmp_path / "frozen_v3.json")
    assert not (tmp_path / "frozen_v3.json").exists()


def test_v3_unlock_without_a_preregistration_is_refused(tmp_path, code_root, job):
    spec = _write(tmp_path / "spec.json", {"label": "v3", "manifests": {}, "job_configs": [], "test_checkpoints": []})
    with pytest.raises(ValueError, match=r"spec: missing \['preregistration'\]"):
        freeze.build_frozen(spec, tmp_path / "frozen_v3.json")


# Earlier labels -------------------------------------------------------------------------------------------


@pytest.mark.parametrize("label", ["v0", "v1", "v2"])
def test_earlier_labels_keep_their_schema(tmp_path, job, label):
    frozen = tmp_path / f"frozen_{label}.json"
    freeze.build_frozen(write_spec(tmp_path, *job, label=label), frozen)
    record, _ = freeze.load_frozen(frozen)
    assert record["schema"] == "ravd_frozen_config_v1"
    assert set(record) == {"schema", "label", "datasets", "code", "jobs", "selection_rules", "primary_family",
                           "statistics", "test_checkpoints"}
    assert record["statistics"]["stats_sha256"] == record["code"]["files"]["stats.py"]
    assert freeze.verify_frozen(frozen)["ok"]
    as_v3 = {**record, "schema": "ravd_single_frozen_config_v1"}
    with pytest.raises(ValueError, match="schema must be ravd_frozen_config_v1"):
        freeze.validate_frozen(as_v3)
