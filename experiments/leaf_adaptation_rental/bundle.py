"""Closed, no-copy transfer inventory and explicit remote configuration."""
import argparse
import hashlib
import json
from pathlib import Path
import time

from experiments.leaf_refinement.assets import (
    digest, json_bytes, local_path, read_bytes, read_json, valid_sha, write_new,
    SOURCE_FILES, ENCODER_SHA256, ENCODER_BYTES, SOURCE_REVISION,
)
from experiments.leaf_adaptation.admission import load_prepared, MEMBERS
from experiments.leaf_adaptation.campaign import code_hashes
from experiments.leaf_adaptation.runner import CLOCK_FIELDS, MONEY_FIELDS, validate_config

PREPARED = 'outputs/leaf_refinement/prepared_20260924'
INVENTORY_SHA = '7e88f9fd057855a1405ac606546f3e220e60cb5fdd84f32cd0d00fa6bb2813fa'
ASSET_ROOT = 'outputs/leaf_refinement/assets/dinov2_vits14'
ADMISSION = ASSET_ROOT+'/admission.json'
ADMISSION_SHA = 'cbaf85223d884d86f39a725cb5af9576776e6fc3b292248a5ab3a62837c712ae'
IMAGE_ROOT = 'outputs/rental/tomato_image_pair_20260917/data/prepared_image_pair_v2'
PACKAGE = 'experiments/leaf_adaptation_rental'
OPERATOR_FILES = tuple(PACKAGE+'/'+name for name in (
    '__init__.py', 'bundle.py', 'profile.py', 'operator.py', 'backup.py',
    'README.md', 'requirements-cuda.txt'))
PROVENANCE_FILES = (
    'tests/leaf_adaptation_rental/test_operator.py',
    ASSET_ROOT+'/ACQUISITION.md', PREPARED+'/preparation.json',
    'docs/superpowers/specs/2026-09-25-trainable-dino-core-design.md',
    'docs/superpowers/specs/2026-09-25-dino-rental-kit-design.md',
    'outputs/leaf_reference/preparation/non_leaf_review_20260922/non_leaf_images.txt',
    'outputs/leaf_reference/preparation/non_leaf_review_20260922/eligibility.json',
    'outputs/leaf_reference/preparation/non_leaf_review_20260922/validation.json',
    'outputs/leaf_reference/preparation/non_leaf_review_20260922/mapping.json',
)


def safe_name(name):
    if (type(name) is not str or not name or name.startswith(('/', '-'))
            or '\\' in name or any(ord(c)<32 for c in name)
            or any(part in ('', '.', '..') for part in name.split('/'))):
        raise ValueError('canonical relative transfer name required')
    return name


def inventory_files(root, expected):
    """Read each selected file once, authenticating exact same-descriptor bytes."""
    root = local_path(root)
    if type(expected) is not dict or not expected:
        raise ValueError('nonempty selected identity map required')
    result = {}
    for name, pin in sorted(expected.items()):
        safe_name(name)
        if not valid_sha(pin):
            raise ValueError('expected file identity required')
        raw = read_bytes(root/name)
        sha = hashlib.sha256(raw).hexdigest()
        if sha != pin:
            raise ValueError('selected transfer bytes conflict: '+name)
        result[name] = {'sha256': sha, 'bytes': len(raw)}
    return result


def source_images(root):
    prepared = load_prepared(local_path(root)/PREPARED, INVENTORY_SHA)
    rows = prepared['authority']['records']
    return {IMAGE_ROOT+'/'+safe_name(row['image_path']): row['image_sha256'] for row in rows}


def payload_pins(root):
    root = local_path(root)
    # Science producer hashes refer to this executing repository, so a different
    # root cannot be silently inventoried as the current implementation.
    if root != Path(__file__).resolve().parents[2]:
        raise ValueError('run inventory from its actual repository root')
    result = code_hashes()
    retained = read_json(root/PREPARED/'incumbent_inventory.json')
    result[PREPARED+'/incumbent_inventory.json'] = INVENTORY_SHA
    result.update({PREPARED+'/'+name: retained[name] for name in MEMBERS})
    result.update(source_images(root))
    admission = read_json(root/ADMISSION)
    if (admission.get('source_revision') != SOURCE_REVISION
            or admission.get('weights_sha256') != ENCODER_SHA256
            or admission.get('weights_bytes') != ENCODER_BYTES
            or set(admission.get('source_files', {})) != set(SOURCE_FILES)|{'MODEL_CARD.md'}):
        raise ValueError('exact admitted author closure required')
    result[ADMISSION] = ADMISSION_SHA
    result[ASSET_ROOT+'/dinov2_vits14_pretrain.pth'] = ENCODER_SHA256
    result.update({ASSET_ROOT+'/source/'+safe_name(name): pin
                   for name, pin in admission['source_files'].items()})
    for name in (*OPERATOR_FILES, *PROVENANCE_FILES):
        result[name] = hashlib.sha256(read_bytes(root/name)).hexdigest()
    return result


