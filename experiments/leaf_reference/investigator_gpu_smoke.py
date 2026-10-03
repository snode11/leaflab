"""Generated-only two-stage device training and CPU checkpoint round trip."""
import hashlib
import json
import math
from pathlib import Path
import time


def run_smoke(output_dir,*,device='cuda',deadline=None):
    """Fresh disposable output; never reads disease images or pretrained weights."""
    if deadline is not None:
        if type(deadline) not in (int,float) or not math.isfinite(deadline):
            raise ValueError('finite absolute wall-clock deadline required')
        if time.time()>=deadline: raise TimeoutError('engineering smoke deadline expired')
    from PIL import Image
    import torch
    from .data import LABELS
    from .investigator_gpu_train import fit_investigator,load_investigator_checkpoint

    root=Path(output_dir).absolute()
    root.mkdir(parents=True,exist_ok=False)
    rows=[]
    # Same canonical synthetic schema as investigator_check, without real inputs.
    for split in ('train','validation'):
        for source in ('plantvillage','plantseg'):
            for label in LABELS:
                key=f'{source}-{split}-{label}';path=root/f'{key}.png'
                Image.new('RGB',(72,80),(20+len(rows)*12,60,100)).save(path)
                rows.append(dict(image_id=key,group_id=key,dataset_id=source,split=split,
                    label_id=label,eligibility='leaf',image_path=path.name,
                    image_sha256=hashlib.sha256(path.read_bytes()).hexdigest()))
    manifest=dict(schema_version=1,synthetic=True,workflow='automatic_leaf_whole_image_v1',
        input_kind='whole_image',image_root=str(root),labels=list(LABELS),source_cohort_sha256='a'*64,items=rows)
    source_path=root/'source.json'
    source_path.write_text(json.dumps(manifest,indent=2)+'\n')
    started=time.perf_counter()
    fit=fit_investigator(source_path,root/'fit',encoder_weights=None,epochs=1,policy_epochs=1,
        batch_size=6,image_size=64,threads=1,seed=20260924,device=device,synthetic=True,deadline=deadline)
    if not fit['complete']: raise TimeoutError('engineering smoke fit incomplete')
    model,metadata=load_investigator_checkpoint(root/'fit/selected.pt',device='cpu')
    with torch.inference_mode():
        logits=model.preview(torch.zeros(2,3,64,64))['logits']
    if logits.shape!=(2,3) or not torch.isfinite(logits).all():
        raise RuntimeError('engineering smoke CPU inference failed')
    if deadline is not None and time.time()>=deadline:
        raise TimeoutError('engineering smoke deadline expired before receipt')
    result=dict(passed=True,synthetic=True,claim='engineering execution only; not disease accuracy',
        cpu_reload_passed=True,checkpoint_sha256=metadata['checkpoint_sha256'],
        training_environment=metadata['training_environment'],elapsed_seconds=time.perf_counter()-started)
    (root/'engineering_smoke.json').write_text(json.dumps(result,indent=2)+'\n')
    return result
