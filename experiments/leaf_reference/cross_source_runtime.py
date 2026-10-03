"""Checkpoint-only image use and discarded full-batch campaign profiling."""
import argparse
import copy
from contextlib import contextmanager
import hashlib
from importlib import import_module
import json
import math
import os
from pathlib import Path
import platform
import resource
import time

from .cross_source_train import ARMS,RECIPE,_device,_check_time,_views,batch_loss,load_cross_source
from .data import LABELS,SOURCES,safe_image_path
from .relative_train import ENCODER_SHA256,_items_sha
from .train import _sha,_atomic,_json_bytes

PREDICTION_METHOD='leaf_cross_source_runtime_prediction_v1'


def code_hashes():
    return {name:_sha(import_module(f'{__package__}.{name[:-3]}').__file__) for name in (
        'cross_source_runtime.py','cross_source_train.py','cross_source_model.py','cross_source_data.py',
        'cross_source_campaign_evaluate.py','cross_source_evaluate.py')}


def _deadline(seconds,maximum):
    if type(seconds) not in (int,float) or not math.isfinite(seconds) or not 0<seconds<=maximum:
        raise ValueError('positive bounded max_seconds required')
    return time.monotonic()+seconds


@contextmanager
def _state(device):
    import torch
    from .investigator_gpu_train import _precision_policy
    old=torch.get_num_threads();cuda_ids=[torch.cuda.current_device()] if device.type=='cuda' else []
    try:
        torch.set_num_threads(2)
        with torch.random.fork_rng(devices=cuda_ids),_precision_policy(device):yield
    finally:torch.set_num_threads(old)


def _environment(device):
    import torch
    from importlib.metadata import version
    result=dict(python=platform.python_version(),torch=str(torch.__version__),platform=platform.platform(),
                machine=platform.machine(),processor=platform.processor(),cpu_count=os.cpu_count(),
                device=str(device),threads=2,precision='float32',amp=False,tf32=False)
    result.update({name:version(name) for name in ('torchvision','Pillow','numpy')})
    if device.type=='cuda':
        props=torch.cuda.get_device_properties(device)
        result.update(cuda_version=torch.version.cuda,gpu_name=props.name,gpu_total_memory_bytes=props.total_memory)
    return result


def profile_campaign(source_manifest,encoder_weights,*,image_root=None,device='cpu',synthetic=False,
                     image_size=224,max_seconds=120):
    deadline=_deadline(max_seconds,120)
    if device not in ('cpu','cuda'):raise ValueError('explicit cpu/cuda device required')
    target=_device(device)
    if type(synthetic) is not bool or type(image_size) is not int or not 64<=image_size<=512 or (not synthetic and image_size!=224):
        raise ValueError('valid synthetic size or real224 required')
    encoder_sha=_sha(encoder_weights) if encoder_weights is not None else None
    if encoder_sha!=ENCODER_SHA256 and not (synthetic and encoder_sha is None):raise ValueError('pinned local initializer required')
    # Metadata-only admission: no held image is opened by this profiler.
    from .cross_source_evaluate import _admit_metadata
    from .cross_source_data import balanced_batches
    from .cross_source_model import build_cross_source_model
    document,source_sha=_admit_metadata(source_manifest,synthetic=synthetic)
    train=[row for row in document['items'] if row['split']=='train']
    indices=balanced_batches(train,seed=RECIPE['seed'],steps=1)[0]
    selected=[train[index] for index in indices];root=Path(image_root or document['image_root'])
    records=[dict(item=row,path=safe_image_path(row,root)) for row in selected]
    import torch
    results={};started=time.monotonic()
    with _state(target):
        for arm in ARMS:
            _check_time(deadline,target)
            model=build_cross_source_model(encoder_weights,arm=arm,synthetic=synthetic,seed=RECIPE['seed']).to(target).train()
            heads=list(model.head_parameters());encoder=list(model.encoder_parameters())
            groups=[dict(params=heads,lr=.001)]
            if encoder:groups.append(dict(params=encoder,lr=.0001))
            optimizer=torch.optim.AdamW(groups,weight_decay=.0001)
            if target.type=='cuda':torch.cuda.reset_peak_memory_stats(target)
            before=time.monotonic();views=_views(records,image_size,target,deadline)
            _check_time(deadline,target);preparation=time.monotonic()-before
            labels=torch.tensor([LABELS.index(row['label_id']) for row in selected],device=target)
            sources=torch.tensor([SOURCES.index(row['dataset_id']) for row in selected],device=target)
            start=time.monotonic();optimizer.zero_grad(set_to_none=True)
            loss=batch_loss(model(views),labels,sources,[row['group_id'] for row in selected],arm=arm)
            if not torch.isfinite(loss):raise ValueError('nonfinite profile loss')
            loss.backward()
            gradients=[p.grad for p in heads+encoder if p.grad is not None]
            if not gradients or any(not torch.isfinite(g).all() for g in gradients):raise ValueError('nonfinite or missing profile gradients')
            optimizer.step();_check_time(deadline,target)
            if any(not torch.isfinite(v).all() for v in model.state_dict().values()):raise ValueError('nonfinite post-profile state')
            rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
            results[arm]=dict(batch_size=12,views_per_image=10,loss=float(loss.detach()),
                preparation_seconds=preparation,full_step_seconds=time.monotonic()-start,
                finite_gradients=True,optimizer_step=True,model_discarded=True,
                process_lifetime_peak_rss_bytes=int(rss if platform.system()=='Darwin' else rss*1024),
                cuda_peak_allocated_bytes=torch.cuda.max_memory_allocated(target) if target.type=='cuda' else None)
            del model,optimizer,views,loss,gradients,heads,encoder,groups
        if _sha(source_manifest)!=source_sha or (encoder_weights is not None and _sha(encoder_weights)!=encoder_sha):
            raise ValueError('profile source/initializer changed')
        _check_time(deadline,target)
        return dict(schema_version=1,method_id='leaf_cross_source_profile_v1',complete=True,synthetic=synthetic,
                    source_manifest_sha256=source_sha,source_items_sha256=_items_sha(document['items']),encoder_sha256=encoder_sha,
                    selected_image_ids=[row['image_id'] for row in selected],arms=results,environment=_environment(target),
                    elapsed_seconds=time.monotonic()-started,image_size=image_size,
                    limitation='Discarded one-step feasibility profile, not accuracy or full-study duration evidence.')


