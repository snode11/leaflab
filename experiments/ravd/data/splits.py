"""Deterministic RAVD splits and duplicate-aware cross-fitting manifests."""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from contextlib import ExitStack
import hashlib
from io import BytesIO
import json
from operator import itemgetter
import os
from pathlib import Path, PurePosixPath, PureWindowsPath
import platform
import re
import stat
from tempfile import NamedTemporaryFile
from typing import Literal, TypedDict

import numpy as np
import PIL
from PIL import Image, ImageOps
from scipy.io import loadmat

from . import stanford_cars


SALT = "ravd-split-v1"
EXPECTED = {
    "cub": {
        "num_classes": 200, "official_train": 5994, "official_test": 5794,
        "train": 4994, "val": 1000, "test": 5794, "val_per_class": 5,
    },
    "cars": {
        "num_classes": 196, "official_train": 8144, "official_test": 8041,
        "train": 7164, "val": 980, "test": 8041, "val_per_class": 5,
    },
    "aircraft": {"num_classes": 100, "train": 3334, "val": 3333, "test": 3333},
    "flowers": {"num_classes": 102, "train": 1020, "val": 1020, "test": 6149},
}
_HASH_VALIDATION = {"cub", "cars"}
_SPLITS = ("train", "val", "test")
_CUB = PurePosixPath("CUB_200_2011")
_AIRCRAFT = PurePosixPath("fgvc-aircraft-2013b/data")
_SOURCE_PATHS = {
    "cub": [_CUB / name for name in (
        "images.txt", "image_class_labels.txt", "train_test_split.txt", "classes.txt",
    )],
    "aircraft": [_AIRCRAFT / "variants.txt",
                 *(_AIRCRAFT / f"images_variant_{split}.txt" for split in _SPLITS)],
    "flowers": [PurePosixPath("imagelabels.mat"), PurePosixPath("setid.mat")],
}


class Record(TypedDict):
    image_id: str
    path: str
    label: int
    official_split: Literal["train", "val", "test"]


def key(dataset: str, image_id: str) -> str:
    """Return the hash rank used for validation selection and fold assignment."""
    return hashlib.sha256(f"{SALT}:{dataset}:{image_id}".encode("utf-8")).hexdigest()


def _lines(raw):
    return [line.strip() for line in raw.decode("utf-8").splitlines() if line.strip()]


def _indexed_text(files, name):
    rows = {}
    for line in _lines(files[name]):
        raw_id, value = line.split(maxsplit=1)
        row_id = int(raw_id)
        if row_id < 1 or row_id in rows:
            raise ValueError(f"{name}: invalid or repeated ID {row_id}")
        rows[row_id] = value
    return rows


def _cub_records(files):
    images = _indexed_text(files, "images.txt")
    labels = _indexed_text(files, "image_class_labels.txt")
    flags = _indexed_text(files, "train_test_split.txt")
    classes = _indexed_text(files, "classes.txt")
    if images.keys() != labels.keys() or images.keys() != flags.keys():
        raise ValueError("CUB image, label and split files must cover the same image IDs")
    if sorted(classes) != list(range(1, len(classes) + 1)):
        raise ValueError("CUB classes.txt must index classes consecutively from 1")
    records = []
    for image_id, path in images.items():
        if flags[image_id] not in ("0", "1"):
            raise ValueError(f"CUB image {image_id}: invalid split {flags[image_id]!r}")
        records.append(Record(
            image_id=str(image_id), path=(_CUB / "images" / path).as_posix(),
            label=int(labels[image_id]) - 1,
            official_split="train" if flags[image_id] == "1" else "test",
        ))
    return records, [classes[i] for i in sorted(classes)]


def _aircraft_records(files):
    names = _lines(files["variants.txt"])
    labels = {name: label for label, name in enumerate(names)}
    if len(labels) != len(names):
        raise ValueError("Aircraft variants.txt contains a repeated variant")
    records = []
    for split in _SPLITS:
        for line in _lines(files[f"images_variant_{split}.txt"]):
            image_id, name = line.split(maxsplit=1)
            if name not in labels:
                raise ValueError(f"Aircraft image {image_id}: unknown variant {name!r}")
            records.append(Record(
                image_id=image_id, path=(_AIRCRAFT / "images" / f"{image_id}.jpg").as_posix(),
                label=labels[name], official_split=split,
            ))
    return records, names


