"""Focused tests for MNv3-L E4 mechanism controls (vfixed, donor, region_sdd, G_modern)."""
from __future__ import annotations

from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
import json
import multiprocessing as mp
from pathlib import Path
import subprocess
import sys

import numpy as np
import pytest
import torch

from analysis.ravd_replay import (
    bnfix_checks as checks,
    e4_mech_jobs as jobs,
    e4_mech_schedule as sched,
    e4_mech_smoke as smoke,
    e4_mech_summary as summary,
)
from analysis.ravd_replay.bn_diagnostic import load_state, read
from analysis.ravd_replay.bn_schedule import Journal
from experiments.ravd import (
    evaluate,
    perms,
    single_flip as flip,
    single_region,
    single_targets,
    single_training,
    students,
    teacher,
    train,
)
from experiments.ravd.data.dataset import file_sha256
from tests.ravd.test_replay_version_c import BNStudent, _base
from tests.ravd.test_single_diag_training import _tables


def _make_dataset(root: Path, dataset: str, n_train: int = 100) -> dict[str, str]:
    """Create a minimal sealed development dataset with crop.npz, crop_donor.npz, and MNv3-L config."""
    ds_dir = root / dataset
    ds_dir.mkdir(parents=True, exist_ok=True)
    base = _base(ds_dir, n_train)
    manifest_path = Path(base["manifest_path"])
    manifest = read(manifest_path)
    if manifest["dataset"] != dataset:
        manifest["dataset"] = dataset
        evaluate.write_json(manifest_path, manifest)
        digest = file_sha256(manifest_path)
        for cache_key in ("teacher_global_cache", "teacher_view_cache"):
            arrays, meta = teacher.load_cache(base[cache_key])
            meta["dataset"] = dataset
            meta["split_manifest_sha256"] = digest
            teacher.save_cache(base[cache_key], arrays, meta)
    base["dataset"] = dataset
    base["student_backbone"] = "mobilenet_v3_large"
    base["input_resolution"] = 352
    base["trainable_stages"] = 0
    _tables(ds_dir, base)
    # Give synthetic oof/formal logits a positive true-class signal so lofo_local_temperatures converges cleanly,
    # include train_views.json in teacher_report.json, and build crop.npz + crop_donor.npz via single_targets.
    rows = [r for r in read(manifest_path)["records"] if r["split"] == "train"]
    rng = np.random.default_rng(19 if dataset == "aircraft" else 23)
    labels = np.array([r["label"] for r in rows])
    folds = np.array([r["fold"] for r in rows])
    ids = np.array([r["image_id"] for r in rows])
    n_classes = len(read(manifest_path)["class_names"])
    logits = rng.normal(scale=0.6, size=(len(rows), 10, n_classes))
    logits[np.arange(len(rows)), :, labels] += 1.5
    tau_by_fold = np.array([0.8, 1.1, 1.3, 0.9, 1.2])
    np.savez(ds_dir / "oof_view_logits.npz", image_ids=ids, folds=folds,
             tau_per_image=tau_by_fold[folds], logits=logits * 0.9)
    np.savez(ds_dir / "formal_view_logits.npz", image_ids=ids, logits=logits)
    tv_json = Path(base["teacher_view_cache"]).with_suffix(".json")
    if tv_json.resolve() != (ds_dir / "train_views.json").resolve():
        (ds_dir / "train_views.json").write_bytes(tv_json.read_bytes())
    report_path = ds_dir / "teacher_report.json"
    report = read(report_path)
    for name in ("train_views.json", "oof_view_logits.npz", "formal_view_logits.npz"):
        report["artifact_sha256"][name] = file_sha256(ds_dir / name)
    evaluate.write_json(report_path, report)
    (ds_dir / "crop.npz").unlink()
    single_targets.crop_targets(manifest_path, ds_dir, ds_dir / "crop.npz")
    donor_path = ds_dir / f"{dataset}_crop_donor.npz"
    single_targets.crop_donor_targets(manifest_path, ds_dir, donor_path)
    return {
        "manifest_path": base["manifest_path"],
        "teacher_global_cache": base["teacher_global_cache"],
        "teacher_view_cache": base["teacher_view_cache"],
        "formal_head_path": base["formal_head_path"],
        "image_root": base["image_root"],
        "pretrained_state_path": base["pretrained_state_path"],
        "region_targets_path": str(ds_dir / "crop.npz"),
        "donor_region_targets_path": str(donor_path),
        "region_uniform_scale_path": str(ds_dir / f"{dataset}_e4_region_uniform.json"),
    }


