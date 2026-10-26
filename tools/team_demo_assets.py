"""Install only the hash-pinned private saved-demo sidecar; never models or jobs."""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import subprocess
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
MAX_FILE = 8 * 1024**2
MAX_TOTAL = 64 * 1024**2
MAX_ARCHIVE = MAX_TOTAL + 1024**2
RAW_APP_ASSETS = {
    'apps/contact/src/walk/data/retained-flowers.txt',
    'apps/contact/src/walk/data/retained-tomato.txt',
}


class AssetError(ValueError):
    pass


def require(value, message):
    if not value:
        raise AssetError(message)


def relative_name(value):
    require(type(value) is str and len(value) <= 500 and not re.search(r'[\\\x00-\x1f:]', value), 'Unsafe evidence path')
    path = PurePosixPath(value)
    require(not path.is_absolute() and value == str(path) and all(p not in ('.', '..', '') for p in path.parts), 'Unsafe evidence path')
    require(path.suffix.lower() in {'.json', '.jsonl', '.csv', '.jpg', '.png', '.txt'}, 'Unsupported evidence type')
    require(value in RAW_APP_ASSETS or path.parts[0] == 'outputs'
            or value.startswith('submission/fyp_image_comparison/data/'), 'Evidence cannot replace application source')
    require(not any(p.startswith('.') or p in {'models', 'checkpoints', 'cache', 'node_modules'} for p in path.parts), 'Private state/cache is not demo evidence')
    return value


def validate_descriptor(value):
    require(type(value) is dict and set(value) == {'schema', 'release', 'notice', 'archive', 'files'}, 'Invalid evidence descriptor')
    require(value['schema'] == 'leaflab_team_demo_assets_v1' and type(value['release']) is str
            and type(value['notice']) is str, 'Invalid evidence descriptor')
    archive = value['archive']
    require(type(archive) is dict and set(archive) == {'name', 'bytes', 'sha256'}, 'Invalid archive identity')
    require(type(archive['name']) is str and re.fullmatch(r'[A-Za-z0-9_.-]+\.zip', archive['name']) is not None, 'Invalid archive name')
    require(type(archive['bytes']) is int and 0 < archive['bytes'] <= MAX_ARCHIVE, 'Archive bound exceeded')
    require(type(archive['sha256']) is str and re.fullmatch('[a-f0-9]{64}', archive['sha256']) is not None, 'Invalid archive digest')
    rows = value['files']
    require(type(rows) is list and 1 <= len(rows) <= 128, 'Evidence member bound exceeded')
    names = set(); total = 0
    for row in rows:
        require(type(row) is dict and set(row) == {'path', 'bytes', 'sha256'}, 'Invalid evidence entry')
        name = relative_name(row['path'])
        require(name not in names, 'Duplicate evidence path'); names.add(name)
        require(type(row['bytes']) is int and 0 <= row['bytes'] <= MAX_FILE, 'Evidence file bound exceeded')
        require(type(row['sha256']) is str and re.fullmatch('[a-f0-9]{64}', row['sha256']) is not None, 'Invalid evidence digest')
        total += row['bytes']
    require(0 < total <= MAX_TOTAL, 'Evidence total bound exceeded')
    return rows, total


def safe_path(root, name):
    path = root
    require(not path.is_symlink() and path.is_dir(), 'Evidence target must be an existing real checkout')
    parts = PurePosixPath(name).parts
    for i, part in enumerate(parts):
        path = path / part
        if path.exists() or path.is_symlink():
            mode = path.lstat().st_mode
            require(stat.S_ISDIR(mode) if i < len(parts) - 1 else stat.S_ISREG(mode), 'Symlink/nonregular evidence target refused')
    return path


def exact_bytes(path, size, digest, limit=MAX_FILE):
    try:
        before = path.lstat()
        require(stat.S_ISREG(before.st_mode) and before.st_size == size and size <= limit, 'Evidence size/type mismatch')
        fd = os.open(path, os.O_RDONLY | getattr(os, 'O_NOFOLLOW', 0) | getattr(os, 'O_NONBLOCK', 0))
        with os.fdopen(fd, 'rb') as stream:
            opened = os.fstat(stream.fileno())
            require((before.st_dev, before.st_ino, before.st_size) == (opened.st_dev, opened.st_ino, opened.st_size), 'Evidence changed while opening')
            raw = stream.read(limit + 1)
            after = os.fstat(stream.fileno())
        require((opened.st_dev, opened.st_ino, opened.st_size, opened.st_mtime_ns) ==
                (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns), 'Evidence changed while reading')
        require(len(raw) == size and hashlib.sha256(raw).hexdigest() == digest, 'Evidence hash mismatch')
        return raw
    except OSError as error:
        raise AssetError('Evidence missing or unreadable; no substitute used') from error


