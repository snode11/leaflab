from collections import Counter
import hashlib
import json
from pathlib import Path
import platform
import random
import shutil
import subprocess
import sys

import numpy as np
import PIL
from PIL import Image
import pytest
from scipy.io import savemat

from experiments.ravd.data import splits


SPLITS = ("train", "val", "test")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def rank(dataset, image_id):
    return sha(f"ravd-split-v1:{dataset}:{image_id}".encode())


def json_bytes(manifest):
    return json.dumps(manifest, sort_keys=True, ensure_ascii=False, indent=1).encode("utf-8")


def write_lines(path, lines):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(f"{line}\n" for line in lines), encoding="utf-8")


def pattern_code(image_id):
    return int(sha(f"image pattern {image_id}".encode())[:16], 16)


def pattern(code):
    """Draw a 9-by-8 grayscale image with a specified sign for each horizontal step."""
    bits = np.unpackbits(np.frombuffer(code.to_bytes(8, "big"), dtype=np.uint8)).reshape(8, 8)
    steps = np.where(bits, -12, 12)
    levels = np.column_stack((np.zeros(8, dtype=int), np.cumsum(steps, axis=1)))
    return Image.fromarray((128 + levels).astype(np.uint8))


def save_pattern(root, record, *, code=None, quality=100):
    path = root / record["path"]
    path.parent.mkdir(parents=True, exist_ok=True)
    code = pattern_code(record["image_id"]) if code is None else code
    pattern(code).save(path, quality=quality)


def make_cub(root, train_sizes=(10, 10, 10, 10), test_per_class=2, *, images=True):
    base = root / "CUB_200_2011"
    names = [f"{label + 1:03d}.Bird {label + 1}" for label in range(len(train_sizes))]
    truth = {}
    paths, labels, flags = [], [], []
    for label, train_size in enumerate(train_sizes):
        for j in range(train_size + test_per_class):
            image_id = str(len(truth) + 1)
            path = f"{names[label]}/bird_{image_id}.jpg"
            split = "train" if j < train_size else "test"
            truth[image_id] = {
                "image_id": image_id, "label": label, "official_split": split,
                "path": f"CUB_200_2011/images/{path}",
            }
            paths.append(f"{image_id} {path}")
            labels.append(f"{image_id} {label + 1}")
            flags.append(f"{image_id} {int(split == 'train')}")
            if images:
                save_pattern(root, truth[image_id])
    write_lines(base / "images.txt", reversed(paths))
    write_lines(base / "image_class_labels.txt", labels[1::2] + labels[::2])
    write_lines(base / "train_test_split.txt", flags)
    write_lines(base / "classes.txt", reversed([f"{i} {name}" for i, name in enumerate(names, 1)]))
    return truth, names


def cub_counts(train_sizes, test_per_class, quota):
    n = len(train_sizes)
    return {
        "num_classes": n, "official_train": sum(train_sizes), "official_test": n * test_per_class,
        "train": sum(train_sizes) - n * quota, "val": n * quota, "test": n * test_per_class,
        "val_per_class": quota,
    }


def make_aircraft(root, names, partitions, *, images=True):
    base = root / "fgvc-aircraft-2013b" / "data"
    write_lines(base / "variants.txt", names)
    truth = {}
    for split in SPLITS:
        lines = []
        for image_id, label in partitions[split]:
            lines.append(f"{image_id} {names[label]}")
            truth[image_id] = {
                "image_id": image_id, "path": f"fgvc-aircraft-2013b/data/images/{image_id}.jpg",
                "label": label, "official_split": split,
            }
            if images:
                save_pattern(root, truth[image_id])
        write_lines(base / f"images_variant_{split}.txt", lines)
    return truth


