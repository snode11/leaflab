"""Frozen, source-only whole-image and crop features; no downloads or label fitting."""
import argparse
import hashlib
import io
import json
import math
from pathlib import Path
import platform
import re
import shutil
import time

from .data import FIELDS, LABELS, SOURCES, _check_leakage
from .investigator import ENCODER_SHA256, _initializer_bytes, prepare_canvas, prepare_region
from .investigator_gpu_evaluate import items_digest, validate_real_authority
from .investigator_inspection_diagnostic import _admit

METHOD_ID = 'leaf_challenger_features_v1'
HEADROOM = 15 * 1024**3


def sha_bytes(raw):
    return hashlib.sha256(raw).hexdigest()


def _sha(value):
    return type(value) is str and re.fullmatch('[0-9a-f]{64}', value) is not None


def code_hashes():
    root = Path(__file__).parent
    return {name: sha_bytes((root/name).read_bytes()) for name in (
        'challenger_features.py', 'investigator.py', 'investigator_inspection_diagnostic.py',
        'investigator_gpu_evaluate.py', 'automatic_train.py', 'automatic_data.py', 'data.py')}


def validate_feature_payload(payload, *, synthetic=False):
    import torch
    if (type(synthetic) is not bool or type(payload) is not dict
            or type(payload.get('schema_version')) is not int or payload['schema_version'] != 1
            or payload.get('method_id') != METHOD_ID or payload.get('synthetic') is not synthetic
            or payload.get('labels') != list(LABELS)):
        raise ValueError('feature cache identity/labels/synthetic mismatch')
    dim, size = payload.get('feature_dim'), payload.get('image_size')
    if (type(dim) is not int or not 1 <= dim <= 576 or type(size) is not int or not 64 <= size <= 512
            or not _sha(payload.get('source_manifest_sha256'))
            or not _sha(payload.get('source_items_sha256'))):
        raise ValueError('invalid feature dimensions or source identities')
    items = payload.get('items')
    if not isinstance(items, list) or not items:
        raise ValueError('nonempty source records required')
    seen = set()
    for row in items:
        if (type(row) is not dict or set(row) != set(FIELDS) | {'eligibility'}
                or any(type(row.get(key)) is not str or not row[key] for key in FIELDS)
                or row['image_id'] in seen or row['dataset_id'] not in SOURCES
                or row['split'] not in ('train', 'validation') or row['label_id'] not in LABELS
                or row['eligibility'] != 'leaf' or not _sha(row['image_sha256'])):
            raise ValueError('invalid or duplicate source-only feature record')
        seen.add(row['image_id'])
    _check_leakage(items)
    for split in ('train', 'validation'):
        if {r['label_id'] for r in items if r['split'] == split} != set(LABELS):
            raise ValueError('three-class train/validation support required')
    if items_digest(items) != payload['source_items_sha256']:
        raise ValueError('source item digest mismatch')
    for key, shape in (('overview', (len(items), dim)), ('regions', (len(items), 9, dim))):
        value = payload.get(key)
        if (not isinstance(value, torch.Tensor) or tuple(value.shape) != shape
                or value.dtype != torch.float32 or value.device.type != 'cpu'
                or value.requires_grad or not torch.isfinite(value).all()):
            raise ValueError(f'invalid finite detached CPU float32 {key} features')
    if not synthetic:
        if (dim != 576 or size != 224 or payload.get('encoder_sha256') != ENCODER_SHA256
                or type(payload.get('source_manifest_json')) is not str):
            raise ValueError('real features require original source authority and pinned encoder')
        raw = payload['source_manifest_json'].encode('utf-8')
        if sha_bytes(raw) != payload['source_manifest_sha256']:
            raise ValueError('original source manifest SHA mismatch')
        source = json.loads(raw)
        if source.get('synthetic') is not False or source.get('labels') != list(LABELS):
            raise ValueError('real source authority required')
        if items_digest(source.get('items', [])) != items_digest(items):
            raise ValueError('original source and cached records differ')
        validate_real_authority(source, 'source')
    elif payload.get('encoder_sha256') is not None and not _sha(payload['encoder_sha256']):
        raise ValueError('invalid synthetic initializer identity')
    return payload


