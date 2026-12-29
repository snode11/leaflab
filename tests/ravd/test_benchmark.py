import hashlib
import json
import os
from types import SimpleNamespace
from unittest.mock import MagicMock, Mock, call, patch
from uuid import UUID

import numpy as np
from PIL import Image
import pytest
import torch

from experiments.ravd import benchmark


BENCHMARK = "outputs/ravd/returns/20261204_效率与部位/benchmark/benchmark.json"
SPECS = [
    {"backbone": "mobilenet_v3_small", "input_resolution": 224, "num_classes": 2},
    {"backbone": "resnet18", "trainable_stages": ["layer4"], "num_classes": 2},
    {"backbone": "mobilenet_v3_large", "trainable_stages": 12, "input_resolution": 64, "num_classes": 2},
]
IDS = ["model_0", "model_1", "model_2"]
STAGES = ("read_file", "decode_exif", "preprocess", "h2d", "forward_fusion", "d2h")
GEOMETRY = ("decode_exif", "preprocess")
DRIFT = ("forward", "end_to_end", *GEOMETRY)
GPU_A = "GPU-00000000-0000-0000-0000-00000000000a"
GPU_B = "GPU-11111111-1111-1111-1111-11111111111b"
CARDS = [{"index": 1, "uuid": GPU_B, "driver_version": "driver-b"},
         {"index": 0, "uuid": GPU_A, "driver_version": "driver-a"}]


def snapshot(*processes):
    return {"status": "ok", "processes": [{"pid": pid, "gpu_uuid": uuid} for pid, uuid in processes]}


@pytest.fixture
def inputs(tmp_path, monkeypatch):
    records = []
    for i, split in enumerate(("train", "val", "val")):
        path = tmp_path / f"photo-{i}.jpg"
        Image.new("RGB", (37 + i, 29), (25, 60 * i, 170)).save(path)
        records.append({"image_id": path.stem, "path": path.name, "split": split, "label": i % 2})
    models = tmp_path / "models.json"
    models.write_text(json.dumps(SPECS))
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps({"schema": "ravd_split_manifest_v1", "dataset": "cub",
                                    "class_names": ["a", "b"], "records": records}))
    monkeypatch.setattr(benchmark, "_cpu_model", lambda: "test CPU")
    monkeypatch.setattr(benchmark, "collect_env", lambda: {"gpus": CARDS})
    monkeypatch.setattr(benchmark, "_compute_apps", snapshot)
    return {"models": models, "manifest": manifest, "image_root": tmp_path, "out": tmp_path / "out"}


def assert_series(raw, timings, prefix, count):
    assert set(timings) == {"forward", "end_to_end", *STAGES}
    for metric, stats in timings.items():
        key = f"{prefix}.{metric}_ns"
        ns = raw[key]
        assert ns.shape == (count,) and ns.dtype == np.int64
        assert np.all(ns >= 0)
        ms = ns / 1_000_000
        p10, median, p90 = np.percentile(ms, [10, 50, 90], method="linear")
        assert stats == {"raw_key": key, "count": count, "median": median, "mean": ms.mean(),
                         "p10": p10, "p90": p90, "min": ms.min(), "max": ms.max()}
    np.testing.assert_array_equal(sum(raw[f"{prefix}.{stage}_ns"] for stage in STAGES),
                                  raw[f"{prefix}.end_to_end_ns"])


def benchmark_models(benchmark):
    if (benchmark["schema"] != "ravd_benchmark_v1" or benchmark["data"]["split"] != "val"
            or benchmark["data"]["dataset"] != "cub" or benchmark["settings"]["summary_unit"] != "ms"):
        raise ValueError(f"expected a CUB validation benchmark with timings in ms: {BENCHMARK}")
    indexed = {}
    for model in benchmark["models"]:
        key = (model["backbone"], model["num_views"], model["input_resolution"])
        if key in indexed:
            raise ValueError(f"duplicate benchmark model {key}")
        indexed[key] = model
    return indexed


