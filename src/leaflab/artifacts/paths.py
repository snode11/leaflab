from contextlib import contextmanager
import os
from pathlib import Path
import stat

from .catalog import CatalogError, Location, MAX_BYTES, location, parse_catalog, require

@contextmanager
def parent_entry(roots, loc):
    loc = location({"root": loc.root, "relative": loc.relative})
    require(loc.root in roots, "unknown root")
    root = roots[loc.root]
    require(isinstance(root, Path) and root.is_absolute() and ".." not in root.parts,
            "root must be an explicit absolute Path")
    require(hasattr(os, "O_NOFOLLOW") and hasattr(os, "O_DIRECTORY")
            and os.open in os.supports_dir_fd and os.stat in os.supports_dir_fd,
            "descriptor-safe local filesystem required")
    fd = None
    try:
        flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
        fd = os.open(root.anchor, flags)
        parts = root.parts[1:] + tuple(loc.relative.split("/"))
        for part in parts[:-1]:
            next_fd = os.open(part, flags, dir_fd=fd)
            os.close(fd)
            fd = next_fd
        yield fd, parts[-1]
    finally:
        if fd is not None:
            os.close(fd)

def locate(roots, loc: Location) -> str:
    loc = location({"root": loc.root, "relative": loc.relative})
    if loc.root not in roots:
        return "unknown_root"
    try:
        with parent_entry(roots, loc) as (fd, name):
            info = os.stat(name, dir_fd=fd, follow_symlinks=False)
            require(stat.S_ISREG(info.st_mode) or stat.S_ISDIR(info.st_mode), "unsafe asset type")
        return "present"
    except FileNotFoundError:
        return "missing"
    except OSError as exc:
        raise CatalogError("unsafe or inaccessible location") from exc

def read_catalog(roots, loc: Location):
    loc = location({"root": loc.root, "relative": loc.relative})
    require(loc.relative.endswith(".json"), "only explicit JSON catalog reads")
    try:
        with parent_entry(roots, loc) as (parent_fd, name):
            fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=parent_fd)
            try:
                before = os.fstat(fd)
                require(stat.S_ISREG(before.st_mode) and before.st_size <= MAX_BYTES,
                        "catalog must be a bounded regular file")
                chunks, size = [], 0
                while size <= MAX_BYTES:
                    block = os.read(fd, min(65536, MAX_BYTES + 1 - size))
                    if not block:
                        break
                    chunks.append(block)
                    size += len(block)
                after = os.fstat(fd)
                named = os.stat(name, dir_fd=parent_fd, follow_symlinks=False)
                identity = lambda s: (s.st_dev, s.st_ino, s.st_mode, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
                require(identity(before) == identity(after) == identity(named), "catalog changed during read")
                return parse_catalog(b"".join(chunks))
            finally:
                os.close(fd)
    except OSError as exc:
        raise CatalogError("catalog inaccessible or unsafe") from exc
