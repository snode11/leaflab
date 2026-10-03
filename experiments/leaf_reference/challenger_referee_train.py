"""Additive nested source-training referee study; accepted base producers unchanged."""
import hashlib
from importlib import import_module
import io
import json
from pathlib import Path
import re
import shutil
import time

from .challenger_train import make_folds,RECIPE,_fit_base,_check_time,load_challenger
from .data import LABELS
from .relative_train import training_weights,_items_sha
from .train import _atomic,_json_bytes,_sha

METHOD_ID='leaf_challenger_nested_referee_v1'
MODES=('confidence','evidence')


def code_hashes():
    names=('challenger_referee_train.py','challenger_referee.py','challenger_referee_evaluate.py',
           'challenger_train.py','challenger.py','challenger_features.py','relative_train.py','data.py','train.py')
    return {name:_sha(import_module(f'{__package__}.{name[:-3]}').__file__) for name in names}


def make_nested_plan(items,*,seed=20260925):
    if any(row.get('split')!='train' for row in items):raise ValueError('nested training rows only')
    outer=make_folds(items,seed=seed)
    byid={row['image_id']:row for row in items}
    def partition(assignments,fold):
        fit=sorted(identity for identity,value in assignments.items() if value!=fold)
        held=sorted(identity for identity,value in assignments.items() if value==fold)
        return dict(fold=fold,fit_image_ids=fit,heldout_image_ids=held,
                    fit_group_ids=sorted({byid[i]['group_id'] for i in fit}),
                    heldout_group_ids=sorted({byid[i]['group_id'] for i in held}))
    folds=[]
    for fold in range(3):
        part=partition(outer,fold)
        inner=make_folds([byid[i] for i in part['fit_image_ids']],seed=seed)
        part['inner_assignments']=inner
        part['inner_folds']=[partition(inner,index) for index in range(3)]
        folds.append(part)
    return dict(seed=seed,outer_assignments=outer,folds=folds)


def _train_base(overview,regions,items,config,model_seed,deadline):
    import torch
    from .challenger import build_challenger
    torch.manual_seed(model_seed)
    model=build_challenger(feature_dim=overview.shape[1],hidden_dim=128)
    history=_fit_base(model,overview,regions,items,config,deadline)
    return model,history


def _probe(model,overview,regions,deadline):
    import torch
    from .challenger_referee import probe_evidence
    chunks=[]
    with torch.no_grad():
        for start in range(0,len(overview),32):
            _check_time(deadline)
            chunks.append(probe_evidence(model,overview[start:start+32],regions[start:start+32]))
    return {key:torch.cat([part[key] for part in chunks]).detach() for key in chunks[0]}


def _cat(packs):
    import torch
    return {key:torch.cat([pack[key] for pack in packs]).detach() for key in packs[0]}


def _balanced_nll(prediction,truth,weights):
    from .challenger_referee import referee_loss
    # Global weights sum to N. Correct per-batch ratio to mean(w_i * NLL_i).
    return referee_loss(prediction,truth,weights)*weights.mean()


def _train_policies(pack,items,config,policy_seed,deadline):
    import torch
    from .challenger_referee import build_referee
    detached={key:value.detach() for key,value in pack.items()}
    truth=torch.tensor([LABELS.index(row['label_id']) for row in items])
    mapping=training_weights(items);weights=torch.tensor([mapping[row['image_id']] for row in items])
    policies={};history={}
    for mode in MODES:
        torch.manual_seed(policy_seed)
        policy=build_referee(use_stress=mode=='evidence')
        optimizer=torch.optim.AdamW(policy.parameters(),lr=.001,weight_decay=.0001)
        generator=torch.Generator().manual_seed(policy_seed);epochs=[]
        for epoch in range(config['policy_epochs']):
            loss_sum=0.;mass=0.
            for indices in torch.randperm(len(items),generator=generator).split(32):
                _check_time(deadline);optimizer.zero_grad(set_to_none=True)
                prediction=policy({key:value[indices] for key,value in detached.items()})
                loss=_balanced_nll(prediction,truth[indices],weights[indices])
                if not torch.isfinite(loss):raise ValueError('nonfinite referee loss')
                loss.backward();optimizer.step()
                loss_sum+=float(loss.detach())*len(indices);mass+=len(indices)
            epochs.append(dict(epoch=epoch+1,weighted_nll=loss_sum/mass))
        policies[mode]=policy.eval();history[mode]=epochs
    return policies,history


