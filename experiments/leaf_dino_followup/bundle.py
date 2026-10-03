"""No-copy transfer inventory and separately authorized future configuration."""
import argparse
import hashlib
import json
from pathlib import Path
import tarfile
import time

from experiments.leaf_refinement.assets import digest, json_bytes, local_path, read_bytes, read_json, write_new
from experiments.leaf_adaptation_rental import bundle as original
from .admission import HISTORY_PINS, PRIOR_ARCHIVE_SHA256, COMPARISON_SHA256, safe_name, read_pinned_json

HISTORY_ROOT = 'outputs/leaf_adaptation/followup_history_20260926'
COMPARISON = original.PREPARED+'/inputs/heldout.json'
PACKAGE = 'experiments/leaf_dino_followup'


def stage_history(archive_path, verification_path, destination):
    """Materialize twelve authenticated small members, never old checkpoints.

    Existing whole-archive verification is inherited, not replayed. Every
    consumed member is authenticated against fixed accepted historical pins.
    """
    destination = local_path(destination)
    if destination.exists():
        raise ValueError('fresh history destination required')
    verification = read_json(verification_path)
    if (verification.get('verified') is not True
            or verification.get('archive_sha256') != PRIOR_ARCHIVE_SHA256
            or any(verification.get('member_sha256',{}).get(n) != p for n,p in HISTORY_PINS.items())):
        raise ValueError('accepted historical backup identity required')
    selected = {}
    with open(local_path(archive_path), 'rb') as source:
        with tarfile.open(fileobj=source, mode='r|gz') as archive:
            for member in archive:
                if member.name not in HISTORY_PINS:
                    continue
                if (member.name in selected or not member.isfile() or member.size > 16_000_000
                        or member.size < 0):
                    raise ValueError('safe unique bounded historical member required')
                raw = archive.extractfile(member).read()
                if hashlib.sha256(raw).hexdigest() != HISTORY_PINS[member.name]:
                    raise ValueError('historical member identity conflict')
                selected[member.name] = raw
    if set(selected) != set(HISTORY_PINS):
        raise ValueError('complete historical metadata required')
    destination.mkdir(parents=True, mode=0o700)
    for name, raw in selected.items():
        path = destination/safe_name(name); path.parent.mkdir(parents=True, exist_ok=True)
        write_new(path, raw)
    raw = json_bytes(HISTORY_PINS)+b'\n'; write_new(destination/'history_inventory.json', raw)
    result = dict(schema_version=1, prior_archive_sha256=PRIOR_ARCHIVE_SHA256,
                  history_inventory_sha256=hashlib.sha256(raw).hexdigest(),
                  materialized_bytes=sum(map(len, selected.values())), selected_members=len(selected),
                  checkpoints_copied=False, whole_archive_rehashed=False, scientific_execution=False)
    write_new(destination/'preparation.json', json_bytes(result)+b'\n')
    return result


def disabled_resource_template():
    from .runner import CLOCK_FIELDS, MONEY_FIELDS
    return dict(execution_authorized=False, resource={k:None for k in sorted(CLOCK_FIELDS|MONEY_FIELDS)})


def payload_pins(root):
    root = local_path(root)
    if root != Path(__file__).resolve().parents[2]:
        raise ValueError('inventory must run from its actual repository')
    # Original closure, single pinned base, original author/license and580 pixels.
    result = original.payload_pins(root)
    comparison = read_pinned_json(root/COMPARISON, COMPARISON_SHA256)
    from .protocol import validate_comparison
    validate_comparison(comparison)
    result[COMPARISON] = COMPARISON_SHA256
    result.update({original.IMAGE_ROOT+'/'+safe_name(r['image_path']):r['image_sha256']
                   for r in comparison['items']})
    history_raw = read_bytes(root/HISTORY_ROOT/'history_inventory.json')
    if json.loads(history_raw) != HISTORY_PINS:
        raise ValueError('historical inventory differs from accepted backup')
    result[HISTORY_ROOT+'/history_inventory.json'] = hashlib.sha256(history_raw).hexdigest()
    result.update({HISTORY_ROOT+'/'+n:p for n,p in HISTORY_PINS.items()})
    from .campaign import code_hashes
    result.update(code_hashes())
    names = [PACKAGE+'/README.md', HISTORY_ROOT+'/preparation.json',
             'docs/superpowers/specs/2026-09-26-dino-followup-design.md',
             'docs/superpowers/plans/2026-09-26-dino-followup.md',
             'outputs/guides/2026-09-26_dino_followup_gpu_run.md',
             'outputs/guides/2026-09-26_dino_followup_monitor.md']
    names.extend(str(p.relative_to(root)) for p in sorted((root/PACKAGE).glob('*.py')))
    # New generated tests reuse small original fixtures. Preserve their exact
    # code closure too, never depend on another checkout at the deployment.
    for folder in ('leaf_dino_followup','leaf_adaptation','leaf_adaptation_rental'):
        names.extend(str(p.relative_to(root)) for p in sorted((root/'tests'/folder).glob('*.py')))
    for name in names:
        result[name] = hashlib.sha256(read_bytes(root/name)).hexdigest()
    return result


