"""Authenticated metadata only: no model, weight or image access."""
import hashlib
import json

from experiments.leaf_refinement.assets import local_path, read_bytes, valid_sha
from experiments.leaf_adaptation.admission import MEMBERS

COMPARISON_SHA256 = '5f5efd7116835a9149f6b2cc423020c0b50c85c106fdd30a335a52c301e984ea'
PRIOR_ARCHIVE_SHA256 = 'f523d534791b7d6960d958fba8ac84223b9b29cf79efb4b0ed7fb9db9359d8e8'
HISTORY_PINS = {
    'jobs/fold-0-B/held_predictions.jsonl': '31fc6b02ec0cbc05660f47ce9b9d013c8a165469b5b5383d7e48f621909deb0a',
    'jobs/fold-0-B/receipt.json': '6214b15c5faadbaa8f29a55107ae2c3f8f3cc2dac84b2d650dce8385872a891c',
    'jobs/fold-0-R/held_predictions.jsonl': '1e8526b8f3d5ed155ac38f9b49bb5c3fd6c66c14278cc6a5839539551c00f888',
    'jobs/fold-0-R/receipt.json': '5abc9d8785f5b8e56792dc126442b6fda31de1888371e33353f03be497783d23',
    'jobs/fold-1-B/held_predictions.jsonl': 'e62473d4f7390a3269fe87007c5261f4c9e2efcbf45a4a610c7fe527223958dc',
    'jobs/fold-1-B/receipt.json': 'c4b7d2a189196ec1478d18c2a52d7c41171340cb9bdb0dda99d8b76efc3822ef',
    'jobs/fold-1-R/held_predictions.jsonl': 'b95bd566840237caa3dc9e51321527e7c1fbfc3bb7c53d47dbeb7f905d17b8e1',
    'jobs/fold-1-R/receipt.json': 'f0008eb027d61a7757abf524ae36897dc2fac6e5ac361c8c736ab57199781bf0',
    'jobs/fold-2-B/held_predictions.jsonl': 'b925edc6319f9d2691b7072a11e8ce927ae8d8241eba89418d429b5e4c79eaa5',
    'jobs/fold-2-B/receipt.json': '2a13b9940ca61f01903c3af868a2ff9539a58baa792d8780b6b649fbae608018',
    'jobs/fold-2-R/held_predictions.jsonl': '7eee65ea2077052bb3236ebad74f980c359f23f52fde3e731d0ca5a785c8c07f',
    'jobs/fold-2-R/receipt.json': '2b2f1020da241ce134b44101df69f89198083a4999e35b151bf4b8c0a3896b46',
}


def _unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('duplicate metadata key')
        result[key] = value
    return result


def read_pinned(path, expected_sha256, *, maximum=16_000_000):
    raw = read_bytes(local_path(path), maximum=maximum)
    if not valid_sha(expected_sha256) or hashlib.sha256(raw).hexdigest() != expected_sha256:
        raise ValueError('input identity conflict')
    return raw


def read_pinned_json(path, expected_sha256):
    try:
        return json.loads(read_pinned(path, expected_sha256), object_pairs_hook=_unique)
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError('valid input JSON required') from exc


def safe_name(name):
    if (type(name) is not str or not name or name.startswith(('/', '-'))
            or '\\' in name or any(ord(c) < 32 for c in name)
            or any(p in ('', '.', '..') for p in name.split('/'))):
        raise ValueError('safe canonical relative member required')
    return name


def read_member_inventory(root, inventory_sha256, names):
    root = local_path(root)
    pins = read_pinned_json(root/'history_inventory.json', inventory_sha256)
    if type(pins) is not dict or set(pins) != set(names):
        raise ValueError('closed historical member inventory required')
    raw = {name: read_pinned(root/safe_name(name), pin) for name, pin in pins.items()}
    return raw, pins


def input_names():
    return frozenset({'source/incumbent_inventory.json', 'history/history_inventory.json',
                      'comparison.json', 'admission.json'}
                     | {'source/'+n for n in MEMBERS} | {'history/'+n for n in HISTORY_PINS})


def validate_input_members(config, members):
    """Pure streamed-backup admission; no filesystem reads or extraction."""
    if type(members) is not dict or set(members) != input_names():
        raise ValueError('closed complete input member set required')
    def checked(name, pin):
        raw = members[name]
        if (type(raw) is not bytes or len(raw) > 16_000_000 or not valid_sha(pin)
                or hashlib.sha256(raw).hexdigest() != pin):
            raise ValueError('input identity conflict: '+name)
        return raw
    def decoded(name, pin):
        try:
            return json.loads(checked(name, pin), object_pairs_hook=_unique)
        except (UnicodeError, json.JSONDecodeError) as exc:
            raise ValueError('valid input JSON required') from exc
    pins = {'source/incumbent_inventory.json':config['inventory_sha256'],
            'history/history_inventory.json':config['history_inventory_sha256'],
            'comparison.json':config['comparison_sha256'],
            'admission.json':config['admission_sha256']}
    source_pins = decoded('source/incumbent_inventory.json', config['inventory_sha256'])
    history_pins = decoded('history/history_inventory.json', config['history_inventory_sha256'])
    comparison = decoded('comparison.json', config['comparison_sha256'])
    decoded('admission.json', config['admission_sha256'])
    if (type(source_pins) is not dict or set(source_pins) != set(MEMBERS)
            or type(history_pins) is not dict or set(history_pins) != set(HISTORY_PINS)):
        raise ValueError('closed source and historical inventories required')
    pins.update({'source/'+n:p for n,p in source_pins.items()})
    pins.update({'history/'+n:p for n,p in history_pins.items()})
    for name, pin in pins.items():
        checked(name, pin)
    from experiments.leaf_refinement.evaluate import prepare_incumbent
    from .protocol import validate_authority, validate_comparison, load_historical
    original = prepare_incumbent({n:members['source/'+n] for n in MEMBERS},
                                expected_member_hashes=source_pins)
    authority = original['authority']; validate_authority(authority)
    if not authority['synthetic']:
        if config['comparison_sha256'] != COMPARISON_SHA256 or history_pins != HISTORY_PINS:
            raise ValueError('original comparison and historical byte identities required')
    validate_comparison(comparison, authority=authority)
    history = load_historical({n:members['history/'+n] for n in HISTORY_PINS}, history_pins, authority)
    return dict(original, comparison=comparison, history=history, input_pins=pins,
                prior_archive_sha256=None if authority['synthetic'] else PRIOR_ARCHIVE_SHA256)


def input_paths(config):
    result = {'source/incumbent_inventory.json':str(local_path(config['prepared_root'])/'incumbent_inventory.json'),
              'history/history_inventory.json':str(local_path(config['history_root'])/'history_inventory.json'),
              'comparison.json':str(local_path(config['comparison_path'])),
              'admission.json':str(local_path(config['admission_path']))}
    result.update({'source/'+n:str(local_path(config['prepared_root'])/n) for n in MEMBERS})
    result.update({'history/'+n:str(local_path(config['history_root'])/n) for n in HISTORY_PINS})
    return result


def load_inputs(config):
    """Read the same bounded input set that backup verifies in memory."""
    paths = input_paths(config)
    members = {n:read_bytes(p, maximum=16_000_000) for n,p in paths.items()}
    result = validate_input_members(config, members)
    for name, pin in result['input_pins'].items():
        read_pinned(paths[name], pin)
    return dict(result, input_paths=paths)
