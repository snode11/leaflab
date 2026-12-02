"""Prepare train and validation annotations from the official RAVD downloads."""

from __future__ import annotations

import argparse
from contextlib import ExitStack
import ctypes
from ctypes.util import find_library
import hashlib
import json
import math
import os
from pathlib import Path, PurePosixPath
import shutil
import tarfile
from tempfile import NamedTemporaryFile, TemporaryDirectory

from scipy.io import loadmat, whosmat


def _members(path, names):
    found = {}
    with tarfile.open(path, "r|gz") as archive:
        for entry in archive:
            name = entry.name.removeprefix("./")
            if name in names:
                if not entry.isfile() or name in found:
                    raise ValueError(f"Invalid metadata entry {name}")
                with archive.extractfile(entry) as stream:
                    found[name] = stream.read()
                if found.keys() == names:
                    break
    if found.keys() != names:
        raise ValueError(f"Missing dataset metadata: {names - found.keys()}")
    return found


def _indexed(raw, allowed=None):
    selected = {}
    for line in raw.splitlines():
        if not line.strip():
            continue
        key, value = line.split(None, 1)
        image_id = int(key)
        if allowed is not None and image_id not in allowed:
            continue
        if image_id < 1 or image_id in selected:
            raise ValueError(f"Invalid or repeated ID {image_id}")
        selected[image_id] = value.strip().decode("utf-8")
    if allowed is not None and selected.keys() != allowed:
        raise ValueError("Development IDs are missing from the metadata")
    return selected


def _row(image_id, path, label, split):
    return dict(image_id=str(image_id), path=path, label=label, official_split=split)


def _cub(directory):
    archive = directory / "CUB_200_2011.tgz"
    prefix = "CUB_200_2011/"
    needed = {prefix + f for f in ("train_test_split.txt", "images.txt", "classes.txt", "image_class_labels.txt")}
    files = _members(archive, needed)
    flags = _indexed(files[prefix + "train_test_split.txt"])
    if not set(flags.values()) <= {"0", "1"}:
        raise ValueError("Invalid official CUB split flag")
    allowed = {image_id for image_id, flag in flags.items() if flag == "1"}
    paths = _indexed(files[prefix + "images.txt"], allowed)
    labels = _indexed(files[prefix + "image_class_labels.txt"], allowed)
    classes = _indexed(files[prefix + "classes.txt"])
    if sorted(classes) != list(range(1, len(classes) + 1)):
        raise ValueError("CUB class IDs must be consecutive")
    records = [_row(i, prefix + "images/" + paths[i], int(labels[i]) - 1, "train") for i in sorted(allowed)]
    return records, [classes[i] for i in sorted(classes)], [archive]


def _aircraft(directory):
    archive = directory / "fgvc-aircraft-2013b.tar.gz"
    prefix = "fgvc-aircraft-2013b/data/"
    needed = {prefix + f for f in ("variants.txt", "images_variant_train.txt", "images_variant_val.txt")}
    files = _members(archive, needed)
    classes = files[prefix + "variants.txt"].decode("utf-8").splitlines()
    by_name = {name: label for label, name in enumerate(classes)}
    if len(by_name) != len(classes):
        raise ValueError("Aircraft variants must be unique")
    records = []
    for split in ("train", "val"):
        for line in files[prefix + f"images_variant_{split}.txt"].decode("utf-8").splitlines():
            image_id, variant = line.split(maxsplit=1)
            records.append(_row(image_id, prefix + "images/" + image_id + ".jpg", by_name[variant], split))
    return records, classes, [archive]


def _selected_flowers_labels(path, image_ids, library):
    """Read individual MATLAB vector elements using libmatio's indexed reader."""
    fields = {name: (shape, kind) for name, shape, kind in whosmat(path)}
    shape, kind = fields["labels"]
    scalar_types = {"double": ctypes.c_double, "single": ctypes.c_float,
                    "uint8": ctypes.c_uint8, "uint16": ctypes.c_uint16, "uint32": ctypes.c_uint32}
    if len(shape) != 2 or 1 not in shape or kind not in scalar_types:
        raise ValueError("Expected a numeric Flowers label vector")
    if any(i < 1 or i > math.prod(shape) for i in image_ids):
        raise ValueError("Development ID outside the Flowers label vector")
    library = library or os.getenv("RAVD_MATIO_LIBRARY") or find_library("matio")
    if not library:
        raise RuntimeError("Flowers label selection requires libmatio or --matio-library")
    api = ctypes.CDLL(str(library))
    pointer = ctypes.c_void_p
    api.Mat_Open.argtypes = [ctypes.c_char_p, ctypes.c_int]
    api.Mat_Open.restype = pointer
    api.Mat_Close.argtypes = [pointer]
    api.Mat_Close.restype = ctypes.c_int
    api.Mat_VarReadInfo.argtypes = [pointer, ctypes.c_char_p]
    api.Mat_VarReadInfo.restype = pointer
    api.Mat_VarFree.argtypes = [pointer]
    api.Mat_VarFree.restype = None
    api.Mat_VarReadDataLinear.argtypes = [pointer, pointer, pointer, ctypes.c_int, ctypes.c_int, ctypes.c_int]
    api.Mat_VarReadDataLinear.restype = ctypes.c_int
    result = {}
    with ExitStack() as resources:
        mat = api.Mat_Open(os.fsencode(path), 0)
        if not mat:
            raise ValueError(f"Cannot open MATLAB file {path}")
        resources.callback(api.Mat_Close, mat)
        labels = api.Mat_VarReadInfo(mat, b"labels")
        if not labels:
            raise ValueError("Cannot read the Flowers label vector header")
        resources.callback(api.Mat_VarFree, labels)
        for number in image_ids:
            scalar = scalar_types[kind]()
            error = api.Mat_VarReadDataLinear(mat, labels, ctypes.byref(scalar), number - 1, 1, 1)
            value = scalar.value
            if error or not 1 <= value <= 102 or int(value) != value:
                raise ValueError(f"Invalid Flowers development label at image {number}")
            result[number] = int(value) - 1
    return result


