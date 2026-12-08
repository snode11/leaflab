"""Tests for EfficientNet-B0 E4 calibration, job generation, smoke audit, scheduling, and summary."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest
import torch
from torchvision import models

from analysis.ravd_replay import (
    bnfix_checks as checks,
    effb0_e4_jobs as jobs,
    effb0_e4_schedule as sched,
    effb0_e4_smoke as smoke,
    effb0_e4_summary as summary,
)
from analysis.ravd_replay.bn_diagnostic import read
from experiments.ravd import evaluate, single_training, students, train
from experiments.ravd.data.dataset import file_sha256
from tests.ravd.test_replay_version_c import BNStudent, _base
from tests.ravd.test_single_diag_training import _tables


def _make_effb0_dataset(root: Path, dataset: str, n_train: int = 25) -> dict[str, str]:
    ds_dir = root / dataset
    ds_dir.mkdir(parents=True, exist_ok=True)
    base = _base(ds_dir, n_train)
    manifest_path = Path(base["manifest_path"])
    manifest = read(manifest_path)
    if manifest["dataset"] != dataset:
        manifest["dataset"] = dataset
        evaluate.write_json(manifest_path, manifest)
        digest = file_sha256(manifest_path)
        from experiments.ravd import teacher
        for cache_key in ("teacher_global_cache", "teacher_view_cache"):
            arrays, meta = teacher.load_cache(base[cache_key])
            meta["dataset"] = dataset
            meta["split_manifest_sha256"] = digest
            teacher.save_cache(base[cache_key], arrays, meta)
    base["dataset"] = dataset
    base["student_backbone"] = jobs.EFFB0_BACKBONE
    base["input_resolution"] = jobs.EFFB0_RESOLUTION
    base["trainable_stages"] = 0
    weights_path = ds_dir / "efficientnet_b0_test.pth"
    if not weights_path.is_file():
        torch.save(models.efficientnet_b0(weights=None).state_dict(), weights_path)
    base["pretrained_state_path"] = str(weights_path)
    _tables(ds_dir, base)
    return {
        "manifest_path": base["manifest_path"],
        "teacher_global_cache": base["teacher_global_cache"],
        "teacher_view_cache": base["teacher_view_cache"],
        "formal_head_path": base["formal_head_path"],
        "image_root": base["image_root"],
        "pretrained_state_path": base["pretrained_state_path"],
        "region_targets_path": str(ds_dir / "crop.npz"),
    }


def _fake_calibrations(paths: dict[str, dict[str, str]], cal_dir: Path, run_out: str) -> None:
    cal_dir.mkdir(parents=True, exist_ok=True)
    for ds in ("cub", "aircraft"):
        base_cfg = jobs.calibration_base_config(ds, paths[ds], output_dir=run_out)
        scale_inputs = single_training._scale_inputs(base_cfg)
        target_sha = file_sha256(paths[ds]["region_targets_path"])
        image_ids = [[f"img_{b}_{i}" for i in range(12)] for b in range(8)]
        for method, ratio in (("region_uniform", 1.2), ("crop_replay", 0.8)):
            evaluate.write_json(jobs.calibration_file(cal_dir, ds, method), {
                "method": method,
                "kd_weight": 0.25,
                "seed": 17,
                "initial_state_sha256": "deadbeef" * 8,
                "image_ids": image_ids,
                "global_norms": [1.0] * 8,
                "auxiliary_norms": [1.0 / ratio] * 8,
                "ratio": ratio,
                "scale_inputs": scale_inputs,
                "target_sha256": target_sha,
            })


def test_chern_defaults_generate_40_validated_configs(tmp_path):
    cal_dir = tmp_path / "cal"
    cal_dir.mkdir()
    for ds in ("cub", "aircraft"):
        image_ids = [[f"img_{b}_{i}" for i in range(12)] for b in range(8)]
        scale_inputs = {
            "dataset": ds,
            "student_backbone": jobs.EFFB0_BACKBONE,
            "trainable_stages": 0,
            "input_resolution": jobs.EFFB0_RESOLUTION,
            "batch_size": 12,
            "recipe": "modern_ft",
        }
        for method, ratio in (("region_uniform", 1.5), ("crop_replay", 0.75)):
            evaluate.write_json(jobs.calibration_file(cal_dir, ds, method), {
                "method": method,
                "kd_weight": 0.25,
                "seed": 17,
                "initial_state_sha256": "abc123",
                "image_ids": image_ids,
                "ratio": ratio,
                "scale_inputs": scale_inputs,
                "target_sha256": f"sha_{ds}",
            })
    paths = jobs.load_dataset_paths(chern_defaults=True)
    out = tmp_path / "configs"
    manifest = jobs.generate(paths, cal_dir, out, runs_dir=str(tmp_path / "runs"))
    rows = jobs.load_jobs(manifest)
    assert len(rows) == 40
    assert {r["dataset"] for r in rows} == {"cub", "aircraft"}
    assert {(r["arm"], r["group"]) for r in rows} == {
        ("G_modern", "raw"),
        ("region_uniform", "val_recal"),
        ("crop_replay", "val_recal"),
        ("crop_replay", "crop_bn_batch"),
    }
    for row in rows:
        cfg = jobs.checked_config(manifest, row)
        assert cfg["student_backbone"] == "efficientnet_b0"
        assert cfg["input_resolution"] == 256
        assert cfg["trainable_stages"] == 0
        assert cfg["recipe"] == "modern_ft"
        assert cfg["val_bn_recal"] is True


def test_real_effb0_49_bn_crop_audit_both_modes():
    model = students.build_student(5, "efficientnet_b0", trainable_stages=0, freeze_bn=False)
    bns = [m for m in model.modules() if isinstance(m, torch.nn.modules.batchnorm._BatchNorm)]
    assert len(bns) == jobs.EFFB0_BN_LAYERS == 49

    from experiments.ravd import single_region
    views = torch.randn(2, 1, 3, 64, 64)
    crops = torch.randn(2, 9, 3, 64, 64)
    targets = torch.softmax(torch.randn(2, 9, 5), dim=-1)
    batch = {"views": views, "crop_views": crops, "region_targets": targets, "image_ids": ["a", "b"]}

    for mode, expect_train in (("batch_stats", True), ("frozen", False)):
        m = students.build_student(5, "efficientnet_b0", trainable_stages=0, freeze_bn=False)
        audit = smoke.EffB0CropAudit(expect_training=expect_train, expected_layers=49)
        audit.attach(m, crop_batch=18)
        m.train()
        out, loss = single_region.replay_loss(m, batch, crop_bn_mode=mode)
        assert torch.isfinite(loss)
        assert audit.forwards == 1
        assert audit.differences == []
        # Overview forward incremented num_batches_tracked by exactly 1; crop forward did not.
        for name, init in audit.initial_tracked.items():
            layer = dict(m.named_modules())[name]
            assert int(layer.num_batches_tracked) - init == 1


def test_g_modern_segmented_through_epoch_matches_uninterrupted(tmp_path):
    paths = {"cub": _make_effb0_dataset(tmp_path, "cub"), "aircraft": _make_effb0_dataset(tmp_path, "aircraft")}
    cal_dir = tmp_path / "cal"
    _fake_calibrations(paths, cal_dir, str(tmp_path / "runs"))
    manifest = jobs.generate(paths, cal_dir, tmp_path / "configs", runs_dir=str(tmp_path / "runs"))
    row = next(r for r in jobs.load_jobs(manifest) if r["dataset"] == "aircraft" and r["arm"] == "G_modern" and r["seed"] == 101)
    cfg = jobs.checked_config(manifest, row)

    uninterrupted_root = tmp_path / "uninterrupted"
    rec = train.run_training(cfg, run_root=uninterrupted_root, stop_after=2, device="cpu",
                             num_workers=0, student_factory=BNStudent)
    assert rec["status"] == "smoke_completed"
    seg_root = tmp_path / "segmented"
    for end in (1, 2):
        r = train.run_training(cfg, run_root=seg_root, through_epoch=end, device="cpu",
                               num_workers=0, student_factory=BNStudent)
        assert r["status"] == "in_progress"
    res = checks.compare_segmented(uninterrupted_root / "smoke_2" / cfg["run_name"], seg_root / cfg["run_name"])
    assert res["epochs"] == 2


def test_smoke_gate_and_prepare_inputs(tmp_path):
    paths = {"cub": _make_effb0_dataset(tmp_path, "cub"), "aircraft": _make_effb0_dataset(tmp_path, "aircraft")}
    cal_dir = tmp_path / "cal"
    _fake_calibrations(paths, cal_dir, str(tmp_path / "runs"))
    manifest = jobs.generate(paths, cal_dir, tmp_path / "configs", runs_dir=str(tmp_path / "runs"))

    work = tmp_path / "work"

    def local_segment(config_path, root, end, device, workers):
        cfg = read(config_path)
        rec = train.run_training(cfg, run_root=root, through_epoch=end, device=device,
                                 num_workers=workers, student_factory=BNStudent)
        assert rec["status"] == "in_progress"

    report = smoke.smoke(
        manifest, work, "cpu", workers=0, epochs=2,
        student_factory=BNStudent, expected_bn_layers=1, launch_segment=local_segment,
    )
    assert report["passed"] is True, report.get("error")
    assert set(report["arms"]) == {
        "G_modern/raw", "region_uniform/val_recal", "crop_replay/val_recal", "crop_replay/crop_bn_batch",
    }
    assert set(report["segmented"]) == {"G_modern/raw", "crop_replay/val_recal"}
    assert report["crop_bn_batch"]["differences"] == []
    assert report["crop_bn_frozen"]["differences"] == []

    rows = jobs.load_jobs(manifest)
    sched.prepare_inputs(manifest, work, rows)
    sched.verify_inputs(work, rows)


def test_summary_verifies_and_computes_contrasts(tmp_path, monkeypatch):
    monkeypatch.setattr(summary, "MODERN_EPOCHS", 2)
    paths = {"cub": _make_effb0_dataset(tmp_path, "cub", n_train=25),
             "aircraft": _make_effb0_dataset(tmp_path, "aircraft", n_train=25)}
    cal_dir = tmp_path / "cal"
    _fake_calibrations(paths, cal_dir, str(tmp_path / "runs"))
    manifest = jobs.generate(paths, cal_dir, tmp_path / "configs", runs_dir=str(tmp_path / "runs"))
    work = tmp_path / "work"
    work.mkdir()
    rows = jobs.load_jobs(manifest)
    sched.prepare_inputs(manifest, work, rows)

    # Patch train/summary to use 2 epochs + lightweight BNStudent so all 40 runs finish quickly.
    monkeypatch.setattr(students, "build_student", lambda num_classes, backbone, pretrained_state=None, **kw: BNStudent(num_classes, freeze_bn=kw.get("freeze_bn", True)))
    monkeypatch.setattr(jobs, "MODERN_EPOCHS", 2)
    monkeypatch.setattr(summary, "MODERN_EPOCHS", 2)
    # Build tiny 2-epoch configs for summary validation test without mutating schema check.
    for row in rows:
        cfg_path = work / "configs" / row["config"]
        cfg = read(cfg_path)
        cfg["epochs"] = 2
        cfg["lr_scheduler"]["T_max"] = 2
        evaluate.write_json(cfg_path, cfg)

    # Bypass 60-epoch recipe check just for the 2-epoch synthetic summary test.
    from experiments.ravd import single_flip
    monkeypatch.setattr(single_flip, "validate_recipe", lambda c, r: None)

    for row in rows:
        cfg = read(work / "configs" / row["config"])
        train.run_training(cfg, run_root=work / "runs", device="cpu", num_workers=0,
                           student_factory=BNStudent)
        checks.save_reproduction(work / "runs" / row["run_name"], cfg, "cpu", 0)

    result = summary.analyze(work, n_boot=200)
    assert result["passed"] is True, result["errors"]
    assert result["acceptance"] == {"selected": 40, "total": 40}
    assert set(result["contrasts"]) == {"cub", "aircraft"}
    md = summary.markdown(result)
    assert "E4 EfficientNet-B0 现代微调复现与 BN 验证结果" in md
    assert "40/40" in md
    assert "BN 漂移与第 60 轮轨迹汇总" in md