def benchmark_checkpoint(checkpoint_path,image_path,*,repeats=5):
    if type(repeats) is not int or not 1<=repeats<=100:raise ValueError('integer repeats1..100 required')
    target=_device('cpu');deadline=_deadline(3600,3600);path=Path(image_path)
    if not path.is_file() or path.is_symlink():raise ValueError('regular image file required')
    image_sha=_sha(path)
    import torch
    with _state(target):
        started=time.monotonic();model,meta=load_cross_source(checkpoint_path,device='cpu');load_seconds=time.monotonic()-started
        times=[];scores=None
        with torch.inference_mode():
            for _ in range(repeats):
                start=time.monotonic()
                views=_views([dict(path=path,item=dict(image_sha256=image_sha))],meta['config']['image_size'],target,deadline)
                scores=model(views)['fusion_probs'][0]
                if not torch.isfinite(scores).all() or (scores<0).any() or not torch.isclose(scores.sum(),scores.new_tensor(1.),atol=1e-5):
                    raise ValueError('finite normalized checkpoint prediction required')
                _check_time(deadline,target);times.append(time.monotonic()-start)
        if _sha(checkpoint_path)!=meta['checkpoint_sha256'] or _sha(path)!=image_sha:raise ValueError('benchmark inputs changed')
        return dict(schema_version=1,method_id='leaf_cross_source_cpu_benchmark_v1',complete=True,
            checkpoint_sha256=meta['checkpoint_sha256'],synthetic=meta['synthetic'],arm=meta['arm'],seed=meta['config']['seed'],
            labels=list(LABELS),probabilities=scores.tolist(),predicted_label=LABELS[int(scores.argmax())],image_sha256=image_sha,
            image_size=meta['config']['image_size'],view_count=10,repeats=repeats,latency_seconds=times,
            mean_seconds=sum(times)/len(times),model_load_seconds=load_seconds,warmup_repeats=0,
            timing_scope='image decode + normalized ten views + full forward',integrity_checks_included=True,
            checkpoint_bytes=Path(checkpoint_path).stat().st_size,total_parameters=meta['total_parameters'],
            environment=_environment(target))


