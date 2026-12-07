from __future__ import annotations

from fractions import Fraction
import json
from pathlib import Path

import numpy as np
import pytest

from analysis.ravd_replay import (
    OPPOSITE,
    SEEDS,
    SUPPORT,
    UNDECIDED,
    __main__ as cli,
    eval_a,
    eval_c,
    jobs_a,
    jobs_c,
)
from experiments.ravd import jobs, single_diag_jobs as diag, single_step3_jobs as step3
from experiments.ravd.evaluate import write_json
from experiments.ravd.single_dev_jobs import read
from experiments.ravd.train import config_sha256
from tests.ravd.test_single_diag_jobs import spec as diag_spec_fixture  # noqa: F401


@pytest.fixture
def d1_d3_env(diag_spec_fixture, tmp_path):  # noqa: F811
    """Build full 190 D1–D3 configs and return paths for Version A and Version C specs."""
    source = diag.Spec(diag_spec_fixture)
    diag.write_jobs(source, queues=False)
    vit_g, vit_ref, vit_hard = {}, {}, {}
    dino_g, dino_ref, e3_176, e4_g = {}, {}, {}, {}
    e4_scales = {"region_uniform": {}, "crop_replay": {}}

    for dataset in ("cub", "aircraft"):
        vit_s = source.settings[dataset, "vitb16", "mnv3l"]
        dino_s = source.settings[dataset, "dinov2", "mnv3l"]
        vit_g[dataset] = str(vit_s.g_path)
        vit_ref[dataset] = str(vit_s.scale("crop_replay"))
        hard_p = vit_s.scale("crop_replay_hard")
        ref_cal = read(vit_s.scale("crop_replay"))
        write_json(hard_p, {**ref_cal, "replay_target": "hard", "ratio": 0.8 if dataset == "cub" else 0.9})
        vit_hard[dataset] = str(hard_p)

        dino_g[dataset] = str(dino_s.g_path)
        dino_ref[dataset] = str(dino_s.scale("crop_replay"))
        d176_p = dino_s.scale("crop_replay_deploy_176")
        dino_cal = read(dino_s.scale("crop_replay"))
        write_json(d176_p, {**dino_cal, "replay_source": "deploy_grid", "deploy_crop_size": 176, "ratio": 1.1})
        e3_176[dataset] = str(d176_p)

        # E4 modern recipe calibrations (trainable_stages=0)
        mod_g = tmp_path / f"{dataset}_modern_g_s17.json"
        write_json(mod_g, {**read(dino_s.g_path), "trainable_stages": 0, "drop_last": True, "epochs": 60})
        e4_g[dataset] = str(mod_g)
        modern_inputs = {**dino_cal["scale_inputs"], "trainable_stages": 0}
        for arm, ratio in (("region_uniform", 1.4), ("crop_replay", 0.7)):
            p = tmp_path / f"e4_{dataset}_{arm}.json"
            write_json(p, {**dino_cal, "method": arm, "scale_inputs": modern_inputs, "ratio": ratio})
            e4_scales[arm][dataset] = str(p)

    spec_a_path = tmp_path / "spec_a.json"
    write_json(spec_a_path, {
        "d1_d3_configs": str(source.work),
        "work": str(tmp_path / "work_a"),
        "runs": str(tmp_path / "runs_new"),
        "vit_g_configs": vit_g,
        "vit_crop_replay_scales": vit_ref,
        "vit_hard_scales": vit_hard,
    })

    spec_c_path = tmp_path / "spec_c.json"
    write_json(spec_c_path, {
        "d1_d3_configs": str(source.work),
        "work": str(tmp_path / "work_c"),
        "runs": str(tmp_path / "runs_c"),
        "dino_g_configs": dino_g,
        "e3_deploy_176_scales": e3_176,
        "e3_crop_replay_scales": dino_ref,
        "e4_modern_g_configs": e4_g,
        "e4_scales": e4_scales,
        "dino_teacher_weights": "/weights/dinov2_vitb14.pth",
        "dino_hub_dir": "/weights/hub",
    })
    return source, spec_a_path, spec_c_path


