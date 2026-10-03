"""Separate full-refinement queue; never changes the accepted Investigator kit."""
import argparse
from contextlib import contextmanager
import hashlib
import importlib.metadata
import json
import math
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import sys
import time

# run_jobs uses full_state as cwd; this also supports an absolute script entry.
if __package__ in (None,''):
    sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from experiments.leaf_reference import investigator_rental as investigator
from experiments.leaf_reference.investigator_rental import budget_guard,exclusive,export_results,verify_results

MODULE='experiments.leaf_reference.full_refinement_rental'
DIRECTORY='experiments/leaf_reference/full_refinement_rental'
CONDITIONS=('qwen8b_pretrained','qwen8b_lora')


@contextmanager
def _cancellation_signals():
    """CLI/main-thread cancellation must unwind through owned-child cleanup."""
    def cancelled(number,frame):
        raise InterruptedError(f'queue cancelled by signal {number}')
    previous={number:signal.getsignal(number) for number in (signal.SIGTERM,signal.SIGINT)}
    try:
        for number in previous:signal.signal(number,cancelled)
        yield
    finally:
        for number,handler in previous.items():signal.signal(number,handler)


def _group_running(pgid):
    listing=subprocess.run(['ps','-ax','-o','pgid=,stat='],capture_output=True,text=True,check=True,timeout=2)
    return any(int(parts[0])==pgid and not parts[1].startswith('Z')
               for line in listing.stdout.splitlines() if len(parts:=line.split())==2)


def _signal_phase(pgid,number):
    try:os.killpg(pgid,number)
    except ProcessLookupError:pass
    except PermissionError:
        # Darwin can return EPERM for an exited/zombie-only group. Never mask
        # it for an executing member; inspect only OS process-group/state data.
        if _group_running(pgid):raise


def _stop_phase(process):
    """Only the session created for this phase; never the launcher's group."""
    previous={number:signal.getsignal(number) for number in (signal.SIGTERM,signal.SIGINT)}
    try:
        # A second cancellation must not cut short cleanup and release locks.
        for number in previous:signal.signal(number,signal.SIG_IGN)
        _signal_phase(process.pid,signal.SIGTERM)
        if _group_running(process.pid):time.sleep(1.)
        _signal_phase(process.pid,signal.SIGKILL)
        process.wait(timeout=5)
        until=time.monotonic()+1.
        while _group_running(process.pid):
            if time.monotonic()>=until:raise RuntimeError('owned process group did not stop')
            time.sleep(.02)
    finally:
        for number,handler in previous.items():signal.signal(number,handler)


def _run_phase(command,root,log,deadline):
    process=None
    try:
        process=subprocess.Popen(command,cwd=root,stdin=subprocess.DEVNULL,stdout=log,
            stderr=subprocess.STDOUT,start_new_session=True,close_fds=True)
        return process.wait(timeout=max(.01,deadline-time.time()))
    finally:
        if process is not None:_stop_phase(process)


