"""Benchmark batch-one RAVD student inference on a development split.

--models accepts a JSON array or {"models": [...]} in execution order. Entries
contain backbone, trainable_stages, input_resolution and num_classes. Ten-view
students use 224 (also accepted as omitted or null). An optional checkpoint
is a local student state dict or a training checkpoint with model_state_dict.
Relative checkpoint paths resolve against the model list's directory.
"""
from __future__ import annotations

import argparse
from contextlib import contextmanager
import csv
import fcntl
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


def _environment(gpu):
    import torchvision

    env = collect_env()
    props = torch.cuda.get_device_properties(gpu) if gpu is not None else None
    uuid = _gpu_uuid(getattr(props, "uuid", None))
    driver = next((card["driver_version"] for card in env["gpus"] or []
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


def _measure(model, data, device, warmup, repeats, raw, prefix):
    model.to(device=device, dtype=torch.float32).eval()
    size = len(data)
    inputs = [data[i]["views"].unsqueeze(0).to(device) for i in range(min(size, max(warmup, repeats)))]
    forward = _samples(lambda i: _forward(model, inputs[i], device), size, warmup, repeats)
    del inputs
    with _image_boundaries() as stamps:
        samples = _samples(lambda i: _end_to_end(model, data, i, device, stamps), size, warmup, repeats)
    series = {"forward": forward, **dict(zip(("end_to_end", *STAGES), zip(*samples)))}
    summary = {}
    for name, ns in series.items():
        key = f"{prefix}.{name}_ns"
        raw[key] = np.asarray(ns, dtype=np.int64)
        ms = raw[key] / 1_000_000
        p10, median, p90 = np.percentile(ms, [10, 50, 90])
        summary[name] = {"raw_key": key, "count": len(ns), "median": float(median), "mean": float(ms.mean()),
                         "p10": float(p10), "p90": float(p90), "min": float(ms.min()), "max": float(ms.max())}
    return {"status": "ok", "warmup": warmup, "repeats": repeats, "timed_distinct_images": min(size, repeats),
            "timings_ms": summary}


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


def _markdown(report):
    env, settings = report["environment"], report["settings"]
    exclusive = {True: "true", False: "false", None: "unavailable"}[report["exclusive"]]
    lines = ["# RAVD 推理延迟", "",
             f"{env['cpu_model']} · GPU {env['gpu_name'] or 'unavailable'} · 起止快照独占 {exclusive}",
             "", f"batch 1，FP32，CPU 单线程。{report['data']['split']} 选取 {report['data']['n_images']} 张原图。"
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
    lines.extend(["", f"每种计时的预热 / 重复设置为 GPU {settings['gpu_warmup']} / {settings['gpu_repeats']}，"
                  f"CPU {settings['cpu_warmup']} / {settings['cpu_repeats']}。原始纳秒数组见 raw_timings.npz。"])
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
                  gpu_warmup=50, gpu_repeats=300, cpu_warmup=10, cpu_repeats=100):
    if split not in ("train", "val"):
        raise ValueError("benchmark split must be train or val")
    if min(n_images, gpu_repeats, cpu_repeats) < 1 or min(gpu_warmup, cpu_warmup) < 0:
        raise ValueError("image and repeat counts must be positive and warmups nonnegative")
    requested = torch.device(device)
    if requested.type not in ("cpu", "cuda"):
        raise ValueError("device must be CPU or CUDA")
    has_cuda = torch.cuda.is_available()
    gpu = requested if requested.type == "cuda" and has_cuda else None
    if gpu is not None and gpu.index is None:
        gpu = torch.device("cuda", torch.cuda.current_device())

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
    start = _compute_apps()
    env = _environment(gpu)
    raw, results = {}, []
    with _inference_settings():
        settings = {
            "batch_size": 1, "dtype": "float32", "model_mode": "eval", "inference_mode": True,
            "cuda_matmul_tf32": torch.backends.cuda.matmul.allow_tf32, "cudnn_tf32": torch.backends.cudnn.allow_tf32,
            "cudnn_benchmark": torch.backends.cudnn.benchmark, "cpu_threads": torch.get_num_threads(),
            "gpu_warmup": gpu_warmup, "gpu_repeats": gpu_repeats, "cpu_warmup": cpu_warmup, "cpu_repeats": cpu_repeats,
            "requested_device": str(requested), "timer": "time.perf_counter_ns", "raw_unit": "ns",
            "summary_unit": "ms", "percentile_method": "linear",
            "image_order": "Each warmup and timed series cycles from the first selected image.",
            "forward_input": "Selected tensors used by the forward series are preloaded on the target device.",
            "end_to_end_stages": list(STAGES), "transfers": "Blocking Tensor.to(device) and prediction.cpu().item().",
            "cuda_synchronization": "Target device before and after each sample and at H2D and forward boundaries.",
            "file_reads": "Buffered file reads on every end-to-end sample with the OS page cache enabled.",
        }
        for i, spec in enumerate(specs):
            model, resolution, weights = _student(spec, models.parent)
            data = dataset._ImageRows(catalog, image_root, rows, input_resolution=resolution)
            example = data[0]["views"].unsqueeze(0)
            model_id = f"model_{i}"
            row = {"id": model_id, "backbone": spec["backbone"], "num_classes": spec["num_classes"],
                   "trainable_stages": spec.get("trainable_stages"), "weights": weights,
                   "num_views": example.shape[1], "input_resolution": example.shape[-1],
                   "params": efficiency.count_params(model), "macs_per_image": efficiency.count_macs(model, example)}
            if gpu is not None:
                row["gpu"] = _measure(model, data, gpu, gpu_warmup, gpu_repeats, raw, model_id + ".gpu")
            else:
                reason = "CPU requested" if has_cuda else "no CUDA"
                row["gpu"] = {"status": "skipped: " + reason, "warmup": 0, "repeats": 0}
            row["cpu"] = _measure(model, data, torch.device("cpu"), cpu_warmup, cpu_repeats, raw, model_id + ".cpu")
            results.append(row)
    end = _compute_apps()
    pid = os.getpid()
    report = {
        "schema": "ravd_benchmark_v1", "settings": settings, "environment": env,
        "data": {"manifest": str(manifest), "manifest_sha256": hashlib.sha256(source).hexdigest(),
                 "image_root": str(image_root), "dataset": catalog["dataset"], "split": split,
                 "n_images_requested": n_images, "n_images": len(rows), "image_ids": [r["image_id"] for _, r in rows]},
        "compute_apps": {"pid": pid, "start": start, "end": end}, "exclusive": _exclusive(env["gpu_uuid"], pid, start, end),
        "models": results, "raw_file": "raw_timings.npz",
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
    run_benchmark(**vars(parser.parse_args(argv)))


if __name__ == "__main__":
    main()