def test_jobs_a_generates_e1_reruns_e2_and_fallback(d1_d3_env, tmp_path):
    _, spec_a_path, _ = d1_d3_env
    assert cli.main(["jobs-a", "prepare", str(spec_a_path)]) == 0
    assert cli.main(["jobs-a", "queues", str(spec_a_path)]) == 0

    spec_a = jobs_a.SpecA(spec_a_path)
    listed = [Path(p) for p in read(spec_a.work / "replay_a_job_configs.json")]
    assert len(listed) == 24  # 10 E1 + 4 reruns + 10 E2
    by_name = {c["run_name"]: c for c in map(read, listed)}
    assert sum(n.startswith("diag_R1_") for n in by_name) == 14
    assert sum(n.startswith("diag_R2_") for n in by_name) == 10

    # Check E1 config preserves exact D2 crop_replay coef_a and scale, only changing method/run_name/output_dir.
    e1_cfg = by_name["diag_R1_cub_dinov2_mnv3l_crop_replay_vfixed_s101"]
    d2_cfg = read(spec_a.d1_d3_configs / "diag_D2_cub_dinov2_mnv3l_crop_replay_s101.json")
    assert e1_cfg["method"] == "crop_replay_vfixed"
    assert e1_cfg["coef_a"] == d2_cfg["coef_a"]
    assert e1_cfg["gradient_scale_path"] == d2_cfg["gradient_scale_path"]
    assert jobs_a.verify_config_diff(e1_cfg, d2_cfg, "e1") == []

    # Check E2 config copies from D3 ViT crop_replay and sets replay_target=hard + new scale/coef_a.
    e2_cfg = by_name["diag_R2_cub_vitb16_mnv3l_crop_replay_hard_s101"]
    d3_cfg = read(spec_a.d1_d3_configs / "diag_D3_cub_vitb16_mnv3l_crop_replay_s101.json")
    assert e2_cfg["method"] == "crop_replay"
    assert e2_cfg["method_params"]["replay_target"] == "hard"
    assert e2_cfg["coef_a"] == pytest.approx(0.25 * 0.8)
    assert jobs_a.verify_config_diff(e2_cfg, d3_cfg, "e2") == []

    # Verify queues are valid ravd_job_queue_v1.
    q1 = jobs.load_queue(spec_a.work / "diag_R1_replay.queue.json")
    q2 = jobs.load_queue(spec_a.work / "diag_R2_replay.queue.json")
    assert len(q1.jobs) == 14 and q1.per_gpu == 2
    assert len(q2.jobs) == 10 and q2.per_gpu == 2

    # Fallback 60-job generator.
    fb_spec = tmp_path / "spec_a_fb.json"
    raw = read(spec_a_path)
    write_json(fb_spec, {**raw, "work": str(tmp_path / "work_fb")})
    assert cli.main(["jobs-a", "fallback-queues", str(fb_spec)]) == 0
    fb_list = read(tmp_path / "work_fb" / "replay_a_fallback_job_configs.json")
    assert len(fb_list) == 60
    q_fb_r = jobs.load_queue(tmp_path / "work_fb" / "diag_R1_fallback_replay.queue.json")
    q_fb_s = jobs.load_queue(tmp_path / "work_fb" / "diag_R1_fallback_single.queue.json")
    assert len(q_fb_r.jobs) == 40 and len(q_fb_s.jobs) == 20


def test_jobs_a_rejects_unpaired_vit_calibration_and_v4_dirs(d1_d3_env, tmp_path):
    _, spec_a_path, _ = d1_d3_env
    raw = read(spec_a_path)
    bad_dir_spec = tmp_path / "bad_v4.json"
    write_json(bad_dir_spec, {**raw, "runs": str(tmp_path / "step4_main")})
    with pytest.raises(ValueError, match="v4 directory"):
        jobs_a.SpecA(bad_dir_spec)

    # Corrupt ViT hard calibration initial_state_sha256 -> must fail pairing check.
    hard_p = Path(raw["vit_hard_scales"]["cub"])
    original = read(hard_p)
    write_json(hard_p, {**original, "initial_state_sha256": "deadbeef" * 8})
    with pytest.raises(ValueError, match="unpaired ViT hard calibration"):
        jobs_a.write_jobs(jobs_a.SpecA(spec_a_path))
    write_json(hard_p, original)