def storage_admission(root, incoming):
    guard = root / 'tools/storage_guard.py'
    require(guard.is_file(), 'Checkout storage guard is missing')
    result = subprocess.run([sys.executable, str(guard), '--preflight', '--incoming-bytes', str(incoming)],
                            cwd=root, text=True, capture_output=True)
    require(result.returncode == 0, 'Storage admission refused; resolve reserve/Git storage before installing')


def verify_files(root, descriptor):
    rows, total = validate_descriptor(descriptor)
    root = Path(root).absolute()
    for row in rows:
        exact_bytes(safe_path(root, row['path']), row['bytes'], row['sha256'])
    return dict(verified=len(rows), payload_bytes=total)


def install_package(root, archive_path, descriptor, *, admit=storage_admission):
    rows, total = validate_descriptor(descriptor)
    root, archive_path = Path(root).absolute(), Path(archive_path).absolute()
    expected = descriptor['archive']
    require(archive_path.name == expected['name'], 'Choose the named private evidence archive')
    exact_bytes(archive_path, expected['bytes'], expected['sha256'], MAX_ARCHIVE)
    payloads = {}; existing = set()
    try:
        with zipfile.ZipFile(archive_path) as package:
            infos = package.infolist()
            require(len(infos) == len(rows) and {i.filename for i in infos} == {r['path'] for r in rows}, 'Unlisted/duplicate archive member')
            indexed = {r['path']: r for r in rows}
            for info in infos:
                mode = info.external_attr >> 16
                require(not info.is_dir() and stat.S_IFMT(mode) in (0, stat.S_IFREG)
                        and not info.flag_bits & 1 and info.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED), 'Unsafe archive member')
                row = indexed[info.filename]
                require(info.file_size == row['bytes'], 'Archive member size mismatch')
                raw = package.read(info)
                require(len(raw) == row['bytes'] and hashlib.sha256(raw).hexdigest() == row['sha256'], 'Archive member hash mismatch')
                payloads[info.filename] = raw
                target = safe_path(root, info.filename)
                if target.exists():
                    exact_bytes(target, row['bytes'], row['sha256']); existing.add(info.filename)
    except (OSError, zipfile.BadZipFile, RuntimeError) as error:
        raise AssetError('Evidence archive is unreadable/corrupt; no substitute used') from error
    incoming = sum(row['bytes'] for row in rows if row['path'] not in existing)
    admit(root, incoming + max(row['bytes'] for row in rows))
    installed = 0
    for row in rows:
        if row['path'] in existing:
            continue
        target = safe_path(root, row['path'])
        target.parent.mkdir(parents=True, exist_ok=True)
        safe_path(root, row['path'])
        fd, temporary = tempfile.mkstemp(prefix='.team-evidence-', dir=target.parent)
        try:
            with os.fdopen(fd, 'wb') as stream:
                stream.write(payloads[row['path']]); stream.flush(); os.fsync(stream.fileno())
            safe_path(root, row['path'])
            os.link(temporary, target)  # Exclusive publication: never replace a user file.
            installed += 1
        except OSError as error:
            raise AssetError('Evidence write refused; verified prior files remain, no conflict overwritten') from error
        finally:
            os.unlink(temporary)
    verify_files(root, descriptor)
    return dict(installed=installed, verified_existing=len(existing), payload_bytes=total)


def read_descriptor(path):
    def pairs(items):
        result = {}
        for key, value in items:
            require(key not in result, 'Duplicate descriptor field'); result[key] = value
        return result
    path = Path(path)
    require(path.is_file() and not path.is_symlink() and path.stat().st_size <= 1024**2, 'Descriptor missing/oversized')
    value = json.loads(path.read_bytes(), object_pairs_hook=pairs,
                       parse_constant=lambda _: (_ for _ in ()).throw(AssetError('Nonfinite descriptor')))
    validate_descriptor(value)
    return value


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=ROOT)
    parser.add_argument('--descriptor', type=Path, default=ROOT / 'docs/team_demo_assets.json')
    sub = parser.add_subparsers(dest='action', required=True)
    sub.add_parser('verify')
    install = sub.add_parser('install'); install.add_argument('archive', type=Path)
    args = parser.parse_args(argv)
    try:
        descriptor = read_descriptor(args.descriptor)
        result = verify_files(args.root, descriptor) if args.action == 'verify' else install_package(args.root, args.archive, descriptor)
        print(json.dumps(result, sort_keys=True)); return 0
    except (AssetError, OSError, ValueError) as error:
        print('Saved-demo evidence unavailable: ' + str(error), file=sys.stderr); return 1


if __name__ == '__main__':
    raise SystemExit(main())
