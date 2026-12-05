from __future__ import annotations

import copy
from fractions import Fraction
import json
import os
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from experiments.ravd import single_step3_jobs as jobs3, single_training, train
from experiments.ravd.data.dataset import file_sha256
from experiments.ravd.evaluate import write_json
from tests.ravd._support import make_job


BACKBONES = {"mnv3l": ("mobilenet_v3_large", 12), "effb0": ("efficientnet_b0", 6)}
SELECTED = {"strong_augmentation": "mixup", "G": "G_025", "whole_ensemble": "whole_ensemble_x25",
            "crop_replay": "crop_replay_x25", "ferkd_replay": "ferkd_replay_max_x25",
            "region_uniform": "region_uniform_x25", "region_sdd": "region_sdd_x100", "region_ckd": "region_ckd_x25",
            "roi_align": "roi_align_x25", "region_dkd": "region_dkd_x25", "explain_kd": "explain_kd_x100"}
MAIN = "replay_region_rank_x25"


def _rel(path, root):
    return os.path.relpath(path, root)


def _settings(root):
    (root / "shared").mkdir()
    base = make_job(root / "shared", n_train=4, n_val=3, n_test=0)
    entries, ratios = [], {}
    for index, key in enumerate(jobs3.SETTINGS):
        dataset, teacher, student = key
        folder = root / "_".join(key)
        (folder / "targets").mkdir(parents=True)
        (folder / "scales").mkdir()
        backbone, stages = BACKBONES[student]
        g = {**base, "dataset": dataset, "student_backbone": backbone, "trainable_stages": stages,
             "input_resolution": 8, "method": "A", "method_params": {}, "coef_a": 0, "coef_b": 0, "epochs": 20,
             "seed": 17, "run_name": f"{dataset}_{teacher}_{student}_g_s17", "output_dir": str(root / "dev")}
        write_json(folder / "g.json", g)
        for kind, name in jobs3.TARGET_FILES.items():
            if kind == "gate":
                weights = np.full((4, 9), 0.25 + 0.05 * index, dtype="f4")
                np.savez(folder / "targets" / name, gate_weights=weights,
                         metadata=json.dumps({"kind": "gate", "lambda_mean": float(weights.astype(np.float64).mean())}))
            else:
                np.savez(folder / "targets" / name, kind=kind, setting=index)
        inputs = single_training._scale_inputs(g)
        for n, scale in enumerate(jobs3.SCALE_TARGET):
            ratio = 1 + n / 7 + index / 3
            ratios[(key, scale)] = ratio
            target = Path(g["teacher_view_cache"]) if scale == "roi_align" else (
                folder / "targets" / jobs3.TARGET_FILES[jobs3.SCALE_TARGET[scale]])
            report = {"method": "ferkd_replay" if scale in jobs3.FERKD_RULES else scale, "kd_weight": 0.25,
                      "seed": 17, "initial_state_sha256": "a" * 64, "image_ids": [["train-00", "train-01"]] * 8,
                      "global_norms": [1.0] * 8, "auxiliary_norms": [1.0] * 8, "ratio": ratio,
                      "scale_inputs": inputs, "target_sha256": file_sha256(target)}
            if scale in jobs3.FERKD_RULES:
                report["score_type"] = jobs3.FERKD_RULES[scale]
            write_json(folder / "scales" / f"{scale}.json", report)
        entries.append({"dataset": dataset, "teacher": teacher, "student": student,
                        "g_config": _rel(folder / "g.json", root), "targets": _rel(folder / "targets", root),
                        "scales": _rel(folder / "scales", root)})
    return entries, ratios


def _dev_coefficients(ratios, candidate):
    key, x = jobs3.parse_candidate(candidate)
    dev = jobs3.DEV_SETTING
    if x is None:
        return 0, 0, {}
    if key == "replay_region_rank":
        return (ratios[(dev, "crop_replay")] * 0.25, ratios[(dev, "region_rank")] * x,
                {"kd_weight": 0.25, "scale_multiplier": 0.25, "rank_scale_multiplier": x})
    params = {"kd_weight": 0.25, "scale_multiplier": x}
    if key in jobs3.FERKD_RULES:
        params["score_type"] = jobs3.FERKD_RULES[key]
    return ratios[(dev, key)] * x, 0, params