def build_manifest(root, destination):
    root, destination = local_path(root), local_path(destination)
    if destination.exists():
        raise ValueError('fresh inventory destination required')
    files = original.inventory_files(root, payload_pins(root))
    manifest = dict(schema_version=1, files=files, total_bytes=sum(v['bytes'] for v in files.values()))
    destination.mkdir(parents=True, mode=0o700)
    raw = json_bytes(manifest)+b'\n'; write_new(destination/'transfer_manifest.json', raw)
    write_new(destination/'payload.rsync-files', ''.join(n+'\n' for n in files).encode())
    write_new(destination/'resource-input.template.json',json_bytes(disabled_resource_template())+b'\n')
    result = dict(schema_version=1, manifest_sha256=hashlib.sha256(raw).hexdigest(),
                  files=len(files),total_bytes=manifest['total_bytes'],source_images=580,
                  comparison_images=940, validation_images=0, assets_copied=False,
                  scientific_execution=False, execution_authorized=False)
    write_new(destination/'preparation.json',json_bytes(result)+b'\n')
    return result


verify_manifest = original.verify_manifest


def configure(root, manifest_path, manifest_sha256, destination, resource_path, *, authorize=False):
    """Create fresh explicit configuration; does not execute or start monitoring."""
    from .runner import validate_config
    from .campaign import code_hashes
    root, destination = local_path(root), local_path(destination)
    if destination.exists():
        raise ValueError('fresh configuration destination required')
    manifest = verify_manifest(root, manifest_path, manifest_sha256)
    if {n:v['sha256'] for n,v in manifest['files'].items()} != payload_pins(root):
        raise ValueError('closed accepted transfer set required')
    incoming = read_json(resource_path)
    if (type(incoming) is not dict or set(incoming) != {'execution_authorized','resource'}
            or type(authorize) is not bool or incoming['execution_authorized'] is not authorize):
        raise ValueError('explicit matching resource and operator authorization required')
    admission = original.translated_admission(read_json(root/original.ADMISSION),root)
    raw = json_bytes(admission)+b'\n'
    config = dict(schema_version=1, execution_authorized=authorize,
        prepared_root=str(root/original.PREPARED), inventory_sha256=original.INVENTORY_SHA,
        comparison_path=str(root/COMPARISON), comparison_sha256=COMPARISON_SHA256,
        history_root=str(root/HISTORY_ROOT),
        history_inventory_sha256=hashlib.sha256(read_bytes(root/HISTORY_ROOT/'history_inventory.json')).hexdigest(),
        admission_path=str(destination/'admission.json'),admission_sha256=hashlib.sha256(raw).hexdigest(),
        image_root=str(root/original.IMAGE_ROOT),output_root=str(destination/'results'),
        device='cuda',producer_sha256=digest(code_hashes()),resource=incoming['resource'])
    validate_config(config,now=time.time())
    destination.mkdir(parents=True,mode=0o700)
    write_new(destination/'admission.json',raw)
    raw = json_bytes(config)+b'\n';write_new(destination/'config.json',raw)
    receipt=dict(config_path=str(destination/'config.json'),config_sha256=hashlib.sha256(raw).hexdigest(),
                 manifest_sha256=manifest_sha256,execution_authorized=authorize)
    write_new(destination/'configuration_receipt.json',json_bytes(receipt)+b'\n')
    return receipt


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command',choices=('history','inventory','verify','configure'))
    parser.add_argument('--root',type=Path,default=Path(__file__).resolve().parents[2])
    parser.add_argument('--output',type=Path)
    parser.add_argument('--archive',type=Path)
    parser.add_argument('--verification',type=Path)
    parser.add_argument('--manifest',type=Path)
    parser.add_argument('--manifest-sha256')
    parser.add_argument('--resource',type=Path)
    parser.add_argument('--authorize',action='store_true')
    args=parser.parse_args(argv)
    if args.command=='history':
        if not all((args.archive,args.verification,args.output)): parser.error('archive, verification and output required')
        result=stage_history(args.archive,args.verification,args.output)
    elif args.command=='inventory':
        if not args.output: parser.error('output required')
        result=build_manifest(args.root,args.output)
    else:
        if not args.manifest or not args.manifest_sha256: parser.error('manifest and identity required')
        if args.command=='verify':
            manifest=verify_manifest(args.root,args.manifest,args.manifest_sha256)
            result=dict(verified_files=len(manifest['files']),bytes=manifest['total_bytes'])
        else:
            if not args.output or not args.resource: parser.error('output and resource required')
            result=configure(args.root,args.manifest,args.manifest_sha256,args.output,args.resource,authorize=args.authorize)
    print(json.dumps(result,sort_keys=True));return 0


if __name__=='__main__':
    raise SystemExit(main())
