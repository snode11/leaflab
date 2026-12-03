from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import math
from pathlib import Path
import shutil
import subprocess
import sys
from threading import Barrier

import numpy as np
import pytest

from experiments.ravd import jobs, selection, stats, train


SEEDS = (17, 29, 43)
NPZ = "val_predictions_selected.npz"
QUEUE = {"gpus": [0, 1], "per_gpu": 2, "gpu_hour_budget": 10, "num_workers": 4}


def put(path, value):
    path.write_text(json.dumps(value), encoding="utf-8")
    return path


def get(path):
    return json.loads(path.read_bytes())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def make_spec(root, masks=None, *, labels=(0, 0, 1, 1), order=None):
    """Each mask specifies which manifest photographs a seed classifies correctly."""
    root.mkdir(parents=True, exist_ok=True)
    masks = {"early": "1000", "late": "1111"} if masks is None else masks
    labels = np.array(labels)
    classes = max(2, int(labels.max()) + 1)
    ids = [f"photo-{len(labels) - i}" for i in range(len(labels))]
    rows = [{"split": "val", "image_id": name, "label": int(y)} for name, y in zip(ids, labels)]
    rows.insert(1, {"split": "test", "image_id": "test", "label": 0})
    rows.insert(0, {"split": "train", "image_id": "train", "label": 0})
    put(root / "manifest.json", {"schema": "ravd_split_manifest_v1", "dataset": "cub",
                                 "records": rows, "class_names": [f"c{i}" for i in range(classes)]})
    candidates = {}
    for index, (candidate, masks_by_seed) in enumerate(masks.items()):
        candidates[candidate] = {}
        if isinstance(masks_by_seed, str):
            masks_by_seed = [masks_by_seed] * len(SEEDS)
        for seed, mask in zip(SEEDS, masks_by_seed, strict=True):
            name = f"{candidate}-{seed}"
            directory = root / "runs" / name
            directory.mkdir(parents=True)
            candidates[candidate][str(seed)] = name
            config = {
                "run_name": name, "seed": seed, "dataset": "cub", "student_backbone": "mobilenet_v3_small",
                "trainable_stages": None, "method": "ls", "method_params": {"kd_weight": 0.75},
                "coef_a": (index + 1) / 4, "coef_b": 0, "epochs": 1, "batch_size": 2, "drop_last": False,
                "lr_head": 0.01, "lr_encoder": 0.001, "weight_decay": 0.01, "selection_metric": "macro_recall",
                "manifest_path": "manifest.json", "image_root": "images", "teacher_global_cache": "global.npz",
                "teacher_view_cache": "views.npz", "formal_head_path": "head.npz", "weight_table_path": None,
                "pretrained_state_path": "student.pt", "output_dir": str(root / "runs"),
            }
            put(directory / "config.json", config)
            put(directory / "run_record.json", {"status": "completed", "config_sha256": train.config_sha256(config)})
            assert len(mask) == len(labels) and set(mask) <= {"0", "1"}
            pred = np.where(np.array(list(mask)) == "1", labels, (labels + 1) % classes)
            probs = np.full((len(ids), classes), 0.2 / (classes - 1))
            probs[np.arange(len(ids)), pred] = 0.8
            np.savez(directory / NPZ, image_ids=ids, labels=labels, fused_probs=probs, s_over=1 - probs)
    return put(root / "spec.json", {"schema": "ravd_selection_v1", "stage": "ls_a", "output_dir": "runs",
                                    "manifest_path": "manifest.json", "seeds": list(SEEDS),
                                    "order": list(masks) if order is None else order, "candidates": candidates})


def change_config(directory, **changes):
    config = {**get(directory / "config.json"), **changes}
    put(directory / "config.json", config)
    path = directory / "run_record.json"
    put(path, {**get(path), "config_sha256": train.config_sha256(config)})


@pytest.mark.parametrize("early,late,best,chosen", [
    ("10000", "11111", "late", "late"),
    ("11000", "00111", "late", "early"),
], ids=["clear", "below-se"])
def test_selection_rule(tmp_path, early, late, best, chosen):
    path = make_spec(tmp_path, {"late": late, "early": early}, labels=[0] * len(early), order=["early", "late"])
    result = selection.select(path)
    assert (result["best"], result["chosen"]) == (best, chosen)
    chosen_config = get(tmp_path / "runs" / f"{chosen}-29" / "config.json")
    assert result["chosen_config"] == {k: v for k, v in chosen_config.items()
                                       if k not in ("seed", "run_name", "output_dir")}
    if len(early) == 10:
        comparison = result["comparisons"]["early"]
        assert comparison["delta"] == comparison["se"] == 0.1