def _prediction_binding(bundle,meta):
    from .cross_source_campaign_evaluate import validate_campaign_bundle
    validate_campaign_bundle(bundle)
    if meta['fold'] is not None:raise ValueError('only final source-trained checkpoints predict campaign targets')
    for key in ('source_manifest_sha256','source_items_sha256','labels','synthetic'):
        if meta[key]!=bundle[key]:raise ValueError('checkpoint/source target authority mismatch')
    training=[row for row in bundle['source_items'] if row['split']=='train']
    if meta['fit_items_sha256']!=_items_sha(training):raise ValueError('checkpoint full-training ancestry mismatch')
    return dict(schema_version=1,method_id=PREDICTION_METHOD,complete=True,
                **{key:value for key,value in bundle.items() if key not in ('items','source_items')},
                arm=meta['arm'],seed=meta['config']['seed'],checkpoint_sha256=meta['checkpoint_sha256'],
                config=meta['config'],code_sha256s=code_hashes())


def _validate_prediction_rows(rows,bundle,binding):
    by_id={row['image_id']:row for row in bundle['items']};seen=set()
    for row in rows:
        if type(row) is not dict or row.get('image_id') not in by_id or row['image_id'] in seen:
            raise ValueError('unique complete target prediction identities required')
        original=by_id[row['image_id']];seen.add(row['image_id'])
        expected=dict(schema_version=1,method_id=PREDICTION_METHOD,synthetic=binding['synthetic'],
            arm=binding['arm'],seed=binding['seed'],checkpoint_sha256=binding['checkpoint_sha256'],labels=list(LABELS),
            **{key:original[key] for key in ('image_id','dataset_id','group_id','image_sha256','label_id','split')})
        if any(row.get(key)!=value for key,value in expected.items()) or set(row)!=set(expected)|{'probabilities','predicted_label'}:
            raise ValueError('prediction identity/truth/checkpoint mismatch')
        scores=row['probabilities']
        if (type(scores) is not list or len(scores)!=3 or any(type(x) not in (int,float) or not math.isfinite(x) or not 0<=x<=1 for x in scores)
                or abs(sum(scores)-1)>1e-5 or row['predicted_label']!=LABELS[max(range(3),key=lambda i:scores[i])]):
            raise ValueError('finite normalized ordered target probabilities required')
    if seen!=set(by_id):raise ValueError('target predictions incomplete')


def predict_checkpoint(checkpoint_path,items,image_root,output_path,*,device='cpu',max_seconds=3600):
    deadline=_deadline(max_seconds,3600)
    if device not in ('cpu','cuda'):raise ValueError('explicit cpu/cuda device required')
    target=_device(device);out=Path(output_path).absolute();side=Path(str(out)+'.receipt.json')
    if out.exists() or side.exists() or out.is_symlink() or side.is_symlink() or out.resolve()!=out:
        raise ValueError('fresh prediction and receipt required')
    bundle=copy.deepcopy(items)
    from .cross_source_campaign_evaluate import validate_campaign_bundle
    validate_campaign_bundle(bundle)
    root=Path(image_root)
    if not root.is_absolute() or root.resolve()!=root or not root.is_dir():raise ValueError('absolute real image root required')
    import torch
    started=time.monotonic();rows=[]
    with _state(target):
        model,meta=load_cross_source(checkpoint_path,device=device);binding=_prediction_binding(bundle,meta)
        records=[dict(item=row,path=safe_image_path(row,root)) for row in bundle['items']]
        for record in records:
            _check_time(deadline,target)
            if _sha(record['path'])!=record['item']['image_sha256']:raise ValueError('target image bytes differ from authority')
        out.parent.mkdir(parents=True,exist_ok=True)
        with out.open('x') as stream,torch.inference_mode():
            for record in records:
                # Exactly one original image / ten views, with no truth supplied to model.
                scores=model(_views([record],meta['config']['image_size'],target,deadline))['fusion_probs'][0].cpu().tolist()
                row=dict(schema_version=1,method_id=PREDICTION_METHOD,synthetic=meta['synthetic'],arm=meta['arm'],
                    seed=meta['config']['seed'],checkpoint_sha256=meta['checkpoint_sha256'],labels=list(LABELS),
                    **{key:record['item'][key] for key in ('image_id','dataset_id','group_id','image_sha256','label_id','split')},
                    probabilities=scores,predicted_label=LABELS[max(range(3),key=lambda i:scores[i])])
                stream.write(json.dumps(row,sort_keys=True,allow_nan=False)+'\n');stream.flush();rows.append(row)
                _check_time(deadline,target)
        _validate_prediction_rows(rows,bundle,binding)
        if (_sha(checkpoint_path)!=meta['checkpoint_sha256'] or code_hashes()!=binding['code_sha256s']
                or any(_sha(record['path'])!=record['item']['image_sha256'] for record in records)):
            raise ValueError('prediction checkpoint/code/image changed')
        _check_time(deadline,target)
        receipt=dict(binding,output_sha256=_sha(out),images=len(rows),environment=_environment(target),
                     elapsed_seconds=time.monotonic()-started,timing_scope='load + integrity checks + single-image ten-view inference')
        _atomic(side,lambda stream:stream.write(_json_bytes(receipt)))
        return receipt