def _build_bn_student(num_classes, backbone, pretrained_state=None, **kw):
    return BNStudent(num_classes, freeze_bn=kw.get("freeze_bn", True))


def _calibrate_pair(paths: dict[str, dict[str, str]], cal_dir: Path, run_out: str, monkeypatch) -> None:
    """Run real modern_ft calibrations for region_uniform and region_sdd using BNStudent."""
    monkeypatch.setattr(students, "build_student", _build_bn_student)
    cal_dir.mkdir(parents=True, exist_ok=True)
    for ds in ("cub", "aircraft"):
        base_cfg = jobs.calibration_base_config(ds, paths[ds], output_dir=run_out)
        base_path = cal_dir / f"{ds}_base_s17.json"
        evaluate.write_json(base_path, base_cfg)
        single_training.calibrate(
            base_path, "region_uniform", Path(paths[ds]["region_targets_path"]),
            Path(paths[ds]["region_uniform_scale_path"]), "cpu", 0,
        )
        single_training.calibrate(
            base_path, "region_sdd", Path(paths[ds]["region_targets_path"]),
            jobs.calibration_file(cal_dir, ds, "region_sdd"), "cpu", 0,
        )


def test_default_region_uniform_bitwise_identical_to_7702e37(tmp_path):
    """Default modern_ft region_uniform val_recal must be byte-exact against commit 7702e37."""
    ds_paths = _make_dataset(tmp_path, "aircraft", n_train=25)
    # Build a small synthetic MobileNetV3-Large pretrained state_dict so both 7702e37 and HEAD use real build_student.
    from torchvision import models
    weights_path = tmp_path / "mnv3l_test.pth"
    torch.save(models.mobilenet_v3_large(weights=None).state_dict(), weights_path)
    ds_paths["pretrained_state_path"] = str(weights_path)

    base_cfg = jobs.calibration_base_config("aircraft", ds_paths, output_dir=str(tmp_path / "runs"))
    scale_inputs = single_training._scale_inputs(base_cfg)
    evaluate.write_json(Path(ds_paths["region_uniform_scale_path"]), {
        "method": "region_uniform",
        "kd_weight": 0.25,
        "seed": 17,
        "initial_state_sha256": "0" * 64,
        "image_ids": [[f"id_{b}_{i}" for i in range(12)] for b in range(8)],
        "ratio": 1.0,
        "scale_inputs": scale_inputs,
        "target_sha256": file_sha256(ds_paths["region_targets_path"]),
    })

    ru_job = jobs.MechJob("aircraft", "region_uniform", "region_uniform", "val_recal", 101)
    cfg = jobs.config_for(
        ru_job, ds_paths, {"region_uniform": {"aircraft": 1.0}, "region_sdd": {"aircraft": 1.0}},
        tmp_path, str(tmp_path / "runs"),
    )
    cfg["run_name"] = "bnfix_val_recal_aircraft_dinov2_mnv3l_region_uniform_s101"
    cfg["crop_bn_mode"] = "frozen"
    cfg_path = tmp_path / "ru_cfg.json"
    evaluate.write_json(cfg_path, cfg)

    repo_root = Path(__file__).resolve().parents[2]
    code_7702 = smoke._extract_git_commit(repo_root, smoke.BASELINE_COMMIT, tmp_path / "git_7702")

    def run_in(code_dir: Path, run_root: Path) -> Path:
        script = (
            "import json, pathlib; "
            "from experiments.ravd import bn_recal, students, train; "
            "cfg = json.loads(pathlib.Path(%r).read_text()); "
            "bn_recal.development_images(cfg, 'val'); "
            "rec = train.run_training(cfg, run_root=pathlib.Path(%r), stop_after=2, "
            "device='cpu', num_workers=0, student_factory=students.build_student); "
            "assert rec['status'] == 'smoke_completed' and rec['stopped_epoch'] == 2, rec"
        ) % (str(cfg_path), str(run_root))
        subprocess.run(
            [sys.executable, "-c", script],
            check=True,
            cwd=str(code_dir),
            env={"PATH": "", "PYTHONPATH": str(code_dir), "PYTHONDONTWRITEBYTECODE": "1"},
        )
        return run_root / "smoke_2" / cfg["run_name"]

    # The two interpreters share only immutable inputs and write to separate run roots.
    with ThreadPoolExecutor(max_workers=2) as pool:
        old = pool.submit(run_in, code_7702, tmp_path / "old_run")
        new = pool.submit(run_in, repo_root, tmp_path / "new_run")
        old_dir, new_dir = old.result(), new.result()

    old_hist, new_hist = read(old_dir / "history.json"), read(new_dir / "history.json")
    checks.check_history(old_hist, 2)
    checks.check_history(new_hist, 2)
    for a, b in zip(old_hist, new_hist):
        for field in ("loss_components", "val_metrics_raw", "val_metrics"):
            checks.check_numbers(a[field], b[field], f"epoch {a['epoch']} {field}")
    old_ep, old_state = load_state(old_dir / "last.pt")
    new_ep, new_state = load_state(new_dir / "last.pt")
    assert old_ep == new_ep == 2
    checks.check_states(old_state, new_state, "epoch2_state_dict")


