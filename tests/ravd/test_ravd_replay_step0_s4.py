from __future__ import annotations

from fractions import Fraction
import hashlib
import json
from pathlib import Path

import numpy as np
import pytest
from scipy.special import rel_entr, softmax

from analysis.ravd_replay import (
    OPPOSITE,
    SEEDS,
    SUPPORT,
    UNDECIDED,
    s4_targets,
    step0,
)
from experiments.ravd import perms, single_stats, views
from experiments.ravd.evaluate import write_json
from experiments.ravd.losses import TEMPERATURE


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _make_d1_d3_tree(root: Path) -> Path:
    runs = root / "runs"
    y = np.array([0, 1, 1, 1])
    for item in step0.required_d1_d3_runs(include_e1_e2=True):
        directory = runs / item.relative_dir
        directory.mkdir(parents=True)
        # Assign distinct levels so S1, S2 (and cross-teacher), S3 have exact known values.
        levels = {
            ("cub", "dinov2", "G"): 0,
            ("cub", "dinov2", "region_uniform"): 1,
            ("cub", "dinov2", "crop_replay"): 3,
            ("cub", "dinov2", "crop_replay_hard"): 2,
            ("cub", "dinov2", "crop_replay_deploy_grid"): 3,
            ("cub", "dinov2", "crop_replay_overview"): 1,
            ("cub", "vitb16", "G"): 1,
            ("cub", "vitb16", "region_uniform"): 2,
            ("cub", "vitb16", "crop_replay"): 2,
            ("aircraft", "dinov2", "G"): 0,
            ("aircraft", "dinov2", "region_uniform"): 2,
            ("aircraft", "dinov2", "crop_replay"): 1,
            ("aircraft", "dinov2", "crop_replay_hard"): 3,
            ("aircraft", "dinov2", "crop_replay_deploy_grid"): 1,
            ("aircraft", "dinov2", "crop_replay_overview"): 0,
            ("aircraft", "vitb16", "G"): 2,
            ("aircraft", "vitb16", "region_uniform"): 3,
            ("aircraft", "vitb16", "crop_replay"): 0,
        }
        level = levels[item.dataset, item.teacher, item.row]
        if item.dataset == "cub" and item.teacher == "vitb16" and item.row == "crop_replay" and item.seed == 101:
            level = 3
        # Levels 0, 1, 2, 3 -> macro recall 0, 1/6, 1/2, 1.
        hits = np.array([[0, 0, 0, 0], [0, 1, 0, 0], [1, 0, 0, 0], [1, 1, 1, 1]])[level]
        probs = np.eye(2)[np.where(hits, y, 1 - y)].astype(np.float32)
        ids = np.array([f"{item.dataset}-{i}" for i in range(4)])
        order = np.roll(np.arange(4), SEEDS.index(item.seed))
        np.savez(
            directory / "val_predictions_selected.npz",
            image_ids=ids[order],
            labels=y[order],
            fused_probs=probs[order],
        )
        write_json(
            directory / "run_record.json",
            {
                "status": "completed",
                "selected_epoch": 5,
                "code_sha256": "code_v_a",
                "initial_state_sha256": f"init-{item.tag}-{item.seed}",
            },
        )
    return runs


