"""Fresh CPU/CUDA Investigator producer; original prototype remains immutable."""
from contextlib import contextmanager
import hashlib
import io
import math
from pathlib import Path
import platform
import re
import shutil
import time

from . import investigator_train as base

METHOD_ID=base.METHOD_ID
ARCHITECTURE=base.ARCHITECTURE
PRODUCER_ID='leaf_investigator_gpu_v1'
build_investigator_model=base.build_investigator_model
REAL_RECIPE=dict(epochs=10,policy_epochs=5,batch_size=8,image_size=224,
                 learning_rate=.001,threads=2,seed=20260924)
ENVIRONMENT_KEYS={'python_version','platform','torch_version','cuda_version','cudnn_version',
    'device','gpu_name','gpu_capability','gpu_total_memory_bytes','precision','amp_enabled',
    'tf32_matmul','tf32_cudnn','cudnn_benchmark','cudnn_deterministic','deterministic_algorithms'}


def code_hashes():
    return {**base.code_hashes(),'investigator_gpu_train.py':base._sha(__file__)}


def _device_name(value):
    if type(value) is not str or re.fullmatch(r'cpu|cuda(?::[0-9]+)?',value) is None:
        raise ValueError('device must be cpu, cuda or cuda:index')
    return value


def _resolve_device(value):
    import torch
    _device_name(value)
    if value=='cpu': return torch.device('cpu')
    if not torch.cuda.is_available(): raise ValueError('requested CUDA is unavailable; no CPU fallback')
    index=0 if value=='cuda' else int(value.split(':')[1])
    if index>=torch.cuda.device_count(): raise ValueError('requested CUDA index unavailable')
    return torch.device('cuda',index)


def _config(**values):
    requested=_device_name(values['device'])
    # The immutable CPU helper validates the unchanged scientific controls.
    config=base._config(**dict(values,device='cpu'))
    return dict(config,device=requested)


def _synchronize(device):
    if device.type=='cuda':
        import torch
        torch.cuda.synchronize(device)


def _clock(device):
    _synchronize(device)
    return time.perf_counter()


@contextmanager
def _precision_policy(device):
    """Explicit FP32, no opportunistic AMP/TF32; restore caller backend flags."""
    import torch
    old=(torch.backends.cuda.matmul.allow_tf32,torch.backends.cudnn.allow_tf32,torch.backends.cudnn.benchmark)
    try:
        torch.backends.cuda.matmul.allow_tf32=False
        torch.backends.cudnn.allow_tf32=False
        torch.backends.cudnn.benchmark=False
        with torch.autocast(device_type=device.type,enabled=False):
            yield
    finally:
        torch.backends.cuda.matmul.allow_tf32,torch.backends.cudnn.allow_tf32,torch.backends.cudnn.benchmark=old


def _environment(device):
    import torch
    props=torch.cuda.get_device_properties(device) if device.type=='cuda' else None
    return dict(python_version=platform.python_version(),platform=platform.platform(),torch_version=str(torch.__version__),
        cuda_version=torch.version.cuda,cudnn_version=torch.backends.cudnn.version(),device=str(device),
        gpu_name=props.name if props else None,gpu_capability=[props.major,props.minor] if props else None,
        gpu_total_memory_bytes=props.total_memory if props else None,precision='float32',amp_enabled=False,
        tf32_matmul=torch.backends.cuda.matmul.allow_tf32,tf32_cudnn=torch.backends.cudnn.allow_tf32,
        cudnn_benchmark=torch.backends.cudnn.benchmark,cudnn_deterministic=torch.backends.cudnn.deterministic,
        deterministic_algorithms=torch.are_deterministic_algorithms_enabled())


def _cpu_tree(value):
    import torch
    if isinstance(value,torch.Tensor): return value.detach().cpu().clone()
    if isinstance(value,dict): return {k:_cpu_tree(v) for k,v in value.items()}
    if isinstance(value,list): return [_cpu_tree(v) for v in value]
    if isinstance(value,tuple): return tuple(_cpu_tree(v) for v in value)
    return value


