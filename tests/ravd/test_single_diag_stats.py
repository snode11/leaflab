from __future__ import annotations

from fractions import Fraction
import json

import numpy as np
import pytest

from experiments.ravd import single_diag_jobs as jobs, single_diag_stats as diag, single_stats
from experiments.ravd.evaluate import write_json


def _tree(root):
    # Strong and weak teachers, and every comparison, have independently identifiable outcomes.
    runs = root / "runs"
    reference = {}
    y = np.array([0, 1, 1, 1])
    for fit in jobs.fits():
        path = runs / f"diag_{fit.group}" / fit.run_name
        path.mkdir(parents=True)
        level = {"G": 0, "G_cal": 2, "G_oof": 3, "region_uniform": 1, "region_uniform_cal": 3,
                 "crop_replay": 3, "crop_replay_hard": 2, "crop_replay_overview": 0,
                 "crop_replay_deploy_grid": 0, "region_sdd": 1, "replay_region_rank": 1}[fit.row]
        if fit.dataset == "aircraft" and fit.row == "crop_replay_deploy_grid":
            level = 3
        if fit.strong and fit.dataset == "aircraft":
            level = 0 if fit.row == "crop_replay" else 3
        if fit.row == "G_oof" and fit.seed == 101:
            level = 0
        # levels 0, 1, 2, 3 yield macro recall 0, 1/6, 1/2, 1.
        hits = np.array([[0, 0, 0, 0], [0, 1, 0, 0], [1, 0, 0, 0], [1, 1, 1, 1]])[level]
        pred = np.eye(2)[np.where(hits, y, 1 - y)]
        ids = np.array([f"{fit.dataset}-{i}" for i in range(4)])
        order = np.roll(np.arange(4), jobs.SEEDS.index(fit.seed))
        np.savez(path / "val_predictions_selected.npz", labels=y[order], image_ids=ids[order], fused_probs=pred[order])
        write_json(path / "run_record.json", {"status": "completed", "selected_epoch": 3, "code_sha256": "same",
                                              "initial_state_sha256": f"{fit.dataset}-{fit.seed}"})
        if fit.rerun:
            group = "strong" if fit.strong else "weak_teacher" if fit.teacher == "vitb16" else "main"
            row = reference.setdefault(group, {}).setdefault(fit.tag, {}).setdefault(fit.source_row, {"by_seed": {}})
            row["by_seed"][str(fit.seed)] = 0.25
    source = root / "validation_results.json"
    write_json(source, {"validation_macro_recall": reference})
    return runs, source


def test_complete_stats_on_190_validation_runs(tmp_path):
    runs, source = _tree(tmp_path)
    json_path, md_path = tmp_path / "out.json", tmp_path / "out.md"
    assert diag.main([str(runs), "--json", str(json_path), "--markdown", str(md_path), "--step3", str(source)]) == 0
    r = json.loads(json_path.read_text())
    assert (r["n_boot"], r["rng_seed"]) == (20000, 20270111)
    assert len(r["macro_recall"]) == 190 and len(r["step3_reruns"]) == 70
    assert len(r["contrasts"]) == 39
    paired = r["contrasts"]["D1/cub/dinov2/G_oof-G_cal"]
    assert paired["by_seed_pp"] == {"101": -50, "211": 50, "307": 50, "401": 50, "503": 50}
    assert paired["mean_pp"] == 30 and paired["positive_seeds"] == 4 and paired["direction"] == diag.UNDECIDED
    # Independent oracle from raw counts for the paired difference at each seed.
    seed = np.random.SeedSequence(20270111).spawn(2)[0].generate_state(1)[0]
    draws = np.concatenate([50 * (s[:, 1:].sum(1) - s[:, 0]) / 5
                            for s, _ in single_stats.resample_counts(np.array([0, 1, 1, 1]), 5, 20000, seed)])
    assert paired["interval_pp"] == list(np.quantile(draws, [0.025, 0.975]))
    native = r["contrasts"]["D2/cub-aircraft/dinov2/crop_replay-crop_replay_deploy_grid"]
    assert native["mean_pp"] == 100 and native["interval_pp"] == [100, 100]
    strong = r["contrasts"]["D3/aircraft-cub/dinov2/region_uniform-crop_replay"]
    assert strong["mean_pp_exact"] == "550/3" and strong["positive_seeds"] == 5
    assert all(r["rules"][k]["conclusion"] == diag.SUPPORT for k in
               ["D1.1/Aircraft/温度解释", "D1.1/Aircraft/校准后区域增益", "D2.1/CUB/原生分辨率细节",
                "D2.3/cub/类增强", "D2.2/cub/区域教师分布", "D3.1/强配方/region_sdd"])
    assert r["rules"]["D3.2/Aircraft/弱教师排序"]["conclusion"] == diag.OPPOSITE
    fit = next(jobs.fits())
    assert r["step3_reruns"][fit.run_name] == {"step3_run": fit.source_name, "seed": 101, "difference_pp": -25}
    text = md_path.read_text()
    assert all(name in text for section in ("rules", "contrasts", "step3_reruns") for name in r[section])


