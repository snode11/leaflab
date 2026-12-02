"""Once-only, <=256KiB presentation source overlay; no asset/model/data copies.

The running workbench's14 declared source files and composition are read-only.
Only the new staged index changes; canonical presenter/Contact roots stay pinned
in place. A partial destination is retained for inspection and never resumed.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path

from leaflab.app import presenter_assets as assets
from leaflab.storage import StorageError
from leaflab.storage.files import read_bytes

MAX_WRITTEN_BYTES = 256 * 1024
ADDITIONS = ("presentation-trail.mjs", "presentation-mode.mjs", "presentation.css")


def write_new_file(path, raw):
    """Exclusive private write with readback; never replace an existing file."""
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC, 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    if read_bytes(path, MAX_WRITTEN_BYTES) != raw:
        raise RuntimeError("A staged source file failed its byte readback")


def stage_presentation_workbench(source_root, composition_path, output_root):
    source_root, composition_path, output_root = map(Path, (source_root, composition_path, output_root))
    if output_root.exists() or output_root.is_symlink():
        raise FileExistsError("Inspect the existing staging attempt; never overwrite or resume it")
    if (not source_root.is_absolute() or not source_root.is_dir()
            or source_root.resolve(strict=True) != source_root):
        raise ValueError("A canonical nonsymlink source root is required")
    if (not output_root.is_absolute() or ".." in output_root.parts
            or output_root.parent.resolve(strict=True) != output_root.parent):
        raise ValueError("A canonical fresh output root with an existing parent is required")
    original_raw = read_bytes(composition_path, 64 * 1024)
    original = assets.read_workbench_manifest(composition_path)
    if Path(original["source_root"]) != source_root:
        raise ValueError("The source root must match the original frozen composition")
    protected = (source_root, Path(original["presenter_root"]), Path(original["contact_root"]))
    if any(output_root.is_relative_to(root) for root in protected):
        raise ValueError("Staging inside a preserved source, presenter or Contact root is forbidden")
    rows = original["source_files"]
    names = [row["path"].removeprefix("demo/") for row in rows]
    declared_additions = set(names).intersection(ADDITIONS)
    if len(set(names) - set(ADDITIONS)) != 14 or declared_additions not in (set(), set(ADDITIONS)):
        raise ValueError("Exactly the original14 declared files plus three new additions are required")
    payloads = {}
    try:
        for name, row in zip(names, rows):
            raw = read_bytes(source_root / name, MAX_WRITTEN_BYTES, expected=row["sha256"])
            if len(raw) != row["bytes"]:
                raise ValueError("A frozen original source size changed")
            payloads[name] = raw
        for name in ADDITIONS:
            if name not in payloads:
                payloads[name] = read_bytes(source_root / name, MAX_WRITTEN_BYTES)
    except StorageError as error:
        raise ValueError("A declared source is missing, unsafe, oversized or drifted") from error
    entry = payloads["index.html"]
    if (entry.count(b'<script type="module" src="app.js"></script>') != 1
            or entry.count(b'src="app.js"') != 1 or entry.count(b"</head>") != 1
            or b"presentation-mode.mjs" in entry or b"presentation.css" in entry):
        raise ValueError("The original index entry/import contract changed")
    payloads["index.html"] = entry.replace(b'src="app.js"', b'src="presentation-mode.mjs"').replace(
        b"</head>", b'<link rel="stylesheet" href="presentation.css">\n</head>')
    staged = dict(original)
    staged.update(source_root=str(output_root / "source"), source_bytes=sum(map(len, payloads.values())),
        source_files=[dict(path="demo/" + name, bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest(),
                           mime=assets.TYPES[Path(name).suffix.lower()][0]) for name, raw in sorted(payloads.items())])
    metadata = (json.dumps(staged, indent=2, ensure_ascii=False, allow_nan=False) + "\n").encode()
    written_bytes = staged["source_bytes"] + len(metadata)
    if written_bytes > MAX_WRITTEN_BYTES:
        raise ValueError("Staged source plus composition metadata exceeds256KiB")
    # Finish input validation before the first write. No directory scan, source
    # rewrite, asset copy or mutation of the original manifest occurs.
    if read_bytes(composition_path, 64 * 1024) != original_raw or assets.read_workbench_manifest(composition_path) != original:
        raise ValueError("The original composition changed during staging preparation")
    output_root.mkdir(mode=0o700, parents=False, exist_ok=False)
    (output_root / "source").mkdir(mode=0o700, exist_ok=False)
    for name, raw in sorted(payloads.items()):
        target = output_root / "source" / name
        target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        write_new_file(target, raw)
    # Publish the usable composition last. Any interrupted attempt stays a
    # private, inspectable partial root; subsequent calls must refuse it.
    destination = output_root / "composition.json"
    write_new_file(destination, metadata)
    if assets.read_workbench_manifest(destination) != staged:
        raise RuntimeError("The staged composition failed its final contract check")
    return dict(composition_path=str(destination), source_files=len(payloads),
                source_bytes=staged["source_bytes"], written_bytes=written_bytes,
                input_composition_sha256=hashlib.sha256(original_raw).hexdigest(),
                composition_sha256=hashlib.sha256(metadata).hexdigest(), native_commands=False)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", type=Path, required=True)
    parser.add_argument("--composition-path", type=Path, required=True)
    parser.add_argument("--output-root", type=Path, required=True)
    args = parser.parse_args(argv)
    result = stage_presentation_workbench(args.source_root, args.composition_path, args.output_root)
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
