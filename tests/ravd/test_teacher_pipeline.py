from __future__ import annotations

import hashlib
import json
from pathlib import Path
import subprocess
import sys
from unittest.mock import Mock
from zipfile import ZIP_STORED, ZipFile

import numpy as np
from PIL import Image
import pytest
from scipy.special import logsumexp
import torch

from experiments.ravd import teacher, teacher_pipeline, views, weights
from experiments.ravd.data.dataset import RAVDDataset


_CACHES = {f"{split}_{kind}.{ext}" for split in ("train", "val")
           for kind in ("global", "views") for ext in ("npz", "json")}
_OUTPUTS = {"formal_head.npz", "oof_heads.npz", "oof_view_logits.npz", "formal_view_logits.npz",
            "teacher_report.json"}
_FIT_KEYS = ("nit", "nfev", "continued", "first_attempt_message")
_ENCODER_SHA = hashlib.sha256(b"fixed RGB projection").hexdigest()


class ProjectionEncoder(torch.nn.Module):
    def __init__(self):
        super().__init__()
        self.input_shapes = []
        self.register_buffer("projection", torch.tensor([
            [1, 0, 0, -1, 2, 0, 0, 0.5], [0, 1, 0, 0, 0, -1, 0, 0], [0, 0, 1, 0, 0, 0, 2, 0],
        ], dtype=torch.float32))

    def forward_features(self, x):
        self.input_shapes.append(tuple(x.shape))
        rgb = x[:, :, 100, 56::112].mean(dim=-1)
        return {"x_norm_clstoken": rgb @ self.projection}


def _sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _archive(path):
    with ZipFile(path) as archive:
        assert all(member.compress_type == ZIP_STORED for member in archive.infolist())
    with np.load(path, allow_pickle=False) as archive:
        return dict(archive)


