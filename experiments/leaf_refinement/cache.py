"""Immutable per-image FP32 tokens, bound to bytes/encoder/recipe, not labels."""
import copy
import hashlib
import io

from .assets import digest, local_path, read_bytes, valid_sha, write_new
from .model import validate_tokens


class FeatureCache:
    def __init__(self, root, identity):
        self.root = local_path(root)
        if (not isinstance(identity, dict) or identity.get('schema_version') != 1
                or not isinstance(identity.get('encoder_identity'), dict)
                or not isinstance(identity.get('preprocess_identity'), dict)):
            raise ValueError('encoder and preprocessing identity required')
        self._identity = copy.deepcopy(identity)
        self.identity_sha256 = digest(identity)

    @property
    def identity(self):
        return copy.deepcopy(self._identity)

    def _key(self, record):
        if (not isinstance(record.get('image_id'), str) or not record['image_id']
                or not valid_sha(record.get('image_sha256'))):
            raise ValueError('image ID and full image SHA required')
        return dict(image_id=record['image_id'], image_sha256=record['image_sha256'],
                    feature_identity_sha256=self.identity_sha256)

    def get(self, record):
        import torch
        key = self._key(record)
        raw = read_bytes(self.root / (digest(key) + '.features'), maximum=2 * 2**20)
        checksum, separator, payload = raw.partition(b'\n')
        if separator != b'\n' or checksum.decode('ascii', errors='replace') != hashlib.sha256(payload).hexdigest():
            raise ValueError('feature cache integrity mismatch')
        try:
            value = torch.load(io.BytesIO(payload), map_location='cpu', weights_only=True)
            if value['key'] != key: raise ValueError('cache identity mismatch')
            cls, patches = value['cls'], value['patches']
            validate_tokens(cls[None], patches[None])
        except Exception as exc:
            raise ValueError('invalid cached features') from exc
        return cls, patches

    def put(self, record, cls, patches):
        import torch
        validate_tokens(cls[None], patches[None])
        if cls.requires_grad or patches.requires_grad or cls.device.type != 'cpu':
            raise ValueError('detached CPU features required')
        key = self._key(record)
        path = self.root / (digest(key) + '.features')
        local_path(self.root)
        self.root.mkdir(parents=True, exist_ok=True)
        if path.exists() or path.is_symlink():
            old_cls, old_patches = self.get(record)
            if not torch.equal(old_cls, cls) or not torch.equal(old_patches, patches):
                raise ValueError('different features already published')
            return
        stream = io.BytesIO()
        torch.save(dict(key=key, cls=cls.contiguous().clone(), patches=patches.contiguous().clone()), stream)
        payload = stream.getvalue()
        write_new(path, hashlib.sha256(payload).hexdigest().encode() + b'\n' + payload)


def populate_cache(records, predictor, cache, *, image_root, max_seconds):
    """Explicit source-training-only extraction; reuses valid exact entries.

    Labels never enter the encoder. Comparison images must stream at inference,
    not become a reusable fitting cache. No extraction occurs on import.
    """
    import math
    from pathlib import PurePosixPath
    import shutil
    import time
    from .runtime import decode_image
    if type(max_seconds) not in (int, float) or not math.isfinite(max_seconds) or max_seconds <= 0:
        raise ValueError('positive finite extraction deadline required')
    deadline = time.monotonic() + max_seconds
    root = local_path(image_root)
    description = predictor.describe()
    if (cache.identity['encoder_identity'] != description['model_identity']['encoder']
            or cache.identity['preprocess_identity'] != description['preprocess_identity']):
        raise ValueError('extractor/cache identity mismatch')
    if not records or any(r.get('split') != 'train' for r in records):
        raise ValueError('source-training cache only')
    if len({r['image_id'] for r in records}) != len(records):
        raise ValueError('duplicate extraction IDs')
    ancestor = cache.root
    while not ancestor.exists(): ancestor = ancestor.parent
    missing = sum(not (cache.root / (digest(cache._key(row)) + '.features')).exists()
                  for row in records)
    # Each cache read is bounded at 2 MiB. Reserve that conservative incoming
    # bound before extraction, not merely today's pre-write free space.
    if shutil.disk_usage(ancestor).free < 15 * 2**30 + missing * 2 * 2**20:
        raise ValueError('15 GiB retained storage headroom plus incoming cache required')
    completed = []
    for record in sorted(records, key=lambda r:r['image_id']):
        if time.monotonic() >= deadline: raise TimeoutError('feature extraction deadline reached')
        key = cache._key(record)
        path = cache.root / (digest(key) + '.features')
        if path.exists() or path.is_symlink():
            cache.get(record)  # Corruption refuses; never silently recompute it.
        else:
            relative = PurePosixPath(record.get('image_path', ''))
            if (relative.is_absolute() or '..' in relative.parts or not relative.parts
                    or str(relative) != record['image_path'] or '\\' in str(relative)):
                raise ValueError('safe governed image_path required')
            raw = read_bytes(root / str(relative), maximum=8*2**20)
            if hashlib.sha256(raw).hexdigest() != record['image_sha256']:
                raise ValueError('governed image bytes mismatch')
            cls, patches = predictor.extract_tokens(decode_image(raw))
            if time.monotonic() >= deadline: raise TimeoutError('feature extraction deadline reached')
            cache.put(record, cls[0].detach().cpu(), patches[0].detach().cpu())
        completed.append(record['image_id'])
    return dict(schema_version=1, feature_identity_sha256=cache.identity_sha256,
                completed_ids=completed, count=len(completed))
