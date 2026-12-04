from __future__ import annotations

from fractions import Fraction
import json
import math
from pathlib import Path
from statistics import median
import sys

import numpy as np
import pytest
import torch

from experiments.ravd import jobs, single_dev_audit as audit, single_dev_jobs as dev, single_step3, single_training
from experiments.ravd import students, train
from experiments.ravd.data.dataset import epoch_order, file_sha256, make_loader
from experiments.ravd.evaluate import write_json
from tests.ravd.test_single_ranking import SpatialStudent
from tests.ravd.test_single_step2_jobs import cub
from tests.ravd.test_single_step3 import _inputs


SEEDS = (17, 29)
MULTIPLIERS = (0.25, 1.0)
RULES = ("ferkd_replay_max", "ferkd_replay_true")
OTHERS = ("roi_align", "explain_kd")
QUEUES = ("baseline_dev_ferkd", "baseline_dev_other")
BASELINES = ("strong_augmentation", "G", "whole_ensemble", "crop_replay", "ferkd_replay", "region_uniform",
             "region_sdd", "region_ckd", "roi_align", "region_dkd", "explain_kd")


def read(path):
    return json.loads(path.read_bytes())


@pytest.mark.parametrize("rule", ["max", "true"])
def test_ferkd_calibration_cli_measures_rule_specific_backbone_gradients(tmp_path, monkeypatch, rule):
    g, _ = _inputs(tmp_path)
    base = tmp_path / "G.json"
    write_json(base, g)
    out = tmp_path / f"ferkd_replay_{rule}.json"
    monkeypatch.setattr(students, "build_student", SpatialStudent)
    argv = ["single_training", "--base", str(base), "--method", "ferkd_replay", "--targets", str(tmp_path / "crop.npz"),
            "--out", str(out), "--device", "cpu", "--num-workers", "0"]
    monkeypatch.setattr(sys, "argv", argv)
    with pytest.raises(ValueError, match="score_type"):
        single_training.main()
    assert not out.exists()
    monkeypatch.setattr(sys, "argv", [*argv, "--score-type", rule])
    single_training.main()
    report = read(out)
    assert (report["method"], report["score_type"], report["seed"]) == ("ferkd_replay", rule, 17)
    cfg = {**g, "method": "ferkd_replay", "region_targets_path": str(tmp_path / "crop.npz"),
           "gradient_scale_path": str(out), "method_params": {**g["method_params"], "score_type": rule}}
    data = single_training.SingleImageTrainingData(cfg)
    torch.manual_seed(17)
    model = SpatialStudent(data.num_classes).train()
    assert train._state_sha256(model) == report["initial_state_sha256"]
    norms, ids = [], []
    for batch in make_loader(data, g["batch_size"], order=epoch_order(len(data), 17, 1), num_workers=0):
        _, loss = single_step3.ferkd_replay_loss(model, batch)
        grads = torch.autograd.grad(loss, model.encoder.parameters())
        norms.append(torch.linalg.vector_norm(torch.stack([grad.norm() for grad in grads])).item())
        ids.append(batch["image_ids"])
    assert len(ids) == 8 and report["image_ids"] == ids and report["auxiliary_norms"] == norms
    assert report["ratio"] == median(report["global_norms"]) / median(norms)
    for x in MULTIPLIERS:
        valid = train.validate_config({**cfg, "coef_a": report["ratio"] * x,
                                       "method_params": {**cfg["method_params"], "scale_multiplier": x}})
        single_training.training_objective(valid)
        with pytest.raises(ValueError, match="calibration"):
            single_training.training_objective({**valid, "coef_a": math.nextafter(valid["coef_a"], math.inf)})


@pytest.fixture
def baseline(cub):
    gradcam = cub.work / "targets/gradcam.npz"
    np.savez(gradcam, image_ids=[r["image_id"] for r in cub.rows], kind="gradcam")
    crop = read(cub.work / "scales/crop_replay.json")
    for index, variant in enumerate((*RULES, *OTHERS), 1):
        target = {"roi_align": cub.gs[17]["teacher_view_cache"], "explain_kd": gradcam}.get(
            variant, cub.work / "targets/crop.npz")
        aux = [n + index for n in crop["auxiliary_norms"]]
        ratio = median(crop["global_norms"]) / median(aux)
        report = {**crop, "method": variant, "target_sha256": file_sha256(target), "auxiliary_norms": aux, "ratio": ratio}
        if variant in RULES:
            report.update(method="ferkd_replay", score_type=variant.rsplit("_", 1)[1])
        write_json(cub.work / "scales" / f"{variant}.json", report)
        cub.ratios[variant] = ratio
    return cub