def _audits(root, ratios):
    groups = {}
    for candidate in (*SELECTED.values(), MAIN):
        coef_a, coef_b, params = _dev_coefficients(ratios, candidate)
        groups[candidate] = [{"seed": s, "directory": f"runs/{candidate}_s{s}", "coef_a": coef_a,
                              "method_params": params, **({"coef_b": coef_b} if coef_b else {})} for s in (17, 29)]
    cstar = {"seeds": [17, 29], "valid_runs": 2 * len(groups), "groups": groups, "main_candidate": MAIN,
             "baselines": {m: {"selected_candidate": c, "macro_recall_by_seed": [0.7, 0.7], "mean_macro_recall": 0.7}
                           for m, c in SELECTED.items()}, "cstar": "crop_replay"}
    coef_a, coef_b, params = _dev_coefficients(ratios, MAIN)
    step2 = {"methods": {"replay_region_rank": {"selected_candidate": MAIN, "coef_a": coef_a, "coef_b": coef_b,
                                                "method_params": params}},
             "main_method": "replay_combo", "selected_method": "replay_region_rank"}
    write_json(root / "cstar_audit.json", cstar)
    write_json(root / "step2_audit.json", step2)


def _weak_audit(root, rld="region_rld_x100", gate="region_entropy_gate_x25"):
    x = jobs3.parse_candidate(gate)[1]
    methods = {"region_rld": {"selected_candidate": rld, "multiplier": jobs3.parse_candidate(rld)[1]},
               "region_entropy_gate": {"selected_candidate": gate, "multiplier": x},
               "region_budget_uniform": {"selected_candidate": jobs3.tag("region_budget_uniform", x), "multiplier": x}}
    write_json(root / "weak_dev_audit.json", {"methods": methods})


@pytest.fixture
def matrix(tmp_path):
    entries, ratios = _settings(tmp_path)
    _audits(tmp_path, ratios)
    spec = {"settings": entries, "cstar_audit": "cstar_audit.json", "step2_audit": "step2_audit.json",
            "weak_dev_audit": "weak_dev_audit.json", "preregistration": "preregistration.json",
            "work": "work", "runs": "runs"}
    path = tmp_path / "step3_spec.json"
    write_json(path, spec)
    return SimpleNamespace(root=tmp_path, path=path, ratios=ratios)


def _ratio(m, key, scale):
    return m.ratios[(key, scale)]


