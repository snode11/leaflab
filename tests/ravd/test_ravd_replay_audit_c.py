"""Integrity and reporting contracts for synthetic Version C validation returns."""
import json
from pathlib import Path
import shutil
import subprocess
import sys

import numpy as np
import pytest

from analysis.ravd_replay import DATASETS, __main__ as cli, audit_c, eval_c, jobs_c
from experiments.ravd import single_diag_stats
from experiments.ravd.data.dataset import file_sha256
from experiments.ravd.evaluate import write_json
from experiments.ravd.single_dev_jobs import read
from experiments.ravd.train import config_sha256
from tests.ravd.test_ravd_replay_jobs_eval import d1_d3_env, diag_spec_fixture  # noqa: F401


def _save_run(directory, cfg, hits, sha, *, calibration=None):
    directory.mkdir(parents=True)
    labels = np.array([0, 1, 0, 1])
    predicted = np.where(np.arange(len(labels)) < hits, labels, 1 - labels)
    np.savez(directory / "val_predictions_selected.npz", image_ids=np.arange(4), labels=labels,
             fused_probs=np.eye(2, dtype="f4")[predicted])
    write_json(directory / "config.json", cfg)
    write_json(directory / "history.json", [
        {"epoch": i, "val_metrics": {"macro_recall": hits / 4}} for i in range(1, cfg["epochs"] + 1)
    ])
    write_json(directory / "run_record.json", {
        "status": "completed", "selected_epoch": 1, "config_sha256": config_sha256(cfg), "code_sha256": sha,
        "input_sha256": {"gradient_scale_path": file_sha256(calibration)} if calibration else {},
        "total_seconds": 180.5, "peak_memory_bytes": 1234567,
    })


@pytest.fixture
def bundle(d1_d3_env, tmp_path):  # noqa: F811
    root = tmp_path / "return"
    folder = root / "calibrations"
    folder.mkdir(parents=True)
    spec = jobs_c.SpecC(d1_d3_env[2])
    for ds in DATASETS:
        shutil.copyfile(spec.e3_crop_replay_scales_local[ds], folder / f"{ds}_reference.json")
        shutil.copyfile(spec.e3_deploy_176_scales_local[ds], folder / f"{ds}_176.json")
        for arm in ("region_uniform", "crop_replay"):
            path = spec.e4_scales_local[arm][ds]
            cal = read(path)
            cal["scale_inputs"].update(batch_size=12, recipe=jobs_c.MODERN_RECIPE)
            cal["image_ids"] = [[f"train-{i * 12 + j}" for j in range(12)] for i in range(8)]
            write_json(path, cal)
            shutil.copyfile(path, folder / f"{ds}_modern_{arm}.json")

    jobs_c.write_jobs(spec)
    hits = {"cub": dict(zip(jobs_c.E3_ARMS, (0, 3, 2))), "aircraft": dict(zip(jobs_c.E3_ARMS, (3, 1, 4)))}
    modern = dict(zip(jobs_c.E4_ARMS, (1, 2, 4, 3)))
    for job in jobs_c.e3_jobs() + jobs_c.e4_jobs():
        cfg = read(spec.work / (job.run_name + ".json"))
        calibration = cfg.get("gradient_scale_path")
        correct = hits[job.dataset][job.arm] if job.group == "R3" else modern[job.arm]
        _save_run(root / "runs" / f"diag_{job.group}" / job.run_name, cfg, correct,
                  ("3" if job.group == "R3" else "4") * 64, calibration=calibration)
    smoke = jobs_c.write_smoke_rrc(spec)
    _save_run(root / "runs" / "diag_R4_smoke" / smoke["run_name"], read(Path(smoke["smoke_config"])), 2, "4" * 64)
    return root


def _seal(root):
    entries = sorted(p for p in root.rglob("*") if p.is_file() and p.name != "SHA256SUMS")
    (root / "SHA256SUMS").write_text("".join(f"{file_sha256(p)}  {p.relative_to(root)}\n" for p in entries))
    return len(entries)


def _job(root, group, arm=None):
    return next(p for p in sorted((root / "runs" / group).iterdir()) if arm is None or f"_{arm}_s" in p.name)


def _edit(path, **fields):
    write_json(path, {**read(path), **fields})


def _failure(root, tmp_path):
    out = tmp_path / "audit.json"
    assert cli.main(["audit-c", str(root), "--json", str(out)]) == 1
    report = read(out)
    assert report["ok"] is False
    assert report["issues"] == [c for c in report["checks"] if c["status"] == "failed"]
    return report["issues"]


