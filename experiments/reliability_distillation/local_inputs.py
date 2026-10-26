"""Actual IO/Pillow on generated fixtures only; no scientific asset admission."""
from contextlib import contextmanager
from dataclasses import dataclass
import hashlib
import io
import os
from pathlib import Path
import stat
import warnings

from leaflab.reliability.contracts import ReliabilityError, identifier
from leaflab.reliability import native_contracts as n

KIND = 'native_boundary_fixture'
MAX_BYTES = 16 * 1024 * 1024


@dataclass(frozen=True)
class FixtureReceipt:
    evidence_kind: str
    fixture_id: str
    sample_id: str
    sha256: str
    size_bytes: int

    def __post_init__(self):
        if self.evidence_kind != KIND:
            raise ReliabilityError('fixture evidence required')
        identifier(self.fixture_id)
        identifier(self.sample_id)
        n._hex(self.sha256)
        if type(self.size_bytes) is not int or not 0 < self.size_bytes <= MAX_BYTES:
            raise ReliabilityError('invalid fixture byte count')


@dataclass(frozen=True)
class VerifiedFixture:
    receipt: FixtureReceipt
    payload: bytes


def _identity(s):
    return (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)


def _path_check(path):
    if not isinstance(path, Path) or not path.is_absolute() or '..' in path.parts:
        raise ReliabilityError('absolute nonsymlink fixture path required')
    for part in (*reversed(path.parents), path):
        if stat.S_ISLNK(part.lstat().st_mode):
            raise ReliabilityError('fixture symlink refused')
    s = path.lstat()
    if not stat.S_ISREG(s.st_mode):
        raise ReliabilityError('fixture must be regular')
    return s


@contextmanager
def verified_fixture(path, receipt):
    """Keep the same descriptor alive; revalidate ancestors and leaf after callbacks."""
    if type(receipt) is not FixtureReceipt:
        raise ReliabilityError('typed fixture receipt required')
    fd = None
    try:
        before = _path_check(path)
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
        opened = os.fstat(fd)
        if _identity(before) != _identity(opened) or not stat.S_ISREG(opened.st_mode):
            raise ReliabilityError('fixture identity changed')
        data = bytearray()
        while len(data) <= receipt.size_bytes:
            chunk = os.read(fd, min(65536, receipt.size_bytes + 1 - len(data)))
            if not chunk:
                break
            data.extend(chunk)
        payload = bytes(data)
        if len(payload) != receipt.size_bytes or hashlib.sha256(payload).hexdigest() != receipt.sha256:
            raise ReliabilityError('fixture digest or size mismatch')
        if _identity(os.fstat(fd)) != _identity(opened):
            raise ReliabilityError('fixture changed during read')
        yield VerifiedFixture(receipt, payload)
        if (_identity(_path_check(path)) != _identity(opened)
                or _identity(os.fstat(fd)) != _identity(opened)):
            raise ReliabilityError('fixture changed during operation')
    except OSError:
        raise ReliabilityError('fixture IO unavailable') from None
    finally:
        if fd is not None:
            os.close(fd)


def read_fixture(path, receipt):
    with verified_fixture(path, receipt) as value:
        return value


@dataclass(frozen=True)
class PreparedPixels:
    receipt: FixtureReceipt
    frame: n.PreparedFrame
    rgb: object
    normalized: object
    footprint: tuple
    frame_id: str
    normalization_passes: int = 1
    evidence_kind: str = KIND

    def __post_init__(self):
        import numpy as np
        if (type(self.receipt) is not FixtureReceipt or self.evidence_kind != KIND
                or type(self.normalization_passes) is not int or self.normalization_passes != 1):
            raise ReliabilityError('invalid fixture pixels')
        f = n.decode_frame(n.to_document(self.frame))
        if ((f.sample_id, f.content_sha256) != (self.receipt.sample_id, self.receipt.sha256)
                or n.canonical_digest(n.to_document(f)) != self.frame_id):
            raise ReliabilityError('pixel frame identity mismatch')
        rgb = np.array(self.rgb, copy=True)
        if rgb.shape != (224, 224, 3) or rgb.dtype != np.uint8:
            raise ReliabilityError('invalid unnormalized RGB crop')
        expected = ((rgb.astype(np.float32) / 255 - np.array([.485, .456, .406], dtype=np.float32))
                    / np.array([.229, .224, .225], dtype=np.float32)).transpose(2, 0, 1)
        if not np.array_equal(expected, self.normalized):
            raise ReliabilityError('normalization must derive from RGB once')
        from .specialist import visible_source_footprint
        if self.footprint != visible_source_footprint(f):
            raise ReliabilityError('visible footprint mismatch')
        rgb.setflags(write=False)
        expected.setflags(write=False)
        object.__setattr__(self, 'rgb', rgb)
        object.__setattr__(self, 'normalized', expected)


def decode_fixture(path, receipt, row):
    if (type(row) is not n.RoleRow or type(receipt) is not FixtureReceipt
            or (row.sample_id, row.content_sha256) != (receipt.sample_id, receipt.sha256)):
        raise ReliabilityError('fixture row binding mismatch')
    from PIL import Image, __version__
    import numpy as np
    from .specialist import prepared_frame_metadata, visible_source_footprint
    try:
        with verified_fixture(path, receipt) as value, warnings.catch_warnings():
            warnings.simplefilter('error', Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(value.payload)) as image:
                if (getattr(image, 'n_frames', 1) != 1 or min(image.size) < 1
                        or image.width * image.height > 16_000_000
                        or image.getexif().get(274, 1) != 1):
                    raise ReliabilityError('unsupported fixture image')
                frame = prepared_frame_metadata(row, image.width, image.height,
                                                decoder_version=f'Pillow-{__version__}')
                if frame.resized_width * frame.resized_height > 16_000_000:
                    raise ReliabilityError('fixture resize allocation exceeds limit')
                resized = image.convert('RGB').resize((frame.resized_width, frame.resized_height),
                                                     resample=Image.Resampling.BILINEAR)
                rgb = np.array(resized.crop((frame.crop_left, frame.crop_top,
                                            frame.crop_left + 224, frame.crop_top + 224)))
                normalized = ((rgb.astype(np.float32)/255 - np.array([.485,.456,.406],dtype=np.float32))
                              / np.array([.229,.224,.225],dtype=np.float32)).transpose(2,0,1)
                return PreparedPixels(receipt, frame, rgb, normalized, visible_source_footprint(frame),
                                      n.canonical_digest(n.to_document(frame)))
    except ReliabilityError:
        raise
    except Exception:
        raise ReliabilityError('fixture decode failed') from None
