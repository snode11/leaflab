"""Selected six-fit reproducibility archive; no images, base weights or optimizers."""
import io
import hashlib
import tarfile

from experiments.leaf_refinement.assets import local_path, read_bytes, read_json, valid_sha
from .campaign import JOBS, file_sha, validate_preserved


def export_campaign(root, destination):
    root, destination = local_path(root), local_path(destination)
    receipt = read_json(root/'complete.json')
    if receipt.get('complete') is not True or receipt.get('automatic_promotion') is not False:
        raise ValueError('complete nonpromoting campaign required')
    pins=receipt.get('provenance_sha256s')
    validate_preserved(root,pins,receipt.get('config_sha256'))
    expected = {'campaign.json','evaluation.json','inputs/prepared.json','inputs/config.json',
                'inputs/admission.json','inputs/producers.json','inputs/environment.json'}
    expected.update(f'jobs/fold-{fold}-{arm}/{name}' for fold,arm in JOBS
                    for name in ('adapted.pt','held_predictions.jsonl','receipt.json'))
    producers = read_json(root/'inputs/producers.json')
    expected.update('producer/'+name for name in producers)
    from .admission import MEMBERS
    retained = {'inputs/retained/'+name for name in ('incumbent_inventory.json',*MEMBERS)}
    outputs = receipt.get('outputs')
    if type(outputs) is not dict or any(outputs.get(name) != sha for name,sha in pins.items()):
        raise ValueError('export provenance snapshot conflicts with original pins')
    if type(outputs) is not dict or not expected <= set(outputs) or set(outputs)-expected-retained:
        raise ValueError('closed selected export members required')
    if receipt.get('engineering') is False and not retained <= set(outputs):
        raise ValueError('real retained metadata required')
    for name,sha in outputs.items():
        if (name.startswith('/') or '..' in name.split('/') or '\\' in name
                or not valid_sha(sha) or file_sha(root/name) != sha):
            raise ValueError('export member identity conflict')
    # Authenticate everything before creating a fresh archive; never overwrite.
    names=sorted([*outputs,'complete.json'])
    with open(destination,'xb+') as stream:
        with tarfile.open(fileobj=stream,mode='w:gz') as archive:
            for name in names:
                raw=read_bytes(root/name)
                if name != 'complete.json' and hashlib.sha256(raw).hexdigest() != outputs[name]:
                    raise ValueError('export member changed during archiving')
                info=tarfile.TarInfo(name); info.size=len(raw); info.mode=0o600
                archive.addfile(info,io.BytesIO(raw))
        stream.flush()
        import os
        os.fsync(stream.fileno())
        stream.seek(0)
        sha=hashlib.file_digest(stream,'sha256').hexdigest()
    return dict(path=str(destination),sha256=sha,members=names)
