import hashlib
import json

import numpy as np
from PIL import Image
import pytest
from scipy.ndimage import gaussian_filter
from scipy.special import softmax
import torch

from experiments.ravd import pixel_precheck as p, teacher, views
from experiments.ravd.data.dataset import file_sha256


@pytest.mark.parametrize("width,height", [(8, 12), (7, 5), (6, 10), (2, 9), (9, 1), (1, 1)])
def test_strips_are_exact_source_pixel_set_differences(width, height):
    grid = views.grid_boxes(width, height)
    strips = p.exclusive_boxes(grid)

    def mask(box):
        x, y, right, bottom = box
        out = np.zeros((height, width), dtype=bool)
        out[y:bottom, x:right] = True
        return out

    for (j, k), (a, b) in zip(p.EDGES, strips):
        np.testing.assert_array_equal(mask(a), mask(grid[j]) & ~mask(grid[k]))
        np.testing.assert_array_equal(mask(b), mask(grid[k]) & ~mask(grid[j]))
    if width == 6:
        assert mask(strips[0, 0]).sum() != mask(strips[0, 1]).sum()


def test_derangement_is_per_image_fixed_orientation_preserving_and_has_no_fixed_edges():
    result = p.mismatch_indices("é")
    np.testing.assert_array_equal(p.mismatch_indices("é"), result)
    assert not np.array_equal(p.mismatch_indices("other"), result)
    assert not np.any(result == np.arange(12))
    for start in (0, 6):
        assert sorted(result[start:start + 6]) == list(range(start, start + 6))
        visited = {start}
        for _ in range(5):
            start = result[start]
            assert start not in visited
            visited.add(start)


def test_confuser_uses_separately_calibrated_probabilities_and_stable_ties():
    overview = np.array([[4.0], [-1.0]])
    labels = np.array([0, 2])
    w = np.zeros((5, 3, 1))
    b = np.array([[-1000., 4, 0]] * 2 + [[-1000., 0, 4]] * 3)
    tau = np.array([1., 1., 100., 100., 100.])
    confuser, prob = p.nominate(overview, labels, w, b, tau)
    assert b.mean(axis=0).argmax() == softmax(b, axis=1).mean(axis=0).argmax() == 2
    assert confuser.tolist() == [1, 1]
    np.testing.assert_allclose(prob[0], softmax(b / tau[:, None], axis=1), atol=1e-15)
    tie, _ = p.nominate(overview, labels, w, np.zeros_like(b), tau)
    np.testing.assert_array_equal(tie, [1, 0])


def test_area_normalized_response_and_zero_signs():
    margins = np.array([[10., 4, 1, 1, 0, 2, 0, 1, 2, 3]])
    masked = np.full((1, 2, 12, 2), 10.)
    masked[:, :, :2] = [9., 8.]
    valid = np.array([[True, True, True] + [False] * 9])
    raw = {"valid_edges": valid, "area_pixels": np.broadcast_to([10, 30], (1, 12, 2)),
           "oriented_sizes_wh": np.array([[10, 10]]), "formal_view_margins": margins,
           "mismatch_edge_indices": np.array([[2, 0, 1, 4, 5, 3, 7, 8, 9, 10, 11, 6]]),
           "masked_margins": masked}
    p.score_agreements(raw)
    np.testing.assert_allclose(raw["drop_per_area_fraction"][0, 0, 0], [10., 2. / .3])
    np.testing.assert_array_equal(raw["intervention_edge_signs"][0, 0, :3], [1., 1., 0.])
    np.testing.assert_array_equal(raw["matched_agreement"][0, 0, :3], [1., .5, .5])
    np.testing.assert_array_equal(raw["deranged_agreement"][0, 0, :3], [0., 1., .5])
    assert np.isnan(raw["matched_agreement"][..., 3:]).all()


def test_bootstrap_averages_within_image_and_resamples_shared_pairs():
    valid = np.array([[True] + [False] * 11, [True] * 12, [False] * 12])
    raw = {"image_ids": ["one", "twelve", "none"], "valid_edges": valid}
    a = np.where(valid[:, None, :], np.ones((3, 2, 12)), np.nan)
    a[1] = 0
    raw.update(matched_agreement=a, deranged_agreement=1. - a)
    result = p.summarize(raw, "cub")
    assert result["scored_images"] == 2 and result["valid_edges"] == 13
    assert result["excluded_edge_indices_by_image"]["none"] == list(range(12))
    assert result["fills"]["mean"] == result["fills"]["blur"]
    fill = result["fills"]["mean"]
    assert fill["matched"]["numerator"] == 1 and fill["matched"]["denominator"] == 13
    assert fill["matched"]["mean_image_agreement"] == .5 and fill["mean_image_paired_difference"] == 0
    assert fill["paired_difference_ci95"] == [-1., 1.] and result["cub_gate_passed"] is False
    raw.update(matched_agreement=np.where(valid[:, None, :], np.ones((3, 2, 12)), np.nan),
               deranged_agreement=np.where(valid[:, None, :], np.zeros((3, 2, 12)), np.nan))
    assert p.summarize(raw, "cub")["cub_gate_passed"] is True
    assert p.summarize(raw, "aircraft")["cub_gate_passed"] is None
    raw["matched_agreement"][:, 1] = raw["deranged_agreement"][:, 1]
    assert p.summarize(raw, "cub")["cub_gate_passed"] is False