def test_complete_return_checks_sums_six_calibrations_and_smoke(bundle, tmp_path):
    entries = _seal(bundle)
    out, md = tmp_path / "report/audit.json", tmp_path / "report/audit.md"
    subprocess.run([sys.executable, "-m", "analysis.ravd_replay", "audit-c", str(bundle),
                    "--json", str(out), "--markdown", str(md)], check=True)
    report = read(out)
    assert report["ok"] and not report["issues"]
    assert report["groups"] == {
        f"diag_R{g}": {"expected_jobs": n, "present_jobs": n, "code_sha256": str(g) * 64}
        for g, n in ((3, 30), (4, 40))
    }
    assert all(c["status"] == "passed" for c in report["checks"])
    assert sum(c["kind"] == "sha256" for c in report["checks"]) == entries
    assert sum(c["kind"] == "validation_predictions" for c in report["checks"]) == 70
    cals = [c for c in report["checks"] if c["kind"] == "calibration"]
    assert [sum(c["group"] == g for c in cals) for g in ("R3", "R4", "reference")] == [2, 4, 2]
    assert sum(c["kind"] == "calibration_pair" for c in report["checks"]) == 4
    smoke, = [c for c in report["checks"] if c["kind"] == "smoke_record"]
    assert (smoke["total_seconds"], smoke["peak_memory_bytes"]) == (180.5, 1234567)
    assert "1234567 字节" in md.read_text()


def test_flat_groups_and_optional_inputs(bundle, capsys):
    for group in ("diag_R3", "diag_R4"):
        (bundle / "runs" / group).rename(bundle / group)
    shutil.rmtree(bundle / "calibrations")
    shutil.rmtree(bundle / "runs")
    run = next(p for p in (bundle / "diag_R3").iterdir() if p.is_dir())
    (bundle / "configs").mkdir()
    (run / "config.json").rename(bundle / "configs" / (run.name + ".json"))
    synthetic = bundle.rename(bundle.with_name("test_synthetic_bundle"))
    assert cli.main(["audit-c", str(synthetic)]) == 0
    report = json.loads(capsys.readouterr().out)
    assert {c["kind"] for c in report["checks"] if c["status"] == "skipped"} == {"sha256_manifest", "calibrations", "smoke"}
    assert "mechanisms" not in report


def test_missing_job_and_wrong_seed_directory(bundle, tmp_path):
    path = _job(bundle, "diag_R3")
    path.rename(path.with_name("unexpected_s0"))
    inventory, = [i for i in _failure(bundle, tmp_path) if i["kind"] == "job_inventory"]
    assert inventory["missing"] == [path.name]
    assert inventory["unexpected"] == ["unexpected_s0"]
    assert inventory["present_jobs"] == 29


def test_sha256_including_auxiliary_files_and_unsafe_entries(bundle, tmp_path, monkeypatch):
    evidence = bundle / "extra file.log"
    evidence.write_text("original")
    digest = file_sha256(evidence)
    sealed = bundle / "test_predictions.npz"
    sealed.write_bytes(b"sealed")
    (bundle / "alias").symlink_to(tmp_path)
    (bundle / "SHA256SUMS").write_text(
        f"{digest} *./extra file.log\n{digest}  ../outside\n{digest}  alias/elsewhere\n"
        f"{digest}  test_predictions.npz\ninvalid line\n"
    )
    evidence.write_text("changed")
    original = audit_c.file_sha256

    def permitted(path):
        assert Path(path).is_relative_to(bundle) and path != sealed and "alias" not in path.parts
        return original(path)

    monkeypatch.setattr(audit_c, "file_sha256", permitted)
    issues = _failure(bundle, tmp_path)
    assert [i["line"] for i in issues if i["kind"] == "sha256"] == [1, 2, 3, 4, 5]
    assert any("SHA256 mismatch" in i["reason"] and i["file"] == evidence.name for i in issues)


def test_inconsistent_and_absent_code_hashes(bundle, tmp_path):
    path = _job(bundle, "diag_R4")
    _edit(path / "run_record.json", code_sha256="e" * 64)
    _edit(_job(bundle, "diag_R3") / "run_record.json", code_sha256=None)
    issues = _failure(bundle, tmp_path)
    assert any(i["kind"] == "code_sha256" for i in issues)
    r4, = [i for i in issues if i["kind"] == "group_code_sha256" and i["path"].endswith("diag_R4")]
    assert r4["runs_by_hash"]["e" * 64] == [path.name]