def test_matrix_counts_rows_names_and_coefficients(matrix):
    _weak_audit(matrix.root)
    spec = jobs3.Spec(matrix.path)
    plan = spec.plan()
    configs = jobs3.build_matrix(spec, plan)
    assert {g: len(c) for g, c in configs.items()} == {
        "main": 240, "mechanism": 80, "strong": 30, "weak_teacher": 70, "ceiling": 9, "wall_clock": 12}
    names = [c["run_name"] for members in configs.values() for c in members]
    assert len(set(names)) == len(names) == 441
    assert plan.rows_of("main") == [*SELECTED.values(), MAIN]
    assert plan.rows_of("strong") == ["G_025", "crop_replay_x25", MAIN]
    note = plan.strong_note()
    assert "crop_replay = crop_replay_x25" in note["reason"] and "C* = crop_replay_x25" in note["reason"]
    assert plan.rows_of("mechanism") == [
        "control_rank_vfixed_x25", "control_cross_image_donor_x25", "control_formal_confuser_x25",
        "control_sampled_confuser_x25", "replay_edge_rank_x25", "control_strip_rank_x25",
        "control_region_ret_x25", "control_deletion_ce_x25"]
    assert plan.rows_of("weak_teacher") == ["G_025", "region_uniform_x25", "ferkd_replay_max_x25",
                                            "region_rld_x100", "region_entropy_gate_x25",
                                            "region_budget_uniform_x25", MAIN]
    by_name = {c["run_name"]: c for members in configs.values() for c in members}
    for members in configs.values():
        for cfg in members:
            dataset, teacher, student = cfg["run_name"].split("_")[:3]
            assert cfg["dataset"] == dataset and cfg["student_backbone"] == BACKBONES[student][0]
            assert f"_s{cfg['seed']}" == cfg["run_name"][-len(f"_s{cfg['seed']}"):]
    main = by_name["aircraft_vitb16_mnv3l_replay_region_rank_x25_s401"]
    key = ("aircraft", "vitb16", "mnv3l")
    assert main["coef_a"] == _ratio(matrix, key, "crop_replay") * 0.25
    assert main["coef_b"] == _ratio(matrix, key, "region_rank") * 0.25
    sdd = by_name["cub_dinov2_effb0_region_sdd_x100_s211"]
    assert sdd["coef_a"] == _ratio(matrix, ("cub", "dinov2", "effb0"), "region_sdd") * 1.0
    ferkd = by_name["aircraft_dinov2_mnv3l_ferkd_replay_max_x25_s503"]
    assert ferkd["method_params"]["score_type"] == "max" and ferkd["gradient_scale_path"].endswith("ferkd_replay_max.json")
    budget = by_name["cub_vitb16_mnv3l_region_budget_uniform_x25_s101"]
    gate_mean = single_training.gate_mean(budget["gate_targets_path"])
    assert budget["coef_a"] == _ratio(matrix, ("cub", "vitb16", "mnv3l"), "region_uniform") * 0.25 * gate_mean
    rld = by_name["cub_vitb16_mnv3l_region_rld_x100_s101"]
    assert rld["coef_a"] == _ratio(matrix, ("cub", "vitb16", "mnv3l"), "region_rld")
    swap = by_name["cub_dinov2_mnv3l_replay_edge_rank_x25_s101"]
    single_training.check_calibrations(train.validate_config(swap))
    assert swap["coef_b"] == _ratio(matrix, jobs3.DEV_SETTING, "edge_rank") * 0.25
    assert swap["coef_a"] == _ratio(matrix, jobs3.DEV_SETTING, "crop_replay") * 0.25
    dev_main = by_name["cub_dinov2_mnv3l_replay_region_rank_x25_s101"]
    for control in ("control_rank_vfixed", "control_cross_image_donor", "control_formal_confuser",
                    "control_region_ret", "control_strip_rank"):
        cfg = by_name[f"cub_dinov2_mnv3l_{control}_x25_s101"]
        assert cfg["method"] == control and cfg["method_params"] == {"main": "replay_region_rank",
                                                                     **dev_main["method_params"]}
        assert cfg["coef_a"] == dev_main["coef_a"] and cfg["gradient_scale_path"] == dev_main["gradient_scale_path"]
        if control != "control_strip_rank":
            assert cfg["coef_b"] == dev_main["coef_b"]
    strip = by_name["cub_dinov2_mnv3l_control_strip_rank_x25_s101"]
    assert strip["coef_b"] == _ratio(matrix, jobs3.DEV_SETTING, "strip_rank") * 0.25
    assert strip["rank_gradient_scale_path"].endswith("strip_rank.json")
    assert by_name["cub_dinov2_mnv3l_control_cross_image_donor_x25_s101"]["control_targets_path"].endswith(
        "edges_donor.npz")
    assert "control_targets_path" not in by_name["cub_dinov2_mnv3l_control_rank_vfixed_x25_s101"]
    for cfg in configs["strong"]:
        assert cfg["recipe"] == "strong" and cfg["epochs"] == 60 and cfg["method"] in ("A", "crop_replay",
                                                                                       "replay_region_rank")
        assert "_strong_" in cfg["run_name"]
    for cfg in configs["wall_clock"]:
        assert cfg["epochs"] == 200 and train.WALL_CLOCK_LIMIT not in cfg and cfg["seed"] in (101, 211, 307)
    assert {c["seed"] for c in configs["ceiling"]} == {101, 211, 307}
    assert {c["dataset"] for c in configs["ceiling"]} == {"flowers"}
    assert len({c["output_dir"] for c in configs["main"]}) == 1


def test_every_configuration_passes_validation_and_calibration_checks(matrix, monkeypatch):
    _weak_audit(matrix.root)
    spec = jobs3.Spec(matrix.path)
    checked = []
    real = single_training.check_calibrations
    monkeypatch.setattr(single_training, "check_calibrations", lambda cfg: checked.append(cfg["run_name"]) or real(cfg))
    configs = jobs3.build_matrix(spec, spec.plan())
    calibrated = [c["run_name"] for members in configs.values() for c in members
                  if c["method"] not in ("A", "mixup", "cutmix")]
    # G and strong augmentation have no calibrated coefficient: 40 + 10 + 10 + 3 + 6 fits.
    assert checked == calibrated and len(checked) == 441 - 69
    strip = next(c for c in configs["mechanism"] if c["method"] == "control_strip_rank")
    with pytest.raises(ValueError, match="calibration"):
        real({**strip, "coef_b": strip["coef_b"] * (1 + 1e-12)})