def build_manifest(root, destination):
    root, destination = local_path(root), local_path(destination)
    if destination.exists():
        raise ValueError('fresh inventory destination required')
    files = inventory_files(root, payload_pins(root))
    manifest = dict(schema_version=1, files=files,
                    total_bytes=sum(item['bytes'] for item in files.values()))
    destination.mkdir(parents=True, mode=0o700)
    raw = json_bytes(manifest)+b'\n'
    write_new(destination/'transfer_manifest.json', raw)
    write_new(destination/'payload.rsync-files', ''.join(name+'\n' for name in files).encode())
    write_new(destination/'resource-input.template.json', json_bytes(disabled_resource_template())+b'\n')
    record = dict(manifest_sha256=hashlib.sha256(raw).hexdigest(),
                  manifest=str(destination/'transfer_manifest.json'), files=len(files),
                  total_bytes=manifest['total_bytes'], source_images=580,
                  scientific_execution=False, assets_copied=False)
    write_new(destination/'preparation.json', json_bytes(record)+b'\n')
    return record


def verify_manifest(root, path, expected_sha256):
    raw = read_bytes(path, maximum=2**20)
    if not valid_sha(expected_sha256) or hashlib.sha256(raw).hexdigest() != expected_sha256:
        raise ValueError('transfer manifest identity conflict')
    manifest = json.loads(raw)
    if (type(manifest) is not dict or set(manifest) != {'schema_version','files','total_bytes'}
            or type(manifest['schema_version']) is not int or manifest['schema_version'] != 1
            or type(manifest['files']) is not dict or type(manifest['total_bytes']) is not int):
        raise ValueError('closed transfer manifest required')
    for entry in manifest['files'].values():
        if (type(entry) is not dict or set(entry) != {'sha256','bytes'}
                or type(entry['bytes']) is not int or entry['bytes'] < 0):
            raise ValueError('closed selected file entry required')
    actual = inventory_files(local_path(root), {n:v['sha256'] for n,v in manifest['files'].items()})
    if actual != manifest['files'] or sum(v['bytes'] for v in actual.values()) != manifest['total_bytes']:
        raise ValueError('transfer inventory size conflict')
    return manifest


def disabled_resource_template():
    return dict(execution_authorized=False,
                resource={key: None for key in sorted(CLOCK_FIELDS|MONEY_FIELDS)})


def translated_admission(original, remote_root):
    root = local_path(remote_root)
    return dict(original, source_root=str(root/ASSET_ROOT/'source'),
                weights_path=str(root/ASSET_ROOT/'dinov2_vits14_pretrain.pth'))


def configure(root, manifest_path, manifest_sha256, destination, resource_path, *, authorize=False):
    """Fresh files only. Caller supplies real clock/accounting; never starts work."""
    root, destination = local_path(root), local_path(destination)
    if destination.exists():
        raise ValueError('fresh configuration directory required')
    manifest = verify_manifest(root, manifest_path, manifest_sha256)
    # Re-derive closed membership and pins from the accepted local sources.
    if {n:v['sha256'] for n,v in manifest['files'].items()} != payload_pins(root):
        raise ValueError('transfer set is not the accepted closed payload')
    incoming = read_json(resource_path)
    if type(incoming) is not dict or set(incoming) != {'execution_authorized','resource'}:
        raise ValueError('closed explicit resource input required')
    if type(authorize) is not bool or incoming['execution_authorized'] is not authorize:
        raise ValueError('both resource input and operator must agree on execution authority')
    admission = translated_admission(read_json(root/ADMISSION), root)
    admission_raw = json_bytes(admission)+b'\n'
    config = dict(schema_version=1, execution_authorized=authorize,
        prepared_root=str(root/PREPARED), inventory_sha256=INVENTORY_SHA,
        admission_path=str(destination/'admission.json'),
        admission_sha256=hashlib.sha256(admission_raw).hexdigest(),
        image_root=str(root/IMAGE_ROOT), output_root=str(destination/'results'),
        device='cuda', producer_sha256=digest(code_hashes()), resource=incoming['resource'])
    validate_config(config, now=time.time())
    destination.mkdir(parents=True, mode=0o700)
    write_new(destination/'admission.json', admission_raw)
    raw = json_bytes(config)+b'\n'
    write_new(destination/'config.json', raw)
    receipt = dict(config_path=str(destination/'config.json'),
                   config_sha256=hashlib.sha256(raw).hexdigest(),
                   manifest_sha256=manifest_sha256, execution_authorized=authorize)
    write_new(destination/'configuration_receipt.json', json_bytes(receipt)+b'\n')
    return receipt


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('inventory','verify','configure'))
    parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument('--output', type=Path)
    parser.add_argument('--manifest', type=Path)
    parser.add_argument('--manifest-sha256')
    parser.add_argument('--resource', type=Path)
    parser.add_argument('--authorize', action='store_true')
    args = parser.parse_args(argv)
    if args.command == 'inventory':
        if not args.output: parser.error('--output required')
        value = build_manifest(args.root, args.output)
    else:
        if not args.manifest or not args.manifest_sha256:
            parser.error('--manifest and --manifest-sha256 required')
        if args.command == 'verify':
            m = verify_manifest(args.root, args.manifest, args.manifest_sha256)
            value = dict(verified_files=len(m['files']), bytes=m['total_bytes'])
        else:
            if not args.output or not args.resource: parser.error('--output and --resource required')
            value = configure(args.root, args.manifest, args.manifest_sha256,
                              args.output, args.resource, authorize=args.authorize)
    print(json.dumps(value, sort_keys=True))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
