from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace
from uuid import UUID

import numpy as np
from PIL import Image
import pytest
import torch

from experiments.ravd import benchmark, efficiency, students
from experiments.ravd.data import dataset


@pytest.fixture
def images(tmp_path):
    names = ["z-oriented", "a-second", "train-one"]
    for i, name in enumerate(names):
        pixels = np.random.default_rng(i).integers(0, 256, (29 + i, 47, 3), dtype=np.uint8)
        with Image.fromarray(pixels) as img:
            exif = img.getexif()
            if i == 0:
                exif[274] = 6
            img.save(tmp_path / (name + ".jpg"), exif=exif)
    # Unselected rows deliberately have no file, including the third validation image.
    records = [{"image_id": name, "path": name + ".jpg", "split": split, "label": i % 3}
               for i, (name, split) in enumerate([("sealed", "test"), (names[0], "val"), (names[2], "train"),
                                                  (names[1], "val"), ("beyond-prefix", "val")])]
    catalog = {"schema": "ravd_split_manifest_v1", "dataset": "synthetic",
               "class_names": ["a", "b", "c"], "records": records}
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps(catalog), encoding="utf-8")
    return manifest


def test_cli_writes_reproducible_cpu_results_for_four_students(tmp_path, images):
    tv = pytest.importorskip("torchvision")
    specs = [{"backbone": name, "trainable_stages": stages, "input_resolution": size, "num_classes": 3}
             for name, stages, size in [("mobilenet_v3_small", None, 224), ("resnet18", ["layer4"], None),
                                        ("mobilenet_v3_large", 12, 64), ("efficientnet_b0", 6, 48)]]
    model_dir = tmp_path / "models"
    model_dir.mkdir()
    model_file = model_dir / "M.json"
    checkpoint = model_dir / "student.pt"
    student = students.build_student(3, "efficientnet_b0", trainable_stages=6)
    with torch.no_grad():
        student.overview_head[-1].bias.fill_(7.25)
    torch.save({"epoch": 1, "model_state_dict": student.state_dict()}, checkpoint)
    specs[-1]["checkpoint"] = checkpoint.name
    model_file.write_text(json.dumps({"models": specs}), encoding="utf-8")
    out = tmp_path / "result"

    smi = tmp_path / "nvidia-smi"
    smi.write_text(f"#!{sys.executable}\nimport sys\nfrom pathlib import Path\n"
                   "with Path(__file__).with_suffix('.calls').open('a') as f:\n"
                   "    print(' '.join(sys.argv[1:]), file=f)\nsys.exit(1)\n")
    smi.chmod(0o755)
    subprocess.run([sys.executable, "-m", "experiments.ravd.benchmark", "--models", str(model_file),
                    "--manifest", str(images), "--image-root", str(tmp_path), "--split", "val", "--n-images", "2",
                    "--device", "cuda:0", "--cpu-warmup", "1", "--cpu-repeats", "3", "--out", str(out)],
                   check=True, env={**os.environ, "CUDA_VISIBLE_DEVICES": "", "PATH": str(tmp_path),
                                    "PYTHONDONTWRITEBYTECODE": "1"})
    calls = smi.with_suffix(".calls").read_text().splitlines()
    query = "--query-compute-apps=pid,gpu_uuid,used_memory --format=csv"
    assert calls[0] == calls[-1] == query and calls.count(query) == 2
    assert {p.name for p in out.iterdir()} == {"benchmark.json", "benchmark.md", "raw_timings.npz"}
    report = json.loads((out / "benchmark.json").read_bytes())
    assert report["data"]["n_images"] == report["data"]["n_images_requested"] == 2
    assert report["data"]["image_ids"] == ["z-oriented", "a-second"]
    assert report["data"]["manifest_sha256"] == hashlib.sha256(images.read_bytes()).hexdigest()
    assert report["exclusive"] is None
    assert all(report["compute_apps"][point]["status"] == "unavailable" for point in ("start", "end"))
    env = report["environment"]
    assert env["torch_version"] == str(torch.__version__) and env["torchvision_version"] == tv.__version__
    assert env["cpu_model"] and all(env[k] is None for k in ("gpu_name", "gpu_uuid", "driver_version"))
    settings = report["settings"]
    assert (settings["cpu_warmup"], settings["cpu_repeats"], settings["gpu_warmup"], settings["gpu_repeats"]) == (1, 3, 50, 300)
    assert (settings["dtype"], settings["batch_size"], settings["cpu_threads"]) == ("float32", 1, 1)
    assert settings["model_mode"] == "eval" and settings["inference_mode"]
    assert not any(settings[k] for k in ("cuda_matmul_tf32", "cudnn_tf32", "cudnn_benchmark"))
    assert (settings["raw_unit"], settings["summary_unit"], settings["timer"]) == ("ns", "ms", "time.perf_counter_ns")

    md = (out / "benchmark.md").read_text(encoding="utf-8")
    assert "skipped: no CUDA" in md and "每张原图 MACs" in md
    assert len(report["models"]) == len(specs)
    assert report["raw_sha256"] == hashlib.sha256((out / report["raw_file"]).read_bytes()).hexdigest()
    keys = set()
    with np.load(out / report["raw_file"], allow_pickle=False) as arrays:
        for result, spec in zip(report["models"], specs):
            name = spec["backbone"]
            size = spec["input_resolution"] or 224
            n_views = 1 if name in students.SINGLE_VIEW_BLOCKS else 10
            assert (result["backbone"], result["input_resolution"], result["num_views"]) == (name, size, n_views)
            reference = students.build_student(3, name, trainable_stages=spec["trainable_stages"])
            assert result["params"] == efficiency.count_params(reference)
            assert result["macs_per_image"] == efficiency.count_macs(reference, torch.zeros(1, n_views, 3, size, size))
            assert result["gpu"] == {"status": "skipped: no CUDA", "warmup": 0, "repeats": 0}
            cpu = result["cpu"]
            assert (cpu["status"], cpu["warmup"], cpu["repeats"], cpu["timed_distinct_images"]) == ("ok", 1, 3, 2)
            metrics = cpu["timings_ms"]
            assert set(metrics) == {"forward", "end_to_end", *benchmark.STAGES}
            for metric in metrics.values():
                key = metric["raw_key"]
                assert key not in keys
                keys.add(key)
                ns = arrays[key]
                assert ns.shape == (3,) and ns.dtype == np.int64 and metric["count"] == 3
                assert (ns >= 0).all()
                ms = ns / 1_000_000
                assert metric["median"] == np.median(ms) and metric["mean"] == np.mean(ms)
                assert metric["p10"] == np.percentile(ms, 10) and metric["p90"] == np.percentile(ms, 90)
                assert metric["min"] == min(ms) and metric["max"] == max(ms)
            # Adjacent segments share integer clock readings. The error bound is exactly zero per sample.
            total = arrays[metrics["end_to_end"]["raw_key"]]
            np.testing.assert_array_equal(total, sum(arrays[metrics[s]["raw_key"]] for s in benchmark.STAGES))
            assert (total > 0).all() and metrics["forward"]["min"] > 0
            md_row, = [line for line in md.splitlines() if line.startswith("| " + result["id"] + " ")]
            for field in (name, str(result["params"]["total"]), str(result["macs_per_image"]["total"]),
                          f"{metrics['forward']['median']:.3f}", f"{metrics['end_to_end']['median']:.3f}"):
                assert field in md_row
            if "checkpoint" in spec:
                assert result["weights"] == {"source": "checkpoint", "path": str(checkpoint),
                                             "sha256": hashlib.sha256(checkpoint.read_bytes()).hexdigest()}
                loaded, _, _ = benchmark._student(spec, model_dir)
                assert torch.equal(loaded.overview_head[-1].bias, student.overview_head[-1].bias)
            else:
                assert result["weights"] == {"source": "random_initialization", "seed": 0}
        assert set(arrays.files) == keys


