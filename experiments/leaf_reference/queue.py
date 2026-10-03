"""Headless compact-model queue. Planning is free; running requires prepared inputs."""
from __future__ import annotations

import argparse
import fcntl
import hashlib
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

MODES = ('raw_crop', 'gray_world', 'raw_pair', 'rgb_relative', 'log_relative')


def _positive(value, name, *, integer=False, nullable=False):
    if value is None and nullable:
        return
    valid = type(value) is int if integer else type(value) in (int, float)
    if not valid or not math.isfinite(value) or value <= 0:
        raise ValueError(f'{name} must be a finite positive number')


def plan(config):
    """List work and blockers, without importing torch or creating output files."""
    modes, seeds = config.get('modes'), config.get('seeds')
    if (not isinstance(modes, list) or not modes or len(set(modes)) != len(modes)
            or any(mode not in MODES for mode in modes)):
        raise ValueError('modes must be unique supported conditions')
    if (not isinstance(seeds, list) or not seeds or any(type(seed) is not int or seed < 0 for seed in seeds)
            or len(set(seeds)) != len(seeds)):
        raise ValueError('seeds must be unique nonnegative integers')
    from .train import validate_fit_config
    for mode in modes:
        for seed in seeds:
            validate_fit_config(mode=mode, seed=seed, epochs=config.get('epochs'),
                                batch_size=config.get('batch_size'), image_size=config.get('image_size'),
                                learning_rate=config.get('learning_rate'))
    for key in ('max_hours', 'hourly_usd', 'gpu_allowance_usd'):
        _positive(config.get(key), key, nullable=True)
    if not isinstance(config.get('output'), str) or not config['output'].strip():
        raise ValueError('output directory required')
    blockers = []
    initialization = config.get('initialization')
    if initialization not in ('random', 'imagenet'):
        blockers.append('Explicit initialization required: imagenet or random')
    elif initialization == 'imagenet' and (not isinstance(config.get('encoder_weights'), str)
                                           or not Path(config['encoder_weights']).is_file()):
        blockers.append('Declared local pretrained encoder weights are missing')
    for flag in ('protocol_approved', 'paid_run_approved'):
        if config.get(flag) is not True:
            blockers.append(f'{flag} is not recorded')
    for key in ('max_hours', 'hourly_usd', 'gpu_allowance_usd'):
        if config.get(key) is None:
            blockers.append(f'{key} must be reconciled before rental')
    if all(config.get(key) is not None for key in ('max_hours', 'hourly_usd', 'gpu_allowance_usd')):
        if config['max_hours'] * config['hourly_usd'] > config['gpu_allowance_usd']:
            blockers.append('The configured timeout exceeds the GPU budget allowance')
        if config['gpu_allowance_usd'] > 300:
            blockers.append('GPU allowance cannot exceed the entire USD300 project ceiling')
    from .data import load_manifest
    for key in ('training_manifest', 'annotations', 'pilot_manifest', 'readiness_report'):
        path = config.get(key)
        if not isinstance(path, str) or not Path(path).is_file():
            blockers.append(f'{key} is missing')
    if isinstance(config.get('training_manifest'), str) and Path(config['training_manifest']).is_file():
        try:
            manifest = load_manifest(config['training_manifest'])
            if any(row['eligibility'] != 'leaf' for row in manifest['items']):
                blockers.append('Training contains pending or non-leaf eligibility')
            if any(row['split'] not in ('train', 'validation') or row['dataset_id'] not in ('plantvillage', 'plantseg') for row in manifest['items']):
                blockers.append('Training manifest must contain source train/validation only')
            if set(row['split'] for row in manifest['items']) != {'train', 'validation'}:
                blockers.append('Both source train and validation examples are required')
        except (ValueError, OSError) as error:
            blockers.append(f'Training manifest invalid: {error}')
    if (isinstance(config.get('training_manifest'), str) and Path(config['training_manifest']).is_file()
            and isinstance(config.get('annotations'), str) and Path(config['annotations']).is_file()):
        try:
            from .train import load_training_inputs
            load_training_inputs(config['training_manifest'], config['annotations'])
        except (ValueError, OSError) as error:
            blockers.append(f'Source input preflight: {error}')
    if isinstance(config.get('readiness_report'), str) and Path(config['readiness_report']).is_file():
        try:
            ready = json.loads(Path(config['readiness_report']).read_text())
            if ready.get('pilot_gate_passed') is not True:
                blockers.append('Human annotation / CPU feasibility gate has not passed')
            pilot = config.get('pilot_manifest')
            if isinstance(pilot, str) and Path(pilot).is_file():
                pilot_sha256 = hashlib.sha256(Path(pilot).read_bytes()).hexdigest()
                if ready.get('manifest_sha256') != pilot_sha256:
                    blockers.append('Readiness report does not match the selected pilot manifest')
        except (ValueError, OSError) as error:
            blockers.append(f'Readiness report invalid: {error}')
    prediction = config.get('prediction_manifest')
    if prediction:
        if not Path(prediction).is_file() or not Path(config.get('prediction_annotations', '')).is_file():
            blockers.append('Prediction manifest/annotations are missing')
        else:
            try:
                from .train import load_prediction_inputs
                prediction_data = load_prediction_inputs(prediction, config['prediction_annotations'])
                prediction_rows = prediction_data[0]['items']
                if config.get('phase', 'source_screen') == 'source_screen':
                    if any(r['split'] != 'validation' or r['dataset_id'] not in ('plantvillage', 'plantseg') for r in prediction_rows):
                        blockers.append('A source screen cannot execute on external/test images')
            except (ValueError, OSError) as error:
                blockers.append(f'Prediction input preflight: {error}')
    if config.get('phase', 'source_screen') not in ('source_screen', 'study'):
        raise ValueError('phase must be source_screen or study')
    count = len(modes) * len(seeds)
    return dict(training_jobs=count, prediction_streams=count if prediction else 0,
                ready_to_launch=not blockers, blockers=blockers, output=config['output'])