def verify_prediction(output_path,checkpoint_path,items):
    from .student_evaluate import _json
    out=Path(output_path);side=Path(str(out)+'.receipt.json')
    if out.is_symlink() or side.is_symlink() or not out.is_file() or not side.is_file():raise ValueError('complete regular prediction/receipt required')
    meta=_checkpoint_metadata(checkpoint_path,items)
    binding=_prediction_binding(items,meta);receipt=_json(side.read_bytes())
    if (type(receipt) is not dict or any(receipt.get(key)!=value for key,value in binding.items())
            or receipt.get('output_sha256')!=_sha(out) or receipt.get('images')!=len(items['items'])):
        raise ValueError('prediction receipt authority/checksum mismatch')
    rows=[_json(line) for line in out.read_bytes().splitlines()]
    _validate_prediction_rows(rows,items,binding)
    return receipt


def _checkpoint_metadata(checkpoint_path,bundle):
    """Read-only receipt/byte verification; no torch import or model construction."""
    from .student_evaluate import _json
    from .cross_source_train import _config,code_hashes as trainer_hashes,METHOD_ID
    from .challenger_train import make_folds
    from .cross_source_campaign_evaluate import validate_campaign_bundle
    validate_campaign_bundle(bundle)
    path=Path(checkpoint_path);side=path.parent/'receipt.json'
    if path.is_symlink() or side.is_symlink() or not path.is_file() or not side.is_file():raise ValueError('regular complete checkpoint required')
    meta=_json(side.read_bytes());digest=_sha(path)
    if (type(meta) is not dict or meta.get('schema_version')!=1 or meta.get('method_id')!=METHOD_ID
            or meta.get('complete') is not True or meta.get('selected_checkpoint_sha256')!=digest
            or meta.get('outputs',{}).get(path.name)!=digest or meta.get('code_sha256s')!=trainer_hashes()
            or meta.get('fold') is not None or meta.get('synthetic') is not bundle['synthetic']):
        raise ValueError('complete final checkpoint receipt identity required')
    config=meta.get('config',{})
    expected=_config(meta.get('arm'),None,config.get('device'),meta.get('synthetic'),config.get('epochs'),
                     config.get('image_size'),3600,config.get('seed'))
    normalized=dict(config)
    if 'fold_seed' not in normalized and normalized.get('seed')==20260926:normalized['fold_seed']=20260926
    if normalized!=expected or meta.get('model_seed')!=config['seed']+3:raise ValueError('checkpoint recipe/seed mismatch')
    train=sorted([r for r in bundle['source_items'] if r['split']=='train'],key=lambda r:r['image_id'])
    held=sorted([r for r in bundle['source_items'] if r['split']=='validation'],key=lambda r:r['image_id'])
    folds=make_folds(bundle['source_items'],seed=20260926)
    if (meta.get('fit_items_sha256')!=_items_sha(train) or meta.get('held_items_sha256')!=_items_sha(held)
            or meta.get('fit_image_ids')!=[r['image_id'] for r in train] or meta.get('held_image_ids')!=[r['image_id'] for r in held]
            or meta.get('fold_assignments_sha256')!=hashlib.sha256(_json_bytes(folds)).hexdigest()):
        raise ValueError('checkpoint source partition binding mismatch')
    if meta.get('encoder_sha256')!=ENCODER_SHA256 and not (bundle['synthetic'] and meta.get('encoder_sha256') is None):
        raise ValueError('checkpoint initializer identity mismatch')
    return dict(meta,checkpoint_sha256=digest)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest='command',required=True)
    for name in ('benchmark','image'):
        command=sub.add_parser(name);command.add_argument('--checkpoint',required=True);command.add_argument('--image',required=True)
        if name=='benchmark':command.add_argument('--repeats',type=int,default=5)
    args=parser.parse_args()
    result=benchmark_checkpoint(args.checkpoint,args.image,repeats=args.repeats if args.command=='benchmark' else 1)
    print(json.dumps(result,indent=2,allow_nan=False))


if __name__=='__main__':main()
