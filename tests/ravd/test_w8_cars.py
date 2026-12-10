"""Core tests for Stanford Cars splits, parquet export, targets, 40-job matrix, and smoke."""
from collections import Counter
from functools import partial
from io import BytesIO
from itertools import product
import json
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace

import numpy as np
from PIL import Image
import pytest
from scipy.io import savemat
import torch

from analysis.ravd_replay import region_target_decompose as decompose, w8_cars_jobs as jobs
from experiments.ravd import single_flip, single_targets, single_training, students, teacher, train
from experiments.ravd.data import splits, stanford_cars
from tests.ravd.test_replay_version_c import BNStudent
from tools import gpu_pool, prepare_stanford_cars as prep


def sizes(classes, train_count, test_count):
    return dict(num_classes=classes, official_train=train_count, official_test=test_count,
                train=train_count - 5 * classes, val=5 * classes, test=test_count, val_per_class=5)


def layout(root, expected, *, test_images=True):
    rng = np.random.default_rng(307)
    devkit = root / "devkit"
    devkit.mkdir(parents=True)
    n = expected["num_classes"]
    names = [f"Variant {k}" for k in range(n)]
    savemat(devkit / "cars_meta.mat", {"class_names": np.asarray(names, dtype=object)})
    for split, mat in stanford_cars.ANNOTATIONS.items():
        directory = root / f"cars_{split}"
        directory.mkdir()
        annotations = []
        for i in range(expected[f"official_{split}"]):
            label = i % n
            name = f"{i+1:05d}.jpg"
            if test_images or split == "train":
                pixels = rng.integers(0, 160, (14, 18, 3), dtype=np.uint8)
                signal = (label + int(i // n % 4 == 0)) % n
                pixels[:, :, 0] += int(90 * signal / (n - 1))
                Image.fromarray(pixels).save(directory / name)
            annotations.append((label + 1, name))
        savemat(devkit / mat, {"annotations": np.array(annotations, dtype=[("class", object), ("fname", object)])})


def test_official_counts_hash_ranks_folds_and_seal(tmp_path):
    expected = sizes(196, 8144, 8041)
    assert splits.EXPECTED["cars"] == expected
    layout(tmp_path, expected, test_images=False)
    manifest = splits.build_manifest("cars", tmp_path)
    assert manifest == splits.build_manifest("cars", tmp_path)
    assert prep.validate(tmp_path) == {"num_classes": 196, "official_train": 8144}
    assert manifest["scope"] == "development" and manifest["test_sealed"] is True
    assert manifest["counts"] == {"train": 7164, "val": 980} and len(manifest["class_names"]) == 196
    assert manifest["per_class_counts"]["val"] == [5] * 196
    assert {r["split"] for r in manifest["records"]} == {"train", "val"}
    assert all(r["path"].startswith("cars_train/") for r in manifest["records"])
    full = splits.build_manifest("cars", tmp_path, include_test=True, skip_images=True)
    assert full["counts"] == {"train": 7164, "val": 980, "test": 8041}
    assert {r["image_id"]: (r["split"], r["fold"]) for r in full["records"] if r["split"] != "test"} == {
        r["image_id"]: (r["split"], r["fold"]) for r in manifest["records"]}


def test_mirror_parquet_export_train_only(tmp_path, monkeypatch):
    shard = tmp_path / "data/train-00000-of-00001.parquet"
    shard.parent.mkdir()
    shard.touch()
    (shard.parent / "test-00000-of-00001.parquet").touch()
    stage = tmp_path / "export"
    stage.mkdir()
    raw = BytesIO()
    Image.new("RGB", (12, 12)).save(raw, format="JPEG")
    rows = [{"image": {"path": name, "bytes": raw.getvalue()}, "label": i % 2}
            for i, name in enumerate(["cars_train/00412.jpg", "opaque-digest", "opaque-digest", None])]

    class TrainingShard:
        def __init__(self, path):
            assert path == shard
            features = {"label": {"names": ["Sedan", "Coupe"]}}
            self.schema_arrow = SimpleNamespace(metadata={b"huggingface": json.dumps({"info": {"features": features}})})

        def iter_batches(self, *, batch_size, columns):
            assert columns == ["image", "label"]
            yield SimpleNamespace(to_pylist=lambda: rows)

        def close(self):
            pass

    arrow = ModuleType("pyarrow")
    arrow.parquet = SimpleNamespace(ParquetFile=TrainingShard)
    monkeypatch.setitem(sys.modules, "pyarrow", arrow)
    monkeypatch.setitem(sys.modules, "pyarrow.parquet", arrow.parquet)
    prep._export_parquet(tmp_path, stage, ("train",))
    records, names = splits.parse_cars(stage)
    assert names == ["Sedan", "Coupe"] and [r["label"] for r in records] == [0, 1, 0, 1]
    assert [Path(r["path"]).name for r in records] == ["00412.jpg", "mirror_00002.jpg", "mirror_00003.jpg", "mirror_00004.jpg"]
    assert not (stage / "cars_test").exists()


class TinyTeacher(torch.nn.Module):
    def forward_features(self, pixels):
        return {"x_norm_clstoken": pixels[:, :, ::16, ::16].mean(dim=(-2, -1))}


@pytest.fixture(scope="module")
def pipeline(tmp_path_factory):
    root = tmp_path_factory.mktemp("cars-w8")
    expected = sizes(2, 144, 4)
    layout(root / "data", expected, test_images=False)
    paths = dict(manifest_path="dev.json", image_root="data", teacher_dir="teacher", teacher_weights_path="dino.pth",
                 hub_dir="hub", targets_dir="targets/cars", pretrained_state_path="student.pth")
    spec = root / "paths.json"
    spec.write_text(json.dumps({"cars": paths}))
    (root / "dino.pth").write_bytes(b"synthetic teacher")
    (root / "student.pth").write_bytes(b"synthetic student")
    previous = torch.get_num_threads()
    with pytest.MonkeyPatch.context() as patch, torch.random.fork_rng(devices=[]):
        patch.setitem(splits.EXPECTED, "cars", expected)
        patch.setattr(teacher, "load_dinov2_vitb14", lambda *args: TinyTeacher())
        def student(num_classes, backbone=None, pretrained_state=None, **options):
            return BNStudent(num_classes, backbone, pretrained_state, **options)
        patch.setattr(students, "build_student", student)
        patch.setattr(train, "run_training", partial(train.run_training, student_factory=student))
        splits.main(["--dataset", "cars", "--root", str(root / "data"), "--out", str(root / "dev.json")])
        common = ["--spec", str(spec), "--device", "cpu", "--workers", "0"]
        assert jobs.main(["prepare-targets", *common, "--batch-size", "4"]) == 0
        assert jobs.main(["calibrate", *common, "--cal-dir", str(root / "cal")]) == 0
        assert jobs.main(["generate", "--spec", str(spec), "--cal-dir", str(root / "cal"), "--out",
                          str(root / "configs"), "--runs-dir", str(root / "runs")]) == 0
        yield root
    torch.set_num_threads(previous)


def test_teacher_cache_targets_and_decomposition(pipeline, tmp_path):
    root = pipeline
    manifest = json.loads((root / "dev.json").read_text())
    rows = [r for r in manifest["records"] if r["split"] == "train"]
    labels, folds = (np.asarray([r[k] for r in rows]) for k in ("label", "fold"))
    directory = root / "targets/cars"
    with (np.load(directory / "crop.npz") as crop, np.load(directory / "crop_donor.npz") as donor,
          np.load(directory / "crop_class_mean.npz") as means):
        expected = crop["region_targets"]
        donors = donor["donor_rows"]
        assert np.all(folds[donors] != folds) and np.array_equal(labels[donors], labels)
        np.testing.assert_array_equal(donor["region_targets"], expected[donors])
        other = (labels == labels[0]) & (folds != folds[0])
        np.testing.assert_allclose(means["region_targets"][0, 0], expected[other].mean(axis=(0, 1), dtype="f8"))
    cfg = root / "configs/w8_cars_dinov2_mnv3l_region_uniform_vfixed_s101.json"
    dest = tmp_path / "cars.json"
    assert decompose.main([str(root / "targets"), "--dataset", "cars", "--coef-config", str(cfg), "--out", str(dest)]) == 0
    r = json.loads(dest.read_text())["cars"]
    assert r["n_images"] == len(rows) and r["classes"] == 2
    assert r["lambda_l1_vfixed"] == json.loads(cfg.read_text())["coef_a"] * r["l1_vfixed"]["mean"]


def test_matrix_scales_pool_plan_and_seal_guard(pipeline, tmp_path, capsys):
    root, cal = pipeline / "configs", pipeline / "cal"
    rows = json.loads((root / "manifest.json").read_text())["jobs"]
    arms = ("G_modern", "G_modern_ls", "region_uniform", "region_uniform_vfixed", "region_uniform_donor",
            "region_uniform_class_mean", "crop_replay_recal", "crop_replay_bn")
    assert len(rows) == 40 and {(r["arm"], r["seed"]) for r in rows} == set(product(arms, [101, 211, 307, 401, 503]))
    assert gpu_pool.main(["plan", "--queue", str(root / "single.queue.json"), "--queue", str(root / "replay.queue.json")]) == 0
    plan = json.loads(capsys.readouterr().out)
    assert plan["total_jobs"] == 40
    assert Counter((j["source_queue"], j["kind"]) for j in plan["plan"]) == {
        ("w8_cars_single", "single_full"): 30, ("w8_cars_replay", "replay_full"): 10}
    assert gpu_pool._DATASET_COST_FACTOR["cars"] == 1.43
    for row in rows:
        cfg = train.validate_config(root / row["config"])
        assert cfg["development_only"] is True and cfg["val_bn_recal"] is True
        assert single_flip.student_options(cfg) == {"trainable_stages": 0, "freeze_bn": False}
        if row["arm"] not in ("G_modern", "G_modern_ls"):
            single_training.check_calibrations(cfg)
    bad = json.loads((pipeline / "dev.json").read_text())
    bad["records"].append({"split": "test"})
    bad_path = tmp_path / "bad.json"
    bad_path.write_text(json.dumps(bad))
    paths = {**jobs.load_dataset_paths(pipeline / "paths.json"), "manifest_path": str(bad_path)}
    with pytest.raises(ValueError, match="only training"):
        jobs.generate(paths, cal, tmp_path / "out", runs_dir=tmp_path / "runs")


def test_smoke_raw_and_recal_history(pipeline, tmp_path):
    assert jobs.main(["smoke", "--spec", str(pipeline / "paths.json"), "--cal-dir", str(pipeline / "cal"),
                      "--device", "cpu", "--workers", "0", "--out", str(tmp_path)]) == 0
    report = json.loads((tmp_path / "smoke_cars_s101.json").read_text())
    assert report["passed"] and list(report["arms"]) == ["G_modern", "crop_replay_bn"]
    for arm, result in report["arms"].items():
        assert result["selection_source"] == ("recal" if arm == "G_modern" else "raw")
        epoch = result["epoch"]
        assert epoch["epoch"] == 1 and "macro_recall" in epoch["val_metrics_raw"] and "macro_recall" in epoch["val_metrics"]