def test_macro_decides_even_when_top1_and_nll_favor_earlier(tmp_path):
    path = make_spec(tmp_path, {"early": "111110", "late": "100001"}, labels=[0] * 5 + [1])
    report = selection.select(path)
    early, late = (report["candidates"][c]["mean"] for c in ("early", "late"))
    assert early["top1"] > late["top1"] and early["nll"] < late["nll"]
    assert early["macro_recall"] < late["macro_recall"]
    assert report["best"] == report["chosen"] == "late"


def test_first_candidate_strictly_within_its_own_paired_se(tmp_path):
    masks = {"border": "0001110", "simple": "1110000", "near": "1001010", "best": "0001111"}
    report = selection.select(make_spec(tmp_path, masks, labels=[0] * 7))
    assert (report["best"], report["chosen"]) == ("best", "simple")
    comparisons = report["comparisons"]
    assert {c: v["delta"] for c, v in comparisons.items()} == dict.fromkeys(["border", "simple", "near"], 1/7)
    assert comparisons["border"]["se"] == 1/7
    assert comparisons["simple"]["se"] > comparisons["near"]["se"] > 1/7


def test_equal_macro_mean_with_different_per_seed_recalls(tmp_path):
    masks = {"early": ("00000", "10000", "11111"), "late": ("10000", "11000", "11100")}
    report = selection.select(make_spec(tmp_path, masks, labels=[0] * 5))
    assert all(c["mean"]["macro_recall"] == 0.4 for c in report["candidates"].values())
    assert report["best"] == report["chosen"] == "early" and report["comparisons"] == {}


def test_seed_metrics_comparison_and_manifest_order(tmp_path, monkeypatch):
    root = tmp_path / "specs"
    masks = {"last": "0011", "early": ("1110", "1100", "1000"),
             "best": ("1001", "1101", "1111"), "first": "0000"}
    order = ["first", "early", "best", "last"]
    path = make_spec(root, masks, labels=[0, 0, 0, 1], order=order)
    spec = get(path)
    spec["seeds"] = [43, 17, 29]
    put(path, spec)
    monkeypatch.chdir(tmp_path)
    loaded = selection.load_runs(Path("specs/spec.json"))
    assert loaded.labels.tolist() == [0, 0, 0, 1] and loaded.ineligible == {}
    report = selection.select(path)
    assert report == get(root / "runs/_selection/ls_a.json")
    assert report["seeds"] == [43, 17, 29] and report["order"] == order
    assert report["best"] == report["chosen"] == "best"
    assert set(report["comparisons"]) == {"first", "early"}
    best = report["candidates"]["best"]
    nll_by_seed = []
    for seed, macro, hit_count in zip(SEEDS, (2/3, 5/6, 1), (2, 3, 4)):
        nll = -(hit_count * math.log(0.8) + (4 - hit_count) * math.log(0.2)) / 4
        nll_by_seed.append(nll)
        row = best["per_seed"][str(seed)]
        assert row["run_name"] == f"best-{seed}"
        assert row["macro_recall"] == macro and row["top1"] == hit_count / 4
        assert row["nll"] == pytest.approx(nll)
    assert best["mean"] == pytest.approx({"macro_recall": 5/6, "top1": 3/4, "nll": sum(nll_by_seed)/3})
    comparison = report["comparisons"]["early"]
    assert (comparison["delta"], comparison["se"], comparison["singleton_classes"]) == (0.5, 0.0, [1])
    for seed, counts in zip(SEEDS, [(1, 2, 1, 0), (1, 0, 2, 1), (3, 0, 1, 0)]):
        assert comparison["paired_flips"][str(seed)] == dict(zip(stats.PairedFlips._fields, counts))


