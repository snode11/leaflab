from __future__ import annotations

from collections import Counter
from io import BytesIO
import json
import os
from pathlib import Path
import subprocess
import sys

import numpy as np
import pytest

from experiments.ravd import cub_dev, jobs, selection, train
from tests.ravd.test_configs import make_paths


SEEDS = (17, 29, 43)
SETTINGS = {"gpus": [2, 4], "per_gpu": 3, "gpu_hour_budget": 7.5, "num_workers": 0}
QUEUE_ARGS = ["--gpus", "2", "4", "--per-gpu", "3", "--gpu-hour-budget", "7.5", "--num-workers", "0"]


def put(path, value):
    path.write_text(json.dumps(value), encoding="utf-8")
    return path


def get(path):
    return json.loads(path.read_bytes())


def command(root, action, *options):
    settings = [] if action == "step2_templates" else QUEUE_ARGS
    return [action, "--paths", str(root / "paths.json"), "--out", str(root / "cards"), *settings, *options]


def queue_configs(path):
    queue = jobs.load_queue(path)
    assert {key: getattr(queue, key) for key in SETTINGS} == SETTINGS
    result = {job["run_name"]: train.validate_config(job["config_path"]) for job in queue.jobs}
    assert len(result) == len(queue.jobs)
    return result


def check_spec(cards, stage, labels, configs):
    spec = get(cards / f"select_{stage}.json")
    assert set(spec) == {"schema", "stage", "manifest_path", "output_dir", "seeds", "order", "candidates"}
    assert (spec["schema"], spec["stage"], spec["seeds"]) == ("ravd_selection_v1", stage, list(SEEDS))
    assert spec["order"] == labels and set(spec["candidates"]) == set(labels)
    for label in labels:
        runs = {str(seed): f"cub_mnv3s_{label}_s{seed}" for seed in SEEDS}
        assert spec["candidates"][label] == runs
        for seed, name in runs.items():
            config = configs[name]
            assert (config["seed"], config["run_name"]) == (int(seed), name)
            for key in ("manifest_path", "output_dir"):
                assert (cards / spec[key]).resolve() == (jobs.REPO_ROOT / config[key]).resolve()


def baseline_grid(temperature):
    return {
        "dkd": [(f"dkd_beta{b}", {"alpha": 1, "beta": b, "target_mode": "image_label", "warmup_epochs": 1})
                for b in (1, 2, 4, 8)],
        "ls": [(f"ls_kd{w}", {"kd_weight": w}) for w in (1, 3, 9, 18)],
        "sdd": [(f"sdd_{mode}", {"weight_mode": mode}) for mode in ("label", "prediction")],
        "ferkd": [(f"ferkd_{score}_e{eps}", {"score_type": score, "epsilon": eps, "score_T": temperature,
                                            "lower": 0.15, "calib_upper": 0.30, "upper": 0.95,
                                            "apply_to": "local", "denominator": "kept"})
                  for score, eps in (("true", 0.1), ("max", 0.1), ("true", 0.2), ("max", 0.2))],
    }


def synthetic_run_outputs(configs):
    """Give each generated configuration the same two synthetic validation predictions."""
    manifest = jobs.REPO_ROOT / next(iter(configs.values()))["manifest_path"]
    manifest.parent.mkdir(parents=True, exist_ok=True)
    ids = ["val-a", "val-b"]
    put(manifest, {"schema": "ravd_split_manifest_v1", "dataset": "cub", "class_names": ["a", "b"],
                   "records": [{"split": "val", "label": i, "image_id": name} for i, name in enumerate(ids)]})
    archive = BytesIO()
    np.savez(archive, image_ids=ids, labels=[0, 1], fused_probs=[[0.8, 0.2], [0.2, 0.8]])
    for name, config in configs.items():
        directory = jobs.REPO_ROOT / config["output_dir"] / name
        directory.mkdir(parents=True)
        put(directory / "config.json", config)
        record = {"status": "completed", "config_sha256": train.config_sha256(config)}
        put(directory / "run_record.json", record)
        (directory / "val_predictions_selected.npz").write_bytes(archive.getvalue())


