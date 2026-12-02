"""Generate single-GPU RAVD calibration queues and summarize returned training artifacts."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import math
import os
from pathlib import Path
import shlex
from urllib.parse import quote

from . import configs, cub_dev, jobs, selection, train, weight_tables
from .evaluate import atomic_output, write_json
from .objectives import FERKD_COUNTS


_KS = (1, 2, 4, 6)
_DEFAULT_BACKBONE = "mobilenet_v3_small"
# RAVD_EXECUTION_PLAN.md §10 and RAVD_CONFIG_V0.md §8.
_BENCHMARK_METHODS = {
    _DEFAULT_BACKBONE: "B",
    "resnet18": "B",
    "mobilenet_v3_large": "A",
    "efficientnet_b0": "A",
}
_BENCHMARKS = {
    **{f"throughput_{dataset}_k{k}": (dataset, _DEFAULT_BACKBONE, k)
       for dataset in ("flowers", "cub") for k in _KS},
    **{f"throughput_cub_{configs._BACKBONES[backbone]}_k{k}": ("cub", backbone, k)
       for backbone in _BENCHMARK_METHODS if backbone != _DEFAULT_BACKBONE for k in _KS},
}
_QUEUES = ("smoke", "flowers_b", *_BENCHMARKS)
_TEMPLATE = "workload.template.json"
_PLAN = "docs/research/RAVD_EXECUTION_PLAN.md §6"
_FIELDS = {
    "smoke": "逐轮有限性取 history.json 的 loss_components 和 nonfinite，"
             "FerKD 计数取 ferkd_counts。作业耗时与峰值显存取 run_record.json 的 total_seconds 和 peak_memory_bytes。",
    "queue": "队列墙钟取 jobs.json 中所有 attempts[].end_utc 的最大值减去所有 attempts[].start_utc 的最小值，"
             "包含重试。合计图/秒为各完成作业 history.json 的 samples 之和除以队列墙钟。"
             "同卡并发由各作业完成尝试的进程时间区间交集核对。实测的数据集、骨干与方法取自作业的 config.json。"
             "缺少 jobs.json 的行列出计划配置。",
    "job": "单作业图/秒为 history.json 的 samples / train_seconds。验证秒数取 val_seconds，"
           "训练与验证合计秒数取 wall_seconds。峰值显存为单进程 peak_memory_bytes，队列表取各进程峰值的最大值。",
    "estimate": "每段使用同一数据集、骨干和并发数的标定。每批 epoch 秒数取该并发组最大的 history.json "
                "wall_seconds（训练与验证）。墙钟秒数 = 向上取整(作业数 / k) × 每作业轮数 × 每批 epoch 秒数，"
                "末批沿用同一并发档。GPU 小时 = 墙钟秒数 × jobs.json 中的占用卡数 / 3600。估算覆盖训练与验证。",
}


def _workload_template(epochs):
    segments = [
        ("CUB 开发（MobileNet）", "cub", _DEFAULT_BACKBONE, 93),
        ("等算力单视角学生（MobileNetV3-Large）", "cub", "mobilenet_v3_large", 14),
        ("等算力单视角学生（EfficientNet-B0）", "cub", "efficientnet_b0", 14),
        ("CUB 五种子补跑（MobileNet）", "cub", _DEFAULT_BACKBONE, 26),
        ("Aircraft 复现（MobileNet）", "aircraft", _DEFAULT_BACKBONE, 65),
        ("CUB 复现（ResNet-18）", "cub", "resnet18", 65),
        ("Flowers 新管线对照", "flowers", _DEFAULT_BACKBONE, 1),
    ]
    return {"source": _PLAN, "note": "作业数取上限。每个单视角骨干各跑 4 个配置 × 3 个种子，选定配置后补 2 个种子。",
            "segments": [{"name": name, "dataset": dataset, "backbone": backbone, "jobs": count, "epochs": epochs}
                         for name, dataset, backbone, count in segments]}


def generate(paths_file, out, *, gpu, num_workers, gpu_hour_budget, ferkd_score_T=None):
    """Publish jobs-compatible JSON and print launch commands in serial queue order."""
    paths = configs.load_paths(paths_file)
    if not {"flowers", "cub"} <= paths["datasets"].keys():
        raise ValueError("calibration requires flowers and cub in the paths file")
    flowers = paths["datasets"]["flowers"]
    try:
        score_t = cub_dev._ferkd_temperature(ferkd_score_T, flowers["teacher_report_path"])
    except (OSError, ValueError) as exc:
        raise ValueError(f"Flowers FerKD requires --ferkd-score-T or formal_raw_temperature: {exc}") from exc
    out = Path(out)
    runs = out / "runs"
    run_root = runs if runs.is_absolute() else os.path.relpath(runs, jobs.REPO_ROOT)

    def config(dataset, label, method, params=None, *, epochs, table=None, backbone=_DEFAULT_BACKBONE,
               rep=None, **overrides):
        base = configs.base_config(paths, dataset, backbone, 17, label, run_root, epochs=epochs, **overrides)
        if rep is not None:
            base["run_name"] += f"_rep{rep}"
        coef_a = configs._SINGLE_VIEW_COEF_A if "input_resolution" in base else 0.25
        return configs.method_config(base, method, params or {}, coef_a, table)

    smoke = [config("flowers", "smoke_" + m, m, epochs=1) for m in ("L", "A", "B", "Vmean", "Vfixed")]
    for label, kind in (("B_w", "bw_tc"), ("Wraw", "wraw_match"), ("Wm", "wm_tc"), ("Ws", "ws_tc")):
        smoke.append(config("flowers", "smoke_" + label, "weighted", epochs=1,
                            table=weight_tables.table_filename(kind, 1)))
    baselines = {
        "dkd": {**cub_dev._DKD_FIXED, "beta": 1},
        "ls": {"kd_weight": 1},
        "sdd": {"weight_mode": "label"},
        "ferkd": {**cub_dev._FERKD_FIXED, "score_type": "true", "epsilon": 0.1, "score_T": score_t},
    }
    smoke.extend(config("flowers", "smoke_" + m, m, params, epochs=1) for m, params in baselines.items())
    smoke.append(config("flowers", "smoke_B", "B", backbone="resnet18", epochs=1))
    smoke.append(config("flowers", "smoke_B_oof", "B", epochs=1,
                        view_target_logits_path=configs.oof_view_logits_path(flowers["formal_head_path"])))
    control = config("flowers", "control_B", "B", epochs=20)
    groups = {"smoke": (1, smoke), "flowers_b": (1, [control])}
    for name, (dataset, backbone, k) in _BENCHMARKS.items():
        method = _BENCHMARK_METHODS[backbone]
        groups[name] = (k, [config(dataset, f"throughput_k{k}_{method}", method, backbone=backbone, epochs=1, rep=i)
                            for i in range(1, k + 1)])

    print("推荐顺序（同一张卡，每个队列结束后再启动下一个）")
    for name, (k, group) in groups.items():
        files = {cfg["run_name"] + ".json": cfg for cfg in group}
        queue_file = name + ".json"
        files[queue_file] = {"schema": "ravd_job_queue_v1", "queue_name": name, "gpus": [gpu],
                             "per_gpu": k, "gpu_hour_budget": gpu_hour_budget, "num_workers": num_workers,
                             "jobs": [{"config": filename} for filename in files]}
        selection._publish(out, files, queue=queue_file)
        command = shlex.join(["python", "-m", "experiments.ravd.jobs", "run", "--queue", str(out / queue_file)])
        print(f"{name} ({len(group)} jobs)  {command}")
    selection._publish(out, {_TEMPLATE: _workload_template(control["epochs"])})
    print(f"回传 {runs}。作业清单模板 {out / _TEMPLATE}，确认后用 --workload 指定。")


def _state_files(directories):
    found = {}
    for folder in map(Path, directories):
        if not folder.is_dir():
            raise ValueError(f"queue output directory does not exist: {folder}")
        if folder.parent.name == "_queue":
            paths = [folder / "jobs.json"]
        else:
            queue_root = folder if folder.name == "_queue" else folder / "_queue"
            paths = [*queue_root.glob("*/jobs.json"), *(folder / "runs" / "_queue").glob("*/jobs.json")]
        for path in paths:
            name = path.parent.name
            if name in _QUEUES and path.is_file():
                path = path.resolve()
                if name in found and found[name] != path:
                    raise ValueError(f"two different jobs.json files for {name}: {found[name]}, {path}")
                found[name] = path
    return found


def _number(value):
    return value if type(value) in (int, float) and math.isfinite(value) and value >= 0 else None


def _count(value):
    return value if type(value) is int and value >= 0 else None


def _epoch(entry):
    components = {key: math.isfinite(v) if type(v) in (int, float) else None
                  for key, v in entry.get("loss_components", {}).items()}
    invalid = entry.get("nonfinite", [])
    # A failed minibatch is excluded from the means. Its flags still apply to this epoch.
    components.update({key: False for key in invalid if key != "val_fused_probs_or_nll"})
    finite = None
    if False in components.values():
        finite = False
    elif components and None not in components.values():
        finite = True
    counts = entry.get("ferkd_counts")
    samples = _count(entry.get("samples"))
    train_sec, val_sec = (_number(entry.get(key)) for key in ("train_seconds", "val_seconds"))
    missing = [key for key in ("train_seconds", "val_seconds") if entry.get(key) is None]
    notes = []
    if missing:
        detail = f"（{missing[0]}）" if len(missing) == 1 else ""
        notes.append("该记录无分项计时" + detail)
    for key, value in (("train_seconds", train_sec), ("val_seconds", val_sec)):
        if key not in missing and (value is None or (key == "train_seconds" and value == 0)):
            notes.append(f"{key} 无有效计时")
    return {"epoch": entry["epoch"], "samples": samples, "wall_seconds": _number(entry.get("wall_seconds")),
            "train_seconds": train_sec, "val_seconds": val_sec,
            "train_samples_per_second": samples / train_sec if samples is not None and train_sec else None,
            "timing_note": "，".join(notes) or None, "loss_components_finite": components,
            "all_losses_finite": finite, "nonfinite": invalid, "failed_batch": entry.get("failed_batch"),
            "ferkd_counts": {k: _count(counts.get(k)) for k in FERKD_COUNTS} if counts is not None else None}


def _read_job(root, job, out, *, throughput):
    name = job["run_name"]
    if not name or Path(name).name != name or name in (".", "..", "_queue"):
        raise ValueError(f"invalid run_name in jobs.json: {name!r}")
    sources, notes = [], []

    def artifact(filename, empty):
        path = root / name / filename
        try:
            value = selection._json(path.read_bytes())
        except FileNotFoundError:
            notes.append(f"缺少 {filename}")
            return empty
        sources.append(os.path.relpath(path, out))
        if not isinstance(value, type(empty)):
            raise ValueError(f"invalid {filename} in {path}")
        return value

    record = artifact("run_record.json", {})
    history = artifact("history.json", [])
    identity = {"method": job["method"]}
    if throughput:
        config = artifact("config.json", {})
        identity = {"dataset": config.get("dataset"), "backbone": config.get("student_backbone"),
                    "method": config.get("method")}
        if config and train.config_sha256(config) != job.get("config_sha256"):
            notes.append("config.json 与 jobs.json 的 config_sha256 不一致")
        if config and any(config.get(key) != job[key] for key in ("run_name", "seed", "method")):
            notes.append("config.json 与 jobs.json 的 run_name、seed 或 method 不一致")
    if record and record.get("status") != job["status"]:
        notes.append("run_record.json 与 jobs.json 的 status 不一致")
    if record and record.get("config_sha256") != job.get("config_sha256"):
        notes.append("run_record.json 与 jobs.json 的 config_sha256 不一致")
    selected = record.get("selected_epoch")
    metrics = next((e.get("val_metrics") for e in history if e["epoch"] == selected), None)
    return {"run_name": name, **identity, "status": job["status"],
            "record_status": record.get("status"), "epochs": [_epoch(e) for e in history],
            "selected_epoch": selected, "selected_val_metrics": {
                key: _number(metrics.get(key)) for key in ("macro_recall", "accuracy", "nll")} if metrics else None,
            "peak_memory_bytes": _count(record.get("peak_memory_bytes")),
            "total_seconds": _number(record.get("total_seconds")), "notes": notes, "sources": sources}


def _queue(name, path, out):
    if path is None:
        return {"queue_name": name, "jobs": [], "state_source": None,
                "reason": f"缺少 {name} 的 jobs.json"}, None
    state = selection._json(path.read_bytes())
    if state["queue_name"] != name or len({j["run_name"] for j in state["jobs"]}) != len(state["jobs"]):
        raise ValueError(f"inconsistent queue or duplicate run_name in {path}")
    root = path.parents[2]  # <run root>/_queue/<queue name>/jobs.json
    runs = [_read_job(root, job, out, throughput=name in _BENCHMARKS) for job in state["jobs"]]
    return {"queue_name": name, "jobs": runs,
            "state_source": os.path.relpath(path, out), "reason": None}, state


def _timestamp(value):
    stamp = datetime.fromisoformat(value)
    if stamp.utcoffset() is None:
        raise ValueError("jobs.json timestamps require a UTC offset")
    return stamp.astimezone(timezone.utc)


def _window(state, row):
    """Return an eligibility reason, keeping the full queue span even for disjoint attempts."""
    group, k, gpus = state["jobs"], row["k"], state.get("gpus")
    if len(group) != k or state.get("per_gpu") != k or not isinstance(gpus, list) or len(gpus) != 1:
        return "作业数、per_gpu 或单卡设置与该并发档不符"
    if any(not job.get("attempts") or job["status"] in ("pending", "running") for job in group):
        return "存在未启动或未结束的作业"
    starts, ends, final_starts, final_ends = [], [], [], []
    for job in group:
        for attempt in job["attempts"]:
            try:
                start, end = (_timestamp(attempt[key]) for key in ("start_utc", "end_utc"))
            except (KeyError, TypeError, ValueError):
                return "attempt 缺少有效的 start_utc 或 end_utc"
            if end <= start or attempt.get("gpu") != gpus[0]:
                return "attempt 时间区间或 GPU 与单卡标定不符"
            starts.append(start)
            ends.append(end)
        final_starts.append(start)
        final_ends.append(end)
    first, last = min(starts), max(ends)
    row.update(start_utc=first.isoformat(), end_utc=last.isoformat(), gpu_count=len(gpus),
               queue_wall_seconds=(last - first).total_seconds())
    if any(job["status"] != "completed" or job["attempts"][-1].get("status") != "completed" for job in group):
        return "存在未完成的作业"
    if max(final_starts) >= min(final_ends):
        return "各完成尝试未在同一张卡上同时运行"
    for run, start, end in zip(row["jobs"], final_starts, final_ends):
        elapsed = (end - start).total_seconds()
        durations = [run["total_seconds"], *(e["wall_seconds"] for e in run["epochs"])]
        if any(value is not None and value > elapsed for value in durations):
            return f"{run['run_name']} 的训练记录耗时超过本次完成尝试的墙钟"
    return None


def _benchmark(queue, state, dataset, backbone, k):
    row = {**queue, "dataset": dataset, "backbone": backbone, "method": _BENCHMARK_METHODS[backbone],
           "k": k, "gpu_count": None, "start_utc": None, "end_utc": None,
           "queue_wall_seconds": None, "total_samples": None, "aggregate_samples_per_second": None,
           "max_job_peak_memory_bytes": None, "wave_epoch_seconds": None}
    if state is None:
        return row
    runs = queue["jobs"]
    for key in ("dataset", "backbone", "method"):
        value = runs[0][key] if runs else None
        row[key] = value if isinstance(value, str) and all(run[key] == value for run in runs) else None
    row["reason"] = _window(state, row)
    peaks = [r["peak_memory_bytes"] for r in runs]
    if len(peaks) == k and None not in peaks:
        row["max_job_peak_memory_bytes"] = max(peaks)
    if row["reason"]:
        return row
    for run, job in zip(runs, state["jobs"]):
        if run["notes"] or run["record_status"] != "completed" or job["seed"] != 17:
            detail = "，".join(run["notes"]) or "缺少一致的种子 17 完成记录"
            row["reason"] = f"{run['run_name']} {detail}"
            return row
        epochs = run["epochs"]
        if (len(epochs) != 1 or epochs[0]["epoch"] != 1 or epochs[0]["nonfinite"]
                or epochs[0]["all_losses_finite"] is False):
            row["reason"] = f"{run['run_name']} 缺少完整的单轮训练与验证"
            return row
    if not all((row["dataset"], row["backbone"], row["method"])):
        row["reason"] = "作业配置的 dataset、student_backbone 或 method 缺失或不一致"
        return row
    if row["method"] != _BENCHMARK_METHODS.get(row["backbone"]):
        row["reason"] = f"{row['backbone']} 的 {row['method']} 不属于吞吐标定的代表配置"
        return row
    epochs = [run["epochs"][0] for run in runs]
    missing = []
    if all(e["samples"] for e in epochs):
        row["total_samples"] = sum(e["samples"] for e in epochs)
        row["aggregate_samples_per_second"] = row["total_samples"] / row["queue_wall_seconds"]
    else:
        missing.append("history.json 缺少有效的 samples")
    if all(e["wall_seconds"] for e in epochs):
        row["wave_epoch_seconds"] = max(e["wall_seconds"] for e in epochs)
    else:
        missing.append("history.json 缺少有效的 wall_seconds")
    row["reason"] = "，".join(missing) or None
    return row


def _workload_key(row):
    if row["reason"] and (row["dataset"] is None or row["backbone"] is None):
        # A queue without a common identity can only explain a gap in its scheduled slot.
        return _BENCHMARKS[row["queue_name"]]
    return row["dataset"], row["backbone"], row["k"]


def _estimates(path, benchmarks):
    if path is None:
        return []
    raw = selection._json(Path(path).read_bytes())
    segments = raw.get("segments") if isinstance(raw, dict) else raw
    if not isinstance(segments, list):
        raise ValueError("workload requires an array of segments")
    lookup = {}
    for row in benchmarks:
        lookup.setdefault(_workload_key(row), []).append(row)
    result = []
    for segment in segments:
        if not isinstance(segment, dict):
            raise ValueError("workload segment must be an object")
        dataset, count, epochs = (segment.get(key) for key in ("dataset", "jobs", "epochs"))
        if not isinstance(dataset, str) or not dataset.strip() or _count(count) is None or not _count(epochs):
            raise ValueError("each segment requires dataset, nonnegative integer jobs and positive integer epochs")
        backbone = segment.get("backbone", _DEFAULT_BACKBONE)
        if not isinstance(backbone, str) or not backbone.strip():
            raise ValueError("workload backbone must be a nonempty string")
        for k in _KS:
            rows = lookup.get((dataset, backbone, k), [])
            valid = [row for row in rows if row["reason"] is None]
            waves = (count + k - 1) // k
            seconds = cards = hours = wave_seconds = None
            if len(valid) == 1:
                measured, = valid
                reason = None
                cards = measured["gpu_count"]
                wave_seconds = measured["wave_epoch_seconds"]
                seconds = waves * epochs * wave_seconds
                hours = seconds * cards / 3600
            elif valid:
                reason = "同一数据集、骨干和并发数有多个有效标定队列，无法唯一确定工时"
            else:
                reason = "，".join(row["reason"] for row in rows) or f"缺少 {dataset}/{backbone}, k={k} 的标定"
            result.append({"name": segment.get("name", dataset), "dataset": dataset, "backbone": backbone,
                           "jobs": count, "epochs": epochs, "k": k, "waves": waves, "gpu_count": cards,
                           "wave_epoch_seconds": wave_seconds,
                           "wall_seconds": seconds, "gpu_hours": hours, "reason": reason})
    return result


def _sources(queues):
    paths = []
    for queue in queues:
        if queue["state_source"]:
            paths.append(queue["state_source"])
        for job in queue["jobs"]:
            paths.extend(job["sources"])
    return paths


def _cell(value):
    if value is None:
        return "null"
    if isinstance(value, float):
        return format(value, ".8g")
    return str(value).replace("|", "&#124;").replace("\n", " ")


def _markdown(result):
    lines = ["# 管线检查与吞吐标定", ""]

    def table(title, columns, rows, sources, note):
        lines.extend((f"## {title}", "", "| " + " | ".join(columns) + " |",
                      "| " + " | ".join(["---"] * len(columns)) + " |"))
        for row in rows:
            lines.append("| " + " | ".join(map(_cell, row)) + " |")
        lines.extend(("", note, ""))
        links = [f"[{'/'.join(Path(src).parts[-2:])}](<{quote(src)}>)" for src in dict.fromkeys(sources)]
        lines.extend(("来源文件　" + (" · ".join(links) if links else "尚未回传"), ""))

    smoke = result["smoke"]
    rows = []
    finite_label = {True: "有限", False: "非有限", None: "未知"}
    for job in smoke["jobs"]:
        for epoch in job["epochs"] or [{}]:
            parts = [f"{key}={finite_label[ok]}" for key, ok in epoch.get("loss_components_finite", {}).items()]
            counts = epoch.get("ferkd_counts") or {}
            notes = list(job["notes"])
            if epoch.get("failed_batch") is not None:
                notes.append(f"失败批次 {epoch['failed_batch']}")
            notes.extend(epoch.get("nonfinite", []))
            rows.append((job["run_name"], job["method"], job["status"], epoch.get("epoch"),
                         "，".join(parts) or None, *(counts.get(key) for key in FERKD_COUNTS),
                         job["peak_memory_bytes"], job["total_seconds"], "，".join(notes)))
    table("冒烟", ("作业", "方法", "status", "epoch", "训练 loss 分量", *FERKD_COUNTS,
                 "峰值显存 (B)", "作业秒数", "备注"), rows, _sources([smoke]), smoke["reason"] or _FIELDS["smoke"])

    control = result["flowers_b"]
    rows = []
    for job in control["jobs"]:
        metrics = job["selected_val_metrics"] or {}
        rows.append((job["run_name"], job["status"], len(job["epochs"]), job["selected_epoch"],
                     *(metrics.get(key) for key in ("macro_recall", "accuracy", "nll")), "，".join(job["notes"])))
    table("Flowers B 验证集对照", ("作业", "status", "记录轮数", "选中 epoch", "宏平均召回率", "top-1",
                               "NLL", "备注"), rows, _sources([control]),
          control["reason"] or "按 run_record.json 的 selected_epoch 读取 history.json 同轮的 val_metrics。")

    benchmarks = result["throughput"]
    rows = [(q["dataset"], q["backbone"], q["method"], q["k"], q["start_utc"], q["end_utc"],
             q["queue_wall_seconds"], q["total_samples"],
             q["aggregate_samples_per_second"], q["max_job_peak_memory_bytes"], q["reason"] or "")
            for q in benchmarks]
    table("队列吞吐", ("数据集", "骨干", "方法", "k", "最早开始 (UTC)", "最晚结束 (UTC)", "墙钟 (s)", "训练图数",
                      "合计图/秒", "单作业峰值最大值 (B)", "缺测原因"), rows, _sources(benchmarks), _FIELDS["queue"])
    rows = []
    for q in benchmarks:
        for job in q["jobs"]:
            for e in job["epochs"] or [{}]:
                notes = [*job["notes"], e.get("timing_note")]
                rows.append((job["dataset"], job["backbone"], job["method"], q["k"], job["run_name"], job["status"],
                             e.get("epoch"), e.get("samples"), e.get("train_seconds"), e.get("val_seconds"),
                             e.get("wall_seconds"), e.get("train_samples_per_second"), job["peak_memory_bytes"],
                             "，".join(n for n in notes if n)))
    table("逐作业计时", ("数据集", "骨干", "方法", "k", "作业", "status", "epoch", "训练图数", "纯训练 (s)", "验证 (s)",
                      "训练与验证 (s)", "纯训练图/秒", "峰值显存 (B)", "备注"), rows, _sources(benchmarks),
          _FIELDS["job"])

    estimates = result["estimates"]
    keys = ("name", "dataset", "backbone", "jobs", "epochs", "k", "waves", "wave_epoch_seconds",
            "gpu_count", "wall_seconds", "gpu_hours", "reason")
    rows = [tuple(r[key] if key != "reason" else r[key] or "" for key in keys) for r in estimates]
    sources = [result["workload_source"]] if result["workload_source"] else []
    used = {(r["dataset"], r["backbone"], r["k"]) for r in estimates}
    sources.extend(_sources(q for q in benchmarks if _workload_key(q) in used))
    table("分段工时估算", ("作业段", "数据集", "骨干", "作业数", "轮数", "k", "批数", "每批每轮 (s)",
                        "卡数", "墙钟 (s)", "GPU 小时", "缺测原因"), rows, sources,
          _FIELDS["estimate"] if result["workload_source"] else "未指定已确认的 --workload 作业清单。")
    return "\n".join(lines)


def summarize(directories, out, *, workload=None):
    """Read returned run roots or _queue/<name> directories without the server configuration paths."""
    out = Path(out)
    states = _state_files(directories)
    smoke, _ = _queue("smoke", states.get("smoke"), out)
    control, _ = _queue("flowers_b", states.get("flowers_b"), out)
    benchmarks = []
    for name, (dataset, backbone, k) in _BENCHMARKS.items():
        queue, state = _queue(name, states.get(name), out)
        benchmarks.append(_benchmark(queue, state, dataset, backbone, k))
    report = {"schema": "ravd_calibration_summary_v1", "definitions": _FIELDS, "smoke": smoke,
              "flowers_b": control, "throughput": benchmarks, "estimates": _estimates(workload, benchmarks),
              "workload_source": os.path.relpath(workload, out) if workload is not None else None}
    md = _markdown(report)
    json_path, md_path = (out / ("calibration_summary." + ext) for ext in ("json", "md"))
    if workload is not None and Path(workload).resolve() in (json_path.resolve(), md_path.resolve()):
        raise ValueError("report output would overwrite the workload source")
    with selection._output_lock(out):
        write_json(json_path, report)
        with atomic_output(md_path) as stream:
            stream.write(md.encode("utf-8"))
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    gen = commands.add_parser("generate", help="write queues, training configs and the section 6 workload template")
    gen.add_argument("--paths", type=Path, required=True, help="ravd_paths_v1 JSON")
    gen.add_argument("--out", type=Path, required=True, help="output directory for queue JSON and runs/")
    gen.add_argument("--gpu", type=int, required=True, help="one CUDA device ID")
    gen.add_argument("--num-workers", type=int, required=True)
    gen.add_argument("--gpu-hour-budget", type=float, required=True, help="GPU-hour cutoff for new dispatches in each queue")
    gen.add_argument("--ferkd-score-T", type=float, help="override Flowers teacher_report_path.formal_raw_temperature")
    summary = commands.add_parser("summarize", help="report measured throughput and workload estimates")
    summary.add_argument("--runs", type=Path, nargs="+", required=True,
                         help="returned run roots, generated output roots or individual _queue/NAME directories")
    summary.add_argument("--out", type=Path, required=True, help="directory for calibration_summary.json and .md")
    summary.add_argument("--workload", type=Path,
                         help="confirmed JSON segments with dataset, jobs, epochs, optional name and "
                              "backbone (default mobilenet_v3_small)")
    args = parser.parse_args(argv)
    try:
        if args.action == "generate":
            generate(args.paths, args.out, gpu=args.gpu, num_workers=args.num_workers,
                     gpu_hour_budget=args.gpu_hour_budget, ferkd_score_T=args.ferkd_score_T)
        else:
            summarize(args.runs, args.out, workload=args.workload)
            print(args.out / "calibration_summary.json")
            print(args.out / "calibration_summary.md")
    except (ValueError, OSError, KeyError) as exc:
        parser.exit(1, f"{exc}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
