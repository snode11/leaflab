"""Unit tests for the 10-job EfficientNet-B0 G_modern (val_recal) alignment pipeline."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

from analysis.ravd_replay import DATASETS, SEEDS, effb0_e4_jobs, effb0_gmodern_recal as mod
from experiments.ravd import evaluate, train
from experiments.ravd.train import config_sha256


def _fake_paths(root: Path) -> dict[str, dict[str, str]]:
    out = {}
    for ds in DATASETS:
        d = root / ds
        d.mkdir(parents=True, exist_ok=True)
        out[ds] = {
            "manifest_path": str(d / "manifest.json"),
            "teacher_global_cache": str(d / "global.npz"),
            "teacher_view_cache": str(d / "views.npz"),
            "formal_head_path": str(d / "formal.npz"),
            "image_root": str(d / "imgs"),
            "pretrained_state_path": str(root / "effb0.pth"),
            "region_targets_path": str(d / "crop.npz"),
        }
    return out


def _write_fake_run(run_dir: Path, cfg: dict, *, selected_epoch: int, raw_acc: float, recal_acc: float,
                    n_classes: int = 4, n_per_class: int = 5) -> None:
    run_dir.mkdir(parents=True, exist_ok=True)
    evaluate.write_json(run_dir / "config.json", cfg)
    history = []
    for epoch in range(1, cfg["epochs"] + 1):
        r_raw = raw_acc if epoch == selected_epoch else max(0.05, raw_acc - 0.1)
        r_rec = recal_acc if epoch == selected_epoch else max(0.05, recal_acc - 0.1)
        history.append({
            "epoch": epoch,
            "loss_components": {"total": 0.5},
            "val_metrics_raw": {"macro_recall": r_raw, "accuracy": r_raw, "nll": 0.9},
            "val_metrics": {"macro_recall": r_rec, "accuracy": r_rec, "nll": 0.8},
        })
    evaluate.write_json(run_dir / "history.json", history)
    evaluate.write_json(run_dir / "run_record.json", {
        "run_name": cfg["run_name"],
        "dataset": cfg["dataset"],
        "seed": cfg["seed"],
        "config_sha256": config_sha256(cfg),
        "selected_epoch": selected_epoch,
        "status": "completed",
    })
    labels = np.repeat(np.arange(n_classes, dtype=np.int64), n_per_class)
    image_ids = np.array([f"{cfg['dataset']}_{i:04d}" for i in range(len(labels))])

    def _preds(acc: float) -> dict:
        probs = np.full((len(labels), n_classes), 0.1 / (n_classes - 1), dtype=np.float32)
        n_ok = int(round(acc * len(labels)))
        for idx, y in enumerate(labels):
            if idx < n_ok:
                probs[idx, y] = 0.9
            else:
                wrong = (int(y) + 1) % n_classes
                probs[idx, wrong] = 0.9
                probs[idx, y] = 0.1 / (n_classes - 1)
        probs /= probs.sum(axis=1, keepdims=True)
        logits = np.log(probs).astype(np.float32)
        return {"image_ids": image_ids, "labels": labels, "s_over": logits, "pooled": logits, "fused_probs": probs}

    mode = cfg["selection_source"]
    evaluate.write_predictions(run_dir / "val_predictions_selected_raw.npz", _preds(raw_acc))
    evaluate.write_predictions(run_dir / "val_predictions_selected_recal.npz", _preds(recal_acc))
    evaluate.write_predictions(run_dir / "val_predictions_selected.npz",
                               _preds(recal_acc if mode == "recal" else raw_acc))


def test_generate_writes_10_valid_recal_configs_and_blocks_v4_dirs(tmp_path):
    paths = _fake_paths(tmp_path / "inputs")
    out_dir = tmp_path / "configs"
    manifest_path = mod.generate(paths, out_dir, runs_dir=str(tmp_path / "runs"))
    rows = mod.load_jobs(manifest_path)
    assert len(rows) == 10
    assert {r["dataset"] for r in rows} == set(DATASETS)
    assert {r["seed"] for r in rows} == set(SEEDS)
    for row in rows:
        cfg = mod.checked_config(manifest_path, row)
        assert cfg["method"] == "A"
        assert cfg["coef_a"] == 0
        assert cfg["val_bn_recal"] is True
        assert cfg["selection_source"] == "recal"
        assert cfg["student_backbone"] == "efficientnet_b0"
        assert cfg["input_resolution"] == 256
        assert cfg["epochs"] == 60

    with pytest.raises(ValueError, match="v4"):
        mod.generate(paths, tmp_path / "bad_out", runs_dir=str(tmp_path / "step4_main"))


def test_checked_config_rejects_raw_selection_tampering(tmp_path):
    paths = _fake_paths(tmp_path / "inputs")
    manifest_path = mod.generate(paths, tmp_path / "configs", runs_dir=str(tmp_path / "runs"))
    rows = mod.load_jobs(manifest_path)
    cfg_file = manifest_path.parent / rows[0]["config"]
    cfg = json.loads(cfg_file.read_bytes())
    cfg["selection_source"] = "raw"
    evaluate.write_json(cfg_file, cfg)
    with pytest.raises(ValueError):
        mod.checked_config(manifest_path, rows[0])


def test_summarize_standalone_and_aligned_with_effb0_e4(tmp_path):
    paths = _fake_paths(tmp_path / "inputs")
    work = tmp_path / "gmodern_work"
    manifest = mod.generate(paths, work / "configs", runs_dir=str(work / "runs"))
    for row in mod.load_jobs(manifest):
        cfg = mod.checked_config(manifest, row)
        _write_fake_run(work / "runs" / row["run_name"], cfg, selected_epoch=42, raw_acc=0.70, recal_acc=0.75)

    solo = mod.summarize(work, n_boot=200)
    assert solo["passed"] is True, solo["errors"]
    assert len(solo["jobs"]) == 10
    for ds in DATASETS:
        assert len(solo["contrasts"][ds]) == 1
        assert solo["contrasts"][ds]["G_modern/val_recal − G_modern/val_recal/raw"]["mean_pp"] == pytest.approx(5.0, abs=1e-6)
    assert "G_modern/val_recal − G_modern/val_recal/raw" in mod._render_report(solo)

    # Now build a synthetic 40-run EffB0 E4 reference directory and verify aligned contrasts.
    e4_work = tmp_path / "e4_work"
    cal_dir = tmp_path / "cal"
    cal_dir.mkdir()
    for ds in DATASETS:
        batches = [[f"{ds}_{b}_{i}" for i in range(12)] for b in range(8)]
        for method in ("region_uniform", "crop_replay"):
            evaluate.write_json(cal_dir / f"{ds}_e4_effb0_{method}.json", {
                "method": method,
                "seed": 17,
                "ratio": 2.0,
                "kd_weight": 0.25,
                "image_ids": batches,
                "initial_state_sha256": "b" * 64,
                "target_sha256": "c" * 64,
                "scale_inputs": {
                    "student_backbone": "efficientnet_b0",
                    "input_resolution": 256,
                    "trainable_stages": 0,
                    "recipe": "modern_ft",
                    "batch_size": 12,
                    "seed": 17,
                    "batches": 8,
                    "dataset": ds,
                    "base_config_sha256": "a" * 64,
                },
            })
    e4_manifest = effb0_e4_jobs.generate(paths, cal_dir, e4_work / "configs", runs_dir=str(e4_work / "runs"))
    for row in effb0_e4_jobs.load_jobs(e4_manifest):
        cfg = effb0_e4_jobs.checked_config(e4_manifest, row)
        acc = 0.85 if row["arm"] == "region_uniform" else 0.70
        _write_fake_run(e4_work / "runs" / row["run_name"], cfg, selected_epoch=35, raw_acc=acc, recal_acc=acc)

    aligned = mod.summarize(work, effb0_e4_work=e4_work, n_boot=200)
    assert aligned["passed"] is True, aligned["errors"]
    for ds in DATASETS:
        by_name = aligned["contrasts"][ds]
        assert by_name["region_uniform/val_recal − G_modern/val_recal"]["mean_pp"] == pytest.approx(10.0, abs=1e-6)
        assert by_name["G_modern/val_recal − G_modern/raw"]["mean_pp"] == pytest.approx(5.0, abs=1e-6)
    assert "region_uniform/val_recal − G_modern/val_recal" in mod._render_report(aligned)
