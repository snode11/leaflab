from __future__ import annotations

from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import shlex

import pytest

from experiments.ravd import calibration, configs, jobs, train
from tests.ravd.test_configs import published_config_digest


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, allow_nan=False), encoding="utf-8")
    return path


def path_inventory(tmp_path):
    entries = {}
    for dataset in ("flowers", "cub"):
        data = tmp_path / "training inputs" / dataset
        entries[dataset] = {
            "manifest_path": str(data / "manifest.json"), "teacher_global_cache": str(data / "global.npz"),
            "teacher_view_cache": str(data / "views.npz"), "formal_head_path": str(data / "head.npz"),
            "pretrained_state_path": {"mobilenet_v3_small": str(data / "mobile.pt"), "resnet18": str(data / "rn.pt")},
            "weights_dir": str(data / "weights"), "image_root": str(data / "photos"),
            "teacher_report_path": str(tmp_path / dataset / "teacher_report.json"),
        }
        if dataset == "cub":
            entries[dataset]["pretrained_state_path"].update(
                mobilenet_v3_large=str(data / "large.pt"), efficientnet_b0=str(data / "b0.pt"))
    return {"schema": "ravd_paths_v1", "datasets": entries}


def generate_args(tmp_path):
    paths = path_inventory(tmp_path)
    for dataset, temp in (("flowers", 2.75), ("cub", 1.25)):
        write(Path(paths["datasets"][dataset]["teacher_report_path"]), {"formal_raw_temperature": temp})
    inventory_file = write(tmp_path / "paths.json", paths)
    return ["generate", "--paths", str(inventory_file), "--out", str(tmp_path / "calibration queues"),
            "--gpu", "3", "--num-workers", "0", "--gpu-hour-budget", "7.5"]


