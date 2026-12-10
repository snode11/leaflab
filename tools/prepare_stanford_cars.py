"""Materialize Stanford Cars and verify split counts, class coverage and image decoding."""

from __future__ import annotations

import argparse
from contextlib import closing
import json
from pathlib import Path, PurePosixPath
import re
import shutil
import sys
import tarfile
from tempfile import TemporaryDirectory
import zipfile

import numpy as np
from PIL import Image
from scipy.io import savemat

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from experiments.ravd.data import splits, stanford_cars

HF_REPO = "tanganke/stanford_cars"
HF_REVISION = "9abf6cf7d6dfa7b95152a0d6e791ea9435b47a40"


def validate(root, *, include_test=False):
    rows, names, _ = stanford_cars.load_metadata(root, include_test=include_test)
    expected = splits.EXPECTED["cars"]
    if len(names) != expected["num_classes"]:
        raise ValueError(f"expected {expected['num_classes']} Cars classes, got {len(names)}")
    counts = {"num_classes": len(names)}
    for split in ("train", "test") if include_test else ("train",):
        part = [r for r in rows if r["official_split"] == split]
        required = expected[f"official_{split}"]
        if len(part) != required or {r["label"] for r in part} != set(range(len(names))):
            raise ValueError(f"expected {required} Cars {split} records covering all {len(names)} classes, got {len(part)}")
        folder = root / f"cars_{split}"
        if folder.is_symlink():
            raise ValueError(f"redirected Cars {split} directory")
        on_disk = {p.name for p in folder.iterdir() if not p.name.startswith(".")}
        if on_disk != {PurePosixPath(r["path"]).name for r in part}:
            raise ValueError(f"Cars {split} image files differ from the annotated inventory")
        for row in part:
            stanford_cars.check_image_path(row["path"], split, root)
            path = root / row["path"]
            if not path.is_file():
                raise ValueError(f"expected a regular image: {path}")
            try:
                with Image.open(path) as image:
                    image.load()
            except (OSError, ValueError) as exc:
                raise ValueError(f"PIL cannot decode {path}") from exc
        counts[f"official_{split}"] = len(part)
    return counts


def _archive_name(name, requested):
    """Map selected regular members into the standard layout, including wrapped archives."""
    path = PurePosixPath(name)
    if path.is_absolute() or ".." in path.parts or "\\" in name:
        raise ValueError(f"invalid archive member path: {name}")
    if path.name.startswith(".") or "__MACOSX" in path.parts:
        return None
    if path.parent.name in {f"cars_{s}" for s in requested}:
        return Path(path.parent.name, path.name)
    if path.name in {"cars_meta.mat", *(stanford_cars.ANNOTATIONS[s] for s in requested)}:
        return Path("devkit", path.name)
    if path.name == "train_records.json" or ("test" in requested and path.name == "records.json"):
        return Path(path.name)
    return None


def _extract(path, stage, requested):
    if "test" not in requested and path.name.startswith("cars_test"):
        raise ValueError("test archives and annotations require --include-test")

    def copy(name, open_member):
        dest = _archive_name(name, requested)
        if dest is not None:
            target = stage / dest
            target.parent.mkdir(parents=True, exist_ok=True)
            with open_member() as src, target.open("xb") as out:
                shutil.copyfileobj(src, out)

    if path.suffix == ".mat":
        copy(path.name, lambda: path.open("rb"))
    elif zipfile.is_zipfile(path):
        with zipfile.ZipFile(path) as archive:
            for member in archive.infolist():
                if not member.is_dir():
                    copy(member.filename, lambda: archive.open(member))
    else:
        with tarfile.open(path, "r|*") as archive:
            for member in archive:
                if "test" not in requested and "cars_test" in PurePosixPath(member.name).parts:
                    raise ValueError("use a separate training TAR or an indexed ZIP for sealed preparation")
                if member.isfile():
                    copy(member.name, lambda: archive.extractfile(member))


def _save_mat(path, data):
    with path.open("xb") as stream:
        savemat(stream, data)
        # The MAT descriptive header is included in the manifest source digest.
        stream.seek(0)
        stream.write(b"MATLAB 5.0 MAT-file, Stanford Cars".ljust(116, b" "))


def _export_parquet(snapshot, stage, requested):
    import pyarrow.parquet as pq

    catalog = None
    devkit = stage / "devkit"
    devkit.mkdir()
    for split in requested:
        folder = stage / f"cars_{split}"
        folder.mkdir()
        files = sorted((snapshot / "data").glob(f"{split}-*.parquet"))
        if not files:
            raise FileNotFoundError(f"no {split} parquet shards in {snapshot}/data")
        records = []
        for path in files:
            with closing(pq.ParquetFile(path)) as parquet:
                info = json.loads(parquet.schema_arrow.metadata[b"huggingface"])["info"]
                names = info["features"]["label"]["names"]
                if catalog is None:
                    catalog = names
                    _save_mat(devkit / "cars_meta.mat", {"class_names": np.asarray(names, dtype=object)})
                if catalog != names:
                    raise ValueError("Cars class order differs between parquet shards")
                for batch in parquet.iter_batches(batch_size=16, columns=["image", "label"]):
                    for row in batch.to_pylist():
                        image, label = row["image"], row["label"]
                        name = PurePosixPath(image.get("path") or "").name
                        if not re.fullmatch(r"[0-9]{5}\.jpg", name):
                            # Mirrors can store a repeated content digest in place of the official filename.
                            name = f"mirror_{len(records) + 1:05d}.jpg"
                        if not image["bytes"] or type(label) is not int or not 0 <= label < len(catalog):
                            raise ValueError(f"invalid Cars {split} parquet row")
                        target = stage / stanford_cars.image_path(name, split)
                        with target.open("xb") as output:
                            output.write(image["bytes"])
                        records.append((name, label + 1))
        annotations = np.array(records, dtype=[("fname", object), ("class", object)])
        _save_mat(devkit / stanford_cars.ANNOTATIONS[split], {"annotations": annotations})


def _from_hub(repo, revision, stage, requested):
    from huggingface_hub import snapshot_download

    snapshot = snapshot_download(repo, repo_type="dataset", revision=revision,
                                 allow_patterns=[f"data/{s}-*.parquet" for s in requested])
    _export_parquet(Path(snapshot), stage, requested)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True, help="new export directory, or an existing layout to validate")
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--hf", nargs="?", const=HF_REPO, metavar="DATASET", help="export Hugging Face parquet shards")
    source.add_argument("--archive", type=Path, nargs="+", help="local ZIP, TAR or standalone devkit MAT files")
    parser.add_argument("--revision", help="Hub revision (the default mirror is pinned)")
    parser.add_argument("--include-test", action="store_true", help="also import and decode the official test split after unlock")
    args = parser.parse_args(argv)
    root = args.root
    if args.revision and not args.hf:
        parser.error("--revision requires --hf")
    if args.hf or args.archive:
        if root.exists():
            raise FileExistsError(root)
        requested = ("train", "test") if args.include_test else ("train",)
        root.parent.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(dir=root.parent) as tmp:
            stage = Path(tmp) / "cars"
            stage.mkdir()
            if args.hf:
                revision = args.revision or (HF_REVISION if args.hf == HF_REPO else "main")
                _from_hub(args.hf, revision, stage, requested)
            else:
                for path in args.archive:
                    _extract(path, stage, requested)
            counts = validate(stage, include_test=args.include_test)
            stage.rename(root)
    else:
        counts = validate(root, include_test=args.include_test)
    print(json.dumps(counts, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
