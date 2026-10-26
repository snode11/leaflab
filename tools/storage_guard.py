"""Read-only admission; not a quota or a substitute for single-copy storage.

Run before commits and before a size-estimated bulk write. Git metadata is the
staged authority: working files and .gitignore cannot override these checks.
"""
import argparse
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys

MAX_BLOB_BYTES = 5 * 1024**2
MAX_CHANGED_BYTES = 20 * 1024**2
MAX_INDEX_BYTES = 100 * 1024**2
MAX_GIT_BYTES = 1024**3
MAX_STORAGE_ENTRIES = 100_000
MAX_STORAGE_DEPTH = 64
MAX_GIT_OUTPUT = 16 * 1024**2
MIN_FREE_BYTES = 25 * 1024**3

FORBIDDEN_SUFFIXES = (
    ".pt", ".pth", ".safetensors", ".bin", ".gguf", ".npz", ".npy", ".f32",
    ".ggml", ".pt2", ".pkl", ".pickle", ".joblib", ".msgpack", ".h5", ".hdf5",
    ".tflite", ".engine", ".arrow", ".parquet", ".feather",
    ".ckpt", ".onnx", ".tar", ".tgz", ".zip", ".7z", ".rar", ".gz",
    ".bz2", ".xz", ".zst", ".part", ".partial", ".range-recovery-candidate",
    ".pem", ".key", ".p12", ".pfx", ".sqlite", ".sqlite3", ".db-wal", ".db-shm",
)
PRIVATE_DIRECTORIES = {
    ".git", ".codex", ".ssh", ".aws", ".venv", "venv", "env", "node_modules",
    "__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache", "cache", ".cache",
    "checkpoints", "wandb", "htmlcov", ".huggingface",
}
LFS_HEADER = b"version https://git-lfs.github.com/spec/v1"


class GuardError(Exception):
    """Admission refused without mutating the repository."""


def _process(root, args, *, stdin=None):
    env = dict(os.environ, GIT_OPTIONAL_LOCKS="0", GIT_NO_LAZY_FETCH="1",
               GIT_NO_REPLACE_OBJECTS="1")
    return subprocess.Popen(
        ["git", "--no-optional-locks", "-c", "core.fsmonitor=false", "-C", str(root), *args],
        stdin=stdin, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=env,
    )


def _git(root, *args, data=None):
    """Bound metadata output; never echo Git stderr (which may contain secrets)."""
    process = None
    try:
        process = _process(root, args, stdin=subprocess.PIPE if data is not None else None)
        if data is not None:
            # Callers send at most 32 object IDs, below the POSIX pipe minimum.
            process.stdin.write(data)
            process.stdin.close()
        output = process.stdout.read(MAX_GIT_OUTPUT + 1)
        if len(output) > MAX_GIT_OUTPUT:
            raise GuardError("Git metadata inspection output limit exceeded")
        if process.wait(timeout=30) != 0:
            raise GuardError("Git metadata inspection failed")
        return output
    except (OSError, subprocess.SubprocessError) as error:
        raise GuardError("Git metadata inspection failed") from error
    finally:
        if process is not None:
            if process.poll() is None:
                process.kill()
            process.wait()
            process.stdout.close()
            if process.stdin is not None and not process.stdin.closed:
                process.stdin.close()


def _blob_prefix(root, oid, size):
    """Read at most 128 bytes for LFS detection, even for a 5 MiB source blob."""
    process = None
    try:
        process = _process(root, ["cat-file", "blob", oid])
        count = min(size, 128)
        prefix = process.stdout.read(count)
        if len(prefix) != count:
            raise GuardError("Git blob inspection failed")
        if size <= count and process.wait(timeout=30) != 0:
            raise GuardError("Git blob inspection failed")
        return prefix
    except (OSError, subprocess.SubprocessError) as error:
        raise GuardError("Git blob inspection failed") from error
    finally:
        if process is not None:
            if process.poll() is None:
                process.kill()
            process.wait()
            process.stdout.close()


def _forbidden(path):
    parts = path.lower().split("/")
    name = parts[-1]
    directories = parts[:-1]
    # Root model/data stores are artifacts; src/.../models/*.py is source.
    return (parts[0] in {"models", "data", "datasets"}
            or any(p in PRIVATE_DIRECTORIES or p.endswith(("_cache", "-cache"))
                   for p in directories)
            or any((a, b) == ("huggingface", "hub")
                   for a, b in zip(directories, directories[1:]))
            or name == ".env" or name.startswith(".env.") or name == ".coverage"
            or name.endswith(FORBIDDEN_SUFFIXES) or ".tar." in name
            or ".sqlite-" in name or ".sqlite3-" in name)


def _blob_sizes(root, oids):
    sizes = {}
    ordered = sorted(set(oids))
    for start in range(0, len(ordered), 32):
        batch = ordered[start:start + 32]
        output = _git(root, "cat-file", "--batch-check", data=("\n".join(batch) + "\n").encode())
        lines = output.splitlines()
        if len(lines) != len(batch):
            raise GuardError("Git object metadata inspection failed")
        for oid, line in zip(batch, lines):
            fields = line.split()
            if (len(fields) != 3 or fields[0] != oid.encode() or fields[1] != b"blob"
                    or not fields[2].isdigit()):
                raise GuardError("Git object metadata inspection failed")
            sizes[oid] = int(fields[2])
    return sizes