def jobs(config):
    result = []
    for mode in config['modes']:
        for seed in config['seeds']:
            name = f'{mode}-seed-{seed}'
            destination = str(Path(config['output']) / 'fits' / name)
            result.append(dict(id='train-' + name, outputs=[str(Path(destination) / 'selected.pt'), str(Path(destination) / 'history.json')], argv=[sys.executable, '-m', 'experiments.leaf_reference.train', 'fit',
                '--manifest', config['training_manifest'], '--annotations', config['annotations'],
                '--output', destination, '--mode', mode, '--seed', str(seed), '--epochs', str(config['epochs']),
                '--batch-size', str(config['batch_size']), '--learning-rate', str(config['learning_rate']),
                '--size', str(config['image_size']), '--device', 'cuda:0', '--resume']))
            if config.get('initialization') == 'random':
                result[-1]['argv'].append('--from-scratch')
            elif config.get('encoder_weights'):
                result[-1]['argv'].extend(['--encoder-weights', config['encoder_weights']])
    if config.get('prediction_manifest'):
        for mode in config['modes']:
            for seed in config['seeds']:
                name = f'{mode}-seed-{seed}'
                prediction = str(Path(config['output']) / 'predictions' / (name + '.jsonl'))
                result.append(dict(id='predict-' + name, outputs=[prediction, prediction + '.binding.json'], argv=[sys.executable, '-m', 'experiments.leaf_reference.train', 'predict',
                    '--checkpoint', str(Path(config['output']) / 'fits' / name / 'selected.pt'),
                    '--manifest', config['prediction_manifest'], '--annotations', config['prediction_annotations'],
                    '--output', prediction, '--device', 'cuda:0']))
    return result


def _save(path, state):
    with tempfile.NamedTemporaryFile('w', dir=path.parent, suffix='.tmp', delete=False) as handle:
        temporary = Path(handle.name)
        try:
            json.dump(state, handle, indent=2, allow_nan=False)
            handle.flush()
            os.fsync(handle.fileno())
        except BaseException:
            temporary.unlink(missing_ok=True)
            raise
    try:
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def _output_hashes(job):
    result = {}
    for name in job.get('outputs', []):
        path = Path(name)
        if not path.is_file() or path.is_symlink():
            raise ValueError(f'Job output is missing or unsafe: {path}')
        with path.open('rb') as handle:
            result[name] = hashlib.file_digest(handle, 'sha256').hexdigest()
    return result


def record_inputs(output, bound):
    """Retain the small exact producer records, without copying images or bases."""
    path = Path(output) / 'producer' / 'run-inputs.json'
    if path.exists():
        if json.loads(path.read_text()) != bound:
            raise ValueError('Existing producer records differ; keep the original run intact')
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('x') as handle:
        json.dump(bound, handle, indent=2, allow_nan=False)


