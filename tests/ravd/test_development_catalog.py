from ctypes.util import find_library
from io import BytesIO
import os
import tarfile

import numpy as np
import pytest
from scipy.io import savemat

from experiments.ravd.data import development_catalog as catalog


def archive(path, content):
    with tarfile.open(path, "w:gz") as tar:
        for name, raw in content.items():
            info = tarfile.TarInfo(name)
            info.size = len(raw)
            tar.addfile(info, BytesIO(raw))


def test_cub_filters_by_official_id_before_decoding_paths_or_classes(tmp_path):
    files = {"classes.txt": b"1 bird-a\n2 bird-b\n", "train_test_split.txt": b"3 1\n2 0\n1 1\n",
             "images.txt": b"1 a.jpg\n2 \xff\n3 c.jpg\n",
             "image_class_labels.txt": b"1 2\n2 \xff\n3 1\n"}
    path = tmp_path / "CUB_200_2011.tgz"
    archive(path, {"CUB_200_2011/" + name: raw for name, raw in files.items()})
    result = catalog.build_catalog("cub", tmp_path)
    assert [(r["image_id"], r["label"], r["official_split"]) for r in result["records"]] == [
        ("1", 1, "train"), ("3", 0, "train")]
    assert result["class_names"] == ["bird-a", "bird-b"]
    assert set(result["source_files"]) == {path.name}


def test_aircraft_uses_only_train_and_validation_annotations(tmp_path):
    files = {"variants.txt": b"A\nB\n", "images_variant_val.txt": b"0007 A\n",
             "images_variant_train.txt": b"0002 B\n"}
    path = tmp_path / "fgvc-aircraft-2013b.tar.gz"
    archive(path, {"fgvc-aircraft-2013b/data/" + name: raw for name, raw in files.items()})
    result = catalog.build_catalog("aircraft", tmp_path)
    assert [(r["image_id"], r["official_split"], r["label"]) for r in result["records"]] == [
        ("0002", "train", 1), ("0007", "val", 0)]


def flower_files(root):
    savemat(root / "setid.mat", {"trnid": [[1.]], "valid": [[3.]], "tstid": [[2., 4.]]}, do_compression=True)
    savemat(root / "imagelabels.mat", {"labels": np.array([[5., np.nan, 7., np.inf]])}, do_compression=True)


def test_flowers_requests_only_permitted_label_offsets(tmp_path, monkeypatch):
    flower_files(tmp_path)
    def select(path, ids, library):
        assert path.name == "imagelabels.mat"
        assert ids == [1, 3]
        return {1: 4, 3: 6}
    monkeypatch.setattr(catalog, "_selected_flowers_labels", select)
    rows = catalog.build_catalog("flowers", tmp_path)["records"]
    assert [(r["image_id"], r["official_split"], r["label"]) for r in rows] == [
        ("image_00001", "train", 4), ("image_00003", "val", 6)]


def test_flowers_native_indexed_read_leaves_held_out_label_values_unused(tmp_path):
    library = os.getenv("RAVD_MATIO_LIBRARY") or find_library("matio")
    if not library:
        pytest.skip("The native Flowers catalog reader requires libmatio")
    flower_files(tmp_path)
    rows = catalog.build_catalog("flowers", tmp_path, matio_library=library)["records"]
    assert [r["label"] for r in rows] == [4, 6]
    with pytest.raises(ValueError, match="Invalid Flowers development label"):
        catalog._selected_flowers_labels(tmp_path / "imagelabels.mat", [2], library)


def test_only_development_images_can_be_materialized(tmp_path):
    package = tmp_path / "photos.tgz"
    archive(package, {"jpg/a.jpg": b"train", "jpg/b.jpg": b"test"})
    row = {"path": "jpg/a.jpg", "official_split": "train"}
    catalog.materialize_images(package, tmp_path / "good", [row])
    assert (tmp_path / "good/jpg/a.jpg").read_bytes() == b"train"
    assert not (tmp_path / "good/jpg/b.jpg").exists()
    for bad in [dict(row, official_split="test"), dict(row, path="../escape"), dict(row, path="absent")]:
        with pytest.raises(ValueError):
            catalog.materialize_images(package, tmp_path / "failed", [bad])
        assert not (tmp_path / "failed").exists()