def assert_report(report, out, devices):
    persisted = json.loads((out / "benchmark.json").read_bytes())
    assert report == persisted
    assert report["schema"] == "ravd_benchmark_v1"
    assert report["data"]["image_ids"] == ["photo-1", "photo-2"]
    assert report["settings"]["end_to_end_stages"] == list(STAGES)
    indexed = benchmark_models(persisted)
    assert list(indexed) == [("mobilenet_v3_small", 10, 224), ("resnet18", 10, 224), ("mobilenet_v3_large", 1, 64)]
    assert [row["id"] for row in report["models"]] == IDS
    raw_path = out / report["raw_file"]
    assert hashlib.sha256(raw_path.read_bytes()).hexdigest() == report["raw_sha256"]
    markdown = (out / "benchmark.md").read_text()
    assert "## 一致性与顺序审计" in markdown and "相对极差" in markdown
    balanced = report["settings"]["order"] == "counterbalanced"
    with np.load(raw_path, allow_pickle=False) as raw:
        for row in report["models"]:
            for device in devices:
                result = row[device]
                prefix = f"{row['id']}.{device}"
                repeats = report["settings"][f"{device}_repeats"]
                warmup = report["settings"][f"{device}_warmup"]
                count = repeats * (2 if balanced else 1)
                assert result["status"] == "ok" and result["repeats"] == count
                assert result["timed_distinct_images"] == min(2, repeats)
                assert result["warmup"] == warmup * (2 if balanced else 1)
                assert_series(raw, result["timings_ms"], prefix, count)
                if balanced:
                    assert [p["pass"] for p in result["passes"]] == ["forward", "reverse"]
                    for part in result["passes"]:
                        assert (part["warmup"], part["repeats"], part["timed_distinct_images"]) == (
                            warmup, repeats, min(2, repeats))
                        assert_series(raw, part["timings_ms"], f"{prefix}.{part['pass']}", repeats)
                    for metric in result["timings_ms"]:
                        parts = [raw[f"{prefix}.{p}.{metric}_ns"] for p in ("forward", "reverse")]
                        np.testing.assert_array_equal(raw[f"{prefix}.{metric}_ns"], np.concatenate(parts))

    drift = report["audit"]["order_drift"]
    if balanced:
        peaks = []
        for row in report["models"]:
            assert set(drift["by_model"][row["id"]]) == set(devices)
            for device in devices:
                entry = drift["by_model"][row["id"]][device]
                diffs = []
                for metric in DRIFT:
                    a, b = [p["timings_ms"][metric]["median"] for p in row[device]["passes"]]
                    diff = abs(a - b) / max(min(a, b), 1e-12)
                    assert entry["metrics"][metric] == {"forward_median_ms": a, "reverse_median_ms": b, "rel_diff": diff}
                    diffs.append(diff)
                assert entry["max_rel_diff"] == max(diffs)
                peaks.append(max(diffs))
        assert drift["max_rel_diff"] == max(peaks)
    else:
        assert drift is None

    parity = report["audit"]["geometry_parity"]
    group, = parity["groups"]
    assert (group["num_views"], group["input_resolution"]) == (10, 224)
    assert set(group["devices"]) == set(devices)
    for device in devices:
        for metric in GEOMETRY:
            medians = {m["id"]: m[device]["timings_ms"][metric]["median"] for m in report["models"][:2]}
            low, high = sorted(medians.values())
            assert group["devices"][device][metric] == {"medians_ms": medians, "rel_spread": (high - low) / max(low, 1e-12)}
    if "gpu" in devices:
        assert set(parity["within_model"]) == set(IDS)
        for row in report["models"]:
            for metric in GEOMETRY:
                gpu, cpu = [row[d]["timings_ms"][metric]["median"] for d in ("gpu", "cpu")]
                assert parity["within_model"][row["id"]][metric] == {
                    "gpu_median_ms": gpu, "cpu_median_ms": cpu, "rel_diff": abs(gpu - cpu) / max(min(cpu, gpu), 1e-12)}
    else:
        assert parity["within_model"] == {}