@pytest.mark.parametrize(("backbone", "resolution"), [("mobilenet_v3_small", None), ("efficientnet_b0", 65)])
def test_end_to_end_tensor_equals_evaluation_after_exif(images, backbone, resolution):
    config = {"dataset": "synthetic", "student_backbone": backbone,
              "manifest_path": str(images), "image_root": str(images.parent)}
    if resolution is not None:
        config["input_resolution"] = resolution
    data = dataset.RAVDDataset(config, "val")
    with Image.open(images.parent / "z-oriented.jpg") as jpeg:
        assert jpeg.format == "JPEG" and jpeg.getexif()[274] == 6 and jpeg.width != jpeg.height
    seen = []

    def model(x):
        seen.append(x)
        logits = torch.ones(1, 3)
        return {"s_over": logits, "pooled": logits}

    with benchmark._inference_settings():
        reference = data[0]["views"].unsqueeze(0)
        with benchmark._image_boundaries() as stamps:
            benchmark._end_to_end(model, data, 0, torch.device("cpu"), stamps)
    actual, = seen
    expected_shape = (1, 10, 3, 224, 224) if resolution is None else (1, 1, 3, resolution, resolution)
    assert actual.shape == expected_shape and actual.dtype == reference.dtype == torch.float32
    assert torch.equal(actual, reference)


