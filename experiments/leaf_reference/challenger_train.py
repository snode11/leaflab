"""Source-only fixed-feature heads and group-out-of-fold correction training."""
import argparse
from collections import defaultdict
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
from .relative_train import training_weights,_items_sha,ENCODER_SHA256
from .train import _atomic,_json_bytes,_sha

METHOD_ID='leaf_challenger_heads_v1'
RECIPE=dict(epochs=40,gate_epochs=80,batch_size=32,learning_rate=.001,
            weight_decay=.0001,seed=20260925,threads=2)
CODE_NAMES=('challenger.py','challenger_train.py','challenger_features.py',
            'relative_train.py','data.py','train.py')


def code_hashes():
    return {name:_sha(import_module(f'{__package__}.{name[:-3]}').__file__) for name in CODE_NAMES}


def _config(synthetic,**config):
    if type(synthetic) is not bool:raise ValueError('explicit synthetic flag required')
    for key in ('epochs','gate_epochs','batch_size','threads'):
        if type(config[key]) is not int or config[key]<1:raise ValueError(f'positive integer {key} required')
    if type(config['seed']) is not int or not 0<=config['seed']<2**32:raise ValueError('valid seed required')
    for key in ('learning_rate','weight_decay'):
        value=config[key]
        if type(value) not in (float,int) or not math.isfinite(value) or value<0 or (key=='learning_rate' and value==0):
            raise ValueError(f'finite valid {key} required')
    if not synthetic and config!=RECIPE:raise ValueError('real source fit requires fixed recipe')
    return config


def make_folds(items,*,seed):
    """Three deterministic folds; entire declared groups stay together."""
    groups={};seen=set();cells=defaultdict(dict)
    for item in items:
        identity=item['image_id'];group=item['group_id']
        signature=(item['dataset_id'],item['label_id'],item['split'])
        if identity in seen or not identity or not group:raise ValueError('unique image/group identities required')
        seen.add(identity)
        if group in groups and groups[group]!=signature:raise ValueError('group crosses source, label or split')
        groups[group]=signature
        if signature[0] not in SOURCES or signature[1] not in LABELS or signature[2] not in ('train','validation'):
            raise ValueError('source train/validation rows only')
        if item['split']=='train':cells[signature[:2]].setdefault(group,[]).append(identity)
    if set(cells)!={(s,c) for s in SOURCES for c in LABELS}:raise ValueError('six source/class fold cells required')
    assignments={}
    for cell,members in sorted(cells.items()):
        if len(members)<3:raise ValueError('at least three training groups per source/class required for fold support')
        # Largest groups first; seeded stable tie order; balance image mass per cell.
        ordered=sorted(members,key=lambda g:(-len(members[g]),hashlib.sha256(f'{seed}:{g}'.encode()).hexdigest(),g))
        counts=[0,0,0]
        for group in ordered:
            fold=min(range(3),key=lambda f:(counts[f],f))
            for identity in sorted(members[group]):assignments[identity]=fold
            counts[fold]+=len(members[group])
    return assignments


def gate_examples(outputs,truth):
    """Labels affect only OOF targets; gate inputs are detached predictions."""
    import torch
    features=outputs['gate_features'].detach().clone()
    target=((outputs['fusion_probs'].argmax(1)==truth).float()
            -(outputs['preview_logits'].argmax(1)==truth).float()).detach()
    if not torch.isfinite(features).all() or not torch.isfinite(target).all():raise ValueError('finite gate examples required')
    return features,target


def _check_time(deadline):
    if time.monotonic()>=deadline:raise TimeoutError('challenger fit deadline reached; no complete receipt')


def _fit_base(model,overview,regions,rows,config,deadline):
    import torch
    from torch.nn import functional as F
    weights=training_weights(rows)
    y=torch.tensor([LABELS.index(r['label_id']) for r in rows])
    w=torch.tensor([weights[r['image_id']] for r in rows])
    for p in model.gate_parameters():p.requires_grad_(False)
    optimizer=torch.optim.AdamW(model.base_parameters(),lr=config['learning_rate'],weight_decay=config['weight_decay'])
    generator=torch.Generator().manual_seed(config['seed'])
    history=[];model.train()
    for epoch in range(config['epochs']):
        total=0.
        for indices in torch.randperm(len(rows),generator=generator).split(config['batch_size']):
            _check_time(deadline);optimizer.zero_grad(set_to_none=True)
            logits=model(overview[indices],regions[indices])
            loss=((F.cross_entropy(logits['preview_logits'],y[indices],reduction='none')
                   +F.cross_entropy(logits['detail_logits'],y[indices],reduction='none'))*.5*w[indices]).mean()
            if not torch.isfinite(loss):raise ValueError('nonfinite base loss')
            loss.backward();optimizer.step();total+=float(loss.detach())*len(indices)
        history.append(dict(epoch=epoch+1,weighted_loss=total/len(rows)))
    model.eval();return history


