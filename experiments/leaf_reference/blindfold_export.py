"""Exact source kit and authenticated completed five-arm selected artifacts."""
import argparse
import hashlib
import json
from pathlib import Path

from .automatic_export import _verify_archive
from .export import _archive
from .queue import _output_hashes
from .blindfold_evaluate import CONDITIONS, METHOD_ID

SOURCE_FILES = ('blindfold.py', 'blindfold_train.py', 'blindfold_evaluate.py', 'blindfold_reveal.py',
    'blindfold_export.py', 'blindfold_queue.py', 'blindfold_launch.py', 'blindfold_gpu_config.json',
    'BLINDFOLD_README.md', 'automatic.py', 'automatic_train.py', 'automatic_data.py',
    'automatic_evaluate.py', 'automatic_queue.py', 'automatic_export.py', 'data.py', 'regions.py',
    'transforms.py', 'models.py', 'train.py', 'evaluate.py', 'queue.py', 'launch.py', 'export.py', 'requirements.txt')


def _sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def validate_source_archive(path, source):
    if type(source) is not dict or set(source) != set(SOURCE_FILES):
        raise ValueError('incomplete producer source identities')
    _verify_archive(path, {'experiments/leaf_reference/'+name:digest for name,digest in source.items()})


def _publish(destination, members):
    """Reuse only an archive matching receipt and every current regular member."""
    destination = Path(destination)
    for path, _ in members:
        if path.is_symlink() or not path.is_file() or path.absolute().resolve() != path.absolute():
            raise ValueError('missing or unsafe archive input')
    if destination.is_symlink(): raise ValueError('unsafe archive output')
    if destination.exists():
        receipt = json.loads(Path(str(destination)+'.json').read_text())
        if receipt.get('sha256') != _sha(destination) or receipt.get('members') != [name for _,name in members]:
            raise ValueError('existing archive differs from receipt or members')
        _verify_archive(destination, {name:_sha(path) for path,name in members})
        return receipt
    return _archive(destination, members)


def package_source(destination, *, prepared_dir=None):
    root = Path(__file__).parent
    members = [(root/name, 'experiments/leaf_reference/'+name) for name in SOURCE_FILES]
    if prepared_dir is not None:
        members += [(Path(prepared_dir)/name, 'prepared/'+name)
                    for name in ('source.json', 'validation.json', 'receipt.json')]
    return _publish(destination, members)


def _expected_jobs(root):
    result = []
    for kind in ('train', 'predict', 'evaluate'):
        for condition in CONDITIONS:
            name = condition+'-seed-20260921'
            if kind == 'train':
                paths = [root/'fits'/name/'selected.pt', root/'fits'/name/'history.json']
            elif kind == 'predict':
                paths = [root/'predictions'/(name+'.jsonl'), root/'predictions'/(name+'.jsonl.binding.json')]
            else:
                paths = [root/'evaluation'/(name+'.json')]
            result.append((kind+'-'+name, paths))
    return result


def export_results(output, destination):
    root = Path(output).absolute()
    if root.resolve() != root: raise ValueError('unsafe run root')
    state_file, producer_file = root/'state/queue-state.json', root/'producer/run-inputs.json'
    for path in (state_file, producer_file):
        if path.is_symlink() or path.resolve() != path: raise ValueError('unsafe producer/state path')
    state, producer = json.loads(state_file.read_text()), json.loads(producer_file.read_text())
    identity = hashlib.sha256(json.dumps(producer,sort_keys=True).encode()).hexdigest()
    expected = _expected_jobs(root)
    ids = [name for name,_ in expected]
    jobs = producer.get('jobs', [])
    if (producer.get('method_id') != METHOD_ID or state.get('identity') != identity
            or state.get('status') != 'complete' or state.get('jobs') != ids or state.get('completed') != ids
            or [j.get('id') for j in jobs] != ids):
        raise ValueError('exact complete five-arm blindfold queue required')
    validate_source_archive(root/'producer/source.tar.gz', producer.get('source'))
    members = [(state_file, 'results/state/queue-state.json')]
    for job, (_, paths) in zip(jobs, expected):
        if [Path(p).absolute() for p in job.get('outputs', [])] != paths:
            raise ValueError('job output paths do not match selected artifacts')
        if any(path.resolve() != path for path in paths): raise ValueError('unsafe output path')
        if _output_hashes(job) != state.get('output_hashes', {}).get(job['id']):
            raise ValueError('completed output identity changed')
        members += [(path, 'results/'+path.relative_to(root).as_posix()) for path in paths]
    members += [(root/'producer'/name, 'results/producer/'+name) for name in ('run-inputs.json','source.tar.gz')]
    return _publish(destination, members)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('kind', choices=('source','results'))
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--run', type=Path)
    parser.add_argument('--prepared', type=Path)
    args = parser.parse_args(argv)
    if args.kind == 'results' and (not args.run or args.prepared):
        parser.error('results requires --run and forbids --prepared')
    receipt = (package_source(args.output, prepared_dir=args.prepared) if args.kind == 'source'
               else export_results(args.run, args.output))
    print(json.dumps(receipt, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
