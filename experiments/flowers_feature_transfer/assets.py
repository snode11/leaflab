"""Portable byte/metadata admission. Never decode images, arrays or checkpoints."""
from collections import Counter
from dataclasses import asdict, dataclass
import hashlib
import json
import math
import os
from pathlib import Path, PurePosixPath
import re
import stat
from typing import Sequence


TASK = 'leaflab_flowers102_view_transfer_v1'
HEAD_SHA256 = 'c979e1ee70ff87a0a2670ce05d5e1a19e41758c3a144adc84818f3fe4e4411ec'
ENCODER_SHA256 = '0b8b82f85de91b424aded121c7e1dcc2b7bc6d0adeea651bf73a13307fad8c73'
INITIALIZER_SHA256 = '047dcff4addef86ea5bc2eff13c9614dc11f47ab1160d0a71a25e7db994f4e1f'
MANIFEST_SHA256 = 'ec4681eacc89d32de1cb068974afbc20ded26d96ae0376f51e0e7ba51ca569de'
VIEW_JOURNAL_SHA256 = 'e38e66174a85a07243c4dd8cdb16625ab44672e4df34a04ccd4274221fb77c44'
VIEW_TARGETS_SHA256 = '64c6b66bc674426064061a418145e45f05f7a78494d9e1484d86b63f51b981e9'
PERMUTATION_SHA256 = '7f6cc0104fb35d73e6fac6124385ab993616e40cc878be762d8f14d4b917a10b'
GLOBAL_JOURNAL_SHA256 = '462a048373e6b8f01538b211a74c374ad9cbeea64480caad4865ef6d73b8c336'
GLOBAL_TARGETS_SHA256 = 'b95bc2be984885361bcb512bf65e57bda285ec5890d8668e726796b45f6b5eb0'


class AssetError(ValueError):
    """Missing, unsafe, changed or incompatible source; no replacement is used."""


def _require(value, message='Asset identity or metadata differs.'):
    if not value:
        raise AssetError(message)


def _sha(value):
    return type(value) is str and re.fullmatch('[0-9a-f]{64}', value) is not None


def _integer(value, minimum=0):
    return type(value) is int and value >= minimum


@dataclass(frozen=True)
class AssetPin:
    path: str
    bytes: int
    sha256: str

    def __post_init__(self):
        _require(type(self.path) is str and bool(self.path) and '\\' not in self.path)
        path = PurePosixPath(self.path)
        _require(bool(path.parts) and not path.is_absolute() and str(path) == self.path
                 and all(part not in ('.', '..') and re.fullmatch('[A-Za-z0-9_.-]+', part)
                         for part in path.parts))
        _require(_integer(self.bytes) and _sha(self.sha256))


@dataclass(frozen=True)
class AssetReceipt:
    files: tuple[AssetPin, ...]

    def __post_init__(self):
        _require(type(self.files) in (tuple, list) and self.files and all(type(pin) is AssetPin for pin in self.files))
        _require(len({pin.path.casefold() for pin in self.files}) == len(self.files))
        object.__setattr__(self, 'files', tuple(sorted(self.files, key=lambda pin: pin.path)))

    @property
    def total_bytes(self):
        return sum(pin.bytes for pin in self.files)

    @property
    def asset_set_sha256(self):
        raw = json.dumps([asdict(pin) for pin in self.files], sort_keys=True,
                         separators=(',', ':')).encode()
        return hashlib.sha256(raw).hexdigest()

    @property
    def native_verified(self):
        return False


def _identity(info):
    return (info.st_dev, info.st_ino, info.st_mode, info.st_size,
            info.st_mtime_ns, info.st_ctime_ns)