def fit_investigator(manifest_path,output_dir,*,encoder_weights,epochs=10,policy_epochs=5,
    batch_size=8,image_size=224,learning_rate=.001,threads=2,seed=20260924,device='cpu',synthetic=False,deadline=None):
    """Same science on an explicit device. Existing or partial roots never resume."""
    values=dict(epochs=epochs,policy_epochs=policy_epochs,batch_size=batch_size,image_size=image_size,
                learning_rate=learning_rate,threads=threads,seed=seed,device=device)
    config=_config(**values)
    if type(synthetic) is not bool or (not synthetic and any(values[k]!=v for k,v in REAL_RECIPE.items())):
        raise ValueError('real GPU producer requires the fixed approved recipe')
    if deadline is not None and (type(deadline) not in (int,float) or not math.isfinite(deadline)):
        raise ValueError('finite absolute wall-clock deadline required')
    out=Path(output_dir)
    if out.is_symlink() or (out.exists() and any(out.iterdir())):
        raise ValueError('existing output refused; intra-fit resume unsupported')
    target=_resolve_device(device)
    _,records=base.load_automatic_inputs(manifest_path,purpose='train',synthetic=synthetic)
    train=[r for r in records if r['item']['split']=='train']
    validation=[r for r in records if r['item']['split']=='validation']
    if not synthetic and (len(train),len(validation))!=(580,138):
        raise ValueError('approved source population must remain 580 train/138 validation')
    weights=base.training_weights([r['item'] for r in train])
    initializer=base._sha(encoder_weights) if encoder_weights is not None else None
    if initializer!=base.ENCODER_SHA256 and not (synthetic and initializer is None):
        raise ValueError('pinned local initializer required; no download/random fallback')
    existing=out
    while not existing.exists(): existing=existing.parent
    if shutil.disk_usage(existing).free<15*2**30: raise ValueError('at least 15 GiB free disk required')
    import torch
    out.mkdir(parents=True,exist_ok=True)
    with base._lock(out/'.lock'),_precision_policy(target):
        if any(p.name!='.lock' for p in out.iterdir()): raise ValueError('existing output refused')
        old_threads=torch.get_num_threads()
        torch.set_num_threads(threads)
        try:
            started=_clock(target)
            torch.manual_seed(seed)
            if target.type=='cuda':
                with torch.cuda.device(target): torch.cuda.manual_seed(seed)
            environment=_environment(target)
            metadata=dict(schema_version=1,method_id=METHOD_ID,architecture=ARCHITECTURE,producer_id=PRODUCER_ID,
                labels=list(base.LABELS),stage='classifier',complete=False,synthetic=synthetic,seed=seed,config=config,
                source_manifest_sha256=base._sha(manifest_path),validation_items_sha256=base._items_sha([r['item'] for r in validation]),
                encoder_sha256=initializer,code_sha256s=code_hashes(),training_environment=environment,
                selected_epoch=0,validation_macro_f1=0.,validation_accuracy=0.)
            model=build_investigator_model(encoder_weights=encoder_weights).to(device=target,dtype=torch.float32)
            shuffle=torch.Generator().manual_seed(seed)
            history=[]; selected=None; optimizer=None; stage='classifier'; epoch=0
            cache_seconds=0.

            def save(complete=False):
                elapsed=_clock(target)-started
                summary=dict(method_id=METHOD_ID,producer_id=PRODUCER_ID,synthetic=synthetic,stage=stage,
                    complete=complete,config=config,epochs_done=epoch,resume_supported=False,elapsed_seconds=elapsed,
                    selector_cache_seconds=cache_seconds,training_environment=environment)
                rolling=dict(metadata=dict(metadata,stage=stage,complete=complete),model_state=base._model_state(model),
                    optimizer_state=_cpu_tree(optimizer.state_dict()) if optimizer else None,
                    torch_rng_state=torch.get_rng_state(),cuda_rng_state=torch.cuda.get_rng_state(target) if target.type=='cuda' else None,
                    shuffle_state=shuffle.get_state(),selected=selected,history=history,summary=summary,
                    stage=stage,epochs_done=epoch)
                base._atomic(out/'last.pt',lambda f:torch.save(rolling,f))
                if selected is not None: base._atomic(out/'selected.pt',lambda f:torch.save(selected,f))
                base._atomic(out/'history.json',lambda f:f.write(base._json_bytes(dict(summary,history=history))))
                return summary

            save()
            try:
                for stage,count in (('classifier',epochs),('selector',policy_epochs)):
                    epoch=0; best=(-1.,-1.)
                    if stage=='classifier':
                        for name,p in model.named_parameters(): p.requires_grad_(not name.startswith('action_head.'))
                    else:
                        model.load_state_dict(selected['model_state'],strict=True)
                        base.freeze_for_selector(model)
                    optimizer=torch.optim.AdamW([p for p in model.parameters() if p.requires_grad],lr=learning_rate,weight_decay=.0001)
                    cached=None
                    if stage=='selector':
                        begin=_clock(target); parts=[]
                        with torch.no_grad():
                            for ids in base._chunks(list(range(len(train))),batch_size):
                                base._check_deadline(deadline)
                                parts.append(base._encode(model,[train[i] for i in ids],config,target))
                        cached={k:torch.cat([p[k].detach() for p in parts]) for k in parts[0]}
                        cache_seconds=_clock(target)-begin
                    for epoch_index in range(count):
                        begin=_clock(target)
                        model.train(stage=='classifier'); total=0.
                        for ids in base._chunks(torch.randperm(len(train),generator=shuffle).tolist(),batch_size):
                            base._check_deadline(deadline)
                            batch=[train[i] for i in ids]
                            trajectories=[base.pair_trajectory(r['item']['image_id'],seed=seed,epoch=epoch_index) for r in batch]
                            labels=torch.tensor([base.LABELS.index(r['item']['label_id']) for r in batch],device=target)
                            optimizer.zero_grad(set_to_none=True)
                            if stage=='classifier':
                                losses=base._classifier_losses(model,base._encode(model,batch,config,target,trajectories),labels,trajectories)
                            else:
                                losses=base.selector_losses(model,{k:v[ids] for k,v in cached.items()},labels,trajectories)
                            image_weights=torch.tensor([weights[r['item']['image_id']] for r in batch],device=target,dtype=torch.float32)
                            loss=(losses*image_weights).mean()
                            if not torch.isfinite(loss): raise ValueError('nonfinite investigator loss')
                            loss.backward()
                            if any(p.grad is not None and not torch.isfinite(p.grad).all() for p in model.parameters()):
                                raise ValueError('nonfinite investigator gradient')
                            optimizer.step(); total+=float(loss.detach())*len(batch)
                        metric=base._validate(model,validation,config,target,deadline,stage=stage)
                        epoch=epoch_index+1
                        history.append(dict(stage=stage,epoch=epoch,loss=total/len(train),validation_macro_f1=metric[0],
                            validation_accuracy=metric[1],elapsed_seconds=_clock(target)-begin,
                            selection_policy=config['classifier_selection_policy'] if stage=='classifier' else config['selection_policy']))
                        if metric>best:
                            best=metric
                            selected=dict(metadata=dict(metadata,stage=stage,selected_epoch=epoch,
                                validation_macro_f1=metric[0],validation_accuracy=metric[1]),model_state=base._model_state(model))
                        save()
                selected['metadata']['complete']=True
                return save(complete=True)
            except TimeoutError:
                return save(complete=False)
        finally:
            torch.set_num_threads(old_threads)