def _outer_fit(overview,regions,items,outer,base_config,policy_config,deadline):
    """Outer-heldout rows never enter base fits or policy target construction."""
    index={row['image_id']:i for i,row in enumerate(items)}
    def subset(identities):
        indices=[index[identity] for identity in identities]
        return overview[indices],regions[indices],[items[i] for i in indices]
    inner_packs=[];inner_items=[];history={};fold=outer['fold'];seed=RECIPE['seed']
    for inner in outer['inner_folds']:
        model,record=_train_base(*subset(inner['fit_image_ids']),base_config,seed+100+10*fold+inner['fold'],deadline)
        x,z,rows=subset(inner['heldout_image_ids'])
        inner_packs.append(_probe(model,x,z,deadline));inner_items.extend(rows)
        history[f'inner_{inner["fold"]}']=record
        del model
    policies,policy_history=_train_policies(_cat(inner_packs),inner_items,policy_config,seed+200+fold,deadline)
    model,record=_train_base(*subset(outer['fit_image_ids']),base_config,seed+fold,deadline)
    x,z,heldout_items=subset(outer['heldout_image_ids'])
    outer_pack=_probe(model,x,z,deadline)
    predictions=_prediction_rows(outer_pack,policies,heldout_items,fold)
    history.update(outer_base=record,policies=policy_history)
    return outer_pack,heldout_items,predictions,history


def _prediction_rows(pack,policies,items,fold):
    import torch
    from .challenger_referee_evaluate import METHOD_ID as EVALUATION_METHOD
    with torch.no_grad():
        p=pack['log_p'].exp();d=pack['log_d'].exp()
        scores=dict(preview=p,detail=d,fusion=(p+d)*.5,
                    confidence_referee=policies['confidence'](pack)['probabilities'],
                    evidence_referee=policies['evidence'](pack)['probabilities'])
    return [dict(schema_version=1,method_id=EVALUATION_METHOD,labels=list(LABELS),fold=fold,
                 **{key:row[key] for key in ('image_id','dataset_id','group_id','image_sha256','split')},
                 conditions={name:dict(probabilities=value[i].tolist(),predicted_label=LABELS[int(value[i].argmax())])
                             for name,value in scores.items()}) for i,row in enumerate(items)]


