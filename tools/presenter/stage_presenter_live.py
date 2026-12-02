#!/usr/bin/env python3
"""Admit a small, independently verified private presenter bundle, never weights.

The recovered expert directory is read-only input. Only its SHA-listed UI,
scientific evidence, and explicitly bound sources are adopted. This does not
claim custody of its entire upstream archive. No model/data download occurs.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import mimetypes
import re
import stat
import subprocess
import sys
from pathlib import Path, PurePosixPath
from urllib.parse import unquote, urlsplit


MAX_FILE = 16 * 1024 * 1024
MAX_UI = 10 * 1024 * 1024
MAX_RETAINED = 32 * 1024 * 1024
FORBIDDEN = {".pth", ".pt", ".ckpt", ".safetensors", ".npy", ".npz", ".onnx", ".pkl", ".pickle"}
CODE_SUFFIXES = {".html", ".css", ".js", ".mjs"}


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def strict_json(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError("Duplicate JSON field")
            result[key] = value
        return result

    def invalid(value):
        raise ValueError("Non-finite JSON value: " + value)

    return json.loads(raw, object_pairs_hook=pairs, parse_constant=invalid)


def checked_name(name):
    if (not isinstance(name, str) or not name or name.startswith("/") or "\\" in name
            or any(part in ("", ".", "..") for part in name.split("/"))
            or any(ord(char) < 32 for char in name)):
        raise ValueError("Unsafe bundle path")
    if PurePosixPath(name).suffix.lower() in FORBIDDEN:
        raise ValueError("Models, serialized objects and array caches are not UI assets")
    return name


def read_regular(root, name, limit=MAX_FILE):
    name = checked_name(name)
    root = Path(root)
    if root.is_symlink() or not root.is_dir():
        raise ValueError("Expected a normal source directory")
    target = root
    for part in name.split("/"):
        target = target / part
        if target.is_symlink():
            raise ValueError("Symlinked bundle member")
    try:
        status = target.stat()
    except OSError as exc:
        raise ValueError("Missing declared bundle member: " + name) from exc
    if not stat.S_ISREG(status.st_mode) or status.st_size > limit:
        raise ValueError("Nonregular or oversized bundle member")
    raw = target.read_bytes()
    if len(raw) > limit:
        raise ValueError("Bundle member exceeded its limit while reading")
    return raw


def manifest_rows(document):
    if (not isinstance(document, dict) or not isinstance(document.get("files"), list)
            or len(document["files"]) > 4096):
        raise ValueError("Invalid source manifest")
    rows = {}
    for item in document["files"]:
        if not isinstance(item, dict):
            raise ValueError("Invalid source manifest row")
        name = checked_name(item.get("path"))
        if name in rows or type(item.get("bytes")) is not int or not 0 <= item["bytes"] <= MAX_FILE:
            raise ValueError("Duplicate or unbounded source manifest row")
        if not isinstance(item.get("sha256"), str) or not re.fullmatch(r"[0-9a-f]{64}", item["sha256"]):
            raise ValueError("Invalid source SHA256")
        rows[name] = item
    return rows


def checked_member(root, name, item):
    raw = read_regular(root, name)
    if len(raw) != item["bytes"] or digest(raw) != item["sha256"]:
        raise ValueError("Declared source bytes changed: " + name)
    return raw


def retained_references(value):
    selected = set()
    if isinstance(value, dict):
        for key, child in value.items():
            if key == "packPath" and isinstance(child, str):
                selected.add(checked_name(child))
            selected.update(retained_references(child))
    elif isinstance(value, list):
        for child in value:
            selected.update(retained_references(child))
    elif isinstance(value, str) and value.startswith(("/retained/", "/evidence/")):
        path = unquote(urlsplit(value).path)
        selected.add(checked_name(path[len("/retained/"):] if path.startswith("/retained/") else path[1:]))
    return selected


def mime(name):
    suffix = PurePosixPath(name).suffix.lower()
    if suffix == ".json":
        return "application/json; charset=utf-8"
    if suffix in {".js", ".mjs"}:
        return "text/javascript; charset=utf-8"
    if suffix in {".html", ".css", ".md", ".txt"}:
        return {".html": "text/html", ".css": "text/css"}.get(suffix, "text/plain") + "; charset=utf-8"
    return mimetypes.guess_type(name)[0] or "application/octet-stream"


def encoded(value):
    return (json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False) + "\n").encode()


def prepare(review_root, source_root, *, doc_root=None, max_ui_bytes=MAX_UI, max_retained_bytes=MAX_RETAINED):
    review_root, source_root = Path(review_root), Path(source_root)
    manifest_raw = read_regular(review_root, "PRESENTER_ASSETS.json", 1024 * 1024)
    manifest = strict_json(manifest_raw)
    if manifest.get("schema") != "leaflab_presenter_static_v1":
        raise ValueError("Unknown presenter source manifest")
    source_rows = manifest_rows(manifest)
    if manifest.get("total_bytes") != sum(row["bytes"] for row in source_rows.values()):
        raise ValueError("Source presenter total does not match its manifest")
    if manifest["total_bytes"] > max_ui_bytes:
        raise ValueError("Source presenter UI exceeded its bounded storage allowance")
    ui = {}
    for name, item in source_rows.items():
        if not name.startswith(("demo/", "docs/")):
            raise ValueError("Source presenter member has an unexpected scope")
        ui[name] = checked_member(review_root, name, item)
    code_rows = []
    for path in sorted(source_root.rglob("*")):
        relative = path.relative_to(source_root)
        if any(part.startswith(".") or part in {"tests", "node_modules"} for part in relative.parts):
            continue
        if path.suffix.lower() not in CODE_SUFFIXES:
            continue
        name = checked_name(relative.as_posix())
        raw = read_regular(source_root, name)
        ui["demo/" + name] = raw
        code_rows.append(dict(path=name, bytes=len(raw), sha256=digest(raw)))
    if not {row["path"] for row in code_rows}.issuperset({"index.html", "app.js"}):
        raise ValueError("The reviewed authored entry and application code are required")
    doc_rows = []
    if doc_root is not None:
        doc_root = Path(doc_root)
        for path in sorted(doc_root.rglob("*.md")):
            name = checked_name(path.relative_to(doc_root).as_posix())
            raw = read_regular(doc_root, name)
            ui["docs/" + name] = raw
            doc_rows.append(dict(path=name, bytes=len(raw), sha256=digest(raw)))
    ui_bytes = sum(map(len, ui.values()))
    if ui_bytes > max_ui_bytes:
        raise ValueError("Private presenter UI exceeded its bounded storage allowance")
    references = set()
    for name in ("demo/data/demo-data.json", "demo/data/asset-bindings.json"):
        if name in ui:
            references.update(retained_references(strict_json(ui[name])))
    retained_raw = read_regular(review_root, "retained/MANIFEST.json", 2 * 1024 * 1024)
    retained_rows = manifest_rows(strict_json(retained_raw))
    selected = {name for name in retained_rows if name.startswith(("evidence/", "replay/teaching/"))}
    selected.update(references)
    if selected.difference(retained_rows):
        raise ValueError("A bound evidence source is absent from its source manifest")
    if sum(retained_rows[name]["bytes"] for name in selected) > max_retained_bytes:
        raise ValueError("Retained evidence exceeded its bounded storage allowance")
    retained = {}
    for name in sorted(selected):
        if name not in retained_rows:
            raise ValueError("A bound evidence source is absent from its source manifest: " + name)
        retained[name] = checked_member(review_root / "retained", name, retained_rows[name])
    retained_bytes = sum(map(len, retained.values()))
    if retained_bytes > max_retained_bytes:
        raise ValueError("Retained evidence exceeded its bounded storage allowance")
    rows = [dict(path=name, bytes=len(raw), sha256=digest(raw), mime=mime(name)) for name, raw in sorted(ui.items())]
    subset_rows = [dict(path=name, bytes=len(raw), sha256=digest(raw)) for name, raw in sorted(retained.items())]
    manifest_output = dict(schema="leaflab_presenter_static_v1", files=rows, total_bytes=ui_bytes)
    # Use the native reader's unchanged manifest shape. The separate receipt
    # records subset scope and the full source-manifest hash, not this format.
    subset_output = dict(schema="leaflab_final_demo_expert_pack_v1", files=subset_rows,
                         payload_files=len(subset_rows), payload_bytes=retained_bytes)
    receipt = dict(schema="leaflab_presenter_staging_v1", ui_files=len(rows), ui_bytes=ui_bytes,
                   retained_files=len(subset_rows), retained_bytes=retained_bytes,
                   source_presenter_manifest_sha256=digest(manifest_raw),
                   source_retained_manifest_sha256=digest(retained_raw), code_files=code_rows,
                   doc_files=doc_rows, no_model_payload=True,
                   scope="Independently verified UI and evidence subset, not full upstream archive custody.")
    payloads = {**ui, **{"retained/" + name: raw for name, raw in retained.items()}}
    payloads["PRESENTER_ASSETS.json"] = encoded(manifest_output)
    payloads["retained/MANIFEST.json"] = encoded(subset_output)
    payloads["STAGING_RECEIPT.json"] = encoded(receipt)
    return payloads, receipt


def stage(review_root, source_root, destination, **limits):
    destination = Path(destination)
    if destination.exists() or destination.is_symlink():
        raise FileExistsError("Refusing to replace an existing private bundle")
    payloads, receipt = prepare(review_root, source_root, **limits)
    destination.mkdir(mode=0o700, parents=False, exist_ok=False)
    for name, raw in payloads.items():
        target = destination / name
        target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with target.open("xb") as stream:
            stream.write(raw)
        target.chmod(0o600)
        if target.read_bytes() != raw:
            raise RuntimeError("New private bundle failed its immediate byte readback")
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--review-root", type=Path, required=True)
    parser.add_argument("--source-root", type=Path, required=True)
    parser.add_argument("--destination", type=Path, required=True)
    parser.add_argument("--doc-root", type=Path)
    parser.add_argument("--check-only", action="store_true")
    args = parser.parse_args()
    payloads, receipt = prepare(args.review_root, args.source_root, doc_root=args.doc_root)
    if not args.check_only:
        incoming = sum(map(len, payloads.values())) + 128 * 1024 * 1024
        guard = Path(__file__).resolve().parents[1] / 'storage_guard.py'
        subprocess.run([sys.executable, str(guard), "--preflight", "--incoming-bytes", str(incoming)], check=True)
        receipt = stage(args.review_root, args.source_root, args.destination, doc_root=args.doc_root)
    print(json.dumps(receipt, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
