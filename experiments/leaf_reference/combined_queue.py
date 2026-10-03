"""One source-only queue: five compact arms, conditional student and Qwen4B."""
import argparse
import hashlib
import json
from pathlib import Path
import platform
import sys

from .automatic_queue import load_config as _load_config
from .blindfold_queue import jobs as _blindfold_jobs, plan as _blindfold_plan
from .qwen_runtime import MODEL_ID, MODEL_REVISION, validate_snapshot
from .queue import execute, record_inputs

METHOD_ID = 'combined_leaf_source_v1'


def load_config(path):
    config = _load_config(path)
    value = config.get('qwen_snapshot')
    if isinstance(value, str) and value.strip():
        candidate = Path(path).resolve(strict=True).parent / value
        if any(p.is_symlink() for p in (candidate, *candidate.parents)):
            raise ValueError('qwen_snapshot must not traverse a symlink')
        config['qwen_snapshot'] = str(candidate.resolve())
    return config


def qwen_assets(snapshot, *, hash_weights=False):
    """Plan checks structure; the actual run authenticates all weight bytes once."""
    root = Path(snapshot)
    receipt_sha = validate_snapshot(root)
    small = {}
    required = ('tokenizer.json','tokenizer_config.json','preprocessor_config.json',
                'chat_template.json','model.safetensors.index.json')
    optional = tuple(n for n in ('generation_config.json','video_preprocessor_config.json',
                                 'merges.txt','vocab.json','special_tokens_map.json')
                     if (root/n).exists() or (root/n).is_symlink())
    for name in required+optional:
        path = root/name
        if path.resolve() != path or not path.is_file() or path.stat().st_size == 0:
            raise ValueError('Qwen processor/index file missing or unsafe: '+name)
        small[name] = hashlib.sha256(path.read_bytes()).hexdigest()
    index = json.loads((root/'model.safetensors.index.json').read_bytes())
    mapping = index.get('weight_map') if type(index) is dict else None
    if type(mapping) is not dict or not mapping:
        raise ValueError('Qwen shard index has no weight map')
    if any(type(n) is not str for n in mapping.values()):
        raise ValueError('unsafe Qwen shard name')
    sizes, hashes = {}, {}
    for name in sorted(set(mapping.values())):
        if (type(name) is not str or Path(name).name != name
                or not name.endswith('.safetensors')):
            raise ValueError('unsafe Qwen shard name')
        path = root/name
        if path.resolve() != path or not path.is_file() or path.stat().st_size == 0:
            raise ValueError('Qwen shard missing or unsafe: '+name)
        sizes[name] = path.stat().st_size
        if hash_weights:
            with path.open('rb') as handle:
                hashes[name] = hashlib.file_digest(handle,'sha256').hexdigest()
    return dict(model_id=MODEL_ID,model_revision=MODEL_REVISION,
                snapshot_receipt_sha256=receipt_sha,processor_sha256=small,
                weight_files=sizes,weight_sha256=hashes,
                verification='weight_bytes_hashed' if hash_weights else 'structure_and_config_receipt_only')


def plan(config):
    if config.get('method_id') != METHOD_ID:
        raise ValueError('Explicit combined_leaf_source_v1 method required')
    if config.get('conditional_student') is not True:
        raise ValueError('The evidence-gated conditional student must remain explicit')
    if type(config.get('qwen_epochs')) is not int or config['qwen_epochs'] != 3:
        raise ValueError('The Qwen source recipe is exactly three epochs')
    checked = _blindfold_plan(dict(config,method_id='blindfold_leaf_v1'))
    blockers = list(checked['data_blockers'])
    if checked['source_count'] is not None and (checked['source_count'],checked['validation_count']) != (718,138):
        blockers.append('Combined source screen requires exactly 580 train and 138 validation images')
    assets = None
    try:
        value = config.get('qwen_snapshot')
        if type(value) is not str or not value.strip():
            raise ValueError('pinned absolute snapshot path required')
        assets = qwen_assets(value)
    except (ValueError,OSError,TypeError) as error:
        blockers.append('qwen_snapshot: '+str(error))
    resource = checked['resource_blockers']
    return dict(checked,method_id=METHOD_ID,data_blockers=blockers,
        blockers=blockers+resource,local_inputs_ready=not blockers,
        ready_to_launch=not(blockers+resource),qwen_assets=assets,
        training_jobs={'definite':6,'maximum':7},prediction_streams={'definite':7,'maximum':8},
        command_jobs=23,evaluation_jobs=8,
        student_policy='strict source-validation combined > whole macro-F1')