def test_rules_at_zero_and_fractional_boundaries():
    contrasts = {}
    def set_value(group, dataset, teacher, pair, point=0, direction=diag.UNDECIDED):
        contrasts[diag._id(group, dataset, teacher, *pair)] = {"mean_pp_exact": str(point), "direction": direction}
    for group, teacher, _, a, b in diag._comparisons():
        for dataset in jobs.DATASETS:
            set_value(group, dataset, teacher, (a, b))
    for pair in diag.D3_STRONG:
        set_value("D3", "aircraft-cub", "dinov2", pair)
    native = ("crop_replay", "crop_replay_deploy_grid")
    set_value("D2", "cub-aircraft", "dinov2", native, 2, diag.SUPPORT)
    set_value("D2", "cub", "dinov2", ("crop_replay", "region_uniform"), Fraction(2, 3))
    set_value("D2", "cub", "dinov2", native, Fraction(1, 3), diag.SUPPORT)
    rules = diag._rules(contrasts)
    assert rules["D1.1/Aircraft/温度解释"]["conclusion"] == diag.SUPPORT
    assert rules["D1.1/Aircraft/校准后区域增益"]["conclusion"] == diag.UNDECIDED
    assert rules["D2.1/CUB/原生分辨率细节"]["conclusion"] == diag.SUPPORT
    assert rules["D3.2/Aircraft/弱教师排序"]["conclusion"] == diag.UNDECIDED
    assert rules["D2.3/cub/类增强"]["conclusion"] == diag.UNDECIDED
    set_value("D2", "cub", "dinov2", ("crop_replay", "G"), Fraction(1))
    set_value("D2", "cub", "dinov2", ("crop_replay_hard", "G"), Fraction(1, 2))
    assert diag._rules(contrasts)["D2.3/cub/类增强"]["conclusion"] == diag.SUPPORT
    set_value("D2", "cub", "dinov2", ("crop_replay_hard", "G"), Fraction(49, 100))
    assert diag._rules(contrasts)["D2.3/cub/类增强"]["conclusion"] == diag.UNDECIDED
    set_value("D2", "cub", "dinov2", native, Fraction(1, 6))
    assert diag._rules(contrasts)["D2.1/CUB/原生分辨率细节"]["conclusion"] == diag.UNDECIDED
    set_value("D2", "cub", "dinov2", native, Fraction(1, 7))
    set_value("D1", "aircraft", "vitb16", ("G_cal", "region_uniform"), Fraction(-1, 1000))
    rules = diag._rules(contrasts)
    assert rules["D2.1/CUB/原生分辨率细节"]["conclusion"] == diag.OPPOSITE
    assert rules["D1.1/Aircraft/温度解释"]["conclusion"] == diag.UNDECIDED
    for interval in ((0, 2), (-2, 0), (0, 0)):
        assert diag._result([Fraction(0)] * 5, np.repeat(interval, 100))["direction"] == diag.UNDECIDED


def test_independent_dataset_draws_in_difference_of_differences(tmp_path):
    runs, _ = _tree(tmp_path)
    for fit in jobs.fits():
        if fit.strong and fit.row == "crop_replay":
            directory = runs / f"diag_{fit.group}" / fit.run_name
            other = jobs.Fit("D1", fit.dataset, fit.teacher, "region_uniform", fit.seed)
            target = runs / "diag_D1" / other.run_name / "val_predictions_selected.npz"
            (directory / "val_predictions_selected.npz").write_bytes(target.read_bytes())
        if fit.strong and fit.row == "region_uniform":
            directory = runs / f"diag_{fit.group}" / fit.run_name
            other = jobs.Fit("D1", fit.dataset, fit.teacher, "G", fit.seed)
            target = runs / "diag_D1" / other.run_name / "val_predictions_selected.npz"
            (directory / "val_predictions_selected.npz").write_bytes(target.read_bytes())
    # Both datasets now have the same nonconstant photo effects. Reusing the same
    # photo draw would incorrectly give a zero-width interval.
    result = diag.analyze(runs)["contrasts"]["D3/aircraft-cub/dinov2/region_uniform-crop_replay"]
    assert result["mean_pp"] == result["positive_seeds"] == 0
    lo, hi = result["interval_pp"]
    assert lo < 0 < hi


def test_reject_unfinished_or_misaligned_runs(tmp_path):
    runs, _ = _tree(tmp_path)
    fit = next(jobs.fits())
    folder = runs / "diag_D1" / fit.run_name
    record = folder / "run_record.json"
    write_json(record, {"status": "nan", "selected_epoch": 1})
    with pytest.raises(ValueError, match="unfinished"):
        diag.analyze(runs)
    write_json(record, {"status": "completed", "selected_epoch": 1})
    pred = folder / "val_predictions_selected.npz"
    with np.load(pred) as f:
        arrays = dict(f)
    arrays["image_ids"][0] = "other"
    np.savez(pred, **arrays)
    with pytest.raises(ValueError, match="image IDs"):
        diag.analyze(runs)
