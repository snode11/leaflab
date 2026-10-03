"""Explicit finite follow-up configuration; no model import or implicit budget."""
import hashlib
import json
import math
import time

from experiments.leaf_refinement.assets import local_path,read_bytes,valid_sha
from experiments.leaf_adaptation.runner import (CONFIG_FIELDS as ORIGINAL_CONFIG_FIELDS,
    CLOCK_FIELDS as ORIGINAL_CLOCK_FIELDS,MONEY_FIELDS,_unique,resource_stop as original_resource_stop)

CONFIG_FIELDS=ORIGINAL_CONFIG_FIELDS|{'comparison_path','comparison_sha256','history_root','history_inventory_sha256'}
EXTRA_CLOCK_FIELDS={'profile_seconds','prediction_seconds','cpu_seconds'}
CLOCK_FIELDS=ORIGINAL_CLOCK_FIELDS|EXTRA_CLOCK_FIELDS


def _base_resource(resource):
    if type(resource) is not dict or set(resource)!=CLOCK_FIELDS|MONEY_FIELDS:
        raise ValueError('closed explicit follow-up resource fields required')
    for name in CLOCK_FIELDS:
        value=resource[name]
        if type(value) not in (int,float) or not math.isfinite(value) or value<=0:
            raise ValueError('positive finite explicit clock bound required')
    return {k:v for k,v in resource.items() if k not in EXTRA_CLOCK_FIELDS}


def total_seconds(resource):
    _base_resource(resource)
    return (resource['profile_seconds']+18*resource['fit_seconds']+6*resource['prediction_seconds']
            +resource['cpu_seconds']+resource['evaluation_seconds'])


def resource_stop(resource,now,*,remaining=0):
    return original_resource_stop(_base_resource(resource),now,remaining=remaining)


def validate_config(config,*,now):
    if type(config) is not dict or set(config)!=CONFIG_FIELDS:
        raise ValueError('closed follow-up config required')
    if type(config['schema_version']) is not int or config['schema_version']!=1:
        raise ValueError('configuration schema required')
    if type(config['execution_authorized']) is not bool or config['device'] not in ('cpu','cuda'):
        raise ValueError('explicit execution authority and device required')
    for name in ('prepared_root','admission_path','image_root','output_root','comparison_path','history_root'):
        if type(config[name]) is not str: raise ValueError('absolute local path string required')
        local_path(config[name])
    for name in ('inventory_sha256','admission_sha256','producer_sha256','comparison_sha256','history_inventory_sha256'):
        if not valid_sha(config[name]): raise ValueError('exact input identity required')
    resource=config['resource']
    resource_stop(resource,now)
    resource_stop(resource,resource['started_at'],remaining=total_seconds(resource))
    return config


def load_config(path,expected_sha256,*,now=None):
    raw=read_bytes(path,maximum=64*1024)
    if not valid_sha(expected_sha256) or hashlib.sha256(raw).hexdigest()!=expected_sha256:
        raise ValueError('configuration digest conflict')
    try: config=json.loads(raw,object_pairs_hook=_unique)
    except (UnicodeDecodeError,json.JSONDecodeError) as exc: raise ValueError('valid config JSON required') from exc
    return validate_config(config,now=time.time() if now is None else now)


def supervise(command,log_path,seconds):
    """Reuse Linux subreaper/pidfd cleanup even for a directly invoked runner."""
    import os
    from experiments.leaf_adaptation_rental.operator import enable_subreaper,OwnedTree,run_phase
    if type(seconds) not in (int,float) or not math.isfinite(seconds) or seconds<=0:raise ValueError('positive worker bound required')
    enable_subreaper();tree=OwnedTree(os.getpid());path=local_path(log_path)
    controls=path.parent/'worker-control';controls.mkdir(exist_ok=True)
    try:run_phase(controls,path.stem,command,tree,time.monotonic()+seconds,time.monotonic,lambda:False)
    finally:
        while True:
            try:clean=tree.cleanup(1)
            except OSError:clean=False
            if clean:break
            time.sleep(.1)


