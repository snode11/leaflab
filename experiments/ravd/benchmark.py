"""Benchmark batch-one RAVD student inference on a development split.

--models accepts a JSON array or {"models": [...]} in report order. Entries
contain backbone, trainable_stages, input_resolution and num_classes. Ten-view
students use 224 (also accepted as omitted or null). An optional checkpoint
is a local student state dict or a training checkpoint with model_state_dict.
Relative checkpoint paths resolve against the model list's directory.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
from contextlib import contextmanager
import csv
import fcntl
import gc
import hashlib
from io import BytesIO, StringIO
from itertools import islice
import json
import os
from pathlib import Path
import platform
import subprocess
from tempfile import TemporaryDirectory
from time import perf_counter_ns
from types import SimpleNamespace
from unittest.mock import patch
from uuid import UUID

import numpy as np
import torch

from . import efficiency, students, views
from .data import dataset
from .evaluate import write_json
from .returns import collect_env


STAGES = ("read_file", "decode_exif", "preprocess", "h2d", "forward_fusion", "d2h")
GEOMETRY_METRICS = ("decode_exif", "preprocess")
DRIFT_METRICS = ("forward", "end_to_end", *GEOMETRY_METRICS)
ORDERS = ("counterbalanced", "given", "reverse")
DEVICE_ORDERS = ("grouped", "per_model")
_COMPUTE_APPS = ["nvidia-smi", "--query-compute-apps=pid,gpu_uuid,used_memory", "--format=csv"]


def _gpu_uuid(value):
    """Normalize the UUID of the logical torch device to nvidia-smi spelling."""
    raw = getattr(value, "bytes", value)
    try:
        if isinstance(raw, (bytes, bytearray, list, tuple)):
            return "GPU-" + str(UUID(bytes=bytes(raw)))
        if isinstance(raw, str):
            return "GPU-" + str(UUID(raw.removeprefix("GPU-")))
    except (ValueError, TypeError):
        pass
    return None


def _compute_apps():
    try:
        result = subprocess.run(_COMPUTE_APPS, check=True, capture_output=True, text=True, timeout=10)
        rows = csv.reader(StringIO(result.stdout), skipinitialspace=True, strict=True)
        header = next(rows, [])
        if len(header) != 3 or header[:2] != ["pid", "gpu_uuid"]:
            raise ValueError("missing compute-apps CSV header")
        processes = []
        for row in rows:
            if not row:
                continue
            pid, uuid, memory = (field.strip() for field in row)
            uuid = _gpu_uuid(uuid)
            if uuid is None:
                raise ValueError("missing compute process GPU UUID")
            processes.append({"pid": int(pid), "gpu_uuid": uuid, "used_memory": memory})
        return {"status": "ok", "processes": processes}
    except (OSError, subprocess.SubprocessError, ValueError, csv.Error) as exc:
        return {"status": "unavailable", "reason": str(getattr(exc, "stderr", None) or exc).strip()}


def _visible_gpu_uuid(gpu, cards):
    index = gpu.index if gpu.index is not None else torch.cuda.current_device()
    visible = os.environ.get("CUDA_VISIBLE_DEVICES")
    if visible is None:
        if len(cards) == 1 and index == 0:
            return _gpu_uuid(cards[0]["uuid"])
        # CUDA's default FASTEST_FIRST ordering need not match nvidia-smi indices.
        if os.environ.get("CUDA_DEVICE_ORDER") != "PCI_BUS_ID":
            return None
        selector = str(index)
    else:
        entries = visible.split(",")
        if index >= len(entries):
            return None
        selector = entries[index].strip()

    if selector.isdecimal():
        return next((_gpu_uuid(card["uuid"]) for card in cards if card["index"] == int(selector)), None)
    if selector.startswith("GPU-") and len(selector) > 4:
        if not cards:
            return _gpu_uuid(selector)
        uuids = [_gpu_uuid(card["uuid"]) for card in cards]
        matches = [uuid for uuid in uuids if uuid and uuid.lower().startswith(selector.lower())]
        if len(matches) == 1:
            return matches[0]
    return None


def _resolve_gpu_uuid(gpu, props, cards, pid, start, end):
    if gpu is None:
        return None
    uuid = _gpu_uuid(getattr(props, "uuid", None))
    if uuid is not None:
        return uuid
    own = {proc["gpu_uuid"] for snapshot in (start, end) if snapshot["status"] == "ok"
           for proc in snapshot["processes"] if proc["pid"] == pid}
    if len(own) == 1:
        return next(iter(own))
    return _visible_gpu_uuid(gpu, cards)


def _exclusive(uuid, pid, start, end):
    if uuid is None:
        return None
    for snapshot in (start, end):
        for proc in snapshot.get("processes", []):
            if proc["gpu_uuid"] == uuid and proc["pid"] != pid:
                return False
    return True if start["status"] == end["status"] == "ok" else None


def _cpu_model():
    try:
        if platform.system() == "Darwin":
            raw = subprocess.check_output(["/usr/sbin/system_profiler", "SPHardwareDataType", "-json"],
                                          text=True, stderr=subprocess.DEVNULL, timeout=10)
            info = json.loads(raw)["SPHardwareDataType"][0]
            return info.get("chip_type") or info.get("cpu_type") or "unavailable"
        for line in Path("/proc/cpuinfo").read_text().splitlines():
            key, _, value = line.partition(":")
            if key.strip() in ("model name", "Hardware") and value.strip():
                return value.strip()
    except (OSError, subprocess.SubprocessError, ValueError, IndexError, KeyError):
        pass
    return "unavailable"


def _environment(gpu, pid, start, end):
    import torchvision

    env = collect_env()
    props = torch.cuda.get_device_properties(gpu) if gpu is not None else None
    cards = env["gpus"] or []
    uuid = _resolve_gpu_uuid(gpu, props, cards, pid, start, end)
    driver = next((card["driver_version"] for card in cards
                   if uuid is not None and _gpu_uuid(card["uuid"]) == uuid), None)
    env.update(cpu_model=_cpu_model(), cpu_arch=platform.machine(), torchvision_version=torchvision.__version__,
               gpu_device=str(gpu) if gpu is not None else None, gpu_name=getattr(props, "name", None),
               gpu_uuid=uuid, driver_version=driver)
    return env


@contextmanager
def _inference_settings():
    threads = torch.get_num_threads()
    precision = torch.get_float32_matmul_precision()
    cudnn = torch.backends.cudnn
    cudnn_tf32, autotune = cudnn.allow_tf32, cudnn.benchmark
    try:
        torch.set_num_threads(1)
        torch.set_float32_matmul_precision("highest")
        cudnn.allow_tf32 = cudnn.benchmark = False
        with torch.inference_mode(), torch.autocast("cpu", enabled=False), torch.autocast("cuda", enabled=False):
            yield
    finally:
        cudnn.allow_tf32, cudnn.benchmark = cudnn_tf32, autotune
        torch.set_float32_matmul_precision(precision)
        torch.set_num_threads(threads)


@contextmanager
def _image_boundaries():
    """Time the image reader inside _ImageRows while retaining its full view pipeline."""
    stamps = []

    def read_decode(path):
        start = perf_counter_ns()
        payload = path.read_bytes()
        read = perf_counter_ns()
        with BytesIO(payload) as stream:
            image = views.load_oriented_rgb(stream)
        stamps[:] = (start, read, perf_counter_ns())
        return image

    # Only the dataset's module reference is instrumented during this serial pass.
    timed_views = SimpleNamespace(**vars(views))
    timed_views.load_oriented_rgb = read_decode
    with patch.object(dataset, "views", timed_views):
        yield stamps


def _sync(device):
    if device.type == "cuda":
        torch.cuda.synchronize(device)


def _cleanup(device):
    gc.collect()
    if device.type == "cuda":
        with torch.cuda.device(device):
            torch.cuda.empty_cache()
            _sync(device)


def _warmup_runtime(prepared, gpu, n_images):
    """Exercise each selected input geometry, then run the first student on CPU and CUDA."""
    if n_images == 0:
        return
    geometries = {data.input_resolution: data for _, data, _ in prepared.values()}
    first_input = None
    with _image_boundaries():
        for data in geometries.values():
            for index in range(n_images):
                sample = data[index]["views"]
                if first_input is None:
                    first_input = sample.unsqueeze(0)
    model = next(iter(prepared.values()))[0]
    for _ in range(5):
        students.predict(model(first_input))
    if gpu is not None:
        model.to(gpu)
        x = first_input.to(gpu)
        for _ in range(5):
            students.predict(model(x))
        _sync(gpu)
        del x
        model.cpu()


def _forward(model, x, device):
    _sync(device)
    start = perf_counter_ns()
    prediction = students.predict(model(x))
    _sync(device)
    return perf_counter_ns() - start


def _end_to_end(model, data, index, device, stamps):
    stamps.clear()
    _sync(device)
    host = data[index]["views"].unsqueeze(0)
    ready = perf_counter_ns()
    x = host.to(device)
    _sync(device)
    transferred = perf_counter_ns()
    prediction = students.predict(model(x))
    _sync(device)
    fused = perf_counter_ns()
    prediction.cpu().item()
    _sync(device)
    end = perf_counter_ns()
    start, read, decoded = stamps
    return (end - start, read - start, decoded - read, ready - decoded,
            transferred - ready, fused - transferred, end - fused)


def _samples(measure, size, warmup, repeats):
    for i in range(warmup):
        measure(i % size)
    return [measure(i % size) for i in range(repeats)]


def _measure(model, data, device, warmup, repeats):
    model.to(device=device, dtype=torch.float32).eval()
    size = len(data)
    inputs = [data[i]["views"].unsqueeze(0).to(device) for i in range(min(size, max(warmup, repeats)))]
    forward = _samples(lambda i: _forward(model, inputs[i], device), size, warmup, repeats)
    del inputs
    _cleanup(device)
    with _image_boundaries() as stamps:
        samples = _samples(lambda i: _end_to_end(model, data, i, device, stamps), size, warmup, repeats)
    return {"forward": forward, **dict(zip(("end_to_end", *STAGES), zip(*samples)))}


def _store_timings(raw, prefix, series):
    summary = {}
    for name, ns in series.items():
        key = f"{prefix}.{name}_ns"
        raw[key] = np.asarray(ns, dtype=np.int64)
        ms = raw[key] / 1_000_000
        p10, median, p90 = np.percentile(ms, [10, 50, 90])
        summary[name] = {"raw_key": key, "count": len(ns), "median": float(median), "mean": float(ms.mean()),
                         "p10": float(p10), "p90": float(p90), "min": float(ms.min()), "max": float(ms.max())}
    return summary


def _device_result(raw, prefix, passes, size, warmup, repeats):
    result = {"status": "ok", "warmup": warmup, "repeats": repeats, "timed_distinct_images": min(size, repeats)}
    series = passes[0][1]
    if len(passes) > 1:
        summaries = [{"pass": name, **result, "timings_ms": _store_timings(raw, f"{prefix}.{name}", samples)}
                     for name, samples in passes]
        series = {metric: np.concatenate([samples[metric] for _, samples in passes]) for metric in series}
        result.update(passes=summaries, warmup=warmup * len(passes), repeats=repeats * len(passes))
    result["timings_ms"] = _store_timings(raw, prefix, series)
    return result


def _student(spec, model_dir):
    backbone, classes = spec["backbone"], spec["num_classes"]
    stages, size = spec.get("trainable_stages"), spec.get("input_resolution")
    if type(classes) is not int or classes < 1:
        raise ValueError("num_classes must be a positive integer")
    geometry = {"student_backbone": backbone}
    if backbone in students.SINGLE_VIEW_BLOCKS:
        geometry["input_resolution"] = size
    elif size is not None and (type(size) is not int or size != 224):
        raise ValueError("ten-view input_resolution is fixed at 224")
    resolution = dataset.student_input_resolution(geometry)
    with torch.random.fork_rng(devices=[]):
        torch.default_generator.manual_seed(0)
        model = students.build_student(classes, backbone, trainable_stages=stages)
    weights = {"source": "random_initialization", "seed": 0}
    if spec.get("checkpoint") is not None:
        path = (model_dir / spec["checkpoint"]).resolve()
        payload = path.read_bytes()
        state = torch.load(BytesIO(payload), map_location="cpu", weights_only=True)
        model.load_state_dict(state.get("model_state_dict", state), strict=True)
        weights = {"source": "checkpoint", "path": str(path), "sha256": hashlib.sha256(payload).hexdigest()}
    return model.float().eval(), resolution, weights


def _prepare_models(specs, model_dir, catalog, image_root, rows):
    prepared = {}
    for i, spec in enumerate(specs):
        model, resolution, weights = _student(spec, model_dir)
        data = dataset._ImageRows(catalog, image_root, rows, input_resolution=resolution)
        model_id = f"model_{i}"
        row = {"id": model_id, "backbone": spec["backbone"], "num_classes": spec["num_classes"],
               "trainable_stages": spec.get("trainable_stages"), "weights": weights,
               "params": efficiency.count_params(model)}
        prepared[model_id] = (model, data, row)
    return prepared


def _execution_plan(model_ids, devices, order, device_order):
    ids = list(model_ids)
    passes = []
    if order != "reverse":
        passes.append(("forward", ids))
    if order != "given":
        passes.append(("reverse", ids[::-1]))
    if device_order == "grouped":
        steps = ((name, device, model_id) for device in devices for name, models in passes for model_id in models)
    else:
        steps = ((name, device, model_id) for name, models in passes for model_id in models for device in devices)
    return [{"pass": name, "device": device, "model_id": model_id} for name, device, model_id in steps]


def _rel_spread(values):
    low = min(values)
    return (max(values) - low) / max(low, 1e-12)


def _order_drift(results, devices):
    by_model = {}
    overall = 0.0
    for row in results:
        by_device = {}
        for device in devices:
            forward, reverse = row[device]["passes"]
            metrics = {}
            for metric in DRIFT_METRICS:
                fwd = forward["timings_ms"][metric]["median"]
                rev = reverse["timings_ms"][metric]["median"]
                metrics[metric] = {"forward_median_ms": fwd, "reverse_median_ms": rev,
                                   "rel_diff": _rel_spread((fwd, rev))}
            peak = max(item["rel_diff"] for item in metrics.values())
            by_device[device] = {"metrics": metrics, "max_rel_diff": peak}
            overall = max(overall, peak)
        by_model[row["id"]] = by_device
    return {"by_model": by_model, "max_rel_diff": overall}


def _geometry_parity(results, devices):
    by_geometry = defaultdict(list)
    within_model = {}
    for row in results:
        by_geometry[row["num_views"], row["input_resolution"]].append(row)
        if "gpu" in devices:
            metrics = {}
            for metric in GEOMETRY_METRICS:
                gpu = row["gpu"]["timings_ms"][metric]["median"]
                cpu = row["cpu"]["timings_ms"][metric]["median"]
                metrics[metric] = {"gpu_median_ms": gpu, "cpu_median_ms": cpu, "rel_diff": _rel_spread((gpu, cpu))}
            within_model[row["id"]] = metrics

    groups = []
    for (num_views, resolution), members in by_geometry.items():
        if len(members) < 2:
            continue
        by_device = {}
        for device in devices:
            metrics = {}
            for metric in GEOMETRY_METRICS:
                medians = {m["id"]: m[device]["timings_ms"][metric]["median"] for m in members}
                metrics[metric] = {"medians_ms": medians, "rel_spread": _rel_spread(medians.values())}
            by_device[device] = metrics
        groups.append({"num_views": num_views, "input_resolution": resolution, "devices": by_device})
    return {"groups": groups, "within_model": within_model}


def _audit_markdown(audit):
    lines = ["", "## 一致性与顺序审计", ""]
    drift = audit["order_drift"]
    if drift is None:
        lines.append("本次只运行一个顺序，顺序差异需正序和逆序两次测量。")
    else:
        lines.extend([f"正序 → 逆序的中位数（ms）及相对差。最大相对差为 {drift['max_rel_diff']:.1%}。", "",
                      "| 模型 | 设备 | forward | end_to_end | decode_exif | preprocess |",
                      "| --- | --- | ---: | ---: | ---: | ---: |"])
        for model_id, devices in drift["by_model"].items():
            for device, entry in devices.items():
                cells = [model_id, device]
                for metric in DRIFT_METRICS:
                    pair = entry["metrics"][metric]
                    cells.append(f"{pair['forward_median_ms']:.3f} → {pair['reverse_median_ms']:.3f} "
                                 f"({pair['rel_diff']:.1%})")
                lines.append("| " + " | ".join(cells) + " |")

    parity = audit["geometry_parity"]
    if parity["groups"]:
        lines.extend(["", "相同输入几何下各模型的中位数（ms）与相对极差。", "",
                      "| 视角数 × 边长 | 设备 | 阶段 | 各模型中位数 | 相对极差 |",
                      "| --- | --- | --- | --- | ---: |"])
        for group in parity["groups"]:
            for device, metrics in group["devices"].items():
                for metric, values in metrics.items():
                    medians = "，".join(f"{m} {v:.3f}" for m, v in values["medians_ms"].items())
                    lines.append(f"| {group['num_views']} × {group['input_resolution']} | {device} | {metric} "
                                 f"| {medians} | {values['rel_spread']:.1%} |")
    else:
        lines.extend(["", "本次没有输入几何相同的模型可供比较。"])
    if parity["within_model"]:
        lines.extend(["", "同一模型的 GPU → CPU 中位数（ms）及相对差。", "",
                      "| 模型 | decode_exif | preprocess |", "| --- | ---: | ---: |"])
        for model_id, metrics in parity["within_model"].items():
            cells = [model_id]
            for metric in GEOMETRY_METRICS:
                pair = metrics[metric]
                cells.append(f"{pair['gpu_median_ms']:.3f} → {pair['cpu_median_ms']:.3f} ({pair['rel_diff']:.1%})")
            lines.append("| " + " | ".join(cells) + " |")
    lines.extend(["", "相对差和相对极差均以最小中位数为分母，分母下限为 1e-12 ms。"])
    return lines


def _markdown(report):
    env, settings = report["environment"], report["settings"]
    exclusive = {True: "true", False: "false", None: "unavailable"}[report["exclusive"]]
    lines = ["# RAVD 推理延迟", "",
             f"{env['cpu_model']} · GPU {env['gpu_name'] or 'unavailable'} · 起止快照独占 {exclusive}",
             "", f"batch 1，FP32，CPU 单线程。顺序 `{settings['order']}`，设备分组 `{settings['device_order']}`。"
             f"{report['data']['split']} 选取 {report['data']['n_images']} 张原图。"
             "各延迟列为中位数（ms）。前向从设备上的输入计至融合及 argmax，"
             "端到端从读文件字节计至预测类别回到主机。", "",
             "| 模型（视角数 × 边长） | 权重 | 参数量 | 每张原图 MACs | GPU 前向 | GPU 端到端 | CPU 前向 | CPU 端到端 |",
             "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for m in report["models"]:
        label = f"{m['id']} {m['backbone']} ({m['num_views']} × {m['input_resolution']})"
        cells = [label, m["weights"]["source"], str(m["params"]["total"]), str(m["macs_per_image"]["total"])]
        for device in ("gpu", "cpu"):
            result = m[device]
            for metric in ("forward", "end_to_end"):
                cells.append(f"{result['timings_ms'][metric]['median']:.3f}" if result["status"] == "ok"
                             else result["status"])
        lines.append("| " + " | ".join(cells) + " |")
    lines.extend(["", f"每轮计时的预热 / 重复设置为 GPU {settings['gpu_warmup']} / {settings['gpu_repeats']}，"
                  f"CPU {settings['cpu_warmup']} / {settings['cpu_repeats']}。原始纳秒数组见 raw_timings.npz。"])
    if "audit" in report:
        lines.extend(_audit_markdown(report["audit"]))
    return "\n".join(lines) + "\n"


def _write_results(out, report, raw):
    """Stage the three artifacts together and publish the JSON with its raw archive digest last."""
    out.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=out) as temporary:
        staged = Path(temporary)
        raw_name = report["raw_file"]
        np.savez(staged / raw_name, **raw)
        report["raw_sha256"] = dataset.file_sha256(staged / raw_name)
        (staged / "benchmark.md").write_text(_markdown(report), encoding="utf-8")
        write_json(staged / "benchmark.json", report)
        directory_fd = os.open(out, os.O_RDONLY)
        try:
            fcntl.flock(directory_fd, fcntl.LOCK_EX)
            names = (raw_name, "benchmark.md", "benchmark.json")
            if any((out / name).is_dir() for name in names):
                raise IsADirectoryError("a benchmark artifact destination is a directory")
            for name in names:
                (staged / name).replace(out / name)
        finally:
            os.close(directory_fd)


def run_benchmark(models, manifest, image_root, out, *, split="val", n_images=200, device="cuda:0",
                  gpu_warmup=50, gpu_repeats=300, cpu_warmup=10, cpu_repeats=100, pre_warmup_images: int = 10,
                  order: str = "counterbalanced", device_order: str = "grouped"):
    if split not in ("train", "val"):
        raise ValueError("benchmark split must be train or val")
    if min(n_images, gpu_repeats, cpu_repeats) < 1 or min(gpu_warmup, cpu_warmup, pre_warmup_images) < 0:
        raise ValueError("image and repeat counts must be positive and warmups nonnegative")
    if order not in ORDERS or device_order not in DEVICE_ORDERS:
        raise ValueError(f"order must be one of {ORDERS} and device_order one of {DEVICE_ORDERS}")
    requested = torch.device(device)
    if requested.type not in ("cpu", "cuda"):
        raise ValueError("device must be CPU or CUDA")
    has_cuda = torch.cuda.is_available()
    gpu = requested if requested.type == "cuda" and has_cuda else None
    if gpu is not None and gpu.index is None:
        gpu = torch.device("cuda", torch.cuda.current_device())
    cpu = torch.device("cpu")
    devices = {}
    if gpu is not None:
        devices["gpu"] = (gpu, gpu_warmup, gpu_repeats)
    devices["cpu"] = (cpu, cpu_warmup, cpu_repeats)

    models, manifest, image_root, out = map(Path, (models, manifest, image_root, out))
    specs = json.loads(models.read_bytes())
    if isinstance(specs, dict):
        specs = specs["models"]
    if not isinstance(specs, list) or not specs:
        raise ValueError("models must be a nonempty list")
    source = manifest.read_bytes()
    catalog = json.loads(source)
    if catalog["schema"] != "ravd_split_manifest_v1":
        raise ValueError("expected ravd_split_manifest_v1")
    rows = list(islice(((i, r) for i, r in enumerate(catalog["records"]) if r["split"] == split), n_images))
    warmup_count = min(pre_warmup_images, len(rows))
    measurements = defaultdict(list)
    with _inference_settings():
        prepared = _prepare_models(specs, models.parent, catalog, image_root, rows)
        plan = _execution_plan(prepared, devices, order, device_order)
        settings = {
            "batch_size": 1, "dtype": "float32", "model_mode": "eval", "inference_mode": True,
            "cuda_matmul_tf32": torch.backends.cuda.matmul.allow_tf32, "cudnn_tf32": torch.backends.cudnn.allow_tf32,
            "cudnn_benchmark": torch.backends.cudnn.benchmark, "cpu_threads": torch.get_num_threads(),
            "gpu_warmup": gpu_warmup, "gpu_repeats": gpu_repeats, "cpu_warmup": cpu_warmup, "cpu_repeats": cpu_repeats,
            "order": order, "device_order": device_order, "execution_plan": plan,
            "pre_warmup_images_requested": pre_warmup_images, "pre_warmup_images": warmup_count,
            "runtime_warmup": "When enabled, preprocess selected images once per geometry, then run the first model "
                              "five times on CPU and five times on the selected GPU if active.",
            "schedule_counts": "Warmup and repeat settings are per pass. Device summaries total the passes.",
            "audit_relative_difference": "(max(medians_ms) - min(medians_ms)) / max(min(medians_ms), 1e-12)",
            "requested_device": str(requested), "timer": "time.perf_counter_ns", "raw_unit": "ns",
            "summary_unit": "ms", "percentile_method": "linear",
            "image_order": "Each warmup and timed series cycles from the first selected image.",
            "forward_input": "Selected tensors used by the forward series are preloaded on the target device.",
            "end_to_end_stages": list(STAGES), "transfers": "Blocking Tensor.to(device) and prediction.cpu().item().",
            "cuda_synchronization": "Target device before and after each sample and at H2D and forward boundaries.",
            "file_reads": "Buffered file reads on every end-to-end sample with the OS page cache enabled.",
        }
        _warmup_runtime(prepared, gpu, warmup_count)
        _cleanup(gpu if gpu is not None else cpu)
        start = _compute_apps()
        for step in plan:
            model_id, label = step["model_id"], step["device"]
            model, data, _ = prepared[model_id]
            target, warmup, repeats = devices[label]
            series = _measure(model, data, target, warmup, repeats)
            measurements[model_id, label].append((step["pass"], series))
            if target.type == "cuda":
                model.cpu()
            _cleanup(target)
        end = _compute_apps()
        # MAC profiling runs a CPU forward and must stay outside the measured schedule.
        for model, data, row in prepared.values():
            example = data[0]["views"].unsqueeze(0)
            row.update(num_views=example.shape[1], input_resolution=example.shape[-1],
                       macs_per_image=efficiency.count_macs(model, example))

    raw, results = {}, []
    for model_id, (_, _, row) in prepared.items():
        if gpu is None:
            reason = "CPU requested" if has_cuda else "no CUDA"
            row["gpu"] = {"status": "skipped: " + reason, "warmup": 0, "repeats": 0}
        for label, (_, warmup, repeats) in devices.items():
            row[label] = _device_result(raw, f"{model_id}.{label}", measurements[model_id, label],
                                        len(rows), warmup, repeats)
        results.append(row)
    pid = os.getpid()
    env = _environment(gpu, pid, start, end)
    report = {
        "schema": "ravd_benchmark_v1", "settings": settings, "environment": env,
        "data": {"manifest": str(manifest), "manifest_sha256": hashlib.sha256(source).hexdigest(),
                 "image_root": str(image_root), "dataset": catalog["dataset"], "split": split,
                 "n_images_requested": n_images, "n_images": len(rows), "image_ids": [r["image_id"] for _, r in rows]},
        "compute_apps": {"pid": pid, "start": start, "end": end}, "exclusive": _exclusive(env["gpu_uuid"], pid, start, end),
        "models": results, "raw_file": "raw_timings.npz",
        "audit": {"order_drift": _order_drift(results, devices) if order == "counterbalanced" else None,
                  "geometry_parity": _geometry_parity(results, devices)},
    }
    _write_results(out, report, raw)
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--models", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--image-root", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--split", choices=("val", "train"), default="val")
    parser.add_argument("--n-images", type=int, default=200)
    parser.add_argument("--device", default="cuda:0")
    parser.add_argument("--gpu-warmup", type=int, default=50)
    parser.add_argument("--gpu-repeats", type=int, default=300)
    parser.add_argument("--cpu-warmup", type=int, default=10)
    parser.add_argument("--cpu-repeats", type=int, default=100)
    parser.add_argument("--pre-warmup-images", type=int, default=10,
                        help="Selected images per input geometry for runtime warmup (0 disables it).")
    parser.add_argument("--order", choices=ORDERS, default="counterbalanced",
                        help="Run forward and reverse passes, the given order only, or the reverse order only.")
    parser.add_argument("--device-order", choices=DEVICE_ORDERS, default="grouped",
                        help="Run all GPU passes before all CPU passes, or alternate devices per model.")
    run_benchmark(**vars(parser.parse_args(argv)))


if __name__ == "__main__":
    main()