def _fit_gate(model,features,targets,config,deadline):
    import torch
    for parameter in model.base_parameters():parameter.requires_grad_(False);parameter.grad=None
    for parameter in model.gate_parameters():parameter.requires_grad_(True)
    optimizer=torch.optim.AdamW(model.gate_parameters(),lr=config['learning_rate'],weight_decay=config['weight_decay'])
    generator=torch.Generator().manual_seed(config['seed'])
    history=[];model.eval()
    for epoch in range(config['gate_epochs']):
        total=0.
        for indices in torch.randperm(len(targets),generator=generator).split(config['batch_size']):
            _check_time(deadline);optimizer.zero_grad(set_to_none=True)
            loss=(model.gate(features[indices])-targets[indices]).square().mean()
            if not torch.isfinite(loss):raise ValueError('nonfinite gate loss')
            loss.backward();optimizer.step();total+=float(loss.detach())*len(indices)
        history.append(dict(epoch=epoch+1,mse=total/len(targets)))
    return history


def fit_challenger(cache_path,output_dir,*,epochs=40,gate_epochs=80,batch_size=32,
                   learning_rate=.001,weight_decay=.0001,seed=20260925,threads=2,
                   max_seconds=900,synthetic=False):
    config=_config(synthetic,epochs=epochs,gate_epochs=gate_epochs,batch_size=batch_size,
                   learning_rate=learning_rate,weight_decay=weight_decay,seed=seed,threads=threads)
    if type(max_seconds) not in (int,float) or not math.isfinite(max_seconds) or not 0<max_seconds<=900:
        raise ValueError('max_seconds must be positive and at most 900')
    started=time.monotonic();deadline=started+max_seconds
    out=Path(output_dir).absolute()
    if out.exists() or out.is_symlink() or out.resolve()!=out:raise ValueError('fresh nonsymlink output required')
    from .challenger_features import load_feature_cache
    from .challenger import build_challenger
    payload,binding=load_feature_cache(cache_path,synthetic=synthetic)
    folds=make_folds(payload['items'],seed=seed)
    indexed=sorted([(i,r) for i,r in enumerate(payload['items']) if r['split']=='train'],key=lambda x:x[1]['image_id'])
    indices=[i for i,_ in indexed];rows=[r for _,r in indexed]
    import torch
    overview=payload['overview'][indices].detach();regions=payload['regions'][indices].detach()
    model_config=dict(feature_dim=payload['feature_dim'],hidden_dim=128)
    codes=code_hashes();existing=out
    while not existing.exists():existing=existing.parent
    if shutil.disk_usage(existing).free<15*2**30:raise ValueError('at least 15 GiB free disk required')
    _check_time(deadline);out.mkdir(parents=True,exist_ok=False)
    old_threads=torch.get_num_threads();history={};audit=[];oof_features=[];oof_targets=[]
    try:
        torch.set_num_threads(threads)
        with torch.random.fork_rng(devices=[]):
            for fold in range(3):
                fit=[i for i,r in enumerate(rows) if folds[r['image_id']]!=fold]
                held=[i for i,r in enumerate(rows) if folds[r['image_id']]==fold]
                torch.manual_seed(seed+fold)
                model=build_challenger(**model_config)
                history[f'fold_{fold}']=_fit_base(model,overview[fit],regions[fit],[rows[i] for i in fit],config,deadline)
                # Only the held-out fold contributes controller development rows.
                with torch.no_grad():
                    for batch in range(0,len(held),batch_size):
                        _check_time(deadline);part=held[batch:batch+batch_size]
                        outputs=model(overview[part],regions[part])
                        truth=torch.tensor([LABELS.index(rows[i]['label_id']) for i in part])
                        features,targets=gate_examples(outputs,truth)
                        oof_features.append(features);oof_targets.append(targets)
                        for j,i in enumerate(part):
                            audit.append(dict(image_id=rows[i]['image_id'],group_id=rows[i]['group_id'],
                                dataset_id=rows[i]['dataset_id'],split='train',fold=fold,
                                preview_correct=bool(outputs['preview_logits'][j].argmax()==truth[j]),
                                fusion_correct=bool(outputs['fusion_probs'][j].argmax()==truth[j]),target=float(targets[j])))
                del model
            if len(audit)!=len(rows) or {r['image_id'] for r in audit}!=set(folds):raise ValueError('OOF coverage mismatch')
            torch.manual_seed(seed+3)
            model=build_challenger(**model_config)
            history['final_base']=_fit_base(model,overview,regions,rows,config,deadline)
            history['gate']=_fit_gate(model,torch.cat(oof_features).detach(),torch.cat(oof_targets).detach(),config,deadline)
            state={key:value.detach().cpu().clone() for key,value in model.state_dict().items()}
            if any(not torch.isfinite(v).all() for v in state.values()):raise ValueError('nonfinite fitted head state')
            _,final_binding=load_feature_cache(cache_path,synthetic=synthetic)
            if binding!=final_binding or code_hashes()!=codes:raise ValueError('cache/code binding changed during fit')
            _check_time(deadline)
            metadata=dict(schema_version=1,method_id=METHOD_ID,complete=True,synthetic=synthetic,
                labels=list(LABELS),config=config,model_config=model_config,code_sha256s=codes,
                feature_code_sha256s=binding['code_sha256s'],image_size=payload['image_size'],feature_dim=payload['feature_dim'],
                parameter_count=sum(p.numel() for p in model.parameters()),folds=3,
                training_items_sha256=_items_sha(rows),fold_assignments_sha256=hashlib.sha256(_json_bytes(folds)).hexdigest(),
                **{key:binding[key] for key in ('cache_sha256','source_manifest_sha256','source_items_sha256','encoder_sha256')},
                environment=dict(python=platform.python_version(),torch=str(torch.__version__),device='cpu',threads=threads),
                limitation='Fixed ImageNet features; OOF-to-final-head shift; source validation is exposed development evidence.')
            _atomic(out/'history.json',lambda f:f.write(_json_bytes(history)))
            _atomic(out/'oof.jsonl',lambda f:f.write(b''.join(
                (json.dumps(r,sort_keys=True,allow_nan=False)+'\n').encode()
                for r in sorted(audit,key=lambda r:r['image_id']))))
            _atomic(out/'selected.pt',lambda f:torch.save(dict(schema_version=1,method_id=METHOD_ID,metadata=metadata,state_dict=state),f))
            if sum(p.stat().st_size for p in out.iterdir())>250*2**20:raise ValueError('artifact size exceeds 250 MiB cap')
            _check_time(deadline)
            receipt=dict(schema_version=1,method_id=METHOD_ID,complete=True,synthetic=synthetic,
                         cache_sha256=binding['cache_sha256'],elapsed_seconds=time.monotonic()-started,
                         outputs={name:_sha(out/name) for name in ('selected.pt','history.json','oof.jsonl')})
            _atomic(out/'receipt.json',lambda f:f.write(_json_bytes(receipt)))
            return receipt
    finally:torch.set_num_threads(old_threads)