def _validate_environment(env,requested):
    if type(env) is not dict or set(env)!=ENVIRONMENT_KEYS:
        raise ValueError('unknown training environment schema')
    for k in ('python_version','platform','torch_version','device'):
        if type(env[k]) is not str or not env[k].strip(): raise ValueError('training environment identity missing')
    if env['precision']!='float32' or any(env[k] is not False for k in ('amp_enabled','tf32_matmul','tf32_cudnn','cudnn_benchmark')):
        raise ValueError('unsupported training precision/backend policy')
    if any(type(env[k]) is not bool for k in ('cudnn_deterministic','deterministic_algorithms')):
        raise ValueError('invalid determinism provenance')
    if env['cuda_version'] is not None and (type(env['cuda_version']) is not str or not env['cuda_version']):
        raise ValueError('invalid CUDA build version')
    if env['cudnn_version'] is not None and (type(env['cudnn_version']) is not int or env['cudnn_version']<=0):
        raise ValueError('invalid cuDNN version')
    if requested=='cpu':
        if env['device']!='cpu' or any(env[k] is not None for k in ('gpu_name','gpu_capability','gpu_total_memory_bytes')):
            raise ValueError('CPU training environment mismatch')
    else:
        index=0 if requested=='cuda' else int(requested.split(':')[1])
        expected=f'cuda:{index}'
        cap=env['gpu_capability']
        if (env['device']!=expected or not env['cuda_version'] or type(env['gpu_name']) is not str or not env['gpu_name']
                or type(cap) is not list or len(cap)!=2 or any(type(v) is not int or v<0 for v in cap)
                or type(env['gpu_total_memory_bytes']) is not int or env['gpu_total_memory_bytes']<=0):
            raise ValueError('CUDA training environment mismatch')


