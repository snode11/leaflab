"""Authenticate only the seven retained source metadata members, never pixels."""
import hashlib
import json

from experiments.leaf_refinement.assets import local_path, read_bytes, valid_sha
from experiments.leaf_refinement.evaluate import prepare_incumbent
from .protocol import validate_authority

MEMBERS = ('inputs/source.json',) + tuple(
    f'results/cross_source/fold-{fold}/{name}'
    for fold in range(3) for name in ('receipt.json', 'held_predictions.jsonl'))


def load_prepared(prepared_root, inventory_sha256):
    root = local_path(prepared_root)
    if not root.is_dir() or not valid_sha(inventory_sha256):
        raise ValueError('retained root and inventory identity required')
    raw = read_bytes(root/'incumbent_inventory.json', maximum=64 * 1024)
    if hashlib.sha256(raw).hexdigest() != inventory_sha256:
        raise ValueError('retained inventory digest conflict')
    try:
        inventory = json.loads(raw)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError('valid retained inventory required') from exc
    if (type(inventory) is not dict or set(inventory) != set(MEMBERS)
            or not all(valid_sha(value) for value in inventory.values())):
        raise ValueError('exact seven retained source members required')
    members = {name: read_bytes(root/name, maximum=16_000_000) for name in MEMBERS}
    result = prepare_incumbent(members, expected_member_hashes=inventory)
    validate_authority(result['authority'])
    return result