def _mat_vector(mat, field):
    if field not in mat:
        raise ValueError(f"Flowers metadata is missing {field}")
    values = np.asarray(mat[field]).squeeze()
    if (values.size and values.ndim > 1) or values.dtype.kind not in "iuf":
        raise ValueError(f"Flowers {field} must be an integer vector")
    if values.dtype.kind == "f" and not (
        np.isfinite(values).all() and (values == np.floor(values)).all()
    ):
        raise ValueError(f"Flowers {field} contains a non-integer value")
    return [int(value) for value in values.ravel()]


def _flowers_records(files):
    labels = _mat_vector(loadmat(BytesIO(files["imagelabels.mat"])), "labels")
    partitions = loadmat(BytesIO(files["setid.mat"]))
    records = []
    for split, field in zip(_SPLITS, ("trnid", "valid", "tstid")):
        for number in _mat_vector(partitions, field):
            if not 1 <= number <= len(labels):
                raise ValueError(f"Flowers {field}: image number {number} is out of range")
            image_id = f"image_{number:05d}"
            records.append(Record(
                image_id=image_id, path=f"jpg/{image_id}.jpg",
                label=labels[number - 1] - 1, official_split=split,
            ))
    if len(records) != len(labels):
        raise ValueError("Flowers setid.mat must cover every label exactly once")
    return records, [f"class_{i:03d}" for i in range(1, 103)]


def _load_metadata(dataset, root):
    if dataset == "cars":
        return stanford_cars.load_metadata(root, include_test=True)
    parsers = {"cub": _cub_records, "aircraft": _aircraft_records, "flowers": _flowers_records}
    if dataset not in parsers:
        raise ValueError(f"Unknown dataset {dataset!r}")
    paths = _SOURCE_PATHS[dataset]
    files = {path.name: (root / path).read_bytes() for path in paths}
    records, class_names = parsers[dataset](files)
    seen = set()
    for record in records:
        image_id = record["image_id"]
        if image_id in seen:
            raise ValueError(f"{dataset}: repeated image_id {image_id!r}")
        seen.add(image_id)
        if not 0 <= record["label"] < len(class_names):
            raise ValueError(f"{dataset} image {image_id}: label outside the class catalog")
        path = PurePosixPath(record["path"])
        if path.is_absolute() or ".." in path.parts:
            raise ValueError(f"{dataset} image {image_id}: path must be relative to root")
    hashes = {path.as_posix(): hashlib.sha256(files[path.name]).hexdigest() for path in paths}
    return records, class_names, hashes


def parse_cub(root: str | Path) -> tuple[list[Record], list[str]]:
    """Return CUB image records and class names in numeric class-ID order."""
    return _load_metadata("cub", Path(root))[:2]


def parse_cars(root: str | Path, *, include_test=False) -> tuple[list[Record], list[str]]:
    """Return Cars annotations in zero-based official class order."""
    return stanford_cars.load_metadata(root, include_test=include_test)[:2]


def parse_aircraft(root: str | Path) -> tuple[list[Record], list[str]]:
    """Return Aircraft image records and class names in variants.txt order."""
    return _load_metadata("aircraft", Path(root))[:2]


def parse_flowers(root: str | Path) -> tuple[list[Record], list[str]]:
    """Return Flowers image records and the ordered catalog of 102 class names."""
    return _load_metadata("flowers", Path(root))[:2]


def _inventory_object(pairs):
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise ValueError("repeated JSON fields in development inventory")
    return fields