def _validate_metadata(meta):
    keys={'schema_version','method_id','labels','architecture','producer_id','stage','complete','synthetic','seed','config',
        'source_manifest_sha256','validation_items_sha256','encoder_sha256','code_sha256s','selected_epoch',
        'validation_macro_f1','validation_accuracy','training_environment'}
    if (type(meta) is not dict or set(meta)!=keys or type(meta['schema_version']) is not int or meta['schema_version']!=1
            or meta['method_id']!=METHOD_ID or meta['producer_id']!=PRODUCER_ID or meta['architecture']!=ARCHITECTURE
            or meta['labels']!=list(base.LABELS) or meta['stage']!='selector' or meta['complete'] is not True
            or type(meta['synthetic']) is not bool or meta['code_sha256s']!=code_hashes()):
        raise ValueError('unknown/incomplete GPU producer checkpoint')
    cfg=meta['config']
    basekeys={'epochs','policy_epochs','batch_size','image_size','learning_rate','threads','seed','device'}
    keys=basekeys|{'weight_decay','max_steps','acquisition_cost','classifier_selection_policy','selection_policy','selection_stop_on_nonpositive'}
    if type(cfg) is not dict or set(cfg)!=keys: raise ValueError('unknown GPU checkpoint config')
    if (cfg!=_config(**{k:cfg[k] for k in basekeys}) or cfg['selection_stop_on_nonpositive'] is not False
            or type(meta['seed']) is not int or meta['seed']!=cfg['seed']
            or type(meta['selected_epoch']) is not int or not 1<=meta['selected_epoch']<=cfg['policy_epochs']
            or any(type(meta[k]) not in (int,float) or not math.isfinite(meta[k]) or not 0<=meta[k]<=1 for k in ('validation_macro_f1','validation_accuracy'))
            or any(type(meta[k]) is not str or re.fullmatch('[0-9a-f]{64}',meta[k]) is None for k in ('source_manifest_sha256','validation_items_sha256'))):
        raise ValueError('GPU checkpoint scientific/provenance mismatch')
    if not meta['synthetic'] and any(cfg[k]!=v for k,v in REAL_RECIPE.items()): raise ValueError('real checkpoint recipe changed')
    if meta['encoder_sha256']!=base.ENCODER_SHA256 and not (meta['synthetic'] and meta['encoder_sha256'] is None):
        raise ValueError('checkpoint initializer mismatch')
    _validate_environment(meta['training_environment'],cfg['device'])


def load_investigator_checkpoint(checkpoint_path,*,device='cpu'):
    """CUDA provenance is checked, not required locally for CPU inference."""
    path=Path(checkpoint_path)
    if path.is_symlink() or not path.is_file(): raise ValueError('real local checkpoint file required')
    raw=path.read_bytes()
    import torch
    saved=torch.load(io.BytesIO(raw),map_location='cpu',weights_only=True)
    if type(saved) is not dict or set(saved)!={'metadata','model_state'}: raise ValueError('not GPU producer selected state')
    _validate_metadata(saved['metadata'])
    target=_resolve_device(device)
    model=build_investigator_model()
    model.load_state_dict(saved['model_state'],strict=True)
    if any(v.is_floating_point() and not torch.isfinite(v).all() for v in model.state_dict().values()):
        raise ValueError('nonfinite checkpoint state')
    model.to(device=target,dtype=torch.float32).eval()
    return model,dict(saved['metadata'],checkpoint_sha256=hashlib.sha256(raw).hexdigest())