def test_strong_recipe_admits_only_three_methods(matrix):
    _weak_audit(matrix.root)
    spec = jobs3.Spec(matrix.path)
    setting = spec.settings[jobs3.DEV_SETTING]
    with pytest.raises(ValueError, match="strong recipe admits only"):
        jobs3.candidate_config(setting, spec.plan(), "region_uniform_x25", 101, "strong", spec.out("strong"))


def test_missing_calibrations_are_listed_with_commands_and_block_configs(matrix):
    _weak_audit(matrix.root)
    folder = matrix.root / "cub_dinov2_mnv3l"
    for path in (folder / "scales/strip_rank.json", folder / "targets/edges_donor.npz",
                 matrix.root / "flowers_dinov2_effb0/scales/region_uniform.json"):
        path.unlink()
    spec = jobs3.Spec(matrix.path)
    report = jobs3.missing(spec, spec.plan(), (*jobs3.MATRIX_GROUPS, jobs3.WALL))
    assert set(report) == {"cub_dinov2_mnv3l", "flowers_dinov2_effb0"}
    commands = {item["file"]: item["command"] for items in report.values() for item in items}
    donor = commands[str(folder / "targets/edges_donor.npz")]
    assert "experiments.ravd.single_targets donor" in donor and "--teacher-dir" in donor
    assert "--method strip_rank" in commands[str(folder / "scales/strip_rank.json")]
    assert jobs3.main(["prepare", str(matrix.path)]) == 1
    with pytest.raises(ValueError, match="missing targets or calibrations"):
        jobs3.write_configs(spec)
    assert not (matrix.root / "work").exists()


def test_prepare_lists_commands_for_an_empty_setting(matrix, capsys):
    folder = matrix.root / "aircraft_vitb16_mnv3l"
    for path in [*(folder / "targets").iterdir(), *(folder / "scales").iterdir()]:
        path.unlink()
    assert jobs3.main(["prepare", str(matrix.path)]) == 1
    report = json.loads(capsys.readouterr().out)
    files = {Path(item["file"]).name for item in report["missing"]["aircraft_vitb16_mnv3l"]}
    assert {"crop.npz", "edges.npz", "gate.npz", "region_rld.json", "ferkd_replay_max.json",
            "crop_replay.json", "region_rank.json", "region_uniform.json"} == files
    gradcam = matrix.root / "cub_dinov2_effb0/targets/gradcam.npz"
    gradcam.unlink()
    capsys.readouterr()
    jobs3.main(["prepare", str(matrix.path)])
    command = [i["command"] for i in json.loads(capsys.readouterr().out)["missing"]["cub_dinov2_effb0"]
               if i["file"] == str(gradcam)][0]
    assert "gradcam" in command and "--hub-dir $HUB_DIR" in command and "--weights $TEACHER_WEIGHTS" in command


def test_audit_mismatches_are_rejected(matrix):
    _weak_audit(matrix.root)
    cstar = json.loads((matrix.root / "cstar_audit.json").read_bytes())
    changed = copy.deepcopy(cstar)
    changed["groups"]["region_dkd_x25"][0]["coef_a"] *= 1 + 1e-12
    write_json(matrix.root / "cstar_audit.json", changed)
    spec = jobs3.Spec(matrix.path)
    with pytest.raises(ValueError, match="region_dkd_x25 .* C\\* audit"):
        jobs3.build_matrix(spec, spec.plan(), ("main",))
    changed = copy.deepcopy(cstar)
    changed["main_candidate"] = "replay_region_rank_x100"
    write_json(matrix.root / "cstar_audit.json", changed)
    with pytest.raises(ValueError, match="different main candidates"):
        spec.plan()
    write_json(matrix.root / "cstar_audit.json", cstar)
    step2 = json.loads((matrix.root / "step2_audit.json").read_bytes())
    step2["methods"]["replay_region_rank"]["coef_b"] *= 2
    write_json(matrix.root / "step2_audit.json", step2)
    with pytest.raises(ValueError, match="step-2 audit"):
        jobs3.build_matrix(spec, spec.plan(), ("main",))
    _weak_audit(matrix.root, gate="region_entropy_gate_x100")
    weak = json.loads((matrix.root / "weak_dev_audit.json").read_bytes())
    weak["methods"]["region_budget_uniform"] = {"selected_candidate": "region_budget_uniform_x25", "multiplier": 0.25}
    write_json(matrix.root / "weak_dev_audit.json", weak)
    with pytest.raises(ValueError, match="entropy gate multiplier"):
        spec.plan()