def test_recipe_and_arm_errors_with_matching_record_digest(bundle, tmp_path):
    changes = [("diag_R4", "G_modern", {"drop_last": False}),
               ("diag_R4", "crop_replay", {"lr_scheduler": {"name": "cosine", "T_max": 60, "eta_min": 0}}),
               ("diag_R4", "G_modern_rrc", {"method_params": {"online_rrc": {"scale": [0.6, 1.0],
                                                                              "ratio": [0.75, 4/3], "teacher_resolution": 352}}}),
               ("diag_R3", "crop_replay_deploy_grid", {"method_params": {"replay_source": "native"}}),
               ("diag_R3", "crop_replay_deploy_176", {"method_params": {"replay_source": "deploy_grid"}}),
               ("diag_R3", "region_uniform", {"method": "crop_replay"})]
    for group, arm, fields in changes:
        directory = _job(bundle, group, arm)
        cfg = {**read(directory / "config.json"), **fields}
        write_json(directory / "config.json", cfg)
        _edit(directory / "run_record.json", config_sha256=config_sha256(cfg))
    issues = _failure(bundle, tmp_path)
    errors = [i["reason"] for i in issues if i["kind"] == "config"]
    assert len(errors) == len(changes)
    assert all(any(field in err for err in errors) for field in
               ("drop_last", "eta_min", "teacher_resolution", "replay_source", "deploy_crop_size", "method"))


def test_sealed_paths_and_recorded_activity(bundle, tmp_path):
    (bundle / "logs" / "test").mkdir(parents=True)
    (bundle / "step4_main").mkdir()
    directory = _job(bundle, "diag_R3")
    _edit(directory / "run_record.json", splits_read=["train", "val", "test"])
    _edit(directory / "config.json", output_dir="/v4/step4_mechanism/diag_R3")
    _edit(_job(bundle, "diag_R4") / "run_record.json", test_accessed=True)
    write_json(bundle / "logs" / "access.json", [{"operation": "write", "path": "step4_main/results.json"}])
    issues = _failure(bundle, tmp_path)
    assert {i["path"] for i in issues if i["kind"] == "package_path"} == {"logs/test", "step4_main"}
    access = [i["reason"] for i in issues if i["kind"] == "recorded_access"]
    assert all(any(token in r for r in access) for token in
               ("splits_read", "test_accessed", "step4_mechanism", "step4_main/results.json"))
    with pytest.raises(SystemExit):
        cli.main(["audit-c", str(bundle), "--json", str(tmp_path / "step4_main" / "audit.json")])
    assert not (tmp_path / "step4_main").exists()


def test_outputs_cannot_replace_return_evidence(bundle):
    evidence = _job(bundle, "diag_R3") / "config.json"
    before = evidence.read_bytes()
    with pytest.raises(SystemExit):
        cli.main(["audit-c", str(bundle), "--json", str(evidence)])
    assert evidence.read_bytes() == before
    note = bundle / "notes.md"
    note.write_text("return receipt")
    _seal(bundle)
    with pytest.raises(SystemExit):
        cli.main(["audit-c", str(bundle), "--markdown", str(note)])
    assert note.read_text() == "return receipt"


def test_corrupt_run_files_and_incomplete_smoke(bundle, tmp_path):
    directory = _job(bundle, "diag_R3")
    write_json(directory / "history.json", [{"epoch": 1}])
    (directory / "val_predictions_selected.npz").write_bytes(b"PK\x03\x04truncated")
    _edit(directory / "run_record.json", status="nan")
    (_job(bundle, "diag_R4") / "run_record.json").unlink()
    smoke = _job(bundle, "diag_R4_smoke")
    _edit(smoke / "run_record.json", peak_memory_bytes=None)
    issues = _failure(bundle, tmp_path)
    assert {i["kind"] for i in issues} >= {"history", "validation_predictions", "run_record", "smoke_record"}


def test_calibration_seed_batches_ratio_and_pair_fields(bundle, tmp_path):
    folder = bundle / "calibrations"
    _edit(folder / "cub_176.json", seed=101)
    _edit(folder / "aircraft_176.json", image_ids=[[]] * 8)
    _edit(folder / "cub_modern_region_uniform.json", ratio=0)
    ref = folder / "aircraft_modern_crop_replay.json"
    _edit(ref, initial_state_sha256="5" * 64)
    for directory in (bundle / "runs/diag_R4").glob("*_aircraft_*_crop_replay_s*"):
        rec = directory / "run_record.json"
        _edit(rec, input_sha256={"gradient_scale_path": file_sha256(ref)})
    issues = _failure(bundle, tmp_path)
    reasons = [i["reason"] for i in issues]
    assert all(any(token in reason for reason in reasons) for token in ("seed 17", "8 full batches", "ratio", "unpaired"))


