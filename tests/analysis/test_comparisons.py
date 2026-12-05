from __future__ import annotations

from types import SimpleNamespace

import numpy as np
import pytest
import torch

from analysis.ravd_step3 import mechanism, neighbors
from analysis.ravd_step3.__main__ import main
from analysis.ravd_step3.matrix import read_json
from analysis.ravd_step3.statistics import DINO, VIT, GATE, teacher_contrasts
from experiments.ravd import evaluate, neighbor_confusion, pixel_precheck, single_stats as stats, students, teacher, views
from experiments.ravd.data.dataset import file_sha256
from tests.ravd.test_neighbor_confusion import validation
from .fixtures import Case, TinyEncoder, TinyStudent


def test_shared_bootstrap_matches_four_model_formula_for_every_draw():
    y = np.array([0, 1, 1, 0, 1, 1])
    rng = np.random.default_rng(149)
    seeds = [101, 211, 307, 401, 503]
    runs = {name: {s: stats.Predictions(np.arange(len(y)), y, np.eye(2)[rng.integers(2, size=len(y))])
                   for s in seeds} for name in (*DINO, *VIT, *GATE)}
    data = stats.align(runs)
    spec = {"n_boot": stats.N_BOOT, "rng_seed": stats.RNG_SEED, "familywise_alpha": stats.ALPHA}
    rows, did = teacher_contrasts(data, spec)
    both = stats.bootstrap(data, [DINO, VIT])
    for kind in did:
        np.testing.assert_array_equal(did[kind], both[DINO][kind] - both[VIT][kind])

    # Direct macro recall of four independently tallied methods on each replicate's photos and seeds.
    full, fixed = [], []
    for seed_counts, photo_counts in stats.resample_counts(y, len(seeds), stats.N_BOOT, stats.RNG_SEED):
        rates = {}
        for name in (*DINO, *VIT):
            rates[name] = sum(photo_counts[:, y == c] @ data.correct[name][:, y == c].T / (y == c).sum()
                              for c in (0, 1)) / 2
        contrast = rates[DINO[0]] - rates[DINO[1]] - rates[VIT[0]] + rates[VIT[1]]
        full.extend((contrast * seed_counts).sum(1) * (100 / len(seeds)))
        fixed.extend(contrast.sum(1) * (100 / len(seeds)))
    np.testing.assert_array_equal(did["seeds_resampled"], full)
    np.testing.assert_array_equal(did["fixed_models"], fixed)
    assert rows["difference_in_differences"]["interval_pp"] == list(stats.percentile_interval(full, 1))


def test_area_normalized_true_pixel_occlusions_have_known_order():
    class RedMean(torch.nn.Module):
        def forward(self, batch):
            score = batch[:, 0, 0].double().mean(dim=(1, 2))
            return {"s_over": torch.stack((score, -score), dim=1)}

    image = torch.arange(121).reshape(1, 11, 11).expand(3, -1, -1).float() / 120
    batch, area, valid = mechanism.occlusions(image, 11)
    assert len(batch) == 25 and valid.all() and np.any(area[:, 0] != area[:, 1])
    drops = mechanism.student_drops(RedMean(), batch, area, valid, 0, 1, 3)
    # Every A lies above or to the left of B in a strictly increasing intensity field.
    signs = np.array([-1, 1, 0] * 4)
    np.testing.assert_array_equal(mechanism.agreement(drops, signs), [1, 0, .5] * 4)
    batch, area, valid = mechanism.occlusions(torch.ones((3, 1, 1)), 9)
    assert not valid.any() and len(batch) == 1
    empty = mechanism.student_drops(RedMean(), batch, area, valid, 0, 1, 3)
    assert np.isnan(mechanism.agreement(empty, signs)).all()


def test_student_mean_fill_matches_native_pixel_intervention_before_resizing(tmp_path, monkeypatch):
    from PIL import Image

    rgb = np.random.default_rng(10).integers(0, 256, size=(17, 23, 3), dtype=np.uint8)
    path = tmp_path / "photo.png"
    Image.fromarray(rgb).save(path)
    row = {"image_id": "fixture", "path": path.name, "file_sha256": file_sha256(path)}
    boxes = views.grid_boxes(23, 17)
    monkeypatch.setattr(pixel_precheck, "TEACHER_SIZE", 19)
    with views.load_oriented_rgb(path) as image:
        pixels = views.to_float_tensor(image)
        batch, _, valid = mechanism.occlusions(pixels, 19)
        assert torch.equal(batch[0, 0], views.normalize(views.direct_view(pixels, boxes[0], 19)))
    native, _ = pixel_precheck._prepare_image(tmp_path, row, boxes, pixel_precheck.exclusive_boxes(boxes), valid)
    assert torch.equal(batch[1:, 0], native[:2 * valid.sum()])