def make_flowers(root, labels, partitions, *, images=True):
    savemat(root / "imagelabels.mat", {"labels": np.array(labels, dtype="uint8")[None, :]})
    fields = {"train": "trnid", "val": "valid", "test": "tstid"}
    savemat(root / "setid.mat", {
        fields[s]: np.array(partitions[s], dtype="uint16").reshape(-1, 1) for s in SPLITS
    })
    truth = {}
    for split, numbers in partitions.items():
        for number in numbers:
            image_id = f"image_{number:05d}"
            truth[image_id] = {
                "image_id": image_id, "path": f"jpg/{image_id}.jpg",
                "label": labels[number - 1] - 1, "official_split": split,
            }
            if images:
                save_pattern(root, truth[image_id])
    return truth


def by_id(records):
    result = {record["image_id"]: record for record in records}
    assert len(result) == len(records)
    return result


def check_manifest(manifest, truth, root, metadata):
    rows = manifest["records"]
    ids = by_id(rows)
    assert manifest["schema"] == "ravd_split_manifest_v1"
    assert manifest["SALT"] == "ravd-split-v1"
    assert ids.keys() == truth.keys()
    assert rows == sorted(rows, key=lambda r: (r["split"], r["label"], r["image_id"]))
    assert manifest["source_files"] == {p: sha((root / p).read_bytes()) for p in metadata}
    assert manifest["environment"] == {
        "python": platform.python_version(), "Pillow": PIL.__version__, "numpy": np.__version__,
        "splits_py_sha256": sha(Path(splits.__file__).read_bytes()),
    }
    assert manifest["duplicates"]["checked"] is True
    k = manifest["k"]
    histogram = Counter()
    class_counts = {s: [0] * len(manifest["class_names"]) for s in SPLITS}
    for image_id, original in truth.items():
        row = ids[image_id]
        assert row.keys() == {"image_id", "path", "label", "split", "fold", "dup_group", "file_sha256"}
        assert (row["path"], row["label"]) == (original["path"], original["label"])
        assert row["file_sha256"] == sha((root / original["path"]).read_bytes())
        if manifest["dataset"] != "cub" or original["official_split"] == "test":
            assert row["split"] == original["official_split"]
        class_counts[row["split"]][row["label"]] += 1
        if row["split"] == "train":
            assert 0 <= row["fold"] < k
            histogram[row["fold"]] += 1
        else:
            assert row["fold"] is None
    assert manifest["per_class_counts"] == class_counts
    assert manifest["counts"] == {s: sum(class_counts[s]) for s in SPLITS}
    assert manifest["fold_counts"] == [histogram[f] for f in range(k)]


def test_cub_parser_hash_order_and_reproducible_manifest(tmp_path):
    truth, names = make_cub(tmp_path)
    records, class_names = splits.parse_cub(tmp_path)
    assert class_names == names
    assert by_id(records) == truth
    expected = cub_counts([10] * 4, 2, 2)
    options = {"per_class": 2, "expected": expected}
    manifest = splits.build_manifest("cub", tmp_path, **options)
    assert json_bytes(splits.build_manifest("cub", tmp_path, **options)) == json_bytes(manifest)
    metadata = [f"CUB_200_2011/{f}.txt" for f in (
        "images", "image_class_labels", "train_test_split", "classes",
    )]
    check_manifest(manifest, truth, tmp_path, metadata)
    assert manifest["class_names"] == names
    assert (manifest["k"], manifest["per_class"], manifest["near_threshold"]) == (5, 2, 4)
    assert manifest["counts"] == {"train": 32, "val": 8, "test": 8}
    assert manifest["per_class_counts"] == {"train": [8] * 4, "val": [2] * 4, "test": [2] * 4}
    assert manifest["fold_counts"] == [7, 7, 6, 6, 6]
    partitions = {s: {r["image_id"] for r in manifest["records"] if r["split"] == s} for s in SPLITS}
    assert partitions["train"].isdisjoint(partitions["val"] | partitions["test"])
    assert partitions["val"].isdisjoint(partitions["test"])
    assert set.union(*partitions.values()) == set(truth)
    assert all(r["dup_group"] is None for r in manifest["records"])
    rows = by_id(manifest["records"])
    ordered_train = []
    for label in range(4):
        pool = {i for i, r in truth.items() if r["official_split"] == "train" and r["label"] == label}
        order = sorted(pool, key=lambda i: rank("cub", i))
        assert pool & partitions["val"] == set(order[:2])
        ordered_train.extend(order[2:])
        units = Counter(rows[i]["fold"] for i in order[2:])
        assert max(units[f] for f in range(5)) - min(units[f] for f in range(5)) <= 1
    assert [rows[i]["fold"] for i in ordered_train] == [i % 5 for i in range(32)]

    images_file = tmp_path / metadata[0]
    lines = images_file.read_text(encoding="utf-8").splitlines()
    random.Random(14).shuffle(lines)
    write_lines(images_file, lines)
    shuffled, _ = splits.parse_cub(tmp_path)
    assert records != shuffled and by_id(shuffled) == truth
    rebuilt = splits.build_manifest("cub", tmp_path, **options)
    assert rebuilt["source_files"] == {**manifest["source_files"], metadata[0]: sha(images_file.read_bytes())}
    assert rebuilt["source_files"] != manifest["source_files"]
    assert json_bytes({**rebuilt, "source_files": manifest["source_files"]}) == json_bytes(manifest)


