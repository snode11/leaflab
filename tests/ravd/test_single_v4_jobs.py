import json
from pathlib import Path
import shlex
from types import SimpleNamespace

import numpy as np
import pytest

from experiments.ravd import freeze, jobs, single_step3_jobs as jobs3, single_training, single_v4 as v4, single_v4_jobs as jobs4, train
from experiments.ravd.evaluate import write_json
from tests.ravd.test_freeze import _prereg_spec
from tests.ravd.test_single_step3_jobs import _settings


def read(path):
    return json.loads(Path(path).read_bytes())


def make_matrix(tmp_path, *, dev_manifests=None, image_root=None):
    entries, ratios = _settings(tmp_path)
    prereg_spec_path = _prereg_spec(tmp_path, read(tmp_path / entries[0]["g_config"]))
    prereg_spec = read(prereg_spec_path)
    prereg_spec["job_configs"] = [p for p in prereg_spec["job_configs"]
                                  if read(tmp_path / p)["method"] in ("control_rank_vfixed", "control_cross_image_donor")]
    sources = {}
    plan = SimpleNamespace(main_method="replay_region_rank", rank_x=0.25)
    for entry in entries:
        if entry["teacher"] != "dinov2" or entry["dataset"] == "flowers":
            continue
        g_path = tmp_path / entry["g_config"]
        g = read(g_path)
        if dev_manifests is not None:
            g.update(manifest_path=str(dev_manifests[entry["dataset"]]), image_root=str(image_root))
        resolution = {"mnv3l": 352, "effb0": 256}[entry["student"]]
        g["input_resolution"] = resolution
        write_json(g_path, g)
        for method in ("crop_replay", "region_rank", "region_sdd"):
            scale_path = tmp_path / entry["scales"] / f"{method}.json"
            report = read(scale_path)
            report["scale_inputs"] = single_training._scale_inputs(g)
            write_json(scale_path, report)
        setting = jobs3.Setting(entry, tmp_path)
        methods = ["crop_replay", "region_sdd", "replay_region_rank"]
        if entry["student"] == "mnv3l":
            methods.append("control_region_ret")
            np.savez(setting.targets / "ret_donor.npz", donor_rows=[1, 0])
        for method in methods:
            group = "mechanism" if method == "control_region_ret" else "main"
            for seed in jobs3.SEEDS:
                cfg = jobs3.candidate_config(setting, plan, method + "_x25", seed, group,
                                             tmp_path / "runs" / f"step3_{group}")
                src = tmp_path / "configs" / (cfg["run_name"] + ".json")
                write_json(src, cfg)
                sources[cfg["run_name"]] = cfg
                prereg_spec["job_configs"].append(str(src))
    write_json(prereg_spec_path, prereg_spec)
    prereg = tmp_path / "prereg_v3.json"
    freeze.build_preregistration(prereg_spec_path, prereg)
    spec = tmp_path / "step3_spec.json"
    write_json(spec, {"settings": entries, "work": "work", "runs": "confirmation", "preregistration": prereg.name,
                      "step2_audit": "step2_audit.json", "cstar_audit": "cstar_audit.json"})
    return SimpleNamespace(root=tmp_path, spec=spec, prereg=prereg, sources=sources, ratios=ratios,
                           work=tmp_path / "work" / "step4")


@pytest.fixture
def matrix(tmp_path):
    return make_matrix(tmp_path)


def test_configs_match_v3_and_queues_cover_each_job(matrix):
    assert jobs4.main(["configs", str(matrix.spec), str(matrix.prereg)]) == 0
    manifest = read(matrix.work / "step4_job_configs.json")
    assert {k: len(v) for k, v in manifest.items()} == {"main": 60, "mechanism": 20}
    assert len(set(manifest["main"] + manifest["mechanism"])) == 80
    assert len(list(matrix.work.glob("*.json"))) == 81
    assert v4.ROLES == {"main": "replay_region_ret", "comparator": "crop_replay", "strongest_aircraft": "region_sdd",
                        "fixed_mismatch": "replay_region_ret_vfixed", "cross_image_donor": "replay_region_ret_donor"}
    assert v4.SEEDS == (613, 727, 839, 947, 1051)
    assert set(v4.SEEDS).isdisjoint((17, 29, 43, 101, 211, 307, 401, 503))
    for group, paths in manifest.items():
        students = ["mnv3l", "effb0"] if group == "main" else ["mnv3l"]
        methods = (["replay_region_ret", "crop_replay", "region_sdd"] if group == "main"
                   else ["replay_region_ret_vfixed", "replay_region_ret_donor"])
        assert {Path(p).stem for p in paths} == {
            f"{d}_dinov2_{s}_{m}_x25_s{seed}" for d in ("cub", "aircraft")
            for s in students for m in methods for seed in v4.SEEDS}
        for path in paths:
            cfg = train.validate_config(path)
            key = tuple(cfg["run_name"].split("_")[:3])
            assert cfg["run_name"] == Path(path).stem == f"{'_'.join(key)}_{cfg['method']}_x25_s{cfg['seed']}"
            assert cfg["epochs"] == 20 and "recipe" not in cfg
            assert Path(cfg["output_dir"]) == matrix.root / "confirmation" / f"step4_{group}"
            if cfg["method"] in ("crop_replay", "region_sdd"):
                for seed in jobs3.SEEDS:
                    original = matrix.sources[f"{'_'.join(key)}_{cfg['method']}_x25_s{seed}"]
                    assert cfg.keys() == original.keys()
                    assert {k for k in cfg if cfg[k] != original[k]} == {"seed", "run_name", "output_dir"}
            else:
                reference = matrix.sources[f"{'_'.join(key)}_replay_region_rank_x25_s101"]
                assert cfg["method_params"] == {**reference["method_params"], "main": "replay_region_rank"}
                assert cfg["coef_a"] == matrix.ratios[key, "crop_replay"] * 0.25
                assert cfg["coef_b"] == matrix.ratios[key, "region_rank"] * 0.25
                for field in ("gradient_scale_path", "rank_gradient_scale_path", "region_targets_path", "edge_targets_path"):
                    assert cfg[field] == reference[field]
                if cfg["method"] == v4.DONOR:
                    assert Path(cfg["control_targets_path"]) == Path(cfg["region_targets_path"]).with_name("ret_donor.npz")
                else:
                    assert "control_targets_path" not in cfg

    assert jobs4.main(["matrix", str(matrix.spec)]) == 0
    expected = {"step4_main_replay": (40, 2), "step4_main_single": (20, 3), "step4_mechanism_replay": (20, 2)}
    queued = []
    for path in matrix.work.glob("*.queue.json"):
        queue = jobs.load_queue(path)
        assert (len(queue.jobs), queue.per_gpu) == expected.pop(queue.queue_name)
        assert queue.gpus == [0, 1, 2, 3] and queue.num_workers == 4
        for job in queue.jobs:
            assert (job["method"] == "region_sdd") == queue.queue_name.endswith("_single")
            assert job["config_path"] in manifest[queue.queue_name.split("_")[1]]
            queued.append(job["config_path"])
    assert not expected and sorted(queued) == sorted(manifest["main"] + manifest["mechanism"])