@pytest.mark.parametrize("wraw_flag,control_count,total", [("--no-wraw", 12, 84), ("--train-wraw", 15, 87)])
def test_cub_queues_templates_and_all_selection_specs(tmp_path, capsys, wraw_flag, control_count, total):
    paths = get(make_paths(tmp_path))["datasets"]["cub"]
    cards = tmp_path / "cards"
    runs = str(tmp_path / "training runs")
    put(Path(paths["teacher_report_path"]), {"formal_raw_temperature": 3.25})
    assert cub_dev.main(command(tmp_path, "step1", "--output-dir", runs)) == 0
    assert "18 jobs" in capsys.readouterr().out
    first = queue_configs(cards / "cub_step1.json")
    assert len(first) == 18
    assert Counter(c["method"] for c in first.values()) == {"L": 3, "A": 3, "B": 12}
    a_grid = [0.25, 0.5, 1, 2]
    check_spec(cards, "B_a", [f"B_a{a}" for a in a_grid], first)
    first_grid = [(0, "L", "L"), (0, "A", "A")] + [(a, f"B_a{a}", "B") for a in a_grid]
    for a, label, method in first_grid:
        for seed in SEEDS:
            c = first[f"cub_mnv3s_{label}_s{seed}"]
            assert (c["method"], c["coef_a"]) == (method, a)
            assert c["method_params"] == {} and c["weight_table_path"] is None

    assert cub_dev.main(command(tmp_path, "step2_templates", "--output-dir", runs)) == 0
    assert "54 jobs (12 RAVD, 42 baselines)" in capsys.readouterr().out
    templates = sorted(cards.glob("*.template.json"))
    assert len(templates) == 54
    selected_a = put(tmp_path / "B_a_result.json", {"stage": "B_a", "chosen_config": {"coef_a": 2}})
    queue = selection.materialize(templates, [selected_a], tmp_path / "materialized", "cub_step2", SETTINGS)
    second = queue_configs(queue)
    assert len(second) == 54
    for path in templates:
        template = get(path)
        assert template["coef_a"] == "${selected:B_a:coef_a}"
        actual = second[template["run_name"]]
        assert type(actual["coef_a"]) is int and actual == {**template, "coef_a": 2}
    scoring = ["bw_tc_g1", "bw_tc_g0.5", "bw_tc_g2", "js_match_g1"]
    check_spec(cards, "B_w", scoring, second)
    for label in scoring:
        for seed in SEEDS:
            c = second[f"cub_mnv3s_{label}_s{seed}"]
            assert (c["method"], c["method_params"]) == ("weighted", {})
            assert c["weight_table_path"] == str(Path(paths["weights_dir"]) / f"{label}.npz")
    for stage, candidates in baseline_grid(3.25).items():
        check_spec(cards, stage, [label for label, _ in candidates], second)
        for label, params in candidates:
            for seed in SEEDS:
                c = second[f"cub_mnv3s_{label}_s{seed}"]
                assert (c["method"], c["method_params"], c["weight_table_path"]) == (stage, params, None)
    specs = sorted(cards.glob("select_*.json"))
    assert {get(p)["stage"] for p in specs} == {"B_a", "B_w", "dkd", "ls", "sdd", "ferkd"}
    synthetic_run_outputs({**first, **second})
    for spec in specs:
        report = selection.select(spec)
        assert report["ineligible"] == {} and report["chosen"] == get(spec)["order"][0]

    selected_bw = str(Path(runs) / "_selection" / "B_w.json")
    args = command(tmp_path, "step3", "--output-dir", runs, "--selection", selected_bw, wraw_flag)
    assert cub_dev.main(args) == 0
    assert f"{control_count} jobs" in capsys.readouterr().out
    third = queue_configs(cards / "cub_step3.json")
    assert len(third) == control_count and all(c["coef_a"] == 2 for c in third.values())
    assert len(first.keys() | second.keys() | third.keys()) == total