def jobs(config):
    root = Path(config['output']); seed = config['seeds'][0]
    tasks = _blindfold_jobs(config)
    teacher = root/'fits'/f'blindfold_combined-seed-{seed}'/'selected.pt'
    baseline = root/'fits'/f'whole_ce-seed-{seed}'/'selected.pt'
    teacher_predictions = root/'predictions'/f'blindfold_combined-seed-{seed}.jsonl'
    baseline_predictions = root/'predictions'/f'whole_ce-seed-{seed}.jsonl'
    gate = root/'student_gate.json'; student = root/'student'
    inputs = ['--manifest',config['training_manifest'],
              '--prediction-manifest',config['prediction_manifest']]
    tasks.append(dict(id='teacher-gate',outputs=[str(gate)],argv=[sys.executable,'-m',
        'experiments.leaf_reference.student_evaluate','gate',*inputs,
        '--teacher-predictions',str(teacher_predictions),'--baseline-predictions',str(baseline_predictions),
        '--teacher-checkpoint',str(teacher),'--baseline-checkpoint',str(baseline),'--output',str(gate)]))
    tasks.append(dict(id='student-run',outputs=[str(student/'receipt.json')],argv=[sys.executable,'-m',
        'experiments.leaf_reference.student_train','run',*inputs,'--gate',str(gate),
        '--teacher',str(teacher),'--encoder-weights',config['encoder_weights'],
        '--output',str(student),'--device','cuda:0','--resume']))
    tasks.append(dict(id='student-evaluate',outputs=[str(root/'evaluation/student.json')],argv=[sys.executable,'-m',
        'experiments.leaf_reference.student_evaluate','evaluate',*inputs,'--gate',str(gate),
        '--receipt',str(student/'receipt.json'),'--output',str(root/'evaluation/student.json')]))
    fit = root/'fits'/f'qwen_lora-seed-{seed}'
    tasks.append(dict(id=f'train-qwen_lora-seed-{seed}',outputs=[str(fit/'selected.pt'),str(fit/'history.json')],
        argv=[sys.executable,'-m','experiments.leaf_reference.qwen_train','fit',
        '--manifest',config['training_manifest'],'--snapshot',config['qwen_snapshot'],
        '--output',str(fit),'--epochs',str(config['qwen_epochs']),'--seed',str(seed),'--resume']))
    for condition in ('qwen_pretrained','qwen_lora'):
        name = f'{condition}-seed-{seed}'; prediction = root/'predictions'/f'{name}.jsonl'
        argv = [sys.executable,'-m','experiments.leaf_reference.qwen_train','predict',
            '--manifest',config['training_manifest'],'--snapshot',config['qwen_snapshot'],
            '--condition',condition,'--output',str(prediction)]
        if condition == 'qwen_lora':
            argv += ['--checkpoint',str(fit/'selected.pt')]
        tasks.append(dict(id='predict-'+name,outputs=[str(prediction),str(prediction)+'.binding.json'],argv=argv))
    for condition in ('qwen_pretrained','qwen_lora'):
        name = f'{condition}-seed-{seed}'; report = root/'evaluation'/f'{name}.json'
        argv = [sys.executable,'-m','experiments.leaf_reference.qwen_evaluate',
            '--manifest',config['training_manifest'],'--predictions',str(root/'predictions'/f'{name}.jsonl'),
            '--output',str(report)]
        if condition == 'qwen_lora':
            argv += ['--baseline-predictions',str(root/'predictions'/f'qwen_pretrained-seed-{seed}.jsonl')]
        tasks.append(dict(id='evaluate-'+name,outputs=[str(report)],argv=argv))
    return tasks


def run(config):
    status = plan(config)
    if not status['ready_to_launch']:
        raise ValueError('; '.join(status['blockers']))
    import torch
    if not torch.cuda.is_available() or not torch.cuda.is_bf16_supported():
        raise ValueError('Existing CUDA/BF16 instance required; no provider action or CPU fallback')
    from importlib.metadata import version
    from .blindfold import method_config
    from .qwen_train import recipe
    from .combined_export import SOURCE_FILES,package_source,validate_source_archive,export_results
    package = Path(__file__).parent
    bound = dict(method_id=METHOD_ID,config=config,jobs=jobs(config),input_documents={},
        blindfold_method=method_config(),qwen_recipe=recipe(config['qwen_epochs'],config['seeds'][0]),
        qwen_assets=qwen_assets(config['qwen_snapshot'],hash_weights=True),
        environment=dict(python=sys.version,platform=platform.platform(),
            gpu=torch.cuda.get_device_name(0),cuda=torch.version.cuda,
            packages={n:version(n) for n in ('torch','torchvision','numpy','Pillow','transformers','peft','accelerate','safetensors','tokenizers')}),
        source={n:hashlib.sha256((package/n).read_bytes()).hexdigest() for n in SOURCE_FILES})
    for key in ('training_manifest','prediction_manifest'):
        raw = Path(config[key]).read_bytes()
        bound[key] = hashlib.sha256(raw).hexdigest()
        bound['input_documents'][key] = json.loads(raw)
    identity = hashlib.sha256(json.dumps(bound,sort_keys=True).encode()).hexdigest()
    record_inputs(config['output'],bound)
    archive = Path(config['output'])/'producer/source.tar.gz'
    if not archive.exists():
        package_source(archive)
    validate_source_archive(archive,bound['source'])
    outcome = execute(bound['jobs'],Path(config['output'])/'state',identity=identity,
                      max_seconds=config['max_hours']*3600)
    if outcome['status'] == 'complete':
        export_results(config['output'],Path(config['output'])/'combined_leaf_results.tar.gz')
    return outcome


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config',required=True)
    parser.add_argument('--run',action='store_true')
    args = parser.parse_args(argv)
    try:
        config = load_config(args.config)
        result = run(config) if args.run else plan(config)
        print(json.dumps(result,indent=2,allow_nan=False))
        return (result.get('exit_code') or 0) if args.run else (0 if result['ready_to_launch'] else 2)
    except (ValueError,OSError) as error:
        parser.exit(2,f'validation: {error}\n')


if __name__ == '__main__':
    raise SystemExit(main())