def test_prepare_lists_generators_and_configs_refuse_missing_inputs(matrix, capsys):
    setting = matrix.root / "cub_dinov2_mnv3l"
    missing = {"targets/ret_donor.npz": "ret_donor", "targets/crop.npz": "crop",
               "targets/edges.npz": "edges", "scales/region_rank.json": "region_rank"}
    for file in missing:
        (setting / file).unlink()
    assert jobs4.main(["prepare", str(matrix.spec)]) == 1
    report = json.loads(capsys.readouterr().out)["missing"]
    assert set(report) == {setting.name}
    assert {r["file"] for r in report[setting.name]} == {str(setting / file) for file in missing}
    for row in report[setting.name]:
        args = shlex.split(row["command"])
        file = str(Path(row["file"]).relative_to(setting))
        assert args[args.index("--out") + 1] == row["file"]
        if file.startswith("targets/"):
            assert args[2:4] == ["experiments.ravd.single_targets", missing[file]]
        else:
            assert args[2] == "experiments.ravd.single_training"
            assert args[args.index("--method") + 1] == missing[file]
            assert args[args.index("--targets") + 1] == str(setting / "targets/edges.npz")
    with pytest.raises(SystemExit):
        jobs4.main(["configs", str(matrix.spec)])
    assert not matrix.work.exists()


@pytest.mark.parametrize("root,dirname,seed,file", [
    ("confirmation", "unrelated_name", 727, "history.json"),
    ("runs", "experiment", 947, "nested_s17/val_predictions_selected.npz"),
    ("confirmation", "orphan_x25_s839", None, "test_metrics_selected.json"),
    ("runs", "other_s1051", None, "test_predictions_selected.npz"),
])
def test_existing_v4_results_in_any_root_block_publication(matrix, root, dirname, seed, file):
    directory = matrix.root / root / dirname
    output = directory / file
    output.parent.mkdir(parents=True)
    output.touch()
    if seed is not None:
        write_json(directory / "config.json", {"seed": seed})
    spec = jobs4.Spec(matrix.spec)
    with pytest.raises(ValueError, match="v4 seed already has results"):
        jobs4.write_jobs(spec)
    assert not matrix.work.exists()
    output.unlink()
    old = matrix.root / root / "aircraft_s503"
    old.mkdir()
    (old / "history.json").touch()
    assert jobs4.write_jobs(spec) == {"main": 60, "mechanism": 20}


def test_refuse_inconsistent_frozen_baselines_and_calibration_drift(matrix):
    record = read(matrix.prereg)
    name = "cub_dinov2_effb0_region_sdd_x25_s211"
    job = next(j for j in record["jobs"] if j["train_config"]["run_name"] == name)
    job["train_config"]["lr_head"] *= 2
    job["config_sha256"] = train.config_sha256(job["train_config"])
    bad = matrix.root / "conflicting.json"
    write_json(bad, record)
    with pytest.raises(ValueError, match="differs across frozen v3 seeds"):
        jobs4.Spec(matrix.spec, bad)
    scale = matrix.root / "aircraft_dinov2_effb0/scales/region_rank.json"
    report = read(scale)
    write_json(scale, {**report, "ratio": np.nextafter(report["ratio"], np.inf)})
    with pytest.raises(ValueError, match="calibration"):
        jobs4.write_jobs(jobs4.Spec(matrix.spec))
    assert not matrix.work.exists()


def test_root_scan_distinguishes_shared_test_inputs_from_run_results(tmp_path):
    root = tmp_path / "all_runs_s17"
    teacher = root / "teacher" / "cub"
    teacher.mkdir(parents=True)
    (teacher / "test_global.npz").touch()
    jobs4.check_run_roots({root})
    (teacher / "history.json").touch()
    with pytest.raises(ValueError, match="cannot identify the seed"):
        jobs4.check_run_roots({root})
    (teacher / "history.json").unlink()
    write_json(teacher / "config.json", {"seed": 613})
    with pytest.raises(ValueError, match="v4 seed already has results"):
        jobs4.check_run_roots({root})