def test_written_configs_are_never_rewritten(matrix):
    _weak_audit(matrix.root)
    spec = jobs3.Spec(matrix.path)
    assert jobs3.main(["configs", str(matrix.path)]) == 0
    listed = json.loads((matrix.root / "work/step3_job_configs.json").read_bytes())
    assert len(listed) == 441 and sum("wall_templates" in p for p in listed) == 12
    summary = json.loads((matrix.root / "work/step3_matrix.json").read_bytes())
    assert summary["groups"]["strong"]["fits"] == 30 and "trained once" in summary["strong_rows"]["reason"]
    stamps = {p: os.stat(p).st_mtime_ns for p in listed}
    jobs3.write_configs(spec)
    assert stamps == {p: os.stat(p).st_mtime_ns for p in listed}
    path = Path(listed[0])
    edited = {**json.loads(path.read_bytes()), "lr_head": 0.5}
    path.write_text(json.dumps(edited, indent=2) + "\n")
    with pytest.raises(ValueError, match="differs from existing file"):
        jobs3.write_configs(spec)
    assert not (matrix.root / "work/configs/step3_main_replay.queue.json").exists()


WALL_RULE = {"epochs": 200, "seeds": [101, 211, 307], "limit": "train.training_wall_seconds",
             "reference": {"role": "main", "match": ["dataset", "student_backbone", "seed", "teacher_global_cache"],
                           "epochs": "time_limit.epochs"}}


def _preregistration(root, configs, monkeypatch, *, ok=True, drop=None, wall=WALL_RULE):
    """A preregistration record freezing the given jobs; verify_preregistration reports ``ok``."""
    from experiments.ravd import freeze
    jobs = []
    for cfg in configs:
        frozen = {k: v for k, v in cfg.items() if k not in ("output_dir", train.WALL_CLOCK_LIMIT)}
        if frozen["run_name"] != drop:
            jobs.append({"train_config": frozen, "config_sha256": train.config_sha256(frozen)})
    write_json(root / "preregistration.json", {
        "schema": "ravd_single_preregistration_v1", "jobs": jobs, "wall_clock": wall,
        "methods": {"main": {"name": MAIN}, "comparator": {"name": "crop_replay_x25"}}})
    report = {"ok": ok, "code_mismatch": [] if ok else ["single_step3_jobs.py"], "digest": "0" * 64,
              "stats_match": True}
    monkeypatch.setattr(freeze, "verify_preregistration", lambda path: report)