def _flowers(directory, library):
    labels_path = directory / "imagelabels.mat"
    split_path = directory / "setid.mat"
    parts = loadmat(split_path, variable_names=["trnid", "valid"])
    allowed = {}
    for split, key in (("train", "trnid"), ("val", "valid")):
        for value in parts[key].ravel():
            if not math.isfinite(value) or int(value) != value or value < 1 or int(value) in allowed:
                raise ValueError("Flowers development IDs must be distinct positive integers")
            allowed[int(value)] = split
    labels = _selected_flowers_labels(labels_path, sorted(allowed), library)
    records = [_row(f"image_{n:05d}", f"jpg/image_{n:05d}.jpg", labels[n], allowed[n]) for n in sorted(allowed)]
    return records, [f"class_{i:03d}" for i in range(1, 103)], [labels_path, split_path]


def build_catalog(dataset, directory, *, matio_library=None):
    directory = Path(directory)
    if dataset == "flowers":
        rows, classes, sources = _flowers(directory, matio_library)
    else:
        rows, classes, sources = {"cub": _cub, "aircraft": _aircraft}[dataset](directory)
    digests = {}
    for path in sources:
        with path.open("rb") as stream:
            digests[path.name] = hashlib.file_digest(stream, "sha256").hexdigest()
    return {"schema": "ravd_development_inventory_v1", "dataset": dataset, "class_names": classes,
            "source_files": digests, "records": sorted(rows, key=lambda row: row["image_id"])}


def materialize_images(archive_path, destination, rows):
    """Extract exactly the regular image files listed in the development catalog."""
    paths = {row["path"] for row in rows}
    if (len(paths) != len(rows) or not paths
            or any(r["official_split"] not in ("train", "val") for r in rows)
            or any(PurePosixPath(p).is_absolute() or ".." in PurePosixPath(p).parts for p in paths)):
        raise ValueError("Invalid development image selection")
    destination = Path(destination)
    if destination.exists():
        raise FileExistsError(destination)
    with TemporaryDirectory(dir=destination.parent) as temporary:
        stage = Path(temporary) / "images"
        stage.mkdir()
        found = set()
        with tarfile.open(archive_path, "r|gz") as archive:
            for entry in archive:
                name = entry.name.removeprefix("./")
                if name not in paths:
                    continue
                if not entry.isfile() or name in found or not entry.size:
                    raise ValueError(f"Invalid image member {name}")
                target = stage / name
                target.parent.mkdir(parents=True, exist_ok=True)
                with archive.extractfile(entry) as stream, target.open("xb") as output:
                    shutil.copyfileobj(stream, output)
                if target.stat().st_size != entry.size:
                    raise ValueError(f"Incomplete image member {name}")
                found.add(name)
        if found != paths:
            raise ValueError("Some development images are missing from the archive")
        stage.rename(destination)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", required=True, choices=("cub", "flowers", "aircraft"))
    parser.add_argument("--downloads", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--matio-library", type=Path)
    parser.add_argument("--materialize-images", type=Path, metavar="NEW_DIRECTORY")
    args = parser.parse_args(argv)
    catalog = build_catalog(args.dataset, args.downloads, matio_library=args.matio_library)
    if args.materialize_images:
        archives = {"cub": "CUB_200_2011.tgz", "flowers": "102flowers.tgz", "aircraft": "fgvc-aircraft-2013b.tar.gz"}
        materialize_images(args.downloads / archives[args.dataset], args.materialize_images, catalog["records"])
    raw = json.dumps(catalog, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()
    output = NamedTemporaryFile(dir=args.out.parent, delete=False)
    path = Path(output.name)
    try:
        with output:
            output.write(raw)
        path.replace(args.out)
    finally:
        path.unlink(missing_ok=True)
    print(hashlib.sha256(raw).hexdigest())


if __name__ == "__main__":
    main()