def test_baseline_dev_writes_sixteen_paired_configs_and_preserves_existing_files(baseline):
    work = baseline.work
    out = baseline.runs / "single_image_baseline_dev"
    configs = work / "configs"
    dev.main([str(work), "baseline_dev"])
    names = set()
    for queue_name, variants, per_gpu in zip(QUEUES, (RULES, OTHERS), (2, 3)):
        queue = jobs.load_queue(configs / f"{queue_name}.queue.json")
        assert (queue.queue_name, queue.gpus, queue.per_gpu, queue.num_workers, queue.output_dir) == (
            f"single_{queue_name}", [0, 1, 2, 3], per_gpu, 4, out)
        expected_names = []
        for variant in variants:
            for x in MULTIPLIERS:
                for seed in SEEDS:
                    name = f"cub_mnv3l_{variant}_x{int(x*100)}_s{seed}"
                    expected_names.append(name)
                    g = baseline.gs[seed]
                    target = {"roi_align": g["teacher_view_cache"], "explain_kd": str(work / "targets/gradcam.npz")}.get(
                        variant, str(work / "targets/crop.npz"))
                    params = {"kd_weight": 0.5, "scale_multiplier": x}
                    method = variant
                    if variant in RULES:
                        method = "ferkd_replay"
                        params["score_type"] = variant.rsplit("_", 1)[1]
                    expected = {**g, "output_dir": str(out), "run_name": name, "method": method, "method_params": params,
                                "coef_a": baseline.ratios[variant]*x, "region_targets_path": target,
                                "gradient_scale_path": str(work / "scales" / f"{variant}.json")}
                    actual = train.validate_config(configs / f"{name}.json")
                    assert actual == expected
                    single_training.training_objective(actual)
        assert [j["run_name"] for j in queue.jobs] == expected_names
        names.update(expected_names)
    assert len(names) == 16
    assert {p.name for p in configs.iterdir()} == {*(n + ".json" for n in names), *(q + ".queue.json" for q in QUEUES)}

    def snapshot():
        return {p: (p.read_bytes(), p.stat().st_mtime_ns) for p in configs.iterdir()}

    saved = snapshot()
    dev.main([str(work), "baseline_dev"])
    assert snapshot() == saved
    for path in (configs / "cub_mnv3l_roi_align_x25_s29.json", configs / "baseline_dev_other.queue.json"):
        path.write_text("{}")
        conflict = snapshot()
        with pytest.raises(ValueError, match="differs from existing file"):
            dev.main([str(work), "baseline_dev"])
        assert snapshot() == conflict
        path.write_bytes(saved[path][0])


def test_baseline_dev_pairs_with_g025_when_g_candidates_tie(baseline):
    work = baseline.work
    for seed, hits in zip(SEEDS, (680, 720)):
        path = baseline.runs / "confirmation_replication" / f"cub_mnv3l_sv_lr1e-04_s{seed}" / "config.json"
        baseline.fit(read(path), hits)
    for variant in (*RULES, *OTHERS):
        path = work / "scales" / f"{variant}.json"
        write_json(path, {**read(path), "kd_weight": 0.25})
    dev.main([str(work), "baseline_dev"])
    assert read(work / "global-selection.json")["kd_weight"] == 0.25
    for name in QUEUES:
        for job in jobs.load_queue(work / "configs" / f"{name}.queue.json").jobs:
            assert read(Path(job["config_path"]))["method_params"]["kd_weight"] == 0.25