def _write_fake_run(directory: Path, cfg: dict, y: np.ndarray, ids: np.ndarray,
                    level: int, *, code_sha: str = "code_a", epoch: int = 7,
                    prob_noise: float = 0.0) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    hits = np.array([[0, 0, 0, 0], [0, 1, 0, 0], [1, 0, 0, 0], [1, 1, 1, 1]])[level]
    probs = np.eye(2)[np.where(hits, y, 1 - y)].astype(np.float64)
    if prob_noise:
        probs = np.clip(probs + np.array([-prob_noise, prob_noise]), 0.0, 1.0)
    write_json(directory / "config.json", cfg)
    np.savez(directory / "val_predictions_selected.npz",
             image_ids=ids, labels=y, fused_probs=probs.astype(np.float32))
    inputs = {k: f"sha-{k}-{cfg['dataset']}-{cfg.get('formal_head_path')}" for k in jobs_a.SHARED_INPUT_KEYS}
    if "region_targets_path" in cfg:
        inputs["region_targets_path"] = f"sha-rt-{cfg['region_targets_path']}"
    if "gradient_scale_path" in cfg:
        inputs["gradient_scale_path"] = f"sha-gs-{cfg['gradient_scale_path']}"
    write_json(directory / "run_record.json", {
        "config_sha256": config_sha256(cfg),
        "code_sha256": code_sha,
        "input_sha256": inputs,
        "torch_version": "2.4.1+cu121",
        "cuda_version": "12.1",
        "cudnn_version": 90100,
        "gpu_name": "NVIDIA L40",
        "initial_state_sha256": f"init-{cfg['dataset']}-{cfg['seed']}",
        "status": "completed",
        "selected_epoch": epoch,
    })