def _binding(payload):
    return {key: payload[key] for key in ('schema_version', 'method_id', 'synthetic', 'labels',
        'image_size', 'feature_dim', 'encoder_sha256', 'source_manifest_sha256', 'source_items_sha256')}


def save_feature_cache(payload, path, *, extra_receipt=None):
    import torch
    validate_feature_payload(payload, synthetic=payload.get('synthetic'))
    path = Path(path).absolute()
    receipt_path = path.with_suffix(path.suffix+'.json')
    if path.resolve() != path or path.exists() or receipt_path.exists() or receipt_path.is_symlink():
        raise ValueError('fresh real cache and receipt paths required; output already exists')
    path.parent.mkdir(parents=True, exist_ok=True)
    buffer = io.BytesIO(); torch.save(payload, buffer)
    raw = buffer.getvalue()
    if len(raw) > 250 * 1024**2:
        raise ValueError('feature cache exceeds bounded storage allowance')
    receipt = dict(extra_receipt or {})
    receipt.update(_binding(payload), complete=True, images=len(payload['items']), bytes=len(raw),
                   cache_sha256=sha_bytes(raw), code_sha256s=code_hashes())
    receipt_raw = json.dumps(receipt, sort_keys=True, allow_nan=False, indent=2).encode('utf-8')
    # Exclusive publication preserves an interrupted artifact instead of silently overwriting it.
    with path.open('xb') as stream:
        stream.write(raw)
    with receipt_path.open('xb') as stream:
        stream.write(receipt_raw)
    return receipt


def load_feature_cache(path, *, synthetic=False):
    import torch
    path = Path(path).absolute(); side = path.with_suffix(path.suffix+'.json')
    if path.resolve() != path or side.resolve() != side or not path.is_file() or not side.is_file():
        raise ValueError('complete regular cache and receipt required')
    if path.stat().st_size > 250 * 1024**2:
        raise ValueError('cache exceeds storage bound')
    raw = path.read_bytes(); receipt = json.loads(side.read_text())
    if (type(receipt) is not dict or receipt.get('complete') is not True
            or receipt.get('bytes') != len(raw) or receipt.get('cache_sha256') != sha_bytes(raw)):
        raise ValueError('feature cache checksum/receipt mismatch')
    payload = torch.load(io.BytesIO(raw), map_location='cpu', weights_only=True)
    validate_feature_payload(payload, synthetic=synthetic)
    if any(receipt.get(key) != value for key, value in _binding(payload).items()):
        raise ValueError('feature cache metadata/receipt binding mismatch')
    codes = receipt.get('code_sha256s')
    if not isinstance(codes, dict) or not codes or any(not _sha(value) for value in codes.values()):
        raise ValueError('feature extraction code identities required')
    return payload, dict(_binding(payload), cache_sha256=receipt['cache_sha256'], code_sha256s=codes)


def build_feature_encoder(encoder_weights, *, synthetic=False):
    import torch
    from torchvision.models import mobilenet_v3_small
    if encoder_weights is None and not synthetic:
        raise ValueError('real features require the existing pinned initializer')
    raw = _initializer_bytes(encoder_weights) if encoder_weights is not None else None
    with torch.random.fork_rng(devices=[]):
        torch.manual_seed(20260925)
        backbone = mobilenet_v3_small(weights=None)
    if raw is not None:
        backbone.load_state_dict(torch.load(io.BytesIO(raw), weights_only=True, map_location='cpu'), strict=True)
    encoder = torch.nn.Sequential(backbone.features, torch.nn.AdaptiveAvgPool2d(1), torch.nn.Flatten())
    encoder.requires_grad_(False); encoder.eval()
    return encoder