def run_nested_referee(cache_path,base_checkpoint,output_dir,*,synthetic=False,base_epochs=40,
                       policy_epochs=80,max_seconds=900):
    import math
    if type(synthetic) is not bool or any(type(x) is not int or x<1 for x in (base_epochs,policy_epochs)):
        raise ValueError('valid synthetic flag and positive epoch recipe required')
    if not synthetic and (base_epochs,policy_epochs)!=(40,80):raise ValueError('fixed real epoch recipe required')
    if type(max_seconds) not in (int,float) or not math.isfinite(max_seconds) or not 0<max_seconds<=900:
        raise ValueError('positive max_seconds at most 900 required')
    started=time.monotonic();deadline=started+max_seconds
    out=Path(output_dir).absolute()
    if out.exists() or out.is_symlink() or out.resolve()!=out:raise ValueError('fresh nonsymlink output required')
    from .challenger_features import load_feature_cache
    import torch
    old_rng=torch.get_rng_state();old_threads=torch.get_num_threads()
    try:
        payload,binding=load_feature_cache(cache_path,synthetic=synthetic)
        # Retain only training tensors before any fit, probe or policy operation.
        indexed=sorted([(i,r) for i,r in enumerate(payload['items']) if r['split']=='train'],key=lambda pair:pair[1]['image_id'])
        indices=[i for i,_ in indexed];items=[r for _,r in indexed]
        overview=payload['overview'][indices].detach();regions=payload['regions'][indices].detach();del payload
        if not synthetic and len(items)!=580:raise ValueError('exact 580 source training rows required')
        plan=make_nested_plan(items);base,base_meta=load_challenger(base_checkpoint);del base
        for key in ('cache_sha256','source_manifest_sha256','source_items_sha256','encoder_sha256','labels','synthetic'):
            if base_meta[key]!=binding[key]:raise ValueError('base/cache ancestry mismatch')
        codes=code_hashes();base_sha=base_meta['checkpoint_sha256']
        existing=out
        while not existing.exists():existing=existing.parent
        if shutil.disk_usage(existing).free<15*2**30:raise ValueError('at least 15 GiB free required')
        _check_time(deadline);out.mkdir(parents=True,exist_ok=False);torch.set_num_threads(2)
        base_config=dict(RECIPE,epochs=base_epochs);policy_config=dict(policy_epochs=policy_epochs)
        outer_packs=[];outer_items=[];predictions=[];history={}
        for outer in plan['folds']:
            pack,heldout,rows,record=_outer_fit(overview,regions,items,outer,base_config,policy_config,deadline)
            outer_packs.append(pack);outer_items.extend(heldout);predictions.extend(rows)
            history[str(outer['fold'])]=record
        from .challenger_referee_evaluate import summarize_referee
        summarize_referee(items,predictions,folds=plan['outer_assignments'],synthetic=synthetic)
        # Final policies always fit fresh outer-OOF evidence; this is not promotion.
        final,final_history=_train_policies(_cat(outer_packs),outer_items,policy_config,RECIPE['seed']+300,deadline)
        states={name:{key:value.detach().cpu().clone() for key,value in model.state_dict().items()} for name,model in final.items()}
        if any(not torch.isfinite(v).all() for state in states.values() for v in state.values()):raise ValueError('nonfinite referee state')
        _,last_binding=load_feature_cache(cache_path,synthetic=synthetic)
        if binding!=last_binding or base_sha!=_sha(base_checkpoint) or codes!=code_hashes():raise ValueError('cache/base/code changed during nested fit')
        metadata=dict(schema_version=1,method_id=METHOD_ID,complete=True,synthetic=synthetic,labels=list(LABELS),
                      binding=binding,base_checkpoint_sha256=base_sha,training_items_sha256=_items_sha(items),
                      code_sha256s=codes,base_recipe=base_config,policy_recipe=dict(epochs=policy_epochs,learning_rate=.001,
                      weight_decay=.0001,batch_size=32,shrinkage=0.,seed=RECIPE['seed'],threads=2),
                      folds_sha256=hashlib.sha256(_json_bytes(plan['outer_assignments'])).hexdigest(),
                      limitation='Adaptive source-only nested development; final policies unconditionally retained, not promoted.')
        _check_time(deadline)
        _atomic(out/'folds.json',lambda f:f.write(_json_bytes(plan['outer_assignments'])))
        _atomic(out/'nested_predictions.jsonl',lambda f:f.write(b''.join(
            (json.dumps(row,sort_keys=True,allow_nan=False)+'\n').encode() for row in sorted(predictions,key=lambda r:r['image_id']))))
        _atomic(out/'history.json',lambda f:f.write(_json_bytes(dict(nested_plan=plan,outer=history,final_policies=final_history))))
        _atomic(out/'selected.pt',lambda f:torch.save(dict(metadata=metadata,policy_states=states),f))
        if sum(path.stat().st_size for path in out.iterdir())>50*2**20:raise ValueError('referee artifacts exceed 50 MiB')
        _check_time(deadline)
        receipt=dict(schema_version=1,method_id=METHOD_ID,complete=True,synthetic=synthetic,cache_sha256=binding['cache_sha256'],
                     base_checkpoint_sha256=base_sha,elapsed_seconds=time.monotonic()-started,base_fits=12,policy_fits=8,
                     outputs={name:_sha(out/name) for name in ('selected.pt','folds.json','nested_predictions.jsonl','history.json')})
        _atomic(out/'receipt.json',lambda f:f.write(_json_bytes(receipt)))
        return receipt
    finally:torch.set_num_threads(old_threads);torch.set_rng_state(old_rng)