def check_staged(root):
    """Reject forbidden changed paths/pointers and cap changed/full index bytes."""
    entries = _git(root, "ls-files", "--stage", "-z").split(b"\0")
    index = {}
    for entry in filter(None, entries):
        try:
            metadata, raw_path = entry.split(b"\t", 1)
            mode, oid, stage = metadata.split()
        except ValueError as error:
            raise GuardError("Git index metadata inspection failed") from error
        if (mode not in {b"100644", b"100755"} or stage != b"0"
                or re.fullmatch(rb"(?:[0-9a-f]{40}|[0-9a-f]{64})", oid) is None):
            raise GuardError("unsupported staged entry")
        path = os.fsdecode(raw_path)
        if path in index or len(index) >= MAX_STORAGE_ENTRIES:
            raise GuardError("Git index traversal limit or duplicate entry")
        index[path] = oid.decode("ascii")
    changed = set(map(os.fsdecode, filter(None, _git(
        root, "diff", "--cached", "--name-only", "--no-renames", "--diff-filter=ACMRT", "-z", "--",
    ).split(b"\0"))))
    if not changed <= index.keys():
        raise GuardError("Git changed/index metadata disagreement")
    sizes = _blob_sizes(root, index.values())
    if sum(sizes[oid] for oid in index.values()) > MAX_INDEX_BYTES:
        raise GuardError(f"index byte limit exceeded ({MAX_INDEX_BYTES})")
    changed_bytes = 0
    for path in sorted(changed):
        if _forbidden(path):
            raise GuardError(f"forbidden staged path {path!r}")
        oid = index[path]
        size = sizes[oid]
        if size > MAX_BLOB_BYTES:
            raise GuardError(f"changed blob byte limit exceeded ({MAX_BLOB_BYTES}): {path!r}")
        changed_bytes += size
        if changed_bytes > MAX_CHANGED_BYTES:
            raise GuardError(f"changed byte limit exceeded ({MAX_CHANGED_BYTES})")
        if _blob_prefix(root, oid, size).startswith(LFS_HEADER):
            raise GuardError(f"LFS pointer forbidden: {path!r}")


def _storage_bytes(common):
    """Bound descriptor-relative traversal; never follow a symlink or special file."""
    total = 0
    entries = 0
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW

    def visit(descriptor, depth):
        nonlocal total, entries
        if depth > MAX_STORAGE_DEPTH:
            raise GuardError("Git storage traversal depth limit exceeded")
        with os.scandir(descriptor) as children:
            for entry in children:
                entries += 1
                if entries > MAX_STORAGE_ENTRIES:
                    raise GuardError("Git storage traversal entry limit exceeded")
                info = entry.stat(follow_symlinks=False)
                if stat.S_ISLNK(info.st_mode):
                    raise GuardError("Git storage symlink refused")
                if stat.S_ISDIR(info.st_mode):
                    child = os.open(entry.name, flags, dir_fd=descriptor)
                    try:
                        opened = os.fstat(child)
                        if (opened.st_dev, opened.st_ino) != (info.st_dev, info.st_ino):
                            raise GuardError("Git storage inspection identity changed")
                        visit(child, depth + 1)
                    finally:
                        os.close(child)
                elif stat.S_ISREG(info.st_mode):
                    total += info.st_size
                    if total > MAX_GIT_BYTES:
                        raise GuardError(f"Git storage byte limit exceeded ({MAX_GIT_BYTES})")
                else:
                    raise GuardError("Git storage inspection unsupported entry")

    descriptor = None
    try:
        if common.is_symlink():
            raise GuardError("Git storage symlink refused")
        descriptor = os.open(common, flags)
        visit(descriptor, 0)
        return total
    except OSError as error:
        raise GuardError("Git storage inspection failed") from error
    finally:
        if descriptor is not None:
            os.close(descriptor)


def check_preflight(root, incoming_bytes):
    """Check common Git storage and reserve for the caller's known incoming size."""
    if type(incoming_bytes) is not int or not 0 <= incoming_bytes < 2**63:
        raise GuardError("incoming bytes must be a nonnegative 63-bit integer")
    root = Path(root).absolute()
    raw = _git(root, "rev-parse", "--git-common-dir")
    common = Path(os.path.abspath(root / os.fsdecode(raw.removesuffix(b"\n"))))
    _storage_bytes(common)
    required = MIN_FREE_BYTES + 2 * incoming_bytes
    try:
        free = min(shutil.disk_usage(root)[2], shutil.disk_usage(common)[2])
    except OSError as error:
        raise GuardError("free-space inspection failed") from error
    if free < required:
        raise GuardError(f"free bytes {free}; required at least {required}")


def _incoming(value):
    if re.fullmatch(r"[0-9]{1,19}", value) is None or int(value) >= 2**63:
        raise argparse.ArgumentTypeError("expected a nonnegative 63-bit integer")
    return int(value)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--staged", action="store_true", help="inspect index blobs, not working files")
    parser.add_argument("--preflight", action="store_true", help="check Git/disk budgets")
    parser.add_argument("--incoming-bytes", type=_incoming, default=None,
                        help="known expected payload; caller must not treat unknown size as zero")
    args = parser.parse_args(argv)
    if not (args.staged or args.preflight):
        parser.error("choose --staged and/or --preflight")
    if args.incoming_bytes is not None and not args.preflight:
        parser.error("--incoming-bytes requires --preflight")
    try:
        root = Path.cwd()
        if args.staged:
            check_staged(root)
        if args.preflight:
            check_preflight(root, 0 if args.incoming_bytes is None else args.incoming_bytes)
    except GuardError as error:
        print(f"storage guard: REFUSED: {error}", file=sys.stderr)
        return 1
    print("storage guard: requested checks passed (no files changed)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