def test_vfixed_permutation_properties(tmp_path):
    """vfixed preserves each image's 9-target multiset via a fixed-point-free 9-cycle (SALT_VFIXED)."""
    ds_paths = _make_dataset(tmp_path, "aircraft", n_train=25)
    base_cfg = jobs.calibration_base_config("aircraft", ds_paths, output_dir=str(tmp_path / "runs"))
    evaluate.write_json(Path(ds_paths["region_uniform_scale_path"]), {
        "method": "region_uniform",
        "kd_weight": 0.25,
        "seed": 17,
        "initial_state_sha256": "0" * 64,
        "image_ids": [[f"id_{b}_{i}" for i in range(12)] for b in range(8)],
        "ratio": 1.2,
        "scale_inputs": single_training._scale_inputs(base_cfg),
        "target_sha256": file_sha256(ds_paths["region_targets_path"]),
    })
    job = jobs.MechJob("aircraft", "region_uniform_vfixed", "region_uniform_vfixed", "val_recal", 101)
    cfg = jobs.config_for(
        job, ds_paths, {"region_uniform": {"aircraft": 1.2}, "region_sdd": {"aircraft": 1.0}},
        tmp_path, str(tmp_path / "runs"),
    )
    single_training.check_calibrations(cfg)
    res = smoke._verify_vfixed_targets(cfg)
    assert res == {"n_train": 25, "all_deranged_nine_cycles": True, "multiset_preserved": True}


