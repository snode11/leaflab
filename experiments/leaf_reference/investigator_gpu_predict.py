"""Fresh fixed-budget CPU/CUDA predictions; no rental, download or implicit resume."""
import io
import json
import platform
from pathlib import Path

from .data import LABELS, safe_image_path
from .investigator_evaluate import METHOD_ID,validate_trace
from .investigator_runtime import investigate,POLICIES
from .investigator_gpu_evaluate import (PRODUCER_ID,CHECKPOINT_PRODUCER_ID,load_prediction_manifest,
                                       validate_device,fixed_config,_sha,_digest)
from .student_evaluate import _bytes,_canonical


def predict_investigator(manifest_path,checkpoint_path,output_dir,*,policy='learned',max_steps=3,
        seed=20260924,stop_on_nonpositive=False,device='cpu',synthetic=False,threads=2,
        scope='validation',source_manifest_path=None):
    validate_device(device)
    if (policy not in POLICIES or type(max_steps) is not int or max_steps!=3
            or stop_on_nonpositive is not False or type(seed) is not int or seed<0
            or type(threads) is not int or not 1<=threads<=8):raise ValueError('fixed-three-pair policy/options required')
    output=Path(output_dir).absolute()
    if output.exists() or output.is_symlink() or output.resolve()!=output:raise ValueError('fresh nonsymlink output required')
    document,authority=load_prediction_manifest(manifest_path,scope=scope,source_manifest_path=source_manifest_path,synthetic=synthetic)
    import torch
    from PIL import Image
    from .investigator_gpu_train import load_investigator_checkpoint, _precision_policy
    if device.startswith('cuda') and not torch.cuda.is_available():raise ValueError('requested CUDA unavailable; no CPU fallback')
    model,metadata=load_investigator_checkpoint(checkpoint_path,device=device)
    if (metadata.get('producer_id')!=CHECKPOINT_PRODUCER_ID or metadata.get('method_id')!=METHOD_ID
            or metadata.get('complete') is not True or metadata.get('stage')!='selector'
            or metadata.get('labels')!=list(LABELS) or metadata.get('synthetic') is not synthetic
            or metadata.get('validation_items_sha256')!=authority['validation_items_sha256']
            or any(not _digest(metadata.get(k)) for k in ('source_manifest_sha256','checkpoint_sha256'))
            or ('source_manifest_sha256' in authority and metadata['source_manifest_sha256']!=authority['source_manifest_sha256'])):
        raise ValueError('strict GPU checkpoint/source/validation identity mismatch')
    config=dict(policy=policy,manual=False,max_steps=3,seed=seed,stop_on_nonpositive=False,image_size=metadata['config']['image_size'])
    fixed_config(config)
    codes=dict(metadata['code_sha256s'])
    for name in ('investigator_runtime.py','investigator_gpu_predict.py','investigator_gpu_evaluate.py'):
        codes[name]=_sha(_bytes(Path(__file__).with_name(name)))
    environment=dict(device=device,threads=threads,python=platform.python_version(),torch=str(torch.__version__),
                     cuda=torch.version.cuda,device_name=torch.cuda.get_device_name(device) if device.startswith('cuda') else platform.processor())
    output.mkdir(parents=True,exist_ok=False);predictions=output/'predictions.jsonl'
    previous=torch.get_num_threads();errors=0
    try:
        torch.set_num_threads(threads)
        with _precision_policy(torch.device(device)), predictions.open('x',encoding='utf-8') as stream:
            environment.update(precision='float32',amp_enabled=False,
                tf32_matmul=torch.backends.cuda.matmul.allow_tf32,
                tf32_cudnn=torch.backends.cudnn.allow_tf32,cudnn_benchmark=torch.backends.cudnn.benchmark)
            for item in document['items']:
                raw=_bytes(safe_image_path(item,document['image_root']))
                if _sha(raw)!=item['image_sha256']:raise ValueError('image identity changed; no completed binding')
                row=dict(schema_version=1,method_id=METHOD_ID,labels=list(LABELS),synthetic=synthetic,
                         **{k:item[k] for k in ('image_id','dataset_id','group_id','split','image_sha256')})
                try:
                    with Image.open(io.BytesIO(raw)) as image:
                        image.load();image_seed=int(_sha(f'{seed}|{item["image_id"]}'.encode())[:16],16)
                        trace=investigate(model,image,policy=policy,max_steps=3,seed=image_seed,
                            image_size=config['image_size'],stop_on_nonpositive=False)
                    validate_trace(trace)
                    if any(trace[k]!=config[k] for k in ('policy','manual','max_steps','stop_on_nonpositive','image_size')):
                        raise ValueError('runtime trace/config mismatch')
                    row.update(status='valid',trace=trace,error=None)
                except (RuntimeError,ValueError,OSError) as exc:
                    errors+=1;row.update(status='error',trace=None,error=type(exc).__name__+': '+str(exc))
                stream.write(_canonical(row)+'\n');stream.flush()
    finally:torch.set_num_threads(previous)
    _,current=load_prediction_manifest(manifest_path,scope=scope,source_manifest_path=source_manifest_path,synthetic=synthetic)
    if current!=authority:raise ValueError('manifest identity changed; no completed binding')
    binding=dict(authority,schema_version=1,method_id=METHOD_ID,producer_id=PRODUCER_ID,
        checkpoint_producer_id=CHECKPOINT_PRODUCER_ID,labels=list(LABELS),synthetic=synthetic,
        checkpoint_sha256=metadata['checkpoint_sha256'],code_sha256s=codes,config=config,
        prediction_environment=environment,output_sha256=_sha(_bytes(predictions)))
    binding['source_manifest_sha256']=metadata['source_manifest_sha256']
    side=Path(str(predictions)+'.binding.json')
    with side.open('x',encoding='utf-8') as stream:stream.write(json.dumps(binding,sort_keys=True,indent=2,allow_nan=False)+'\n')
    return dict(records=len(document['items']),errors=errors,predictions=str(predictions),binding=str(side),synthetic=synthetic,scope=scope)
