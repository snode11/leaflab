import json
import shutil
import subprocess
import sys

import pytest

from experiments.ravd import teacher_pipeline
from experiments.ravd.data import splits
from tests.ravd.test_splits import by_id, json_bytes, pattern_code, rank, save_pattern, sha


def inventory(dataset, class_count, partitions):
    rows = [
        {"image_id": image_id, "path": f"images/{image_id}.jpg", "label": label, "official_split": part}
        for part, members in partitions.items() for image_id, label in members
    ]
    return {"schema": "ravd_development_inventory_v1", "dataset": dataset,
            "class_names": [f"class-{i}" for i in range(class_count)],
            "source_files": {"development-membership.json": sha(b"source metadata")}, "records": rows}


def write_inventory(directory, spec):
    path = directory / "inventory.json"
    path.write_bytes(json_bytes(spec))
    return path


def build(root, inventory_path, dataset):
    return splits.build_manifest(dataset, root, development_inventory=inventory_path)


@pytest.mark.parametrize("dataset,classes,official_train,official_val,train,val", [
    ("cub", 200, 5994, 0, 4994, 1000),
    ("flowers", 102, 1020, 1020, 1020, 1020),
    ("aircraft", 100, 3334, 3333, 3334, 3333),
])
def test_official_size_cli_and_teacher_reader(tmp_path, dataset, classes, official_train, official_val, train, val):
    root = tmp_path / "development-images"
    partitions = {part: [(f"{part}-{i:04d}", i % classes) for i in range(size)]
                  for part, size in (("train", official_train), ("val", official_val))}
    spec = inventory(dataset, classes, partitions)
    for r in spec["records"]:
        save_pattern(root, r)
    path = write_inventory(tmp_path, spec)
    output = tmp_path / "manifest.json"
    cmd = [sys.executable, "-m", "experiments.ravd.data.splits", "--dataset", dataset,
           "--root", str(root), "--development-inventory", str(path), "--out", str(output)]
    result = subprocess.run(cmd, capture_output=True, text=True, check=True)
    raw = output.read_bytes()
    manifest = json.loads(raw)
    assert result.stdout.strip() == sha(raw)
    assert manifest["schema"] == "ravd_split_manifest_v1"
    assert manifest["scope"] == "development" and manifest["test_sealed"] is True
    assert manifest["source_files"] == spec["source_files"]
    assert manifest["development_inventory_sha256"] == sha(path.read_bytes())
    assert manifest["counts"] == {"train": train, "val": val}
    counts = manifest["per_class_counts"]
    assert set(counts) == {"train", "val"}
    for label in range(classes):
        train_pool = len(range(label, official_train, classes))
        assert counts["val"][label] == (5 if dataset == "cub" else len(range(label, official_val, classes)))
        assert counts["train"][label] == (train_pool - 5 if dataset == "cub" else train_pool)
    assert manifest["SALT"] == splits.SALT and manifest["k"] == 5
    audit = manifest["duplicates"]
    assert audit["within_official_split_checked"] is True
    assert audit["cross_split_status"] == "deferred_until_test_unlock"
    assert audit["cross_split_pairs"] is None and "checked" not in audit
    assert len(manifest["records"]) == train + val
    for row in manifest["records"]:
        assert row["file_sha256"] == sha((root / row["path"]).read_bytes())
    rows, meta, folds, nclasses = teacher_pipeline._read_manifest(output, "a" * 64)
    assert nclasses == classes and set(folds.tolist()) == set(range(5))
    for part, size in (("train", train), ("val", val)):
        assert len(rows[part]) == size
        assert meta[part]["image_ids"] == [row["image_id"] for row in rows[part]]
        assert meta[part]["split_manifest_sha256"] == sha(raw)
    spec["records"].pop()
    write_inventory(tmp_path, spec)
    failed = subprocess.run(cmd, capture_output=True, text=True)
    field, total = ("official_train", official_train) if dataset == "cub" else ("val", official_val)
    assert failed.returncode != 0 and f"{field}: expected {total}, got {total - 1}" in failed.stderr
    assert output.read_bytes() == raw


