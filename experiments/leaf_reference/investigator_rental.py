"""One bounded Investigator queue, without provider lifecycle or model downloads."""
import argparse
from contextlib import contextmanager
import fcntl
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
import tarfile
import time

POLICIES=('learned','random','fixed','preview_contrast')
MODULE='experiments.leaf_reference.investigator_rental'
RECIPE=dict(epochs=10,policy_epochs=5,batch_size=8,image_size=224,
            learning_rate=.001,threads=2,seed=20260924)


def digest(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()


def write_json(path,value):
    path=Path(path); path.parent.mkdir(parents=True,exist_ok=True)
    temporary=path.with_name(path.name+'.tmp')
    with temporary.open('w') as stream:
        json.dump(value,stream,sort_keys=True,indent=2,allow_nan=False);stream.write('\n')
    temporary.replace(path)


def phase_names():
    return ['fit']+[f'{scope}-{policy}' for scope in ('validation','external') for policy in POLICIES]


def budget_guard(*,started_at,now,hourly_rate,spent_usd,max_hours=6):
    values=(started_at,now,hourly_rate,spent_usd,max_hours)
    if any(type(v) not in (int,float) or not math.isfinite(v) for v in values):
        raise ValueError('finite spending and clock values required')
    if not (0<started_at<=now and hourly_rate>0 and spent_usd>=20 and 0<max_hours<=6):
        raise ValueError('original rental clock, actual rate, prior costs >=20 and at most six hours required')
    total=spent_usd+120+hourly_rate*max_hours
    if total>300:
        raise ValueError('requested window exceeds cumulative USD300 including USD120 reserve')
    deadline=started_at+max_hours*3600
    if now>=deadline: raise ValueError('rental window expired; do not silently reset it')
    return dict(started_at=started_at,hourly_rate=hourly_rate,spent_usd=spent_usd,
        max_hours=max_hours,deadline=deadline,project_ceiling_usd=300,reserve_usd=120,
        projected_total_usd=total,billing_note='Application exit does not stop provider billing.')


def safe_member(root,name):
    path=Path(name)
    if path.is_absolute() or '..' in path.parts or not path.parts:
        raise ValueError('unsafe relative member')
    full=Path(root)/path
    if full.is_symlink() or full.resolve()!=full.absolute() or not full.is_file():
        raise ValueError('missing or linked member: '+name)
    return full


@contextmanager
def exclusive(path):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('a') as lock:
        try: fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError as exc: raise ValueError('another queue is running') from exc
        try: yield
        finally: fcntl.flock(lock,fcntl.LOCK_UN)


def run_jobs(jobs,root,*,fingerprint,deadline):
    """Adopt completed receipts only; never automatically overwrite a partial job."""
    root=Path(root).resolve();state=root/'state';state.mkdir(parents=True,exist_ok=True)
    if not math.isfinite(deadline): raise ValueError('finite deadline required')
    with exclusive(state/'queue.lock'):
        completed=[]
        for item in jobs:
            identity=dict(fingerprint=fingerprint,job=item)
            receipt_path=state/(item['id']+'.json')
            started_path=state/(item['id']+'.started.json')
            if receipt_path.exists():
                receipt=json.loads(receipt_path.read_text())
                if receipt['identity']!=identity: raise ValueError('completed job identity differs')
                if (type(receipt.get('outputs')) is not dict or set(receipt['outputs'])!=set(item['outputs'])
                        or any(type(sha) is not str or re.fullmatch('[0-9a-f]{64}',sha) is None
                               for sha in receipt['outputs'].values())):
                    raise ValueError('completed output receipt does not cover exact required files')
                for name,sha in receipt['outputs'].items():
                    if digest(safe_member(root,name))!=sha: raise ValueError('completed output differs: '+name)
                completed.append(item['id']);continue
            if started_path.exists() or any((root/p).exists() for p in item['outputs']):
                raise ValueError('incomplete job requires diagnosis; no blind overwrite: '+item['id'])
            if time.time()>=deadline: raise ValueError('rental deadline expired')
            if shutil.disk_usage(root).free<15*2**30: raise ValueError('less than 15 GiB free disk')
            write_json(started_path,dict(identity=identity,started_at=time.time()))
            status=dict(status='running',pid=os.getpid(),active=item['id'],completed=completed,total=len(jobs))
            write_json(state/'queue-state.json',status)
            print('START '+item['id'],flush=True)
            try:
                with (state/(item['id']+'.log')).open('x') as log:
                    result=subprocess.run(item['command'],cwd=root,stdin=subprocess.DEVNULL,
                        stdout=log,stderr=subprocess.STDOUT,timeout=max(.01,deadline-time.time()))
                if result.returncode!=0: raise RuntimeError(f'{item["id"]} failed with exit {result.returncode}')
                outputs={name:digest(safe_member(root,name)) for name in item['outputs']}
                write_json(receipt_path,dict(identity=identity,outputs=outputs,finished_at=time.time()))
            except Exception as exc:
                write_json(state/'queue-state.json',dict(status,status='failed',error=str(exc),finished_at=time.time()))
                raise
            completed.append(item['id']);print('DONE '+item['id'],flush=True)
        write_json(state/'queue-state.json',dict(status='jobs_complete',completed=completed,
            total=len(jobs),pid=os.getpid(),finished_at=time.time()))
    return completed


def export_results(root,archive,members):
    root=Path(root).resolve();archive=Path(archive)
    receipt=Path(str(archive)+'.json')
    if archive.exists() or receipt.exists(): raise ValueError('existing export refused')
    if len(set(members))!=len(members): raise ValueError('duplicate export member')
    files=[]
    for name in members:
        if Path(name).name in ('last.pt','optimizer.pt') or any(p in ('models','images','.venv','__pycache__') for p in Path(name).parts):
            raise ValueError('redundant model/image/optimizer/cache export refused')
        files.append((name,safe_member(root,name)))
    temporary=archive.with_name(archive.name+'.partial')
    if temporary.exists(): raise ValueError('partial export requires diagnosis')
    with tarfile.open(temporary,'w:gz') as bundle:
        for name,path in files: bundle.add(path,arcname=name,recursive=False)
    temporary.replace(archive)
    record=dict(sha256=digest(archive),bytes=archive.stat().st_size,members=members,
                member_sha256={name:digest(path) for name,path in files})
    write_json(receipt,record)
    return record


def verify_results(archive):
    """Authenticate downloaded result bytes and members, without extraction."""
    archive=Path(archive);record=json.loads(Path(str(archive)+'.json').read_text())
    if (archive.stat().st_size!=record['bytes'] or digest(archive)!=record['sha256']
            or len(record['members'])!=len(set(record['members']))
            or set(record['members'])!=set(record['member_sha256'])):
        raise ValueError('result archive receipt differs')
    seen=set()
    with tarfile.open(archive,'r:gz') as bundle:
        for item in bundle:
            path=Path(item.name)
            if (not item.isfile() or item.name in seen or item.name not in record['member_sha256']
                    or path.is_absolute() or '..' in path.parts):
                raise ValueError('unexpected or unsafe result member')
            stream=bundle.extractfile(item)
            if hashlib.file_digest(stream,'sha256').hexdigest()!=record['member_sha256'][item.name]:
                raise ValueError('result member bytes differ')
            seen.add(item.name)
    if seen!=set(record['members']): raise ValueError('result members missing')
    return record


def prepare(root):
    """Create host-local manifests, leaving original cohort files byte-identical."""
    root=Path(root).resolve()
    for name in ('source','validation','heldout'):
        document=json.loads((root/f'data/manifests/{name}.json').read_text())
        document['image_root']=str(root/'data/images')
        target=root/f'prepared/{name}.json'
        if target.exists():
            if json.loads(target.read_text())!=document: raise ValueError('prepared manifest differs')
        else: write_json(target,document)


def verify_kit(root):
    root=Path(root).resolve()
    manifest=json.loads((root/'KIT_MANIFEST.json').read_text())
    for name,record in manifest['files'].items():
        file=safe_member(root,name)
        if file.stat().st_size!=record['bytes'] or digest(file)!=record['sha256']:
            raise ValueError('kit file integrity differs: '+name)
    return len(manifest['files'])


def study_jobs(root,*,device,deadline):
    jobs=[]
    for phase in phase_names():
        command=[sys.executable,'-u','-m',MODULE,'step',phase,'--root',str(Path(root).resolve()),
                 '--device',device,'--deadline',str(deadline)]
        files=(['selected.pt','history.json'] if phase=='fit' else
               ['predictions.jsonl','predictions.jsonl.binding.json','metrics.json'])
        jobs.append(dict(id=phase,command=command,outputs=[f'results/{phase}/{name}' for name in files]))
    return jobs


def load_recipe(root):
    recipe=json.loads((Path(root)/'experiments/leaf_reference/investigator_rental/recipe.json').read_text())
    if set(recipe)!={'schema_version','synthetic','fit'} or recipe['schema_version']!=1 or type(recipe['synthetic']) is not bool:
        raise ValueError('unknown recipe')
    expected=(dict(RECIPE,epochs=1,policy_epochs=1,image_size=64,threads=1) if recipe['synthetic'] else RECIPE)
    if recipe['fit']!=expected: raise ValueError('recipe differs from fixed approved settings')
    return recipe


def preflight(root,*,device='cuda'):
    root=Path(root).resolve();count=verify_kit(root);recipe=load_recipe(root)
    from .investigator_gpu_evaluate import load_prediction_manifest,validate_device
    validate_device(device)
    for scope,name in (('validation','validation'),('external','heldout')):
        load_prediction_manifest(root/f'prepared/{name}.json',scope=scope,
            source_manifest_path=root/'prepared/source.json',synthetic=recipe['synthetic'])
    free=shutil.disk_usage(root).free
    if free<15*2**30: raise ValueError('at least 15 GiB free required')
    import torch
    import torchvision
    import PIL
    if device.startswith('cuda') and not torch.cuda.is_available(): raise ValueError('CUDA unavailable; no CPU fallback')
    if not recipe['synthetic'] and not device.startswith('cuda'):
        raise ValueError('real rental recipe requires explicit CUDA')
    if not recipe['synthetic']:
        from .relative_train import ENCODER_SHA256
        if digest(root/'models/mobilenet_v3_small-047dcff4.pth')!=ENCODER_SHA256: raise ValueError('encoder pin differs')
    return dict(kit_files=count,synthetic=recipe['synthetic'],free_bytes=free,
        device=device,device_name=torch.cuda.get_device_name(device) if device.startswith('cuda') else platform.processor(),
        python=platform.python_version(),torch=str(torch.__version__),torchvision=str(torchvision.__version__),
        pillow=PIL.__version__,cuda=torch.version.cuda,platform=platform.platform(),queue=phase_names())


def smoke_step(model,batch,config,device):
    import torch
    from . import investigator_train as base
    from .investigator_gpu_train import _precision_policy
    paths=[base.pair_trajectory(r['item']['image_id'],seed=config['seed'],epoch=0) for r in batch]
    labels=torch.tensor([base.LABELS.index(r['item']['label_id']) for r in batch],device=device)
    with _precision_policy(device):
        losses=base._classifier_losses(model,base._encode(model,batch,config,device,paths),labels,paths)
        if not torch.isfinite(losses).all(): raise ValueError('nonfinite CUDA smoke')
        losses.mean().backward()


def smoke(root,*,device,deadline):
    """Generated two-stage roundtrip, then one source-training CUDA minibatch."""
    if time.time()>=deadline: raise ValueError('expired before CUDA smoke')
    recipe=load_recipe(root)
    if recipe['synthetic']: return dict(synthetic=True,note='actual CPU generated fit supplies engineering smoke')
    from .investigator_gpu_smoke import run_smoke
    roundtrip=run_smoke(Path(root)/'state/cuda-engineering',device=device,deadline=min(deadline,time.time()+120))
    import torch
    from .investigator import build_investigator_model
    from .automatic_train import load_automatic_inputs
    _,records=load_automatic_inputs(Path(root)/'prepared/source.json',purpose='train')
    batch=[r for r in records if r['item']['split']=='train'][:recipe['fit']['batch_size']]
    torch.set_num_threads(recipe['fit']['threads']);torch.manual_seed(recipe['fit']['seed'])
    torch.cuda.reset_peak_memory_stats(device)
    model=build_investigator_model(encoder_weights=Path(root)/'models/mobilenet_v3_small-047dcff4.pth').to(device)
    started=time.perf_counter()
    smoke_step(model,batch,recipe['fit'],torch.device(device));torch.cuda.synchronize(device)
    result=dict(synthetic=False,purpose='disposable training-only CUDA smoke',samples=len(batch),
        precision='float32',amp_enabled=False,tf32_matmul=False,tf32_cudnn=False,
        seconds=time.perf_counter()-started,peak_allocated_bytes=torch.cuda.max_memory_allocated(device),
        generated_roundtrip=roundtrip)
    del model
    torch.cuda.empty_cache()
    return result


def execute_step(root,phase,*,device,deadline):
    root=Path(root).resolve();recipe=load_recipe(root)
    source=root/'prepared/source.json';output=root/f'results/{phase}'
    if time.time()>=deadline: raise ValueError('rental window expired')
    if phase=='fit':
        from .investigator_gpu_train import fit_investigator
        result=fit_investigator(source,output,encoder_weights=None if recipe['synthetic'] else root/'models/mobilenet_v3_small-047dcff4.pth',
            **recipe['fit'],device=device,synthetic=recipe['synthetic'],deadline=deadline)
        if not result['complete']: raise RuntimeError('fit incomplete; checkpoint preserved, resume unsupported')
    else:
        if phase not in phase_names(): raise ValueError('unknown phase')
        from .investigator_gpu_predict import predict_investigator
        from .investigator_gpu_evaluate import evaluate_investigator
        scope,policy=phase.split('-',1);manifest=root/('prepared/heldout.json' if scope=='external' else 'prepared/validation.json')
        result=predict_investigator(manifest,root/'results/fit/selected.pt',output,policy=policy,
            device=device,synthetic=recipe['synthetic'],threads=recipe['fit']['threads'],seed=recipe['fit']['seed'],
            scope=scope,source_manifest_path=source)
        report=evaluate_investigator(manifest,output/'predictions.jsonl',output/'metrics.json',
            scope=scope,source_manifest_path=source,synthetic=recipe['synthetic'])
        if not report['complete'] or result['errors']: raise RuntimeError('prediction errors retained; inspect before continuing')
    print(json.dumps(result,sort_keys=True),flush=True)


def run_study(root,*,device,guard):
    root=Path(root).resolve();state=root/'state';state.mkdir(parents=True,exist_ok=True)
    with exclusive(state/'run.lock'):
        prepare(root)
        environment=preflight(root,device=device)
        fingerprint=hashlib.sha256(json.dumps(dict(kit=digest(root/'KIT_MANIFEST.json'),device=device,
            prepared={name:digest(root/f'prepared/{name}.json') for name in ('source','validation','heldout')},
            budget=guard),sort_keys=True).encode()).hexdigest()
        budget_path=state/'rental.json'
        if budget_path.exists():
            if json.loads(budget_path.read_text())!=guard: raise ValueError('rental identity differs; preserve original clock')
        else: write_json(budget_path,guard)
        jobs=study_jobs(root,device=device,deadline=guard['deadline'])
        completed=state/'completion.json'
        if completed.exists():
            record=json.loads(completed.read_text())
            if record['fingerprint']!=fingerprint: raise ValueError('completed identity differs')
            receipt=json.loads((root/'investigator_results.tar.gz.json').read_text())
            if digest(root/'investigator_results.tar.gz')!=receipt['sha256']: raise ValueError('export bytes differ')
            return record
        if not (state/'smoke.json').exists():
            write_json(state/'environment.json',environment)
            write_json(state/'smoke.json',smoke(root,device=device,deadline=guard['deadline']))
        run_jobs(jobs,root,fingerprint=fingerprint,deadline=guard['deadline'])
        summary=dict(synthetic=load_recipe(root)['synthetic'],method='leaf_investigator_v1',
            caveat='Source validation is selection-exposed; external cohort was used in prior project experiments.',
            reports={p:json.loads((root/f'results/{p}/metrics.json').read_text()) for p in phase_names()[1:]})
        write_json(root/'results/summary.json',summary)
        members=[file for item in jobs for file in item['outputs']]
        members+=['results/summary.json','state/rental.json','state/environment.json','state/smoke.json','state/queue-state.json']
        members += [f'state/{p}.json' for p in phase_names()]
        members += [f'prepared/{p}.json' for p in ('source','validation','heldout')]
        kit=json.loads((root/'KIT_MANIFEST.json').read_text())
        members += [p for p in kit['files'] if p.startswith(('experiments/','data/manifests/','data/provenance/'))]
        members += ['KIT_MANIFEST.json']
        receipt=export_results(root,root/'investigator_results.tar.gz',members)
        record=dict(status='complete',fingerprint=fingerprint,archive='investigator_results.tar.gz',
            sha256=receipt['sha256'],bytes=receipt['bytes'],jobs=len(jobs),finished_at=time.time())
        write_json(completed,record)
        print('COMPLETE: download archive and receipt; GPU billing continues until provider STOP.',flush=True)
        return record


def parser():
    result=argparse.ArgumentParser(description=__doc__);commands=result.add_subparsers(dest='operation',required=True)
    for operation in ('prepare','preflight','run','launch','step','verify-results'):
        sub=commands.add_parser(operation);sub.add_argument('--root',default='.')
        sub.add_argument('--device',default='cuda')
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
    if args.operation=='verify-results': print(json.dumps(verify_results(args.archive),indent=2));return
    if args.operation=='prepare': prepare(root);return
    if args.operation=='preflight': print(json.dumps(preflight(root,device=args.device),indent=2));return
    if args.operation=='step': execute_step(root,args.phase,device=args.device,deadline=args.deadline);return
    guard=budget_guard(started_at=args.started_at,now=time.time(),hourly_rate=args.hourly_rate,
        spent_usd=args.spent_usd,max_hours=args.max_hours)
    if args.operation=='run': print(json.dumps(run_study(root,device=args.device,guard=guard),indent=2));return
    state=root/'state';state.mkdir(parents=True,exist_ok=True)
    with exclusive(state/'launch.lock'):
        receipt=state/'launch.json'
        if receipt.exists():
            previous=json.loads(receipt.read_text())
            try: os.kill(previous['pid'],0)
            except ProcessLookupError: pass
            else: raise ValueError('previous launched PID still exists; inspect before launching')
        command=[sys.executable,'-u','-m',MODULE,'run','--root',str(root),'--device',args.device,
            '--started-at',str(args.started_at),'--hourly-rate',str(args.hourly_rate),
            '--spent-usd',str(args.spent_usd),'--max-hours',str(args.max_hours)]
        log_path=state/f'launch-{time.time_ns()}.log'
        with log_path.open('x') as log:
            process=subprocess.Popen(command,cwd=root,stdin=subprocess.DEVNULL,stdout=log,
                stderr=subprocess.STDOUT,start_new_session=True,close_fds=True)
        record=dict(pid=process.pid,log=str(log_path),command=command,budget=guard)
        write_json(receipt,record);print(json.dumps(record,indent=2))


if __name__=='__main__':
    try: main()
    except (ValueError,RuntimeError,subprocess.TimeoutExpired) as exc:
        print(str(exc),file=sys.stderr);raise SystemExit(3)