def test_cpu_benchmark_warms_both_geometries_and_times_each_image_in_each_pass(inputs, monkeypatch):
    events, warmed_images, warmed_models = [], [], []
    warmup = benchmark._warmup_runtime
    read = benchmark.dataset._ImageRows.__getitem__
    cleanup, forward, e2e = benchmark._cleanup, benchmark._forward, benchmark._end_to_end

    def record_read(data, index):
        warmed_images.append((data.input_resolution, index))
        return read(data, index)

    def record_warmup(prepared, gpu, n_images):
        assert torch.is_inference_mode_enabled() and torch.get_num_threads() == 1
        model = prepared["model_0"][0]
        with patch.object(benchmark.dataset._ImageRows, "__getitem__", record_read), model.register_forward_hook(
                lambda _, args, output: warmed_models.append(args[0].device.type)):
            warmup(prepared, gpu, n_images)
        events.append("warmup")

    def record_cleanup(device):
        events.append("cleanup")
        cleanup(device)

    def record_forward(*args):
        events.append("forward")
        return forward(*args)

    def record_e2e(model, data, index, device, stamps):
        events.append(index)
        return e2e(model, data, index, device, stamps)

    monkeypatch.setattr(benchmark, "_warmup_runtime", record_warmup)
    monkeypatch.setattr(benchmark, "_cleanup", record_cleanup)
    monkeypatch.setattr(benchmark, "_forward", record_forward)
    monkeypatch.setattr(benchmark, "_end_to_end", record_e2e)
    report = benchmark.run_benchmark(**inputs, device="cpu", cpu_warmup=0, cpu_repeats=2)
    assert report["settings"]["order"] == "counterbalanced" and report["settings"]["device_order"] == "grouped"
    assert report["settings"]["pre_warmup_images_requested"] == 10 and report["settings"]["pre_warmup_images"] == 2
    assert warmed_images == [(None, 0), (None, 1), (64, 0), (64, 1)]
    assert warmed_models == ["cpu"] * 5
    assert events == ["warmup", "cleanup"] + ["forward", "forward", "cleanup", 0, 1, "cleanup"] * 6
    assert report["exclusive"] is None and report["environment"]["gpu_uuid"] is None
    assert all(row["gpu"]["status"].startswith("skipped:") for row in report["models"])
    assert report["settings"]["execution_plan"] == [
        {"pass": direction, "device": "cpu", "model_id": mid}
        for direction, ids in (("forward", IDS), ("reverse", IDS[::-1])) for mid in ids]
    assert_report(report, inputs["out"], ["cpu"])


GPU_FORWARD = [("forward", "gpu", mid) for mid in IDS]
CPU_FORWARD = [("forward", "cpu", mid) for mid in IDS]
GPU_REVERSE = [("reverse", "gpu", mid) for mid in reversed(IDS)]
CPU_REVERSE = [("reverse", "cpu", mid) for mid in reversed(IDS)]
PER_MODEL_FORWARD = [("forward", d, mid) for mid in IDS for d in ("gpu", "cpu")]
PER_MODEL_REVERSE = [("reverse", d, mid) for mid in reversed(IDS) for d in ("gpu", "cpu")]


