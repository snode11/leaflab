"""Explicit reuse of whole completed conditions, never a partial optimizer resume.

The operator must first reap the old worker. The independent receipt pins the
immutable subset to reuse; the original run, errors and unfinished arms remain.
"""
import hashlib
import json
import math
from pathlib import Path

from .training import CONFIG, json_bytes


def file_record(root, name):
    root=Path(root).resolve(strict=True);path=root/name
    if Path(name).name!=name or path.resolve(strict=True)!=path or not path.is_file():
        raise ValueError('unsafe completed-arm file')
    if path.stat().st_size>64*1024**2:
        raise ValueError('oversized completed-arm file')
    return dict(path=name,bytes=path.stat().st_size,sha256=hashlib.sha256(path.read_bytes()).hexdigest())


def validate(root, conditions, manifest_sha, kind, config):
    root=Path(root)
    started=json.loads((root/'started.json').read_text())
    manifest=json.loads((root/'manifest.json').read_text())
    if (started.get('config')!=config or started.get('kind')!=kind or manifest.get('kind')!=kind
            or started.get('manifest_sha256')!=manifest_sha
            or hashlib.sha256(json_bytes(manifest)).hexdigest()!=manifest_sha):
        raise ValueError('completed-arm protocol/provenance mismatch')
    if kind=='real':
        from .training import check_manifest
        check_manifest(manifest)
        if config!=CONFIG:raise ValueError('real configuration changed')
    if not conditions or len(set(conditions))!=len(conditions) or not set(conditions)<=set(config['conditions']):
        raise ValueError('invalid completed condition selection')
    evaluation=[r for r in manifest['items'] if r['role']!='fit']
    total=sum(r['role']=='fit' for r in manifest['items'])*config['adapter_epochs']
    results={}
    for condition in conditions:
        # Safe tensor-only checkpoint inspection precedes loading the large base.
        import torch
        from .native import METHOD,MODEL_REVISION
        weights=torch.load(root/(condition+'.pt'),map_location='cpu',weights_only=True)
        if any(weights.get(k)!=v for k,v in dict(method=METHOD,revision=MODEL_REVISION,
                condition=condition,manifest_sha256=manifest_sha).items()):
            raise ValueError('completed checkpoint provenance mismatch')
        adapters=weights.get('adapters');scorer=weights.get('scorer')
        if not isinstance(adapters,list) or not adapters or not isinstance(scorer,dict) or not scorer:
            raise ValueError('completed checkpoint structure mismatch')
        if kind=='real' and len(adapters)!=36:raise ValueError('completed adapter count mismatch')
        if any(set(a)!={'a','b'} for a in adapters):raise ValueError('completed adapter names mismatch')
        tensors=[v for a in adapters for v in a.values()]+list(scorer.values())
        if any(not isinstance(v,torch.Tensor) or not torch.isfinite(v).all() for v in tensors):
            raise ValueError('invalid completed checkpoint tensor')
        value=json.loads((root/(condition+'.json')).read_text());rows=value['rows']
        expected=[(r['image_id'],r['role'],r['label_id']) for r in evaluation]
        actual=[(r['image_id'],r['role'],r['truth']) for r in rows]
        if (value.get('train_steps')!=total or actual!=expected
                or value.get('correct')!=sum(r['label']==r['truth'] for r in rows)
                or value.get('invalid')!=sum(r['label'] is None for r in rows)
                or any(r['label'] not in (None,'early_blight','late_blight','leaf_mold') for r in rows)
                or any(not math.isfinite(value[k]) or value[k]<0 for k in ('final_loss','train_seconds','evaluation_seconds'))):
            raise ValueError('incomplete or inconsistent completed condition')
        results[condition]=value
    return results,started['execution']


def seal_completed(root, conditions, output, *, kind='real', config=CONFIG):
    root=Path(root).resolve(strict=True)
    names=['started.json','manifest.json']+[c+suffix for c in conditions for suffix in ('.json','.pt')]
    records=[file_record(root,name) for name in names]
    manifest=json.loads((root/'manifest.json').read_text())
    digest=hashlib.sha256(json_bytes(manifest)).hexdigest()
    validate(root,conditions,digest,kind,config)
    receipt=dict(schema='leaflab_completed_conditions_v1',kind=kind,source=str(root),conditions=conditions,
        manifest_sha256=digest,files=records)
    # Verify again against the sealed snapshot; no silent capture of changing bytes.
    if records!=[file_record(root,name) for name in names]:raise ValueError('completed source changed during seal')
    with Path(output).open('xb') as stream:stream.write(json_bytes(receipt))
    return receipt


def read_completed(root, receipt_path, manifest_sha, *, kind='real', config=CONFIG):
    root=Path(root).resolve(strict=True);receipt=json.loads(Path(receipt_path).read_text())
    if (receipt.get('schema')!='leaflab_completed_conditions_v1' or receipt.get('kind')!=kind
            or receipt.get('manifest_sha256')!=manifest_sha or receipt.get('source')!=str(root)):
        raise ValueError('completed receipt provenance mismatch')
    names=['started.json','manifest.json']+[c+suffix for c in receipt['conditions'] for suffix in ('.json','.pt')]
    if receipt['files']!=[file_record(root,name) for name in names]:raise ValueError('completed receipt checksum mismatch')
    results,execution=validate(root,receipt['conditions'],manifest_sha,kind,config)
    return dict(root=root,receipt=receipt,conditions=results,execution=execution)


def reuse_scorer(recognizer, checkpoint_path, condition, manifest_sha):
    """Validate the complete checkpoint, but retain fresh seed-17 adapter weights."""
    import torch
    from .native import checkpoint,restore
    fresh=checkpoint(recognizer.adapters,recognizer.scorer,'region_lora',manifest_sha)
    old=torch.load(checkpoint_path,map_location='cpu',weights_only=True)
    restore(old,recognizer.adapters,recognizer.scorer,condition,manifest_sha)
    fresh['scorer']=old['scorer']
    restore(fresh,recognizer.adapters,recognizer.scorer,'region_lora',manifest_sha)
    recognizer.scorer.eval();recognizer.scorer.requires_grad_(False)
