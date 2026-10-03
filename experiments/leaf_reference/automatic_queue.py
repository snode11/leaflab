"""Plan or run the automatic three-arm source screen. Never starts a rental."""
import argparse
import hashlib
import json
from pathlib import Path
import platform
import sys

from .queue import _positive, execute, record_inputs
from .train import validate_fit_config

METHOD_ID = 'automatic_leaf_consistency_v1'
CONDITIONS = ('whole_ce', 'two_view_ce', 'two_view_js')
BASE_SHA256 = '047dcff4addef86ea5bc2eff13c9614dc11f47ab1160d0a71a25e7db994f4e1f'
PATH_KEYS = ('training_manifest', 'prediction_manifest', 'encoder_weights', 'output')


def load_config(path):
    path = Path(path).resolve(strict=True)
    config = json.loads(path.read_text())
    for key in PATH_KEYS:
        value = config.get(key)
        if isinstance(value, str) and value.strip():
            candidate = path.parent / value
            if any(part.is_symlink() for part in (candidate, *candidate.parents)):
                raise ValueError(f'{key} must not traverse a symlink')
            config[key] = str(candidate.resolve())
    return config


def validate_prediction_population(source, prediction):
    expected = {r['image_id']: r for r in source['items'] if r['split'] == 'validation'}
    actual = {r['image_id']: r for r in prediction['items']}
    if not expected or actual != expected or len(actual) != len(prediction['items']):
        raise ValueError('Prediction must be exactly the unchanged source validation population')


def plan(config):
    if config.get('method_id') != METHOD_ID or config.get('phase') != 'source_screen':
        raise ValueError('Explicit automatic method and source_screen phase required')
    conditions, seeds = config.get('conditions'), config.get('seeds')
    if conditions != list(CONDITIONS):
        raise ValueError('The three declared conditions in order are required')
    if (not isinstance(seeds, list) or not seeds or len(set(seeds)) != len(seeds)
            or any(type(seed) is not int or seed < 0 for seed in seeds)):
        raise ValueError('Unique nonnegative integer seeds required')
    for seed in seeds:
        validate_fit_config(mode='raw_crop', seed=seed, epochs=config.get('epochs'),
                            batch_size=config.get('batch_size'), image_size=config.get('image_size'),
                            learning_rate=config.get('learning_rate'), threads=config.get('threads', 1))
    for key in ('max_hours', 'hourly_usd', 'gpu_allowance_usd', 'remaining_project_usd'):
        _positive(config.get(key), key, nullable=True)
    if not isinstance(config.get('output'), str) or not config['output'].strip():
        raise ValueError('output directory required')
    data_blockers, resource_blockers = [], []
    source = prediction = None
    for key in ('training_manifest', 'prediction_manifest', 'encoder_weights'):
        value = config.get(key)
        if not isinstance(value, str) or not Path(value).is_file() or Path(value).is_symlink():
            data_blockers.append(f'{key} missing or unsafe')
    if not any(x.startswith('training_manifest') or x.startswith('prediction_manifest') for x in data_blockers):
        from .automatic_data import load_whole_image_manifest
        try:
            source = load_whole_image_manifest(config['training_manifest'], purpose='train')
            prediction = load_whole_image_manifest(config['prediction_manifest'], purpose='predict')
            validate_prediction_population(source, prediction)
        except (ValueError, OSError) as error:
            data_blockers.append(f'Automatic data preflight: {error}')
    if not any(x.startswith('encoder_weights') for x in data_blockers):
        with Path(config['encoder_weights']).open('rb') as stream:
            if hashlib.file_digest(stream, 'sha256').hexdigest() != BASE_SHA256:
                data_blockers.append('Encoder identity differs from the declared MobileNet initializer')
    if config.get('protocol_approved') is not True:
        data_blockers.append('protocol_approved is not recorded')
    if config.get('paid_run_approved') is not True:
        resource_blockers.append('paid_run_approved is not recorded')
    for key in ('max_hours', 'hourly_usd', 'gpu_allowance_usd', 'remaining_project_usd'):
        if config.get(key) is None:
            resource_blockers.append(f'{key} must be reconciled before rental')
    hours, rate, allowance, remaining = (config.get(k) for k in
        ('max_hours', 'hourly_usd', 'gpu_allowance_usd', 'remaining_project_usd'))
    if hours is not None and rate is not None and allowance is not None and hours * rate > allowance:
        resource_blockers.append('Configured timeout exceeds the GPU allowance')
    if allowance is not None and (allowance > 300 or (remaining is not None and allowance > remaining)):
        resource_blockers.append('GPU allowance exceeds remaining project budget or total USD300 ceiling')
    if remaining is not None and remaining > 300:
        resource_blockers.append('remaining_project_usd cannot exceed the USD300 total ceiling')
    n = len(conditions) * len(seeds)
    return dict(method_id=METHOD_ID, training_jobs=n, prediction_streams=n, evaluation_jobs=n,
                local_inputs_ready=not data_blockers, ready_to_launch=not (data_blockers + resource_blockers),
                blockers=data_blockers + resource_blockers, data_blockers=data_blockers,
                resource_blockers=resource_blockers,
                source_count=len(source['items']) if source else None,
                validation_count=len(prediction['items']) if prediction else None,
                output=config['output'])