def load_referees(checkpoint_path,base_checkpoint):
    import torch
    from .challenger_referee import build_referee
    path=Path(checkpoint_path);raw=path.read_bytes();digest=hashlib.sha256(raw).hexdigest()
    receipt=json.loads((path.parent/'receipt.json').read_text())
    if (type(receipt) is not dict or receipt.get('schema_version')!=1 or receipt.get('complete') is not True
            or receipt.get('method_id')!=METHOD_ID or type(receipt.get('outputs')) is not dict
            or receipt['outputs'].get(path.name)!=digest):
        raise ValueError('complete referee receipt required')
    payload=torch.load(io.BytesIO(raw),weights_only=True,map_location='cpu')
    if (type(payload) is not dict or set(payload)!={'metadata','policy_states'}
            or type(payload['metadata']) is not dict or type(payload['policy_states']) is not dict):
        raise ValueError('policy-only checkpoint required')
    meta=payload['metadata'];base,base_meta=load_challenger(base_checkpoint);del base
    if (meta.get('method_id')!=METHOD_ID or meta.get('schema_version')!=1 or meta.get('complete') is not True
            or meta.get('labels')!=list(LABELS) or meta.get('code_sha256s')!=code_hashes()
            or meta.get('base_checkpoint_sha256')!=base_meta['checkpoint_sha256']
            or meta.get('base_checkpoint_sha256')!=receipt.get('base_checkpoint_sha256')):
        raise ValueError('referee checkpoint authority mismatch')
    if set(payload['policy_states'])!=set(MODES):raise ValueError('both policy controls required')
    if (type(meta.get('binding')) is not dict or meta.get('training_items_sha256')!=base_meta['training_items_sha256']
            or meta['binding'].get('cache_sha256')!=receipt.get('cache_sha256')
            or meta['binding'].get('code_sha256s')!=base_meta['feature_code_sha256s']):
        raise ValueError('referee training/cache producer ancestry mismatch')
    if type(meta.get('folds_sha256')) is not str or re.fullmatch('[0-9a-f]{64}',meta['folds_sha256']) is None:
        raise ValueError('fold digest malformed')
    if (type(meta.get('synthetic')) is not bool or meta['synthetic'] is not receipt.get('synthetic')
            or meta['synthetic'] is not base_meta['synthetic']):raise ValueError('synthetic authority mismatch')
    base_recipe=meta.get('base_recipe',{});policy_recipe=meta.get('policy_recipe',{})
    if type(base_recipe) is not dict or type(policy_recipe) is not dict:raise ValueError('recipe objects required')
    epochs=base_recipe.get('epochs');policy_epochs=policy_recipe.get('epochs')
    if (type(epochs) is not int or epochs<1 or type(policy_epochs) is not int or policy_epochs<1
            or base_recipe!=dict(RECIPE,epochs=epochs)
            or policy_recipe!=dict(epochs=policy_epochs,learning_rate=.001,weight_decay=.0001,batch_size=32,
                                   shrinkage=0.,seed=RECIPE['seed'],threads=2)
            or (not meta['synthetic'] and (epochs,policy_epochs)!=(40,80))):
        raise ValueError('fixed referee/base recipe identity required')
    for key in ('cache_sha256','source_manifest_sha256','source_items_sha256','encoder_sha256','labels','synthetic','feature_dim','image_size'):
        if meta['binding'].get(key)!=base_meta[key]:raise ValueError('referee/base ancestry mismatch')
    policies={}
    for mode in MODES:
        model=build_referee(use_stress=mode=='evidence');state=payload['policy_states'][mode]
        if type(state) is not dict:raise ValueError('policy state object required')
        if any(not isinstance(v,torch.Tensor) or v.dtype!=torch.float32 or not torch.isfinite(v).all() for v in state.values()):
            raise ValueError('finite float32 policy state required')
        try:model.load_state_dict(state,strict=True)
        except RuntimeError as exc:raise ValueError('policy state mismatch') from exc
        policies[mode]=model.eval()
    return policies,dict(meta,checkpoint_sha256=digest)
