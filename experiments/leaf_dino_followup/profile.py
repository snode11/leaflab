"""Future fixed-recipe engineering profile with the full follow-up clock gate."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import platform
import time

from experiments.leaf_adaptation_rental import profile as compute
from experiments.leaf_refinement.assets import read_bytes,json_bytes,local_path,write_new
from experiments.leaf_refinement.runtime import PREPROCESS_IDENTITY
from .runner import resource_stop
from .protocol import jobs


def preflight(*args,**kwargs):
    from .campaign import preflight as check
    return check(*args,**kwargs)


def _context(prepared,admission_bytes=None):
    raw=read_bytes(prepared['config']['admission_path']) if admission_bytes is None else admission_bytes
    if type(raw) is not bytes or hashlib.sha256(raw).hexdigest()!=prepared['config']['admission_sha256']:
        raise ValueError('authenticated configured admission bytes required')
    admission=json.loads(raw)
    identity={k:admission[k] for k in ('schema_version','architecture','source_revision','source_files','weights_sha256','weights_bytes','license')}
    identity['implementation']='author_vit_small_cpu_sdpa_v1'
    return dict(prepared,encoder_identity=identity,preprocess_identity=PREPROCESS_IDENTITY)


def remaining_seconds(resource):
    return 18*resource['fit_seconds']+6*resource['prediction_seconds']+resource['cpu_seconds']+resource['evaluation_seconds']


def _identity(prepared,admission_bytes=None):
    context=_context(prepared) if admission_bytes is None else _context(prepared,admission_bytes)
    result=compute._identity(context)
    result.update(kind='leaf_dino_followup_cuda_profile',profile_code_sha256=hashlib.sha256(read_bytes(Path(__file__))).hexdigest())
    return result


def _estimate(arms,prepared,decode):
    step=max(max(a['step_seconds']) for a in arms.values());init=max(a['initialization_seconds'] for a in arms.values())
    rows=prepared['authority']['records'];fits=[]
    for job in jobs():
        if job['stage']=='predict':continue
        count=len(rows) if job['stage']=='final' else sum(r['fold']!=job['fold'] for r in rows)
        fits.append(2*(step*50*math.ceil(count/12)+decode/12*len(rows)+2*init)+120)
    if any(value>prepared['config']['resource']['fit_seconds'] for value in fits):
        raise ValueError('estimated fit exceeds fixed allowance; no retuning')
    return dict(method='padded-step-decode-init-v1',fit_seconds=fits,total_fit_seconds=sum(fits),
        safety_factor=2,fixed_fit_overhead_seconds=120,runtime_guarantee=False,sufficient_allowance=True)


def validate_profile(receipt,prepared,*,now=None,admission_bytes=None):
    now=time.time() if now is None else now;expected=_identity(prepared,admission_bytes)
    extra={'arms','gpu','python','started_at','completed_at','elapsed_seconds','batch_decode_seconds','estimate','finite_gradients'}
    if type(receipt) is not dict or set(receipt)!=set(expected)|extra or any(json_bytes(receipt[k])!=json_bytes(v) for k,v in expected.items()):
        raise ValueError('exact followup profile identities required')
    config=prepared['config'];resource=config['resource']
    if config['execution_authorized'] is not True or config['device']!='cuda':raise ValueError('authorized CUDA required')
    if type(receipt['arms']) is not dict or set(receipt['arms'])!={'B','R'}:raise ValueError('both arm measurements required')
    for arm in receipt['arms'].values():compute._arm_valid(arm)
    for key in ('initialization_sha256','anchor_sha256','frozen_prefix_sha256'):
        if receipt['arms']['B'][key]!=receipt['arms']['R'][key]:raise ValueError('paired initialization differs')
    for key in ('started_at','completed_at','elapsed_seconds','batch_decode_seconds'):compute._number(receipt[key])
    if (receipt['finite_gradients'] is not True
            or not resource['started_at']<=receipt['started_at']<=receipt['completed_at']<=now
            or receipt['completed_at']-receipt['started_at']>resource['profile_seconds']
            or receipt['elapsed_seconds']>resource['profile_seconds']):raise ValueError('finite bounded profile required')
    gpu=receipt['gpu']
    if type(gpu) is not dict or set(gpu)!={'name','torch','cuda'} or any(type(v) is not str or not v for v in gpu.values()):
        raise ValueError('GPU software observations required')
    if type(receipt['python']) is not str or not receipt['python']:raise ValueError('Python observation required')
    if json_bytes(receipt['estimate'])!=json_bytes(_estimate(receipt['arms'],prepared,receipt['batch_decode_seconds'])):
        raise ValueError('estimate differs from measurements')
    resource_stop(resource,now,remaining=remaining_seconds(resource))
    return receipt


def run_profile(config_path,config_sha256,output,*,execute=False):
    if execute is not True:raise ValueError('explicit profile execute required')
    prepared=preflight(config_path,config_sha256,now=time.time());config=prepared['config'];output=local_path(output)
    if config['execution_authorized'] is not True or config['device']!='cuda':raise ValueError('authorized CUDA profile required')
    if output.exists() or not output.parent.is_dir() or output.is_relative_to(local_path(config['output_root'])):
        raise ValueError('fresh profile outside campaign required')
    resource=config['resource'];start=time.time()
    stop=resource_stop(resource,start,remaining=resource['profile_seconds']+remaining_seconds(resource))
    deadline=min(stop,start+resource['profile_seconds']);receipt=_identity(prepared)
    receipt.update(started_at=start,gpu=compute._gpu_info(),python=platform.python_version(),finite_gradients=True)
    import torch
    old_threads=torch.get_num_threads();old_matmul=torch.backends.cuda.matmul.allow_tf32;old_cudnn=torch.backends.cudnn.allow_tf32
    started=time.perf_counter()
    try:
        torch.set_num_threads(2);torch.backends.cuda.matmul.allow_tf32=False;torch.backends.cudnn.allow_tf32=False
        batch=compute._batch(prepared);pixels,decode=compute._read_batch(batch,config['image_root'])
        context=dict(_context(prepared),_profile_pixels=pixels);arms={}
        for arm in ('B','R'):
            arms[arm]=compute._profile_arm(context,batch,arm,deadline);compute._arm_valid(arms[arm])
        receipt.update(arms=arms,batch_decode_seconds=decode,completed_at=time.time(),elapsed_seconds=time.perf_counter()-started,
            estimate=_estimate(arms,prepared,decode))
        if preflight(config_path,config_sha256,now=time.time())!=prepared:raise ValueError('profile inputs changed')
        validate_profile(receipt,prepared,now=time.time());write_new(output,json_bytes(receipt)+b'\n');return receipt
    finally:
        torch.set_num_threads(old_threads);torch.backends.cuda.matmul.allow_tf32=old_matmul;torch.backends.cudnn.allow_tf32=old_cudnn


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config',required=True,type=Path);parser.add_argument('--config-sha256',required=True)
    parser.add_argument('--output',required=True,type=Path);parser.add_argument('--execute',action='store_true')
    args=parser.parse_args();run_profile(args.config,args.config_sha256,args.output,execute=args.execute)


if __name__=='__main__':main()