def test_pair_ranking_and_error_counts_match_native_functions_on_identical_inputs(validation, tmp_path):
    directory, manifest = validation
    reference = neighbor_confusion.lock_pairs(directory, manifest, k=50)
    features, meta = teacher.load_cache(directory / "val_views.npz")
    with np.load(directory / "formal_head.npz") as head:
        logits = teacher.head_logits(features["features"], head["W"], head["b"])
    labels = np.asarray(meta["labels"])
    training = SimpleNamespace(oof_logits=logits, labels=labels, manifest=read_json(manifest))
    locked = neighbors.lock_pairs(training)
    assert locked["pairs"] == reference["pairs"] and locked["n_views"] == reference["n_views"]
    path = tmp_path / "pairs.json"
    evaluate.write_json(path, locked)
    runs, specs = {}, []
    for m, method in enumerate(("main", "G", "comparator")):
        runs[method] = {}
        for i, seed in enumerate((101, 211, 307, 401, 503)):
            pred = stats.Predictions(np.asarray(meta["image_ids"]), labels, np.eye(4)[(labels + m + i) % 4])
            runs[method][seed] = pred
            folder = tmp_path / method / f"run_s{seed}"
            folder.mkdir(parents=True)
            evaluate.write_predictions(folder / "val_predictions_selected.npz",
                                       {"fused_probs": pred.probs, "image_ids": pred.image_ids, "labels": labels})
        specs.append(f"{method}={tmp_path / method}/*/val_predictions_selected.npz")
    out = neighbors.compare_runs(locked, runs, {"n_boot": stats.N_BOOT, "rng_seed": stats.RNG_SEED,
                                               "familywise_alpha": stats.ALPHA})
    for ref in ("G", "comparator"):
        native = neighbor_confusion.compare_runs(path, specs, ref)
        assert out["main_minus"][ref]["mean"] == native["methods"]["main"]["mean_neighbor_difference"]
        for p, expected in zip(out["per_pair"], native["per_pair"]):
            assert sum(p["mean_difference"][ref]) == pytest.approx(expected["mean_counts"]["main"]
                                                                  - expected["mean_counts"][ref])
            for i, seed in enumerate(out["seed_ids"]):
                chosen = runs["main"][seed].probs.argmax(axis=1)
                assert p["per_seed"]["main"][i] == [np.sum((labels == source) & (chosen == target))
                                                    for source, target in ((p["a"], p["b"]), (p["b"], p["a"]))]


def test_edge_main_native_receipts_h2_gate_and_two_architecture_directions(tmp_path):
    case = Case(tmp_path, full=True, edge=True)
    case.authorize()
    for name, cfg in case.configs.items():
        run = case.directory(name)
        rows = [r for r in read_json(tmp_path / cfg["dataset"] / "full.json")["records"] if r["split"] == "test"]
        y = np.asarray([r["label"] for r in rows])
        correct = cfg["method"] == case.main and (cfg["student_backbone"] != "efficientnet_b0" or cfg["dataset"] == "cub")
        chosen = y if correct else (y + 1) % 3
        probs = np.eye(3)[chosen] * .7 + .1
        evaluate.write_predictions(run / "test_predictions_selected.npz",
                                   {"fused_probs": probs, "labels": y, "image_ids": [r["image_id"] for r in rows]})
        evaluate.write_json(run / "test_metrics_selected.json", {"frozen_config_sha256": file_sha256(case.frozen),
            "checkpoint_sha256": file_sha256(run / "selected.pt"), "macro_recall": float(correct),
            "accuracy": float(correct), "nll": float(-np.log(probs[np.arange(len(y)), y]).mean())})
    assert main(["confirm", *case.common, *case.auth, *case.full_paths]) == 0
    result = read_json(case.out / "confirm.json")["result"]
    assert result["h1"]["verdict"] == "pass"
    assert result["h2"]["tested"] and len(result["h2"]["contrasts"]) == 4
    assert all(c["lower_bound_positive"] and c["family_size"] == 4 for c in result["h2"]["contrasts"])
    assert all(result["h2"]["claims"].values())
    direction = result["efficientnet_b0"]
    assert direction["datasets"]["cub"]["positive"] and not direction["both_positive"]


def test_offline_commands_from_predictions_to_both_reports(tmp_path, monkeypatch, capsys):
    case = Case(tmp_path, full=True)
    case.authorize()
    monkeypatch.setattr(students, "build_student", TinyStudent)
    monkeypatch.setattr(teacher, "load_dinov2_vitb14", lambda *args: TinyEncoder())
    cpu = ["--device", "cpu", "--num-workers", "0"]
    test = [*case.auth, *case.full_paths]
    commands = [["collect"], ["stop-rule"], ["h3"], ["mechanism", *cpu], ["report"],
                ["generate-test", *test, *cpu], ["confirm", *test], ["report", "--split", "test", *test],
                ["h3", "--split", "test", *test],
                ["mechanism", "--split", "test", *test, *cpu, "--hub-dir", str(tmp_path),
                 "--teacher-weights", str(tmp_path / "encoder.pt")], ["report", "--split", "test", *test]]
    for command in commands:
        assert main([*command, *case.common]) == 0, capsys.readouterr().err
    report = (case.out / "report-test.md").read_text()
    for file in ("stop-rule.json", "confirm.json", "h3-test.json", "mechanism-test.json", "occlusion-cub-test.npz"):
        assert f"]({file})" in report
    stats_report = read_json(case.out / "confirm.json")["result"]
    assert stats_report["h1"]["verdict"] == "fail" and not stats_report["h2"]["tested"]
    assert len(stats_report["secondary"]) == 6 and not stats_report["efficientnet_b0"]["both_positive"]
    assert all(row["lower_bound_positive"] is None for row in stats_report["h2"]["contrasts"])
    h3 = read_json(case.out / "h3-test.json")["result"]
    assert h3["aircraft_direction_refuted"] and h3["datasets"]["aircraft"]["difference_in_differences"]["includes_zero"]
    cub = read_json(case.out / "mechanism-val.json")["result"]["datasets"]["cub"]
    assert cub["occlusion"]["teacher_order"]["n_edges"] == 36
    assert cub["parts"]["strata"]["visible_parts_1"]["n_crops"] > 0
    assert cub["parts"]["strata"]["background"]["n_crops"] > 0
    assert "low_score_with_part" in cub["parts"]["strata"]
    assert cub["locked_pairs"]["teacher_logits"] == "out_of_fold"
    assert "区间跨零，证据不足" in report and "低分但含部位" in report and "未启动检验" in report
