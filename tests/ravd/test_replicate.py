from __future__ import annotations

import json
import os
from pathlib import Path
import shutil

import pytest

from experiments.ravd import configs, cub_dev, freeze, jobs, replicate, selection, train
from tests.ravd.test_configs import make_paths


SEEDS = (17, 29, 43)
FIVE = (*SEEDS, 61, 83)
RATES = (1e-4, 5e-5, 2e-4, 4e-4)
MOBILE = "mobilenet_v3_small"
SINGLE_VIEW = (("mobilenet_v3_large", "mnv3l"), ("efficientnet_b0", "effb0"))
SETTINGS = {"gpus": [1, 3], "per_gpu": 2, "gpu_hour_budget": 7.5, "num_workers": 3}
QUEUE_ARGS = ["--gpus", "1", "3", "--per-gpu", "2", "--gpu-hour-budget", "7.5", "--num-workers", "3"]


def _read(path):
    return json.loads(path.read_bytes())


def _put(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value), encoding="utf-8")


def _inventories(root):
    for teacher, temperatures in (("dino", (0.75, 1.25)), ("vit", (2.5, 3.5))):
        directory = root / teacher
        directory.mkdir()
        path = make_paths(directory)
        inventory = _read(path)
        for dataset, temperature in zip(("cub", "aircraft"), temperatures, strict=True):
            entry = inventory["datasets"][dataset]
            manifest = root / "splits" / f"{dataset}.json"
            entry["manifest_path"] = os.path.relpath(manifest, jobs.REPO_ROOT) if dataset == "cub" else str(manifest)
            _put(manifest, {"schema": "ravd_split_manifest_v1", "dataset": dataset, "class_names": ["a"],
                            "scope": "development", "test_sealed": True,
                            "records": [{"image_id": f"{dataset}-{s}", "split": s, "label": 0}
                                        for s in ("train", "val")]})
            _put(Path(entry["teacher_report_path"]), {"formal_raw_temperature": temperature})
        _put(path, inventory)


def _development(root, beta=1, *, same_seeds=SEEDS):
    """Use CUB's queues and materialized templates as the synthetic fitted configs."""
    _inventories(root)
    runs, generated = root / "cub dev", root / "cub plans"
    results = runs / "_selection"
    args = ["--paths", str(root / "dino/paths.json"), "--out", str(generated), "--output-dir", str(runs)]
    choices = {
        "B_a": "B_a0.5" if beta == 1 else "B_a2",
        "B_w": "js_match_g1" if beta == 1 else "bw_tc_g0.5",
        "D_ravd": f"dravd_js0.5_b{beta}", "B_oof": "B_oof",
        "dkd": "dkd_beta4" if beta == 1 else "dkd_beta2", "ls": "ls_kd9" if beta == 1 else "ls_kd3",
        "sdd": "sdd_prediction" if beta == 1 else "sdd_label",
        "ferkd": "ferkd_max_e0.2" if beta == 1 else "ferkd_true_e0.1",
        "ferkd_c1": "ferkd_true_e0.1_c1" if beta == 1 else "ferkd_max_e0.2_c1",
        "ls_t2": "ls_t2_kd9" if beta == 1 else "ls_kd3",
    }
    choices["final"] = choices["B_w" if beta == 1 else "D_ravd"]

    def write_choice(stage):
        label = choices[stage]
        cfg = _read(generated / f"cub_mnv3s_{label}_s17.json")
        _put(results / f"{stage}.json", {
            "schema": "ravd_selection_result_v1", "stage": stage, "chosen": label,
            "chosen_config": {k: v for k, v in cfg.items() if k not in ("seed", "run_name", "output_dir")},
        })

    assert cub_dev.main(["step1", *args, *QUEUE_ARGS]) == 0
    write_choice("B_a")
    a, bw, d = (str(results / f"{stage}.json") for stage in ("B_a", "B_w", "D_ravd"))
    assert cub_dev.main(["step2_templates", *args]) == 0
    selection.materialize(sorted(generated.glob("*.template.json")), [a], generated, "cub_step2", SETTINGS)
    assert cub_dev.main(["amend_step2", *args, *QUEUE_ARGS, "--selection", a]) == 0
    assert cub_dev.main(["amend_baselines", *args, *QUEUE_ARGS, "--selection-dir", str(results)]) == 0
    for stage in choices.keys() - {"B_a"}:
        write_choice(stage)
    assert cub_dev.main(["step3", *args, *QUEUE_ARGS, "--selection", bw]) == 0
    assert cub_dev.main(["amend_step3", *args, *QUEUE_ARGS, "--bw-selection", bw, "--dravd-selection", d]) == 0
    for seed in SEEDS:
        for path in generated.glob(f"cub_mnv3s_*_s{seed}.json"):
            if "dravd_same" in path.stem and seed not in same_seeds:
                continue
            directory = runs / path.stem
            directory.mkdir()
            shutil.copyfile(path, directory / "config.json")
    return choices


