"""Finite source-fit workflow. Native entry is Linux/CUDA-only; no hidden retries."""
import hashlib
import json
import random
import time
from pathlib import Path

from .data import SCHEMA, LABELS, fit_rows, asset

CONFIG = dict(seed=17,scorer_epochs=20,scorer_lr=.001,scorer_batch=16,
    adapter_epochs=3,adapter_lr=.0001,accumulation=8,rank=8,alpha=16,
    conditions=['whole_lora','grid_lora','random_lora','visual_lora','region_lora'],
    selection='prespecified_region_lora')


def json_bytes(value):
    return (json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()


def execution_order(config):
    """Prespecified deployment arm first; independent identical resets keep controls."""
    return ['region_lora']+[c for c in config['conditions'] if c!='region_lora']


def check_manifest(manifest):
    if manifest.get('schema') != SCHEMA or manifest.get('kind') not in ('real','generated'):
        raise ValueError('unknown manifest')
    rows = fit_rows(manifest)
    if not rows or set(r['label_id'] for r in rows) != set(LABELS):
        raise ValueError('all three fit labels required')
    ids=set(); groups={}; digests={}
    for row in manifest['items']:
        key=(row['dataset_id'],row['image_id'])
        expected='fit' if row['split']=='train' else 'audit' if row['dataset_id']=='plantseg' else 'calibration'
        if key in ids or row['split'] not in ('train','validation') or row['role'] != expected or row['label_id'] not in LABELS:
            raise ValueError('manifest role/identity mismatch')
        ids.add(key)
        group=(row['dataset_id'],row['group_id'])
        if groups.setdefault(group,row['split']) != row['split']:
            raise ValueError('group leakage')
        for reference in (row['image'],row['prepared_image']):
            asset(reference['path'],reference['sha256'],reference['root'])
            if reference['root'] not in ('source','native') or digests.setdefault(reference['sha256'],row['split']) != row['split']:
                raise ValueError('image leakage or unknown root')
        if row['mask'] is not None:
            if row['role']!='fit' or row['dataset_id']!='plantseg':
                raise ValueError('mask is not source-training annotation')
            asset(row['mask']['path'],row['mask']['sha256'],'native')
        elif row['role']=='fit' and row['dataset_id']=='plantseg':
            raise ValueError('source annotation missing')
    counts=dict(fit_images=len(rows),masked_fit=len(fit_rows(manifest,masked=True)),
        audit=sum(r['role']=='audit' for r in manifest['items']),
        calibration=sum(r['role']=='calibration' for r in manifest['items']))
    if manifest['kind']=='real' and counts != dict(fit_images=580,masked_fit=154,audit=19,calibration=119):
        raise ValueError('admitted source cohort changed')
    return counts


def load_image(reference, roots, *, mask=False):
    from io import BytesIO
    from PIL import Image
    asset(reference['path'],reference['sha256'],reference['root'])
    root=Path(roots[reference['root']]).resolve(strict=True)
    path=root/reference['path']
    if path.resolve(strict=True)!=path or not path.is_file() or path.stat().st_size>32*1024**2:
        raise ValueError('unsafe or oversized image asset')
    raw=path.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=reference['sha256']:
        raise ValueError('image asset hash mismatch')
    with Image.open(BytesIO(raw)) as image:
        if image.width*image.height>20_000_000 or getattr(image,'n_frames',1)!=1 or image.getexif().get(274,1)!=1:
            raise ValueError('ambiguous image geometry')
        image.load()
        return image.convert('L' if mask else 'RGB')


def fit_scorer(scorer, pairs, *, epochs, device, config=CONFIG):
    import torch
    from .geometry import mask_grid
    from .native import pixels
    from .model import scorer_loss
    if not pairs:
        raise ValueError('no training annotations')
    prepared=[(pixels(image),torch.tensor(mask_grid(mask,image.size))) for image,mask in pairs]
    optimizer=torch.optim.Adam(scorer.parameters(),lr=config['scorer_lr'])
    scorer.train(); losses=[]
    for epoch in range(epochs):
        order=list(range(len(prepared))); random.Random(config['seed']+epoch).shuffle(order)
        for start in range(0,len(order),config['scorer_batch']):
            batch=[prepared[i] for i in order[start:start+config['scorer_batch']]]
            x=torch.stack([p[0] for p in batch]).to(device);y=torch.stack([p[1] for p in batch]).to(device)
            optimizer.zero_grad(set_to_none=True);loss=scorer_loss(scorer(x),y)
            if not torch.isfinite(loss):
                raise ValueError('nonfinite scorer loss')
            loss.backward();optimizer.step();losses.append(float(loss.detach()))
    scorer.eval();scorer.requires_grad_(False)
    return losses


def execution_tag(recognizer):
    if not hasattr(recognizer,'backward_batch'):
        return 'generated_serial'
    model=getattr(getattr(recognizer,'runtime',None),'model',None)
    if getattr(model,'_leaflab_patch_layout',None)=='linear_fp32_accumulation':
        return 'microbatch8_equal_image_loss_linear_patch_fp32_v4'
    if getattr(model,'_leaflab_patch_layout',None)=='channels_last_3d':
        return 'microbatch8_equal_image_loss_channels_last_3d_v4'
    return 'microbatch8_equal_image_loss_no_recompute_v3'


def fit_conditions(recognizer, fit, evaluation, loader, out, manifest_sha, *, kind, config=CONFIG, manifest=None, carried=None):
    """The exact same orchestrator is exercised by a tiny generated consumer."""
    import torch
    from .native import checkpoint,restore
    out=Path(out)
    out.mkdir(parents=True,exist_ok=True)
    if any(out.iterdir()):
        raise FileExistsError('fresh output directory required; no implicit resume')
    execution=execution_tag(recognizer)
    order=execution_order(config) if kind=='real' else config['conditions']
    (out/'started.json').write_bytes(json_bytes(dict(kind=kind,config=config,manifest_sha256=manifest_sha,execution=execution,execution_order=order)))
    if manifest is not None:
        (out/'manifest.json').write_bytes(json_bytes(manifest))
    initial=checkpoint(recognizer.adapters,recognizer.scorer,'region_lora',manifest_sha)
    result=dict(kind=kind,fit_images=len(fit),evaluation_images=len(evaluation),conditions={},execution=execution,
        condition_executions={},
        selection=config['selection'],manifest_sha256=manifest_sha,
        limitation='Source validation/development only; no unexposed test or calibrated rejection.')
    progress=dict(kind=kind,stage='starting',fit_total=len(fit)*config['adapter_epochs'],evaluation_total=len(evaluation))
    def report(**values):
        progress.update(values,observed_epoch=time.time())
        temporary=out/'progress.tmp'
        temporary.write_bytes(json_bytes(progress));temporary.replace(out/'progress.json')
        print(json.dumps(progress,sort_keys=True),flush=True)
    try:
        if carried is not None:
            from .continuation import file_record
            import shutil
            pins={row['path']:row for row in carried['receipt']['files']}
            for condition,value in carried['conditions'].items():
                for suffix in ('.pt','.json'):
                    name=condition+suffix
                    if file_record(carried['root'],name)!=pins[name]:raise ValueError('completed source changed before copy')
                    shutil.copyfile(carried['root']/name,out/name)
                    if file_record(out,name)!=pins[name]:raise ValueError('completed copy checksum mismatch')
                result['conditions'][condition]=value
                result['condition_executions'][condition]=dict(execution=carried['execution'],reused=True)
            (out/'completed-carry.json').write_bytes(json_bytes(carried['receipt']))
        for condition in order:
            if condition in result['conditions']:continue
            restore(initial,recognizer.adapters,recognizer.scorer,'region_lora',manifest_sha)
            recognizer.condition=condition
            parameters=[p for a in recognizer.adapters for p in (a.a,a.b)]
            optimizer=torch.optim.AdamW(parameters,lr=config['adapter_lr'],weight_decay=0.)
            losses=[]
            started=time.monotonic()
            if kind=='real':torch.cuda.reset_peak_memory_stats()
            report(stage='training',condition=condition,fit_steps=0,evaluation_done=0)
            for epoch in range(config['adapter_epochs']):
                order=list(fit);random.Random(config['seed']+epoch).shuffle(order)
                for start in range(0,len(order),config['accumulation']):
                    batch=order[start:start+config['accumulation']]
                    optimizer.zero_grad(set_to_none=True)
                    if hasattr(recognizer,'backward_batch'):
                        losses.extend(recognizer.backward_batch([loader(row) for row in batch],
                            [row['label_id'] for row in batch],len(batch)))
                    else:
                        for row in batch:
                            losses.append(recognizer.backward(loader(row),row['label_id'],len(batch)))
                    norm=torch.nn.utils.clip_grad_norm_(parameters,1.,error_if_nonfinite=True)
                    optimizer.step()
                    if start==0 or (start//config['accumulation'])%10==0 or start+len(batch)==len(order):
                        report(fit_steps=len(losses),epoch=epoch+1,loss=losses[-1],train_seconds=time.monotonic()-started)
            train_seconds=time.monotonic()-started
            weights=checkpoint(recognizer.adapters,recognizer.scorer,condition,manifest_sha)
            torch.save(weights,out/(condition+'.pt'))
            rows=[]
            evaluation_started=time.monotonic()
            report(stage='evaluation',fit_steps=len(losses),evaluation_done=0)
            for row in evaluation:
                prediction=recognizer.predict(loader(row))
                rows.append(dict(image_id=row['image_id'],role=row['role'],truth=row['label_id'],**prediction))
                if len(rows)%20==0:report(evaluation_done=len(rows))
            result['conditions'][condition]=dict(train_steps=len(losses),final_loss=losses[-1],
                train_seconds=train_seconds,evaluation_seconds=time.monotonic()-evaluation_started,
                trainable_parameters=sum(p.numel() for p in parameters),
                peak_cuda_bytes=torch.cuda.max_memory_allocated() if kind=='real' else None,
                correct=sum(r['label']==r['truth'] for r in rows),invalid=sum(r['label'] is None for r in rows),rows=rows)
            (out/(condition+'.json')).write_bytes(json_bytes(result['conditions'][condition]))
            result['condition_executions'][condition]=dict(execution=execution,reused=False)
            report(stage='condition_completed',evaluation_done=len(rows))
        report(stage='completed')
        (out/'completed.json').write_bytes(json_bytes(result))
        inventory=[dict(path=p.name,bytes=p.stat().st_size,sha256=hashlib.sha256(p.read_bytes()).hexdigest())
                   for p in sorted(out.iterdir()) if p.is_file()]
        (out/'inventory.json').write_bytes(json_bytes(dict(kind=kind,files=inventory)))
        return result
    except BaseException as exc:
        (out/'failed.json').write_bytes(json_bytes(dict(kind=kind,error_type=type(exc).__name__,error=str(exc))))
        raise


def run_native(manifest, roots, snapshot, out, *, completed_from=None, completed_receipt=None):
    import sys
    if sys.platform!='linux' or manifest.get('kind')!='real':
        raise ValueError('real execution requires the authorized Linux GPU host')
    check_manifest(manifest)
    if Path(out).exists() and any(Path(out).iterdir()):
        raise FileExistsError('fresh output directory required')
    journal=Path(str(out)+'.preparation.json')
    journal.parent.mkdir(parents=True,exist_ok=True)
    state=dict(kind='real',stage='input_verification',manifest_sha256=hashlib.sha256(json_bytes(manifest)).hexdigest())
    with journal.open('xb') as stream:
        stream.write(json_bytes(state))
    try:
        carried=None
        if (completed_from is None)!=(completed_receipt is None):
            raise ValueError('both completed source and receipt are required')
        if completed_from is not None:
            from .continuation import read_completed
            carried=read_completed(completed_from,completed_receipt,state['manifest_sha256'])
        # Verify every actual input before allocating the large model. Do not read audit masks.
        for row in manifest['items']:
            image=load_image(row['image'],roots)
            if row['mask'] is not None:
                mask=load_image(row['mask'],roots,mask=True)
                if image.size!=mask.size:
                    raise ValueError('training mask geometry mismatch')
        from .native import NativeRecognizer
        state['stage']='native_entry';journal.write_bytes(json_bytes(state))
        recognizer=NativeRecognizer.from_local(snapshot)
        if carried is not None:
            from .continuation import read_completed,reuse_scorer
            carried=read_completed(completed_from,completed_receipt,state['manifest_sha256'])
            condition=next(iter(carried['conditions']))
            reuse_scorer(recognizer,carried['root']/(condition+'.pt'),condition,state['manifest_sha256'])
            state.update(stage='adapter_fit',scorer_reused_from=str(carried['root']),completed_conditions=list(carried['conditions']))
        else:
            pairs=[(load_image(r['image'],roots),load_image(r['mask'],roots,mask=True)) for r in fit_rows(manifest,masked=True)]
            state['stage']='scorer_fit';journal.write_bytes(json_bytes(state))
            losses=fit_scorer(recognizer.scorer,pairs,epochs=CONFIG['scorer_epochs'],device=recognizer.runtime.device)
            del pairs
            state.update(stage='adapter_fit',scorer_steps=len(losses),scorer_final_loss=losses[-1])
        journal.write_bytes(json_bytes(state))
        result=fit_conditions(recognizer,fit_rows(manifest),[r for r in manifest['items'] if r['role']!='fit'],
            lambda r:load_image(r['image'],roots),out,state['manifest_sha256'],kind='real',manifest=manifest,carried=carried)
        state['stage']='completed';journal.write_bytes(json_bytes(state))
        return result
    except BaseException as exc:
        state.update(error_type=type(exc).__name__,error=str(exc));journal.write_bytes(json_bytes(state))
        raise


def run_generated(out):
    """Small, explicitly synthetic pipeline exercise; never a scientific result."""
    import torch
    from PIL import Image
    from .model import GatedLoRA,RegionScorer
    from .native import pixels
    torch.manual_seed(17)
    class Tiny:
        def __init__(self):
            self.scorer=RegionScorer();self.adapters=[GatedLoRA(torch.nn.Linear(3,3))]
        def backward(self,image,label,divisor):
            a=self.adapters[0];a.set_gate(torch.ones(1,1))
            x=pixels(image).mean((-2,-1)).reshape(1,1,3)
            loss=torch.nn.functional.cross_entropy(a(x).reshape(1,3),torch.tensor([LABELS.index(label)]))
            (loss/divisor).backward();a.clear_gate();return float(loss.detach())
        def predict(self,image):
            a=self.adapters[0];a.set_gate(torch.ones(1,1))
            with torch.no_grad():
                result=LABELS[a(pixels(image).mean((-2,-1)).reshape(1,1,3)).argmax().item()]
            a.clear_gate();return dict(label=result,raw=result,regions=[],method='generated_tiny_only')
    recognizer=Tiny()
    images=[Image.new('RGB',(32,32),color) for color in ('red','green','blue')]
    fit_scorer(recognizer.scorer,[(im,Image.new('L',im.size,255)) for im in images],epochs=1,device='cpu')
    rows=[dict(image_id=str(i),label_id=label,role='fit') for i,label in enumerate(LABELS)]
    return fit_conditions(recognizer,rows,[dict(r,role='calibration') for r in rows],
        lambda row:images[int(row['image_id'])],out,'0'*64,kind='generated',config=dict(CONFIG,adapter_epochs=1))
