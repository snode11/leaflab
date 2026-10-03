"""Write a complete source-validation inspection stream with its checkpoint binding."""
import hashlib
import io
import json
from pathlib import Path

from .data import LABELS, safe_image_path
from .investigator_evaluate import METHOD_ID, validate_trace
from .investigator_runtime import POLICIES, investigate
from .relative_evaluate import _manifest
from .student_evaluate import _bytes, _canonical


def _sha(raw):
    return hashlib.sha256(raw).hexdigest()


def predict_investigator(manifest_path, checkpoint_path, output_dir, *, policy='learned',
                         max_steps=3, seed=20260924, stop_on_nonpositive=False,
                         synthetic=False, threads=2):
    """One fresh output directory per policy; incomplete streams have no binding.

    This command deliberately accepts source-validation only. Model failures are
    retained as error rows, not dropped; corrupt image identities abort publication.
    There is no resume, test-set selection or ground-truth input to the examiner.
    """
    if (policy not in POLICIES or type(max_steps) is not int or not 0<=max_steps<=3
            or type(seed) is not int or seed<0 or type(stop_on_nonpositive) is not bool
            or type(threads) is not int or not 1<=threads<=8):
        raise ValueError('invalid policy, step budget, seed, stopping or thread count')
    output=Path(output_dir).absolute()
    if output.exists() or output.is_symlink() or output.resolve()!=output:
        raise ValueError('existing or symlink output is not a fresh prediction directory')
    document, manifest_sha=_manifest(manifest_path,synthetic)
    items=document['items']
    item_sha=_sha(_canonical(sorted(items,key=lambda r:r['image_id'])).encode())
    import torch
    from PIL import Image
    from .investigator_train import load_investigator_checkpoint
    model, metadata=load_investigator_checkpoint(checkpoint_path,device='cpu')
    if metadata['synthetic'] is not synthetic or metadata['validation_items_sha256']!=item_sha:
        raise ValueError('checkpoint validation population or synthetic identity differs')
    image_size=metadata['config']['image_size']
    config=dict(policy=policy,manual=False,max_steps=max_steps,seed=seed,
                stop_on_nonpositive=stop_on_nonpositive,image_size=image_size)
    codes=dict(metadata['code_sha256s'])
    for name in ('investigator_runtime.py','investigator_predict.py','investigator_evaluate.py'):
        codes[name]=_sha(Path(__file__).with_name(name).read_bytes())
    output.mkdir(parents=True,exist_ok=False)
    predictions=output/'predictions.jsonl'
    previous=torch.get_num_threads(); errors=0
    try:
        torch.set_num_threads(threads)
        with predictions.open('x',encoding='utf-8') as stream:
            for item in items:
                raw=_bytes(safe_image_path(item,document['image_root']))
                if _sha(raw)!=item['image_sha256']:
                    raise ValueError('validation image hash differs; no completed binding published')
                row=dict(schema_version=1,method_id=METHOD_ID,labels=list(LABELS),synthetic=synthetic,
                         **{k:item[k] for k in ('image_id','dataset_id','group_id','split','image_sha256')})
                with Image.open(io.BytesIO(raw)) as image:
                    image.load()
                    # Stable per-image seeds prevent a random control from using one
                    # identical route for the entire dataset. Truth is never passed.
                    image_seed=int(_sha(f'{seed}|{item["image_id"]}'.encode())[:16],16)
                    try:
                        trace=investigate(model,image,policy=policy,max_steps=max_steps,seed=image_seed,
                                          image_size=image_size,stop_on_nonpositive=stop_on_nonpositive)
                        validate_trace(trace)
                        row.update(status='valid',trace=trace,error=None)
                    except (RuntimeError,ValueError) as exc:
                        errors+=1
                        row.update(status='error',trace=None,error=type(exc).__name__+': '+str(exc))
                stream.write(_canonical(row)+'\n')
                stream.flush()
    finally:
        torch.set_num_threads(previous)
    if _sha(_bytes(manifest_path))!=manifest_sha:
        raise ValueError('validation manifest changed; no completed binding published')
    binding=dict(schema_version=1,method_id=METHOD_ID,labels=list(LABELS),synthetic=synthetic,
        manifest_sha256=manifest_sha,validation_items_sha256=item_sha,
        source_manifest_sha256=metadata['source_manifest_sha256'],
        checkpoint_sha256=metadata['checkpoint_sha256'],code_sha256s=codes,
        config=config,output_sha256=_sha(predictions.read_bytes()))
    with Path(str(predictions)+'.binding.json').open('x',encoding='utf-8') as stream:
        stream.write(json.dumps(binding,sort_keys=True,indent=2,allow_nan=False)+'\n')
    return dict(records=len(items),errors=errors,predictions=str(predictions),
                binding=str(predictions)+'.binding.json',synthetic=synthetic)