def load_challenger(checkpoint_path):
    """Load a complete checksum-bound head artifact; never acquire an encoder."""
    import torch
    from .challenger import build_challenger
    path=Path(checkpoint_path);raw=path.read_bytes();digest=hashlib.sha256(raw).hexdigest()
    receipt=json.loads((path.parent/'receipt.json').read_text())
    if receipt.get('complete') is not True or receipt.get('method_id')!=METHOD_ID or receipt.get('outputs',{}).get(path.name)!=digest:
        raise ValueError('complete checkpoint receipt/binding required')
    payload=torch.load(io.BytesIO(raw),map_location='cpu',weights_only=True)
    if set(payload)!={'schema_version','method_id','metadata','state_dict'} or payload['schema_version']!=1 or payload['method_id']!=METHOD_ID:
        raise ValueError('checkpoint schema mismatch')
    metadata=payload['metadata']
    if (metadata.get('complete') is not True or metadata.get('schema_version')!=1 or metadata.get('method_id')!=METHOD_ID
            or metadata.get('labels')!=list(LABELS) or type(metadata.get('synthetic')) is not bool
            or metadata.get('code_sha256s')!=code_hashes() or metadata.get('folds')!=3):raise ValueError('checkpoint authority mismatch')
    _config(metadata['synthetic'],**metadata['config'])
    for key in ('cache_sha256','source_manifest_sha256','source_items_sha256','training_items_sha256','fold_assignments_sha256'):
        if type(metadata.get(key)) is not str or re.fullmatch('[0-9a-f]{64}',metadata[key]) is None:raise ValueError('checkpoint digest malformed')
    if metadata['encoder_sha256']!=ENCODER_SHA256 and not (metadata['synthetic'] and metadata['encoder_sha256'] is None):
        raise ValueError('checkpoint initializer mismatch')
    if metadata['cache_sha256']!=receipt.get('cache_sha256') or metadata['synthetic'] is not receipt.get('synthetic'):
        raise ValueError('checkpoint receipt ancestry mismatch')
    if (metadata['model_config']!={'feature_dim':metadata['feature_dim'],'hidden_dim':128}
            or (not metadata['synthetic'] and (metadata['feature_dim'],metadata['image_size'])!=(576,224))):
        raise ValueError('checkpoint feature/model dimensions mismatch')
    model=build_challenger(**metadata['model_config'])
    if metadata['parameter_count']!=sum(p.numel() for p in model.parameters()):raise ValueError('checkpoint parameter count mismatch')
    if any(not isinstance(value,torch.Tensor) or value.dtype!=torch.float32 or not torch.isfinite(value).all()
           for value in payload['state_dict'].values()):
        raise ValueError('finite float32 checkpoint tensors required')
    try:model.load_state_dict(payload['state_dict'],strict=True)
    except RuntimeError as exc:raise ValueError('checkpoint model-state mismatch') from exc
    model.eval()
    return model,dict(metadata,checkpoint_sha256=digest)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cache',required=True);parser.add_argument('--output',required=True)
    parser.add_argument('--max-seconds',type=float,default=900)
    args=parser.parse_args()
    print(json.dumps(fit_challenger(args.cache,args.output,max_seconds=args.max_seconds),indent=2))


if __name__=='__main__':main()
