"""Unit tests for analysis_v1 preregistration, checkpoint freezing, unlock, and evaluate.py gate."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
from PIL import Image
import pytest
import torch

from analysis.ravd_replay import analysis_test as at
from experiments.ravd import evaluate, freeze, freeze_analysis as fa, train
from experiments.ravd.data.dataset import file_sha256
from tests.analysis.fixtures import TinyStudent


def _write_dataset(root: Path, dataset: str, n_classes: int = 3) -> tuple[Path, Path]:
    img_root = root / f"imgs_{dataset}"
    img_root.mkdir(parents=True, exist_ok=True)
    records = []
    idx = 0
    for split, per_class in (("train", 2), ("val", 2), ("test", 2)):
        for c in range(n_classes):
            for k in range(per_class):
                rel = f"{split}_{c}_{k}.png"
                Image.new("RGB", (32, 32), (c * 50, k * 40, 100)).save(img_root / rel)
                records.append({"image_id": f"{dataset}_{idx:04d}", "path": rel, "label": c, "split": split})
                idx += 1
    manifest_path = root / f"{dataset}_full.json"
    evaluate.write_json(manifest_path, {
        "schema": "ravd_split_manifest_v1",
        "dataset": dataset,
        "class_names": [f"c{i}" for i in range(n_classes)],
        "records": records,
    })
    return manifest_path, img_root


def _make_config(dataset: str, run_name: str, seed: int, manifest: Path, img_root: Path, out_dir: Path,
                 *, selection_source: str = "recal", backbone: str = "mobilenet_v3_large",
                 resolution: int | None = 352) -> dict:
    cfg = {
        "batch_size": 2,
        "epochs": 2,
        "lr_head": 1e-3,
        "lr_encoder": 1e-4,
        "weight_decay": 1e-4,
        "drop_last": True,
        "selection_metric": "macro_recall",
        "method": "A",
        "method_params": {"kd_weight": 0.25},
        "coef_a": 0,
        "coef_b": 0,
        "manifest_path": str(manifest),
        "teacher_global_cache": str(manifest.parent / f"{dataset}_glob.npz"),
        "teacher_view_cache": str(manifest.parent / f"{dataset}_views.npz"),
        "formal_head_path": str(manifest.parent / f"{dataset}_formal.npz"),
        "image_root": str(img_root),
        "pretrained_state_path": str(manifest.parent / "pretrained.pth"),
        "trainable_stages": 0,
        "dataset": dataset,
        "student_backbone": backbone,
        "seed": seed,
        "run_name": run_name,
        "output_dir": str(out_dir),
        "weight_table_path": None,
        "val_bn_recal": selection_source == "recal",
        "selection_source": selection_source,
    }
    if resolution is not None:
        cfg["input_resolution"] = resolution
    return train.validate_config(cfg)


def _write_completed_run(run_dir: Path, cfg: dict, *, num_classes: int = 3) -> Path:
    run_dir.mkdir(parents=True, exist_ok=True)
    evaluate.write_json(run_dir / "config.json", cfg)
    evaluate.write_json(run_dir / "run_record.json", {
        "run_name": cfg["run_name"],
        "dataset": cfg["dataset"],
        "seed": cfg["seed"],
        "config_sha256": train.config_sha256(cfg),
        "selected_epoch": 2,
        "status": "completed",
    })
    model = TinyStudent(num_classes=num_classes)
    ckpt = run_dir / "selected.pt"
    torch.save({"model_state_dict": model.state_dict(), "epoch": 2}, ckpt)
    return ckpt


def _setup_case(tmp_path: Path):
    cub_manifest, cub_imgs = _write_dataset(tmp_path, "cub")
    air_manifest, air_imgs = _write_dataset(tmp_path, "aircraft")
    runs_root = tmp_path / "runs"
    cfg_dir = tmp_path / "configs"
    cfg_dir.mkdir()

    v4_prereg = tmp_path / "prereg_v4.json"
    v4_prereg.write_text('{"placeholder": "v4"}\n', encoding="utf-8")

    spec_jobs = []
    run_dirs = {}
    cfgs = {}
    for ds, manifest, imgs in (("cub", cub_manifest, cub_imgs), ("aircraft", air_manifest, air_imgs)):
        for group, arm, sel in (
            ("modern_ft_mnv3l_mech", "region_uniform", "recal"),
            ("modern_ft_mnv3l_mech", "region_uniform_vfixed", "recal"),
            ("v4_confirmation", "replay_region_ret", "raw"),
            ("v4_confirmation", "crop_replay", "raw"),
        ):
            for seed in (101, 211):
                name = f"{group}_{ds}_{arm}_s{seed}"
                cfg = _make_config(ds, name, seed, manifest, imgs, runs_root, selection_source=sel)
                cfg_path = cfg_dir / f"{name}.json"
                evaluate.write_json(cfg_path, cfg)
                run_dir = runs_root / name
                _write_completed_run(run_dir, cfg)
                spec_jobs.append({"group": group, "arm": arm, "config": str(cfg_path)})
                run_dirs[name] = str(run_dir)
                cfgs[name] = cfg

    contrasts = [
        {
            "name": "p3_cub_vfixed",
            "pillar": "P3_mechanism_divergence",
            "tier": "primary",
            "dataset": "cub",
            "a_runs": ["modern_ft_mnv3l_mech_cub_region_uniform_s101", "modern_ft_mnv3l_mech_cub_region_uniform_s211"],
            "b_runs": ["modern_ft_mnv3l_mech_cub_region_uniform_vfixed_s101", "modern_ft_mnv3l_mech_cub_region_uniform_vfixed_s211"],
            "expected_direction": "positive",
            "confidence": 0.95,
            "min_effect_pp": None,
        },
        {
            "name": "p3_interaction_vfixed",
            "pillar": "P3_mechanism_divergence",
            "tier": "interaction",
            "dataset": "aircraft_minus_cub",
            "aircraft_a_runs": ["modern_ft_mnv3l_mech_aircraft_region_uniform_s101", "modern_ft_mnv3l_mech_aircraft_region_uniform_s211"],
            "aircraft_b_runs": ["modern_ft_mnv3l_mech_aircraft_region_uniform_vfixed_s101", "modern_ft_mnv3l_mech_aircraft_region_uniform_vfixed_s211"],
            "cub_a_runs": ["modern_ft_mnv3l_mech_cub_region_uniform_s101", "modern_ft_mnv3l_mech_cub_region_uniform_s211"],
            "cub_b_runs": ["modern_ft_mnv3l_mech_cub_region_uniform_vfixed_s101", "modern_ft_mnv3l_mech_cub_region_uniform_vfixed_s211"],
            "expected_direction": "negative",
            "confidence": 0.95,
            "min_effect_pp": None,
        },
        {
            "name": "v4_cub_h1",
            "pillar": "V4_confirmation",
            "tier": "reported",
            "dataset": "cub",
            "a_runs": ["v4_confirmation_cub_replay_region_ret_s101", "v4_confirmation_cub_replay_region_ret_s211"],
            "b_runs": ["v4_confirmation_cub_crop_replay_s101", "v4_confirmation_cub_crop_replay_s211"],
            "expected_direction": "positive",
            "confidence": 0.975,
            "min_effect_pp": 0.5,
        },
    ]

    prereg_spec = tmp_path / "prereg_spec.json"
    evaluate.write_json(prereg_spec, {
        "label": "analysis_v1",
        "manifests": {"cub": str(cub_manifest), "aircraft": str(air_manifest)},
        "run_roots": [str(runs_root)],
        "jobs": spec_jobs,
        "contrasts": contrasts,
        "v4_inclusion": {
            "included": True,
            "v4_preregistration": str(v4_prereg),
            "note": "Include preregistered v4 test comparisons to avoid post-validation selection bias.",
        },
    })
    return {
        "root": tmp_path,
        "runs_root": runs_root,
        "prereg_spec": prereg_spec,
        "run_dirs": run_dirs,
        "cfgs": cfgs,
        "manifests": {"cub": cub_manifest, "aircraft": air_manifest},
        "imgs": {"cub": cub_imgs, "aircraft": air_imgs},
    }


def test_full_analysis_v1_lifecycle_and_test_evaluation(tmp_path, capsys):
    case = _setup_case(tmp_path)
    prereg_out = tmp_path / "prereg_analysis_v1.json"
    frozen_out = tmp_path / "frozen_analysis_v1.json"
    unlock_out = tmp_path / "TEST_UNLOCK"

    assert fa.main(["preregister", "--spec", str(case["prereg_spec"]), "--out", str(prereg_out)]) == 0
    prereg_digest = capsys.readouterr().out.strip()
    assert prereg_digest == file_sha256(prereg_out)
    prereg_record, _ = fa.load_preregistration(prereg_out)
    assert "analysis/ravd_replay/analysis_test.py" in prereg_record["analysis_code"]["files"]

    assert fa.main(["verify", "--preregistration", str(prereg_out)]) == 0
    rep = json.loads(capsys.readouterr().out)
    assert rep == {"ok": True, "digest": prereg_digest, "code_mismatch": [], "stats_match": True}

    build_spec = tmp_path / "build_spec.json"
    evaluate.write_json(build_spec, {
        "label": "analysis_v1",
        "preregistration": str(prereg_out),
        "run_dirs": case["run_dirs"],
    })
    assert fa.main(["build", "--spec", str(build_spec), "--out", str(frozen_out)]) == 0
    frozen_digest = capsys.readouterr().out.strip()
    assert frozen_digest == file_sha256(frozen_out)
    assert freeze.verify_frozen(frozen_out)["ok"] is True

    assert fa.main(["unlock", "--frozen", str(frozen_out), "--out", str(unlock_out)]) == 0
    assert capsys.readouterr().out.strip() == frozen_digest

    # Evaluate one preregistered checkpoint on the sealed test split through evaluate.py.
    run_name = "modern_ft_mnv3l_mech_cub_region_uniform_s101"
    cfg = case["cfgs"][run_name]
    ckpt = Path(case["run_dirs"][run_name]) / "selected.pt"
    metrics = evaluate.evaluate_checkpoint(
        cfg, ckpt, "test",
        frozen_config_path=frozen_out,
        unlock_path=unlock_out,
        device="cpu",
        num_workers=0,
        student_factory=lambda num_classes, **_: TinyStudent(num_classes=num_classes),
        preregistration=prereg_out,
        test_manifest=case["manifests"]["cub"],
        test_image_root=case["imgs"]["cub"],
    )
    assert metrics["frozen_config_sha256"] == frozen_digest
    assert metrics["preregistration_sha256"] == prereg_digest
    assert metrics["checkpoint_sha256"] == file_sha256(ckpt)
    assert (Path(case["run_dirs"][run_name]) / "test_predictions_selected.npz").is_file()
    assert (Path(case["run_dirs"][run_name]) / "test_metrics_selected.json").is_file()


def test_preregister_refuses_existing_test_outputs(tmp_path):
    case = _setup_case(tmp_path)
    leak = case["runs_root"] / "modern_ft_mnv3l_mech_cub_region_uniform_s101" / "test_metrics_selected.json"
    leak.write_text("{}\n", encoding="utf-8")
    with pytest.raises(ValueError, match="test output already exists"):
        fa.build_preregistration(case["prereg_spec"], tmp_path / "prereg.json")


def test_build_refuses_missing_job_symlink_or_uncompleted_run(tmp_path):
    case = _setup_case(tmp_path)
    prereg_out = tmp_path / "prereg.json"
    fa.build_preregistration(case["prereg_spec"], prereg_out)

    # Missing a job -> refused (no cherry-picking).
    incomplete_dirs = dict(case["run_dirs"])
    dropped = incomplete_dirs.pop("v4_confirmation_cub_crop_replay_s211")
    spec = tmp_path / "build_missing.json"
    evaluate.write_json(spec, {"label": "analysis_v1", "preregistration": str(prereg_out), "run_dirs": incomplete_dirs})
    with pytest.raises(ValueError, match="must match all preregistered jobs"):
        fa.build_frozen(spec, tmp_path / "f1.json")

    # Symlink selected.pt -> refused.
    target_dir = Path(dropped)
    real_ckpt = target_dir / "real.pt"
    (target_dir / "selected.pt").rename(real_ckpt)
    (target_dir / "selected.pt").symlink_to(real_ckpt)
    spec_sym = tmp_path / "build_sym.json"
    evaluate.write_json(spec_sym, {"label": "analysis_v1", "preregistration": str(prereg_out), "run_dirs": case["run_dirs"]})
    with pytest.raises(ValueError, match="non-symlink"):
        fa.build_frozen(spec_sym, tmp_path / "f2.json")


def test_evaluate_denies_tampered_unlock_checkpoint_manifest_or_code(tmp_path, monkeypatch):
    case = _setup_case(tmp_path)
    prereg_out = tmp_path / "prereg.json"
    frozen_out = tmp_path / "frozen.json"
    unlock_out = tmp_path / "TEST_UNLOCK"
    fa.build_preregistration(case["prereg_spec"], prereg_out)
    build_spec = tmp_path / "build_spec.json"
    evaluate.write_json(build_spec, {"label": "analysis_v1", "preregistration": str(prereg_out), "run_dirs": case["run_dirs"]})
    fa.build_frozen(build_spec, frozen_out)
    fa.write_unlock(frozen_out, unlock_out)

    run_name = "modern_ft_mnv3l_mech_cub_region_uniform_s101"
    cfg = case["cfgs"][run_name]
    ckpt = Path(case["run_dirs"][run_name]) / "selected.pt"

    # Wrong unlock token -> denied.
    bad_unlock = tmp_path / "BAD_UNLOCK"
    bad_unlock.write_text("0" * 64 + "\n", encoding="ascii")
    with pytest.raises(PermissionError, match="does not match"):
        evaluate.evaluate_checkpoint(cfg, ckpt, "test", frozen_out, bad_unlock, device="cpu", num_workers=0)

    # Wrong checkpoint name (last.pt) -> denied.
    last_ckpt = ckpt.with_name("last.pt")
    last_ckpt.write_bytes(ckpt.read_bytes())
    with pytest.raises(PermissionError, match="selected.pt"):
        evaluate.evaluate_checkpoint(cfg, last_ckpt, "test", frozen_out, unlock_out, device="cpu", num_workers=0)

    # Code changed since preregistration -> denied.
    monkeypatch.setattr(fa, "verify_code", lambda reg: {"ok": False, "code_mismatch": ["evaluate.py"], "stats_match": True})
    with pytest.raises(PermissionError, match="code SHA256 mismatch"):
        evaluate.evaluate_checkpoint(cfg, ckpt, "test", frozen_out, unlock_out, device="cpu", num_workers=0)


def test_interpret_contrast_decision_rules():
    pos = {"expected_direction": "positive", "min_effect_pp": 0.5}
    assert fa.interpret_contrast(pos, 0.6, 0.1, 1.1) == "confirmed"
    assert fa.interpret_contrast(pos, 0.4, 0.1, 0.7) == "inconclusive"
    assert fa.interpret_contrast(pos, -0.5, -1.0, -0.1) == "opposite"

    neg = {"expected_direction": "negative", "min_effect_pp": None}
    assert fa.interpret_contrast(neg, -1.3, -2.2, -0.4) == "confirmed"
    assert fa.interpret_contrast(neg, 0.5, -0.2, 1.2) == "inconclusive"
    assert fa.interpret_contrast(neg, 1.5, 0.5, 2.5) == "opposite"

    two = {"expected_direction": "two_sided", "min_effect_pp": None}
    assert fa.interpret_contrast(two, 1.0, 0.1, 1.9) == "confirmed"
    assert fa.interpret_contrast(two, -1.0, -1.9, -0.1) == "confirmed"
    assert fa.interpret_contrast(two, 0.2, -0.5, 0.9) == "inconclusive"


def test_analysis_test_evaluate_all_confirm_confidence_and_tamper_checks(tmp_path):
    case = _setup_case(tmp_path)
    prereg_out = tmp_path / "prereg.json"
    frozen_out = tmp_path / "frozen.json"
    unlock_out = tmp_path / "TEST_UNLOCK"
    fa.build_preregistration(case["prereg_spec"], prereg_out)
    build_spec = tmp_path / "build_spec.json"
    evaluate.write_json(build_spec, {"label": "analysis_v1", "preregistration": str(prereg_out), "run_dirs": case["run_dirs"]})
    fa.build_frozen(build_spec, frozen_out)
    fa.write_unlock(frozen_out, unlock_out)

    run_dirs = {k: Path(v) for k, v in case["run_dirs"].items()}
    eval_metrics = at.evaluate_all(
        frozen_out, unlock_out, run_dirs,
        case["manifests"], case["imgs"],
        prereg_path=prereg_out, device="cpu", num_workers=0,
        student_factory=lambda num_classes, **_: TinyStudent(num_classes=num_classes),
    )
    assert len(eval_metrics) == len(run_dirs)

    report = at.confirm(frozen_out, unlock_out, run_dirs, prereg_path=prereg_out, n_boot=300)
    assert report["schema"] == at.REPORT_SCHEMA
    assert report["split"] == "test"
    by_name = {c["name"]: c for c in report["contrasts"]}
    assert set(by_name) == {"p3_cub_vfixed", "p3_interaction_vfixed", "v4_cub_h1"}
    assert by_name["p3_cub_vfixed"]["confidence"] == 0.95
    assert by_name["v4_cub_h1"]["confidence"] == 0.975
    assert by_name["p3_interaction_vfixed"]["flips"] is None
    assert by_name["p3_cub_vfixed"]["flips"] is not None
    for item in report["contrasts"]:
        assert item["verdict"] in ("confirmed", "opposite", "inconclusive")
        assert item["verdict"] == fa.interpret_contrast(
            {"expected_direction": item["expected_direction"], "min_effect_pp": item["min_effect_pp"]},
            item["mean_pp"], item["interval_pp"][0], item["interval_pp"][1],
        )
    md = at.render_markdown(report)
    assert "## P3_mechanism_divergence" in md
    assert "## V4_confirmation" in md
    assert "97.5%" in md and "95.0%" in md

    # Verify confidence actually drives the quantile width (not hardcoded to 0.95).
    draws = np.linspace(-10.0, 10.0, 1001)
    lo_80, hi_80 = at._interval_for_confidence(draws, 0.80)
    lo_975, hi_975 = at._interval_for_confidence(draws, 0.975)
    assert lo_975 < lo_80 and hi_975 > hi_80
    assert lo_80 == pytest.approx(-8.0, abs=1e-6)
    assert lo_975 == pytest.approx(-9.75, abs=1e-6)

    # Tampering checkpoint_sha256 in test_metrics_selected.json -> refused by confirm.
    target = run_dirs["modern_ft_mnv3l_mech_cub_region_uniform_s101"] / "test_metrics_selected.json"
    orig = target.read_bytes()
    tampered = json.loads(orig)
    tampered["checkpoint_sha256"] = "0" * 64
    evaluate.write_json(target, tampered)
    with pytest.raises(ValueError, match="checkpoint_sha256 mismatch"):
        at.confirm(frozen_out, unlock_out, run_dirs, prereg_path=prereg_out, n_boot=50)
    target.write_bytes(orig)

    # Tampering image_ids in test_predictions_selected.npz -> refused by confirm.
    pred_path = run_dirs["modern_ft_mnv3l_mech_cub_region_uniform_s101"] / "test_predictions_selected.npz"
    with np.load(pred_path, allow_pickle=False) as arr:
        bad = {k: arr[k].copy() for k in arr.files}
    bad["image_ids"] = np.array([f"tampered_{i}" for i in range(len(bad["image_ids"]))])
    evaluate.write_predictions(pred_path, bad)
    with pytest.raises(ValueError, match="test_ids_sha256|image_ids digest"):
        at.confirm(frozen_out, unlock_out, run_dirs, prereg_path=prereg_out, n_boot=50)