def test_seed_mean_diff_se_exact_single_and_hand_calculated_three_seeds():
    y = np.array([2, 0, 4, 0, 2, 0])
    differences = np.array([[1, 1, 1, -1, -1, 1], [1, -1, 0, 1, -1, 1], [-1, 1, 1, -1, 0, 0]])
    a = list(np.where(differences > 0, y, (y + 1) % 6))
    b = list(np.where(differences < 0, y, (y + 1) % 6))
    single = selection.seed_mean_diff_se(y, a[:1], b[:1], 6)
    reference = stats.macro_recall_diff_se(y, a[0], b[0], 6)
    assert type(single) is type(reference)
    assert single == reference and single.singleton_classes == reference.singleton_classes == (4,)
    # Class means are 2/9, -1/6, 2/3. The variance contributions are 7/81, 1/4, 0.
    three = selection.seed_mean_diff_se(y, a, b, 6)
    assert type(three) is type(reference) and three.singleton_classes == (4,)
    assert three[0] == 13/54
    assert three[1] == pytest.approx(math.sqrt(109)/54, rel=1e-14, abs=0)
    reverse = selection.seed_mean_diff_se(y, b, a, 6)
    assert reverse == (-three[0], three[1]) and reverse.singleton_classes == (4,)


def test_seed_mean_diff_se_requires_paired_valid_vectors():
    with pytest.raises(ValueError, match="seed count"):
        selection.seed_mean_diff_se([0], [], [], 2)
    with pytest.raises(ValueError, match="seed count"):
        selection.seed_mean_diff_se([0], [[1], [0]], [[0]], 2)
    with pytest.raises(ValueError, match="class index"):
        selection.seed_mean_diff_se([0], [[0], [0], [2]], [[1], [1], [1]], 2)


def test_spec_requires_exact_fields_and_unambiguous_names(tmp_path):
    path = make_spec(tmp_path)
    good = get(path)
    for field in good:
        put(path, {k: v for k, v in good.items() if k != field})
        with pytest.raises(ValueError, match=field):
            selection.load_runs(path)
    path.write_text(json.dumps(good).replace('"17": "early-17"', '"17": "other", "17": "early-17"'))
    with pytest.raises(ValueError, match="duplicate JSON key"):
        selection.load_runs(path)
    for changes in [
        {"extra": 1}, {"schema": "other"}, {"stage": "../stage"}, {"output_dir": ""}, {"manifest_path": None},
        {"order": []}, {"order": ["early", "early"]}, {"order": ["late", "other"]},
        {"order": list("abcde"), "candidates": dict.fromkeys("abcde", good["candidates"]["early"])},
        {"seeds": [17, 29]}, {"seeds": [17, 29, 29]}, {"seeds": [17.0, 29, 43]}, {"seeds": [1, 2, 3]},
        {"candidates": {**good["candidates"], "early": {"17": "early-17", "43": "early-43"}}},
        {"candidates": {**good["candidates"], "early": {**good["candidates"]["early"], "42": "extra"}}},
        {"candidates": {**good["candidates"], "early": {**good["candidates"]["early"], "29": "late-43"}}},
        {"candidates": {**good["candidates"], "early": {**good["candidates"]["early"], "29": "../elsewhere"}}},
    ]:
        put(path, {**good, **changes})
        with pytest.raises(ValueError):
            selection.load_runs(path)


@pytest.mark.parametrize("missing", [None, "run_record.json", "config.json", NPZ, "directory"])
def test_nan_or_missing_run_excludes_whole_candidate_and_keeps_available_hashes(tmp_path, missing):
    path = make_spec(tmp_path)
    run = tmp_path / "runs/late-29"
    record = run / "run_record.json"
    if missing is None:
        put(record, {**get(record), "status": "nan"})
    elif missing == "directory":
        shutil.rmtree(run)
    else:
        (run / missing).unlink()
    report = selection.select(path)
    assert list(report["candidates"]) == ["early"]
    assert report["best"] == report["chosen"] == "early" and report["comparisons"] == {}
    assert set(report["ineligible"]) == {"late"}
    reasons = report["ineligible"]["late"]["late-29"]
    if missing is None:
        assert reasons == ["status=nan"]
    elif missing == "directory":
        assert set(reasons) == {f"missing {f}" for f in ("run_record.json", "config.json", NPZ)}
    else:
        assert reasons == [f"missing {missing}"]
    assert len(report["runs"]) == 6
    assert report["runs"][run.name]["run_record_sha256"] == (sha(record) if record.exists() else None)
    assert report["runs"][run.name]["predictions_sha256"] == (sha(run / NPZ) if (run / NPZ).exists() else None)