def _output_dir(root):
    return os.path.relpath(root / "training runs", jobs.REPO_ROOT)


def _plan(root):
    return replicate.main(["plan", "--paths", str(root / "dino/paths.json"),
                           "--paths-t2", str(root / "vit/paths.json"), "--cub-dev-runs", str(root / "cub dev"),
                           "--out", str(root / "plan"), "--output-dir", _output_dir(root), *QUEUE_ARGS])


def _source_file(root, label, seed=17):
    return root / "cub dev" / f"cub_mnv3s_{label}_s{seed}" / "config.json"


@pytest.mark.parametrize("beta,controls,total", [
    (1, ["wm_js_match_g1", "ws_js_match_g1", "wraw_js_match_g1"], 244),
    (2, ["wm_tc_g0.5", "ws_tc_g0.5", "wraw_match_g0.5", "dravd_same"], 256),
])
def test_queue_order_counts_and_transferred_fields(tmp_path, beta, controls, total):
    chosen = _development(tmp_path, beta)
    if beta == 1:
        (tmp_path / "cub dev/cub_mnv3s_dravd_same_s17").mkdir()
    assert _plan(tmp_path) == 0
    out = tmp_path / "plan"
    queue = jobs.load_queue(out / "rep_main.json")
    assert len(queue.jobs) == total
    assert queue.queue_name == "rep_main"
    assert {k: getattr(queue, k) for k in SETTINGS} == SETTINGS
    assert queue.output_dir == (tmp_path / "training runs").resolve()
    first = ["L", "A", chosen["B_a"], chosen["B_w"], chosen["D_ravd"], chosen["B_oof"], "B_oof_w",
             chosen["dkd"], chosen["ls_t2"], chosen["sdd"], chosen["ferkd_c1"], "Vfixed", *controls]
    assert len(first) == (15 if beta == 1 else 16)
    assert _read(out / "freeze_v1_spec.json")["selection_rules"] == {
        "cub_dev_chosen": chosen, "first_layer_labels": first, "rule": selection._RULE,
        "baseline_selection": "Replication uses ferkd_c1 and ls_t2, post hoc corrections "
                              "registered after reviewing the CUB development results.",
    }
    t2 = ["A", chosen["B_a"], chosen["final"], chosen["ferkd_c1"]]
    groups = (
        ("dino", "cub", "resnet18", "rn18", first, FIVE, 75 if beta == 1 else 80),
        ("dino", "cub", MOBILE, "mnv3s", first, (61, 83), 30 if beta == 1 else 32),
        ("dino", "aircraft", MOBILE, "mnv3s", first, FIVE, 75 if beta == 1 else 80),
        ("vit", "cub", MOBILE, "mnv3s", t2, FIVE, 20),
        ("vit", "aircraft", MOBILE, "mnv3s", t2, FIVE, 20),
    )
    offset = 0
    for teacher, dataset, backbone, short, labels, seeds, size in groups:
        entry = _read(tmp_path / teacher / "paths.json")["datasets"][dataset]
        pairs = [(label, seed) for label in labels for seed in seeds]
        for job, (label, seed) in zip(queue.jobs[offset:offset + size], pairs, strict=True):
            prefix = "t2_" if teacher == "vit" else ""
            name = f"{dataset}_{short}_{prefix}{label}_s{seed}"
            assert job["run_name"] == name
            cfg = train.validate_config(job["config_path"])
            source = _read(_source_file(tmp_path, label))
            expected = {**source, "seed": seed, "run_name": name, "output_dir": _output_dir(tmp_path)}
            if (teacher, dataset, backbone) == ("dino", "cub", MOBILE):
                assert cfg == expected
            expected.update(dataset=dataset, student_backbone=backbone,
                            trainable_stages=["layer4"] if backbone == "resnet18" else None,
                            pretrained_state_path=entry["pretrained_state_path"][backbone])
            for field in ("manifest_path", "image_root", "teacher_global_cache", "teacher_view_cache", "formal_head_path"):
                expected[field] = entry[field]
            for field in ("weight_table_path", "weight_table_nc_path"):
                if source.get(field) is not None:
                    expected[field] = str(Path(entry["weights_dir"]) / Path(source[field]).name)
            if label in (chosen["B_oof"], "B_oof_w"):
                expected["view_target_logits_path"] = str(Path(entry["formal_head_path"]).with_name("oof_view_logits.npz"))
            if label == chosen["ferkd_c1"]:
                temperature = _read(Path(entry["teacher_report_path"]))["formal_raw_temperature"]
                expected["method_params"] = {**source["method_params"], "score_T": temperature}
                assert cfg["method_params"]["calib_T"] == 1
            assert cfg == expected
        offset += size
    single = [(backbone, short, rate, seed) for backbone, short in SINGLE_VIEW for rate in RATES for seed in SEEDS]
    assert len(queue.jobs[offset:]) == 24
    for job, (backbone, short, rate, seed) in zip(queue.jobs[offset:], single, strict=True):
        cfg = train.validate_config(job["config_path"])
        assert cfg["run_name"] == f"cub_{short}_sv_lr{rate:.0e}_s{seed}"
        assert (cfg["dataset"], cfg["student_backbone"], cfg["method"], cfg["method_params"],
                cfg["coef_a"], cfg["lr_encoder"], cfg["seed"]) == ("cub", backbone, "A", {}, 0, rate, seed)
        assert {k: cfg[k] for k in ("input_resolution", "trainable_stages")} == configs._SINGLE_VIEW_DEFAULTS[backbone]
    assert not queue.output_dir.exists()


