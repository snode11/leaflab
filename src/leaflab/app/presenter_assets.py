"""Optional manifest-bound presenter/source reads; no ML, downloads or fallback.

Adapted from the reviewed external integration/presenter_assets.py. The operator
stages the private bundle; this reader neither copies nor discovers assets.
"""
import json
import os
from pathlib import Path, PurePosixPath
import re
from urllib.parse import unquote

from leaflab.storage import StorageError
from leaflab.storage.files import read_bytes

MAX_FILE = 16 * 1024**2
MAX_MANIFEST = 1024**2
MAX_TOTAL = 128 * 1024**2
MAX_FILES = 2048
MAX_SOURCE_BYTES = 1024**2
CODE_SUFFIXES = {".html", ".css", ".js", ".mjs"}
TYPES = {
    ".html": ("text/html; charset=utf-8",),
    ".js": ("text/javascript; charset=utf-8",),
    ".mjs": ("text/javascript; charset=utf-8",),
    ".css": ("text/css; charset=utf-8",),
    ".json": ("application/json; charset=utf-8",),
    ".md": ("text/plain; charset=utf-8",),
    ".txt": ("text/plain", "text/plain; charset=utf-8"),
    ".jpg": ("image/jpeg",), ".jpeg": ("image/jpeg",),
    ".png": ("image/png",), ".webp": ("image/webp",),
    ".woff2": ("font/woff2",), ".mp4": ("video/mp4",),
}
SOURCE_TEXT = {".md", ".txt", ".py", ".ts", ".tsx", ".js", ".mjs", ".css", ".html", ".csv", ".jsonl", ".toml"}


class PresenterAssetError(RuntimeError):
    """A configured bundle cannot be served with its declared integrity."""


def require(value):
    if not value:
        raise PresenterAssetError("Presenter assets are unavailable or failed their manifest check.")


def _name(value):
    require(type(value) is str and 0 < len(value) <= 512
            and not any(ord(c) < 32 or ord(c) == 127 for c in value)
            and "\\" not in value and "%" not in value)
    path = PurePosixPath(value)
    require(not path.is_absolute() and value == path.as_posix()
            and not any(part in ("", ".", "..") for part in value.split("/")))
    return value


def _pairs(items):
    result = {}
    for key, value in items:
        require(key not in result)
        result[key] = value
    return result


def _retained_mime(name):
    suffix = PurePosixPath(name).suffix.lower()
    # Source evidence is inspectable text, never an executable second app.
    if suffix in SOURCE_TEXT:
        return "text/plain; charset=utf-8"
    require(suffix in TYPES)
    return TYPES[suffix][0]


def _rows(root, *, retained=False):
    file = root / ("MANIFEST.json" if retained else "PRESENTER_ASSETS.json")
    value = json.loads(read_bytes(file, MAX_MANIFEST), object_pairs_hook=_pairs,
                       parse_constant=lambda _: require(False))
    allowed = {"schema", "files", "payload_files", "payload_bytes"} if retained else {"schema", "files", "total_bytes"}
    schema = "leaflab_final_demo_expert_pack_v1" if retained else "leaflab_presenter_static_v1"
    require(type(value) is dict and {"schema", "files"} <= set(value) <= allowed
            and value["schema"] == schema and type(value["files"]) is list
            and 1 <= len(value["files"]) <= MAX_FILES)
    rows, total = {}, 0
    for row in value["files"]:
        require(type(row) is dict and set(row) == ({"path", "bytes", "sha256"} if retained else {"path", "bytes", "sha256", "mime"}))
        name = _name(row["path"])
        require(name not in rows and name != file.name and type(row["bytes"]) is int
                and 0 <= row["bytes"] <= MAX_FILE and type(row["sha256"]) is str
                and re.fullmatch(r"[0-9a-f]{64}", row["sha256"]))
        if retained:
            _retained_mime(name)
        else:
            suffix = PurePosixPath(name).suffix.lower()
            require(name.startswith(("demo/", "docs/")) and suffix in TYPES and row["mime"] in TYPES[suffix])
        rows[name] = row
        total += row["bytes"]
    require(total <= MAX_TOTAL)
    for field, expected in (("payload_files", len(rows)), ("payload_bytes", total)) if retained else (("total_bytes", total),):
        if field in value:
            require(type(value[field]) is int and value[field] == expected)
    if not retained:
        require("demo/index.html" in rows)
    return rows