def execute(job_list, output, *, identity, max_seconds):
    """Sequential local commands with one lock, cumulative deadline and durable progress.

    This stops computation on timeout, not provider billing. Jobs must own their
    resumable scientific checkpoints. Failed attempts keep their separate log.
    """
    _positive(max_seconds, 'max_seconds')
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    path = output / 'queue-state.json'
    with (output / '.queue.lock').open('a') as lock:
        try:
            fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as error:
            raise ValueError('A queue is already active in this output directory') from error
        if path.exists():
            state = json.loads(path.read_text())
            if state.get('identity') != identity or state.get('jobs') != [job['id'] for job in job_list]:
                raise ValueError('Existing queue identity differs; do not overwrite results')
            for job in job_list:
                if job['id'] in state['completed'] and _output_hashes(job) != state.get('output_hashes', {}).get(job['id'], {}):
                    raise ValueError('Completed output changed; preserve the run and investigate')
            if state['status'] == 'complete':
                return state
        else:
            state = dict(identity=identity, jobs=[job['id'] for job in job_list], started_at=time.time(),
                         completed=[], output_hashes={}, attempts=0, status='prepared', exit_code=None)
            _save(path, state)
        deadline = state['started_at'] + max_seconds
        for job in job_list:
            if job['id'] in state['completed']:
                continue
            remaining = deadline - time.time()
            if remaining <= 0:
                state.update(status='budget_timeout', exit_code=124, current_job=job['id'])
                _save(path, state)
                return state
            state['attempts'] += 1
            state.update(status='running', current_job=job['id'], exit_code=None)
            _save(path, state)
            log = output / f"attempt-{state['attempts']:03d}-{job['id']}.log"
            print(f"Starting {job['id']} ({len(state['completed'])}/{len(job_list)} complete)", flush=True)
            try:
                with log.open('xb') as handle:
                    completed = subprocess.run(job['argv'], stdout=handle, stderr=subprocess.STDOUT,
                                               stdin=subprocess.DEVNULL, timeout=remaining, check=False)
                if completed.returncode != 0:
                    state.update(status='failed', exit_code=completed.returncode)
                    _save(path, state)
                    return state
            except subprocess.TimeoutExpired:
                state.update(status='budget_timeout', exit_code=124)
                _save(path, state)
                return state
            try:
                state['output_hashes'][job['id']] = _output_hashes(job)
            except ValueError:
                state.update(status='failed_output', exit_code=1)
                _save(path, state)
                raise
            state['completed'].append(job['id'])
            _save(path, state)
        state.update(status='complete', exit_code=0, current_job=None, finished_at=time.time())
        _save(path, state)
        return state


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', required=True)
    parser.add_argument('--run', action='store_true', help='Otherwise only report missing inputs; no outputs are created.')
    args = parser.parse_args()
    config = json.loads(Path(args.config).read_text())
    status = plan(config)
    print(json.dumps(status, indent=2))
    if not args.run:
        return 0 if status['ready_to_launch'] else 2
    if not status['ready_to_launch']:
        return 2
    import torch
    if not torch.cuda.is_available():
        parser.error('This paid queue requires CUDA. Use focused synthetic CPU tests for local verification.')
    # Small input hashes bind a resumed queue to the same protocol/data/annotation records.
    import platform
    from importlib.metadata import version
    bound = dict(config=config, input_documents={}, environment={
        'python': sys.version, 'platform': platform.platform(), 'cuda': torch.version.cuda,
        'gpu': torch.cuda.get_device_name(0),
        'packages': {name: version(name) for name in ('torch', 'torchvision', 'numpy', 'Pillow')},
    })
    bound['source'] = {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                       for p in sorted(Path(__file__).parent.glob('*.py')) if p.name != 'app.py'}
    if config.get('encoder_weights'):
        with Path(config['encoder_weights']).open('rb') as handle:
            bound['encoder_sha256'] = hashlib.file_digest(handle, 'sha256').hexdigest()
    for key in ('training_manifest', 'annotations', 'pilot_manifest', 'readiness_report', 'prediction_manifest', 'prediction_annotations'):
        if config.get(key):
            raw = Path(config[key]).read_bytes()
            bound[key] = hashlib.sha256(raw).hexdigest()
            bound['input_documents'][key] = json.loads(raw)
    identity = hashlib.sha256(json.dumps(bound, sort_keys=True).encode()).hexdigest()
    record_inputs(config['output'], bound)
    from .export import package_source
    source_copy = Path(config['output']) / 'producer' / 'source.tar.gz'
    if not source_copy.exists():
        package_source(source_copy)
    outcome = execute(jobs(config), Path(config['output']) / 'state', identity=identity,
                      max_seconds=config['max_hours'] * 3600)
    print(json.dumps(outcome, indent=2))
    return outcome['exit_code'] or 0


if __name__ == '__main__':
    raise SystemExit(main())