def test_specs_materialize_and_freeze_build(tmp_path):
    _development(tmp_path)
    assert _plan(tmp_path) == 0
    out = tmp_path / "plan"
    data = _read(tmp_path / "dino/paths.json")["datasets"]
    selected = []
    expected = {}
    for (backbone, short), rate in zip(SINGLE_VIEW, (5e-5, 4e-4), strict=True):
        stage = f"sv_{short}"
        spec = _read(out / f"select_{stage}.json")
        selection._validate_spec(spec)
        assert spec["stage"] == stage and spec["seeds"] == list(SEEDS)
        assert (out / spec["manifest_path"]).resolve() == (jobs.REPO_ROOT / data["cub"]["manifest_path"]).resolve()
        assert (out / spec["output_dir"]).resolve() == (tmp_path / "training runs").resolve()
        assert spec["order"] == [f"sv_lr{r:.0e}" for r in RATES]
        assert spec["candidates"] == {label: {str(s): f"cub_{short}_{label}_s{s}" for s in SEEDS}
                                      for label in spec["order"]}
        label = f"sv_lr{rate:.0e}"
        winner = _read(out / (spec["candidates"][label]["17"] + ".json"))
        selected.append({"stage": stage, "chosen": label, "chosen_config": winner})
        for seed in (61, 83):
            name = f"cub_{short}_sv_selected_s{seed}"
            expected[name] = {**winner, "run_name": name, "seed": seed}
            template = _read(out / "sv2" / f"{name}.template.json")
            assert template == {**expected[name], "lr_encoder": f"${{selected:{stage}:lr_encoder}}"}
    templates = sorted((out / "sv2").glob("*.template.json"))
    assert len(templates) == 4
    resolved = selection.materialize(templates, selected, tmp_path / "resolved", "sv_confirm", SETTINGS)
    actual = {j["run_name"]: train.validate_config(j["config_path"]) for j in jobs.load_queue(resolved).jobs}
    assert actual == expected

    spec_path = out / "freeze_v1_spec.json"
    spec = _read(spec_path)
    job_files = [j["config"] for j in _read(out / "rep_main.json")["jobs"]]
    assert spec["job_configs"] == job_files
    assert spec["label"] == "v1" and spec["primary_family"] == [] and spec["test_checkpoints"] == []
    assert spec["statistics"] == {"n_boot": 10000, "rng_seed": 20261210, "alpha": 0.05, "tost_margin_pp": 0.5,
                                  "mean_threshold_pp": 0.5, "required_positive": 4}
    assert {d: (out / p).resolve() for d, p in spec["manifests"].items()} == {
        d: (jobs.REPO_ROOT / entry["manifest_path"]).resolve() for d, entry in data.items()}
    frozen = tmp_path / "frozen-v1.json"
    assert freeze.main(["build", "--spec", str(spec_path), "--out", str(frozen)]) == 0
    v1, _ = freeze.load_frozen(frozen)
    assert v1["label"] == "v1" and set(v1["datasets"]) == {"cub", "aircraft"}
    assert v1["selection_rules"] == spec["selection_rules"]
    assert [j["train_config"] for j in v1["jobs"]] == [
        {k: v for k, v in _read(out / f).items() if k != "output_dir"} for f in job_files]