def test_reuse_audit_and_eval_a_rules(d1_d3_env, tmp_path):
    source, spec_a_path, _ = d1_d3_env
    spec_a = jobs_a.SpecA(spec_a_path)
    jobs_a.write_jobs(spec_a, queues=False)

    d1_d3_runs = tmp_path / "d1_d3_runs"
    new_runs = tmp_path / "runs_new"
    y = np.array([0, 1, 1, 1])

    # Populate D1-D3 baseline runs.
    base_levels = {
        ("cub", "dinov2", "G"): 2,  # class-0 photo hit deterministically -> vfixed(0) - G(2) = -50 pp (OPPOSITE)
        ("cub", "dinov2", "crop_replay"): 3,
        ("cub", "dinov2", "crop_replay_overview"): 1,
        ("cub", "dinov2", "crop_replay_hard"): 1,   # H_DINO,CUB = 1/6 - 1 = -250/3 (OPPOSITE)
        ("cub", "vitb16", "G"): 0,
        ("cub", "vitb16", "crop_replay"): 1,
        ("aircraft", "dinov2", "G"): 0,  # vfixed(2) - G(0) = +50 pp (SUPPORT)
        ("aircraft", "dinov2", "crop_replay"): 3,
        ("aircraft", "dinov2", "crop_replay_overview"): 2,
        ("aircraft", "dinov2", "crop_replay_hard"): 2,  # H_DINO,Air = 1/2 - 1 = -50 (OPPOSITE)
        ("aircraft", "vitb16", "G"): 0,
        ("aircraft", "vitb16", "crop_replay"): 0,
    }
    for (dataset, teacher, row), level in base_levels.items():
        group = "D1" if row == "G" else ("D3" if teacher == "vitb16" else "D2")
        ids = np.array([f"{dataset}-{i}" for i in range(4)])
        for seed in SEEDS:
            run_name = f"diag_{group}_{dataset}_{teacher}_mnv3l_{row}_s{seed}"
            cfg = read(source.work / f"{run_name}.json")
            _write_fake_run(d1_d3_runs / f"diag_{group}" / run_name, cfg, y, ids, level)

    # Populate E1, 4 reruns, and E2 runs.
    for job in jobs_a.e1_jobs():
        ids = np.array([f"{job.dataset}-{i}" for i in range(4)])
        cfg = read(spec_a.work / f"{job.run_name}.json")
        # CUB vfixed=0 (vfixed - G = -1/6 -> OPPOSITE => "破坏对应关系的代价")
        # Aircraft vfixed=2 (vfixed - G = +1/3 -> SUPPORT => "正确配对额外收益")
        level = 0 if job.dataset == "cub" else 2
        _write_fake_run(new_runs / "diag_R1" / job.run_name, cfg, y, ids, level)

    for job in jobs_a.rerun_jobs():
        ids = np.array([f"{job.dataset}-{i}" for i in range(4)])
        cfg = read(spec_a.work / f"{job.run_name}.json")
        level = base_levels[job.dataset, job.teacher, "crop_replay"]
        _write_fake_run(new_runs / "diag_R1" / job.run_name, cfg, y, ids, level)

    for job in jobs_a.e2_jobs():
        ids = np.array([f"{job.dataset}-{i}" for i in range(4)])
        cfg = read(spec_a.work / f"{job.run_name}.json")
        # ViT hard = 3 on CUB (H_ViT,CUB = 1 - 1/6 = +250/3 -> SUPPORT => 硬软优劣反转!)
        # ViT hard = 2 on Aircraft (H_ViT,Air = 1/2 - 0 = +50 -> SUPPORT => 硬软优劣反转!)
        level = 3 if job.dataset == "cub" else 2
        _write_fake_run(new_runs / "diag_R2" / job.run_name, cfg, y, ids, level)

    # 1. Reuse audit passes.
    reuse_json, reuse_md = tmp_path / "reuse.json", tmp_path / "reuse.md"
    assert cli.main([
        "check-reuse", "--d1-d3-runs", str(d1_d3_runs), "--new-runs", str(new_runs),
        "--json", str(reuse_json), "--markdown", str(reuse_md),
    ]) == 0
    reuse_rep = read(reuse_json)
    assert reuse_rep["ok"] is True and len(reuse_rep["rerun_checks"]) == 4

    # 2. Eval A passes and triggers exact prespecified writing rules.
    eval_json, eval_md = tmp_path / "eval_a.json", tmp_path / "eval_a.md"
    assert cli.main([
        "eval-a", "--d1-d3-runs", str(d1_d3_runs), "--new-runs", str(new_runs),
        "--json", str(eval_json), "--markdown", str(eval_md),
    ]) == 0
    rep = read(eval_json)
    assert rep["rules"]["E1/cub/主比较写法"]["label"] == "破坏对应关系的代价"
    assert rep["rules"]["E1/aircraft/主比较写法"]["label"] == "正确配对额外收益"
    assert rep["rules"]["E1/论文主张与退路更新"]["both_datasets_support"] is True
    assert rep["rules"]["E2/Delta_bar/教师配置改变硬软相对效果"]["direction"] == SUPPORT
    assert rep["rules"]["E2/cub/硬软优劣反转"]["reversal"] is True
    assert rep["rules"]["E2/aircraft/硬软优劣反转"]["reversal"] is True
    # Delta_bar = 0.5 * ((250/3 - (-250/3)) + (50 - (-50))) = 0.5 * (500/3 + 100) = 400/3 pp.
    assert Fraction(rep["contrasts"]["E2/mean/vitb16-dinov2/H"]["mean_pp_exact"]) == Fraction(400, 3)
    assert set(rep["coefficients"]) == {"cub/dinov2", "aircraft/dinov2", "cub/vitb16", "aircraft/vitb16"}

    # 3. Perturb one seed-101 rerun prob by 1e-4 (> 1e-6) -> reuse audit MUST fail & block eval_a!
    rerun = jobs_a.rerun_jobs()[0]
    rerun_cfg = read(spec_a.work / f"{rerun.run_name}.json")
    ids = np.array([f"{rerun.dataset}-{i}" for i in range(4)])
    _write_fake_run(new_runs / "diag_R1" / rerun.run_name, rerun_cfg, y, ids,
                    base_levels[rerun.dataset, rerun.teacher, "crop_replay"], prob_noise=1e-4)
    assert cli.main([
        "check-reuse", "--d1-d3-runs", str(d1_d3_runs), "--new-runs", str(new_runs),
        "--json", str(reuse_json), "--markdown", str(reuse_md),
    ]) == 1
    assert read(reuse_json)["ok"] is False
    with pytest.raises(ValueError, match="cross-batch baseline reuse audit failed"):
        eval_a.analyze(d1_d3_runs, new_runs)


