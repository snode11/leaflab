"""Small source kit and selected-result archives; no large base-model copies."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import tarfile
import tempfile

SOURCE_FILES = ('data.py', 'regions.py', 'transforms.py', 'models.py', 'train.py',
                'evaluate.py', 'readiness.py', 'benchmark.py', 'queue.py', 'launch.py', 'export.py',
                'requirements.txt', 'gpu_config.json', 'README.md',
                'PREPARATION.md', 'ANNOTATION_INSTRUCTIONS.md')


def _archive(destination, members):
    destination = Path(destination)
    if destination.exists():
        raise FileExistsError(destination)
    for path, name in members:
        if not path.is_file() or path.is_symlink():
            raise ValueError(f'Missing or unsafe archive input: {name}')
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=destination.parent, suffix='.partial', delete=False) as handle:
        temporary = Path(handle.name)
    try:
        with tarfile.open(temporary, 'w:gz') as archive:
            for path, name in members:
                archive.add(path, arcname=name, recursive=False)
        # A hard link is atomic and refuses an existing destination on these local filesystems.
        os.link(temporary, destination)
    finally:
        temporary.unlink(missing_ok=True)
    with destination.open('rb') as handle:
        digest = hashlib.file_digest(handle, 'sha256').hexdigest()
    receipt = dict(path=str(destination), bytes=destination.stat().st_size, sha256=digest,
                   members=[name for _, name in members])
    with destination.with_suffix(destination.suffix + '.json').open('x') as handle:
        json.dump(receipt, handle, indent=2)
    return receipt


def package_source(destination):
    root = Path(__file__).parent
    return _archive(destination, [(root / name, 'experiments/leaf_reference/' + name)
                                  for name in SOURCE_FILES])


def export_results(output, destination):
    root = Path(output)
    state_file = root / 'state' / 'queue-state.json'
    state = json.loads(state_file.read_text())
    if state.get('status') != 'complete' or state.get('jobs') != state.get('completed'):
        raise ValueError('Only a complete queue can produce the final selected-result archive')
    members = [(state_file, 'results/state/queue-state.json')]
    for job in state['jobs']:
        if job.startswith('train-'):
            name = job[len('train-'):]
            files = [root / 'fits' / name / 'selected.pt', root / 'fits' / name / 'history.json']
        elif job.startswith('predict-'):
            prediction = root / 'predictions' / (job[len('predict-'):] + '.jsonl')
            files = [prediction, prediction.with_suffix('.jsonl.binding.json')]
        else:
            raise ValueError(f'Unknown completed job: {job}')
        for path in files:
            if not path.is_file() or path.is_symlink():
                raise ValueError(f'Selected artifact is missing or unsafe: {path}')
            members.append((path, 'results/' + path.relative_to(root).as_posix()))
        from .queue import _output_hashes
        if _output_hashes({'outputs': [str(path) for path in files]}) != state.get('output_hashes', {}).get(job):
            raise ValueError(f'Completed output identity changed: {job}')
    for required in ('run-inputs.json', 'source.tar.gz'):
        if not (root / 'producer' / required).is_file():
            raise ValueError(f'Required producer record missing: {required}')
    for folder in ('producer', 'evaluation'):
        directory = root / folder
        if directory.exists():
            for path in sorted(directory.glob('*')):
                if path.is_file():
                    members.append((path, 'results/' + path.relative_to(root).as_posix()))
    return _archive(destination, members)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('kind', choices=('source', 'results'))
    parser.add_argument('--output', required=True, help='New .tar.gz destination; existing archives are never replaced.')
    parser.add_argument('--run', help='Completed run directory, required for results.')
    args = parser.parse_args()
    if args.kind == 'results' and not args.run:
        parser.error('--run is required for results')
    result = package_source(args.output) if args.kind == 'source' else export_results(args.run, args.output)
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