@pytest.mark.parametrize("source", ["absent", "missing_field", "malformed", "zero", "boolean"])
def test_unavailable_temperature_keeps_other_templates_and_can_be_filled_in(tmp_path, capsys, source):
    paths = get(make_paths(tmp_path))["datasets"]["cub"]
    report = Path(paths["teacher_report_path"])
    if source == "malformed":
        report.write_text("{")
    elif source != "absent":
        data = {"missing_field": {}, "zero": {"formal_raw_temperature": 0},
                "boolean": {"formal_raw_temperature": True}}
        put(report, data[source])
    args = command(tmp_path, "step2_templates")
    cards = tmp_path / "cards"
    with pytest.raises(SystemExit) as error:
        cub_dev.main(args)
    assert error.value.code == 1
    streams = capsys.readouterr()
    assert "42 jobs (12 RAVD, 30 baselines)" in streams.out
    assert all(text in streams.err for text in ("FerKD", "--ferkd-score-T", "formal_raw_temperature"))
    assert {get(p)["stage"] for p in cards.glob("select_*.json")} == {"B_w", "dkd", "ls", "sdd"}
    remaining = list(cards.glob("*.template.json"))
    assert len(remaining) == 42 and all(get(p)["method"] != "ferkd" for p in remaining)
    before = {p: p.stat().st_mtime_ns for p in cards.iterdir()}
    assert cub_dev.main([*args, "--ferkd-score-T", "1.75"]) == 0
    assert len(list(cards.glob("*.template.json"))) == 54
    assert all(p.stat().st_mtime_ns == stamp for p, stamp in before.items())
    ferkd = list(cards.glob("*_ferkd_*.template.json"))
    assert len(ferkd) == 12 and all(get(p)["method_params"]["score_T"] == 1.75 for p in ferkd)


def test_module_cli_invalid_explicit_temperature_reports_partial_output(tmp_path):
    paths = get(make_paths(tmp_path))["datasets"]["cub"]
    put(Path(paths["teacher_report_path"]), {"formal_raw_temperature": 3})
    args = command(tmp_path, "step2_templates", "--ferkd-score-T", "invalid")
    run = subprocess.run([sys.executable, "-m", "experiments.ravd.cub_dev", *args],
                         capture_output=True, text=True)
    assert run.returncode == 1 and "42 jobs (12 RAVD, 30 baselines)" in run.stdout
    assert "FerKD" in run.stderr and "invalid" in run.stderr
    assert not list((tmp_path / "cards").glob("*ferkd*"))


def bw_result(root, filename, **fields):
    result = {"schema": "ravd_selection_result_v1", "stage": "B_w",
              "chosen_config": {"coef_a": 0.5, "weight_table_path": str(root / "selected tables" / filename)}}
    return str(put(root / "chosen.json", {**result, **fields}))


@pytest.mark.parametrize("filename,wraw,controls", [
    ("bw_tc_g0.5.npz", True, ["wm_tc_g0.5", "ws_tc_g0.5", "wraw_g0.5"]),
    ("bw_tc_g2.npz", False, ["wm_tc_g2", "ws_tc_g2"]),
    ("js_match_g1.npz", False, ["wm_js_match_g1", "ws_js_match_g1"]),
])
def test_step3_uses_selected_scoring_family_and_gamma(tmp_path, filename, wraw, controls):
    paths = get(make_paths(tmp_path))["datasets"]["cub"]
    selected = bw_result(tmp_path, filename)
    flag = "--train-wraw" if wraw else "--no-wraw"
    assert cub_dev.main(command(tmp_path, "step3", "--selection", selected, flag)) == 0
    configs = queue_configs(tmp_path / "cards" / "cub_step3.json")
    assert len(configs) == (15 if wraw else 12)
    for label in ["Vfixed", *controls, "Vmean"]:
        for seed in SEEDS:
            c = configs[f"cub_mnv3s_{label}_s{seed}"]
            assert c["coef_a"] == 0.5 and c["seed"] == seed and c["method_params"] == {}
            assert c["output_dir"] == str(tmp_path / "cards" / "runs")
            if label in controls:
                assert c["method"] == "weighted"
                assert c["weight_table_path"] == str(Path(paths["weights_dir"]) / f"{label}.npz")
            else:
                assert c["method"] == label and c["weight_table_path"] is None


@pytest.mark.parametrize("filename,flag,error", [
    ("js_match_g1.npz", "--train-wraw", "Wraw tables exist only for the tc"),
    ("wm_tc_g1.npz", "--no-wraw", "weight_table_path"),
    ("bw_tc_g1.0.npz", "--no-wraw", "weight_table_path"),
    ("bw_tc_g4.npz", "--no-wraw", "weight_table_path"),
    ("js_match_g0.5.npz", "--no-wraw", "weight_table_path"),
    ("bw_tc_g1.npz.bak", "--no-wraw", "weight_table_path"),
])
def test_step3_rejects_incompatible_and_unknown_tables(tmp_path, capsys, filename, flag, error):
    make_paths(tmp_path)
    selected = bw_result(tmp_path, filename)
    with pytest.raises(SystemExit) as exc:
        cub_dev.main(command(tmp_path, "step3", "--selection", selected, flag))
    assert exc.value.code == 1 and error in capsys.readouterr().err
    assert not (tmp_path / "cards").exists()