def test_six_new_calibrations_without_step3_references_pass_and_external_ref_dir_works(bundle, tmp_path):
    ref_dir = tmp_path / "step3_refs"
    ref_dir.mkdir()
    for ds in DATASETS:
        (bundle / "calibrations" / f"{ds}_reference.json").rename(ref_dir / f"{ds}_reference.json")
    # Normal 6-calibration Version C return (no Step 3 reference files inside return_dir/calibrations/)
    report = audit_c.audit_return(bundle)
    assert report["ok"] and not report["issues"]
    skipped = [c for c in report["checks"] if c["kind"] == "calibration_pair" and c["status"] == "skipped"]
    assert {(c["group"], c["dataset"]) for c in skipped} == {("R3", "cub"), ("R3", "aircraft")}
    passed_pairs = [c for c in report["checks"] if c["kind"] == "calibration_pair" and c["status"] == "passed"]
    assert {(c["group"], c["dataset"]) for c in passed_pairs} == {("R4", "cub"), ("R4", "aircraft")}

    # Passing --reference-calibrations verifies E3 pairing too
    out = tmp_path / "audit_with_refs.json"
    assert cli.main(["audit-c", str(bundle), "--reference-calibrations", str(ref_dir), "--json", str(out)]) == 0
    with_refs = read(out)
    assert with_refs["ok"] and not with_refs["issues"]
    assert sum(c["kind"] == "calibration_pair" and c["status"] == "passed" for c in with_refs["checks"]) == 4

    # Missing one reference when --reference-calibrations is explicitly passed must fail
    (ref_dir / "cub_reference.json").unlink()
    failed = audit_c.audit_return(bundle, reference_calibrations=ref_dir)
    assert not failed["ok"] and any("reference/cub/crop_replay" in i["reason"] for i in failed["issues"])


def test_coef_a_mismatch_rrc_fields_e3_recipe_and_dataset_alignment_fail(bundle, tmp_path):
    # 1. Wrong coef_a (e.g. 1.0 * ratio instead of 0.25 * ratio) on calibrated E4 crop_replay
    cr_dir = _job(bundle, "diag_R4", "crop_replay")
    cr_cfg = {**read(cr_dir / "config.json"), "coef_a": 999.0}
    write_json(cr_dir / "config.json", cr_cfg)
    _edit(cr_dir / "run_record.json", config_sha256=config_sha256(cr_cfg))

    # 2. Wrong hflip / temperature in G_modern_rrc
    rrc_dir = _job(bundle, "diag_R4", "G_modern_rrc")
    rrc_cfg = read(rrc_dir / "config.json")
    rrc_cfg["method_params"]["online_rrc"]["hflip"] = False
    rrc_cfg["method_params"]["online_rrc"]["temperature"] = 2.0
    write_json(rrc_dir / "config.json", rrc_cfg)
    _edit(rrc_dir / "run_record.json", config_sha256=config_sha256(rrc_cfg))

    # 3. Wrong E3 standard-recipe fields (trainable_stages, drop_last)
    e3_dir = _job(bundle, "diag_R3", "region_uniform")
    e3_cfg = {**read(e3_dir / "config.json"), "trainable_stages": 0, "drop_last": True}
    write_json(e3_dir / "config.json", e3_cfg)
    _edit(e3_dir / "run_record.json", config_sha256=config_sha256(e3_cfg))

    # 4. Wrong E4 input_resolution
    e4_g_dir = _job(bundle, "diag_R4", "G_modern")
    e4_g_cfg = {**read(e4_g_dir / "config.json"), "input_resolution": 224}
    write_json(e4_g_dir / "config.json", e4_g_cfg)
    _edit(e4_g_dir / "run_record.json", config_sha256=config_sha256(e4_g_cfg))

    # 5. Misaligned validation split (different image_ids) in one run
    misaligned = _job(bundle, "diag_R3", "crop_replay_deploy_grid")
    np.savez(misaligned / "val_predictions_selected.npz", image_ids=np.array([10, 11, 12, 13]),
             labels=np.array([0, 1, 0, 1]), fused_probs=np.eye(2, dtype="f4")[np.array([0, 1, 0, 1])])

    issues = _failure(bundle, tmp_path)
    reasons = [i["reason"] for i in issues]
    assert any("coef_a" in r and "0.25 * ratio" in r for r in reasons)
    assert any("online_rrc.hflip" in r and "online_rrc.temperature" in r for r in reasons)
    assert any("trainable_stages" in r and "drop_last" in r for r in reasons)
    assert any("input_resolution" in r for r in reasons)
    assert any(i["kind"] == "dataset_alignment" and "validation split" in i["reason"] for i in issues)


