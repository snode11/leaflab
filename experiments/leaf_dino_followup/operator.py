"""Detached finite follow-up; reuse the accepted Linux owned-descendant primitives."""
import argparse
import fcntl
import os
from pathlib import Path
import signal
import shutil
import sys
import time

from experiments.leaf_adaptation_rental.operator import (OwnedTree,run_phase,detach,enable_subreaper,
    require_linux,parse_proc_stat,_status,OperatorStop,status as old_status)
from experiments.leaf_refinement.assets import local_path,read_json,read_bytes,json_bytes,write_new,digest
from .campaign import preflight,file_sha
from .runner import resource_stop,total_seconds

DISK_FLOOR=6*2**30
# Eighteen individually bounded 512 MiB states plus metadata/tar/gzip overhead.
# This is an archive-only read bound, not a checkpoint or disk-space allowance.
ARCHIVE_MAX_BYTES=10*2**30


def commands(record,root):
    common=['--config',record['config_path'],'--config-sha256',record['config_sha256']]
    path=record['profile_path'] or str(root/'profile.json')
    return dict(profile=[record['python'],'-B','-m','experiments.leaf_dino_followup.profile',
        *common,'--output',path,'--execute'],campaign=[record['python'],'-B','-m',
        'experiments.leaf_dino_followup.runner','run',*common,'--profile',path,
        '--profile-sha256',record['profile_sha256'] or '<profile-sha256>','--execute'])


def check_disk(*paths):
    for value in paths:
        path=local_path(value)
        while not path.exists():path=path.parent
        if not path.is_dir() or shutil.disk_usage(path).free<DISK_FLOOR:
            raise ValueError('at least 6 GiB free on launch and campaign filesystems required')


def launch(config_path,config_sha256,launch_root,*,token,profile=None,profile_sha256=None,execute=False):
    require_linux()
    if execute is not True:raise ValueError('explicit execute required; not spending approval')
    if type(token) is not str or not token or len(token)>128 or any(not(c.isascii() and (c.isalnum() or c in '-_')) for c in token):
        raise ValueError('bounded launch identity token required')
    p=preflight(config_path,config_sha256);config=p['config'];r=config['resource']
    if config['execution_authorized'] is not True or config['device']!='cuda':raise ValueError('authorized CUDA configuration required')
    root=local_path(launch_root);output=local_path(config['output_root'])
    if root.exists() or output.exists() or root==output or root.is_relative_to(output) or output.is_relative_to(root):
        raise ValueError('fresh distinct launch and campaign roots required')
    if (profile is None)!=(profile_sha256 is None):raise ValueError('profile path and digest must be paired')
    if profile is not None:
        from .profile import validate_profile
        if file_sha(profile)!=profile_sha256:raise ValueError('profile digest conflict')
        validate_profile(read_json(profile),p,now=time.time())
    resource_stop(r,time.time(),remaining=total_seconds(r)-(r['profile_seconds'] if profile is not None else 0))
    check_disk(root,output)
    record=dict(schema_version=1,token=token,config_path=str(local_path(config_path)),config_sha256=config_sha256,
        authority_sha256=digest(p['authority']),core_producer_sha256=config['producer_sha256'],
        operator_sha256s={'operator.py':file_sha(Path(__file__))},original_started_at=r['started_at'],
        absolute_deadline=min(r['deadline'],r['started_at']+r['max_campaign_seconds']),
        profile_path=str(local_path(profile)) if profile is not None else None,profile_sha256=profile_sha256,
        python=sys.executable,python_version=sys.version,engineering=p['authority']['synthetic'])
    record['commands']=commands(record,root)
    claim=output.parent/f'.{output.name}.rental-claim.json'
    raw=json_bytes(dict(config_sha256=config_sha256,launch_root=str(root),token=token,
        absolute_deadline=record['absolute_deadline']))+b'\n'
    try:write_new(claim,raw)
    except FileExistsError:raise ValueError('campaign already claimed; no automatic retry') from None
    import hashlib
    record.update(claim_path=str(claim),claim_sha256=hashlib.sha256(raw).hexdigest())
    return detach(root,record,[sys.executable,'-B','-m','experiments.leaf_dino_followup.operator',
                              '_supervise','--launch-root',str(root),'--fds'])


def reload(record,root,now):
    p=preflight(record['config_path'],record['config_sha256'],now=now);c=p['config'];r=c['resource']
    if (file_sha(record['claim_path'])!=record['claim_sha256'] or record['operator_sha256s']!={'operator.py':file_sha(Path(__file__))}
            or c['producer_sha256']!=record['core_producer_sha256'] or digest(p['authority'])!=record['authority_sha256']
            or r['started_at']!=record['original_started_at'] or min(r['deadline'],r['started_at']+r['max_campaign_seconds'])!=record['absolute_deadline']
            or commands(record,root)!=record['commands'] or sys.executable!=record['python']
            or c['execution_authorized'] is not True or c['device']!='cuda'):
        raise ValueError('operator authority changed')
    return p


