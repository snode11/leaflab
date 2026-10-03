"""Linux detached operator for the unchanged profile -> six-fit campaign.

No rental/provider actions. An acknowledged PID is not a successful experiment.
The Linux subreaper retains orphaned grandchildren even when workers call setsid.
"""
import argparse
import fcntl
import hashlib
import json
import math
import os
from pathlib import Path
import signal
import shutil
import subprocess
import sys
import tempfile
import time

from experiments.leaf_refinement.assets import digest, json_bytes, local_path, read_bytes, read_json, write_new
from experiments.leaf_adaptation.campaign import preflight
from experiments.leaf_adaptation.runner import resource_stop

LOG_BYTES=32*2**20
DISK_FLOOR=2*2**30


def parse_proc_stat(raw):
    try:
        # comm is parenthesized and may itself contain spaces and parentheses.
        fields=raw.rsplit(') ',1)[1].split()
        return int(fields[1]),int(fields[19]),fields[0]
    except (ValueError,IndexError) as exc:
        raise ValueError('invalid Linux process identity') from exc


def descendants(table, owner):
    found={}; parents={owner}
    while True:
        added={pid:tick for pid,(ppid,tick,_) in table.items()
               if ppid in parents and pid != owner and pid not in found}
        if not added: return found
        found.update(added); parents.update(added)


def require_linux():
    if (sys.platform!='linux' or not hasattr(os,'pidfd_open')
            or not hasattr(signal,'pidfd_send_signal') or not Path('/proc/self/stat').is_file()):
        raise ValueError('Linux /proc and pidfd support required for full descendant control')


def enable_subreaper():
    require_linux()
    import ctypes
    libc=ctypes.CDLL(None,use_errno=True)
    if libc.prctl(36,1,0,0,0)!=0:  # PR_SET_CHILD_SUBREAPER, before spawning any worker
        raise ValueError('Linux child subreaper could not be enabled')
    current=ctypes.c_int()
    if libc.prctl(37,ctypes.byref(current),0,0,0)!=0 or current.value!=1:
        raise ValueError('Linux child subreaper verification failed')


class OwnedTree:
    """PID+birth-tick ownership, rechecked around pidfd open; never kill a group."""
    def __init__(self,pid):
        self.pid=pid

    def snapshot(self):
        table={}
        for entry in Path('/proc').iterdir():
            if not entry.name.isdecimal(): continue
            try: raw=(entry/'stat').read_text()
            except (FileNotFoundError,ProcessLookupError,PermissionError): continue
            table[int(entry.name)]=parse_proc_stat(raw)
        return table

    def owned(self):
        return descendants(self.snapshot(),self.pid)

    def send(self,pid,tick,sig):
        if self.owned().get(pid)!=tick: return False
        try: fd=os.pidfd_open(pid,0)
        except ProcessLookupError: return False
        try:
            if self.owned().get(pid)!=tick: return False
            try: signal.pidfd_send_signal(fd,sig,None,0)
            except ProcessLookupError: return False
            return True
        finally: os.close(fd)

    def reap(self):
        while True:
            try: pid,_=os.waitpid(-1,os.WNOHANG)
            except ChildProcessError: return
            if pid==0: return

    def cleanup(self,seconds):
        stop=time.monotonic()+seconds
        while True:
            self.reap()
            owned=self.owned()
            if not owned: return True
            # Stop forks first, then kill/reap and rescan adopted descendants.
            for pid,tick in owned.items(): self.send(pid,tick,signal.SIGSTOP)
            for pid,tick in self.owned().items(): self.send(pid,tick,signal.SIGKILL)
            self.reap()
            if not self.owned(): return True
            if time.monotonic()>=stop: return False
            time.sleep(.01)


def operator_hashes():
    root=Path(__file__).resolve().parent
    return {name:hashlib.sha256(read_bytes(root/name)).hexdigest()
            for name in ('__init__.py','operator.py','profile.py')}


def commands(record,root):
    common=['--config',record['config_path'],'--config-sha256',record['config_sha256']]
    python=record['python']
    return dict(profile=[python,'-B','-m','experiments.leaf_adaptation_rental.profile',
                         *common,'--output',str(root/'profile.json'),'--execute'],
                campaign=[python,'-B','-m','experiments.leaf_adaptation.runner','run',*common,'--execute'])


def check_disk(launch_root,output_root):
    """Conservative local disk floor, not RAM/VRAM feasibility or an allocation."""
    for path in (launch_root,output_root):
        path=local_path(path)
        while not path.exists(): path=path.parent
        if not path.is_dir() or shutil.disk_usage(path).free<DISK_FLOOR:
            raise ValueError('at least 2 GiB free disk required for launch and campaign filesystems')