def test_missing_native_reference_or_pairing_evidence(bundle, tmp_path):
    (bundle / "calibrations" / "cub_reference.json").unlink()
    for name in ("aircraft_176.json", "aircraft_reference.json"):
        path = bundle / "calibrations" / name
        cal = read(path)
        del cal["target_sha256"]
        write_json(path, cal)
    issues = _failure(bundle, tmp_path)
    assert any("reference/cub/crop_replay" in i["reason"] for i in issues)
    assert any("missing pairing field target_sha256" in i["reason"] for i in issues)


def test_mechanism_tables_from_eval_c_and_both_d1_d3_formats(bundle, tmp_path):
    evaluation = eval_c.analyze(bundle / "runs", n_boot=32)
    c_json = tmp_path / "eval.json"
    write_json(c_json, evaluation)
    contrasts = evaluation["contrasts"]
    baseline = {f"D2/{ds}/dinov2/crop_replay-{arm}": contrasts[f"E3/{ds}/dinov2/{pair}"]
                for ds in DATASETS for arm, pair in (("G", "crop_replay_deploy_grid-region_uniform"),
                                                     ("region_uniform", "crop_replay_deploy_176-region_uniform"))}
    d1 = {"contrasts": baseline, "n_boot": 32, "rng_seed": evaluation["rng_seed"], "rules": {}}
    for ext in (".md", ".json"):
        standard = tmp_path / ("standard" + ext)
        if ext == ".md":
            standard.write_text(single_diag_stats.markdown(d1))
        else:
            write_json(standard, d1)
        out, md = tmp_path / "audit.json", tmp_path / "audit.md"
        assert cli.main(["audit-c", str(bundle), "--eval-c-json", str(c_json), "--d1-d3-md", str(standard),
                         "--json", str(out), "--markdown", str(md)]) == 0
        summary = read(out)["mechanisms"]
        e3 = summary["e3_decomposition"]
        assert e3["cub"]["grid_minus_176_share"] == pytest.approx(1/3)
        assert e3["cub"]["176_minus_uniform_share"] == pytest.approx(2/3)
        assert (e3["aircraft"]["grid_minus_176_share"], e3["aircraft"]["176_minus_uniform_share"]) == (1.5, -0.5)
        assert len(summary["e4_recipe_comparison"]) == 6
        for ds in DATASETS:
            for arm in ("region_uniform", "G_modern", "G_modern_rrc"):
                key = f"E4/{ds}/dinov2/crop_replay-{arm}"
                pair, = [row for row in summary["e4_recipe_comparison"] if row["modern_ft"]["contrast"] == key]
                standard_arm = "region_uniform" if arm == "region_uniform" else "G"
                ref = f"D2/{ds}/dinov2/crop_replay-{standard_arm}"
                for actual, name, source in ((pair["standard"], ref, baseline), (pair["modern_ft"], key, contrasts)):
                    assert actual["contrast"] == name
                    assert actual["mean_pp"] == pytest.approx(source[name]["mean_pp"], abs=5e-5)
                    assert actual["positive_seeds"] == source[name]["positive_seeds"]
                    assert actual["interval_pp"] == pytest.approx(source[name]["interval_pp"], abs=5e-5)
        rendered = md.read_text()
        assert "e4_reversal_did" in summary
        assert all(token in rendered for token in ("33.33%", "150.00%", "-50.00%", "crop_replay-G_modern_rrc",
                                                  "正种子 / 5", "95% 区间", "E4/aircraft-cub/dinov2/crop_replay-region_uniform"))

    for a, b, _ in eval_c.E3_CONTRASTS:
        contrasts[f"E3/cub/dinov2/{a}-{b}"].update(mean_pp=0, mean_pp_exact="0")
    write_json(c_json, evaluation)
    report = audit_c.audit_return(bundle, eval_c_json=c_json)
    assert report["ok"] and report["mechanisms"]["e3_decomposition"]["cub"]["grid_minus_176_share"] is None
    assert "未定义" in audit_c.markdown(report)
    del baseline["D2/cub/dinov2/crop_replay-G"]
    write_json(standard, d1)
    failed = audit_c.audit_return(bundle, eval_c_json=c_json, d1_d3_md=standard)
    assert not failed["ok"] and any(i["kind"] == "e4_recipe_comparison" for i in failed["issues"])
    evaluation["sections"]["E3"]["code_sha256"] = "different"
    write_json(c_json, evaluation)
    failed = audit_c.audit_return(bundle, eval_c_json=c_json)
    assert not failed["ok"] and any("code_sha256" in i["reason"] for i in failed["issues"])