def test_cub_groups_before_validation_and_five_fold_assignment(tmp_path, monkeypatch):
    monkeypatch.setitem(splits.EXPECTED, "cub", {
        "num_classes": 2, "official_train": 26, "official_test": 7, "train": 16,
        "val": 10, "test": 7, "val_per_class": 5,
    })
    root = tmp_path / "images-only"
    spec = inventory("cub", 2, {"train": [(str(i), i // 13) for i in range(26)]})
    records = by_id(spec["records"])
    ordered = [sorted((i for i, r in records.items() if r["label"] == label), key=lambda i: rank("cub", i))
               for label in range(2)]
    for row in spec["records"]:
        save_pattern(root, row)
    val_pair = [ordered[0][0], ordered[0][-1]]
    train_pair = ordered[1][-2:]
    for first, second in (val_pair, train_pair):
        shutil.copyfile(root / records[first]["path"], root / records[second]["path"])
    path = write_inventory(tmp_path, spec)
    manifest = build(root, path, "cub")
    rows = by_id(manifest["records"])
    assert manifest["counts"] == {"train": 16, "val": 10}
    assert manifest["per_class_counts"]["val"] == [5, 5]
    assert {i for i, r in rows.items() if r["split"] == "val"} == set(
        val_pair + ordered[0][1:4] + ordered[1][:5])
    assert {rows[i]["dup_group"] for i in val_pair} == {min(val_pair)}
    assert {rows[i]["fold"] for i in val_pair} == {None}
    assert {rows[i]["split"] for i in train_pair} == {"train"}
    assert {rows[i]["dup_group"] for i in train_pair} == {min(train_pair)}
    assert len({rows[i]["fold"] for i in train_pair}) == 1
    assert set(r["fold"] for r in rows.values() if r["split"] == "train") == set(range(5))
    spec["records"].reverse()
    shuffled = build(root, write_inventory(tmp_path, spec), "cub")
    for field in ("records", "duplicates", "fold_counts"):
        assert shuffled[field] == manifest[field]


def test_aircraft_never_compares_across_official_splits(tmp_path, monkeypatch):
    monkeypatch.setitem(splits.EXPECTED, "aircraft", {"num_classes": 1, "train": 6, "val": 2, "test": 99})
    root = tmp_path / "images-only"
    spec = inventory("aircraft", 1, {"train": [(str(i), 0) for i in range(6)],
                                    "val": [("v0", 0), ("v1", 0)]})
    for row in spec["records"]:
        save_pattern(root, row, code=pattern_code("0") if row["official_split"] == "val" else None)
    calls = []
    near_pairs = splits._near_pairs

    def checked_pairs(hashes, threshold):
        calls.append(len(hashes))
        return near_pairs(hashes, threshold)

    monkeypatch.setattr(splits, "_near_pairs", checked_pairs)
    manifest = build(root, write_inventory(tmp_path, spec), "aircraft")
    assert sorted(calls) == [2, 6]
    rows = by_id(manifest["records"])
    assert rows["v0"]["file_sha256"] == rows["0"]["file_sha256"]
    assert rows["v0"]["dup_group"] == rows["v1"]["dup_group"] == "v0"
    assert rows["0"]["dup_group"] is None
    assert manifest["duplicates"]["cross_split_pairs"] is None


@pytest.mark.parametrize("field,value,match", [
    ("official_split", "test", "official_split"), ("image_id", "a", "repeated image_id"),
    ("path", "../held-out.jpg", "relative"), ("path", "/outside.jpg", "relative"),
    ("path", "C:/outside.jpg", "relative"), ("path", r"..\held-out.jpg", "relative"),
    ("label", 1, "label"), ("label", True, "label"), ("extra", "surplus", "fields"),
])
def test_invalid_record_rejected_before_images(tmp_path, field, value, match):
    spec = inventory("flowers", 1, {"train": [("a", 0)], "val": [("b", 0)]})
    spec["records"][-1][field] = value
    with pytest.raises(ValueError, match=match):
        build(tmp_path, write_inventory(tmp_path, spec), "flowers")


def test_cub_rejects_official_val_and_each_dataset_checks_counts(tmp_path):
    spec = inventory("cub", 1, {"val": [("v", 0)]})
    with pytest.raises(ValueError, match="official_split"):
        build(tmp_path, write_inventory(tmp_path, spec), "cub")
    for dataset, expected in (("cub", "official_train: expected 5994"),
                              ("flowers", "train: expected 1020"), ("aircraft", "train: expected 3334")):
        spec = inventory(dataset, 1, {"train": [("a", 0)]})
        with pytest.raises(ValueError, match=expected):
            build(tmp_path, write_inventory(tmp_path, spec), dataset)


@pytest.mark.parametrize("field,value", [
    ("schema", "wrong"), ("dataset", "cub"), ("class_names", ["same", "same"]),
    ("source_files", {"logical": "not-a-sha"}), ("source_files", {}),
])
def test_inventory_metadata_validation(tmp_path, field, value):
    spec = inventory("flowers", 1, {"train": [("a", 0)]})
    spec[field] = value
    with pytest.raises(ValueError, match=field):
        build(tmp_path, write_inventory(tmp_path, spec), "flowers")


@pytest.mark.parametrize("link_directory", [False, True])
def test_image_symlink_cannot_leave_root(tmp_path, monkeypatch, link_directory):
    monkeypatch.setitem(splits.EXPECTED, "aircraft", {"num_classes": 1, "train": 5, "val": 1, "test": 99})
    root = tmp_path / "development"
    root.mkdir()
    outside = tmp_path / "outside"
    outside.mkdir()
    spec = inventory("aircraft", 1, {"train": [(str(i), 0) for i in range(5)], "val": [("v", 0)]})
    (outside / "0.jpg").write_bytes(b"outside the development root")
    if link_directory:
        (root / "images").symlink_to(outside, target_is_directory=True)
    else:
        (root / "images").mkdir()
        (root / "images/0.jpg").symlink_to(outside / "0.jpg")
    with pytest.raises(ValueError, match="development root"):
        build(root, write_inventory(tmp_path, spec), "aircraft")


@pytest.mark.parametrize("options", [{"skip_images": True}, {"k": 3}, {"per_class": 4}])
def test_development_requires_image_hashes_five_folds_and_cub_quota(tmp_path, options):
    spec = inventory("cub", 1, {"train": [("a", 0)]})
    path = write_inventory(tmp_path, spec)
    with pytest.raises(ValueError, match="development"):
        splits.build_manifest("cub", tmp_path, development_inventory=path, **options)