def _status(root, value):
    """Atomic status in this exclusively owned fresh launch directory."""
    fd,name=tempfile.mkstemp(prefix='.status-',dir=root)
    try:
        with os.fdopen(fd,'wb') as stream:
            stream.write(json_bytes(value)+b'\n'); stream.flush(); os.fsync(stream.fileno())
        os.replace(name,root/'status.json')
        directory=os.open(root,os.O_RDONLY|os.O_DIRECTORY)
        try: os.fsync(directory)
        finally: os.close(directory)
    finally:
        if os.path.exists(name): os.unlink(name)


def detach(root, record, command):
    """POSIX handshake helper. Production passes only the fixed supervisor CLI."""
    root=local_path(root)
    try: root.mkdir(mode=0o700)
    except FileExistsError: raise ValueError('fresh launch directory required; no uncertain retry') from None
    lock=os.open(root/'.lock',os.O_CREAT|os.O_EXCL|os.O_RDWR|os.O_CLOEXEC|os.O_NOFOLLOW,0o600)
    reader,writer=os.pipe(); child=None
    try:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        with open(root/'operator.log','xb') as log:
            child=subprocess.Popen([*command,str(lock),str(reader)],stdin=subprocess.DEVNULL,
                stdout=log,stderr=subprocess.STDOUT,start_new_session=True,pass_fds=(lock,reader))
        tick=None
        if sys.platform=='linux': tick=parse_proc_stat(Path(f'/proc/{child.pid}/stat').read_text())[1]
        launch_record=dict(record,pid=child.pid,pid_starttime=tick,acknowledged_at=time.time())
        write_new(root/'launch.json',json_bytes(launch_record)+b'\n')
        _status(root,dict(state='launched',pid=child.pid,complete=False))
        os.write(writer,b'1')  # Child cannot do work before its immutable identity is published.
        return dict(pid=child.pid,state='launched',complete=False,launch_dir=str(root))
    except BaseException:
        if child is not None:
            child.kill(); child.wait()
        raise
    finally:
        os.close(reader); os.close(writer); os.close(lock)


def launch(config_path, config_sha256, launch_dir, *, profile_seconds, execute=False):
    require_linux()
    if execute is not True:
        raise ValueError('explicit --execute required; launch is not spending approval')
    if type(profile_seconds) not in (int,float) or not math.isfinite(profile_seconds) or profile_seconds<=0:
        raise ValueError('explicit positive finite profile bound required')
    prepared=preflight(config_path,config_sha256)
    config=prepared['config']; resource=config['resource']; root=local_path(launch_dir)
    if config['execution_authorized'] is not True or config['device']!='cuda':
        raise ValueError('explicit authorized CUDA configuration required')
    output=local_path(config['output_root'])
    if root.exists() or output.exists() or root==output or root.is_relative_to(output) or output.is_relative_to(root):
        raise ValueError('fresh distinct launch and campaign outputs required')
    resource_stop(resource,time.time(),remaining=profile_seconds+6*resource['fit_seconds']+resource['evaluation_seconds'])
    check_disk(root,output)
    record=dict(schema_version=1,config_path=str(local_path(config_path)),config_sha256=config_sha256,
        authority_sha256=digest(prepared['authority']),core_producer_sha256=config['producer_sha256'],
        operator_sha256s=operator_hashes(),profile_seconds=profile_seconds,
        original_started_at=resource['started_at'],absolute_deadline=min(resource['deadline'],
            resource['started_at']+resource['max_campaign_seconds']),
        engineering=prepared['authority']['synthetic'],python=sys.executable,python_version=sys.version)
    record['commands']=commands(record,root)
    # A different launch directory must not duplicate the same campaign while
    # the first CUDA profile is still running and campaign output is absent.
    claim=output.parent/f'.{output.name}.rental-claim.json'
    claim_bytes=json_bytes(dict(config_sha256=config_sha256,launch_dir=str(root),
        operator_sha256s=record['operator_sha256s'],absolute_deadline=record['absolute_deadline']))+b'\n'
    try: write_new(claim,claim_bytes)
    except FileExistsError: raise ValueError('campaign already claimed; preserve uncertainty, no retry') from None
    record['claim_path']=str(claim)
    record['claim_sha256']=hashlib.sha256(claim_bytes).hexdigest()
    command=[sys.executable,'-B','-m','experiments.leaf_adaptation_rental.operator',
             '_supervise','--launch-dir',str(root),'--fds']
    return detach(root,record,command)