def test_matrix_requires_a_verified_preregistration_of_the_same_jobs(matrix, monkeypatch):
    _weak_audit(matrix.root)
    spec = jobs3.Spec(matrix.path)
    configs = jobs3.build_matrix(spec, spec.plan())
    flat = [c for members in configs.values() for c in members]
    with pytest.raises(ValueError, match="no valid preregistration"):
        jobs3.write_matrix(spec)
    (matrix.root / "preregistration.json").write_text("{}\n")
    with pytest.raises(ValueError, match="no valid preregistration"):
        jobs3.write_matrix(spec)
    with pytest.raises(SystemExit, match="1"):
        jobs3.main(["matrix", str(matrix.path)])
    _preregistration(matrix.root, flat, monkeypatch, ok=False)
    with pytest.raises(ValueError, match="does not verify"):
        jobs3.write_matrix(spec)
    _preregistration(matrix.root, flat, monkeypatch, drop=flat[5]["run_name"])
    with pytest.raises(ValueError, match="differ from the generated matrix"):
        jobs3.write_matrix(spec)
    _preregistration(matrix.root, [{**flat[0], "lr_head": 1.0}, *flat[1:]], monkeypatch)
    with pytest.raises(ValueError, match="differ from the generated matrix"):
        jobs3.write_matrix(spec)
    assert not (matrix.root / "work").exists()
    _preregistration(matrix.root, flat, monkeypatch)
    assert jobs3.main(["matrix", str(matrix.path)]) == 0
    folder = matrix.root / "work/configs"
    queues = {p.name: json.loads(p.read_bytes()) for p in folder.glob("*.queue.json")}
    # Every mechanism control keeps the replay term of the main method.
    assert set(queues) == {f"step3_{g}_{k}.queue.json" for g in jobs3.MATRIX_GROUPS for k in ("replay", "single")
                           if (g, k) != ("mechanism", "single")}
    assert sum(len(q["jobs"]) for q in queues.values()) == 429
    for name, queue in queues.items():
        assert queue["per_gpu"] == (2 if name.endswith("_replay.queue.json") else 3)
        dirs = {json.loads((folder / job["config"]).read_bytes())["output_dir"] for job in queue["jobs"]}
        assert len(dirs) == 1
    assert not list(folder.glob("*_wall_*.json"))
    stamps = {p: p.stat().st_mtime_ns for p in folder.iterdir() if p.is_file()}
    assert jobs3.main(["matrix", str(matrix.path)]) == 0
    assert stamps == {p: p.stat().st_mtime_ns for p in folder.iterdir() if p.is_file()}


def _finish(cfg, seconds):
    directory = Path(cfg["output_dir"]) / cfg["run_name"]
    directory.mkdir(parents=True)
    write_json(directory / "run_record.json", {"status": "completed", "config_sha256": train.config_sha256(cfg)})
    write_json(directory / "history.json", [{"epoch": e, "train_seconds": seconds, "val_seconds": 1.5}
                                            for e in range(1, 21)])


def test_wallclock_limits_come_from_the_finished_main_runs(matrix, monkeypatch):
    _weak_audit(matrix.root)
    spec = jobs3.Spec(matrix.path)
    plan = spec.plan()
    configs = jobs3.build_matrix(spec, plan)
    flat = [c for m in configs.values() for c in m]
    _preregistration(matrix.root, flat, monkeypatch, wall={**WALL_RULE, "epochs": 100})
    with pytest.raises(ValueError, match="wall-clock rule"):
        jobs3.write_wall_clock(spec)
    _preregistration(matrix.root, flat, monkeypatch)
    with pytest.raises(ValueError, match="has not finished"):
        jobs3.write_wall_clock(spec)
    mains = [c for c in configs["main"] if c["run_name"].split("_")[2] == "mnv3l"
             and c["run_name"].endswith(f"{MAIN}_s{c['seed']}") and c["seed"] in jobs3.SHORT_SEEDS]
    assert len(mains) == 6
    for i, cfg in enumerate(mains):
        _finish(cfg, 10.0 + i)
    assert jobs3.main(["wallclock", str(matrix.path)]) == 0
    for cfg in mains:
        directory = Path(cfg["output_dir"]) / cfg["run_name"]
        expected = train.training_wall_seconds(json.loads((directory / "run_record.json").read_bytes()),
                                               json.loads((directory / "history.json").read_bytes()))
        prefix = "_".join(cfg["run_name"].split("_")[:3])
        for row in ("G_025", "region_uniform_x25"):
            written = json.loads((spec.configs / f"{prefix}_wall_{row}_s{cfg['seed']}.json").read_bytes())
            assert written[train.WALL_CLOCK_LIMIT] == expected and written["epochs"] == 200
            assert written["seed"] == cfg["seed"] and written["teacher_global_cache"] == cfg["teacher_global_cache"]
    queue = json.loads((spec.configs / "step3_wall_clock_single.queue.json").read_bytes())
    assert len(queue["jobs"]) == 12 and queue["per_gpu"] == 3
    record = Path(mains[0]["output_dir"]) / mains[0]["run_name"] / "run_record.json"
    write_json(record, {"status": "completed", "config_sha256": "0" * 64})
    for path in spec.configs.glob("*_wall_*"):
        path.unlink()
    with pytest.raises(ValueError, match="different configuration"):
        jobs3.write_wall_clock(spec)
    from experiments.ravd import freeze
    monkeypatch.setattr(freeze, "verify_preregistration", lambda path: {"ok": False, "code_mismatch": ["train.py"]})
    with pytest.raises(ValueError, match="does not verify"):
        jobs3.write_wall_clock(spec)