def _load_development_inventory(dataset, path):
    raw = Path(path).read_bytes()
    inventory = json.loads(raw, object_pairs_hook=_inventory_object)
    if not isinstance(inventory, dict) or inventory.get("schema") != "ravd_development_inventory_v1":
        raise ValueError("expected schema ravd_development_inventory_v1")
    if inventory.get("dataset") != dataset:
        raise ValueError("development inventory dataset differs from the requested dataset")
    names = inventory.get("class_names")
    if (not isinstance(names, list) or not all(isinstance(n, str) and n.strip() for n in names)
            or len(names) != len(set(names))):
        raise ValueError("class_names must be an ordered list of unique nonempty names")
    sources = inventory.get("source_files")
    if (not isinstance(sources, dict) or not sources
            or any(not name.strip() or not isinstance(digest, str) or not re.fullmatch(r"[0-9a-fA-F]{64}", digest)
                   for name, digest in sources.items())):
        raise ValueError("source_files must map logical source names to SHA-256 digests")
    records = inventory.get("records")
    if not isinstance(records, list):
        raise ValueError("development inventory records must be a list")
    allowed = ("train",) if dataset in _HASH_VALIDATION else ("train", "val")
    seen = set()
    for row in records:
        if not isinstance(row, dict) or row.keys() != {"image_id", "path", "label", "official_split"}:
            raise ValueError("development record fields must be image_id, path, label and official_split")
        image_id, name = row["image_id"], row["path"]
        if not isinstance(image_id, str) or not image_id.strip():
            raise ValueError("image_id must be a nonempty string")
        if image_id in seen:
            raise ValueError(f"{dataset}: repeated image_id {image_id!r}")
        seen.add(image_id)
        if row["official_split"] not in allowed:
            raise ValueError(f"{dataset} image {image_id}: official_split must be one of {allowed}")
        if type(row["label"]) is not int or not 0 <= row["label"] < len(names):
            raise ValueError(f"{dataset} image {image_id}: label outside the class catalog")
        path = PurePosixPath(name) if isinstance(name, str) else None
        if (path is None or not path.parts or not name.strip() or "\\" in name or "\0" in name
                or path.is_absolute() or ".." in path.parts or PureWindowsPath(name).drive):
            raise ValueError(f"{dataset} image {image_id}: path must be relative to the development root")
    return records, names, sources, hashlib.sha256(raw).hexdigest()