def test_donor_table_same_class_other_fold_and_loader_validation(tmp_path):
    """Donor table chooses same-class, different-fold donors deterministically with zero failures."""
    ds_paths = _make_dataset(tmp_path, "aircraft", n_train=25)
    base_cfg = jobs.calibration_base_config("aircraft", ds_paths, output_dir=str(tmp_path / "runs"))
    evaluate.write_json(Path(ds_paths["region_uniform_scale_path"]), {
        "method": "region_uniform",
        "kd_weight": 0.25,
        "seed": 17,
        "initial_state_sha256": "0" * 64,
        "image_ids": [[f"id_{b}_{i}" for i in range(12)] for b in range(8)],
        "ratio": 1.2,
        "scale_inputs": single_training._scale_inputs(base_cfg),
        "target_sha256": file_sha256(ds_paths["region_targets_path"]),
    })
    job = jobs.MechJob("aircraft", "region_uniform_donor", "region_uniform_donor", "val_recal", 101)
    cfg = jobs.config_for(
        job, ds_paths, {"region_uniform": {"aircraft": 1.2}, "region_sdd": {"aircraft": 1.0}},
        tmp_path, str(tmp_path / "runs"),
    )
    single_training.check_calibrations(cfg)
    res = smoke._verify_donor_targets(cfg)
    assert res == {"n_train": 25, "same_class_all": True, "other_fold_all": True, "donor_match_failures": 0}
    data = single_training.SingleImageTrainingData(cfg)
    with np.load(cfg["control_targets_path"], allow_pickle=False) as table:
        assert torch.equal(data.targets, torch.from_numpy(table["region_targets"]))

    # Tampering with donor_rows must be rejected by SingleImageTrainingData.
    tampered = tmp_path / "tampered_donor.npz"
    with np.load(cfg["control_targets_path"], allow_pickle=False) as table:
        arrays = dict(table)
    arrays["donor_rows"] = np.roll(arrays["donor_rows"], 1)
    np.savez(tampered, **arrays)
    with pytest.raises(ValueError, match="differ"):
        single_training.SingleImageTrainingData({**cfg, "control_targets_path": str(tampered)})


@pytest.mark.parametrize("arm", ("region_uniform_vfixed", "region_uniform_donor"))
def test_flip_rule_preserves_physical_region_target_pair(tmp_path, arm):
    """After horizontal flip, every box receives the exact same target as the same physical region unflipped."""
    ds_paths = _make_dataset(tmp_path, "aircraft", n_train=25)
    base_cfg = jobs.calibration_base_config("aircraft", ds_paths, output_dir=str(tmp_path / "runs"))
    evaluate.write_json(Path(ds_paths["region_uniform_scale_path"]), {
        "method": "region_uniform",
        "kd_weight": 0.25,
        "seed": 17,
        "initial_state_sha256": "0" * 64,
        "image_ids": [[f"id_{b}_{i}" for i in range(12)] for b in range(8)],
        "ratio": 1.0,
        "scale_inputs": single_training._scale_inputs(base_cfg),
        "target_sha256": file_sha256(ds_paths["region_targets_path"]),
    })
    job = jobs.MechJob("aircraft", arm, arm, "val_recal", 101)
    cfg = jobs.config_for(
        job, ds_paths, {"region_uniform": {"aircraft": 1.0}, "region_sdd": {"aircraft": 1.0}},
        tmp_path, str(tmp_path / "runs"),
    )
    raw_data = single_training.SingleImageTrainingData(cfg)
    strong_data = flip.training_data(cfg, raw_data)
    with np.load(cfg["region_targets_path"], allow_pickle=False) as orig_table:
        orig_targets = torch.from_numpy(orig_table["region_targets"].astype(np.float32, copy=False))

    checked_flipped = 0
    differs_from_flip_then_permute = False
    for idx in range(len(raw_data)):
        unflipped = raw_data[idx]
        mirrored = flip.mirror_sample(unflipped)
        # Also verify StrongRecipeData returns the exact mirrored sample when flipped() is True.
        if flip.flipped(cfg["seed"], strong_data.epoch, unflipped["image_id"]):
            checked_flipped += 1
            got = strong_data[idx]
            assert torch.equal(got["region_boxes"], mirrored["region_boxes"])
            assert torch.equal(got["region_targets"], mirrored["region_targets"])

        boxes_u = unflipped["region_boxes"]
        boxes_f = mirrored["region_boxes"]
        targets_u = unflipped["region_targets"]
        targets_f = mirrored["region_targets"]
        for j in range(9):
            l, t, r, b = boxes_u[j].tolist()
            expected_box = torch.tensor([1.0 - r, t, 1.0 - l, b], dtype=boxes_f.dtype)
            matches = [s for s in range(9) if torch.allclose(boxes_f[s], expected_box, atol=1e-6)]
            assert len(matches) == 1
            s = matches[0]
            assert s == flip.CROP_PERMUTATION[j]
            assert torch.equal(targets_f[s], targets_u[j])

        if arm == "region_uniform_vfixed":
            # Confirm we did NOT apply flip-first-then-permute.
            m = torch.as_tensor(perms.nine_cycle(unflipped["image_id"], perms.SALT_VFIXED), dtype=torch.long)
            flip_then_perm = orig_targets[idx][list(flip.CROP_PERMUTATION)][m]
            if not torch.equal(targets_f, flip_then_perm):
                differs_from_flip_then_permute = True

    assert checked_flipped > 0
    if arm == "region_uniform_vfixed":
        assert differs_from_flip_then_permute

    # Confirm auxiliary_loss consumes batch["region_targets"] directly without re-permuting.
    model = BNStudent(raw_data.num_classes, freeze_bn=False).float()
    s0 = flip.mirror_sample(raw_data[0])
    batch = {
        "views": s0["views"].unsqueeze(0),
        "region_boxes": s0["region_boxes"].unsqueeze(0),
        "region_targets": s0["region_targets"].unsqueeze(0),
        "image_ids": [s0["image_id"]],
    }
    _, loss_arm = single_region.auxiliary_loss(model, batch, arm)
    _, loss_ru = single_region.auxiliary_loss(model, batch, "region_uniform")
    assert torch.equal(loss_arm, loss_ru)


