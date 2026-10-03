"""Small no-follow local-file helpers; no user-selected executable content."""
import hashlib
import os
from pathlib import Path
import stat
import uuid

from .errors import require


def safe_path(path):
    path = Path(path)
    require(path.is_absolute() and '..' not in path.parts, 'An absolute local path is required.')
    current = Path(path.anchor)
    for component in path.parts[1:]:
        current /= component
        try:
            info = current.lstat()
        except FileNotFoundError:
            continue
        require(not stat.S_ISLNK(info.st_mode), 'Symbolic links are not allowed.', 'unsafe_path')
    return path


def directory(path, create=False):
    path = safe_path(path)
    if create:
        path.mkdir(mode=0o700, parents=True, exist_ok=True)
    info = path.lstat()
    require(stat.S_ISDIR(info.st_mode) and info.st_uid == os.getuid()
            and stat.S_IMODE(info.st_mode) == 0o700,
            'Workspace directories must be private and locally owned.', 'unsafe_path')
    return path


def regular(path):
    path = safe_path(path)
    info = path.lstat()
    require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and info.st_uid == os.getuid(),
            'An owned regular file is required.', 'unsafe_path')
    return info


def identity(info):
    return (info.st_dev, info.st_ino, info.st_mode, info.st_nlink, info.st_size,
            info.st_mtime_ns, info.st_ctime_ns)


def read_bytes(path, limit, expected=None):
    before = regular(path)
    require(before.st_size <= limit, 'Stored content exceeds the allowed size.', 'size_limit')
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as stream:
        require(identity(before) == identity(os.fstat(stream.fileno())), 'Stored content changed.', 'integrity')
        data = stream.read(limit + 1)
        require(len(data) == before.st_size and identity(before) == identity(os.fstat(stream.fileno()))
                == identity(regular(path)), 'Stored content changed.', 'integrity')
    require(expected is None or hashlib.sha256(data).hexdigest() == expected,
            'Stored content failed its integrity check.', 'integrity')
    return data


def sync_directory(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def write_blob(path, data):
    """Return whether this call created content; existing bytes must match exactly."""
    directory(path.parent)
    if path.exists() or path.is_symlink():
        require(read_bytes(path, len(data)) == data, 'Existing content conflicts.', 'integrity')
        return False
    temporary = path.parent / ('.pending-' + uuid.uuid4().hex)
    fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        with os.fdopen(fd, 'wb') as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        publish_file(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)
    return True


def publish_file(temporary, final):
    """No-overwrite link publication with exact-owned-inode rollback on failure."""
    before = regular(temporary)
    linked = False
    try:
        os.link(temporary,final,follow_symlinks=False)
        linked = True
        temporary.unlink()
        sync_directory(final.parent)
    except BaseException as primary:
        if linked:
            try:
                current = final.lstat()
                if (current.st_dev,current.st_ino) == (before.st_dev,before.st_ino):
                    final.unlink()
                    sync_directory(final.parent)
            except OSError:
                primary.add_note('Publication rollback could not be durably confirmed.')
        raise


def used_bytes(root):
    total = 0
    for parent, dirs, files in os.walk(root, followlinks=False):
        for name in dirs:
            directory(Path(parent) / name)
        for name in files:
            path = Path(parent) / name
            # SQLite may remove a WAL/SHM between entries while a job commits.
            try:
                total += regular(path).st_size
            except FileNotFoundError:
                if not name.endswith(('-wal', '-shm')):
                    raise
    return total