def test_all_ineligible_and_unknown_status_fail(tmp_path):
    path = make_spec(tmp_path)
    record = tmp_path / "runs/early-17/run_record.json"
    put(record, {**get(record), "status": "crashed"})
    with pytest.raises(ValueError, match="crashed"):
        selection.select(path)
    put(record, {**get(record), "status": "nan"})
    (tmp_path / "runs/early-17" / NPZ).unlink()
    (tmp_path / "runs/late-43/run_record.json").unlink()
    with pytest.raises(ValueError, match="no eligible configurations") as error:
        selection.select(path)
    assert all(s in str(error.value) for s in ("early-17", "late-43", "status=nan", NPZ, "run_record.json"))
    assert not (tmp_path / "runs/_selection/ls_a.json").exists()


def test_bad_hash_is_fatal_even_with_a_missing_seed_in_same_candidate(tmp_path):
    path = make_spec(tmp_path)
    (tmp_path / "runs/early-17" / NPZ).unlink()
    record = tmp_path / "runs/early-29/run_record.json"
    put(record, {**get(record), "config_sha256": "0" * 64})
    with pytest.raises(ValueError, match="early-29.*config_sha256"):
        selection.select(path)


@pytest.mark.parametrize("changes, message", [
    ({"coef_b": 9}, "configs differ"), ({"seed": 17}, "seed"),
])
def test_run_identity_and_shared_config(tmp_path, changes, message):
    path = make_spec(tmp_path)
    change_config(tmp_path / "runs/early-29", **changes)
    with pytest.raises(ValueError, match=message):
        selection.select(path)


@pytest.mark.parametrize("relocated", [False, True])
def test_duplicate_candidate_training_configs(tmp_path, relocated):
    path = make_spec(tmp_path)
    for seed in SEEDS:
        changes = {"coef_a": 0.25}
        if relocated:
            changes["output_dir"] = "other-mount"
        change_config(tmp_path / "runs" / f"late-{seed}", **changes)
    with pytest.raises(ValueError, match="identical training configs"):
        selection.select(path)


def test_equal_numeric_settings_do_not_count_as_another_candidate(tmp_path):
    path = make_spec(tmp_path)
    for seed in SEEDS:
        change_config(tmp_path / "runs" / f"early-{seed}", coef_a=1, method_params={"kd_weight": 2})
        change_config(tmp_path / "runs" / f"late-{seed}", coef_a=1.0, method_params={"kd_weight": 2.0})
    with pytest.raises(ValueError, match="identical training configs"):
        selection.select(path)


@pytest.mark.parametrize("field", ["image_ids", "labels", "fused_probs"])
def test_predictions_match_manifest_rows_and_class_catalog(tmp_path, field):
    path = make_spec(tmp_path)
    npz = tmp_path / "runs/late-43" / NPZ
    with np.load(npz, allow_pickle=False) as data:
        arrays = dict(data)
    arrays[field] = arrays[field][::-1] if field != "fused_probs" else np.tile([1., 0., 0.], (4, 1))
    np.savez(npz, **arrays)
    with pytest.raises(ValueError, match=field):
        selection.select(path)


def test_report_replay_and_refusal_to_overwrite_changed_evidence(tmp_path):
    path = make_spec(tmp_path)
    original = selection.select(path)
    output = tmp_path / "runs/_selection/ls_a.json"
    reformatted = json.dumps(original, sort_keys=True).encode()
    output.write_bytes(reformatted)
    directory_mtime = output.parent.stat().st_mtime_ns
    assert selection.select(path) == original
    assert output.read_bytes() == reformatted
    assert output.parent.stat().st_mtime_ns == directory_mtime
    record = tmp_path / "runs/early-43/run_record.json"
    put(record, {**get(record), "total_seconds": 1.5})
    with pytest.raises(ValueError, match="different content"):
        selection.select(path)
    assert output.read_bytes() == reformatted