def test_aircraft_parser_and_official_splits(tmp_path):
    names = ["Zulu Model II", "ATR 72-500", "Aéro Prototype 1"]
    partitions = {
        "train": [("0017", 2), ("0003", 0), ("0001", 1)],
        "val": [("0005", 1), ("0002", 0)], "test": [("0010", 2)],
    }
    truth = make_aircraft(tmp_path, names, partitions)
    records, class_names = splits.parse_aircraft(tmp_path)
    assert by_id(records) == truth
    assert class_names == names
    manifest = splits.build_manifest("aircraft", tmp_path, expected={
        "num_classes": 3, "train": 3, "val": 2, "test": 1,
    })
    assert manifest["class_names"] == names
    metadata = ["fgvc-aircraft-2013b/data/" + f for f in (
        "variants.txt", "images_variant_train.txt", "images_variant_val.txt", "images_variant_test.txt",
    )]
    check_manifest(manifest, truth, tmp_path, metadata)
    rows = by_id(manifest["records"])
    assert [rows[i]["fold"] for i in ("0003", "0001", "0017")] == [0, 1, 2]


def test_flowers_parser_and_official_splits(tmp_path):
    truth = make_flowers(tmp_path, [102, 1, 54, 2, 102, 1],
                         {"train": [6, 1, 4], "val": [3], "test": [2, 5]})
    records, class_names = splits.parse_flowers(tmp_path)
    assert by_id(records) == truth
    assert class_names == [f"class_{i:03d}" for i in range(1, 103)]
    manifest = splits.build_manifest("flowers", tmp_path, expected={
        "num_classes": 102, "train": 3, "val": 1, "test": 2,
    })
    assert manifest["class_names"] == class_names
    check_manifest(manifest, truth, tmp_path, ["imagelabels.mat", "setid.mat"])
    rows = by_id(manifest["records"])
    assert [rows[i]["fold"] for i in ("image_00006", "image_00004", "image_00001")] == [0, 1, 2]