def _read_bound(root, pin, *, collect=False):
    """Read one descriptor once, and reject a changed file or path binding."""
    _require(isinstance(root, Path) and root.is_absolute() and type(pin) is AssetPin)
    descriptors, parents = [], []
    try:
        _require(root.resolve(strict=True) == root, 'Asset root must be a real absolute directory.')
        flags = os.O_RDONLY | getattr(os, 'O_CLOEXEC', 0) | getattr(os, 'O_NOFOLLOW', 0)
        directory = os.open(root, flags | getattr(os, 'O_DIRECTORY', 0))
        descriptors.append(directory)
        root_id = (os.fstat(directory).st_dev, os.fstat(directory).st_ino)
        parts = PurePosixPath(pin.path).parts
        for part in parts[:-1]:
            info = os.stat(part, dir_fd=directory, follow_symlinks=False)
            _require(stat.S_ISDIR(info.st_mode), 'Asset parent is not a real directory.')
            child = os.open(part, flags | getattr(os, 'O_DIRECTORY', 0), dir_fd=directory)
            descriptors.append(child)
            _require((info.st_dev, info.st_ino) == (os.fstat(child).st_dev, os.fstat(child).st_ino))
            parents.append((directory, part, info.st_dev, info.st_ino))
            directory = child
        info = os.stat(parts[-1], dir_fd=directory, follow_symlinks=False)
        _require(stat.S_ISREG(info.st_mode) and info.st_size == pin.bytes,
                 'Asset missing, nonregular or wrong-sized.')
        descriptor = os.open(parts[-1], flags, dir_fd=directory)
        descriptors.append(descriptor)
        _require(_identity(os.fstat(descriptor)) == _identity(info))
        digest, chunks, count = hashlib.sha256(), [], 0
        while block := os.read(descriptor, 1024 * 1024):
            count += len(block)
            _require(count <= pin.bytes, 'Asset grew during read.')
            digest.update(block)
            if collect:
                chunks.append(block)
        _require(count == pin.bytes and digest.hexdigest() == pin.sha256, 'Asset SHA-256 differs.')
        _require(_identity(os.fstat(descriptor)) == _identity(info)
                 and _identity(os.stat(parts[-1], dir_fd=directory, follow_symlinks=False)) == _identity(info),
                 'Asset changed during read.')
        for parent, name, device, inode in parents:
            current = os.stat(name, dir_fd=parent, follow_symlinks=False)
            _require(stat.S_ISDIR(current.st_mode) and (current.st_dev, current.st_ino) == (device, inode),
                     'Asset parent was substituted.')
        current_root = root.lstat()
        _require(stat.S_ISDIR(current_root.st_mode) and (current_root.st_dev, current_root.st_ino) == root_id)
        return b''.join(chunks) if collect else None
    except (OSError, RuntimeError) as error:
        raise AssetError('Asset could not be safely read; no fallback.') from error
    finally:
        for descriptor in reversed(descriptors):
            os.close(descriptor)


def authenticate_assets(root: Path, pins: Sequence[AssetPin]) -> AssetReceipt:
    files = tuple(pins)
    _require(bool(files) and all(type(pin) is AssetPin for pin in files))
    _require(len({pin.path.casefold() for pin in files}) == len(files), 'Duplicate asset paths.')
    files = tuple(sorted(files, key=lambda pin: pin.path))
    for pin in files:
        _read_bound(root, pin)
    return AssetReceipt(files)


def _unique_pairs(pairs):
    value = {}
    for key, item in pairs:
        _require(key not in value, 'Duplicate JSON key.')
        value[key] = item
    return value


def _invalid_constant(value):
    raise AssetError('Nonfinite JSON number: ' + value)


def read_json_asset(root: Path, pin: AssetPin) -> dict:
    _require(type(pin) is AssetPin and pin.path.endswith('.json') and pin.bytes <= 16 * 1024 * 1024)
    raw = _read_bound(root, pin, collect=True)
    try:
        value = json.loads(raw.decode('utf-8'), object_pairs_hook=_unique_pairs,
                           parse_constant=_invalid_constant)
    except (UnicodeError, json.JSONDecodeError) as error:
        raise AssetError('Invalid UTF-8 JSON metadata.') from error
    _require(type(value) is dict)
    return value


