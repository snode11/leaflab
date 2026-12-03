from __future__ import annotations

import json
import subprocess
import sys

import numpy as np
from PIL import Image, JpegImagePlugin, PngImagePlugin
import pytest

from experiments.ravd import part_diagnostics as parts, views


@pytest.fixture
def cub(tmp_path):
    root = tmp_path / "CUB_200_2011"
    (root / "parts").mkdir(parents=True)
    ids = [31, 7, 50, 11, 22]
    labels = [0, 1, 0, 1, 0]
    records, paths, bboxes, locations = [], [], [], []
    bird_boxes = [(0, 0, 2, 2), (4, 4, 4, 4), (0, 0, 6, 6), (0, 0, 8, 8)]
    points = [{1: (1, 1), 2: (1, 1)}, {1: (2, 2)}, {3: (7, 7)}, {4: (7, 7)}]
    for i, image_id in enumerate(ids):
        relative = f"group {i}/bird.png"
        path = root / "images" / relative
        path.parent.mkdir(parents=True)
        options = {}
        if i in (2, 4):
            exif = Image.Exif()
            exif[274] = 6 if i == 4 else 1
            options["exif"] = exif
        Image.new("RGB", (8, 8)).save(path, **options)
        paths.append(f"{image_id} {relative}")
        records.append({"image_id": str(image_id), "split": "train", "label": labels[i], "fold": i,
                        "path": f"CUB_200_2011/images/{relative}"})
        if i < len(bird_boxes):
            bboxes.append(f"{image_id} " + " ".join(map(str, bird_boxes[i])))
            for p in range(1, 16):
                x, y = points[i].get(p, (1, 1))
                locations.append(f"{image_id} {p} {x} {y} {int(p in points[i])}")
    records.insert(1, {"image_id": "99", "split": "val", "label": 1, "fold": None,
                       "path": "CUB_200_2011/images/unopened.png"})
    (root / "images.txt").write_text("\n".join(reversed(paths)))
    (root / "bounding_boxes.txt").write_text("\n".join(reversed(bboxes)))
    (root / "parts/parts.txt").write_text("\n".join(f"{p} part {p}" for p in range(15, 0, -1)))
    (root / "parts/part_locs.txt").write_text("\n".join(reversed(locations)))
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps({"schema": "ravd_split_manifest_v1", "dataset": "cub",
                                    "class_names": ["a", "b"], "records": records}))

    # The last image contributes only to the all-training cutoff.
    scores = np.array([
        [.75, .125, .125, .125, .125, .375, .375, .375, .375],
        [.25, .25, .75, .25, .25, .5, .75, .5, .5],
        [.5] * 9, [.5] * 8 + [.875], [.9375] * 9,
    ])
    tau = np.array([.5, 1., 2., 4., 1.5])
    folds = np.arange(5, dtype=np.int64)
    logits = np.zeros((5, 10, 2))
    logits[folds, 1:, labels] = tau[:, None] * np.log(scores / (1 - scores))
    logits[folds, 0, labels] = -20.
    directory = tmp_path / "teacher"
    directory.mkdir()
    np.savez(directory / "oof_heads.npz", tau=tau,
             **{f"train_indices_{i}": np.flatnonzero(folds != i) for i in folds})
    np.savez(directory / "oof_view_logits.npz", image_ids=np.array(ids, dtype=str),
             logits=logits, folds=folds, tau_per_image=tau[folds])
    np.savez(directory / "formal_view_logits.npz", image_ids=np.array(ids, dtype=str), logits=-logits)
    return directory, manifest, root


def test_crop_geometry_uses_float_areas_half_open_points_and_visibility():
    boxes = np.array([views.grid_boxes(8, 8)[1:]])
    locations = np.zeros((1, 15, 3))
    locations[0, :5] = [(4, 2, 1), (2, 4, 1), (0, 0, 1), (2, 2, 0), (8, 8, 1)]
    coverage, fraction, present = parts.crop_geometry(boxes, np.array([[1.5, .5, 2, 4]]), locations)
    np.testing.assert_array_equal(coverage[0, :3], [7 / 16, 5.25 / 16, 0])
    np.testing.assert_array_equal(fraction[0, :3], [7 / 8, 5.25 / 8, 0])
    assert np.flatnonzero(present[0, :, 0]).tolist() == [1, 2, 4, 5]
    assert np.flatnonzero(present[0, :, 1]).tolist() == [3, 4, 6, 7]
    assert np.flatnonzero(present[0, :, 2]).tolist() == [0]
    assert not present[0, :, 3:].any()