@pytest.fixture
def case(tmp_path):
    image_root = tmp_path / "images"
    image_root.mkdir()
    records = []

    def add(split, image_id, label, level, width, fold=None):
        path = image_root / f"{image_id}.png"
        if split == "test":
            invalid = b"unreadable test image"
            path.write_bytes(invalid)
            digest = hashlib.sha256(invalid).hexdigest()
        else:
            pixels = np.full((9, width, 3), (level, 117, 143), dtype=np.uint8)
            pixels[:, :width // 4, 0] = 255 - level
            pixels[:5, -width // 4:, 0] = 18
            pixels[5:, -width // 4:, 0] = 235
            image = Image.fromarray(pixels)
            if len(records) % 2:
                exif = Image.Exif()
                exif[274] = 6
                image.transpose(Image.Transpose.ROTATE_90).save(path, exif=exif)
            else:
                image.save(path)
            digest = _sha(path)
        records.append({"split": split, "image_id": image_id, "path": path.name, "label": label,
                        "fold": fold, "dup_group": None, "file_sha256": digest})

    # Each fold contains conflicting labels at the same feature value, with a positive overall signal.
    for k, amplitude in enumerate((32, 46, 59, 74, 87)):
        labels = (0, 1, 1, 1) if k % 2 else (0, 0, 1, 0)
        for j, sign in enumerate((-1, -1, 1, 1)):
            add("train", f"训练-{k}-{j}", labels[j], 128 + sign * amplitude, 31 + 2 * k, k)
    for i, (level, label) in enumerate(((24, 0), (230, 1), (123, 0), (134, 1),
                                        (148, 1), (160, 0), (124, 0))):
        add("val", f"验证-{i}", label, level, 31 + 2 * i)
    add("test", "封存", 0, 0, 0)
    np.random.default_rng(503).shuffle(records)
    manifest = {"schema": "ravd_split_manifest_v1", "dataset": "synthetic",
                "class_names": ["蓝", "金"], "records": records}
    path = tmp_path / "manifest.json"
    path.write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
    return path, image_root, tmp_path / "teacher"


def _run(case, encoder=None, *, encoder_sha256=_ENCODER_SHA, **options):
    return teacher_pipeline.run_pipeline(*case, encoder=encoder if encoder is not None else ProjectionEncoder(),
                                         device="cpu", batch_size=3, num_workers=0, encoder_sha256=encoder_sha256,
                                         **options)


def _metrics(logits, y):
    matched = logits.argmax(axis=1) == y
    nll = (logsumexp(logits, axis=1) - logits[np.arange(len(y)), y]).mean()
    return {"correct": int(matched.sum()), "accuracy": matched.mean(), "nll": nll,
            "macro_recall": np.mean([matched[y == label].mean() for label in np.unique(y)])}


@pytest.mark.parametrize(("size_args", "size"), [({}, 448), ({"teacher_size": 224}, 224)], ids=["default", "224"])
def test_pipeline_feature_geometry_order_hashes_and_test_isolation(case, monkeypatch, size_args, size):
    path, image_root, out = case
    manifest = json.loads(path.read_text())
    records = manifest["records"]
    encoder = ProjectionEncoder()
    opened, setup = [], []
    original_load = views.load_oriented_rgb
    original_setup = teacher_pipeline.train.apply_determinism

    def configure(device):
        original_setup(device)
        setup.append(device)

    def guarded_load(image_path):
        assert setup and image_path.name != "封存.png"
        opened.append(image_path.name)
        return original_load(image_path)

    with monkeypatch.context() as patch:
        patch.setattr(teacher_pipeline.train, "apply_determinism", configure)
        patch.setattr(views, "load_oriented_rgb", guarded_load)
        report = _run(case, encoder, **size_args)
    assert opened == [r["path"] for split in ("train", "val") for r in records if r["split"] == split]
    batch_sizes = [shape[0] for shape in encoder.input_shapes]
    assert sum(batch_sizes) == 11 * len(opened) and max(batch_sizes) <= 3
    assert {shape[1:] for shape in encoder.input_shapes} == {(3, size, size)}
    assert {p.name for p in out.iterdir()} == _CACHES | _OUTPUTS
    assert report.keys() == {"lambda_table", "lambda", "fit_info", "val_global", "val_view_top1",
                             "val_view_macro_recall", "tau", "formal_raw_temperature", "fold_accuracy_gap",
                             "N_train", "N_val", "C", "D", "split_manifest_sha256", "encoder_sha256",
                             "artifact_sha256"}
    assert report["fit_info"].keys() == {"formal", "oof"}
    text = (out / "teacher_report.json").read_text(encoding="utf-8")
    assert text.rstrip("\n") == json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False)
    artifacts = (_CACHES | _OUTPUTS) - {"teacher_report.json"}
    assert report["artifact_sha256"] == {name: _sha(out / name) for name in artifacts}
    assert report["encoder_sha256"] == _ENCODER_SHA and report["split_manifest_sha256"] == _sha(path)
    assert [report[key] for key in ("N_train", "N_val", "C", "D")] == [20, 7, 2, 8]
    code_root = Path(teacher.__file__).parent
    code = {p.relative_to(code_root).as_posix(): _sha(p) for p in code_root.rglob("*.py")}
    class_order = json.dumps(manifest["class_names"], ensure_ascii=False, separators=(",", ":"))
    for split in ("train", "val"):
        rows = [r for r in records if r["split"] == split]
        ids = [r["image_id"] for r in rows]
        assert ids != sorted(ids)
        sizes, expected_global, expected_views = [], [], []
        for row in rows:
            with original_load(image_root / row["path"]) as image:
                sizes.append(list(image.size))
                center = views.normalize(views.teacher_center_crop(views.to_float_tensor(image), size))
                expected_global.append(encoder.forward_features(center[None])["x_norm_clstoken"][0].numpy())
                aligned = views.teacher_views(image, size)
                expected_views.append(encoder.forward_features(aligned)["x_norm_clstoken"].numpy())
        assert all(w > h for w, h in sizes)
        assert not np.array_equal(expected_global, np.asarray(expected_views)[:, 0])
        all_boxes = [[list(box) for box in views.grid_boxes(*source_size)] for source_size in sizes]
        for kind, expected in (("global", expected_global), ("views", expected_views)):
            cache = out / f"{split}_{kind}.npz"
            assert _archive(cache).keys() == {"features"}
            arrays, meta = teacher.load_cache(cache, expected_image_ids=ids)
            assert meta == {"dataset": "synthetic", "split": split, "image_ids": ids,
                            "labels": [r["label"] for r in rows], "oriented_sizes": sizes,
                            "class_order_sha256": hashlib.sha256(class_order.encode("utf-8")).hexdigest(),
                            "view_boxes": all_boxes if kind == "views" else [boxes[:1] for boxes in all_boxes],
                            "encoder_sha256": _ENCODER_SHA, "head_sha256": "none",
                            "preprocessing_id": views.preprocessing_id(size), "split_manifest_sha256": _sha(path),
                            "code_sha256": code}
            assert arrays["features"].dtype == np.float32
            np.testing.assert_array_equal(arrays["features"].view(np.uint32), np.asarray(expected).view(np.uint32))


def test_fold_heads_logits_and_report_against_independent_calculations(case):
    _run(case)
    path, _, out = case
    records = json.loads(path.read_text())["records"]
    rows = [r for r in records if r["split"] == "train"]
    folds = np.array([r["fold"] for r in rows])
    y = np.array([r["label"] for r in rows])
    val_y = np.array([r["label"] for r in records if r["split"] == "val"])
    ids = [r["image_id"] for r in rows]
    x, crops, val_x, val_crops = (_archive(out / f"{name}.npz")["features"].astype(np.float64)
                                  for name in ("train_global", "train_views", "val_global", "val_views"))
    formal = _archive(out / "formal_head.npz")
    heads = _archive(out / "oof_heads.npz")
    oof = _archive(out / "oof_view_logits.npz")
    raw = _archive(out / "formal_view_logits.npz")
    report = json.loads((out / "teacher_report.json").read_text())
    assert formal.keys() == {"W", "b", "lam"}
    W, b, lam = formal["W"], formal["b"], formal["lam"]
    assert (W.shape, b.shape, lam.shape) == ((2, 8), (2,), ())
    assert W.dtype == b.dtype == lam.dtype == np.float64
    assert heads.keys() == {"W", "b", "tau", *(f"train_indices_{k}" for k in range(5))}
    assert (heads["W"].shape, heads["b"].shape, heads["tau"].shape) == ((5, 2, 8), (5, 2), (5,))
    assert heads["W"].dtype == heads["b"].dtype == heads["tau"].dtype == np.float64
    assert oof.keys() == {"image_ids", "folds", "logits", "tau_per_image"}
    assert raw.keys() == {"image_ids", "logits"}
    assert oof["folds"].dtype == np.int64 and oof["tau_per_image"].dtype == np.float64
    np.testing.assert_array_equal(oof["folds"], folds)
    for archive in (oof, raw):
        assert archive["image_ids"].dtype.kind == "U" and archive["image_ids"].tolist() == ids
        assert archive["logits"].shape == (len(ids), 10, 2) and archive["logits"].dtype == np.float64
    np.testing.assert_array_equal(raw["logits"], crops @ W.T + b)
    for i, k in enumerate(folds):
        np.testing.assert_array_equal(oof["logits"][i], crops[i] @ heads["W"][k].T + heads["b"][k])
    assert not np.array_equal(raw["logits"], oof["logits"])

    table = report["lambda_table"]
    assert [r["lambda"] for r in table] == list(teacher.LAMBDA_GRID)
    assert lam == report["lambda"] == max(table, key=lambda r: (r["correct"], -r["nll"], r["lambda"]))["lambda"]
    for row in table:
        assert row.keys() == {"lambda", "correct", "accuracy", "macro_recall", "nll"}
        fitted_W, fitted_b, info = teacher.fit_linear_head(x, y, 2, row["lambda"])
        expected = _metrics(val_x @ fitted_W.T + fitted_b, val_y)
        for key, value in expected.items():
            if key == "nll":
                assert row[key] == pytest.approx(value, rel=0, abs=1e-15)
            else:
                assert row[key] == value
        if row["lambda"] == lam:
            np.testing.assert_array_equal(W, fitted_W)
            np.testing.assert_array_equal(b, fitted_b)
            assert report["fit_info"]["formal"] == {key: info[key] for key in _FIT_KEYS}
            assert report["val_global"] == {key: row[key] for key in expected}
    view_metrics = [_metrics(val_crops[:, j] @ W.T + b, val_y) for j in range(10)]
    np.testing.assert_array_equal(report["val_view_top1"], [m["accuracy"] for m in view_metrics])
    np.testing.assert_array_equal(report["val_view_macro_recall"], [m["macro_recall"] for m in view_metrics])
    assert len(set(report["val_view_top1"])) > 1
    assert report["val_view_top1"] != report["val_view_macro_recall"]

    tau, gap = [], []
    formal_accuracy = ((val_x @ W.T + b).argmax(axis=1) == val_y).mean()
    assert len(report["fit_info"]["oof"]) == 5
    for k in range(5):
        held = folds == k
        indices = heads[f"train_indices_{k}"]
        assert indices.dtype == np.int64
        np.testing.assert_array_equal(indices, np.flatnonzero(~held))
        fold_W, fold_b, info = teacher.fit_linear_head(x[~held], y[~held], 2, float(lam))
        np.testing.assert_array_equal(heads["W"][k], fold_W)
        np.testing.assert_array_equal(heads["b"][k], fold_b)
        assert report["fit_info"]["oof"][k] == {key: info[key] for key in _FIT_KEYS}
        tau.append(weights.fit_temperature(x[held] @ fold_W.T + fold_b, y[held]))
        gap.append(((val_x @ fold_W.T + fold_b).argmax(1) == val_y).mean() - formal_accuracy)
    np.testing.assert_array_equal(heads["tau"], tau)
    np.testing.assert_array_equal(report["tau"], tau)
    np.testing.assert_array_equal(oof["tau_per_image"], np.asarray(tau)[folds])
    assert report["formal_raw_temperature"] == np.mean(tau)
    np.testing.assert_array_equal(report["fold_accuracy_gap"], gap)
    assert len(set(tau)) == 5 and any(gap)


@pytest.mark.parametrize("teacher_size", [448, 224])
def test_training_dataset_consumes_formal_targets(case, teacher_size):
    _run(case, teacher_size=teacher_size)
    path, image_root, out = case
    config = {"manifest_path": str(path), "dataset": "synthetic", "image_root": str(image_root),
              "teacher_global_cache": str(out / "train_global.npz"), "teacher_view_cache": str(out / "train_views.npz"),
              "formal_head_path": str(out / "formal_head.npz"), "weight_table_path": None}
    dataset = RAVDDataset(config, "train")
    records = json.loads(path.read_text())["records"]
    rows = [(i, r) for i, r in enumerate(records) if r["split"] == "train"]
    head = _archive(out / "formal_head.npz")
    expected = {}
    for kind in ("global", "views"):
        features = _archive(out / f"train_{kind}.npz")["features"].astype(np.float64)
        expected[kind] = (features @ head["W"].T + head["b"]).astype(np.float32)
    assert len(dataset) == len(rows)
    for i, (index, row) in enumerate(rows):
        sample = dataset[i]
        assert (sample["image_id"], sample["row_index"], sample["y"]) == (row["image_id"], index, row["label"])
        assert sample["views"].shape == (10, 3, 224, 224)
        np.testing.assert_array_equal(sample["t_glob"].numpy(), expected["global"][i])
        np.testing.assert_array_equal(sample["t_views"].numpy(), expected["views"][i])


def test_cache_resume_reuses_only_matching_complete_pairs(case, monkeypatch):
    _, _, out = case
    encoder = ProjectionEncoder()
    first = _run(case, encoder)
    calls = list(encoder.input_shapes)
    initial = {p.name: _sha(p) for p in out.iterdir()}
    cache_times = {name: (out / name).stat().st_mtime_ns for name in _CACHES}
    for name in _OUTPUTS:
        (out / name).unlink()
    with monkeypatch.context() as patch:
        patch.setattr(views, "load_oriented_rgb", lambda p: pytest.fail(f"reopened cached image {p}"))
        with pytest.raises(ValueError, match="encoder_sha256"):
            _run(case, encoder, encoder_sha256="0" * 64)
        with pytest.raises(ValueError, match="preprocessing_id"):
            _run(case, encoder, teacher_size=224)
        assert _run(case, encoder) == first
    assert encoder.input_shapes == calls
    assert {p.name: _sha(p) for p in out.iterdir()} == initial
    assert {name: (out / name).stat().st_mtime_ns for name in _CACHES} == cache_times

    for name in _OUTPUTS | {"val_global.npz"}:
        (out / name).unlink()
    with pytest.raises(FileNotFoundError, match="val_global"):
        _run(case, encoder)
    (out / "val_global.json").unlink()
    sidecar = out / "val_views.json"
    original = sidecar.read_bytes()
    for key in ("split_manifest_sha256", "preprocessing_id"):
        data = json.loads(original)
        data["meta"][key] = "different"
        sidecar.write_text(json.dumps(data))
        with pytest.raises(ValueError, match=key):
            _run(case, encoder)
        assert not (out / "val_global.npz").exists()
    sidecar.write_bytes(original)
    assert encoder.input_shapes == calls
    with monkeypatch.context() as patch:
        patch.setattr(views, "teacher_views", lambda *args: pytest.fail("recomputed a cached view"))
        assert _run(case, encoder) == first
    assert sum(shape[0] for shape in encoder.input_shapes[len(calls):]) == first["N_val"]
    assert {p.name: _sha(p) for p in out.iterdir()} == initial


@pytest.mark.parametrize("name", sorted(_OUTPUTS))
def test_existing_head_logits_or_report_refuses_overwrite(tmp_path, name):
    out = tmp_path / "teacher"
    out.mkdir()
    (out / name).write_bytes(b"existing output")
    with pytest.raises(FileExistsError, match=name):
        _run((tmp_path / "manifest.json", tmp_path, out))
    assert list(out.iterdir()) == [out / name]
    assert (out / name).read_bytes() == b"existing output"


@pytest.mark.parametrize(("teacher_name", "size"), [("dinov2_vitb14", 448), ("tv_vit_b16", 224)])
def test_cli_loads_local_teacher_and_hashes_weight_file(tmp_path, monkeypatch, teacher_name, size):
    encoder = ProjectionEncoder()
    hub, weight_file = tmp_path / "hub", tmp_path / "vit.pt"
    weight_file.write_bytes(b"fixture weight bytes")
    load = Mock(return_value=encoder)
    run = Mock()
    monkeypatch.delenv("CUBLAS_WORKSPACE_CONFIG", raising=False)
    monkeypatch.setattr(teacher, f"load_{teacher_name}", load)
    monkeypatch.setattr(teacher_pipeline, "run_pipeline", run)
    paths = (tmp_path / "manifest.json", tmp_path / "images", tmp_path / "teacher")
    if teacher_name == "dinov2_vitb14":
        flags, load_args = ["--hub-dir", str(hub)], (hub, weight_file)
    else:
        flags, load_args = ["--teacher", teacher_name], (weight_file,)
    teacher_pipeline.main(["--manifest", str(paths[0]), "--image-root", str(paths[1]), "--out", str(paths[2]),
                           "--weights", str(weight_file), *flags])
    load.assert_called_once_with(*load_args)
    run.assert_called_once_with(*paths, encoder=encoder, encoder_sha256=_sha(weight_file), device="cuda:0",
                                batch_size=32, num_workers=4, teacher_size=size)


@pytest.mark.parametrize(("flags", "error"), [
    ([], "--hub-dir is required for dinov2_vitb14"),
    (["--teacher", "tv_vit_b16", "--hub-dir", "hub"], "--hub-dir cannot be used with tv_vit_b16"),
])
def test_cli_checks_teacher_hub_dir_before_loading(flags, error, capsys):
    with pytest.raises(SystemExit) as exc:
        teacher_pipeline.main(["--manifest", "manifest", "--image-root", "images", "--weights", "weights",
                               "--out", "out", *flags])
    assert exc.value.code == 2
    assert error in capsys.readouterr().err


def test_module_cli_with_local_hub_weights_and_worker(case, tmp_path):
    path, image_root, out = case
    hub = tmp_path / "hub"
    hub.mkdir()
    (hub / "ravd_fixture_backbone.py").write_text(
        "from tests.ravd.test_teacher_pipeline import ProjectionEncoder\n\n"
        "def dinov2_vitb14(*, pretrained):\n"
        "    assert not pretrained\n"
        "    return ProjectionEncoder()\n", encoding="utf-8")
    (hub / "hubconf.py").write_text("from ravd_fixture_backbone import dinov2_vitb14\n", encoding="utf-8")
    weights_path = tmp_path / "weights.pt"
    encoder = ProjectionEncoder()
    encoder.projection.mul_(0.5)
    torch.save(encoder.state_dict(), weights_path)
    completed = subprocess.run(
        [sys.executable, "-m", "experiments.ravd.teacher_pipeline", "--manifest", str(path),
         "--image-root", str(image_root), "--out", str(out), "--hub-dir", str(hub),
         "--weights", str(weights_path), "--device", "cpu", "--batch-size", "3", "--num-workers", "1"],
        capture_output=True, text=True, timeout=90)
    assert completed.returncode == 0, completed.stderr
    assert completed.stdout.strip() == str(out / "teacher_report.json")
    reference_dir = tmp_path / "reference"
    reference = _run((path, image_root, reference_dir), encoder, encoder_sha256=_sha(weights_path), teacher_size=448)
    assert json.loads((out / "teacher_report.json").read_text()) == reference
    for name in sorted(_CACHES | _OUTPUTS):
        if name.endswith(".npz"):
            with ZipFile(out / name) as actual, ZipFile(reference_dir / name) as expected:
                assert set(actual.namelist()) == set(expected.namelist())
                for member in expected.namelist():
                    assert actual.read(member) == expected.read(member), (name, member)
        elif name in _CACHES:
            actual_meta = json.loads((out / name).read_text())["meta"]
            assert actual_meta == json.loads((reference_dir / name).read_text())["meta"]