def execute_steps(root,record,tree,interrupted):
    from .profile import validate_profile,remaining_seconds
    from .campaign import file_info
    wall,mono=time.time(),time.monotonic();clock=lambda:max(time.time(),wall+time.monotonic()-mono)
    p=reload(record,root,clock());r=p['config']['resource'];output=local_path(p['config']['output_root'])
    check_disk(root,output);profile_path=local_path(record['profile_path'] or str(root/'profile.json'))
    if record['profile_path'] is None:
        stop=resource_stop(r,clock(),remaining=total_seconds(r))
        run_phase(root,'profile',record['commands']['profile'],tree,min(stop,clock()+r['profile_seconds']),clock,interrupted)
    p=reload(record,root,clock());pin=file_sha(profile_path)
    if record['profile_sha256'] is not None and pin!=record['profile_sha256']:raise ValueError('profile changed')
    validate_profile(read_json(profile_path),p,now=clock());resource_stop(r,clock(),remaining=remaining_seconds(r));check_disk(root,output)
    command=[pin if x=='<profile-sha256>' else x for x in record['commands']['campaign']]
    stop=record['absolute_deadline']-min(5.,r['preservation_seconds'])
    run_phase(root,'campaign',command,tree,stop,clock,interrupted)
    complete=read_json(output/'complete.json');exported=read_json(output/'export_receipt.json')
    if complete.get('complete') is not True or complete.get('config_sha256')!=record['config_sha256'] or file_info(output/'selected.tar.gz',maximum=ARCHIVE_MAX_BYTES)[0]!=exported['sha256']:
        raise ValueError('campaign completion/export conflict')
    return dict(complete=True,profile_sha256=pin,campaign_completion_sha256=file_sha(output/'complete.json'),
                export_receipt_sha256=file_sha(output/'export_receipt.json'),archive_sha256=exported['sha256'])


def supervise_launch(root,lock_fd,start_fd):
    """Small new lifecycle wrapper; owned-tree implementation is immutable reuse."""
    import select
    root=local_path(root)
    try:
        named=(root/'.lock').stat();opened=os.fstat(lock_fd)
        if (named.st_dev,named.st_ino)!=(opened.st_dev,opened.st_ino):raise ValueError('lock identity conflict')
        fcntl.flock(lock_fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        ready,_,_=select.select([start_fd],[],[],10)
        if not ready or os.read(start_fd,1)!=b'1':raise ValueError('launcher handshake incomplete')
        os.close(start_fd);record=read_json(root/'launch.json');require_linux()
        if record['pid']!=os.getpid() or parse_proc_stat(Path('/proc/self/stat').read_text())[1]!=record['pid_starttime']:
            raise ValueError('supervisor process identity conflict')
        enable_subreaper();tree=OwnedTree(os.getpid());interrupted=[False]
        def stop_requested(*_):interrupted[0]=True
        for sig in (signal.SIGTERM,signal.SIGINT,signal.SIGHUP):signal.signal(sig,stop_requested)
        state='failed';code=1;result={}
        try:
            result=execute_steps(root,record,tree,lambda:interrupted[0]);state='complete';code=0
        except OperatorStop as exc:
            state=str(exc) if str(exc) in ('deadline','interrupted') else 'failed'
            result={'reason':str(exc)};code=124 if state=='deadline' else 1
        except Exception:result={'reason':'validation_or_execution_failed'}
        finally:
            while True:
                try:clean=tree.cleanup(1)
                except OSError:clean=False
                if clean:break
                _status(root,dict(state='cleanup_pending',pid=os.getpid(),complete=False));time.sleep(.1)
        receipt=dict(result,state=state,complete=code==0,exit_code=code,pid=os.getpid(),token=record['token'],
            config_sha256=record['config_sha256'],operator_sha256s=record['operator_sha256s'],
            launch_sha256=file_sha(root/'launch.json'),ended_at=time.time())
        write_new(root/'exit.json',json_bytes(receipt)+b'\n');_status(root,receipt);return code
    finally:os.close(lock_fd)


def status(root,*,token):
    root=local_path(root)
    if read_json(root/'launch.json').get('token')!=token:raise ValueError('launch identity token conflict')
    return old_status(root)


def main(argv=None):
    import json
    parser=argparse.ArgumentParser(description=__doc__);sub=parser.add_subparsers(dest='action',required=True)
    start=sub.add_parser('launch')
    for name in ('config','launch-root'):start.add_argument('--'+name,type=Path,required=True)
    for name in ('config-sha256','token'):start.add_argument('--'+name,required=True)
    start.add_argument('--profile',type=Path);start.add_argument('--profile-sha256');start.add_argument('--execute',action='store_true')
    view=sub.add_parser('status');view.add_argument('--launch-root',type=Path,required=True);view.add_argument('--token',required=True)
    internal=sub.add_parser('_supervise',help=argparse.SUPPRESS)
    internal.add_argument('--launch-root',type=Path,required=True);internal.add_argument('--fds',nargs=2,type=int,required=True)
    args=parser.parse_args(argv)
    if args.action=='launch':result=launch(args.config,args.config_sha256,args.launch_root,token=args.token,
        profile=args.profile,profile_sha256=args.profile_sha256,execute=args.execute)
    elif args.action=='status':result=status(args.launch_root,token=args.token)
    else:return supervise_launch(args.launch_root,*args.fds)
    print(json.dumps(result,sort_keys=True));return 0


if __name__=='__main__':raise SystemExit(main())