@pytest.mark.parametrize("variant,damage", [
    ("ferkd_replay_max", "crop_replay"), ("ferkd_replay_true", "other_rule"), ("ferkd_replay_true", "image_ids"),
    ("roi_align", "initial_state_sha256"), ("roi_align", "target_sha256"), ("explain_kd", "scale_inputs"),
    ("explain_kd", "target_sha256"), ("ferkd_replay_max", "ratio"), ("roi_align", "seed"),
])
def test_generator_rejects_unpaired_calibration(baseline, variant, damage):
    work = baseline.work
    path = work / "scales" / f"{variant}.json"
    report = read(path)
    if damage in ("crop_replay", "other_rule"):
        wrong = "crop_replay" if damage == "crop_replay" else "ferkd_replay_max"
        report = read(path.with_name(wrong + ".json"))
    elif damage == "image_ids":
        report[damage][0].reverse()
    elif damage == "ratio":
        report[damage] = math.nextafter(report[damage], math.inf)
    elif damage == "scale_inputs":
        report[damage]["input_resolution"] += 1
    elif damage == "seed":
        report[damage] = 29
    else:
        report[damage] = file_sha256(work / "targets/crop.npz")
    write_json(path, report)
    with pytest.raises(ValueError, match="calibration differs"):
        dev.main([str(work), "baseline_dev"])
    assert not list((work / "configs").iterdir())
    assert not (work / "global-selection.json").exists()


@pytest.mark.parametrize("damage", ["initial_state_sha256", "order_sha256"])
def test_generator_checks_seed29_initialization_and_epoch_orders(baseline, damage):
    selected = baseline.runs / "single_image_global_dev/cub_mnv3l_g050_s29"
    if damage == "initial_state_sha256":
        path = selected / "run_record.json"
        write_json(path, {**read(path), damage: baseline.initial[17]})
    else:
        other = baseline.runs / "confirmation_replication/cub_mnv3l_sv_lr1e-04_s29"
        for parent in (selected, other):
            path = parent / "history.json"
            history = read(path)
            history[-1][damage] = baseline.orders[17][-1]
            write_json(path, history)
    with pytest.raises(ValueError, match="differ"):
        dev.main([str(baseline.work), "baseline_dev"])
    assert not list((baseline.work / "configs").iterdir())


def _fit(cub, cfg, hits):
    cub.fit(cfg, hits)
    if cfg["method"] in ("ferkd_replay", *OTHERS):
        path = Path(cfg["output_dir"]) / cfg["run_name"] / "history.json"
        history = read(path)
        for row in history:
            row["loss_components"][cfg["method"]] = 0.25
        write_json(path, history)


@pytest.fixture
def runs(baseline):
    work = baseline.work
    for group in ("step2_single", "step2_combo", "baseline_dev"):
        dev.main([str(work), group])
    pairs = {"region_sdd_x100": (755, 763), "region_ckd_x25": (719, 721), "region_ckd_x100": (720, 720),
             "roi_align_x100": (756, 736), "replay_region_rank_x25": (854, 866), "replay_region_rank_x100": (992, 994),
             "ferkd_replay_max_x25": (819, 721), "ferkd_replay_max_x100": (800, 766),
             "ferkd_replay_true_x25": (810, 810), "ferkd_replay_true_x100": (799, 829)}
    for queue in (*QUEUES, "step2_single", "step2_combo"):
        for job in jobs.load_queue(work / "configs" / f"{queue}.queue.json").jobs:
            cfg = read(Path(job["config_path"]))
            key = cfg["run_name"].removeprefix("cub_mnv3l_").rsplit("_s", 1)[0]
            _fit(baseline, cfg, pairs.get(key, (710, 710))[SEEDS.index(cfg["seed"])])
    return baseline


