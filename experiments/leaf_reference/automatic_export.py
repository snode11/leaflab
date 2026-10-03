"""Package automatic-workflow source or completed selected results without large bases."""
import argparse
import hashlib
import json
from pathlib import Path
import tarfile

from .export import _archive
from .queue import _output_hashes

SOURCE_FILES = ('automatic.py', 'automatic_data.py', 'automatic_train.py',
                'automatic_evaluate.py', 'automatic_queue.py', 'automatic_launch.py',
                'automatic_export.py', 'data.py', 'regions.py', 'transforms.py',
                'models.py', 'train.py', 'evaluate.py', 'queue.py', 'launch.py',
                'export.py', 'requirements.txt', 'automatic_gpu_config.json', 'AUTOMATIC_README.md')


def _sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def _verify_archive(path, expected):
    """Check regular member identities without extracting another copy."""
    if Path(path).is_symlink():
        raise ValueError('Unsafe archive path')
    try:
        with tarfile.open(path, 'r:gz') as archive:
            members=archive.getmembers()
            if (len(members)!=len(expected) or {m.name for m in members}!=set(expected)
                    or any(not m.isfile() for m in members)):
                raise ValueError('Archive member identities differ')
            for member in members:
                with archive.extractfile(member) as stream:
                    if hashlib.file_digest(stream, 'sha256').hexdigest()!=expected[member.name]:
                        raise ValueError('Archive member content differs')
    except (tarfile.TarError, EOFError) as error:
        raise ValueError('Unreadable archive') from error


def validate_source_archive(path, source):
    if not isinstance(source, dict) or set(source)!=set(SOURCE_FILES):
        raise ValueError('Incomplete producer source identities')
    try:
        _verify_archive(path, {'experiments/leaf_reference/'+name:digest for name,digest in source.items()})
    except ValueError as error:
        raise ValueError(f'Producer source archive invalid: {error}') from error


def package_source(destination, *, prepared_dir=None):
    root=Path(__file__).parent
    members=[(root/name,'experiments/leaf_reference/'+name) for name in SOURCE_FILES]
    if prepared_dir is not None:
        prepared=Path(prepared_dir)
        for name in ('source.json','validation.json','heldout.json','receipt.json'):
            members.append((prepared/name,'prepared/'+name))
    return _archive(destination,members)


def export_results(output, destination):
    root=Path(output).absolute()
    state_file=root/'state/queue-state.json'
    state=json.loads(state_file.read_text())
    producer_file=root/'producer/run-inputs.json'
    producer=json.loads(producer_file.read_text())
    identity=hashlib.sha256(json.dumps(producer,sort_keys=True).encode()).hexdigest()
    if state.get('identity')!=identity:
        raise ValueError('Queue does not match the producer identity')
    validate_source_archive(root/'producer/source.tar.gz',producer.get('source'))
    jobs=producer.get('jobs',[])
    if (producer.get('method_id')!='automatic_leaf_consistency_v1' or not jobs
            or state.get('status')!='complete'
            or state.get('jobs')!=[job['id'] for job in jobs]
            or state.get('jobs')!=state.get('completed')):
        raise ValueError('Only the exact completed automatic queue can be exported')
    members=[(state_file,'results/state/queue-state.json')]
    seen=set()
    for job in jobs:
        if _output_hashes(job)!=state.get('output_hashes',{}).get(job['id']):
            raise ValueError('Completed output identity changed')
        for name in job['outputs']:
            path=Path(name).absolute()
            try:
                relative=path.relative_to(root)
            except ValueError as error:
                raise ValueError('Output outside run root') from error
            if path.resolve()!=path or path.name=='last.pt':
                raise ValueError('Unsafe or rolling output cannot be archived')
            if path not in seen:
                members.append((path,'results/'+relative.as_posix()))
                seen.add(path)
    for name in ('run-inputs.json','source.tar.gz'):
        members.append((root/'producer'/name,'results/producer/'+name))
    destination=Path(destination)
    if destination.exists():
        if destination.is_symlink():
            raise ValueError('Unsafe archive path')
        receipt=json.loads(Path(str(destination)+'.json').read_text())
        with destination.open('rb') as stream:
            digest=hashlib.file_digest(stream,'sha256').hexdigest()
        if receipt.get('sha256')!=digest or receipt.get('members')!=[name for _,name in members]:
            raise ValueError('Existing archive differs from receipt or current output members')
        try:
            _verify_archive(destination,{name:_sha(path) for path,name in members})
        except ValueError as error:
            raise ValueError(f'Existing archive differs from current member content: {error}') from error
        return receipt
    return _archive(destination,members)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('kind',choices=('source','results'))
    parser.add_argument('--output',required=True)
    parser.add_argument('--run')
    parser.add_argument('--prepared',help='Optional small automatic manifests for a source transfer kit')
    args=parser.parse_args()
    if args.kind=='results' and not args.run:
        parser.error('--run is required for results')
    if args.kind=='results' and args.prepared:
        parser.error('--prepared is only for a source kit')
    result=package_source(args.output,prepared_dir=args.prepared) if args.kind=='source' else export_results(args.run,args.output)
    print(json.dumps(result,indent=2))


if __name__=='__main__':
    main()