def test_cli_training_cutoff_and_hand_calculated_summaries(cub, tmp_path):
    directory, manifest, root = cub
    out = tmp_path / "reports" / "parts.json"
    subprocess.run([sys.executable, "-m", "experiments.ravd.part_diagnostics", "--teacher-dir", directory,
                    "--manifest", manifest, "--cub-root", root.parent, "--out", out], check=True)
    raw = out.read_text(encoding="utf-8")
    report = json.loads(raw)
    assert raw == json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    assert "sha256" not in raw.lower()
    assert report["low_score_threshold"] == pytest.approx(.375, abs=1e-15)
    assert report["counts"] == {
        "training_images": 5, "training_crops": 45, "analyzed_images": 4, "analyzed_crops": 36,
        "excluded_images": 1, "excluded_orientation": 1,
        "groups": {"background": 10, "part": 7, "box_no_part": 19},
    }
    for section, expected, total in [("all", [10, 7, 19], 36), ("low_score", [4, 4, 0], 8)]:
        result = report["composition"][section]
        assert result["n_crops"] == total
        assert result["groups"] == {name: {"count": n, "proportion": n / total}
                                    for name, n in zip(("background", "part", "box_no_part"), expected)}

    # Average ranks of tied crops give these correlations in the eligible images.
    for key, correlations in [("box_coverage", [.6, 7.5 / np.sqrt(49.5 * 52.5)]),
                              ("n_parts", [.6, -45 / np.sqrt(45 * 52.5), 1.])]:
        summary = report["within_image_spearman"][key]
        assert summary["n_images"] == len(correlations)
        assert summary["mean"] == pytest.approx(np.mean(correlations), abs=1e-15)
        assert summary["median"] == pytest.approx(np.median(correlations), abs=1e-15)
        assert summary["fraction_positive"] == np.mean(np.array(correlations) > 0)
        for level in ("0.05", "0.25", "0.75", "0.95"):
            assert summary["quantiles"][level] == pytest.approx(np.quantile(correlations, float(level)),
                                                                abs=1e-15)

    # The two image differences are +1/2 and -1/2, despite different group sizes.
    matched = report["matched_images"]
    assert matched["n_images"] == 2 and matched["fraction_positive"] == .5
    assert matched["mean"] == pytest.approx(0, abs=1e-15)
    assert matched["median"] == pytest.approx(0, abs=1e-15)
    assert matched["quantiles"] == pytest.approx({"0.05": -.45, "0.25": -.25, "0.75": .25, "0.95": .45})
    assert matched["bootstrap_ci95"] == pytest.approx([-.5, .5], abs=1e-15)
    assert (matched["n_boot"], matched["rng_seed"]) == (10000, 20261210)
    assert list(report["per_part"]) == [f"part {p}" for p in range(1, 16)]
    assert report["per_part"]["part 1"] == pytest.approx({
        "part_id": 1, "n_crops": 5, "n_images": 2, "mean_r": 1.75 / 5, "n_matched_images": 2,
        "mean_with_minus_without": (.5 + (.25 - .6)) / 2,
    })
    assert report["per_part"]["part 2"]["mean_with_minus_without"] == pytest.approx(.5)
    assert report["per_part"]["part 15"] == {"part_id": 15, "n_crops": 0, "n_images": 0, "mean_r": None,
                                             "n_matched_images": 0, "mean_with_minus_without": None}
    assert report["low_score_by_part"] == {f"part {p}": .5 if p == 1 else 0. for p in range(1, 16)}