def test_cstar_audits_all_candidates_and_reports_exact_paired_differences(runs, capsys):
    capsys.readouterr()
    audit.main(["--root", str(runs.root), "--cstar"])
    result = json.loads(capsys.readouterr().out)
    assert result["cstar"] == "ferkd_replay"
    assert result["main_candidate"] == "replay_region_rank_x25"
    assert result["seeds"] == list(SEEDS) and result["valid_runs"] == 50
    assert list(result["baselines"]) == list(BASELINES)
    assert len(result["groups"]) == 25
    expected = [("mixup", 705, 705), ("G_050", 699, 701), ("whole_ensemble_x25", 714, 714),
                ("crop_replay_x25", 718, 722), ("ferkd_replay_true_x100", 799, 829), ("region_uniform_x25", 714, 714),
                ("region_sdd_x100", 755, 763), ("region_ckd_x25", 719, 721), ("roi_align_x100", 756, 736),
                ("region_dkd_x25", 710, 710), ("explain_kd_x25", 710, 710)]
    for method, (candidate, a, b) in zip(BASELINES, expected):
        row = result["baselines"][method]
        assert row["selected_candidate"] == candidate
        assert row["macro_recall_by_seed"] == [a/1000, b/1000]
        assert row["mean_macro_recall"] == (a+b)/2000
        pair = result["groups"][candidate]
        assert [r["seed"] for r in pair] == list(SEEDS)
        assert [Fraction(r["macro_fraction"]) for r in pair] == [Fraction(a, 1000), Fraction(b, 1000)]
        for key, (ref_a, ref_b) in (("vs_G", (699, 701)), ("vs_main", (854, 866))):
            da, db = a-ref_a, b-ref_b
            assert row[key] == {"by_seed_pp": [da/10, db/10], "mean_pp": (da+db)/20}


def test_ferkd_four_way_selection_and_exact_ties_in_plan_order(runs):
    ferkd = [f"{v}_x{x}" for v in RULES for x in (25, 100)]

    def set_hits(key, pair, parent):
        for s, hits in zip(SEEDS, pair):
            path = runs.runs / parent / f"cub_mnv3l_{key}_s{s}" / "config.json"
            _fit(runs, read(path), hits)

    ordinary, high = (740, 760), (805, 805)
    same_total = (790, 820)
    assert sum(same_total) == sum(high) and sum(n / 1000 for n in same_total) < sum(n / 1000 for n in high)
    for scores, selected in [
        ([high, ordinary, ordinary, ordinary], ferkd[0]), ([ordinary, high, ordinary, ordinary], ferkd[1]),
        ([ordinary, ordinary, high, ordinary], ferkd[2]), ([ordinary, ordinary, ordinary, high], ferkd[3]),
        ([ordinary, high, same_total, ordinary], ferkd[2]), ([same_total, high, high, high], ferkd[0]),
    ]:
        for key, hits in zip(ferkd, scores):
            set_hits(key, hits, "single_image_baseline_dev")
        result = audit.cstar(runs.root)
        assert result["baselines"]["ferkd_replay"]["selected_candidate"] == selected
        assert result["cstar"] == "ferkd_replay"
    set_hits("mixup", same_total, "single_image_region_dev")
    set_hits("cutmix", high, "single_image_region_dev")
    set_hits(ferkd[0], high, "single_image_baseline_dev")
    result = audit.cstar(runs.root)
    assert result["cstar"] == "strong_augmentation"
    assert result["baselines"]["strong_augmentation"]["selected_candidate"] == "mixup"


def test_cstar_rejects_corrupt_losers_and_reference(runs):
    cases = [("single_image_region_dev", "whole_ensemble_x100", "history.json", "order"),
             ("single_image_step2", "region_sdd_x25", "run_record.json", "hash"),
             ("single_image_baseline_dev", "ferkd_replay_max_x25", "selected.pt", "checkpoint"),
             ("single_image_baseline_dev", "roi_align_x25", "history.json", "objective"),
             ("single_image_step2", "replay_region_rank_x25", "config.json", "coefficient")]
    for parent, candidate, filename, damage in cases:
        path = runs.runs / parent / f"cub_mnv3l_{candidate}_s29" / filename
        saved = path.read_bytes()
        if damage == "checkpoint":
            torch.save({"epoch": 2}, path)
        else:
            evidence = read(path)
            if damage == "order":
                evidence[-1]["order_sha256"] = runs.orders[17][-1]
            elif damage == "hash":
                evidence["input_sha256"]["region_targets_path"] = "0" * 64
            elif damage == "objective":
                del evidence[-1]["loss_components"]["roi_align"]
            else:
                evidence["coef_b"] = math.nextafter(evidence["coef_b"], math.inf)
            write_json(path, evidence)
        with pytest.raises(ValueError, match="epoch|hashes|objective components|unexpected configuration"):
            audit.cstar(runs.root)
        path.write_bytes(saved)