def test_cub_duplicate_units_in_validation_and_training(tmp_path, monkeypatch):
    truth, _ = make_cub(tmp_path, (8, 8), 1)
    ordered = [sorted((i for i, r in truth.items() if r["label"] == label and r["official_split"] == "train"),
                      key=lambda i: rank("cub", i)) for label in range(2)]
    val_pair = [ordered[0][0], ordered[0][-1]]
    train_triple = ordered[1][2:5]

    def copy_image(source, dest):
        shutil.copyfile(tmp_path / truth[source]["path"], tmp_path / truth[dest]["path"])

    copy_image(*val_pair)
    copy_image(train_triple[0], train_triple[1])
    save_pattern(tmp_path, truth[train_triple[2]], code=pattern_code(train_triple[0]), quality=95)
    held_out = next(i for i, r in truth.items() if r["official_split"] == "test" and r["label"] == 0)
    copy_image(val_pair[0], held_out)
    options = {"per_class": 2, "expected": cub_counts((8, 8), 1, 2)}
    manifest = splits.build_manifest("cub", tmp_path, **options)
    rows = by_id(manifest["records"])
    assert manifest["per_class_counts"]["val"] == [2, 2]
    assert {rows[i]["split"] for i in val_pair} == {"val"}
    assert {rows[i]["dup_group"] for i in val_pair} == {min(val_pair)}
    assert all(rows[i]["fold"] is None for i in val_pair)
    assert {rows[i]["split"] for i in train_triple} == {"train"}
    assert {rows[i]["dup_group"] for i in train_triple} == {min(train_triple)}
    assert len({rows[i]["fold"] for i in train_triple}) == 1
    assert rows[train_triple[0]]["file_sha256"] == rows[train_triple[1]]["file_sha256"]
    assert rows[train_triple[0]]["file_sha256"] != rows[train_triple[2]]["file_sha256"]
    assert rows[ordered[1][-1]]["dup_group"] is None
    assert rows[held_out]["split"] == "test" and rows[held_out]["fold"] is None
    report = manifest["duplicates"]
    assert report["train_groups"] == [{
        "dup_group": min(train_triple), "image_ids": sorted(train_triple), "fold": rows[train_triple[0]]["fold"],
        "stratification_label": 1,
    }]
    assert {tuple(p["image_ids"]) for p in report["cross_split_pairs"]} == {
        tuple(sorted([member, held_out])) for member in val_pair
    }
    for pair in report["cross_split_pairs"]:
        assert pair["official_splits"] == [truth[i]["official_split"] for i in pair["image_ids"]]
        assert (pair["kind"], pair["hamming_distance"]) == ("exact", 0)
    assert report["mixed_label_groups"] == []

    parse = splits._cub_records

    def shuffled_records(files):
        records, names = parse(files)
        shuffled = random.Random(71).sample(records, len(records))
        assert records != shuffled
        return shuffled, names

    monkeypatch.setattr(splits, "_cub_records", shuffled_records)
    assert json_bytes(splits.build_manifest("cub", tmp_path, **options)) == json_bytes(manifest)


def test_cub_exact_quota_can_require_skipping_an_earlier_group(tmp_path):
    truth, _ = make_cub(tmp_path, (7,), 1)
    order = sorted((i for i in truth if truth[i]["official_split"] == "train"), key=lambda i: rank("cub", i))
    for unit in (order[:3], order[3:5], order[5:]):
        for member in unit[1:]:
            shutil.copyfile(tmp_path / truth[unit[0]]["path"], tmp_path / truth[member]["path"])
    manifest = splits.build_manifest("cub", tmp_path, per_class=4, expected=cub_counts((7,), 1, 4))
    assert {r["image_id"] for r in manifest["records"] if r["split"] == "val"} == set(order[3:])


def test_cub_infeasible_quota_identifies_the_class(tmp_path):
    truth, names = make_cub(tmp_path, (3, 4), 1)
    ids = [i for i, r in truth.items() if r["label"] == 1 and r["official_split"] == "train"]
    for member in ids[1:]:
        shutil.copyfile(tmp_path / truth[ids[0]]["path"], tmp_path / truth[member]["path"])
    with pytest.raises(ValueError) as failure:
        splits.build_manifest("cub", tmp_path, per_class=1, expected=cub_counts((3, 4), 1, 1))
    assert "exactly 1" in str(failure.value)
    assert f"1 ({names[1]})" in str(failure.value)