@pytest.mark.parametrize("fault,expected", [
    ("one_seed", "source configs differ across seeds: different fields method_params"),
    ("source_output", "source configs differ across seeds: different fields output_dir"),
    ("selected_params", "chosen_config and source: different fields method_params"),
    ("extra_oof", "chosen_config and source: different fields view_target_logits_path"),
    ("ferkd_replay", "CUB transfer self-check: different fields method_params"),
    ("control_replay", "CUB transfer self-check: different fields weight_table_path"),
])
def test_reject_source_drift_before_publishing(tmp_path, capsys, fault, expected):
    chosen = _development(tmp_path)
    label = {"ferkd_replay": chosen["ferkd_c1"], "control_replay": "ws_js_match_g1",
             "extra_oof": chosen["B_a"]}.get(fault, chosen["ls_t2"])
    for seed in ((29,) if fault in ("one_seed", "source_output") else SEEDS):
        path = _source_file(tmp_path, label, seed)
        cfg = _read(path)
        if fault == "source_output":
            cfg["output_dir"] += "-other"
        elif fault == "extra_oof":
            cfg["view_target_logits_path"] = configs.oof_view_logits_path(cfg["formal_head_path"])
        elif fault == "control_replay":
            cfg["weight_table_path"] = str(tmp_path / Path(cfg["weight_table_path"]).name)
        elif fault == "ferkd_replay":
            cfg["method_params"]["score_T"] = 6.0
        else:
            cfg["method_params"]["kd_weight"] = 18
        _put(path, cfg)
    if fault == "ferkd_replay":
        path = tmp_path / "cub dev/_selection/ferkd_c1.json"
        result = _read(path)
        result["chosen_config"]["method_params"]["score_T"] = 6.0
        _put(path, result)
    with pytest.raises(SystemExit) as err:
        _plan(tmp_path)
    assert err.value.code == 1 and expected in capsys.readouterr().err
    assert not (tmp_path / "plan").exists()