def _read_development_image(root, root_fd, name):
    """Read a regular file beneath the pinned root, including an in-root link target."""
    path = (root / name).resolve()
    if path == root or not path.is_relative_to(root):
        raise ValueError(f"image path leaves the development root: {name}")
    parts = path.relative_to(root).parts
    with ExitStack() as descriptors:
        directory = root_fd
        for part in parts[:-1]:
            directory = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=directory)
            descriptors.callback(os.close, directory)
        fd = os.open(parts[-1], os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
        descriptors.callback(os.close, fd)
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise ValueError(f"development image must be a regular file: {name}")
        with open(fd, "rb", closefd=False) as image:
            return image.read()


class _UnionFind:
    def __init__(self, size):
        self.parents = list(range(size))

    def find(self, index):
        while index != self.parents[index]:
            self.parents[index] = self.parents[self.parents[index]]
            index = self.parents[index]
        return index

    def union(self, a, b):
        self.parents[self.find(b)] = self.find(a)

    def groups(self):
        members = defaultdict(list)
        for index in range(len(self.parents)):
            members[self.find(index)].append(index)
        return list(members.values())


_POPCOUNT = np.array([i.bit_count() for i in range(256)], dtype=np.uint8)
_BLOCK_ROWS = 128


def _near_pairs(hashes, threshold):
    """Yield each matching unordered pair once, with its 64-bit Hamming distance."""
    for start in range(0, len(hashes), _BLOCK_ROWS):
        block = hashes[start:start + _BLOCK_ROWS]
        xor = np.bitwise_xor(block[:, None, :], hashes[None, start:, :])
        distances = _POPCOUNT[xor].sum(axis=2, dtype=np.uint8)
        rows, cols = np.nonzero(np.triu(distances <= threshold, k=1))
        for row, col in zip(rows.tolist(), cols.tolist()):
            yield start + row, start + col, int(distances[row, col])


def _duplicates(records, read_image, near_threshold, skip_images):
    """Match the supplied records and keep allocation units within an official split."""
    within_split = _UnionFind(len(records))
    all_matches = _UnionFind(len(records))
    file_hashes = [None] * len(records)
    report = {
        "checked": not skip_images, "train_groups": [],
        "cross_split_pairs": [], "mixed_label_groups": [],
    }
    if skip_images:
        return within_split.groups(), file_hashes, report

    hashes = np.empty((len(records), 8), dtype=np.uint8)
    by_sha = {}
    for i, record in enumerate(records):
        raw = read_image(record["path"])
        sha = hashlib.sha256(raw).hexdigest()
        file_hashes[i] = sha
        if sha not in by_sha:
            with Image.open(BytesIO(raw)) as image:
                gray = ImageOps.exif_transpose(image).convert("L")
                pixels = np.asarray(gray.resize((9, 8), Image.Resampling.LANCZOS))
                by_sha[sha] = np.packbits(pixels[:, :-1] > pixels[:, 1:])
        hashes[i] = by_sha[sha]

    # Identical byte streams share a cached dHash and always have distance zero.
    for a, b, distance in _near_pairs(hashes, near_threshold):
        left, right = records[a], records[b]
        all_matches.union(a, b)
        if left["official_split"] == right["official_split"]:
            within_split.union(a, b)
        else:
            report["cross_split_pairs"].append({
                "image_ids": [left["image_id"], right["image_id"]],
                "official_splits": [left["official_split"], right["official_split"]],
                "kind": "exact" if file_hashes[a] == file_hashes[b] else "near",
                "hamming_distance": distance,
            })

    for group in all_matches.groups():
        labels = sorted({records[i]["label"] for i in group})
        if len(labels) > 1:
            report["mixed_label_groups"].append({
                "image_ids": [records[i]["image_id"] for i in group], "labels": labels,
            })
    return within_split.groups(), file_hashes, report


def _development_duplicates(records, root, near_threshold):
    indices = defaultdict(list)
    for i, row in enumerate(records):
        indices[row["official_split"]].append(i)
    all_groups, mixed = [], []
    hashes = [None] * len(records)
    root = root.resolve(strict=True)
    root_fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        def read_image(name):
            return _read_development_image(root, root_fd, name)

        for members in indices.values():
            batch = [records[i] for i in members]
            groups, batch_hashes, report = _duplicates(batch, read_image, near_threshold, False)
            for group in groups:
                all_groups.append([members[i] for i in group])
            for i, digest in zip(members, batch_hashes):
                hashes[i] = digest
            mixed.extend(report["mixed_label_groups"])
    finally:
        os.close(root_fd)
    return all_groups, hashes, {
        "within_official_split_checked": True, "cross_split_status": "deferred_until_test_unlock",
        "cross_split_pairs": None, "train_groups": [], "mixed_label_groups": mixed,
    }


def _quota_subset(profiles, labels, target):
    """Return the first exact subset in hash-priority order, preferring inclusion."""
    positions = {label: i for i, label in enumerate(labels)}
    available = [0] * len(labels)
    suffixes = []
    for profile in reversed(profiles):
        entries = []
        for label, weight in profile.items():
            pos = positions[label]
            entries.append((pos, weight, available[pos]))
            available[pos] += weight
        suffixes.append(entries)
    suffixes.reverse()
    if any(count < target for count in available):
        return None

    # A state needs only the remaining per-label quotas and the next unit.
    # Skipping is possible only if the following units still cover every quota.
    stack = [(0, (target,) * len(labels), 0)]
    seen = set()
    while stack:
        index, need, mask = stack.pop()
        if not any(need):
            return mask
        state = (index, need)
        if index == len(profiles) or state in seen:
            continue
        seen.add(state)
        entries = suffixes[index]
        if all(need[pos] <= later for pos, _, later in entries):
            stack.append((index + 1, need, mask))
        if all(need[pos] >= weight for pos, weight, _ in entries):
            remaining = list(need)
            for pos, weight, _ in entries:
                remaining[pos] -= weight
            stack.append((index + 1, tuple(remaining), mask | (1 << index)))
    return None


def _hash_validation(train_units, records, class_names, per_class):
    """Meet image quotas jointly for labels connected by an eligible duplicate group."""
    linked = _UnionFind(len(class_names))
    candidates = []
    for unit in train_units:
        profile = Counter(records[i]["label"] for i in unit)
        if max(profile.values()) <= per_class:
            first = min(profile)
            for label in profile:
                linked.union(first, label)
            candidates.append((unit, profile))
    by_component = defaultdict(list)
    for unit, profile in candidates:
        by_component[linked.find(min(profile))].append((unit, profile))

    val = set()
    errors = []
    for labels in linked.groups():
        choices = by_component[linked.find(labels[0])]
        mask = _quota_subset([profile for _, profile in choices], labels, per_class)
        if mask is None:
            names = ", ".join(f"{label} ({class_names[label]})" for label in labels)
            errors.append(f"cannot select exactly {per_class} validation images per class for {names}")
        else:
            for index, (unit, _) in enumerate(choices):
                if mask & (1 << index):
                    val.update(unit)
    if errors:
        raise ValueError("\n".join(errors))
    return val


def _count_errors(expected, actual, names, val_counts=()):
    errors = [f"{name}: expected {expected[name]}, got {value}"
              for name, value in actual.items() if expected[name] != value]
    for label, count in enumerate(val_counts):
        if count != expected["val_per_class"]:
            errors.append(f"val_per_class[{label}] ({names[label]}): "
                          f"expected {expected['val_per_class']}, got {count}")
    return errors


def _check_inventory(dataset, records, names, expected, per_class, *, development=False):
    official = Counter(record["official_split"] for record in records)
    totals = {"num_classes": len(names)}
    if not development:
        totals["test"] = official["test"]
    errors = []
    val_counts = ()
    if dataset in _HASH_VALIDATION:
        totals["official_train"] = official["train"]
        if not development:
            totals["official_test"] = official["test"]
        pool = Counter(r["label"] for r in records if r["official_split"] == "train")
        for label, name in enumerate(names):
            if pool[label] < per_class:
                errors.append(f"class {label} ({name}): only {pool[label]} official train images "
                              f"for a validation quota of {per_class}")
        # Every feasible grouping has these totals at the requested image quota.
        val_counts = [per_class] * len(names)
        totals["val"] = sum(val_counts)
        if totals["val"] <= official["train"]:
            totals["train"] = official["train"] - totals["val"]
    else:
        totals.update(train=official["train"], val=official["val"])
    errors.extend(_count_errors(expected, totals, names, val_counts))
    if errors:
        raise ValueError("\n".join(errors))


def build_manifest(dataset: str, root: str | Path, *, k: int = 5, per_class: int = 5,
                   near_threshold: int = 4, skip_images: bool = False,
                   expected: dict | None = None, development_inventory: str | Path | None = None,
                   include_test: bool = False) -> dict:
    """Build a full-catalog manifest or a sealed-test manifest from a development inventory.

    An expected override for full catalogs has the fields of EXPECTED[dataset].
    Cars uses its train annotations as the development inventory by default. A full Cars
    manifest requires include_test. Development inventories compare within each official split.
    Per-class and fold counts are indexed by zero-based label and fold.
    dup_group identifies a within-official-split component by its first image ID
    in string order. Singletons have a null dup_group.
    """
    if type(k) is not int or k < 1:
        raise ValueError("k must be a positive integer")
    if type(per_class) is not int or per_class < 0:
        raise ValueError("per_class must be a nonnegative integer")
    if type(near_threshold) is not int or not 0 <= near_threshold <= 64:
        raise ValueError("near_threshold must be an integer in [0, 64]")
    root = Path(root)
    if include_test and (dataset != "cars" or development_inventory is not None):
        raise ValueError("include_test is only for a full Cars catalog")
    development = development_inventory is not None or (dataset == "cars" and not include_test)
    scope = {}
    if development:
        if dataset not in EXPECTED:
            raise ValueError(f"Unknown dataset {dataset!r}")
        if k != 5 or (dataset in _HASH_VALIDATION and per_class != 5) or skip_images:
            raise ValueError("development requires image hashes, five folds and the registered validation quota")
        if expected is not None and expected != EXPECTED[dataset]:
            raise ValueError("development counts must match the official dataset counts")
        if development_inventory is None:
            records, names, source_files = stanford_cars.load_metadata(root)
            inventory = {"schema": "ravd_development_inventory_v1", "dataset": dataset, "class_names": names,
                         "source_files": source_files, "records": sorted(records, key=itemgetter("image_id"))}
            digest = hashlib.sha256(json.dumps(inventory, ensure_ascii=False, sort_keys=True,
                                               separators=(",", ":")).encode()).hexdigest()
        else:
            records, names, source_files, digest = _load_development_inventory(dataset, development_inventory)
        if dataset == "cars":
            for record in records:
                stanford_cars.check_image_path(record["path"], "train", root)
            if len({r["path"] for r in records}) != len(records):
                raise ValueError("repeated Cars development image path")
        scope = {"scope": "development", "test_sealed": True, "development_inventory_sha256": digest}
    else:
        records, names, source_files = _load_metadata(dataset, root)
    records.sort(key=itemgetter("image_id"))
    if expected is None:
        expected = EXPECTED[dataset]
    if expected.keys() != EXPECTED[dataset].keys():
        raise ValueError(f"expected fields for {dataset}: {', '.join(EXPECTED[dataset])}")
    _check_inventory(dataset, records, names, expected, per_class, development=development)

    if development:
        groups, file_hashes, duplicates = _development_duplicates(records, root, near_threshold)
    else:
        groups, file_hashes, duplicates = _duplicates(
            records, lambda name: (root / name).read_bytes(), near_threshold, skip_images)
    keys = [key(dataset, record["image_id"]) for record in records]
    train_units = [group for group in groups if records[group[0]]["official_split"] == "train"]
    train_units.sort(key=lambda unit: (min(records[i]["label"] for i in unit),
                                      min(keys[i] for i in unit), unit[0]))
    val = _hash_validation(train_units, records, names, per_class) if dataset in _HASH_VALIDATION else set()

    folds = [None] * len(records)
    fold_counts = [0] * k
    fold_units = (unit for unit in train_units if unit[0] not in val)
    for number, unit in enumerate(fold_units):
        fold = number % k
        fold_counts[fold] += len(unit)
        for i in unit:
            folds[i] = fold
        if len(unit) > 1:
            ids = [records[i]["image_id"] for i in unit]
            duplicates["train_groups"].append({
                "dup_group": ids[0], "image_ids": ids, "fold": fold,
                "stratification_label": min(records[i]["label"] for i in unit),
            })

    group_ids = [None] * len(records)
    for group in groups:
        if len(group) > 1:
            for i in group:
                group_ids[i] = records[group[0]]["image_id"]
    if development and not all(fold_counts):
        raise ValueError("development training groups must populate all five folds")
    per_class_counts = {split: [0] * len(names) for split in (("train", "val") if development else _SPLITS)}
    rows = []
    for i, record in enumerate(records):
        split = "val" if i in val else record["official_split"]
        label = record["label"]
        per_class_counts[split][label] += 1
        rows.append({
            "image_id": record["image_id"], "path": record["path"], "label": label,
            "split": split, "fold": folds[i], "dup_group": group_ids[i], "file_sha256": file_hashes[i],
        })
    counts = {split: sum(values) for split, values in per_class_counts.items()}
    val_counts = per_class_counts["val"] if dataset in _HASH_VALIDATION else ()
    errors = _count_errors(expected, counts, names, val_counts)
    if errors:
        raise ValueError("\n".join(errors))
    return {
        "schema": "ravd_split_manifest_v1", "dataset": dataset, "SALT": SALT, **scope,
        "k": k, "per_class": per_class, "near_threshold": near_threshold,
        "source_files": source_files, "class_names": names, "counts": counts,
        "per_class_counts": per_class_counts, "fold_counts": fold_counts,
        "records": sorted(rows, key=itemgetter("split", "label", "image_id")),
        "duplicates": duplicates,
        "environment": {
            "python": platform.python_version(), "numpy": np.__version__, "Pillow": PIL.__version__,
            "splits_py_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        },
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", required=True, choices=tuple(EXPECTED))
    parser.add_argument("--root", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--development-inventory", type=Path,
                        help="read a development inventory and compare images within official train or val only")
    parser.add_argument("--k", type=int, default=5)
    parser.add_argument("--per-class", type=int, default=5)
    parser.add_argument("--near-threshold", type=int, default=4)
    parser.add_argument("--skip-images", action="store_true")
    parser.add_argument("--include-test", action="store_true", help="build a full Cars manifest after test unlock")
    args = parser.parse_args(argv)
    manifest = build_manifest(args.dataset, args.root, k=args.k, per_class=args.per_class,
                              near_threshold=args.near_threshold, skip_images=args.skip_images,
                              development_inventory=args.development_inventory, include_test=args.include_test)
    raw = json.dumps(manifest, sort_keys=True, ensure_ascii=False, indent=1).encode("utf-8")
    output = NamedTemporaryFile(dir=args.out.parent, delete=False)
    temp_path = Path(output.name)
    try:
        with output:
            output.write(raw)
        temp_path.replace(args.out)
    finally:
        temp_path.unlink(missing_ok=True)
    print(hashlib.sha256(raw).hexdigest())


if __name__ == "__main__":
    main()