def _fake_run(cfg, hits_by_epoch, n_val=6):
    directory = Path(cfg["output_dir"]) / cfg["run_name"]
    directory.mkdir(parents=True)
    write_json(directory / "config.json", cfg)
    labels = np.arange(n_val) % 3
    scores = [Fraction(int(h), 1) for h in hits_by_epoch]
    best = max(range(len(scores)), key=lambda i: scores[i])
    hits = hits_by_epoch[best]
    pred = labels.copy()
    pred[hits:] = (pred[hits:] + 1) % 3
    probs = np.eye(3, dtype=np.float32)[pred] * 0.8 + 0.2 / 3
    np.savez(directory / "val_predictions_selected.npz", image_ids=[f"val-{i}" for i in range(n_val)],
             labels=labels, fused_probs=probs)
    correct = pred == labels
    macro = float(sum(Fraction(int(correct[labels == c].sum()), int((labels == c).sum())) for c in range(3)) / 3)
    history = []
    for e, h in enumerate(hits_by_epoch, 1):
        value = macro if e == best + 1 else macro - 0.1 * (h != hits) - 0.01
        history.append({"epoch": e, "order_sha256": str(e), "val_metrics": {"macro_recall": value}})
    write_json(directory / "history.json", history)
    write_json(directory / "run_record.json", {"status": "completed", "selected_epoch": best + 1,
                                               "config_sha256": train.config_sha256(cfg)})
    return macro


def test_weak_dev_group_and_multiplier_audit(matrix):
    spec = jobs3.Spec(matrix.path)
    assert jobs3.main(["weak_dev", str(matrix.path)]) == 0
    configs = jobs3.weak_dev_configs(spec, spec.plan(weak=False))
    assert len(configs) == 8 and {c["seed"] for c in configs} == {17, 29}
    assert {c["method"] for c in configs} == {"region_rld", "region_entropy_gate"}
    for cfg in configs:
        key, x = jobs3.parse_candidate(cfg["run_name"].split("_", 3)[3].rsplit("_s", 1)[0])
        source = "region_uniform" if key == "region_entropy_gate" else key
        assert cfg["coef_a"] == matrix.ratios[(jobs3.DEV_SETTING, source)] * x
    queue = json.loads((spec.configs / "step3_weak_dev_single.queue.json").read_bytes())
    assert len(queue["jobs"]) == 8
    # RLD: x100 wins on both seeds; entropy gate: exact tie, the first listed multiplier (0.25) wins.
    hits = {"region_rld_x25": 3, "region_rld_x100": 6, "region_entropy_gate_x25": 4, "region_entropy_gate_x100": 4}
    for cfg in configs:
        candidate = cfg["run_name"].split("_", 3)[3].rsplit("_s", 1)[0]
        _fake_run(cfg, [1] * 19 + [hits[candidate]])
    out = matrix.root / "weak_dev_audit.json"
    assert jobs3.main(["weak_dev_audit", str(matrix.path), "--out", str(out)]) == 0
    audit = json.loads(out.read_bytes())
    assert audit["methods"]["region_rld"] == {"selected_candidate": "region_rld_x100", "multiplier": 1.0}
    assert audit["methods"]["region_entropy_gate"] == {"selected_candidate": "region_entropy_gate_x25",
                                                       "multiplier": 0.25}
    assert audit["methods"]["region_budget_uniform"]["selected_candidate"] == "region_budget_uniform_x25"
    assert spec.plan().weak["region_rld"] == "region_rld_x100"
    assert jobs3.main(["weak_dev_audit", str(matrix.path), "--out", str(out)]) == 0


def test_settings_must_be_the_seven_of_the_matrix(matrix):
    spec = json.loads(matrix.path.read_bytes())
    spec["settings"] = spec["settings"][:-1]
    write_json(matrix.path, spec)
    with pytest.raises(ValueError, match="settings must be exactly"):
        jobs3.Spec(matrix.path)
    spec["settings"].append({**spec["settings"][0], "teacher": "clip"})
    write_json(matrix.path, spec)
    with pytest.raises(ValueError, match="not in the step-3 matrix"):
        jobs3.Spec(matrix.path)