def test_train_split_cycles_and_fuses_in_eval_mode(tmp_path, images, monkeypatch):
    pytest.importorskip("torchvision")
    config = {"backbone": "mobilenet_v3_large", "num_classes": 3, "trainable_stages": 12, "input_resolution": 48}
    model_list = tmp_path / "M.json"
    model_list.write_text(json.dumps([config]))
    monkeypatch.setattr(torch.cuda, "is_available", lambda: False)
    fused_probs, build = students.fused_probs, students.build_student
    calls, jpeg_reads = [], []
    read_bytes = Path.read_bytes

    def count_reads(path):
        if path.suffix == ".jpg":
            jpeg_reads.append(path.name)
        return read_bytes(path)

    def record_fusion(out):
        calls.append("fusion")
        return fused_probs(out)

    def record_forward(model, x):
        calls.append("forward")
        assert torch.is_inference_mode_enabled() and not model.training and torch.get_num_threads() == 1
        assert x[0].dtype == torch.float32 and not torch.backends.cudnn.benchmark
        assert not torch.backends.cuda.matmul.allow_tf32 and not torch.backends.cudnn.allow_tf32

    def build_observed(*args, **kwargs):
        model = build(*args, **kwargs)
        model.register_forward_pre_hook(record_forward)
        return model

    monkeypatch.setattr(students, "build_student", build_observed)
    monkeypatch.setattr(students, "fused_probs", record_fusion)
    monkeypatch.setattr(Path, "read_bytes", count_reads)
    threads = torch.get_num_threads()
    report = benchmark.run_benchmark(model_list, images, images.parent, tmp_path / "out", split="train",
                                     device="cpu", n_images=5, gpu_warmup=2, gpu_repeats=4, cpu_warmup=1, cpu_repeats=2)
    assert torch.get_num_threads() == threads
    assert report["data"]["image_ids"] == ["train-one"] and report["data"]["n_images_requested"] == 5
    assert (report["settings"]["gpu_warmup"], report["settings"]["gpu_repeats"]) == (2, 4)
    assert calls == ["forward"] + ["forward", "fusion"] * 6
    assert jpeg_reads == ["train-one.jpg"] * 3
    order = []
    benchmark._samples(order.append, size=3, warmup=2, repeats=5)
    assert order == [0, 1, 0, 1, 2, 0, 1]


def test_test_split_rejected_before_reading_files(tmp_path, capsys):
    with pytest.raises(SystemExit) as exc:
        benchmark.main(["--models", "missing", "--manifest", "missing", "--image-root", ".", "--out", str(tmp_path),
                        "--split", "test"])
    assert exc.value.code == 2 and "invalid choice: 'test'" in capsys.readouterr().err
    with pytest.raises(ValueError, match="train or val"):
        benchmark.run_benchmark(None, None, None, None, split="test")


def test_cuda_timing_boundaries_without_hardware(monkeypatch):
    device = torch.device("cuda:3")
    events, stamps = [], []

    def clock():
        events.append("clock")
        return len(events)

    def sync(selected):
        assert selected == device
        events.append("sync")

    class Input:
        def unsqueeze(self, dim):
            assert dim == 0
            events.append("batch")
            return self

        def to(self, selected):
            assert selected == device
            events.append("h2d")
            return self

    x = Input()

    class Rows:
        def __getitem__(self, index):
            assert index == 0
            stamps.extend([clock(), clock(), clock()])
            return {"views": x}

    def model(arg):
        assert arg is x
        events.append("model")
        return "logits"

    class Prediction:
        def cpu(self):
            events.append("d2h")
            return self

        def item(self):
            events.append("host class")
            return 2

    def predict(logits):
        assert logits == "logits"
        events.append("fusion+argmax")
        return Prediction()

    monkeypatch.setattr(torch.cuda, "synchronize", sync)
    monkeypatch.setattr(benchmark, "perf_counter_ns", clock)
    monkeypatch.setattr(students, "predict", predict)
    benchmark._forward(model, x, device)
    assert events == ["sync", "clock", "model", "fusion+argmax", "sync", "clock"]
    events.clear()
    benchmark._end_to_end(model, Rows(), 0, device, stamps)
    assert events == ["sync", "clock", "clock", "clock", "batch", "clock", "h2d", "sync", "clock",
                      "model", "fusion+argmax", "sync", "clock", "d2h", "host class", "sync", "clock"]


def test_exclusivity_uses_both_snapshots_and_only_the_target_uuid(monkeypatch):
    target = "GPU-aaaaaaaa-0000-0000-0000-000000000001"
    other = "GPU-bbbbbbbb-0000-0000-0000-000000000002"
    native = SimpleNamespace(bytes=list(UUID(target[4:]).bytes))
    assert benchmark._gpu_uuid(native) == benchmark._gpu_uuid(target[4:]) == target
    header = "pid, gpu_uuid, used_gpu_memory [MiB]\n"
    pid = os.getpid()
    text = header + f"{pid}, {target}, 42 MiB\n{pid + 1}, {other}, 5 MiB\n"

    def smi(cmd, **kwargs):
        assert cmd == ["nvidia-smi", "--query-compute-apps=pid,gpu_uuid,used_memory", "--format=csv"]
        return subprocess.CompletedProcess(cmd, 0, text)

    monkeypatch.setattr(subprocess, "run", smi)
    own = benchmark._compute_apps()
    assert own["status"] == "ok" and own["processes"][0]["used_memory"] == "42 MiB"
    text += f"{pid + 2}, {target}, 6 MiB\n"
    shared = benchmark._compute_apps()
    text = header
    empty = benchmark._compute_apps()
    text = "driver unavailable"
    unknown = benchmark._compute_apps()
    assert empty == {"status": "ok", "processes": []} and unknown["status"] == "unavailable"
    assert benchmark._exclusive(target, pid, empty, own) is True
    for first, last in ((shared, own), (own, shared), (unknown, shared)):
        assert benchmark._exclusive(target, pid, first, last) is False
    assert benchmark._exclusive(target, pid, own, unknown) is None
    assert benchmark._exclusive(None, pid, own, shared) is None