def run_jobs(jobs,root,*,fingerprint,deadline):
    """Same exact receipt contract; outer phases own/clean their whole session.

    Adapted narrowly from the immutable Investigator job loop. Its process-only
    timeout cannot supervise this wrapper's nested Investigator worker tree.
    """
    root=Path(root).resolve();state=root/'state';state.mkdir(parents=True,exist_ok=True)
    if not math.isfinite(deadline):raise ValueError('finite deadline required')
    with exclusive(state/'queue.lock'),_cancellation_signals():
        completed=[]
        for item in jobs:
            identity=dict(fingerprint=fingerprint,job=item)
            receipt_path=state/(item['id']+'.json');started_path=state/(item['id']+'.started.json')
            if receipt_path.exists():
                receipt=json.loads(receipt_path.read_text())
                if receipt['identity']!=identity:raise ValueError('completed job identity differs')
                if (type(receipt.get('outputs')) is not dict or set(receipt['outputs'])!=set(item['outputs'])
                        or any(type(sha) is not str or re.fullmatch('[0-9a-f]{64}',sha) is None
                               for sha in receipt['outputs'].values())):
                    raise ValueError('completed output receipt does not cover exact required files')
                for name,sha in receipt['outputs'].items():
                    if investigator.digest(investigator.safe_member(root,name))!=sha:
                        raise ValueError('completed output differs: '+name)
                completed.append(item['id']);continue
            if started_path.exists() or any((root/p).exists() for p in item['outputs']):
                raise ValueError('incomplete job requires diagnosis; no blind overwrite: '+item['id'])
            if time.time()>=deadline:raise ValueError('rental deadline expired')
            if shutil.disk_usage(root).free<15*2**30:raise ValueError('less than 15 GiB free disk')
            investigator.write_json(started_path,dict(identity=identity,started_at=time.time()))
            status=dict(status='running',pid=os.getpid(),active=item['id'],completed=completed,total=len(jobs))
            investigator.write_json(state/'queue-state.json',status)
            print('START '+item['id'],flush=True)
            try:
                with (state/(item['id']+'.log')).open('x') as log:
                    returncode=_run_phase(item['command'],root,log,deadline)
                if returncode!=0:raise RuntimeError(f'{item["id"]} failed with exit {returncode}')
                outputs={name:investigator.digest(investigator.safe_member(root,name)) for name in item['outputs']}
                investigator.write_json(receipt_path,dict(identity=identity,outputs=outputs,finished_at=time.time()))
            except BaseException as exc:
                investigator.write_json(state/'queue-state.json',dict(status,status='failed',error=str(exc),finished_at=time.time()))
                raise
            completed.append(item['id']);print('DONE '+item['id'],flush=True)
        investigator.write_json(state/'queue-state.json',dict(status='jobs_complete',completed=completed,
            total=len(jobs),pid=os.getpid(),finished_at=time.time()))
    return completed


def phase_names():
    return ['qwen8-smoke','investigator','qwen8-fit']+[
        f'{scope}-{condition}' for scope in ('validation','external')
        for condition in CONDITIONS]


def load_recipe(root):
    recipe=json.loads((Path(root)/DIRECTORY/'recipe.json').read_text())
    if (set(recipe)!={'schema_version','synthetic','qwen8'} or recipe['schema_version']!=1
            or type(recipe['synthetic']) is not bool
            or recipe['qwen8']!=dict(epochs=3,seed=20260921)):
        raise ValueError('full recipe differs from fixed approved settings')
    return recipe


def verify_full_kit(root):
    root=Path(root).resolve()
    record=json.loads((root/'FULL_MANIFEST.json').read_text())
    if (set(record)!={'schema_version','root','base_manifest_sha256','files'}
            or record['schema_version']!=1 or record['root']!='full_leaf_refinement_20260923'
            or record['base_manifest_sha256']!=investigator.digest(root/'KIT_MANIFEST.json')
            or type(record['files']) is not dict or 'FULL_MANIFEST.json' in record['files']):
        raise ValueError('invalid full manifest identity')
    base=json.loads((root/'KIT_MANIFEST.json').read_text())
    if 'KIT_MANIFEST.json' not in record['files'] or any(record['files'].get(k)!=v for k,v in base['files'].items()):
        raise ValueError('full manifest must preserve every original member')
    for name,identity in record['files'].items():
        path=investigator.safe_member(root,name)
        if (type(identity) is not dict or set(identity)!={'bytes','sha256'}
                or path.stat().st_size!=identity['bytes'] or investigator.digest(path)!=identity['sha256']):
            raise ValueError('full kit file differs: '+name)
    return len(record['files'])


