"""Pinned original author source + descriptor-read local state; never downloads."""
import hashlib
import importlib
import io
import json
import os
from pathlib import Path
import re
import stat
import sys
import threading

SOURCE_REVISION = '7764ea0f912e53c92e82eb78a2a1631e92725fc8'
# Main's one official download, independently recorded in the acquisition receipt.
ENCODER_SHA256 = 'b938bf1bc15cd2ec0feacfe3a1bb553fe8ea9ca46a7e1d8d00217f29aef60cd9'
ENCODER_BYTES = 88_283_115
SOURCE_FILES = ('LICENSE', 'dinov2/__init__.py', 'dinov2/models/__init__.py',
                'dinov2/models/vision_transformer.py') + tuple(
    f'dinov2/layers/{name}.py' for name in
    ('__init__', 'dino_head', 'layer_scale', 'mlp', 'patch_embed', 'swiglu_ffn',
     'block', 'attention', 'drop_path'))
_IMPORT_LOCK = threading.RLock()


def json_bytes(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def digest(value):
    return hashlib.sha256(json_bytes(value)).hexdigest()


def valid_sha(value):
    return isinstance(value, str) and re.fullmatch('[0-9a-f]{64}', value) is not None


def local_path(value):
    path = Path(value)
    if not path.is_absolute() or path.resolve() != path or path.is_symlink():
        raise ValueError('absolute real nonsymlink path required')
    return path


def read_bytes(path, *, maximum=128 * 2**20):
    """Validate/read the same regular-file descriptor, with an explicit bound."""
    try:
        path = local_path(path)
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
        with os.fdopen(fd, 'rb') as stream:
            before = os.fstat(stream.fileno())
            if not stat.S_ISREG(before.st_mode) or before.st_size > maximum:
                raise ValueError('bounded regular file required')
            data = stream.read(maximum + 1)
            after = os.fstat(stream.fileno())
        if (len(data) > maximum or len(data) != before.st_size or
                (before.st_size, before.st_mtime_ns, before.st_ino) !=
                (after.st_size, after.st_mtime_ns, after.st_ino)):
            raise ValueError('file changed during read')
        return data
    except (OSError, RuntimeError) as exc:
        raise ValueError('local file unavailable or unsafe') from exc


def read_json(path):
    try:
        return json.loads(read_bytes(path, maximum=8 * 2**20))
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise ValueError('valid JSON record required') from exc


def write_new(path, data):
    """Publish a complete new file without replacing an existing artifact."""
    import tempfile
    path = local_path(path)
    fd, temporary = tempfile.mkstemp(prefix='.pending-', dir=path.parent)
    try:
        with os.fdopen(fd, 'wb') as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.link(temporary, path)
        directory = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
        try: os.fsync(directory)
        finally: os.close(directory)
    finally:
        os.unlink(temporary)


def _admit(admission_path):
    record = read_json(admission_path)
    if (not isinstance(record, dict) or record.get('schema_version') != 1
            or record.get('architecture') != 'dinov2_vits14'
            or record.get('source_revision') != SOURCE_REVISION
            or record.get('license') != 'Apache-2.0'
            or record.get('weights_sha256') != ENCODER_SHA256
            or type(record.get('weights_bytes')) is not int or record['weights_bytes'] != ENCODER_BYTES
            or not isinstance(record.get('source_root'), str)
            or not isinstance(record.get('weights_path'), str)):
        raise ValueError('pinned DINOv2 admission required')
    source = local_path(record['source_root'])
    files = record.get('source_files')
    if (not isinstance(files, dict) or not set(SOURCE_FILES) <= files.keys()
            or set(files) - set(SOURCE_FILES) - {'MODEL_CARD.md'}):
        raise ValueError('complete fixed author source closure required')
    for name, sha in files.items():
        if not valid_sha(sha) or hashlib.sha256(read_bytes(source / name)).hexdigest() != sha:
            raise ValueError('author source integrity mismatch')
    data = read_bytes(record['weights_path'])
    if len(data) != record['weights_bytes'] or hashlib.sha256(data).hexdigest() != record['weights_sha256']:
        raise ValueError('encoder weight integrity mismatch')
    identity = {k: record[k] for k in ('schema_version', 'architecture', 'source_revision',
                                      'source_files', 'weights_sha256', 'weights_bytes', 'license')}
    identity['implementation'] = 'author_vit_small_cpu_sdpa_v1'
    return source, data, identity


def _author_model(source, source_files):
    # Author modules use absolute dinov2 imports. Refuse a foreign preloaded
    # namespace instead of shadowing/replacing another application's modules.
    for name, module in list(sys.modules.items()):
        if name == 'dinov2' or name.startswith('dinov2.'):
            path = Path(getattr(module, '__file__', ''))
            try: relative = str(path.relative_to(source))
            except ValueError as exc: raise ValueError('foreign dinov2 namespace loaded') from exc
            if relative not in source_files:
                raise ValueError('unadmitted dinov2 module loaded')
    old_disabled = os.environ.get('XFORMERS_DISABLED')
    old_bytecode = sys.dont_write_bytecode
    os.environ['XFORMERS_DISABLED'] = '1'
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(source))
    try:
        vits = importlib.import_module('dinov2.models.vision_transformer')
        for name in ('attention', 'block'):
            importlib.import_module(f'dinov2.layers.{name}').XFORMERS_AVAILABLE = False
        # Verify imported files as well: existing unverified bytecode/source is
        # not an alternate producer. A fresh author snapshot is required.
        for name, module in list(sys.modules.items()):
            if name == 'dinov2' or name.startswith('dinov2.'):
                path = Path(module.__file__)
                relative = str(path.relative_to(source))
                if (relative not in source_files or
                        hashlib.sha256(read_bytes(path)).hexdigest() != source_files[relative]):
                    raise ValueError('imported author source mismatch')
        return vits.vit_small(img_size=518, patch_size=14, init_values=1.0,
                              ffn_layer='mlp', block_chunks=0, num_register_tokens=0,
                              interpolate_antialias=False, interpolate_offset=0.1)
    finally:
        sys.path.remove(str(source))
        sys.dont_write_bytecode = old_bytecode
        if old_disabled is None: os.environ.pop('XFORMERS_DISABLED', None)
        else: os.environ['XFORMERS_DISABLED'] = old_disabled


def load_encoder(admission_path):
    """Return (frozen CPU FP32 author encoder, path-free identity)."""
    source, data, identity = _admit(admission_path)
    import torch
    with _IMPORT_LOCK, torch.random.fork_rng(devices=[]):
        model = _author_model(source, identity['source_files'])
        try:
            state = torch.load(io.BytesIO(data), map_location='cpu', weights_only=True)
            model.load_state_dict(state, strict=True)
        except Exception as exc:
            raise ValueError('invalid encoder state') from exc
        model = model.cpu().float().eval().requires_grad_(False)
        if any(not torch.isfinite(p).all() for p in model.parameters()):
            raise ValueError('nonfinite encoder state')
        return model, identity