def test_step0_required_list_and_contrasts(tmp_path, capsys):
    assert len(list(step0.required_d1_d3_runs(include_e1_e2=False))) == 80
    assert len(list(step0.required_d1_d3_runs(include_e1_e2=True))) == 90
    assert step0.main(["--list-required"]) == 0
    listed = json.loads(capsys.readouterr().out)
    assert listed["count"] == 90

    runs = _make_d1_d3_tree(tmp_path)
    out_json, out_md = tmp_path / "step0.json", tmp_path / "step0.md"
    assert step0.main([str(runs), "--json", str(out_json), "--markdown", str(out_md)]) == 0
    report = json.loads(out_json.read_text(encoding="utf-8"))

    assert report["n_boot"] == 20_000
    assert report["rng_seed"] == 20270111
    assert report["flip_unit"] == "图像 × 种子次数"
    assert len(report["macro_recall"]) == 80

    # S1: CUB = 1/2 - 1 = -50 pp; Aircraft = 1 - 1/6 = +500/6 = +250/3 pp; Air - CUB = +400/3 pp.
    s1_cub = report["contrasts"]["S1/cub/dinov2/crop_replay_hard-crop_replay"]
    s1_air = report["contrasts"]["S1/aircraft/dinov2/crop_replay_hard-crop_replay"]
    s1_diff = report["contrasts"]["S1/aircraft-cub/dinov2/crop_replay_hard-crop_replay"]
    assert s1_cub["mean_pp_exact"] == "-50" and s1_cub["direction"] == OPPOSITE
    assert s1_air["mean_pp_exact"] == "250/3" and s1_air["direction"] == SUPPORT
    assert s1_diff["mean_pp_exact"] == "400/3" and s1_diff["direction"] == SUPPORT
    # Flips on CUB: level 2 (1/4 correct) vs level 3 (4/4 correct) -> 3 correct->wrong per seed x 5 seeds = 15.
    assert s1_cub["flips"]["correct_to_wrong_total"] == 15
    assert s1_cub["flips"]["wrong_to_correct_total"] == 0
    assert s1_cub["flips"]["per_class"]["classes"] == [0, 1]

    # S2 cross-teacher on CUB shares the exact same dataset draw stream.
    # DINOv2 (crop_replay - region_uniform) = 1 - 1/6 = 5/6 (500/6 pp) every seed.
    # ViT (crop_replay - region_uniform) = +50 pp on seed 101, 0 pp on other 4 seeds -> mean +10 pp.
    # ViT - DINOv2 = +10 - 250/3 = -220/3 pp.
    s2_tdiff = report["contrasts"]["S2/cub/vitb16-dinov2/crop_replay-region_uniform"]
    assert Fraction(s2_tdiff["mean_pp_exact"]) == Fraction(-220, 3)

    # Independent oracle check for S2/cub/vitb16/crop_replay-region_uniform interval.
    cub_seed = int(np.random.SeedSequence(20270111).spawn(2)[0].generate_state(1)[0])
    # On seed 101, hits diff is [0, 1, 1, 1] -> class 0 diff=0, class 1 diff=3/3=1 -> macro diff=+50 pp.
    # Wait: resample_counts resamples photos within class 1 too; all class-1 photos have diff=1 so photo draw doesn't change it!
    draws = np.concatenate([
        50.0 * s[:, 0] / 5.0
        for s, _ in single_stats.resample_counts(np.array([0, 1, 1, 1]), 5, 20_000, cub_seed)
    ])
    s2_vit_cub = report["contrasts"]["S2/cub/vitb16/crop_replay-region_uniform"]
    assert s2_vit_cub["interval_pp"] == list(np.quantile(draws, [0.025, 0.975]))
    assert s2_vit_cub["direction"] == UNDECIDED  # lower bound is 0.0 -> not strictly > 0

    # S3: deploy_grid - region_uniform on CUB (+250/3 pp) and Aircraft (-100/3 pp).
    assert report["contrasts"]["S3/cub/dinov2/crop_replay_deploy_grid-region_uniform"]["mean_pp_exact"] == "250/3"
    assert report["contrasts"]["S3/aircraft/dinov2/crop_replay_deploy_grid-region_uniform"]["mean_pp_exact"] == "-100/3"

    md_text = out_md.read_text(encoding="utf-8")
    assert "图像 × 种子次数" in md_text
    assert "S2/cub/vitb16-dinov2/crop_replay-region_uniform" in md_text


def test_step0_rejects_mismatched_code_or_initial_state(tmp_path):
    runs = _make_d1_d3_tree(tmp_path)
    first = next(step0.required_d1_d3_runs(include_e1_e2=False))
    rec_path = runs / first.relative_dir / "run_record.json"
    rec = json.loads(rec_path.read_text())
    write_json(rec_path, {**rec, "code_sha256": "different"})
    with pytest.raises(ValueError, match="different training code versions"):
        step0.analyze(runs)
    write_json(rec_path, {**rec, "initial_state_sha256": "unpaired"})
    with pytest.raises(ValueError, match="unpaired initial states"):
        step0.analyze(runs)