def full_jobs(root,*,device,snapshot,deadline):
    root=Path(root).resolve();jobs=[]
    script=root/'experiments/leaf_reference/full_refinement_rental.py'
    for phase in phase_names():
        command=[sys.executable,'-u',str(script),'step',phase,'--root',str(root),
            '--device',device,'--snapshot',str(snapshot),'--deadline',str(deadline)]
        if phase=='investigator': files=['investigator.json']
        elif phase=='qwen8-smoke': files=['qwen8_results/smoke/smoke.json']
        elif phase=='qwen8-fit': files=['qwen8_results/fit/selected.pt','qwen8_results/fit/history.json']
        else: files=[f'qwen8_results/{phase}/{name}' for name in
                    ('predictions.jsonl','predictions.jsonl.binding.json','metrics.json')]
        jobs.append(dict(id=phase,command=command,outputs=files))
    return jobs


def execute_step(root,phase,*,device,snapshot,deadline):
    root=Path(root).resolve();workspace=root/'full_state'
    if phase not in phase_names() or time.time()>=deadline: raise ValueError('invalid phase or expired deadline')
    if phase=='investigator':
        guard=json.loads((workspace/'rental.json').read_text())
        if guard['deadline']!=deadline: raise ValueError('phase deadline differs')
        result=investigator.run_study(root,device=device,guard=guard)
        verified=verify_results(root/'investigator_results.tar.gz')
        investigator.write_json(workspace/'investigator.json',dict(completion=result,archive=verified))
        return result
    # Same mutex as the immutable standalone Investigator, not just a new lock.
    with exclusive(root/'state/run.lock'):
        guard=json.loads((workspace/'rental.json').read_text())
        if guard['deadline']!=deadline: raise ValueError('phase deadline differs')
        _check_guard(guard)
        recipe=load_recipe(root);source=root/'prepared/source.json'
        from experiments.leaf_reference.qwen8_train import fit_qwen8,predict_qwen8,smoke_qwen8
        if phase=='qwen8-smoke':
            return smoke_qwen8(source,workspace/'qwen8_results/smoke',snapshot=snapshot,
                synthetic=recipe['synthetic'],deadline=deadline)
        if phase=='qwen8-fit':
            return fit_qwen8(source,workspace/'qwen8_results/fit',snapshot=snapshot,
                **recipe['qwen8'],resume=False,synthetic=recipe['synthetic'],deadline=deadline)
        from experiments.leaf_reference.qwen8_evaluate import evaluate_qwen8
        scope,condition=phase.split('-',1)
        manifest=root/('prepared/validation.json' if scope=='validation' else 'prepared/heldout.json')
        output=workspace/f'qwen8_results/{phase}'
        output.mkdir(parents=True,exist_ok=False)
        result=predict_qwen8(manifest,output/'predictions.jsonl',snapshot=snapshot,condition=condition,
            checkpoint=workspace/'qwen8_results/fit/selected.pt' if condition=='qwen8b_lora' else None,
            scope=scope,source_manifest_path=source,synthetic=recipe['synthetic'],deadline=deadline)
        baseline=workspace/f'qwen8_results/{scope}-qwen8b_pretrained/predictions.jsonl' if condition=='qwen8b_lora' else None
        report=evaluate_qwen8(manifest,output/'predictions.jsonl',output/'metrics.json',
            baseline_predictions=baseline,scope=scope,source_manifest_path=source,synthetic=recipe['synthetic'])
        if not report['complete'] or report['status_counts']['error']:
            raise RuntimeError('Qwen prediction incomplete/errors; inspect retained records')
        return result


def export_members(root,jobs):
    root=Path(root)
    members=['investigator_results.tar.gz','investigator_results.tar.gz.json','FULL_MANIFEST.json']
    members += ['full_state/'+p for job in jobs for p in job['outputs']]
    members += ['full_state/'+p for p in ('rental.json','environment.json','assets.json','state/queue-state.json')]
    members += [f'full_state/state/{job["id"]}.json' for job in jobs]
    base=json.loads((root/'KIT_MANIFEST.json').read_text())['files']
    full=json.loads((root/'FULL_MANIFEST.json').read_text())['files']
    # Accepted code, pixels/provenance and Investigator predictions already live
    # in the one nested selected-only archive. Add only the new code/provenance.
    members += [p for p in full if p not in base and p!='KIT_MANIFEST.json']
    return members