def test_cub_uses_actual_label_counts_for_a_mixed_validation_group(tmp_path):
    truth, _ = make_cub(tmp_path, (3, 1), 1)
    member = next(i for i, r in truth.items() if r["label"] == 1 and r["official_split"] == "train")
    candidates = [i for i, r in truth.items() if r["label"] == 0 and r["official_split"] == "train"]
    partner = max(candidates, key=lambda i: rank("cub", i))
    shutil.copyfile(tmp_path / truth[partner]["path"], tmp_path / truth[member]["path"])
    manifest = splits.build_manifest("cub", tmp_path, per_class=1, expected=cub_counts((3, 1), 1, 1))
    assert manifest["per_class_counts"]["val"] == [1, 1]
    assert {r["image_id"] for r in manifest["records"] if r["split"] == "val"} == {member, partner}
    assert manifest["duplicates"]["mixed_label_groups"] == [{
        "image_ids": sorted([member, partner]), "labels": [0, 1],
    }]


def test_cub_rejects_jointly_infeasible_mixed_quotas(tmp_path):
    truth, names = make_cub(tmp_path, (2, 2, 2), 1)
    ids = [[i for i, r in truth.items() if r["label"] == label and r["official_split"] == "train"]
           for label in range(3)]
    # Each label occurs in two different pairs. No union of pairs contains three images.
    for label in range(3):
        a, b = ids[label][0], ids[(label + 1) % 3][1]
        shutil.copyfile(tmp_path / truth[a]["path"], tmp_path / truth[b]["path"])
    with pytest.raises(ValueError) as failure:
        splits.build_manifest("cub", tmp_path, per_class=1, expected=cub_counts((2, 2, 2), 1, 1))
    for label, name in enumerate(names):
        assert f"{label} ({name})" in str(failure.value)


@pytest.mark.parametrize("k", [3, 5])
def test_transitive_mixed_training_group_and_balanced_fold_units(tmp_path, k):
    names = ["Model Z", "Model A", "Model Q"]
    train = [(f"{label}{j:02d}", 2 - label if j == 0 else label)
             for label in range(3) for j in range(7)]
    triple = ["000", "100", "200"]
    partitions = {"train": train, "val": [("v", 0)], "test": [("t", 2)]}
    truth = make_aircraft(tmp_path, names, partitions)
    code = pattern_code(triple[0])
    for image_id, diff in zip(triple, (0, 0xF, 0xFF)):
        save_pattern(tmp_path, truth[image_id], code=code ^ diff)
    manifest = splits.build_manifest("aircraft", tmp_path, k=k, expected={
        "num_classes": 3, "train": 21, "val": 1, "test": 1,
    })
    rows = by_id(manifest["records"])
    units = [triple] + [[i] for i, _ in train if i not in triple]
    units.sort(key=lambda u: (min(truth[i]["label"] for i in u), min(rank("aircraft", i) for i in u)))
    per_label = [Counter() for _ in names]
    global_units = Counter()
    for n, unit in enumerate(units):
        assert {rows[i]["fold"] for i in unit} == {n % k}
        per_label[min(truth[i]["label"] for i in unit)][n % k] += 1
        global_units[n % k] += 1
    for histogram in [*per_label, global_units]:
        assert max(histogram[f] for f in range(k)) - min(histogram[f] for f in range(k)) <= 1
    assert manifest["fold_counts"] == [sum(r["fold"] == f for r in rows.values()) for f in range(k)]
    assert rows["t"]["fold"] is None and rows["v"]["fold"] is None
    assert {rows[i]["dup_group"] for i in triple} == {min(triple)}
    assert manifest["duplicates"]["train_groups"] == [{
        "dup_group": min(triple), "image_ids": triple, "fold": rows[triple[0]]["fold"],
        "stratification_label": 0,
    }]
    assert manifest["duplicates"]["mixed_label_groups"] == [{"image_ids": triple, "labels": [0, 1, 2]}]