class OperatorStop(ValueError):
    """Closed operational category, never a scientific success."""


def _reload(record,root,now):
    prepared=preflight(record['config_path'],record['config_sha256'],now=now)
    config=prepared['config']; resource=config['resource']
    if (hashlib.sha256(read_bytes(record['claim_path'])).hexdigest()!=record['claim_sha256']
            or operator_hashes()!=record['operator_sha256s']
            or config['producer_sha256']!=record['core_producer_sha256']
            or digest(prepared['authority'])!=record['authority_sha256']
            or resource['started_at']!=record['original_started_at']
            or min(resource['deadline'],resource['started_at']+resource['max_campaign_seconds'])!=record['absolute_deadline']
            or commands(record,root)!=record['commands'] or sys.executable!=record['python']
            or config['execution_authorized'] is not True or config['device']!='cuda'):
        raise ValueError('operator/configuration/producer identity changed')
    return prepared


def check_profile(root,prepared,now):
    from .profile import validate_profile
    return validate_profile(read_json(root/'profile.json'),prepared,now=now)


def run_phase(root,name,command,tree,stop,clock,interrupted):
    import select
    if interrupted(): raise OperatorStop('interrupted')
    if clock()>=stop: raise OperatorStop('deadline')
    _status(root,dict(state=name,complete=False,pid=os.getpid(),phase_started_at=clock()))
    with open(root/f'{name}.log','xb') as log:
        child=subprocess.Popen(command,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
        total=0; eof=False
        try:
            os.set_blocking(child.stdout.fileno(),False)
            while True:
                if interrupted(): raise OperatorStop('interrupted')
                if clock()>=stop: raise OperatorStop('deadline')
                ready,_,_=select.select([] if eof else [child.stdout],[],[],min(.05,max(0,stop-clock())))
                if ready:
                    raw=os.read(child.stdout.fileno(),65536)
                    if not raw: eof=True
                    total+=len(raw)
                    if total>LOG_BYTES: raise OperatorStop('log_limit')
                    log.write(raw)
                code=child.poll()
                if code is not None and eof: break
                if code is not None and not ready and tree.owned():
                    raise OperatorStop('worker_left_descendants')
        finally: child.stdout.close()
        if clock()>=stop: raise OperatorStop('deadline')
        if child.returncode!=0: raise OperatorStop('worker_failed')
    tree.reap()
    if tree.owned(): raise OperatorStop('worker_left_descendants')


def execute_steps(root,record,tree,interrupted):
    wall,mono=time.time(),time.monotonic()
    # Wall-clock rollback cannot buy extra time; setup already consumed the original clock.
    clock=lambda:max(time.time(),wall+time.monotonic()-mono)
    prepared=_reload(record,root,clock()); resource=prepared['config']['resource']
    check_disk(root,local_path(prepared['config']['output_root']))
    remaining=6*resource['fit_seconds']+resource['evaluation_seconds']
    compute_stop=resource_stop(resource,clock(),remaining=record['profile_seconds']+remaining)
    run_phase(root,'profile',record['commands']['profile'],tree,
              min(compute_stop,clock()+record['profile_seconds']),clock,interrupted)
    prepared=_reload(record,root,clock())
    check_profile(root,prepared,clock())
    resource=prepared['config']['resource']
    resource_stop(resource,clock(),remaining=6*resource['fit_seconds']+resource['evaluation_seconds'])
    check_disk(root,local_path(prepared['config']['output_root']))
    # Core run includes its selected export. Retain a bounded cleanup margin in
    # the original preservation window; never start a new rental clock.
    stop=record['absolute_deadline']-min(5.,resource['preservation_seconds'])
    run_phase(root,'campaign',record['commands']['campaign'],tree,stop,clock,interrupted)
    if operator_hashes()!=record['operator_sha256s']:
        raise ValueError('operator changed during campaign')
    output=local_path(prepared['config']['output_root'])
    complete=read_json(output/'complete.json'); exported=read_json(output/'export_receipt.json')
    if complete.get('complete') is not True or complete.get('config_sha256')!=record['config_sha256']:
        raise ValueError('campaign completion missing or mismatched')
    return dict(complete=True,profile_sha256=hashlib.sha256(read_bytes(root/'profile.json')).hexdigest(),
        campaign_completion_sha256=hashlib.sha256(read_bytes(output/'complete.json')).hexdigest(),
        export_receipt_sha256=hashlib.sha256(read_bytes(output/'export_receipt.json')).hexdigest(),
        archive_sha256=exported['sha256'])


def supervise_launch(root,lock_fd,start_fd):
    """Detached Linux subreaper. Never abandon live children after failed cleanup.

    Uninterruptible kernel tasks can outlast SIGKILL; remain their subreaper and
    publish cleanup_pending until reaped. External SIGKILL/host death cannot be
    made safe by an in-process supervisor and requires operator intervention.
    """
    import select
    root=local_path(root)
    try:
        named=(root/'.lock').stat(); opened=os.fstat(lock_fd)
        if (named.st_dev,named.st_ino)!=(opened.st_dev,opened.st_ino):
            raise ValueError('launch lock identity conflict')
        fcntl.flock(lock_fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        ready,_,_=select.select([start_fd],[],[],10)
        if not ready or os.read(start_fd,1)!=b'1':
            raise ValueError('launcher handshake incomplete')
        os.close(start_fd)
        record=read_json(root/'launch.json')
        if record['pid']!=os.getpid(): raise ValueError('supervisor PID identity conflict')
        require_linux()
        if parse_proc_stat(Path('/proc/self/stat').read_text())[1]!=record['pid_starttime']:
            raise ValueError('supervisor birth identity conflict')
        enable_subreaper()
        tree=OwnedTree(os.getpid()); interrupted=[False]
        def stop_requested(*_): interrupted[0]=True
        for sig in (signal.SIGTERM,signal.SIGINT,signal.SIGHUP): signal.signal(sig,stop_requested)
        state='failed'; code=1; result={}
        try:
            result=execute_steps(root,record,tree,lambda:interrupted[0])
            state='complete'; code=0
        except OperatorStop as exc:
            state=str(exc) if str(exc) in ('deadline','interrupted') else 'failed'
            result={'reason':str(exc)}; code=124 if state=='deadline' else 1
        except Exception:
            result={'reason':'validation_or_execution_failed'}
        finally:
            # A session-changing grandchild is still adopted, not left to init.
            # No blind process-group or unrelated process signaling is used.
            while True:
                try: clean=tree.cleanup(1)
                except OSError: clean=False
                if clean: break
                _status(root,dict(state='cleanup_pending',pid=os.getpid(),complete=False,
                                  reason='owned_descendants_not_yet_reaped'))
                time.sleep(.1)
        receipt=dict(result,state=state,complete=code==0,exit_code=code,pid=os.getpid(),
            config_sha256=record['config_sha256'],operator_sha256s=record['operator_sha256s'],
            launch_sha256=hashlib.sha256(read_bytes(root/'launch.json')).hexdigest(),ended_at=time.time())
        write_new(root/'exit.json',json_bytes(receipt)+b'\n')
        _status(root,receipt)
        return code
    finally:
        os.close(lock_fd)


def status(root):
    root=local_path(root); record=read_json(root/'launch.json'); value=read_json(root/'status.json')
    if value.get('state') not in ('complete','failed','deadline','interrupted'):
        alive=False
        if sys.platform=='linux':
            try: alive=parse_proc_stat(Path(f"/proc/{record['pid']}/stat").read_text())[1]==record['pid_starttime']
            except (FileNotFoundError,ProcessLookupError): pass
        if not alive: return dict(value,state='uncertain',complete=False,retry_allowed=False)
    return dict(value,retry_allowed=False)


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest='action',required=True)
    start=sub.add_parser('launch'); start.add_argument('--config',required=True,type=Path)
    start.add_argument('--config-sha256',required=True); start.add_argument('--launch-dir',required=True,type=Path)
    start.add_argument('--profile-seconds',required=True,type=float); start.add_argument('--execute',action='store_true')
    view=sub.add_parser('status'); view.add_argument('--launch-dir',required=True,type=Path)
    internal=sub.add_parser('_supervise',help=argparse.SUPPRESS)
    internal.add_argument('--launch-dir',required=True,type=Path); internal.add_argument('--fds',nargs=2,type=int,required=True)
    args=parser.parse_args(argv)
    if args.action=='launch':
        print(json.dumps(launch(args.config,args.config_sha256,args.launch_dir,
            profile_seconds=args.profile_seconds,execute=args.execute),sort_keys=True))
    elif args.action=='status': print(json.dumps(status(args.launch_dir),sort_keys=True))
    else: return supervise_launch(args.launch_dir,*args.fds)
    return 0


if __name__=='__main__': raise SystemExit(main())