def preflight(root,*,device,snapshot):
    if device not in ('cpu','cuda','cuda:0'):
        raise ValueError('device must be the single visible CUDA device (cuda:0), or synthetic cpu')
    root=Path(root).resolve();count=verify_full_kit(root);recipe=load_recipe(root)
    if investigator.load_recipe(root)['synthetic']!=recipe['synthetic']:
        raise ValueError('original and full recipe synthetic status differs')
    investigator.prepare(root)
    environment=investigator.preflight(root,device=device)
    from experiments.leaf_reference.full_refinement_assets import verify_snapshot
    from experiments.leaf_reference.qwen8_runtime import validate_snapshot
    from experiments.leaf_reference.qwen8_evaluate import load_qwen8_manifest
    assets=verify_snapshot(snapshot,root/DIRECTORY/'qwen8_snapshot.json')
    snapshot_identity=validate_snapshot(snapshot)
    if not assets['verified']: raise ValueError('staged Qwen assets not verified')
    for scope,name in (('validation','validation'),('external','heldout')):
        load_qwen8_manifest(root/f'prepared/{name}.json',scope=scope,
            source_manifest_path=root/'prepared/source.json',synthetic=recipe['synthetic'])
    if not recipe['synthetic']:
        import torch
        if not torch.cuda.is_bf16_supported(): raise ValueError('Qwen requires CUDA BF16; no fallback')
    dependencies={name:importlib.metadata.version(name) for name in
                  ('transformers','peft','huggingface-hub','accelerate','tokenizers','safetensors')}
    return dict(investigator=environment,dependencies=dependencies,full_files=count,snapshot=str(snapshot),
        snapshot_identity=snapshot_identity,assets=assets,queue=phase_names(),synthetic=recipe['synthetic'])


def _check_guard(guard):
    current=budget_guard(started_at=guard['started_at'],now=time.time(),hourly_rate=guard['hourly_rate'],
        spent_usd=guard['spent_usd'],max_hours=guard['max_hours'])
    if current!=guard: raise ValueError('budget identity differs')


def _retain_guard(workspace,guard):
    _check_guard(guard)
    path=workspace/'rental.json'
    if path.exists():
        if json.loads(path.read_text())!=guard: raise ValueError('preserve original rental clock and budget')
    else: investigator.write_json(path,guard)


def run_full(root,*,device,snapshot,guard):
    root=Path(root).resolve();workspace=root/'full_state'
    with exclusive(workspace/'run.lock'):
        _retain_guard(workspace,guard)
        environment=preflight(root,device=device,snapshot=snapshot)
        fingerprint=hashlib.sha256(json.dumps(dict(full=investigator.digest(root/'FULL_MANIFEST.json'),
            device=device,snapshot=str(snapshot),snapshot_identity=environment['snapshot_identity'],
            assets=environment['assets'],budget=guard,
            prepared={name:investigator.digest(root/f'prepared/{name}.json') for name in ('source','validation','heldout')}),
            sort_keys=True,allow_nan=False).encode()).hexdigest()
        if not (workspace/'environment.json').exists():
            investigator.write_json(workspace/'environment.json',environment)
        if not (workspace/'assets.json').exists():
            investigator.write_json(workspace/'assets.json',environment['assets'])
        jobs=full_jobs(root,device=device,snapshot=snapshot,deadline=guard['deadline'])
        # Always reauthenticate every declared output, including after completion.
        run_jobs(jobs,workspace,fingerprint=fingerprint,deadline=guard['deadline'])
        verified=verify_results(root/'investigator_results.tar.gz')
        if json.loads((workspace/'investigator.json').read_text())['archive']!=verified:
            raise ValueError('original Investigator export identity differs')
        completed=workspace/'completion.json';archive=root/'full_refinement_results.tar.gz'
        if completed.exists():
            record=json.loads(completed.read_text())
            receipt=verify_results(archive)
            if record['fingerprint']!=fingerprint or record['sha256']!=receipt['sha256']:
                raise ValueError('completed full export identity differs')
            return record
        _check_guard(guard)
        receipt=export_results(root,archive,export_members(root,jobs))
        record=dict(status='complete',fingerprint=fingerprint,archive=archive.name,sha256=receipt['sha256'],
            bytes=receipt['bytes'],outer_jobs=len(jobs),investigator_jobs=9,finished_at=time.time())
        investigator.write_json(completed,record)
        return record


