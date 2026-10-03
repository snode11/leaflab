"""Sequential leaf-only continuation; prior selected models remain read-only."""
import argparse
import fcntl
import hashlib
import json
from pathlib import Path
import platform
import shutil
import sys
import time

from .matched_evaluate import CONDITIONS, COMPACT, SPECIALISTS, _manifests, write_streams
from .queue import _positive, execute, record_inputs

METHOD_ID='leaf_matched_continuation_v1'
PATH_KEYS=('output','training_manifest','validation_manifest','prediction_manifest',
           'prior_source_output','qwen_snapshot','gemma_snapshot','resnet_weights',
           'efficientnet_weights','openclip_checkpoint')


def load_config(path):
    path=Path(path).resolve(strict=True)
    config=json.loads(path.read_bytes())
    for key in PATH_KEYS:
        value=config.get(key)
        if isinstance(value,str) and value.strip():
            candidate=path.parent/value
            if any(p.is_symlink() for p in (candidate,*candidate.parents)):
                raise ValueError(key+' traverses a symlink')
            config[key]=str(candidate.resolve())
    return config


def validate_config(config):
    from .matched_export import PRIOR_SOURCE_EXPORT
    if (config.get('method_id')!=METHOD_ID or config.get('phase')!='matched_leaf_external'
            or config.get('seeds')!=[20260921]
            or config.get('prior_source_export')!=PRIOR_SOURCE_EXPORT):
        raise ValueError('fixed matched leaf method, phase, seed and prior export required')
    if type(config.get('project_ceiling_usd')) is not int or config['project_ceiling_usd']!=300:
        raise ValueError('original USD300 project ceiling required')
    for key in PATH_KEYS:
        value=config.get(key)
        if not isinstance(value,str) or not value.strip() or not Path(value).is_absolute():
            raise ValueError(key+' must be an absolute path')
        if Path(value).resolve()!=Path(value):
            raise ValueError(key+' must be a canonical nonsymlink path')
    output=Path(config['output']); prior=Path(config['prior_source_output'])
    if output==prior or output.is_relative_to(prior) or prior.is_relative_to(output):
        raise ValueError('new output must be separate from prior producer')
    for key in ('max_hours','hourly_usd','gpu_allowance_usd','remaining_project_usd','rental_started_at_unix'):
        _positive(config.get(key),key,nullable=True)
    _positive(config.get('minimum_free_disk_bytes'), 'minimum_free_disk_bytes',integer=True)
    hours,rate,allowance,remaining=(config.get(k) for k in
        ('max_hours','hourly_usd','gpu_allowance_usd','remaining_project_usd'))
    if remaining is not None and remaining>300: raise ValueError('remaining allowance cannot exceed project ceiling')
    if allowance is not None and (allowance>300 or (remaining is not None and allowance>remaining)):
        raise ValueError('run allowance exceeds remaining project allowance')
    if all(v is not None for v in (hours,rate,allowance)) and hours*rate>allowance:
        raise ValueError('cumulative rental timeout exceeds run allowance')


def remaining_seconds(config,*,now=None):
    return max(0,config['rental_started_at_unix']+config['max_hours']*3600-(time.time() if now is None else now))


def streams(config):
    root=Path(config['output']); prior=Path(config['prior_source_output']); seed=config['seeds'][0]
    result={}
    for condition in CONDITIONS:
        if condition in SPECIALISTS: checkpoint=root/'fits'/f'{condition}-seed-{seed}'/'selected.pt'
        elif condition in COMPACT or condition=='qwen_lora': checkpoint=prior/'fits'/f'{condition}-seed-{seed}'/'selected.pt'
        elif condition=='openclip': checkpoint=Path(config['openclip_checkpoint'])
        else: checkpoint=None
        result[condition]=dict(predictions=str(root/'predictions'/f'{condition}-seed-{seed}.jsonl'),
                               checkpoint=str(checkpoint) if checkpoint else None)
    return result