def read_inventory(inventory_path: Path, *, expected_sha256: str) -> tuple[AssetPin, ...]:
    _require(isinstance(inventory_path, Path) and inventory_path.is_absolute() and _sha(expected_sha256))
    try:
        size = inventory_path.lstat().st_size
    except OSError as error:
        raise AssetError('Inventory is unavailable.') from error
    value = read_json_asset(inventory_path.parent, AssetPin(inventory_path.name, size, expected_sha256))
    _require(set(value) <= {'files', 'task_id'} and type(value.get('files')) is list)
    files = []
    for row in value['files']:
        _require(type(row) is dict and set(row) == {'path', 'bytes', 'sha256'})
        files.append(AssetPin(**row))
    _require(files and len({pin.path.casefold() for pin in files}) == len(files), 'Duplicate inventory path.')
    return tuple(sorted(files, key=lambda pin: pin.path))


@dataclass(frozen=True)
class TargetMetadata:
    train_ids: tuple[int, ...]
    validation_ids: tuple[int, ...]
    validation_labels: tuple[tuple[int, int], ...]
    shard_hashes: tuple[tuple[str, str], ...]

    def __post_init__(self):
        for field in ('train_ids', 'validation_ids', 'validation_labels', 'shard_hashes'):
            _require(type(getattr(self, field)) in (tuple, list))
        for field in ('train_ids', 'validation_ids'):
            values = tuple(getattr(self, field))
            _require(len(values) == 1020 and all(type(i) is int and 1 <= i <= 8189 for i in values)
                     and list(values) == sorted(set(values)))
            object.__setattr__(self, field, values)
        _require(not set(self.train_ids) & set(self.validation_ids))
        for field in ('validation_labels', 'shard_hashes'):
            values = getattr(self, field)
            _require(len(values) == 1020 and all(type(pair) in (tuple, list) and len(pair) == 2 for pair in values))
            object.__setattr__(self, field, tuple(tuple(pair) for pair in values))
        _require(tuple(pair[0] for pair in self.validation_labels) == self.validation_ids
                 and all(type(i) is int and type(label) is int and 0 <= label < 102
                         for i, label in self.validation_labels)
                 and Counter(label for _, label in self.validation_labels) == Counter({i: 10 for i in range(102)}))
        _require(all(type(path) is str and path == f'{image_id:05d}.npz' and _sha(digest)
                     for image_id, (path, digest) in zip(self.train_ids, self.shard_hashes)))

    @property
    def native_verified(self):
        return False


def _geometry(width, height):
    return [[0, 0, width, height]] + [
        [math.floor(x * width), math.floor(y * height),
         math.ceil((x + .5) * width), math.ceil((y + .5) * height)]
        for y in (0, .25, .5) for x in (0, .25, .5)]


