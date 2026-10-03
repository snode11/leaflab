"""Fixed-budget source-only pixel fits; immutable checkpoints and held predictions."""
import hashlib
from importlib import import_module
import io
import json
import math
from pathlib import Path
import platform
import re
import shutil
import time

from .data import LABELS,SOURCES
from .challenger_train import make_folds
from .relative_train import _items_sha,ENCODER_SHA256
from .train import _sha,_atomic,_json_bytes

METHOD_ID='leaf_cross_source_fit_v1'
PREDICTION_METHOD='leaf_cross_source_prediction_v1'
ARMS=('frozen','finetune','supcon','cross_source')
FINAL_SEEDS=(20260926,20260927,20260928)
RECIPE=dict(epochs=20,image_size=224,batch_size=12,seed=20260926,head_lr=.001,encoder_lr=.0001,
            weight_decay=.0001,temperature=.1,contrastive_coefficient=.1,threads=2)


def code_hashes():
    names=('cross_source_train.py','cross_source_data.py','cross_source_model.py','challenger.py',
           'challenger_train.py','investigator.py','investigator_gpu_train.py','relative_train.py','data.py','train.py')
    return {name:_sha(import_module(f'{__package__}.{name[:-3]}').__file__) for name in names}


def _config(arm,fold,device,synthetic,epochs,image_size,max_seconds,seed=20260926):
    if arm not in ARMS or (fold is not None and (type(fold) is not int or fold not in range(3))):
        raise ValueError('known arm and fold 0..2 or None required')
    if type(synthetic) is not bool or type(epochs) is not int or epochs<1 or type(image_size) is not int or not 64<=image_size<=512:
        raise ValueError('valid flag/epochs/image size required')
    if not synthetic and (epochs,image_size)!=(20,224):raise ValueError('fixed real recipe required')
    if device not in ('cpu','cuda'):raise ValueError('device must be cpu or cuda')
    if type(max_seconds) not in (int,float) or not math.isfinite(max_seconds) or not 0<max_seconds<=3600:
        raise ValueError('positive finite max_seconds at most 3600 required')
    if type(seed) is not int or seed not in FINAL_SEEDS or (fold is not None and seed!=20260926):
        raise ValueError('approved final seeds only; development folds require base seed')
    return dict(RECIPE,epochs=epochs,image_size=image_size,device=device,seed=seed,fold_seed=20260926)


def _device(name):
    import torch
    if name=='cuda' and not torch.cuda.is_available():raise ValueError('requested CUDA unavailable; no fallback')
    return torch.device(name)


def _check_time(deadline,device):
    if device.type=='cuda':
        import torch
        torch.cuda.synchronize(device)
    if time.monotonic()>=deadline:raise TimeoutError('cross-source fit/predict deadline reached')


def batch_loss(outputs,labels,sources,groups,*,arm):
    from torch.nn import functional as F
    classification=(F.cross_entropy(outputs['preview_logits'],labels)+F.cross_entropy(outputs['detail_logits'],labels))*.5
    if arm in ('supcon','cross_source'):
        from .cross_source_model import contrastive_loss
        return classification+.1*contrastive_loss(outputs['embedding'],labels,sources,groups,mode=arm,temperature=.1)
    return classification


def _views(records,image_size,device,deadline):
    import torch
    from .cross_source_data import image_views
    values=[]
    for record in records:
        _check_time(deadline,device)
        if _sha(record['path'])!=record['item']['image_sha256']:raise ValueError('image bytes changed before use')
        values.append(image_views(record['path'],image_size=image_size))
        if _sha(record['path'])!=record['item']['image_sha256']:raise ValueError('image bytes changed during use')
    return torch.stack(values).to(device=device,dtype=torch.float32)