def jobs(config):
    root=Path(config['output']); seed=config['seeds'][0]; result=[]
    prefix=[sys.executable,'-m']
    for condition in SPECIALISTS:
        fit=root/'fits'/f'{condition}-seed-{seed}'
        args=prefix+['experiments.leaf_reference.matched_specialists','fit','--manifest',config['training_manifest'],
            '--output',str(fit),'--condition',condition,'--device','cpu' if condition=='handcrafted_svm' else 'cuda:0','--resume']
        if condition!='handcrafted_svm':
            args+=['--encoder-weights',config['resnet_weights' if condition=='resnet50' else 'efficientnet_weights']]
        result.append(dict(id=f'train-{condition}-seed-{seed}',argv=args,
            outputs=[str(fit/n) for n in ('selected.pt','history.json','fit.json')]))
    for condition,entry in streams(config).items():
        common=['--manifest',config['prediction_manifest'],'--output',entry['predictions'],'--device',
                'cpu' if condition=='handcrafted_svm' else 'cuda:0']
        if condition in COMPACT:
            args=prefix+['experiments.leaf_reference.blindfold_train','predict',*common,'--checkpoint',entry['checkpoint']]
        elif condition in SPECIALISTS:
            args=prefix+['experiments.leaf_reference.matched_specialists','predict',*common,
                '--source-manifest',config['training_manifest'],'--checkpoint',entry['checkpoint']]
        else:
            args=prefix+['experiments.leaf_reference.matched_vlms','predict',*common,
                '--source-manifest',config['training_manifest'],'--condition',condition]
            if entry['checkpoint'] is not None: args+=['--checkpoint',entry['checkpoint']]
            if condition!='openclip': args+=['--snapshot',config['gemma_snapshot' if condition=='gemma4b' else 'qwen_snapshot']]
        result.append(dict(id=f'predict-{condition}-seed-{seed}',argv=args,
            outputs=[entry['predictions'],entry['predictions']+'.binding.json']))
    result.append(dict(id='evaluate-matched',outputs=[str(root/'evaluation/matched.json')],
        argv=prefix+['experiments.leaf_reference.matched_evaluate','--manifest',config['prediction_manifest'],
            '--source-manifest',config['training_manifest'],'--streams',str(root/'producer/streams.json'),
            '--output',str(root/'evaluation/matched.json')]))
    return result


def prior_status(config,*,verify_selected=False):
    root=Path(config['prior_source_output'])
    state=json.loads((root/'state/queue-state.json').read_bytes())
    producer=json.loads((root/'producer/run-inputs.json').read_bytes())
    receipt=json.loads((root/'combined_leaf_results.tar.gz.json').read_bytes())
    ref=config['prior_source_export']
    if (state.get('status')!='complete' or state.get('exit_code')!=0 or len(state.get('jobs',[]))!=23
            or state.get('completed')!=state.get('jobs')
            or producer.get('method_id')!='combined_leaf_source_v1'
            or hashlib.sha256(json.dumps(producer,sort_keys=True).encode()).hexdigest()!=state.get('identity')
            or any(receipt.get(k)!=ref[k] for k in ('bytes','sha256'))):
        raise ValueError('prior source producer is not the completed backed-up batch')
    source_raw=Path(config['training_manifest']).read_bytes()
    if hashlib.sha256(source_raw).hexdigest()!=producer.get('training_manifest'):
        raise ValueError('source manifest differs from original selected-model ancestry')
    package=Path(__file__).parent
    for name,digest in producer.get('source',{}).items():
        candidate=package/name
        if candidate.exists() and hashlib.sha256(candidate.read_bytes()).hexdigest()!=digest:
            raise ValueError('accepted source producer changed: '+name)
    for condition in (*COMPACT,'qwen_lora'):
        path=root/'fits'/f'{condition}-seed-20260921'/'selected.pt'
        if not path.is_file() or path.resolve()!=path: raise ValueError('prior selected checkpoint missing/unsafe')
        if verify_selected:
            expected=state['output_hashes']['train-'+condition+'-seed-20260921'][str(path)]
            with path.open('rb') as handle:
                if hashlib.file_digest(handle,'sha256').hexdigest()!=expected:
                    raise ValueError('prior selected checkpoint changed')
    return state