def test_cross_split_edges_are_report_only_and_threshold_is_inclusive(tmp_path, monkeypatch):
    partitions = {"train": [("a", 0), ("c", 0)], "val": [("v", 1)], "test": [("b", 1), ("x", 0)]}
    truth = make_aircraft(tmp_path, ["Z", "A"], partitions)
    code = pattern_code("a")
    save_pattern(tmp_path, truth["b"], code=code ^ 0xF)
    save_pattern(tmp_path, truth["c"], code=code ^ 0xFF)
    shutil.copyfile(tmp_path / truth["a"]["path"], tmp_path / truth["x"]["path"])
    monkeypatch.setattr(splits, "_BLOCK_ROWS", 2)
    expected = {"num_classes": 2, "train": 2, "val": 1, "test": 2}
    manifest = splits.build_manifest("aircraft", tmp_path, expected=expected)
    rows = by_id(manifest["records"])
    assert [(rows[i]["split"], rows[i]["fold"]) for i in ("b", "v", "x")] == [
        ("test", None), ("val", None), ("test", None),
    ]
    assert rows["a"]["split"] == rows["c"]["split"] == "train"
    assert {rows["a"]["fold"], rows["c"]["fold"]} == {0, 1}
    assert rows["a"]["dup_group"] is None and rows["c"]["dup_group"] is None
    assert manifest["duplicates"]["train_groups"] == []
    pairs = manifest["duplicates"]["cross_split_pairs"]
    assert [(p["image_ids"], p["kind"], p["hamming_distance"]) for p in pairs] == [
        (["a", "b"], "near", 4), (["a", "x"], "exact", 0), (["b", "c"], "near", 4),
    ]
    assert [p["official_splits"] for p in pairs] == [["train", "test"], ["train", "test"], ["test", "train"]]
    assert manifest["duplicates"]["mixed_label_groups"] == [{"image_ids": ["a", "b", "c", "x"], "labels": [0, 1]}]
    strict = splits.build_manifest("aircraft", tmp_path, near_threshold=3, expected=expected)
    assert strict["near_threshold"] == 3
    assert strict["duplicates"]["cross_split_pairs"] == [pairs[1]]


def test_exif_orientation_matches_manual_rotation(tmp_path):
    ids = ["tagged", "rotated", "raw"]
    truth = make_aircraft(tmp_path, ["Model"], {"train": [(i, 0) for i in ids], "val": [], "test": []})
    display = pattern(pattern_code("camera")).resize((72, 64), Image.Resampling.NEAREST).convert("RGB")
    sensor = display.transpose(Image.Transpose.ROTATE_90)
    exif = Image.Exif()
    exif[274] = 6
    sensor.save(tmp_path / truth["tagged"]["path"], exif=exif, quality=100)
    sensor.transpose(Image.Transpose.ROTATE_270).save(tmp_path / truth["rotated"]["path"], quality=100)
    sensor.save(tmp_path / truth["raw"]["path"], quality=100)
    manifest = splits.build_manifest("aircraft", tmp_path, near_threshold=0, expected={
        "num_classes": 1, "train": 3, "val": 0, "test": 0,
    })
    rows = by_id(manifest["records"])
    assert rows["tagged"]["file_sha256"] != rows["rotated"]["file_sha256"]
    assert rows["tagged"]["dup_group"] == rows["rotated"]["dup_group"] == "rotated"
    assert rows["raw"]["dup_group"] is None


def test_skip_images_is_explicit_and_does_not_skip_validation(tmp_path):
    make_cub(tmp_path, (3, 3), 1, images=False)
    expected = cub_counts((3, 3), 1, 1)
    with pytest.raises(FileNotFoundError):
        splits.build_manifest("cub", tmp_path, per_class=1, expected=expected)
    manifest = splits.build_manifest("cub", tmp_path, per_class=1, expected=expected, skip_images=True)
    assert manifest["duplicates"] == {
        "checked": False, "train_groups": [], "cross_split_pairs": [], "mixed_label_groups": [],
    }
    assert all(r["file_sha256"] is None and r["dup_group"] is None for r in manifest["records"])
    wrong = {field: value + 1 for field, value in expected.items()}
    with pytest.raises(ValueError) as failure:
        splits.build_manifest("cub", tmp_path, per_class=1, expected=wrong, skip_images=True)
    lines = str(failure.value).splitlines()
    assert set(lines) == {
        "num_classes: expected 3, got 2", "official_train: expected 7, got 6",
        "official_test: expected 3, got 2", "train: expected 5, got 4",
        "val: expected 3, got 2", "test: expected 3, got 2",
        "val_per_class[0] (001.Bird 1): expected 2, got 1",
        "val_per_class[1] (002.Bird 2): expected 2, got 1",
    }
    with pytest.raises(ValueError) as checked:
        splits.build_manifest("cub", tmp_path, per_class=1, expected=wrong)
    assert str(checked.value) == str(failure.value)