def test_generator_40_configs_differ_from_e4_only_in_agreed_fields(tmp_path):
    """The 40 generated configs match original E4 configs on every field except the agreed overrides."""
    cal_dir = tmp_path / "cal"
    cal_dir.mkdir()
    ru_dir = tmp_path / "ru_cal"
    ru_dir.mkdir()
    for ds in ("cub", "aircraft"):
        image_ids = [[f"img_{b}_{i}" for i in range(12)] for b in range(8)]
        scale_inputs = {
            "dataset": ds,
            "student_backbone": "mobilenet_v3_large",
            "trainable_stages": 0,
            "input_resolution": 352,
            "batch_size": 12,
            "recipe": "modern_ft",
        }
        evaluate.write_json(ru_dir / f"{ds}_e4_region_uniform.json", {
            "method": "region_uniform",
            "kd_weight": 0.25,
            "seed": 17,
            "initial_state_sha256": "abc123",
            "image_ids": image_ids,
            "ratio": 1.6,
            "scale_inputs": scale_inputs,
            "target_sha256": f"sha_{ds}",
        })
        evaluate.write_json(jobs.calibration_file(cal_dir, ds, "region_sdd"), {
            "method": "region_sdd",
            "kd_weight": 0.25,
            "seed": 17,
            "initial_state_sha256": "abc123",
            "image_ids": image_ids,
            "ratio": 2.4,
            "scale_inputs": scale_inputs,
            "target_sha256": f"sha_{ds}",
        })

    paths = jobs.load_dataset_paths(chern_defaults=True, ru_cal_dir=ru_dir)
    out = tmp_path / "configs"
    manifest = jobs.generate(paths, cal_dir, out, runs_dir=str(tmp_path / "runs"))
    rows = jobs.load_jobs(manifest)
    assert len(rows) == 40
    assert {r["arm"] for r in rows} == {"region_uniform_vfixed", "region_uniform_donor", "region_sdd", "G_modern"}

    agreed_diff = {
        "G_modern": {"run_name", "output_dir", "val_bn_recal", "selection_source"},
        "region_uniform_vfixed": {"run_name", "output_dir", "method", "val_bn_recal", "selection_source"},
        "region_uniform_donor": {"run_name", "output_dir", "method", "control_targets_path", "val_bn_recal", "selection_source"},
        "region_sdd": {"run_name", "output_dir", "method", "coef_a", "gradient_scale_path", "val_bn_recal", "selection_source"},
    }
    for row in rows:
        cfg = jobs.checked_config(manifest, row)
        ds, seed, arm = row["dataset"], row["seed"], row["arm"]
        ds_p = paths[ds]
        # Construct exact original E4 reference config (diag_R4 G_modern or region_uniform).
        orig_e4 = {
            "batch_size": 12,
            "epochs": 60,
            "lr_head": 1e-3,
            "lr_encoder": 1e-4,
            "weight_decay": 1e-4,
            "drop_last": True,
            "selection_metric": "macro_recall",
            "coef_b": 0,
            "manifest_path": ds_p["manifest_path"],
            "teacher_global_cache": ds_p["teacher_global_cache"],
            "teacher_view_cache": ds_p["teacher_view_cache"],
            "formal_head_path": ds_p["formal_head_path"],
            "image_root": ds_p["image_root"],
            "pretrained_state_path": ds_p["pretrained_state_path"],
            "trainable_stages": 0,
            "input_resolution": 352,
            "dataset": ds,
            "student_backbone": "mobilenet_v3_large",
            "seed": seed,
            "run_name": f"diag_R4_{ds}_dinov2_mnv3l_{'G_modern' if arm == 'G_modern' else 'region_uniform'}_s{seed}",
            "output_dir": "/home/ET/chenhan/fyp-ravd/runs/diag/diag_R4",
            "weight_table_path": None,
            "recipe": "modern_ft",
            "lr_scheduler": {"name": "cosine", "T_max": 60, "eta_min": 1e-6},
            "bn_mode": {"overview": "train", "crops": "eval"},
        }
        if arm == "G_modern":
            orig_e4.update(method="A", method_params={"kd_weight": 0.25}, coef_a=0)
        else:
            orig_e4.update(
                method="region_uniform",
                method_params={"kd_weight": 0.25, "scale_multiplier": 0.25},
                coef_a=0.25 * 1.6,
                gradient_scale_path=ds_p["region_uniform_scale_path"],
                region_targets_path=ds_p["region_targets_path"],
            )
        diff_keys = {k for k in (set(cfg) | set(orig_e4)) if cfg.get(k) != orig_e4.get(k)}
        assert diff_keys == agreed_diff[arm], f"{row['run_name']}: unexpected diff keys {diff_keys}"

    # Fallback 50-job manifest adds 10 region_uniform jobs.
    manifest_50 = jobs.generate(
        paths, cal_dir, tmp_path / "configs_50", runs_dir=str(tmp_path / "runs"),
        include_region_uniform=True,
    )
    assert len(jobs.load_jobs(manifest_50)) == 50


