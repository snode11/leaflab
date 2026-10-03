"""Original OpenCLIP admission, without asset copies or imports of ML packages."""
from contextlib import contextmanager
import hashlib
from importlib import metadata
import json
import os
from pathlib import Path
import stat

from leaflab.inference.contracts import ConfigurationError

CHECKPOINT = 'outputs/ubuntu_assets/fyp_release_cc85877/fyp_image_comparison/models/openclip/open_clip_pytorch_model.bin'
CHECKPOINT_SHA256 = '1bd3c7172de5b207ceac554f5ab5266166f3b9baccc9af5989bc801016d080ad'
CHECKPOINT_BYTES = 605219813
MODEL_CONFIG = dict(embed_dim=512,
    vision_cfg=dict(image_size=224,layers=12,width=768,patch_size=32),
    text_cfg=dict(context_length=77,vocab_size=49408,width=512,heads=8,layers=12))


def _regular(path, expected_bytes=None):
    if not isinstance(path,Path) or not path.is_absolute() or path.resolve()!=path:
        raise ConfigurationError('An absolute original asset path is required.')
    s=path.lstat()
    if not stat.S_ISREG(s.st_mode) or s.st_nlink!=1 or (expected_bytes is not None and s.st_size!=expected_bytes):
        raise ConfigurationError('Original asset type or size differs.')
    return s


def _stamp(s):
    return s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns


@contextmanager
def verified_checkpoint(path, expected_sha256, expected_bytes):
    """Hash once, then deserialize from the same open descriptor; no staging copy."""
    before=_regular(path,expected_bytes)
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC)
    with os.fdopen(fd,'rb') as stream:
        if _stamp(os.fstat(stream.fileno()))!=_stamp(before):
            raise ConfigurationError('Checkpoint changed while opening.')
        digest=hashlib.sha256()
        while chunk:=stream.read(2**20):digest.update(chunk)
        if digest.hexdigest()!=expected_sha256 or _stamp(os.fstat(stream.fileno()))!=_stamp(before):
            raise ConfigurationError('Original checkpoint identity differs.')
        stream.seek(0)
        yield stream
        if (_stamp(os.fstat(stream.fileno()))!=_stamp(before)
                or _stamp(_regular(path,expected_bytes))!=_stamp(before)):
            raise ConfigurationError('Checkpoint changed during loading.')


def _files(legacy_root):
    root=Path(legacy_root)
    if not root.is_absolute() or root.resolve()!=root or not root.is_dir():
        raise ConfigurationError('A trusted absolute real legacy root is required.')
    checkpoint=root/CHECKPOINT
    _regular(checkpoint,CHECKPOINT_BYTES)
    distribution=metadata.distribution('open-clip-torch')
    if distribution.version!='3.3.0':
        raise ConfigurationError('The admitted OpenCLIP 3.3.0 runtime is required.')
    config=Path(distribution.locate_file('open_clip/model_configs/ViT-B-32.json'))
    bpe=Path(distribution.locate_file('open_clip/bpe_simple_vocab_16e6.txt.gz'))
    _regular(config);_regular(bpe)
    for name in ('torch','torchvision','Pillow','numpy','ftfy','regex','timm'):
        metadata.version(name)
    return checkpoint,config,bpe


def admit_assets(legacy_root):
    """Read small local config/tokenizer files; checkpoint verification is deferred to load."""
    checkpoint,config,bpe=_files(legacy_root)
    if config.stat().st_size>16384 or not 0<bpe.stat().st_size<2*2**20:
        raise ConfigurationError('Local tokenizer/config bounds differ.')
    raw=config.read_bytes()
    if json.loads(raw)!=MODEL_CONFIG:
        raise ConfigurationError('The built-in ViT-B-32 configuration differs.')
    return dict(checkpoint=checkpoint,checkpoint_sha256=CHECKPOINT_SHA256,
        checkpoint_bytes=CHECKPOINT_BYTES,config_sha256=hashlib.sha256(raw).hexdigest(),
        bpe_sha256=hashlib.sha256(bpe.read_bytes()).hexdigest())


def presence(legacy_root):
    try:
        _files(legacy_root)
        return True
    except (OSError,ValueError,RuntimeError,metadata.PackageNotFoundError):
        return False