def test_generate_all_configs_and_serial_queue_commands(tmp_path, capsys):
    args = generate_args(tmp_path)
    assert calibration.main(args) == 0
    out = tmp_path / "calibration queues"
    lines = [line for line in capsys.readouterr().out.splitlines() if "python -m" in line]
    ks = (1, 2, 4, 6)
    expected = {"smoke": 15, "flowers_b": 1, **{f"throughput_{ds}_k{k}": k
                for ds in ("flowers", "cub") for k in ks}}
    new_queues = {
        f"throughput_cub_{short}_k{k}": (k, backbone, method, resolution, stages)
        for short, backbone, method, resolution, stages in (
            ("rn18", "resnet18", "B", None, ["layer4"]),
            ("mnv3l", "mobilenet_v3_large", "A", 352, 12),
            ("effb0", "efficientnet_b0", "A", 256, 6),
        ) for k in ks
    }
    expected.update({name: values[0] for name, values in new_queues.items()})
    assert len(lines) == len(expected)
    seen = set()
    representatives = {}
    for (name, count), line in zip(expected.items(), lines):
        label, command = line.split("  ", 1)
        assert label == f"{name} ({count} jobs)"
        assert shlex.split(command) == ["python", "-m", "experiments.ravd.jobs", "run", "--queue", str(out / f"{name}.json")]
        q = jobs.load_queue(out / f"{name}.json")
        assert (q.queue_name, q.gpus, q.num_workers, q.gpu_hour_budget) == (name, [3], 0, 7.5)
        assert q.per_gpu == (count if name.startswith("throughput_") else 1)
        configs = [train.validate_config(job["config_path"]) for job in q.jobs]
        assert len(configs) == count
        _, backbone, method, resolution, stages = new_queues.get(name, (count, "mobilenet_v3_small", "B", None, None))
        coef_a = 0 if resolution is not None else 0.25
        for cfg in configs:
            assert cfg["run_name"] not in seen
            seen.add(cfg["run_name"])
            assert (cfg["seed"], cfg["coef_a"], cfg["output_dir"]) == (17, coef_a, str(out / "runs"))
            assert cfg["epochs"] == (20 if name == "flowers_b" else 1)
            assert cfg["dataset"] == ("cub" if name.startswith("throughput_cub_") else "flowers")
            assert cfg["drop_last"] is False and cfg["batch_size"] == 12
        if name == "smoke":
            tables = ["bw_tc_g1.npz", "wraw_match_g1.npz", "wm_tc_g1.npz", "ws_tc_g1.npz"]
            assert [c["method"] for c in configs] == [
                "L", "A", "B", "Vmean", "Vfixed", *(["weighted"] * 4), "dkd", "ls", "sdd", "ferkd", "B", "B"]
            weights = tmp_path / "training inputs" / "flowers" / "weights"
            assert [c["run_name"] for c in configs[5:9]] == [
                f"flowers_mnv3s_smoke_{label}_s17" for label in ("B_w", "Wraw", "Wm", "Ws")]
            assert [c["weight_table_path"] for c in configs] == [*([None] * 5), *(str(weights / t) for t in tables),
                                                                 *([None] * 6)]
            assert all(c["student_backbone"] == "mobilenet_v3_small" and c["trainable_stages"] is None for c in configs[:-2])
            assert (configs[-2]["student_backbone"], configs[-2]["trainable_stages"]) == ("resnet18", ["layer4"])
            assert configs[-1] == {**configs[2], "run_name": "flowers_mnv3s_smoke_B_oof_s17",
                                   "view_target_logits_path": str(Path(configs[2]["formal_head_path"]).with_name("oof_view_logits.npz"))}
            assert [c["method_params"] for c in configs[9:13]] == [
                {"alpha": 1, "beta": 1, "target_mode": "image_label", "warmup_epochs": 1},
                {"kd_weight": 1}, {"weight_mode": "label"},
                {"lower": 0.15, "calib_upper": 0.30, "upper": 0.95, "score_type": "true", "epsilon": 0.1,
                 "denominator": "kept", "apply_to": "local", "score_T": 2.75}]
        else:
            assert all((c["method"], c["method_params"], c["student_backbone"]) == (method, {}, backbone)
                       for c in configs)
            assert all(c["trainable_stages"] == stages for c in configs)
            if resolution is None:
                assert all("input_resolution" not in c for c in configs)
            else:
                assert all(c["input_resolution"] == resolution for c in configs)
            if name.startswith("throughput_"):
                base = configs[0].copy()
                base.pop("run_name")
                reference = representatives.setdefault((base["dataset"], backbone), base)
                assert base == reference
                for i, cfg in enumerate(configs, 1):
                    assert cfg["run_name"].endswith(f"_rep{i}")
                    assert {k: v for k, v in cfg.items() if k != "run_name"} == base
    assert len(seen) == 81
    template = json.loads((out / "workload.template.json").read_bytes())
    assert [(s["dataset"], s["backbone"], s["jobs"], s["epochs"]) for s in template["segments"]] == [
        ("cub", "mobilenet_v3_small", 93, 20), ("cub", "mobilenet_v3_large", 14, 20),
        ("cub", "efficientnet_b0", 14, 20), ("cub", "mobilenet_v3_small", 26, 20),
        ("aircraft", "mobilenet_v3_small", 65, 20), ("cub", "resnet18", 65, 20),
        ("flowers", "mobilenet_v3_small", 1, 20)]
    assert not (out / "runs").exists()