def test_jobs_c_and_eval_c(d1_d3_env, tmp_path):
    _, _, spec_c_path = d1_d3_env
    assert cli.main(["jobs-c", "prepare", str(spec_c_path)]) == 0
    assert cli.main(["jobs-c", "smoke-rrc", str(spec_c_path)]) == 0
    spec_c = jobs_c.SpecC(spec_c_path)
    smoke_cfg = read(spec_c.work / "diag_R4_smoke_cub_dinov2_mnv3l_G_modern_rrc_s101_e1.json")
    assert smoke_cfg["epochs"] == 1 and smoke_cfg["trainable_stages"] == 0 and smoke_cfg["drop_last"] is True
    assert smoke_cfg["method_params"]["online_rrc"]["teacher_resolution"] == 448

    assert cli.main(["jobs-c", "queues", str(spec_c_path)]) == 0
    listed = [Path(p) for p in read(spec_c.work / "replay_c_job_configs.json")]
    assert len(listed) == 70  # 30 E3 + 40 E4
    by_name = {c["run_name"]: c for c in map(read, listed)}
    assert sum(n.startswith("diag_R3_") for n in by_name) == 30
    assert sum(n.startswith("diag_R4_") for n in by_name) == 40
    e3_176 = by_name["diag_R3_cub_dinov2_mnv3l_crop_replay_deploy_176_s101"]
    assert e3_176["method_params"]["deploy_crop_size"] == 176
    assert e3_176["coef_a"] == pytest.approx(0.25 * 1.1)
    e4_cr = by_name["diag_R4_cub_dinov2_mnv3l_crop_replay_s101"]
    assert e4_cr["trainable_stages"] == 0 and e4_cr["drop_last"] is True and e4_cr["epochs"] == 60
    assert e4_cr["bn_mode"] == {"overview": "train", "crops": "eval"}

    # Synthetic Version C runs for eval-c.
    runs_c = tmp_path / "runs_c"
    y = np.array([0, 1, 1, 1])
    e3_levels = {
        ("cub", "region_uniform"): 1,
        ("cub", "crop_replay_deploy_176"): 2,
        ("cub", "crop_replay_deploy_grid"): 3,
        ("aircraft", "region_uniform"): 2,
        ("aircraft", "crop_replay_deploy_176"): 2,
        ("aircraft", "crop_replay_deploy_grid"): 1,
    }
    for job in jobs_c.e3_jobs():
        ids = np.array([f"{job.dataset}-{i}" for i in range(4)])
        _write_fake_run(runs_c / "diag_R3" / job.run_name, by_name[job.run_name], y, ids,
                        e3_levels[job.dataset, job.arm], code_sha="code_c")

    e4_levels = {
        ("cub", "G_modern"): 1,
        ("cub", "region_uniform"): 1,
        ("cub", "crop_replay"): 3,
        ("cub", "G_modern_rrc"): 2,
        ("aircraft", "G_modern"): 1,
        ("aircraft", "region_uniform"): 3,
        ("aircraft", "crop_replay"): 2,
        ("aircraft", "G_modern_rrc"): 2,
    }
    for job in jobs_c.e4_jobs():
        ids = np.array([f"{job.dataset}-{i}" for i in range(4)])
        _write_fake_run(runs_c / "diag_R4" / job.run_name, by_name[job.run_name], y, ids,
                        e4_levels[job.dataset, job.arm], code_sha="code_c", epoch=45)

    out_json, out_md = tmp_path / "eval_c.json", tmp_path / "eval_c.md"
    assert cli.main(["eval-c", str(runs_c), "--json", str(out_json), "--markdown", str(out_md)]) == 0
    rep = read(out_json)
    # Exact E3 decomposition: (deploy_grid - deploy_176) + (deploy_176 - region_uniform) == (deploy_grid - region_uniform)
    for ds in ("cub", "aircraft"):
        p1 = Fraction(rep["contrasts"][f"E3/{ds}/dinov2/crop_replay_deploy_grid-crop_replay_deploy_176"]["mean_pp_exact"])
        p2 = Fraction(rep["contrasts"][f"E3/{ds}/dinov2/crop_replay_deploy_176-region_uniform"]["mean_pp_exact"])
        tot = Fraction(rep["contrasts"][f"E3/{ds}/dinov2/crop_replay_deploy_grid-region_uniform"]["mean_pp_exact"])
        assert p1 + p2 == tot
    # E4 opposite sign on CUB (+250/3) vs Aircraft (-50) -> Aircraft - CUB = -400/3 (OPPOSITE for replay - region_uniform)
    assert rep["contrasts"]["E4/cub/dinov2/crop_replay-region_uniform"]["direction"] == SUPPORT
    assert rep["contrasts"]["E4/aircraft/dinov2/crop_replay-region_uniform"]["direction"] == OPPOSITE
    assert "E3/cub/dinov2/crop_replay_deploy_grid-crop_replay_deploy_176" in out_md.read_text(encoding="utf-8")