def jobs(config):
    root = Path(config['output'])
    tasks = []
    for condition in config['conditions']:
        for seed in config['seeds']:
            name = f'{condition}-seed-{seed}'
            destination = root / 'fits' / name
            argv = [sys.executable, '-m', 'experiments.leaf_reference.automatic_train', 'fit',
                    '--manifest', config['training_manifest'], '--output', str(destination),
                    '--condition', condition, '--encoder-weights', config['encoder_weights'],
                    '--epochs', str(config['epochs']), '--batch-size', str(config['batch_size']),
                    '--image-size', str(config['image_size']), '--learning-rate', str(config['learning_rate']),
                    '--threads', str(config.get('threads', 1)), '--seed', str(seed), '--device', 'cuda:0', '--resume']
            tasks.append(dict(id='train-' + name, argv=argv,
                              outputs=[str(destination/'selected.pt'), str(destination/'history.json')]))
    for condition in config['conditions']:
        for seed in config['seeds']:
            name = f'{condition}-seed-{seed}'
            output = root/'predictions'/f'{name}.jsonl'
            tasks.append(dict(id='predict-' + name, outputs=[str(output), str(output)+'.binding.json'],
                argv=[sys.executable, '-m', 'experiments.leaf_reference.automatic_train', 'predict',
                      '--manifest', config['prediction_manifest'], '--checkpoint', str(root/'fits'/name/'selected.pt'),
                      '--output', str(output), '--device', 'cuda:0']))
    for condition in config['conditions']:
        for seed in config['seeds']:
            name = f'{condition}-seed-{seed}'
            output = root/'evaluation'/f'{name}.json'
            tasks.append(dict(id='evaluate-' + name, outputs=[str(output)],
                argv=[sys.executable, '-m', 'experiments.leaf_reference.automatic_evaluate',
                      '--manifest', config['prediction_manifest'], '--predictions', str(root/'predictions'/f'{name}.jsonl'),
                      '--baseline-predictions', str(root/'predictions'/f'two_view_ce-seed-{seed}.jsonl'),
                      '--output', str(output)]))
    return tasks


def run(config):
    status = plan(config)
    if not status['ready_to_launch']:
        raise ValueError('; '.join(status['blockers']))
    import torch
    if not torch.cuda.is_available():
        raise ValueError('Run belongs on an already-started CUDA instance; no CPU fallback')
    from importlib.metadata import version
    from .automatic_export import SOURCE_FILES, package_source, export_results, validate_source_archive
    from .automatic import automatic_config
    root = Path(__file__).parent
    bound = dict(method_id=METHOD_ID, config=config, input_documents={},
                 transform=automatic_config(), jobs=jobs(config),
                 environment=dict(python=sys.version, platform=platform.platform(),
                    gpu=torch.cuda.get_device_name(0), cuda=torch.version.cuda,
                    packages={name:version(name) for name in ('torch','torchvision','numpy','Pillow')}),
                 source={name:hashlib.sha256((root/name).read_bytes()).hexdigest() for name in SOURCE_FILES},
                 encoder_sha256=BASE_SHA256)
    for key in ('training_manifest', 'prediction_manifest'):
        raw=Path(config[key]).read_bytes()
        bound[key]=hashlib.sha256(raw).hexdigest()
        bound['input_documents'][key]=json.loads(raw)
    identity=hashlib.sha256(json.dumps(bound,sort_keys=True).encode()).hexdigest()
    record_inputs(config['output'],bound)
    source_archive=Path(config['output'])/'producer'/'source.tar.gz'
    if not source_archive.exists():
        package_source(source_archive)
    validate_source_archive(source_archive, bound['source'])
    outcome=execute(bound['jobs'],Path(config['output'])/'state',identity=identity,
                    max_seconds=config['max_hours']*3600)
    if outcome['status']=='complete':
        export_results(config['output'],Path(config['output'])/'automatic_leaf_results.tar.gz')
    return outcome


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config',required=True)
    parser.add_argument('--run',action='store_true')
    args=parser.parse_args()
    try:
        config=load_config(args.config)
        result=run(config) if args.run else plan(config)
        print(json.dumps(result,indent=2,allow_nan=False))
        return (result.get('exit_code') or 0) if args.run else (0 if result['ready_to_launch'] else 2)
    except (ValueError,OSError) as error:
        parser.exit(2,f'validation: {error}\n')


if __name__=='__main__':
    raise SystemExit(main())
