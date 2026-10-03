"""Five-arm source screen. Planning is read-only; running never starts a rental."""
import argparse
import hashlib
import json
from pathlib import Path
import platform
import sys

from .automatic_queue import (BASE_SHA256, load_config, plan as _input_plan,
                              validate_prediction_population)
from .queue import execute, record_inputs

METHOD_ID = 'blindfold_leaf_v1'
CONDITIONS = ('whole_ce', 'tile_ce', 'blindfold_reconstruction',
              'blindfold_discriminative', 'blindfold_combined')
RECIPE = dict(seeds=[20260921], epochs=10, batch_size=16, image_size=224,
              learning_rate=.001, threads=2)


def plan(config):
    if config.get('method_id') != METHOD_ID or config.get('phase') != 'source_screen':
        raise ValueError('Explicit blindfold method and source_screen phase required')
    if config.get('conditions') != list(CONDITIONS):
        raise ValueError('The five declared blindfold conditions in order are required')
    for key, value in RECIPE.items():
        if config.get(key) != value or type(config.get(key)) is not type(value):
            raise ValueError(f'Frozen source-screen recipe differs: {key}')
    # Share the accepted admission, path, initializer and cumulative-budget checks.
    # The adapter is validation-only: no automatic-method jobs or artifacts execute.
    checked = _input_plan(dict(config, method_id='automatic_leaf_consistency_v1',
                               conditions=['whole_ce', 'two_view_ce', 'two_view_js']))
    return dict(checked, method_id=METHOD_ID, training_jobs=5,
                prediction_streams=5, evaluation_jobs=5)


def jobs(config):
    root = Path(config['output'])
    seed = config['seeds'][0]
    tasks = []
    for condition in CONDITIONS:
        name = f'{condition}-seed-{seed}'
        destination = root/'fits'/name
        tasks.append(dict(id='train-'+name,
            outputs=[str(destination/'selected.pt'), str(destination/'history.json')],
            argv=[sys.executable, '-m', 'experiments.leaf_reference.blindfold_train', 'fit',
                  '--manifest', config['training_manifest'], '--output', str(destination),
                  '--condition', condition, '--encoder-weights', config['encoder_weights'],
                  '--epochs', str(config['epochs']), '--batch-size', str(config['batch_size']),
                  '--learning-rate', str(config['learning_rate']), '--threads', str(config['threads']),
                  '--seed', str(seed), '--device', 'cuda:0', '--resume']))
    for condition in CONDITIONS:
        name = f'{condition}-seed-{seed}'
        output = root/'predictions'/f'{name}.jsonl'
        tasks.append(dict(id='predict-'+name, outputs=[str(output), str(output)+'.binding.json'],
            argv=[sys.executable, '-m', 'experiments.leaf_reference.blindfold_train', 'predict',
                  '--manifest', config['prediction_manifest'],
                  '--checkpoint', str(root/'fits'/name/'selected.pt'), '--output', str(output),
                  '--device', 'cuda:0']))
    for condition in CONDITIONS:
        name = f'{condition}-seed-{seed}'
        output = root/'evaluation'/f'{name}.json'
        tasks.append(dict(id='evaluate-'+name, outputs=[str(output)],
            argv=[sys.executable, '-m', 'experiments.leaf_reference.blindfold_evaluate',
                  '--manifest', config['prediction_manifest'],
                  '--predictions', str(root/'predictions'/f'{name}.jsonl'),
                  '--baseline-predictions', str(root/'predictions'/f'tile_ce-seed-{seed}.jsonl'),
                  '--output', str(output)]))
    return tasks


def run(config):
    status = plan(config)
    if not status['ready_to_launch']:
        raise ValueError('; '.join(status['blockers']))
    import torch
    if not torch.cuda.is_available():
        raise ValueError('Run requires an already-started CUDA instance; no CPU fallback')
    from importlib.metadata import version
    from .blindfold import method_config
    from .blindfold_export import SOURCE_FILES, export_results, package_source, validate_source_archive
    root = Path(__file__).parent
    bound = dict(method_id=METHOD_ID, config=config, input_documents={}, method=method_config(),
                 jobs=jobs(config), encoder_sha256=BASE_SHA256,
                 environment=dict(python=sys.version, platform=platform.platform(),
                    gpu=torch.cuda.get_device_name(0), cuda=torch.version.cuda,
                    packages={name:version(name) for name in ('torch','torchvision','numpy','Pillow')}),
                 source={name:hashlib.sha256((root/name).read_bytes()).hexdigest() for name in SOURCE_FILES})
    for key in ('training_manifest', 'prediction_manifest'):
        raw = Path(config[key]).read_bytes()
        bound[key] = hashlib.sha256(raw).hexdigest()
        bound['input_documents'][key] = json.loads(raw)
    identity = hashlib.sha256(json.dumps(bound, sort_keys=True).encode()).hexdigest()
    record_inputs(config['output'], bound)
    source_archive = Path(config['output'])/'producer'/'source.tar.gz'
    if not source_archive.exists():
        package_source(source_archive)
    validate_source_archive(source_archive, bound['source'])
    outcome = execute(bound['jobs'], Path(config['output'])/'state', identity=identity,
                      max_seconds=config['max_hours']*3600)
    if outcome['status'] == 'complete':
        export_results(config['output'], Path(config['output'])/'blindfold_leaf_results.tar.gz')
    return outcome


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', required=True)
    parser.add_argument('--run', action='store_true')
    args = parser.parse_args()
    try:
        config = load_config(args.config)
        result = run(config) if args.run else plan(config)
        print(json.dumps(result, indent=2, allow_nan=False))
        return (result.get('exit_code') or 0) if args.run else (0 if result['ready_to_launch'] else 2)
    except (ValueError, OSError) as error:
        parser.exit(2, f'validation: {error}\n')


if __name__ == '__main__':
    raise SystemExit(main())