def workload():
    from .protocol import jobs
    return dict(fits=18,fold_fits=12,final_fits=6,comparison_streams=6,cpu_panels=1,
                order=[j['id'] for j in jobs()],automatic_promotion=False)


def _worker(args,context):
    import fcntl,os
    from . import campaign,protocol
    from experiments.leaf_refinement.assets import read_json
    config=context['config'];root=local_path(config['output_root']);r=config['resource']
    if args.execute is not True or config['execution_authorized'] is not True:raise ValueError('worker execution opt-in required')
    fd=os.open(root/'.lock',os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC)
    try:
        try:fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:pass
        else:raise ValueError('worker requires active campaign owner')
    finally:os.close(fd)
    if read_json(root/'campaign.json')['config_sha256']!=context['config_sha256']:raise ValueError('worker campaign identity conflict')
    progress=read_json(root/'status.json')
    if args.command=='worker-job':
        job=next((j for j in protocol.jobs() if j['id']==args.job),None)
        if job is None or progress.get('current_job')!=job['id']:raise ValueError('exact active job required')
        from .train import fit_job,predict_job
        directory=root/'jobs'/job['id']
        if job['stage']=='predict':
            return predict_job(context['authority'],context['comparison'],config['admission_path'],config['image_root'],
                root/'jobs'/f"final-{job['base_seed']}-{job['arm']}",directory,job=job,max_seconds=r['prediction_seconds'],
                device=config['device'],final_seal_path=root/'final_seal.json',final_root=root/'jobs')
        return fit_job(context['authority'],config['admission_path'],config['image_root'],directory,
                       job=job,max_seconds=r['fit_seconds'],device=config['device'])
    if args.command=='worker-cpu':
        if progress.get('state')!='cpu':raise ValueError('CPU phase required')
        from .cpu import measure_cpu
        return measure_cpu(context['authority'],config['admission_path'],config['image_root'],
            root/'jobs/final-20260926-R',root/'cpu.json',max_seconds=r['cpu_seconds'],execute=True)
    if progress.get('state')!='evaluation':raise ValueError('evaluation phase required')
    data,hashes,sizes=campaign.read_artifacts(root,campaign.selected_names(context['producers'])-{'evaluation.json'})
    result=campaign.reconstruct_results(data,hashes,sizes,context);campaign.publish(root/'evaluation.json',result)
    return result


def main(argv=None):
    import argparse
    import sys
    from pathlib import Path
    from .campaign import preflight,execute_campaign
    from experiments.leaf_refinement.assets import read_json
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command',choices=('check','run','worker-job','worker-cpu','worker-evaluate'))
    parser.add_argument('--config',required=True,type=Path);parser.add_argument('--config-sha256',required=True)
    parser.add_argument('--profile',type=Path);parser.add_argument('--profile-sha256')
    parser.add_argument('--execute',action='store_true');parser.add_argument('--job',help=argparse.SUPPRESS)
    args=parser.parse_args(argv);wall,mono=time.time(),time.monotonic()
    clock=lambda:max(time.time(),wall+time.monotonic()-mono)
    context=preflight(args.config,args.config_sha256,now=clock())
    if args.command=='check':result=dict(workload(),output_created=False,execution_authorized=context['config']['execution_authorized'])
    elif args.command=='run':
        if args.profile is None or args.profile_sha256 is None:raise ValueError('authenticated source-only profile required')
        execute_campaign(context,execute=args.execute,profile_path=args.profile,profile_sha256=args.profile_sha256,now=clock)
        root=local_path(context['config']['output_root']);r=context['config']['resource']
        stop=min(r['deadline'],r['started_at']+r['max_campaign_seconds'])
        bound=min(r['preservation_seconds'],stop-clock())
        if bound<=0:raise ValueError('original preservation deadline exhausted')
        supervise([sys.executable,'-B','-m','experiments.leaf_dino_followup.export','--root',str(root),
            '--output',str(root/'selected.tar.gz'),'--receipt',str(root/'export_receipt.json')],root/'export.log',bound)
        result=read_json(root/'export_receipt.json')
    else:_worker(args,context);return 0
    print(json.dumps(result,sort_keys=True,allow_nan=False));return 0


if __name__=='__main__':raise SystemExit(main())