def _predict(model,records,metadata,device,deadline):
    import torch
    rows=[];model.eval();started=time.monotonic()
    with torch.inference_mode():
        for start in range(0,len(records),12):
            part=records[start:start+12]
            scores=model(_views(part,metadata['config']['image_size'],device,deadline))['fusion_probs']
            if (scores.shape!=(len(part),3) or not torch.isfinite(scores).all() or (scores<0).any()
                    or not torch.allclose(scores.sum(1),torch.ones(len(part),device=device),atol=1e-5)):
                raise ValueError('finite normalized fusion probabilities required')
            scores=scores.cpu()
            for i,record in enumerate(part):
                rows.append(dict(schema_version=1,method_id=PREDICTION_METHOD,synthetic=metadata['synthetic'],
                    arm=metadata['arm'],fold=metadata['fold'],labels=list(LABELS),
                    **{key:record['item'][key] for key in ('image_id','dataset_id','group_id','image_sha256','label_id','split')},
                    probabilities=scores[i].tolist(),predicted_label=LABELS[int(scores[i].argmax())]))
            _check_time(deadline,device)
    return rows,time.monotonic()-started


def fit_cross_source(source_manifest,encoder_weights,output_dir,*,arm,fold=None,image_root=None,
                     device='cpu',synthetic=False,epochs=20,image_size=224,max_seconds=3600,seed=20260926):
    config=_config(arm,fold,device,synthetic,epochs,image_size,max_seconds,seed)
    started=time.monotonic();deadline=started+max_seconds;target=_device(device)
    out=Path(output_dir).absolute()
    if out.exists() or out.is_symlink() or out.resolve()!=out:raise ValueError('fresh nonsymlink output required')
    encoder_sha=_sha(encoder_weights) if encoder_weights is not None else None
    if encoder_sha!=ENCODER_SHA256 and not (synthetic and encoder_sha is None):raise ValueError('pinned local initializer required')
    from .cross_source_data import admit_source,balanced_batches
    from .cross_source_model import build_cross_source_model
    document,source_sha,records=admit_source(source_manifest,image_root=image_root,synthetic=synthetic)
    records=sorted(records,key=lambda record:record['item']['image_id'])
    folds=make_folds(document['items'],seed=config['fold_seed'])
    fitting=[r for r in records if r['item']['split']=='train' and (fold is None or folds[r['item']['image_id']]!=fold)]
    held=[r for r in records if (r['item']['split']=='validation' if fold is None else
                                r['item']['split']=='train' and folds[r['item']['image_id']]==fold)]
    fit_items=[r['item'] for r in fitting];held_items=[r['item'] for r in held]
    if not fitting or not held or {r['group_id'] for r in fit_items}&{r['group_id'] for r in held_items}:
        raise ValueError('nonempty disjoint fit/held groups required')
    steps=math.ceil(len(fitting)/12)
    schedules=[balanced_batches(fit_items,seed=config['seed']+epoch,steps=steps) for epoch in range(epochs)]
    codes=code_hashes();existing=out
    while not existing.exists():existing=existing.parent
    if shutil.disk_usage(existing).free<15*2**30:raise ValueError('at least 15 GiB free required')
    _check_time(deadline,target)
    import torch
    from .investigator_gpu_train import _precision_policy
    old_threads=torch.get_num_threads();cuda_ids=[torch.cuda.current_device()] if device=='cuda' else []
    out.mkdir(parents=True,exist_ok=False)
    try:
        torch.set_num_threads(2)
        with torch.random.fork_rng(devices=cuda_ids),_precision_policy(target):
            model_seed=config['seed']+(3 if fold is None else fold)
            torch.manual_seed(model_seed)
            model=build_cross_source_model(encoder_weights,arm=arm,synthetic=synthetic,seed=model_seed).to(device=target,dtype=torch.float32)
            heads=list(model.head_parameters());encoder=list(model.encoder_parameters())
            if not heads or set(map(id,heads))&set(map(id,encoder)):raise ValueError('disjoint nonempty head parameter group required')
            groups=[dict(params=heads,lr=.001)]
            if encoder:groups.append(dict(params=encoder,lr=.0001))
            optimizer=torch.optim.AdamW(groups,weight_decay=.0001);history=[]
            for epoch,batches in enumerate(schedules):
                model.train();total=0.
                for indices in batches:
                    batch=[fitting[index] for index in indices]
                    views=_views(batch,image_size,target,deadline)
                    labels=torch.tensor([LABELS.index(r['item']['label_id']) for r in batch],device=target)
                    sources=torch.tensor([SOURCES.index(r['item']['dataset_id']) for r in batch],device=target)
                    specimen_groups=[r['item']['group_id'] for r in batch]
                    optimizer.zero_grad(set_to_none=True)
                    loss=batch_loss(model(views),labels,sources,specimen_groups,arm=arm)
                    if not torch.isfinite(loss):raise ValueError('nonfinite training loss')
                    loss.backward()
                    if any(p.grad is not None and not torch.isfinite(p.grad).all() for p in heads+encoder):
                        raise ValueError('nonfinite training gradient')
                    optimizer.step();total+=float(loss.detach());_check_time(deadline,target)
                history.append(dict(epoch=epoch+1,steps=len(batches),loss=total/len(batches)))
            metadata=dict(schema_version=1,method_id=METHOD_ID,complete=True,synthetic=synthetic,arm=arm,fold=fold,
                labels=list(LABELS),config=config,source_manifest_sha256=source_sha,source_items_sha256=_items_sha(document['items']),
                fit_items_sha256=_items_sha(fit_items),held_items_sha256=_items_sha(held_items),
                fit_image_ids=[r['image_id'] for r in fit_items],held_image_ids=[r['image_id'] for r in held_items],
                fold_assignments_sha256=hashlib.sha256(_json_bytes(folds)).hexdigest(),encoder_sha256=encoder_sha,
                code_sha256s=codes,parameter_count=sum(p.numel() for p in heads+encoder),
                total_parameters=sum(p.numel() for p in model.parameters()),model_seed=model_seed,
                batch_schedule_sha256=hashlib.sha256(_json_bytes(schedules)).hexdigest(),
                environment=dict(python=platform.python_version(),torch=str(torch.__version__),device=device,
                    precision='float32',amp=False,tf32=False,threads=2))
            predictions,prediction_seconds=_predict(model,held,metadata,target,deadline)
            state={key:value.detach().cpu().clone() for key,value in model.state_dict().items()}
            if any(not torch.isfinite(value).all() for value in state.values()):raise ValueError('nonfinite selected state')
            # Recheck input authority after all fitting/prediction, before success.
            final_document,final_sha,_=admit_source(source_manifest,image_root=image_root,synthetic=synthetic)
            if (source_sha!=final_sha or _items_sha(document['items'])!=_items_sha(final_document['items']) or code_hashes()!=codes
                    or (encoder_weights is not None and _sha(encoder_weights)!=encoder_sha)):
                raise ValueError('source/initializer/code binding changed')
            _check_time(deadline,target)
            _atomic(out/'selected.pt',lambda f:torch.save(dict(metadata=metadata,model_state=state),f))
            _atomic(out/'history.json',lambda f:f.write(_json_bytes(dict(history=history,config=config))))
            _atomic(out/'held_predictions.jsonl',lambda f:f.write(b''.join(
                (json.dumps(row,sort_keys=True,allow_nan=False)+'\n').encode() for row in predictions)))
            if sum(p.stat().st_size for p in out.iterdir())>100*2**20:raise ValueError('fit artifacts exceed 100 MiB')
            _check_time(deadline,target)
            outputs={name:_sha(out/name) for name in ('selected.pt','history.json','held_predictions.jsonl')}
            receipt=dict(metadata,outputs=outputs,selected_checkpoint_sha256=outputs['selected.pt'],
                         elapsed_seconds=time.monotonic()-started,prediction_seconds=prediction_seconds,
                         prediction_timing_scope='held image decode + ten-view construction + forward; no training',
                         checkpoint_bytes=(out/'selected.pt').stat().st_size)
            _atomic(out/'receipt.json',lambda f:f.write(_json_bytes(receipt)))
            return receipt
    finally:torch.set_num_threads(old_threads)