def test_absent_and_partial_dravd_same(tmp_path, capsys):
    _development(tmp_path, beta=2, same_seeds=())
    assert _plan(tmp_path) == 0
    assert len(jobs.load_queue(tmp_path / "plan/rep_main.json").jobs) == 244
    assert "dravd_same" not in _read(tmp_path / "plan/freeze_v1_spec.json")["selection_rules"]["first_layer_labels"]
    _source_file(tmp_path, "dravd_same", 43).parent.mkdir()
    with pytest.raises(SystemExit) as err:
        _plan(tmp_path)
    assert err.value.code == 1 and "cub_mnv3s_dravd_same_s17/config.json" in capsys.readouterr().err


@pytest.mark.parametrize("stage", ["ferkd_c1", "ls_t2"])
def test_missing_registered_baseline_selection_stops_plan(tmp_path, capsys, stage):
    _development(tmp_path)
    (tmp_path / "cub dev/_selection" / f"{stage}.json").unlink()
    with pytest.raises(SystemExit) as error:
        _plan(tmp_path)
    assert error.value.code == 1 and f"{stage}.json" in capsys.readouterr().err
    assert not (tmp_path / "plan").exists()


def test_baseline_amendment_jobs_and_candidate_maps(tmp_path):
    choices = _development(tmp_path)
    gen = tmp_path / "cub plans"
    queue = jobs.load_queue(gen / "cub_amend_baselines.json")
    ferkd = ["ferkd_true_e0.1_c1", "ferkd_max_e0.1_c1", "ferkd_true_e0.2_c1", "ferkd_max_e0.2_c1"]
    ls = ["ls_kd1", "ls_kd3", "ls_kd9", "ls_kd18", "ls_t2_kd9"]
    selected_a = _read(_source_file(tmp_path, choices["B_a"]))["coef_a"]
    labels = [*ferkd, ls[-1]]
    assert [j["run_name"] for j in queue.jobs] == [f"cub_mnv3s_{label}_s{s}" for label in labels for s in SEEDS]
    for job in queue.jobs:
        cfg = train.validate_config(job["config_path"])
        params = cfg["method_params"]
        assert cfg["coef_a"] == selected_a
        if cfg["method"] == "ferkd":
            assert (params["calib_T"], params["score_T"]) == (1, 0.75)
        else:
            assert cfg["method"] == "ls" and params == {"kd_weight": 9, "T": 2}
    for stage, order in (("ferkd_c1", ferkd), ("ls_t2", ls)):
        spec = _read(gen / f"select_{stage}.json")
        selection._validate_spec(spec)
        assert spec["stage"] == stage and spec["order"] == order
        assert spec["candidates"] == {label: {str(s): f"cub_mnv3s_{label}_s{s}" for s in SEEDS}
                                      for label in order}


def test_transfer_checks_each_frozen_setting_and_target_temperature(tmp_path):
    chosen = _development(tmp_path)
    source = _read(_source_file(tmp_path, chosen["ferkd_c1"]))
    paths = configs.load_paths(tmp_path / "vit/paths.json")
    def transfer(cfg):
        return replicate.transfer(cfg, paths, "aircraft", MOBILE, 61, "t2_ferkd", tmp_path / "runs")

    changed = {"batch_size": 13, "epochs": 21, "lr_head": 0.002, "lr_encoder": 5e-5, "weight_decay": 0.01,
               "drop_last": True, "selection_metric": "accuracy", "coef_b": 0.5}
    for field, value in changed.items():
        with pytest.raises(ValueError, match=f"frozen training settings.*{field}"):
            transfer({**source, field: value})
    report = Path(paths["datasets"]["aircraft"]["teacher_report_path"])
    _put(report, {"formal_raw_temperature": False})
    with pytest.raises(ValueError, match="finite positive"):
        transfer(source)
    _put(report, {})
    with pytest.raises(ValueError, match="missing formal_raw_temperature"):
        transfer(source)
    assert source == _read(_source_file(tmp_path, chosen["ferkd_c1"]))