def test_job_hashes_for_smoke_control_and_throughput(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(jobs, "REPO_ROOT", tmp_path)
    inventory = write(Path("paths.json"), path_inventory(Path(".")))
    out = Path("calibration")
    calibration.generate(inventory, out, gpu=3, num_workers=0, gpu_hour_budget=7.5, ferkd_score_T=2.75)
    published = {p.name: p for p in out.glob("*.json") if "run_name" in json.loads(p.read_bytes())}
    published.pop("flowers_mnv3s_smoke_B_oof_s17.json")
    wraw = json.loads(published.pop("flowers_mnv3s_smoke_Wraw_s17.json").read_bytes())
    assert len(published) == 79
    assert published_config_digest(published.values()) == "ffd19e6407406c56c07ea6c4389872514d8241ad0caf955fb29283118a970e1e"
    original_hash = "29995844697566992f7b0ab6812df5d41c523abd302286efeee881fa937d34e1"
    assert train.config_sha256(wraw) != original_hash
    original_table = str(Path(wraw["weight_table_path"]).with_name("wraw_g1.npz"))
    assert train.config_sha256({**wraw, "weight_table_path": original_table}) == original_hash


def test_require_explicit_budget_and_temperature_source(tmp_path, capsys):
    args = generate_args(tmp_path)
    out = tmp_path / "calibration queues"
    with pytest.raises(SystemExit) as exc:
        calibration.main(args[:-2])
    assert exc.value.code == 2 and "--gpu-hour-budget" in capsys.readouterr().err
    (tmp_path / "flowers" / "teacher_report.json").unlink()
    with pytest.raises(SystemExit) as exc:
        calibration.main(args)
    assert exc.value.code == 1 and "--ferkd-score-T" in capsys.readouterr().err
    assert not out.exists()
    assert calibration.main([*args, "--ferkd-score-T", "4.125"]) == 0
    smoke = jobs.load_queue(out / "smoke.json")
    ferkd, = [train.validate_config(job["config_path"]) for job in smoke.jobs if job["method"] == "ferkd"]
    assert ferkd["method_params"]["score_T"] == 4.125


def attempt(start, end, status="completed", gpu=3):
    origin = datetime(2026, 12, 4, tzinfo=timezone.utc)
    return {"start_utc": (origin + timedelta(seconds=start)).isoformat(),
            "end_utc": (origin + timedelta(seconds=end)).isoformat() if end is not None else None,
            "gpu": gpu, "exit_code": 0 if status in ("completed", "nan") else 1, "status": status,
            "log_path": "/training-host/logs/attempt.log", "renamed_dir": None}


def history_epoch(number=1, *, wall=20.0, samples=120, **fields):
    return {"epoch": number, "steps": 10, "samples": samples, "wall_seconds": wall, "order_sha256": "e" * 64,
            "loss_components": {"H": 0.6, "K": 0.3, "V": 0.2, "total": 0.575},
            "val_metrics": {"accuracy": 0.5, "macro_recall": 0.4, "nll": 1.2}, **fields}


def job(root, name, history, *, method="B", dataset=None, backbone="mobilenet_v3_small",
        status="completed", attempts=None, peak=1000, total=23, selected=1):
    digest = hashlib.sha256(name.encode()).hexdigest()
    if dataset is not None:
        base = configs.base_config(path_inventory(root.parent), dataset, backbone, 17, name, root, epochs=1)
        base["run_name"] = name
        config = configs.method_config(base, method, {}, 0.25 if method == "B" else 0)
        digest = train.config_sha256(config)
        if history is not None:
            write(root / name / "config.json", config)
    if history is not None:
        write(root / name / "history.json", history)
        write(root / name / "run_record.json", {
            "config_sha256": digest, "status": status, "selected_epoch": selected, "device": "cuda:3",
            "peak_memory_bytes": peak, "total_seconds": total})
    return {"run_name": name, "config_path": f"/training-host/configs/{name}.json", "config_sha256": digest,
            "method": method, "seed": 17, "status": status,
            "attempts": [attempt(0, 30, status)] if attempts is None else attempts}


def state(root, name, entries, k=1):
    return write(root / "_queue" / name / "jobs.json", {
        "queue_name": name, "queue_sha256": "c" * 64, "jobs": entries, "gpus": [3], "per_gpu": k,
        "num_workers": 0, "gpu_hour_budget": 7.5, "gpu_hours": 0.02, "stop_signal": None})


def test_returned_queue_span_rates_and_measured_epoch_estimates(tmp_path):
    runs, out = tmp_path / "returned data" / "runs", tmp_path / "report"
    retry = {**attempt(0, 3, "crashed"), "renamed_dir": "/training-host/runs/one.crash1"}
    first = job(runs, "one", [history_epoch(wall=15, train_seconds=10, val_seconds=3)],
                dataset="flowers", attempts=[retry, attempt(5, 35)], peak=1500)
    second = job(runs, "two", [history_epoch(wall=20)], dataset="flowers", attempts=[attempt(8, 43)], peak=1700)
    queue = state(runs, "throughput_flowers_k2", [first, second], 2)
    workload = write(tmp_path / "confirmed.json", {"segments": [
        {"dataset": "flowers", "jobs": 5, "epochs": 3}, {"name": "Aircraft", "dataset": "aircraft", "jobs": 65, "epochs": 20}]})
    assert calibration.main(["summarize", "--runs", str(queue.parent), "--out", str(out), "--workload", str(workload)]) == 0
    report = json.loads((out / "calibration_summary.json").read_bytes())
    assert len(report["throughput"]) == 20 and len(report["estimates"]) == 8
    q, = [q for q in report["throughput"] if q["queue_name"] == "throughput_flowers_k2"]
    assert (q["start_utc"], q["end_utc"]) == (retry["start_utc"], second["attempts"][0]["end_utc"])
    assert (q["queue_wall_seconds"], q["total_samples"], q["gpu_count"]) == (43, 240, 1)
    assert q["aggregate_samples_per_second"] == pytest.approx(240 / 43)
    assert q["wave_epoch_seconds"] == 20 and q["max_job_peak_memory_bytes"] == 1700 and q["reason"] is None
    timed, old = (j["epochs"][0] for j in q["jobs"])
    assert (timed["train_seconds"], timed["val_seconds"], timed["train_samples_per_second"]) == (10, 3, 12)
    assert timed["wall_seconds"] == 15 and timed["timing_note"] is None
    assert old["train_seconds"] is old["val_seconds"] is old["train_samples_per_second"] is None
    assert old["timing_note"] == "该记录无分项计时"
    for row in report["estimates"]:
        if (row["dataset"], row["k"]) == ("flowers", 2):
            assert (row["waves"], row["wall_seconds"], row["gpu_hours"], row["reason"]) == (3, 180, 0.05, None)
        else:
            assert row["wall_seconds"] is row["gpu_hours"] is None and row["reason"]
    assert (out / q["state_source"]).resolve() == queue
    md = (out / "calibration_summary.md").read_text()
    for field in ("start_utc", "end_utc", "wall_seconds", "train_seconds", "val_seconds", "该记录无分项计时"):
        assert field in md
    assert md.count("来源文件") == 5
    for source in ("throughput_flowers_k2/jobs.json", "one/history.json", "two/run_record.json", "confirmed.json"):
        assert source in md
    again = calibration.summarize([runs.parent, runs], out)
    assert again["throughput"] == report["throughput"] and again["estimates"] == []


def test_workload_uses_dataset_backbone_and_k_from_returned_jobs(tmp_path):
    runs, out = tmp_path / "runs", tmp_path / "report"
    queues = (
        ("throughput_cub_rn18_k1", "mobilenet_v3_small", "B", [7]),
        ("throughput_flowers_k1", "resnet18", "B", [11]),
        ("throughput_cub_effb0_k1", "mobilenet_v3_large", "A", [19]),
        ("throughput_cub_effb0_k2", "efficientnet_b0", "A", [9, 13]),
    )
    for queue, backbone, method, durations in queues:
        entries = [job(runs, f"{backbone}_{i}", [history_epoch(wall=seconds)], dataset="cub",
                       backbone=backbone, method=method) for i, seconds in enumerate(durations)]
        state(runs, queue, entries, k=len(entries))
    segments = [{"dataset": "cub"}, {"dataset": "cub", "backbone": "resnet18"},
                {"dataset": "cub", "backbone": "mobilenet_v3_large"}, {"dataset": "cub", "backbone": "efficientnet_b0"},
                {"dataset": "aircraft"}, {"dataset": "flowers", "backbone": "resnet18"},
                {"dataset": "cub", "backbone": "uncalibrated_student"}]
    workload = write(tmp_path / "workload.json", [{**s, "jobs": 3, "epochs": 2} for s in segments])
    report = calibration.summarize([runs], out, workload=workload)
    throughput = {q["queue_name"]: q for q in report["throughput"]}
    for queue, backbone, method, durations in queues:
        row = throughput[queue]
        assert (row["dataset"], row["backbone"], row["method"]) == ("cub", backbone, method)
        assert row["wave_epoch_seconds"] == max(durations) and row["reason"] is None
        for run in row["jobs"]:
            assert (run["backbone"], run["method"]) == (backbone, method)
            assert runs / run["run_name"] / "config.json" in [(out / path).resolve() for path in run["sources"]]

    expected = {("cub", "mobilenet_v3_small", 1): (7, 42), ("cub", "resnet18", 1): (11, 66),
                ("cub", "mobilenet_v3_large", 1): (19, 114), ("cub", "efficientnet_b0", 2): (13, 52)}
    assert len(report["estimates"]) == len(segments) * 4
    observed = {}
    for row in report["estimates"]:
        key = row["dataset"], row["backbone"], row["k"]
        if key in expected:
            observed[key] = row["wave_epoch_seconds"], row["wall_seconds"]
            assert row["gpu_hours"] == row["wall_seconds"] / 3600 and row["reason"] is None
        else:
            assert row["wave_epoch_seconds"] is row["wall_seconds"] is row["gpu_hours"] is None
            assert row["reason"]
    assert observed == expected
    md = (out / "calibration_summary.md").read_text()
    assert "| cub | mobilenet_v3_large | A | 1 |" in md and "| 作业段 | 数据集 | 骨干 |" in md


def test_explicit_workload_backbone_requires_a_nonempty_name(tmp_path):
    for backbone in (None, [], " "):
        workload = write(tmp_path / "workload.json", [{"dataset": "cub", "backbone": backbone, "jobs": 1, "epochs": 1}])
        with pytest.raises(ValueError, match="backbone"):
            calibration.summarize([tmp_path], tmp_path / "report", workload=workload)


@pytest.mark.parametrize("change,reason", [
    ("missing_config", "缺少 config.json"), ("digest", "config_sha256"), ("ledger_method", "method"),
    ("mixed_backbones", "student_backbone"), ("mixed_methods", "method"),
])
def test_unverified_or_mixed_job_configs_cannot_supply_estimates(tmp_path, change, reason):
    runs = tmp_path / "runs"
    first = job(runs, "one", [history_epoch()], dataset="cub", backbone="mobilenet_v3_large", method="A")
    second = job(runs, "two", [history_epoch()], dataset="cub",
                 backbone="efficientnet_b0" if change == "mixed_backbones" else "mobilenet_v3_large",
                 method="L" if change == "mixed_methods" else "A")
    saved = runs / "two" / "config.json"
    if change == "missing_config":
        saved.unlink()
    if change == "digest":
        write(saved, {**json.loads(saved.read_bytes()), "input_resolution": 224})
    if change == "ledger_method":
        second["method"] = "B"
    state(runs, "throughput_cub_mnv3l_k2", [first, second], k=2)
    workload = write(tmp_path / "workload.json",
                     [{"dataset": "cub", "backbone": "mobilenet_v3_large", "jobs": 2, "epochs": 20}])
    report = calibration.summarize([runs], tmp_path / "report", workload=workload)
    q, = [q for q in report["throughput"] if q["queue_name"] == "throughput_cub_mnv3l_k2"]
    assert q["aggregate_samples_per_second"] is None and reason in q["reason"]
    if change == "ledger_method":
        assert q["method"] == q["jobs"][1]["method"] == "A"
    estimate, = [r for r in report["estimates"] if r["k"] == 2]
    assert estimate["wall_seconds"] is estimate["gpu_hours"] is None and reason in estimate["reason"]


def test_multiple_measured_queues_for_same_workload_slot_are_ambiguous(tmp_path):
    runs = tmp_path / "runs"
    for name, queue in (("one", "throughput_cub_k1"), ("two", "throughput_cub_rn18_k1")):
        state(runs, queue, [job(runs, name, [history_epoch()], dataset="cub", backbone="resnet18")])
    workload = write(tmp_path / "workload.json", [{"dataset": "cub", "backbone": "resnet18", "jobs": 1, "epochs": 1}])
    report = calibration.summarize([runs], tmp_path / "out", workload=workload)
    estimate, = [r for r in report["estimates"] if r["k"] == 1]
    assert estimate["wall_seconds"] is estimate["gpu_hours"] is None and "多个有效标定队列" in estimate["reason"]


def test_smoke_finiteness_ferkd_and_selected_flowers_validation(tmp_path):
    runs = tmp_path / "runs"
    counts = {"dropped": 100, "calibrated": 200, "kept": 900}
    good = job(runs, "ferkd", [history_epoch(ferkd_counts=counts, loss_components={"ferkd": 0.5, "total": 1})],
               method="ferkd", peak=2048, total=26)
    failed = history_epoch(failed_batch=2, nonfinite=["K", "total"], samples=12, steps=1, val_metrics=None)
    bad = job(runs, "bad", [failed], status="nan", selected=None)
    validation_nan = job(runs, "val_nan", [history_epoch(nonfinite=["val_fused_probs_or_nll"], val_metrics=None)],
                         status="nan", selected=None)
    pending = job(runs, "waiting", None, status="budget_stopped", attempts=[])
    state(runs, "smoke", [good, bad, validation_nan, pending])
    history = [history_epoch(i) for i in range(1, 21)]
    history[1]["val_metrics"] = {"accuracy": 0.75, "macro_recall": 0.8, "nll": 0.6}
    state(runs, "flowers_b", [job(runs, "control", history, selected=2, total=450, attempts=[attempt(0, 465)])])
    out = tmp_path / "summary"
    report = calibration.summarize([runs / "_queue"], out)
    passed, nan, val, missing = report["smoke"]["jobs"]
    assert (passed["status"], passed["peak_memory_bytes"], passed["total_seconds"]) == ("completed", 2048, 26)
    assert passed["epochs"][0]["ferkd_counts"] == counts and passed["epochs"][0]["all_losses_finite"] is True
    failed_epoch, = nan["epochs"]
    assert nan["status"] == "nan" and failed_epoch["all_losses_finite"] is False
    assert failed_epoch["loss_components_finite"] == {"H": True, "K": False, "V": True, "total": False}
    assert failed_epoch["failed_batch"] == 2
    assert val["status"] == "nan" and val["epochs"][0]["all_losses_finite"] is True
    assert missing["status"] == "budget_stopped" and missing["epochs"] == [] and missing["total_seconds"] is None
    assert missing["notes"] == ["缺少 run_record.json", "缺少 history.json"]
    control, = report["flowers_b"]["jobs"]
    assert len(control["epochs"]) == 20 and control["selected_epoch"] == 2
    assert control["selected_val_metrics"] == history[1]["val_metrics"]
    md = (out / "calibration_summary.md").read_text()
    for token in ("K=非有限", "H=有限", "失败批次 2", "val_fused_probs_or_nll", "budget_stopped", "0.75"):
        assert token in md


@pytest.mark.parametrize("timing,rate,val", [
    ({}, None, None), ({"train_seconds": 10}, 12, None), ({"val_seconds": 3}, None, 3),
])
def test_optional_clocks_are_independent_of_each_other_and_the_estimate(tmp_path, timing, rate, val):
    runs = tmp_path / "runs"
    state(runs, "throughput_cub_k1", [job(runs, "cub", [history_epoch(**timing)], dataset="cub")])
    workload = write(tmp_path / "plan.json", [{"dataset": "cub", "jobs": 2, "epochs": 3}])
    report = calibration.summarize([runs], tmp_path / "out", workload=workload)
    q, = [r for r in report["throughput"] if r["queue_name"] == "throughput_cub_k1"]
    e, = q["jobs"][0]["epochs"]
    assert (e["train_samples_per_second"], e["val_seconds"]) == (rate, val)
    assert "该记录无分项计时" in e["timing_note"] and q["aggregate_samples_per_second"] == 4
    assert report["estimates"][0]["wall_seconds"] == 120


@pytest.mark.parametrize("change,reason", [
    ("disjoint", "同时运行"), ("open", "end_utc"), ("failed", "未完成"), ("wrong_gpu", "GPU"),
    ("missing_record", "缺少 run_record.json"), ("missing_epoch_clock", "wall_seconds"), ("cached", "本次完成尝试"),
    ("missing_samples", "samples"),
])
def test_unmeasured_concurrency_cannot_supply_estimates(tmp_path, change, reason):
    runs = tmp_path / "runs"
    start = 30 if change == "disjoint" else 1
    one = job(runs, "one", [history_epoch()], dataset="cub")
    if change == "failed":
        two = job(runs, "two", None, status="failed", attempts=[attempt(1, 8, "crashed"), attempt(9, 20, "crashed")])
    else:
        end = {"open": None, "cached": 2}.get(change, 60)
        two = job(runs, "two", [history_epoch()], dataset="cub",
                  attempts=[attempt(start, end, gpu=4 if change == "wrong_gpu" else 3)])
    if change == "missing_record":
        (runs / "two" / "run_record.json").unlink()
    if change in ("missing_epoch_clock", "missing_samples"):
        e = history_epoch()
        del e["wall_seconds" if change == "missing_epoch_clock" else "samples"]
        write(runs / "two" / "history.json", [e])
    state(runs, "throughput_cub_k2", [one, two], k=2)
    workload = write(tmp_path / "workload.json", [{"dataset": "cub", "jobs": 4, "epochs": 2}])
    rep = calibration.summarize([runs], tmp_path / "out", workload=workload)
    row, = [r for r in rep["estimates"] if r["k"] == 2]
    assert row["wall_seconds"] is row["gpu_hours"] is None and reason in row["reason"]
    q, = [r for r in rep["throughput"] if r["queue_name"] == "throughput_cub_k2"]
    if change == "missing_epoch_clock":
        assert q["aggregate_samples_per_second"] == 4
    else:
        assert q["aggregate_samples_per_second"] is None