def validate_target_metadata(manifest: dict, journal: dict, view_receipt: dict,
                             global_receipt: dict) -> TargetMetadata:
    """Semantic train-only checks after separate opaque-byte authentication."""
    try:
        _require(all(type(value) is dict for value in (manifest, journal, view_receipt, global_receipt)))
        _require(manifest['task_id'] == 'leaflab_flowers102_baseline_v1'
                 and type(manifest['num_classes']) is int and manifest['num_classes'] == 102
                 and type(manifest['rows']) is list and len(manifest['rows']) == 2040)
        rows = manifest['rows']
        for row in rows:
            _require(type(row) is dict and _integer(row['image_id'], 1) and row['image_id'] <= 8189
                     and _integer(row['label']) and row['label'] < 102 and row['split'] in ('train', 'val')
                     and row['path'] == f"jpg/image_{row['image_id']:05d}.jpg"
                     and _sha(row['sha256']) and _sha(row['rgb_sha256']) and _integer(row['bytes'], 1)
                     and _integer(row['width'], 1) and _integer(row['height'], 1)
                     and type(row['orientation']) is int and 1 <= row['orientation'] <= 8)
        _require(len({row['image_id'] for row in rows}) == 2040)
        train = [row for row in rows if row['split'] == 'train']
        validation = [row for row in rows if row['split'] == 'val']
        for subset in (train, validation):
            _require(len(subset) == 1020 and Counter(row['label'] for row in subset) == Counter({i: 10 for i in range(102)}))
            _require([r['image_id'] for r in subset] == sorted(r['image_id'] for r in subset))
        _require(journal['task_id'] == TASK and journal['complete'] is True
                 and journal['head_sha256'] == HEAD_SHA256 and journal['encoder_sha256'] == ENCODER_SHA256
                 and type(journal['rows']) is list and len(journal['rows']) == 1020)
        shards = []
        for row, entry in zip(train, journal['rows']):
            _require(type(entry) is dict and type(entry['image_id']) is int and type(entry['label']) is int
                     and all(entry[key] == row[key] for key in ('image_id', 'label', 'sha256', 'split'))
                     and entry['path'] == f"{row['image_id']:05d}.npz" and _sha(entry['payload_sha256'])
                     and type(entry['view_indices']) is list and all(type(i) is int for i in entry['view_indices'])
                     and entry['view_indices'] == list(range(10))
                     and type(entry['input_tensor_sha256']) is list and len(entry['input_tensor_sha256']) == 10
                     and all(_sha(value) for value in entry['input_tensor_sha256']))
            meta = entry['geometry']
            width, height = row['width'], row['height']
            if row['orientation'] in (5, 6, 7, 8):
                width, height = height, width
            _require(type(meta) is dict and type(meta['oriented_size']) is list
                     and all(type(i) is int for i in meta['oriented_size'])
                     and type(meta['bounds']) is list and len(meta['bounds']) == 10
                     and all(type(bounds) is list and len(bounds) == 4
                             and all(type(i) is int for i in bounds) for bounds in meta['bounds'])
                     and meta['oriented_size'] == [width, height] and meta['bounds'] == _geometry(width, height)
                     and type(meta['size']) is int and meta['size'] == 448
                     and meta['recipe'] == 'EXIF_RGB_original_crop_direct_bilinear_square_ImageNet_no_second_crop')
            shards.append((entry['path'], entry['payload_sha256']))
        expected_view = dict(task_id=TASK, images=1020, views=10200, validation_views=0, test_views=0,
                             head_sha256=HEAD_SHA256, encoder_sha256=ENCODER_SHA256,
                             journal_sha256=VIEW_JOURNAL_SHA256, targets_sha256=VIEW_TARGETS_SHA256,
                             permutation_sha256=PERMUTATION_SHA256)
        _require(view_receipt == expected_view
                 and all(type(view_receipt[key]) is int for key in ('images', 'views', 'validation_views', 'test_views')))
        _require(type(global_receipt['classes']) is int and global_receipt['classes'] == 102
                 and type(global_receipt['count']) is int and global_receipt['count'] == 1020
                 and global_receipt['split'] == 'train' and type(global_receipt['image_ids']) is list
                 and all(type(i) is int for i in global_receipt['image_ids'])
                 and global_receipt['image_ids'] == [r['image_id'] for r in train]
                 and global_receipt['head_sha256'] == HEAD_SHA256
                 and global_receipt['journal_sha256'] == GLOBAL_JOURNAL_SHA256
                 and global_receipt['targets_sha256'] == GLOBAL_TARGETS_SHA256
                 and type(global_receipt['validation_target_count']) is int and global_receipt['validation_target_count'] == 0
                 and global_receipt['teacher_encoder_loaded'] is False
                 and global_receipt['reconstruction_readback'] == 'numpy_vs_torch_float64_rtol_atol_1e-10')
        return TargetMetadata(tuple(r['image_id'] for r in train), tuple(r['image_id'] for r in validation),
                              tuple((r['image_id'], r['label']) for r in validation), tuple(shards))
    except (KeyError, TypeError, IndexError, OverflowError) as error:
        raise AssetError('Incomplete or malformed target metadata.') from error