def plan(config,*,now=None):
    validate_config(config); blockers=[]
    for flag in ('protocol_approved','paid_run_approved'):
        if config.get(flag) is not True: blockers.append(flag+' is not recorded')
    for key in ('max_hours','hourly_usd','gpu_allowance_usd','remaining_project_usd','rental_started_at_unix'):
        if config.get(key) is None: blockers.append(key+' must be reconciled')
    if config.get('max_hours') is not None and config.get('rental_started_at_unix') is not None and remaining_seconds(config,now=now)<=0:
        blockers.append('original cumulative rental deadline has expired')
    for key in ('resnet_weights','efficientnet_weights','openclip_checkpoint'):
        if not Path(config[key]).is_file(): blockers.append(key+' missing')
    for key in ('qwen_snapshot','gemma_snapshot'):
        if not (Path(config[key])/'model.safetensors.index.json').is_file(): blockers.append(key+' missing')
    try:
        _manifests(config['prediction_manifest'],config['training_manifest'],False)
        from .automatic_data import load_whole_image_manifest
        source=load_whole_image_manifest(config['training_manifest'],purpose='train')
        val=load_whole_image_manifest(config['validation_manifest'],purpose='predict')
        if val['items']!=[x for x in source['items'] if x['split']=='validation']:
            raise ValueError('validation must be exact unchanged source subset')
        prior_status(config)
    except (ValueError,OSError,KeyError,TypeError) as error: blockers.append('input preflight: '+str(error))
    ancestor=Path(config['output'])
    while not ancestor.exists(): ancestor=ancestor.parent
    if shutil.disk_usage(ancestor).free<config['minimum_free_disk_bytes']: blockers.append('insufficient free output disk')
    return dict(method_id=METHOD_ID,training_jobs=3,prediction_streams=12,command_jobs=16,
                ready_to_launch=not blockers,blockers=blockers,output=config['output'])


def run(config):
    status=plan(config)
    if not status['ready_to_launch']: raise ValueError('; '.join(status['blockers']))
    import torch
    if not torch.cuda.is_available() or not torch.cuda.is_bf16_supported():
        raise ValueError('existing CUDA/BF16 instance required; no CPU fallback')
    from importlib.metadata import version
    from .matched_export import SOURCE_FILES,package_source,validate_source_archive,export_results
    output=Path(config['output']);output.mkdir(parents=True,exist_ok=True)
    with (output/'.matched-run.lock').open('a') as lock:
        try: fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError as error: raise ValueError('matched continuation already active') from error
        with (Path(config['prior_source_output'])/'state/.queue.lock').open('r') as prior_lock:
            try: fcntl.flock(prior_lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
            except BlockingIOError as error: raise ValueError('prior source workload is still active') from error
            prior_status(config,verify_selected=True)
            package=Path(__file__).parent
            descriptors=streams(config); path=output/'producer/streams.json'
            path.parent.mkdir(parents=True,exist_ok=True);write_streams(path,descriptors)
            bound=dict(method_id=METHOD_ID,config=config,jobs=jobs(config),input_documents={},
                prior_source_export=config['prior_source_export'],streams_document=descriptors,
                streams_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                source={n:hashlib.sha256((package/n).read_bytes()).hexdigest() for n in SOURCE_FILES},
                environment=dict(python=sys.version,platform=platform.platform(),gpu=torch.cuda.get_device_name(0),
                    cuda=torch.version.cuda,packages={n:version(n) for n in ('torch','torchvision','numpy','Pillow',
                        'transformers','peft','accelerate','safetensors','tokenizers','scikit-learn','scikit-image','open-clip-torch')}))
            for name,key in (('source','training_manifest'),('validation','validation_manifest'),('heldout','prediction_manifest')):
                bound['input_documents'][name]=json.loads(Path(config[key]).read_bytes())
            identity=hashlib.sha256(json.dumps(bound,sort_keys=True).encode()).hexdigest()
            record_inputs(output,bound)
            archive=output/'producer/source.tar.gz'
            if not archive.exists(): package_source(archive)
            validate_source_archive(archive,bound['source'])
            state_path=output/'state/queue-state.json'
            started=json.loads(state_path.read_bytes())['started_at'] if state_path.exists() else time.time()
            # Subtract one second to keep the reused executor conservatively inside
            # the original instance deadline even when its first state is created later.
            allowed=config['rental_started_at_unix']+config['max_hours']*3600-started-1
            if allowed<=0: raise ValueError('cumulative rental deadline expired before execution')
            outcome=execute(bound['jobs'],output/'state',identity=identity,max_seconds=allowed)
            if outcome['status']=='complete': export_results(output,output/'leaf_matched_results.tar.gz')
            return outcome


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config',required=True);parser.add_argument('--run',action='store_true')
    args=parser.parse_args(argv)
    try:
        config=load_config(args.config);result=run(config) if args.run else plan(config)
        print(json.dumps(result,indent=2,allow_nan=False))
        return (result.get('exit_code') or 0) if args.run else (0 if result['ready_to_launch'] else 2)
    except (ValueError,OSError) as error: parser.exit(2,'validation: '+str(error)+'\n')


if __name__=='__main__': raise SystemExit(main())