@pytest.mark.parametrize(("order", "device_order", "steps"), [
    ("given", "grouped", GPU_FORWARD + CPU_FORWARD),
    ("reverse", "grouped", GPU_REVERSE + CPU_REVERSE),
    ("counterbalanced", "grouped", GPU_FORWARD + GPU_REVERSE + CPU_FORWARD + CPU_REVERSE),
    ("given", "per_model", PER_MODEL_FORWARD),
    ("reverse", "per_model", PER_MODEL_REVERSE),
    ("counterbalanced", "per_model", PER_MODEL_FORWARD + PER_MODEL_REVERSE),
])
def test_device_schedules_execute_reported_plan(inputs, monkeypatch, order, device_order, steps):
    """Run both schedule slots on CPU with a small student and the real timing pipeline."""
    class SmallStudent(torch.nn.Module):
        def __init__(self, num_classes, backbone, trainable_stages):
            super().__init__()
            self.backbone = backbone

        def forward(self, x):
            logits = x[:, 0, :2, 0, 0]
            return {"s_over": logits, "pooled": logits}

    measure = benchmark._measure
    backbones = {spec["backbone"]: mid for spec, mid in zip(SPECS, IDS)}
    observed = []

    def measure_on_cpu(model, data, device, warmup, repeats):
        observed.append(("gpu" if device.type == "cuda" else "cpu", backbones[model.backbone], warmup, repeats))
        return measure(model, data, torch.device("cpu"), warmup, repeats)

    monkeypatch.setattr(benchmark.students, "build_student", SmallStudent)
    monkeypatch.setattr(benchmark, "_measure", measure_on_cpu)
    monkeypatch.setattr(benchmark, "_cleanup", lambda device: None)
    monkeypatch.setattr(torch.cuda, "is_available", lambda: True)
    monkeypatch.setattr(torch.cuda, "get_device_properties", lambda device: SimpleNamespace(name="test GPU"))
    receipts = [snapshot((42, GPU_A)), snapshot((42, GPU_A), (os.getpid(), GPU_B))]
    monkeypatch.setattr(benchmark, "_compute_apps", Mock(side_effect=receipts))
    report = benchmark.run_benchmark(**inputs, device="cuda:0", order=order, device_order=device_order,
                                     pre_warmup_images=0, cpu_warmup=0, cpu_repeats=3, gpu_warmup=1, gpu_repeats=1)
    settings = report["settings"]
    assert (settings["order"], settings["device_order"], settings["pre_warmup_images"]) == (order, device_order, 0)
    assert [(s["pass"], s["device"], s["model_id"]) for s in settings["execution_plan"]] == steps
    assert observed == [(d, mid, settings[f"{d}_warmup"], settings[f"{d}_repeats"]) for _, d, mid in steps]
    assert report["compute_apps"] == {"pid": os.getpid(), "start": receipts[0], "end": receipts[1]}
    assert report["environment"]["gpu_uuid"] == GPU_B and report["environment"]["driver_version"] == "driver-b"
    assert report["exclusive"] is True
    assert_report(report, inputs["out"], ["gpu", "cpu"])


@pytest.mark.parametrize(("prop", "visible", "index", "start", "end", "expected"), [
    (UUID(GPU_A[4:]).bytes, "1", 0, snapshot(), snapshot((73, GPU_B)), GPU_A),
    (None, None, 1, snapshot(), snapshot((42, GPU_A), (73, GPU_B)), GPU_B),
    (None, "1,0", 1, snapshot(), snapshot(), GPU_A),
    (None, f"{GPU_B},{GPU_A}", 0, snapshot(), snapshot(), GPU_B),
    (None, "GPU-11111111,GPU-00000000", 1, snapshot(), snapshot(), GPU_A),
    (None, "0,1", 1, snapshot((73, GPU_A)), snapshot((73, GPU_B), (73, GPU_A)), GPU_B),
    (None, None, 0, snapshot((73, GPU_A), (73, GPU_B)), snapshot(), None),
    (None, "1", 1, snapshot(), snapshot(), None),
], ids=["properties", "pid-at-end", "visible-indices", "visible-uuids", "visible-uuid-prefixes",
        "pid-on-two-devices", "ambiguous-pid", "invalid-logical-index"])
def test_resolve_gpu_uuid_and_driver(monkeypatch, prop, visible, index, start, end, expected):
    props = SimpleNamespace(name="test GPU")
    if prop is not None:
        props.uuid = prop
    if visible is None:
        monkeypatch.delenv("CUDA_VISIBLE_DEVICES", raising=False)
    else:
        monkeypatch.setenv("CUDA_VISIBLE_DEVICES", visible)
    monkeypatch.delenv("CUDA_DEVICE_ORDER", raising=False)
    device = torch.device("cuda", index)
    properties = Mock(return_value=props)
    monkeypatch.setattr(torch.cuda, "get_device_properties", properties)
    monkeypatch.setattr(benchmark, "collect_env", lambda: {"gpus": CARDS})
    monkeypatch.setattr(benchmark, "_cpu_model", lambda: "test CPU")
    env = benchmark._environment(device, 73, start, end)
    properties.assert_called_once_with(device)
    assert env["gpu_uuid"] == expected
    assert env["driver_version"] == {GPU_A: "driver-a", GPU_B: "driver-b", None: None}[expected]