def test_validation_only_selection_uses_salted_utf8_and_is_order_independent(monkeypatch):
    monkeypatch.setitem(p.SAMPLES, "aircraft", (2, 2))
    ids = ["é", "05", "789", "100", "雪", "17"]
    rows = [{"image_id": i, "label": k // 3, "split": "val"} for k, i in enumerate(ids)]
    manifest = {"scope": "development", "schema": "ravd_split_manifest_v1", "dataset": "aircraft",
                "test_sealed": True, "class_names": ["a", "b"], "records": [{"split": "train"}, *rows]}
    rank = lambda i: hashlib.sha256(b"20261204|" + i.encode("utf-8")).digest()
    expected = sorted(ids[:3], key=rank)[:2] + sorted(ids[3:], key=rank)[:2]
    for records in (manifest["records"], list(reversed(manifest["records"]))):
        val, selection = p.select_validation({**manifest, "records": records})
        assert [r["image_id"] for r in selection] == expected
        assert [val[r["val_index"]]["image_id"] for r in selection] == expected
    with pytest.raises(ValueError, match="sealed"):
        p.select_validation({**manifest, "records": [*manifest["records"], {"split": "test"}]})
    with pytest.raises(ValueError, match="insufficient"):
        p.select_validation({**manifest, "records": rows[:4]})


class ToyEncoder(torch.nn.Module):
    def __init__(self):
        super().__init__()
        self.batch_sizes = []

    def forward_features(self, x):
        assert x.dtype == torch.float32 and not self.training
        self.batch_sizes.append(len(x))
        cls = torch.cat((x.mean(dim=(2, 3)), x[:, :1, 2, 3]), dim=1)
        return {"x_norm_clstoken": cls}


@pytest.fixture
def fixture(tmp_path, monkeypatch):
    monkeypatch.setitem(p.SAMPLES, "cub", (2, 1))
    monkeypatch.setattr(p, "TEACHER_SIZE", 8)
    monkeypatch.setitem(teacher.TEACHERS, "dinov2_vitb14", teacher.TeacherSpec(8, True, None))
    root, directory = tmp_path / "images", tmp_path / "teacher"
    root.mkdir()
    directory.mkdir()
    rng = np.random.default_rng(123)
    encoder = ToyEncoder().eval()
    rows, features, sizes = [], [], []
    for i in range(4):
        path = root / f"{i}.png"
        exif = Image.Exif()
        exif[274] = 6
        Image.fromarray(rng.integers(0, 256, size=(9, 6, 3), dtype=np.uint8)).save(path, exif=exif)
        rows.append({"image_id": str(i), "path": path.name, "label": i // 2,
                     "file_sha256": file_sha256(path), "split": "val"})
        with views.load_oriented_rgb(path) as img:
            sizes.append(img.size)
            features.append(encoder.forward_features(views.teacher_views(img, 8))["x_norm_clstoken"].numpy())
    manifest = {"dataset": "cub", "schema": "ravd_split_manifest_v1", "scope": "development",
                "test_sealed": True, "records": [{"split": "train", "path": "absent"}, *rows],
                "class_names": ["a", "b"]}
    manifest_path, weights_path = tmp_path / "manifest.json", tmp_path / "weights"
    manifest_path.write_text(json.dumps(manifest))
    weights_path.write_bytes(b"toy encoder")
    encoder_sha = file_sha256(weights_path)
    metadata = {"dataset": "cub", "split": "val", "image_ids": [r["image_id"] for r in rows],
                "labels": [r["label"] for r in rows], "class_order_sha256": p._json_sha(["a", "b"]),
                "head_sha256": "none", "code_sha256": {}, "oriented_sizes": sizes,
                "view_boxes": [views.grid_boxes(*size) for size in sizes],
                "preprocessing_id": views.preprocessing_id(8), "encoder_sha256": encoder_sha,
                "split_manifest_sha256": file_sha256(manifest_path)}
    teacher.save_cache(directory / "val_views.npz", {"features": np.stack(features)}, metadata)
    w, b = rng.normal(size=(2, 4)), rng.normal(size=2)
    np.savez(directory / "formal_head.npz", W=w, b=b)
    np.savez(directory / "oof_heads.npz", W=rng.normal(size=(5, 2, 4)), b=rng.normal(size=(5, 2)),
             tau=np.array([.1, 1, 2, 3, 4]))
    report = {"C": 2, "D": 4, "split_manifest_sha256": file_sha256(manifest_path),
              "encoder_sha256": encoder_sha, "artifact_sha256": {f.name: file_sha256(f) for f in directory.iterdir()}}
    (directory / "teacher_report.json").write_text(json.dumps(report))
    selected_ids = {r["image_id"] for r in p.select_validation(manifest)[1]}
    for row in rows:
        if row["image_id"] not in selected_ids:
            (root / row["path"]).unlink()
    return manifest_path, root, directory, weights_path


def test_cpu_cli_reproduces_original_coordinate_interventions_and_publishes_raw(fixture, tmp_path, monkeypatch):
    manifest, image_root, teacher_dir, weights = fixture
    encoder = ToyEncoder().eval()
    monkeypatch.setattr(teacher, "load_dinov2_vitb14", lambda hub, path: encoder)
    out = tmp_path / "result"
    p.main(["--manifest", str(manifest), "--image-root", str(image_root), "--teacher-dir", str(teacher_dir),
            "--hub-dir", str(tmp_path), "--weights", str(weights), "--out", str(out),
            "--device", "cpu", "--batch-size", "7", "--num-workers", "2"])
    summary = json.loads((out / "summary.json").read_bytes())
    selection = json.loads((out / "selection.json").read_bytes())
    assert summary["raw_sha256"] == file_sha256(out / "raw.npz")
    assert summary["selection_sha256"] == file_sha256(out / "selection.json")
    assert summary["valid_edges"] == 24 and summary["execution"]["masked_overviews"] == 96
    assert sum(encoder.batch_sizes) == 96 and max(encoder.batch_sizes) == 7
    with np.load(out / "raw.npz", allow_pickle=False) as raw, np.load(teacher_dir / "formal_head.npz") as head:
        assert raw["image_ids"].tolist() == [r["image_id"] for r in selection["rows"]]
        np.testing.assert_array_equal(raw["oriented_sizes_wh"], [[9, 6], [9, 6]])
        assert raw["fold_overview_probabilities"].shape == (2, 5, 2)
        for i, row in enumerate(selection["rows"]):
            with views.load_oriented_rgb(image_root / row["path"]) as image:
                pixels = views.to_float_tensor(image)
            mean = pixels.mean((1, 2), keepdim=True)
            blur = gaussian_filter(pixels.numpy(), (0, .30, .30), mode="reflect", truncate=4)
            for fill, replacement in enumerate((mean.expand_as(pixels).numpy(), blur)):
                for edge, sides in enumerate(raw["strip_boxes_xyxy"][i]):
                    for side, (x, y, right, bottom) in enumerate(sides):
                        altered = pixels.clone()
                        altered[:, y:bottom, x:right] = torch.tensor(replacement[:, y:bottom, x:right])
                        tensor = views.direct_view(altered, (0, 0, 9, 6), 8)
                        cls = encoder.forward_features(views.normalize(tensor)[None])["x_norm_clstoken"].numpy()
                        logits = teacher.head_logits(cls, head["W"], head["b"])[0]
                        expected = logits[row["label"]] - logits[raw["confusers"][i]]
                        assert raw["masked_margins"][i, fill, edge, side] == pytest.approx(expected, abs=1e-6)
        assert p.summarize(raw, "cub")["fills"] == summary["fills"]


def test_changed_artifact_hash_or_image_is_rejected(fixture):
    manifest, root, directory, weights = fixture
    with pytest.raises(ValueError, match="encoder SHA256"):
        p.load_inputs(manifest, directory, "wrong")
    inputs = p.load_inputs(manifest, directory, file_sha256(weights))
    (root / inputs.rows[0]["path"]).write_bytes(b"wrong image")
    with pytest.raises(ValueError, match="image path or SHA256"):
        next(p._prepared_images(inputs, root, 0))
    with (directory / "oof_heads.npz").open("ab") as stream:
        stream.write(b"changed")
    with pytest.raises(ValueError, match="oof_heads.npz: SHA256"):
        p.load_inputs(manifest, directory, file_sha256(weights))