def test_materialize_typed_fields_chosen_config_and_queue_order(tmp_path):
    path = make_spec(tmp_path, {"early": "11000", "late": "00111"}, labels=[0] * 5)
    report = selection.select(path)
    assert report["best"] == "late" and report["chosen"] == "early"
    report_file = tmp_path / "runs/_selection/ls_a.json"
    base = get(tmp_path / "runs/late-17/config.json")
    other_stage = {"stage": "ls_b", "chosen_config": {**report["chosen_config"], "method_params": {"kd_weight": 0.9}}}
    first = put(tmp_path / "one.json", {**base, "run_name": "next-z", "coef_a": "${selected:ls_a:coef_a}",
                "method_params": "${selected:ls_b:method_params}",
                "weight_table_path": "${selected:ls_a:weight_table_path}",
                "drop_last": "${selected:ls_a:drop_last}"})
    second = put(tmp_path / "two.json", {**base, "run_name": "next-a", "seed": 29,
                 "method_params": {"kd_weight": "${selected:ls_a:coef_a}"}})
    out = tmp_path / "cards"
    args = ([first, second], [report_file, other_stage], out, "next", QUEUE)
    q = selection.materialize(*args)
    assert q == out / "next.json"
    one = get(out / "next-z.json")
    assert one["coef_a"] == 0.25 and type(one["coef_a"]) is float
    assert one["method_params"] == {"kd_weight": 0.9}
    assert one["weight_table_path"] is None and one["drop_last"] is False
    assert get(out / "next-a.json")["method_params"] == {"kd_weight": 0.25}
    assert get(q) == {"schema": "ravd_job_queue_v1", "queue_name": "next", **QUEUE,
                      "jobs": [{"config": "next-z.json"}, {"config": "next-a.json"}]}
    loaded = jobs.load_queue(q)
    assert [j["run_name"] for j in loaded.jobs] == ["next-z", "next-a"]
    assert [j["seed"] for j in loaded.jobs] == [17, 29]
    assert loaded.output_dir == tmp_path / "runs"
    before = {p.name: p.read_bytes() for p in out.iterdir()}
    assert selection.materialize(*args) == q
    assert {p.name: p.read_bytes() for p in out.iterdir()} == before


@pytest.mark.parametrize("token, error", [
    ("${selected:absent:coef_a}", "unknown selection stage"),
    ("prefix-${selected:ls_a:coef_a}-suffix", "unresolved"),
])
def test_materialize_rejects_unknown_and_partial_references(tmp_path, token, error):
    report = selection.select(make_spec(tmp_path))
    base = get(tmp_path / "runs/early-17/config.json")
    template = put(tmp_path / "template.json", {**base, "image_root": token})
    out = tmp_path / "cards"
    with pytest.raises(ValueError, match=error):
        selection.materialize([template], [report], out, "next", QUEUE)
    assert not list(out.glob("*.json"))


def test_materialize_rejects_reference_in_substituted_object_and_duplicate_stage(tmp_path):
    report = selection.select(make_spec(tmp_path))
    base = get(tmp_path / "runs/early-17/config.json")
    template = put(tmp_path / "template.json", {**base, "method_params": "${selected:ls_a:method_params}"})
    report["chosen_config"]["method_params"] = {"kd_weight": "${selected:ls_a:coef_a}"}
    out = tmp_path / "cards"
    with pytest.raises(ValueError, match="unresolved"):
        selection.materialize([template], [report], out, "next", QUEUE)
    with pytest.raises(ValueError, match="duplicate selection stage"):
        selection.materialize([template], [report, report], out, "next", QUEUE)
    assert not list(out.glob("*.json"))


@pytest.mark.parametrize("bad", ["config", "template"])
def test_materialize_validates_whole_batch_before_publishing(tmp_path, bad):
    report = selection.select(make_spec(tmp_path))
    base = get(tmp_path / "runs/early-17/config.json")
    out = tmp_path / "cards"
    out.mkdir()
    first = put(tmp_path / "first.json", {**base, "run_name": "first"})
    second = put(tmp_path / "second.json", {**base, "run_name": "second"})
    settings = QUEUE
    if bad == "config":
        put(out / "second.json", {"existing": 1})
    elif bad == "queue":
        put(out / "next.json", {"existing": 2})
    elif bad == "settings":
        settings = {**settings, "gpus": [True]}
    elif bad == "template":
        put(second, {**get(second), "coef_a": "0.25"})
    else:
        put(second, {**get(second), "run_name": "next"})
    before = {p.name: p.read_bytes() for p in out.iterdir()}
    with pytest.raises(ValueError):
        selection.materialize([first, second], [report], out, "next", settings)
    assert {p.name: p.read_bytes() for p in out.iterdir()} == before