def encode_image(encoder, image, *, image_size=224):
    import torch
    if encoder.training or any(p.requires_grad for p in encoder.parameters()):
        raise ValueError('frozen eval encoder required')
    images = torch.stack([prepare_canvas(image, size=image_size)] + [
        prepare_region(image, i, size=image_size) for i in range(9)])
    mean = torch.tensor([.485, .456, .406]).reshape(1, 3, 1, 1)
    std = torch.tensor([.229, .224, .225]).reshape(1, 3, 1, 1)
    with torch.inference_mode():
        features = encoder((images-mean)/std)
    if features.shape != (10, 576) or not torch.isfinite(features).all():
        raise ValueError('invalid frozen encoder output')
    return features[0].clone(), features[1:].clone()


def extract_features(source_manifest, encoder_weights, cache_path, *, synthetic=False,
                     image_size=224, image_root=None, max_seconds=600):
    import torch
    from PIL import Image
    if type(max_seconds) not in (int, float) or not math.isfinite(max_seconds) or max_seconds <= 0:
        raise ValueError('positive finite max_seconds required')
    started = time.monotonic(); deadline = started + max_seconds
    path = Path(cache_path).absolute()
    if path.exists() or path.with_suffix(path.suffix+'.json').exists() or path.resolve() != path:
        raise ValueError('fresh feature output required')
    ancestor = path.parent
    while not ancestor.exists(): ancestor = ancestor.parent
    if shutil.disk_usage(ancestor).free < HEADROOM + 250*1024**2:
        raise ValueError('feature extraction requires 15GiB free headroom')
    document, source_sha, records = _admit(source_manifest, synthetic, image_root)
    source_raw = Path(source_manifest).read_bytes()
    if sha_bytes(source_raw) != source_sha:
        raise ValueError('source manifest changed during admission')
    if not synthetic and image_size != 224:
        raise ValueError('real image size is fixed at224')
    encoder = build_feature_encoder(encoder_weights, synthetic=synthetic)
    before = {k: v.clone() for k, v in encoder.state_dict().items()}
    codes = code_hashes(); old_threads = torch.get_num_threads(); overview, regions = [], []
    try:
        torch.set_num_threads(2)
        for record in records:
            if time.monotonic() >= deadline:
                raise TimeoutError('feature extraction deadline expired')
            raw = record['path'].read_bytes()
            if sha_bytes(raw) != record['item']['image_sha256']:
                raise ValueError('source image changed during extraction')
            with Image.open(io.BytesIO(raw)) as image:
                image.load(); whole, local = encode_image(encoder, image, image_size=image_size)
            overview.append(whole); regions.append(local)
        if (sha_bytes(Path(source_manifest).read_bytes()) != source_sha or codes != code_hashes()
                or any(not torch.equal(v, encoder.state_dict()[key]) for key, v in before.items())):
            raise ValueError('source/code/encoder changed during extraction')
        if time.monotonic() >= deadline:
            raise TimeoutError('feature extraction deadline expired before publication')
        payload = dict(schema_version=1, method_id=METHOD_ID, synthetic=synthetic, labels=list(LABELS),
            image_size=image_size, feature_dim=576, encoder_sha256=ENCODER_SHA256 if encoder_weights else None,
            source_manifest_sha256=source_sha, source_manifest_json=source_raw.decode('utf-8'),
            source_items_sha256=items_digest(document['items']), items=document['items'],
            overview=torch.stack(overview), regions=torch.stack(regions))
        return save_feature_cache(payload, path, extra_receipt=dict(encoder_frozen=True,
            elapsed_seconds=time.monotonic()-started, original_image_root=document['image_root'],
            resolved_image_root=str(image_root or document['image_root']),
            environment=dict(python=platform.python_version(), torch=str(torch.__version__),
                             device='cpu', threads=2, precision='float32')))
    finally:
        torch.set_num_threads(old_threads)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-manifest', required=True)
    parser.add_argument('--encoder-weights', required=True)
    parser.add_argument('--output', required=True)
    parser.add_argument('--image-root')
    parser.add_argument('--max-seconds', type=float, default=600)
    args = parser.parse_args()
    print(json.dumps(extract_features(args.source_manifest, args.encoder_weights, args.output,
        image_root=args.image_root, max_seconds=args.max_seconds), indent=2))


if __name__ == '__main__':
    main()