def _train_and_reproduce(cfg, root, name):
    # Spawned workers need the same synthetic student and two-epoch recipe as the parent.
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(students, "build_student", _build_bn_student)
        patch.setattr(flip, "validate_recipe", lambda c, r: None)
        train.run_training(cfg, run_root=root, device="cpu", num_workers=0, student_factory=BNStudent)
        checks.save_reproduction(root / name, cfg, "cpu", 0)


def test_sdd_calibration_smoke_gate_and_summary_end_to_end(tmp_path, monkeypatch):
    """End-to-end check of region_sdd calibration, smoke Gate 1+2, cross-batch summary, and no-SHA256 output."""
    paths = {
        "cub": _make_dataset(tmp_path, "cub", n_train=100),
        "aircraft": _make_dataset(tmp_path, "aircraft", n_train=100),
    }
    cal_dir = tmp_path / "cal"
    _calibrate_pair(paths, cal_dir, str(tmp_path / "cal_runs"), monkeypatch)
    ratios = jobs.verify_calibrations(cal_dir, paths)
    assert all(ratios[m][ds] > 0 for m in ("region_uniform", "region_sdd") for ds in ("cub", "aircraft"))

    manifest = jobs.generate(paths, cal_dir, tmp_path / "configs", runs_dir=str(tmp_path / "runs"))
    # Create a 2-epoch reference bnfix region_uniform run on aircraft s101 for Gate 1.
    bnfix_runs = tmp_path / "bnfix_runs"
    ru_s101_job = jobs.MechJob("aircraft", "region_uniform", "region_uniform", "val_recal", 101)
    ru_s101_cfg = jobs.config_for(ru_s101_job, paths["aircraft"], ratios, cal_dir, str(bnfix_runs))
    ru_s101_cfg["run_name"] = "bnfix_val_recal_aircraft_dinov2_mnv3l_region_uniform_s101"
    ru_s101_cfg["crop_bn_mode"] = "frozen"
    train.run_training(ru_s101_cfg, run_root=bnfix_runs, stop_after=2, device="cpu", num_workers=0, student_factory=BNStudent)
    bnfix_ref_dir = bnfix_runs / "smoke_2" / ru_s101_cfg["run_name"]

    work = tmp_path / "work"
    report = smoke.smoke(
        manifest, work, "cpu", workers=0, epochs=2,
        bnfix_ref=bnfix_ref_dir, student_factory=BNStudent,
    )
    assert report["passed"] is True, report.get("error")
    assert report["cross_batch_region_uniform_ok"] is True
    assert report["gate1_bnfix_region_uniform"]["passed"] is True
    assert set(report["gate2_mech_arms"]) == {"region_uniform_vfixed", "region_uniform_donor", "region_sdd", "G_modern"}

    # A passed smoke is reused only for the exact manifest and configurations it ran on.
    reused = tmp_path / "reused"
    reused.mkdir()
    sched.reuse_smoke(work, manifest, reused, Journal(reused))
    assert read(reused / "smoke.json") == read(work / "smoke.json")
    first = manifest.parent / jobs.load_jobs(manifest)[0]["config"]
    original = first.read_text()
    first.write_text(original.replace('"seed": ', '"seed": 1', 1))
    with pytest.raises(ValueError, match="did not pass for this manifest"):
        sched.reuse_smoke(work, manifest, reused, Journal(reused))
    first.write_text(original)

    # Prepare scheduler inputs and run a 2-epoch synthetic full matrix + bnfix region_uniform runs for summary check.
    rows = jobs.load_jobs(manifest)
    sched.prepare_inputs(manifest, work, rows)
    sched.verify_inputs(work, rows)

    monkeypatch.setattr(jobs, "MODERN_EPOCHS", 2)
    monkeypatch.setattr(summary, "MODERN_EPOCHS", 2)
    monkeypatch.setattr(flip, "validate_recipe", lambda c, r: None)

    runs = []
    for row in rows:
        cfg_path = work / "configs" / row["config"]
        cfg = read(cfg_path)
        cfg["epochs"] = 2
        cfg["lr_scheduler"]["T_max"] = 2
        evaluate.write_json(cfg_path, cfg)
        runs.append((cfg, work / "runs", row["run_name"]))

    bnfix_completed = tmp_path / "bnfix_completed"
    for ds in ("cub", "aircraft"):
        for seed in (101, 211, 307, 401, 503):
            j = jobs.MechJob(ds, "region_uniform", "region_uniform", "val_recal", seed)
            cfg = jobs.config_for(j, paths[ds], ratios, cal_dir, str(bnfix_completed))
            cfg["run_name"] = f"bnfix_val_recal_{ds}_dinov2_mnv3l_region_uniform_s{seed}"
            cfg["crop_bn_mode"] = "frozen"
            cfg["epochs"] = 2
            cfg["lr_scheduler"]["T_max"] = 2
            runs.append((cfg, bnfix_completed, cfg["run_name"]))

    # Training seeds process-global RNGs. Keep jobs in isolated processes, each
    # writing its own run directory, and propagate every failure before analysis.
    assert len({root / name for _, root, name in runs}) == len(runs) == 50
    with ProcessPoolExecutor(max_workers=2, mp_context=mp.get_context("spawn")) as pool:
        pending = [pool.submit(_train_and_reproduce, *run) for run in runs]
        for future in pending:
            future.result()

    result = summary.analyze(work, bnfix_runs=bnfix_completed, n_boot=200)
    assert result["passed"] is True, result["errors"]
    assert result["region_uniform_source"] == "bnfix_val_recal"
    assert result["acceptance"] == {"selected": 50, "total": 50}
    assert set(result["contrasts"]) == {"cub", "aircraft", "aircraft_minus_cub"}
    md = summary.markdown(result)
    assert "## 预先写定判读" in md
    assert "## 逐作业验证指标" in md
    assert md.index("## 预先写定判读") < md.index("## 逐作业验证指标")
    # Strict requirement: no SHA256 in REPORT.md or contrasts.json.
    assert "sha256" not in md.lower()
    assert "sha256" not in json.dumps(result, ensure_ascii=False).lower()

    # Verify pre-registered interpretation rule edge cases (P1 support + P2 undecided + vfixed-G support + P3 undecided).
    def _c(mean, lo, hi, direction):
        return {"mean_pp": mean, "interval_pp": [lo, hi], "positive_seeds": 5 if mean > 0 else 2, "direction": direction}

    synthetic = {
        "aircraft": {
            summary.contrast_key("P1", summary.UNIFORM, summary.VFIXED): _c(2.0, 1.0, 3.0, "支持"),
            summary.contrast_key("P2", summary.UNIFORM, summary.DONOR): _c(0.2, -0.5, 0.9, "未决"),
            summary.contrast_key("分解_错配减G", summary.VFIXED, summary.G_MODERN): _c(0.8, 0.2, 1.4, "支持"),
            summary.contrast_key("分解_donor减G", summary.DONOR, summary.G_MODERN): _c(1.0, 0.3, 1.7, "支持"),
            summary.contrast_key("分解_均匀减G", summary.UNIFORM, summary.G_MODERN): _c(2.5, 1.5, 3.5, "支持"),
            summary.contrast_key("P3", summary.SDD, summary.UNIFORM): _c(0.1, -0.4, 0.6, "未决"),
        },
        "cub": {
            summary.contrast_key("P1", summary.UNIFORM, summary.VFIXED): _c(1.5, 0.5, 2.5, "支持"),
            summary.contrast_key("P2", summary.UNIFORM, summary.DONOR): _c(0.3, -0.3, 0.9, "未决"),
            summary.contrast_key("分解_错配减G", summary.VFIXED, summary.G_MODERN): _c(-0.3, -1.0, 0.4, "未决"),
            summary.contrast_key("分解_donor减G", summary.DONOR, summary.G_MODERN): _c(0.2, -0.4, 0.8, "未决"),
            summary.contrast_key("分解_均匀减G", summary.UNIFORM, summary.G_MODERN): _c(0.5, -0.1, 1.1, "未决"),
            summary.contrast_key("P3", summary.SDD, summary.UNIFORM): _c(-0.1, -0.5, 0.3, "未决"),
        },
    }
    interp = summary.synthesize_interpretation(synthetic)
    assert "只主张位置对应" in interp["by_dataset"]["aircraft"]["P2"]
    assert "主张须收窄" in interp["by_dataset"]["aircraft"]["decomposition"]
    assert "不写成“错配无害”" in interp["by_dataset"]["cub"]["decomposition"]
    assert "不写成“两者等效”" in interp["by_dataset"]["aircraft"]["P3"]