def load_cross_source(checkpoint_path,*,device='cpu'):
    if device not in ('cpu','cuda'):raise ValueError('device must be cpu or cuda')
    target=_device(device)
    import torch
    from .cross_source_model import build_cross_source_model
    path=Path(checkpoint_path);raw=path.read_bytes();digest=hashlib.sha256(raw).hexdigest()
    receipt=json.loads((path.parent/'receipt.json').read_text())
    if (type(receipt) is not dict or receipt.get('complete') is not True or receipt.get('method_id')!=METHOD_ID
            or receipt.get('selected_checkpoint_sha256')!=digest or receipt.get('outputs',{}).get(path.name)!=digest):
        raise ValueError('complete checkpoint receipt/checksum required')
    payload=torch.load(io.BytesIO(raw),weights_only=True,map_location='cpu')
    if type(payload) is not dict or set(payload)!={'metadata','model_state'} or type(payload['metadata']) is not dict:
        raise ValueError('full-state checkpoint schema required')
    meta=payload['metadata'];config=meta.get('config',{})
    if (meta.get('schema_version')!=1 or meta.get('method_id')!=METHOD_ID or meta.get('complete') is not True
            or meta.get('labels')!=list(LABELS) or meta.get('code_sha256s')!=code_hashes()
            or any(receipt.get(key)!=value for key,value in meta.items())):
        raise ValueError('checkpoint metadata/receipt authority mismatch')
    expected=_config(meta['arm'],meta['fold'],config.get('device'),meta['synthetic'],config.get('epochs'),config.get('image_size'),3600,config.get('seed'))
    normalized=dict(config)
    if 'fold_seed' not in normalized and config.get('seed')==20260926:normalized['fold_seed']=20260926
    if normalized!=expected or meta.get('model_seed')!=config['seed']+(3 if meta['fold'] is None else meta['fold']):
        raise ValueError('fixed recipe/model seed mismatch')
    if meta.get('encoder_sha256')!=ENCODER_SHA256 and not (meta['synthetic'] and meta.get('encoder_sha256') is None):
        raise ValueError('pinned initializer provenance required')
    for key in ('source_manifest_sha256','source_items_sha256','fit_items_sha256','held_items_sha256','fold_assignments_sha256','batch_schedule_sha256'):
        if type(meta.get(key)) is not str or re.fullmatch('[0-9a-f]{64}',meta[key]) is None:raise ValueError('checkpoint digest malformed')
    fit=meta.get('fit_image_ids');held=meta.get('held_image_ids')
    if (type(fit) is not list or type(held) is not list or not fit or not held
            or any(type(x) is not str or not x for x in fit+held) or len(set(fit))!=len(fit) or len(set(held))!=len(held)
            or set(fit)&set(held)):raise ValueError('disjoint unique fit/held IDs required')
    with torch.random.fork_rng(devices=[]):
        # Architecture only; real initializer ancestry authenticated above.
        model=build_cross_source_model(None,arm=meta['arm'],synthetic=True,seed=meta['model_seed'])
    expected_state=model.state_dict();state=payload['model_state']
    if type(state) is not dict or set(state)!=set(expected_state):raise ValueError('complete model state required')
    for key,value in state.items():
        if (not isinstance(value,torch.Tensor) or value.dtype!=expected_state[key].dtype
                or value.shape!=expected_state[key].shape or not torch.isfinite(value).all()):
            raise ValueError('finite matching full-state tensors required')
    model.load_state_dict(state,strict=True)
    model.synthetic=meta['synthetic']
    model=model.to(device=target,dtype=torch.float32).eval()
    if (sum(p.numel() for p in model.parameters())!=meta.get('total_parameters')
            or sum(p.numel() for p in model.parameters() if p.requires_grad)!=meta.get('parameter_count')):
        raise ValueError('parameter count mismatch')
    return model,dict(meta,checkpoint_sha256=digest)