def test_step3_requires_one_diagnostic_decision_and_a_bw_result(tmp_path, capsys):
    make_paths(tmp_path)
    selected = bw_result(tmp_path, "bw_tc_g1.npz", stage="B_a")
    args = command(tmp_path, "step3", "--selection", selected)
    for flags in ([], ["--train-wraw", "--no-wraw"]):
        with pytest.raises(SystemExit) as exc:
            cub_dev.main([*args, *flags])
        assert exc.value.code == 2 and "--train-wraw" in capsys.readouterr().err
    with pytest.raises(SystemExit) as exc:
        cub_dev.main([*args, "--no-wraw"])
    assert exc.value.code == 1 and "stage B_w" in capsys.readouterr().err
    assert not (tmp_path / "cards").exists()


def test_relative_paths_agree_for_queue_training_and_selection(tmp_path, monkeypatch):
    file = make_paths(tmp_path)
    raw = get(file)
    cub = raw["datasets"]["cub"]
    nested = tmp_path / "data" / "nested"
    nested.mkdir(parents=True)
    link = tmp_path / "input_link"
    link.symlink_to(nested, target_is_directory=True)
    cub["manifest_path"] = os.path.relpath(link, jobs.REPO_ROOT) + "/../manifest.json"
    cub["teacher_report_path"] = os.path.relpath(tmp_path / "report.json", jobs.REPO_ROOT)
    put(file, raw)
    put(tmp_path / "report.json", {"formal_raw_temperature": 4.25})
    monkeypatch.chdir(tmp_path)
    common = ["--paths", "paths.json", "--out", "cards"]
    assert cub_dev.main(["step1", *common, *QUEUE_ARGS]) == 0
    cards = tmp_path / "cards"
    first = queue_configs(cards / "cub_step1.json")
    assert all(c["manifest_path"] == cub["manifest_path"] for c in first.values())
    check_spec(cards, "B_a", ["B_a0.25", "B_a0.5", "B_a1", "B_a2"], first)
    synthetic_run_outputs(first)
    assert (nested.parent / "manifest.json").is_file()
    assert selection.select(cards / "select_B_a.json")["chosen_config"]["coef_a"] == 0.25
    assert cub_dev.main(["step2_templates", *common]) == 0
    assert get(cards / "cub_mnv3s_ferkd_max_e0.2_s29.template.json")["method_params"]["score_T"] == 4.25


def test_invalid_queue_settings_do_not_publish_configs(tmp_path, capsys):
    make_paths(tmp_path)
    args = command(tmp_path, "step1")
    args[args.index("--per-gpu") + 1] = "0"
    with pytest.raises(SystemExit) as exc:
        cub_dev.main(args)
    assert exc.value.code == 1 and "per_gpu" in capsys.readouterr().err
    assert not list((tmp_path / "cards").glob("*.json"))


@pytest.mark.parametrize("action", ["step1", "step2_templates", "step3"])
def test_idempotent_publication_and_conflict_preflight(tmp_path, action):
    paths = get(make_paths(tmp_path))["datasets"]["cub"]
    put(Path(paths["teacher_report_path"]), {"formal_raw_temperature": 7})
    options = {"step1": [], "step2_templates": ["--ferkd-score-T", "2.5"],
               "step3": ["--selection", bw_result(tmp_path, "bw_tc_g1.npz"), "--no-wraw"]}
    args = command(tmp_path, action, *options[action])
    cards = tmp_path / "cards"

    def snapshot():
        return {p: (p.read_bytes(), p.stat().st_mtime_ns, p.stat().st_ino) for p in cards.iterdir()}

    assert cub_dev.main(args) == 0
    if action == "step2_templates":
        assert get(cards / "cub_mnv3s_ferkd_true_e0.1_s17.template.json")["method_params"]["score_T"] == 2.5
    before = snapshot()
    assert cub_dev.main(args) == 0 and snapshot() == before
    files = sorted(before)
    files[0].unlink()
    put(files[-1], {"conflicting": "preserve this file"})
    before = snapshot()
    with pytest.raises(SystemExit) as exc:
        cub_dev.main(args)
    assert exc.value.code == 1 and snapshot() == before
