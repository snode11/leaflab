from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from experiments.ravd import jobs, single_diag_jobs as diag, single_step3_jobs as step3
from experiments.ravd.single_diag import REPLAY_VARIANTS
from experiments.ravd.evaluate import write_json
from experiments.ravd.single_dev_jobs import read
from tests.ravd.test_single_step3_jobs import _settings


@pytest.fixture
def spec(tmp_path):
    entries, _ = _settings(tmp_path)
    paths = []
    plan = SimpleNamespace(main_method="replay_region_rank", rank_x=0.25)
    for entry in entries:
        if tuple(entry[k] for k in ("dataset", "teacher", "student")) not in diag.SETTINGS:
            continue
        g_path = tmp_path / entry["g_config"]
        g = read(g_path)
        g["input_resolution"] = 352
        write_json(g_path, g)
        setting = step3.Setting(entry, tmp_path)
        for p in setting.scales.glob("*.json"):
            report = read(p)
            report["scale_inputs"]["input_resolution"] = 352
            write_json(p, report)
        for i, (key, params) in enumerate(REPLAY_VARIANTS.items()):
            write_json(setting.scale(key), {**read(setting.scale("crop_replay")), **params, "ratio": 0.3 + i / 7})
        for path in diag._teacher_files(setting):
            path.touch()
        for seed in step3.SEEDS:
            members = [("G_025", "main"), ("region_uniform_x25", "main")]
            if setting.teacher == "dinov2":
                members.extend([("crop_replay_x25", "main"), ("crop_replay_x25", "strong")])
            else:
                members.append(("replay_region_rank_x25", "weak_teacher"))
            for row, group in members:
                cfg = step3.candidate_config(setting, plan, row, seed, group, tmp_path / "original")
                cfg["lr_encoder"] += seed / 1e8  # Verify copying each seed's own template.
                p = setting.g_path.parent / (cfg["run_name"] + ".json")
                write_json(p, cfg)
                paths.append(str(p.relative_to(tmp_path)))
    write_json(tmp_path / "list.json", paths)
    path = tmp_path / "diag.json"
    write_json(path, {"settings": entries, "step3_job_configs": "list.json", "work": "work", "runs": "runs"})
    return path


def test_configs_queues_are_190_distinct_runnable_jobs(spec):
    source = diag.Spec(spec)
    assert diag.main(["prepare", str(spec)]) == 0
    assert diag.main(["configs", str(spec)]) == 0
    assert not list(source.work.glob("*.queue.json"))
    paths = [Path(p) for p in read(source.work / "diag_job_configs.json")]
    by_name = {c["run_name"]: c for c in map(read, paths)}
    assert len(by_name) == len(paths) == 190 and all(n.startswith("diag_") for n in by_name)
    assert not source.templates.keys() & by_name.keys()
    assert {g: sum(n.startswith(f"diag_{g}_") for n in by_name) for g in diag.COUNTS} == {
        "D1": 100, "D2": 40, "D3": 50}
    for fit in diag.fits():
        cfg, base = by_name[fit.run_name], source.templates[fit.source_name]
        if fit.rerun:
            assert cfg == {**base, "run_name": cfg["run_name"], "output_dir": cfg["output_dir"]}
        assert cfg["lr_encoder"] == base["lr_encoder"] and cfg["seed"] == fit.seed
        assert cfg["method"] == ({"G": "A", "G_cal": "A", "G_oof": "A", "region_uniform_cal": "region_uniform",
                                  **dict.fromkeys(REPLAY_VARIANTS, "crop_replay")}.get(fit.row, fit.row))
        if fit.row in REPLAY_VARIANTS:
            assert cfg["method_params"].items() >= REPLAY_VARIANTS[fit.row].items()
            assert Path(cfg["gradient_scale_path"]).stem == fit.row
        if fit.row in ("G_cal", "region_uniform_cal", "G_oof"):
            assert cfg["method_params"]["global_target"] == ("oof_cal" if fit.row == "G_oof" else "formal_cal")
        if cfg["method"] != "A":
            assert cfg["coef_a"] == 0.25 * read(Path(cfg["gradient_scale_path"]))["ratio"]
        assert cfg.get("recipe") == ("strong" if fit.strong else None)
    assert diag.main(["queues", str(spec)]) == 0
    queued = []
    for path in source.work.glob("*.queue.json"):
        queue = jobs.load_queue(path)
        for job in queue.jobs:
            queued.append(job["run_name"])
            replay = job["method"] in ("crop_replay", "replay_region_rank")
            assert queue.per_gpu == (2 if replay else 3)
            assert queue.queue_name.endswith("_replay" if replay else "_single")
    assert sorted(queued) == sorted(by_name)


def test_missing_files_commands_block_both_publishers(spec, capsys):
    s = diag.Spec(spec)
    dino, weak = (s.settings["cub", t, "mnv3l"] for t in diag.TEACHERS)
    absent = [weak.scale("crop_replay"), weak.target("edges"), dino.scale("crop_replay_hard"),
              dino.scale("crop_replay_overview"), dino.scale("crop_replay_deploy_grid"),
              diag._teacher_files(dino)[1]]
    for p in absent:
        p.unlink()
    assert diag.main(["prepare", str(spec)]) == 1
    missing = json.loads(capsys.readouterr().out)["missing"]
    commands = {i["file"]: i["command"] for rows in missing.values() for i in rows}
    for p, arg in zip(absent, ["--method crop_replay", "single_targets edges", "--replay-target hard",
                               "--replay-target overview", "--replay-source deploy_grid", "teacher_pipeline"]):
        assert arg in commands[str(p)]
    for queues in (True, False):
        with pytest.raises(ValueError, match="missing diagnostic inputs"):
            diag.write_jobs(s, queues=queues)
    assert not s.work.exists()


def test_calibrations_and_step3_templates_must_match(spec):
    s = diag.Spec(spec)
    scale = s.settings["cub", "dinov2", "mnv3l"].scale("crop_replay_hard")
    original = read(scale)
    write_json(scale, {**original, "initial_state_sha256": "b" * 64})
    with pytest.raises(ValueError, match="unpaired gradient calibration"):
        diag.write_jobs(s)
    write_json(scale, original)
    fit = next(diag.fits())
    s.templates[fit.source_name]["seed"] = 0
    with pytest.raises(ValueError, match="incompatible step-3 template"):
        diag.write_jobs(s)
    assert not s.work.exists()
