"""Stanford Cars class catalogs and split-qualified image identities."""

from __future__ import annotations

import hashlib
from io import BytesIO
import json
from pathlib import Path, PurePosixPath

import numpy as np
from scipy.io import loadmat

ANNOTATIONS = {"train": "cars_train_annos.mat", "test": "cars_test_annos_withlabels.mat"}


def image_path(name, split):
    """Canonical IDs include the directory because both official splits start at 00001.jpg."""
    if (not isinstance(name, str) or not name or PurePosixPath(name).name != name
            or name in (".", "..") or any(c in name for c in ("\\", ":", "\0"))):
        raise ValueError(f"invalid Cars image filename {name!r}")
    return f"cars_{split}/{name}"


def check_image_path(path, split, root=None):
    if not isinstance(path, str) or path != image_path(PurePosixPath(path).name, split):
        raise ValueError(f"Cars {split} image must be a direct child of cars_{split}: {path!r}")
    if root is not None and (root / path).resolve().parent != root.resolve() / f"cars_{split}":
        raise ValueError(f"Cars image path leaves cars_{split}: {path}")


def _mat_path(root, name):
    for directory in (root / "devkit", root):
        path = directory / name
        if path.is_file():
            return path
    return None


def load_metadata(root, *, include_test=False):
    """Load official MAT annotations or a JSON export, resolving only the requested splits."""
    root = Path(root)
    splits = ("train", "test") if include_test else ("train",)
    sources = {}

    def read(path):
        if path.resolve() != root.resolve() / path.relative_to(root):
            raise ValueError(f"Cars annotation path is redirected: {path}")
        raw = path.read_bytes()
        sources[path.relative_to(root).as_posix()] = hashlib.sha256(raw).hexdigest()
        return raw

    rows = []
    meta = _mat_path(root, "cars_meta.mat")
    train = _mat_path(root, ANNOTATIONS["train"])
    if meta is not None and train is not None:
        names = np.atleast_1d(loadmat(BytesIO(read(meta)), simplify_cells=True)["class_names"]).ravel().tolist()
        for split in splits:
            path = train if split == "train" else _mat_path(root, ANNOTATIONS[split])
            if path is None:
                raise FileNotFoundError(ANNOTATIONS[split])
            data = loadmat(BytesIO(read(path)), simplify_cells=True)["annotations"]
            for annotation in [data] if isinstance(data, dict) else data:
                label = annotation["class"]
                if (isinstance(label, bool) or not isinstance(label, (int, float, np.integer, np.floating))
                        or not np.isfinite(label) or label != int(label)):
                    raise ValueError("Cars MAT class IDs must be integers starting at 1")
                name = image_path(annotation["fname"], split)
                rows.append(dict(image_id=name, path=name, label=int(label) - 1, official_split=split))
    else:
        # An unqualified records.json can contain both official splits.
        path = root / ("records.json" if include_test else "train_records.json")
        if not path.is_file():
            raise FileNotFoundError(f"expected {path.name} or cars_meta.mat and {ANNOTATIONS['train']} in {root}")
        export = json.loads(read(path))
        names = export["class_names"]
        for item in export["records"]:
            split = item["official_split"]
            if split not in splits:
                raise ValueError(f"unexpected Cars split {split!r} in {path.name}")
            name = item["path"]
            check_image_path(name, split)
            rows.append(dict(image_id=name, path=name, label=item["label"], official_split=split))

    if (not isinstance(names, list) or not names or not all(isinstance(n, str) and n.strip() for n in names)
            or len(set(names)) != len(names)):
        raise ValueError("expected an ordered Cars catalog of unique nonempty class names")
    if len({row["path"] for row in rows}) != len(rows):
        raise ValueError("repeated Cars image path in annotations")
    if any(type(r["label"]) is not int or not 0 <= r["label"] < len(names) for r in rows):
        raise ValueError("Cars label outside the class catalog")
    return rows, names, sources