def test_concurrent_materialize_publishes_one_consistent_queue(tmp_path):
    report = selection.select(make_spec(tmp_path))
    base = get(tmp_path / "runs/early-17/config.json")
    paths = [put(tmp_path / f"{name}.json", {**base, "run_name": name}) for name in ("first", "second")]
    out = tmp_path / "cards"
    start = Barrier(2)

    def make(path):
        start.wait(timeout=10)
        return selection.materialize([path], [report], out, "next", QUEUE)

    with ThreadPoolExecutor(max_workers=2) as pool:
        attempts = [pool.submit(make, path) for path in paths]
        errors = [attempt.exception(timeout=10) for attempt in attempts]
    assert errors.count(None) == 1
    failure = next(error for error in errors if error is not None)
    assert isinstance(failure, ValueError) and "different content" in str(failure)
    queue = jobs.load_queue(out / "next.json")
    winner = paths[errors.index(None)].stem
    assert [j["run_name"] for j in queue.jobs] == [winner]
    assert {p.name for p in out.iterdir()} == {"next.json", f"{winner}.json"}


def test_module_cli_select_and_materialize(tmp_path):
    path = make_spec(tmp_path)
    command = [sys.executable, "-m", "experiments.ravd.selection"]
    selected = subprocess.run([*command, "select", "--spec", str(path)], check=True, capture_output=True, text=True)
    result_file = tmp_path / "runs/_selection/ls_a.json"
    assert json.loads(selected.stdout) == get(result_file)
    base = get(tmp_path / "runs/early-17/config.json")
    template = put(tmp_path / "template.json", {**base, "run_name": "new", "coef_a": "${selected:ls_a:coef_a}"})
    out = tmp_path / "deck"
    args = [*command, "materialize", "--templates", str(template), "--selection", str(result_file),
            "--out", str(out), "--queue-name", "q", "--gpus", "0", "1", "--per-gpu", "2",
            "--gpu-hour-budget", "10", "--num-workers", "4"]
    made = subprocess.run(args, check=True, capture_output=True, text=True)
    queue = jobs.load_queue(Path(made.stdout.strip()))
    assert (queue.queue_name, queue.gpus, queue.per_gpu, queue.gpu_hour_budget, queue.num_workers) == (
        "q", [0, 1], 2, 10, 4)


def test_job_failed_twice_is_archived_and_excluded_from_selection(tmp_path):
    """A seed whose job exits nonzero twice must not be selected, even with complete artifacts."""
    path = make_spec(tmp_path)
    target = tmp_path / "runs" / "late-17"
    saved = tmp_path / "fixture_outputs"
    target.rename(saved)
    shutil.copy2(saved / "config.json", tmp_path / "candidate.json")
    queue = put(tmp_path / "queue.json", {"schema": "ravd_job_queue_v1", "queue_name": "synthetic", "gpus": [0],
                                          "per_gpu": 1, "gpu_hour_budget": 1, "num_workers": 0,
                                          "jobs": [{"config": "candidate.json"}]})

    def failed_child(config, gpu, workers):
        return [sys.executable, "-B", "-c",
                "import shutil,sys; shutil.copytree(sys.argv[1],sys.argv[2],dirs_exist_ok=True); sys.exit(1)",
                str(saved), str(target)]

    state = jobs.run_queue(queue, command=failed_child, poll_seconds=.01)
    job = state["jobs"][0]
    assert job["status"] == "failed" and [a["exit_code"] for a in job["attempts"]] == [1, 1]
    assert not target.exists() and (tmp_path / "runs" / "late-17.failed1").is_dir()
    report = selection.select(path)
    assert report["chosen"] == "early"
    assert report["ineligible"] == {"late": {"late-17": ["failed (archived as late-17.failed1)"]}}


def test_explicit_failed_record_is_ineligible(tmp_path):
    path = make_spec(tmp_path)
    record = tmp_path / "runs/late-29/run_record.json"
    put(record, {**get(record), "status": "failed"})
    report = selection.select(path)
    assert report["chosen"] == "early"
    assert report["ineligible"]["late"]["late-29"] == ["status=failed"]
