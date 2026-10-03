"""Small generated-image engineering check, explicitly not disease evaluation."""
import argparse
import hashlib
import json
from pathlib import Path
import platform
import time


def check(output):
    from PIL import Image
    import torch
    from .data import LABELS
    from .investigator_train import fit_investigator, load_investigator_checkpoint
    from .investigator_predict import predict_investigator
    from .investigator_evaluate import evaluate_investigator
    root=Path(output).absolute()
    root.mkdir(parents=True,exist_ok=False)
    rows=[]
    for split in ('train','validation'):
        for source in ('plantvillage','plantseg'):
            for label in LABELS:
                key=f'{source}-{split}-{label}';path=root/f'{key}.png'
                Image.new('RGB',(72,80),(20+len(rows)*12,60,100)).save(path)
                rows.append(dict(image_id=key,group_id=key,dataset_id=source,split=split,
                    label_id=label,eligibility='leaf',image_path=path.name,
                    image_sha256=hashlib.sha256(path.read_bytes()).hexdigest()))
    base=dict(schema_version=1,synthetic=True,workflow='automatic_leaf_whole_image_v1',
              input_kind='whole_image',image_root=str(root),labels=list(LABELS),source_cohort_sha256='a'*64)
    for name,items in (('source',rows),('validation',[r for r in rows if r['split']=='validation'])):
        (root/f'{name}.json').write_text(json.dumps(dict(base,items=items),indent=2)+'\n')
    started=time.perf_counter()
    fit=fit_investigator(root/'source.json',root/'fit',encoder_weights=None,epochs=1,policy_epochs=1,
                         batch_size=6,image_size=64,threads=1,synthetic=True,deadline=time.time()+120)
    model,meta=load_investigator_checkpoint(root/'fit/selected.pt')
    policies={}
    for policy in ('learned','random','fixed','preview_contrast'):
        result=predict_investigator(root/'validation.json',root/'fit/selected.pt',root/policy,
                                   policy=policy,synthetic=True,threads=1)
        report=evaluate_investigator(root/'validation.json',root/policy/'predictions.jsonl',
                                    root/policy/'metrics.json',synthetic=True)
        if not report['complete'] or result['errors']:
            raise RuntimeError('generated integration did not complete cleanly')
        policies[policy]=dict(records=result['records'],errors=result['errors'],complete=report['complete'])
    result=dict(synthetic=True,claim='engineering execution only; not disease accuracy',
        fit_complete=fit['complete'],parameters=sum(p.numel() for p in model.parameters()),
        checkpoint_sha256=meta['checkpoint_sha256'],policies=policies,
        elapsed_seconds=time.perf_counter()-started,python=platform.python_version(),torch=torch.__version__)
    (root/'engineering_check.json').write_text(json.dumps(result,indent=2)+'\n')
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('output')
    print(json.dumps(check(parser.parse_args().output),indent=2))