UNAVAILABLE = {"status": "unavailable", "reason": "nvidia-smi unavailable"}


@pytest.mark.parametrize(("uuid", "start", "end", "expected"), [
    (GPU_B, snapshot(), snapshot(), True),
    (GPU_B, snapshot((42, GPU_A)), snapshot((73, GPU_B)), True),
    (GPU_B, snapshot((42, GPU_B)), snapshot((73, GPU_B)), False),
    (GPU_B, snapshot((73, GPU_B)), snapshot((42, GPU_B)), False),
    (GPU_B, UNAVAILABLE, snapshot((42, GPU_B)), False),
    (GPU_B, UNAVAILABLE, snapshot((73, GPU_B)), None),
    (GPU_B, snapshot(), UNAVAILABLE, None),
    (None, snapshot(), snapshot(), None),
])
def test_exclusive(uuid, start, end, expected):
    assert benchmark._exclusive(uuid, 73, start, end) is expected


def test_runtime_warmup_on_selected_cuda_device_and_disabled(monkeypatch):
    gpu = torch.device("cuda:2")
    model, data = Mock(), MagicMock(input_resolution=64)
    sample = Mock()
    data.__getitem__.return_value = {"views": sample}
    host = sample.unsqueeze.return_value
    prepared = {"model_0": (model, data, {})}
    sync = Mock()
    monkeypatch.setattr(benchmark, "_sync", sync)
    monkeypatch.setattr(benchmark.students, "predict", Mock())
    benchmark._warmup_runtime(prepared, gpu, 0)
    data.__getitem__.assert_not_called()
    assert model.mock_calls == [] and sync.mock_calls == []
    benchmark._warmup_runtime(prepared, gpu, 1)
    data.__getitem__.assert_called_once_with(0)
    model.to.assert_called_once_with(gpu)
    host.to.assert_called_once_with(gpu)
    assert model.call_args_list == [call(host)] * 5 + [call(host.to.return_value)] * 5
    sync.assert_called_once_with(gpu)
    model.cpu.assert_called_once_with()


def test_cleanup_collects_and_flushes_selected_cuda_device(monkeypatch):
    gpu = torch.device("cuda:2")
    collect, selected, empty, sync = Mock(), MagicMock(), Mock(), Mock()
    monkeypatch.setattr(benchmark.gc, "collect", collect)
    monkeypatch.setattr(torch.cuda, "device", selected)
    monkeypatch.setattr(torch.cuda, "empty_cache", empty)
    monkeypatch.setattr(torch.cuda, "synchronize", sync)
    benchmark._cleanup(torch.device("cpu"))
    collect.assert_called_once_with()
    assert selected.mock_calls == empty.mock_calls == sync.mock_calls == []
    benchmark._cleanup(gpu)
    assert collect.call_count == 2
    selected.assert_called_once_with(gpu)
    empty.assert_called_once_with()
    sync.assert_called_once_with(gpu)


def test_cli_schedule_options(monkeypatch):
    run = Mock()
    monkeypatch.setattr(benchmark, "run_benchmark", run)
    paths = ["--models", "models", "--manifest", "manifest", "--image-root", "images", "--out", "out"]
    benchmark.main(paths)
    options = run.call_args.kwargs
    assert (options["order"], options["device_order"], options["pre_warmup_images"]) == ("counterbalanced", "grouped", 10)
    benchmark.main(paths + ["--order", "reverse", "--device-order", "per_model", "--pre-warmup-images", "0"])
    options = run.call_args.kwargs
    assert (options["order"], options["device_order"], options["pre_warmup_images"]) == ("reverse", "per_model", 0)


@pytest.mark.parametrize("option", [{"order": "random"}, {"device_order": "cpu_first"}, {"pre_warmup_images": -1}])
def test_rejects_invalid_schedule(inputs, option):
    with pytest.raises(ValueError, match="order|warmup"):
        benchmark.run_benchmark(**inputs, **option)