def _make_teacher_cell(base: Path, dataset: str, teacher_name: str, rng: np.random.Generator) -> tuple[Path, Path, Path]:
    manifest_path = base / f"{dataset}_manifest.json"
    n_train, n_classes = 10, 3
    records = []
    ids = [f"{dataset}_img_{i}" for i in range(n_train)]
    labels = [i % n_classes for i in range(n_train)]
    folds = [i % 5 for i in range(n_train)]
    for i in range(n_train):
        records.append({
            "image_id": ids[i],
            "label": labels[i],
            "fold": folds[i],
            "split": "train",
            "path": f"img_{i}.jpg",
        })
    if not manifest_path.is_file():
        write_json(manifest_path, {
            "dataset": dataset,
            "scope": "development",
            "test_sealed": True,
            "class_names": [f"c{k}" for k in range(n_classes)],
            "records": records,
        })

    t_dir = base / f"teacher_{teacher_name}" / dataset
    t_dir.mkdir(parents=True)
    sizes = [[100 + 7 * i, 80 + 5 * i] for i in range(n_train)]
    all_boxes = [views.grid_boxes(w, h) for w, h in sizes]
    write_json(t_dir / "train_views.json", {
        "meta": {
            "dataset": dataset,
            "split": "train",
            "split_manifest_sha256": _sha256(manifest_path),
            "image_ids": ids,
            "labels": labels,
            "oriented_sizes": sizes,
            "view_boxes": all_boxes,
        }
    })
    oof_logits = rng.normal(size=(n_train, 10, n_classes)).astype(np.float32)
    formal_logits = rng.normal(size=(n_train, 10, n_classes)).astype(np.float32)
    # Encourage true class so temperature fitting is well-conditioned.
    for i, y in enumerate(labels):
        oof_logits[i, :, y] += 1.5
        formal_logits[i, :, y] += 2.0
    tau_per_image = np.full(n_train, 1.2, dtype=np.float64)
    np.savez(t_dir / "oof_view_logits.npz", image_ids=np.array(ids), folds=np.array(folds),
             logits=oof_logits, tau_per_image=tau_per_image)
    np.savez(t_dir / "formal_view_logits.npz", image_ids=np.array(ids), logits=formal_logits)

    artifacts = {
        name: _sha256(t_dir / name)
        for name in ("train_views.json", "oof_view_logits.npz", "formal_view_logits.npz")
    }
    write_json(t_dir / "teacher_report.json", {
        "split_manifest_sha256": _sha256(manifest_path),
        "artifact_sha256": artifacts,
    })

    # Also build exact crop.npz via single_targets.crop_targets for verification check.
    crop_path = t_dir / "crop.npz"
    from experiments.ravd import single_targets
    single_targets.crop_targets(manifest_path, t_dir, crop_path)
    return manifest_path, t_dir, crop_path


def test_s4_mismatch_distances_and_window_iou(tmp_path):
    rng = np.random.default_rng(42)
    manifests = {}
    teachers = {"dinov2": {}, "vitb16": {}}
    crops = {"dinov2": {}, "vitb16": {}}
    for teacher_name in ("dinov2", "vitb16"):
        for dataset in ("cub", "aircraft"):
            m, td, cp = _make_teacher_cell(tmp_path, dataset, teacher_name, rng)
            manifests[dataset] = str(m)
            teachers[teacher_name][dataset] = str(td)
            crops[teacher_name][dataset] = str(cp)

    spec_path = tmp_path / "s4_spec.json"
    write_json(spec_path, {"manifests": manifests, "teachers": teachers, "crop_targets": crops})
    out_json, out_md = tmp_path / "s4.json", tmp_path / "s4.md"
    assert s4_targets.main([str(spec_path), "--json", str(out_json), "--markdown", str(out_md)]) == 0
    report = json.loads(out_json.read_text(encoding="utf-8"))

    assert report["salt"] == perms.SALT_VFIXED
    assert set(report["cells"]) == {"cub/dinov2", "aircraft/dinov2", "cub/vitb16", "aircraft/vitb16"}
    cell = report["cells"]["cub/dinov2"]
    mismatched = cell["comparisons"]["mismatched_vfixed"]
    # By bijection symmetry of a single 9-cycle per image, mean(q_j[y] - q_{pi(j)}[y]) == 0.
    assert abs(mismatched["true_prob_diff"]["mean"]) < 1e-12
    assert mismatched["kl_nats"]["mean"] > 0
    assert mismatched["js_nats"]["mean"] > 0
    assert 0.0 <= mismatched["argmax_agreement_rate"] <= 1.0
    # Center crop (index 4) overlaps all other 8 crops, so its mapped IoU min must be > 0.
    assert cell["window_iou"]["mapped_vfixed_center_crop"]["min"] > 0.0
    assert len(cell["window_iou"]["mean_pairwise_matrix"]) == 9

    # Cross-check one cell manually against stored crop.npz.
    with np.load(crops["dinov2"]["cub"], allow_pickle=False) as table:
        q = table["region_targets"].astype(np.float64)
        ids = table["image_ids"].tolist()
    mapping = perms.cycle_table(ids, perms.SALT_VFIXED)
    q_pi = q[np.arange(len(ids))[:, None], mapping]
    manual_kl = np.sum(rel_entr(q, q_pi), axis=-1).mean()
    assert np.isclose(mismatched["kl_nats"]["mean"], manual_kl, atol=1e-6)

    md_text = out_md.read_text(encoding="utf-8")
    assert "附表：窗口 IoU 分布" in md_text
    assert "cub/dinov2" in md_text
