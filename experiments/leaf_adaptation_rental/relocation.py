"""Explicit path relocation with historical admission identity left unchanged."""
import hashlib
import json
import math

from experiments.leaf_refinement import assets
from experiments.leaf_refinement.assets import read_bytes, valid_sha
from experiments.leaf_adaptation.train import _partitions, _metadata, _finite, build_model, protocol


def restore_relocated(original_admission_bytes, local_admission_path, payload, *, original_admission_sha256):
    """Caller authenticates checkpoint bytes; no payload or producer is modified.

    Only two locator fields may differ. assets.load_encoder independently checks
    every original source/weight pin. The validation tail mirrors train._restore
    (97–121), but uses historical admission SHA for historical metadata.
    """
    if (type(original_admission_bytes) is not bytes or not valid_sha(original_admission_sha256)
            or hashlib.sha256(original_admission_bytes).hexdigest() != original_admission_sha256):
        raise ValueError('authenticated original admission bytes required')
    local_raw = read_bytes(local_admission_path)
    original, local = json.loads(original_admission_bytes), json.loads(local_raw)
    if type(original) is not dict or type(local) is not dict or set(original) != set(local):
        raise ValueError('identical admission fields required')
    locators = {'source_root', 'weights_path'}
    if not locators <= set(original) or any(original[k] != local[k] for k in original if k not in locators):
        raise ValueError('only source_root and weights_path relocation permitted')
    for key in locators:
        if type(original[key]) is not str or not original[key].startswith('/'):
            raise ValueError('original absolute locators required')
        assets.local_path(local[key])
    if type(payload) is not dict or set(payload) != {'schema_version','metadata','authority','state_dict'} or payload['schema_version'] != 1:
        raise ValueError('closed adapted payload required')
    metadata, authority = payload['metadata'], payload['authority']
    if type(metadata) is not dict:
        raise ValueError('adapted metadata required')
    _partitions(authority, metadata.get('arm'), metadata.get('fold'))
    if metadata.get('admission_sha256') != original_admission_sha256:
        raise ValueError('original admission binding mismatch')
    encoder, identity = assets.load_encoder(local_admission_path)
    model = build_model(encoder, seed=protocol.BASE_SEED+metadata['fold'], engineering=authority['synthetic'])
    # Strict historical metadata/state branch from accepted train._restore.
    if metadata.get('device') not in ('cpu','cuda'):
        raise ValueError('recorded training device required')
    expected = _metadata(authority, original_admission_sha256, identity, model, metadata['arm'], metadata['fold'], metadata['device'])
    if set(metadata) != set(expected)|{'training_losses'} or any(metadata[k] != v for k,v in expected.items()):
        raise ValueError('adapted recipe/base/anchor/authority/producer mismatch')
    losses = metadata['training_losses']
    if (type(losses) is not list or len(losses) != protocol.RECIPE['epochs']
            or any(type(x) not in (int,float) or not math.isfinite(x) or x < 0 for x in losses)):
        raise ValueError('fixed finite terminal training history required')
    state = payload['state_dict']; _finite(state)
    expected_state = model.state_dict()
    if (set(state) != set(expected_state) or
            any(state[k].shape != v.shape or state[k].dtype != v.dtype for k,v in expected_state.items())):
        raise ValueError('strict adapted state names/shapes/dtypes required')
    try: model.load_state_dict(state, strict=True)
    except (RuntimeError,TypeError) as exc: raise ValueError('invalid adapted state') from exc
    model.check_invariants()
    if read_bytes(local_admission_path) != local_raw:
        raise ValueError('local admission changed during restoration')
    return model.cpu().eval()