def test_strict_coverage_empty_low_set_and_unmatched_part():
    boxes = np.array([views.grid_boxes(20, 16)[1:]])
    parts_xy = np.zeros((1, 15, 3))
    coverage, _, visible = parts.crop_geometry(boxes, np.array([[0., 0., 2., 2.]]), parts_xy)
    assert coverage[0, 0] == .05
    r = np.full((1, 9), .5)
    names = [str(i) for i in range(1, 16)]
    result = parts._analyze(r, coverage, visible, names, .5)
    assert result["composition"]["all"]["groups"]["box_no_part"]["count"] == 1
    assert result["composition"]["all"]["groups"]["background"]["count"] == 8
    assert result["composition"]["low_score"]["n_crops"] == 0
    assert result["composition"]["low_score"]["groups"]["background"]["proportion"] is None
    assert all(p is None for p in result["low_score_by_part"].values())
    assert result["matched_images"]["bootstrap_ci95"] is None
    visible[:, :, 0] = True
    result = parts._analyze(r, coverage, visible, names, .6)
    assert result["per_part"]["1"] == {"part_id": 1, "n_images": 1, "n_crops": 9, "mean_r": .5,
                                      "n_matched_images": 0, "mean_with_minus_without": None}


def test_identical_scores_in_unequal_groups_have_exactly_zero_difference():
    scores = np.full((2, 9), .1)
    scores[1, -1] = .01
    present = np.tile(np.arange(9) < 3, (2, 1))
    absent = ~present
    absent[1, -1] = False
    differences = parts._image_differences(scores, present, absent)
    np.testing.assert_array_equal(differences, [0, 0])
    assert parts._summary(differences)["fraction_positive"] == 0


@pytest.mark.parametrize("problem", ["absent", "wrong_id", "ambiguous"])
def test_manifest_id_and_full_path_must_agree(cub, problem):
    directory, manifest, root = cub
    path = root / "images.txt"
    lines = path.read_text().splitlines()
    if problem == "absent":
        lines.remove("31 group 0/bird.png")
    elif problem == "wrong_id":
        lines[lines.index("31 group 0/bird.png")] = "131 group 0/bird.png"
    else:
        lines.append("131 group 0/bird.png")
    path.write_text("\n".join(lines))
    with pytest.raises(ValueError, match="CUB ID mismatch"):
        parts.part_diagnostics(directory, manifest, root)


@pytest.mark.parametrize("problem", ["missing", "repeated"])
def test_missing_or_duplicate_landmark_is_an_error(cub, problem):
    directory, manifest, root = cub
    path = root / "parts/part_locs.txt"
    lines = path.read_text().splitlines()
    if problem == "missing":
        lines.remove("31 1 1 1 1")
    else:
        lines.append("31 1 1 1 1")
    path.write_text("\n".join(lines))
    with pytest.raises(ValueError, match="part_locs.txt"):
        parts.part_diagnostics(directory, manifest, root)


def test_headers_do_not_decode_pixels(tmp_path, monkeypatch):
    image = Image.new("RGB", (12, 8))
    plain = tmp_path / "plain.png"
    rotated = tmp_path / "rotated.jpg"
    trailing = tmp_path / "trailing.png"
    image.save(plain)
    exif = Image.Exif()
    exif[274] = 6
    image.save(rotated, exif=exif)
    image.save(trailing, exif=exif)
    raw = trailing.read_bytes()
    start = raw.index(b"eXIf") - 4
    stop = start + 12 + int.from_bytes(raw[start:start + 4], "big")
    trailing.write_bytes(raw[:start] + raw[stop:-12] + raw[start:stop] + raw[-12:])

    def reject_pixel_load(*args, **kwargs):
        pytest.fail("reading the image header decoded pixels")

    monkeypatch.setattr(PngImagePlugin.PngImageFile, "load", reject_pixel_load)
    monkeypatch.setattr(JpegImagePlugin.JpegImageFile, "load", reject_pixel_load)
    assert parts._image_header(plain) == ((12, 8), 1)
    assert parts._image_header(rotated) == ((12, 8), 6)
    assert parts._image_header(trailing) == ((12, 8), 6)


def test_all_orientations_excluded_retains_training_cutoff(cub):
    directory, manifest, root = cub
    exif = Image.Exif()
    exif[274] = 8
    for path in (root / "images").glob("*/*.png"):
        Image.new("RGB", (8, 8)).save(path, exif=exif)
    report = parts.part_diagnostics(directory, manifest, root)
    assert report["counts"]["excluded_orientation"] == 5
    assert report["counts"]["analyzed_crops"] == 0
    assert report["low_score_threshold"] == pytest.approx(.375, abs=1e-15)
    assert report["within_image_spearman"]["n_parts"]["mean"] is None
    assert report["matched_images"]["n_images"] == 0
    assert report["matched_images"]["bootstrap_ci95"] is None