def launch(root,*,device,snapshot,guard):
    root=Path(root).resolve();workspace=root/'full_state'
    with exclusive(workspace/'launch.lock'):
        receipt=workspace/'launch.json'
        if receipt.exists():
            previous=json.loads(receipt.read_text())
            try: os.kill(previous['pid'],0)
            except ProcessLookupError: pass
            else: raise ValueError('previous launched PID still exists; inspect before launching')
        _retain_guard(workspace,guard)
        # Require fully staged local assets before detaching; never fetch here.
        preflight(root,device=device,snapshot=snapshot)
        command=[sys.executable,'-u','-m',MODULE,'run','--root',str(root),'--device',device,'--snapshot',str(snapshot),
            '--started-at',str(guard['started_at']),'--hourly-rate',str(guard['hourly_rate']),
            '--spent-usd',str(guard['spent_usd']),'--max-hours',str(guard['max_hours'])]
        log_path=workspace/f'launch-{time.time_ns()}.log'
        with log_path.open('x') as log:
            process=subprocess.Popen(command,cwd=root,stdin=subprocess.DEVNULL,stdout=log,
                stderr=subprocess.STDOUT,start_new_session=True,close_fds=True)
        record=dict(pid=process.pid,log=str(log_path),command=command,budget=guard)
        investigator.write_json(receipt,record)
        return record


def parser():
    result=argparse.ArgumentParser(description=__doc__)
    commands=result.add_subparsers(dest='operation',required=True)
    for operation in ('prepare','preflight','run','launch','step','verify-results'):
        sub=commands.add_parser(operation);sub.add_argument('--root',default='.')
        sub.add_argument('--device',default='cuda')
        if operation in ('preflight','run','launch','step'): sub.add_argument('--snapshot',required=True)
        if operation in ('run','launch'):
            sub.add_argument('--started-at',required=True,type=float)
            sub.add_argument('--hourly-rate',required=True,type=float)
            sub.add_argument('--spent-usd',required=True,type=float)
            sub.add_argument('--max-hours',default=6,type=float)
        if operation=='step':
            sub.add_argument('phase',choices=phase_names());sub.add_argument('--deadline',required=True,type=float)
        if operation=='verify-results': sub.add_argument('archive')
    return result


def main():
    args=parser().parse_args();root=Path(args.root).resolve()
    if args.operation=='verify-results': result=verify_results(args.archive)
    elif args.operation=='prepare':
        verify_full_kit(root);investigator.prepare(root);return
    elif args.operation=='preflight': result=preflight(root,device=args.device,snapshot=args.snapshot)
    elif args.operation=='step':
        result=execute_step(root,args.phase,device=args.device,snapshot=args.snapshot,deadline=args.deadline)
    else:
        guard=budget_guard(started_at=args.started_at,now=time.time(),hourly_rate=args.hourly_rate,
            spent_usd=args.spent_usd,max_hours=args.max_hours)
        action=launch if args.operation=='launch' else run_full
        result=action(root,device=args.device,snapshot=args.snapshot,guard=guard)
    print(json.dumps(result,sort_keys=True,indent=2))


if __name__=='__main__':
    try: main()
    except (ValueError,RuntimeError,subprocess.TimeoutExpired) as exc:
        print(str(exc),file=sys.stderr);raise SystemExit(3)