@pytest.mark.parametrize(("quota", "fold_counts"), [(0, [1, 1, 0]), (1, [0, 0, 0])])
def test_cub_empty_validation_or_training_side(tmp_path, quota, fold_counts):
    make_cub(tmp_path, (1, 1), 1)
    manifest = splits.build_manifest("cub", tmp_path, k=3, per_class=quota,
                                     expected=cub_counts((1, 1), 1, quota))
    assert manifest["per_class_counts"]["val"] == [quota, quota]
    assert manifest["fold_counts"] == fold_counts
    assert all(row["fold"] is None for row in manifest["records"] if row["split"] != "train")


def test_flowers_accepts_scalar_ids_and_empty_matlab_arrays(tmp_path):
    savemat(tmp_path / "imagelabels.mat", {"labels": [102]})
    savemat(tmp_path / "setid.mat", {"trnid": 1.0, "valid": [], "tstid": []})
    manifest = splits.build_manifest("flowers", tmp_path, skip_images=True, expected={
        "num_classes": 102, "train": 1, "val": 0, "test": 0,
    })
    assert [(r["image_id"], r["label"], r["split"], r["fold"]) for r in manifest["records"]] == [
        ("image_00001", 101, "train", 0),
    ]


@pytest.mark.parametrize("partitions, message", [
    ({"train": [1, 1], "val": [], "test": []}, "repeated image_id"),
    ({"train": [1], "val": [], "test": []}, "cover every label"),
    ({"train": [0], "val": [], "test": [2]}, "out of range"),
])
def test_flowers_rejects_invalid_partition_membership(tmp_path, partitions, message):
    savemat(tmp_path / "imagelabels.mat", {"labels": [1, 102]})
    savemat(tmp_path / "setid.mat", {
        field: np.array(partitions[split], dtype=int).reshape(1, -1)
        for split, field in zip(SPLITS, ("trnid", "valid", "tstid"))
    })
    with pytest.raises(ValueError, match=message):
        splits.parse_flowers(tmp_path)


def test_module_cli_writes_exact_json_and_enforces_official_counts(tmp_path):
    names = [f"Aéro Model {i:03d}" for i in range(100)]
    sizes = {"train": 3334, "val": 3333, "test": 3333}
    partitions = {s: [(f"{s}{i:05d}", i % 100) for i in range(n)] for s, n in sizes.items()}
    make_aircraft(tmp_path, names, partitions, images=False)
    output = tmp_path / "manifest.json"
    command = [sys.executable, "-m", "experiments.ravd.data.splits", "--dataset", "aircraft",
               "--root", str(tmp_path), "--out", str(output), "--skip-images"]
    run = subprocess.run(command, capture_output=True, text=True, check=True)
    raw = output.read_bytes()
    assert run.stdout == sha(raw) + "\n"
    assert run.stderr == ""
    assert raw == json_bytes(splits.build_manifest("aircraft", tmp_path, skip_images=True))
    assert json.loads(raw)["counts"] == sizes
    assert names[0].encode() in raw
    path = tmp_path / "fgvc-aircraft-2013b/data/images_variant_val.txt"
    write_lines(path, path.read_text(encoding="utf-8").splitlines()[1:])
    failed = subprocess.run(command, capture_output=True, text=True)
    assert failed.returncode != 0
    assert "val: expected 3333, got 3332" in failed.stderr
    assert output.read_bytes() == raw