def read_workbench_manifest(path):
    """Small operator-only source overlay; canonical asset copies stay in place."""
    import hashlib
    try:
        path = Path(path)
        require(path.is_absolute())
        value = json.loads(read_bytes(path, 64 * 1024), object_pairs_hook=_pairs,
                           parse_constant=lambda _: require(False))
        require(type(value) is dict and set(value) == {"schema", "presenter_root", "presenter_manifest_sha256",
                "source_root", "source_files", "source_bytes", "contact_root", "contact_manifest_sha256", "native_commands"}
                and value["schema"] == "leaflab_unified_workbench_v1" and value["native_commands"] is False)
        for key in ("presenter_root", "source_root", "contact_root"):
            root = Path(value[key])
            require(root.is_absolute() and root.is_dir() and root.resolve(strict=True) == root)
        for root_key, name, pin_key in (("presenter_root", "PRESENTER_ASSETS.json", "presenter_manifest_sha256"),
                                       ("contact_root", "static-manifest.json", "contact_manifest_sha256")):
            raw = read_bytes(Path(value[root_key]) / name, MAX_MANIFEST)
            require(hashlib.sha256(raw).hexdigest() == value[pin_key])
        rows, total = {}, 0
        require(type(value["source_files"]) is list and 1 <= len(value["source_files"]) <= 64)
        for row in value["source_files"]:
            require(type(row) is dict and set(row) == {"path", "bytes", "sha256", "mime"})
            name = _name(row["path"])
            suffix = PurePosixPath(name).suffix.lower()
            require(name.startswith("demo/") and name not in rows and suffix in CODE_SUFFIXES
                    and row["mime"] in TYPES[suffix] and type(row["bytes"]) is int
                    and 0 <= row["bytes"] <= MAX_SOURCE_BYTES and type(row["sha256"]) is str
                    and re.fullmatch(r"[0-9a-f]{64}", row["sha256"]))
            rows[name] = row
            total += row["bytes"]
        require({"demo/index.html", "demo/app.js"} <= set(rows) and total <= MAX_SOURCE_BYTES
                and type(value["source_bytes"]) is int and value["source_bytes"] == total)
        return value
    except PresenterAssetError:
        raise
    except (OSError, StorageError, ValueError, TypeError, KeyError, UnicodeError) as error:
        raise PresenterAssetError("The unified source composition changed or is unavailable.") from error


def read_presenter_asset(url_path):
    """Return None or (bytes, MIME, status, headers); reads are bounded/no-follow.

    Only declared demo/docs files and optional retained evidence/source routes
    are candidates. An unset mount never shadows an existing application route.
    """
    require(type(url_path) is str)
    if url_path not in ("/presenter", "/tools", "/tools/") and not url_path.startswith(
            ("/presenter/", "/docs/", "/retained/", "/evidence/")):
        return None
    configured = os.environ.get("LEAFLAB_PRESENTER_ROOT")
    if not configured:
        return None
    try:
        root = Path(configured)
        require(root.is_absolute() and root.is_dir() and root.resolve(strict=True) == root)
        composition_path = os.environ.get("LEAFLAB_WORKBENCH_MANIFEST")
        composition = read_workbench_manifest(composition_path) if composition_path else None
        if composition is not None:
            require(composition["presenter_root"] == str(root))
        if url_path == "/presenter":
            return b"", "text/plain", 302, {"Location": "/presenter/"}
        if url_path in ("/tools", "/tools/"):
            return b"", "text/plain", 302, {"Location": "/contact/#/tomato/light-table"}
        retained = url_path.startswith(("/retained/", "/evidence/"))
        if retained:
            name = _name(unquote(url_path[len("/retained/"):] if url_path.startswith("/retained/") else url_path[1:], errors="strict"))
            root = root / "retained"
            manifest = root / "MANIFEST.json"
            if not manifest.exists() and not manifest.is_symlink():
                return None
        elif url_path.startswith("/presenter/"):
            name = _name("demo/" + ("index.html" if url_path == "/presenter/" else unquote(url_path[len("/presenter/"):], errors="strict")))
        else:
            name = _name(unquote(url_path[1:], errors="strict"))
        if composition is not None and not retained and name.startswith("demo/"):
            source_row = next((row for row in composition["source_files"] if row["path"] == name), None)
            if source_row is not None:
                # A changed authored file must fail, not fall back to old code.
                raw = read_bytes(Path(composition["source_root"]) / name[5:], MAX_SOURCE_BYTES,
                                 expected=source_row["sha256"])
                require(len(raw) == source_row["bytes"])
                return raw, source_row["mime"], 200, {}
        row = _rows(root, retained=retained).get(name)
        if row is None:
            return None
        raw = read_bytes(root / name, MAX_FILE, expected=row["sha256"])
        require(len(raw) == row["bytes"])
        mime = _retained_mime(name) if retained else row["mime"]
        return raw, mime, 200, {}
    except PresenterAssetError:
        raise
    except (OSError, StorageError, ValueError, TypeError, KeyError, UnicodeError) as error:
        raise PresenterAssetError("Presenter assets are unavailable or failed their manifest check.") from error
