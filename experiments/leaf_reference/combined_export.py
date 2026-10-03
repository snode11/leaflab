"""Exact 23-job source kit and selected results; never export bases or datasets."""
import argparse
import hashlib
import json
from pathlib import Path

from .automatic_export import _verify_archive
from .blindfold_export import SOURCE_FILES as BLINDFOLD_FILES, _publish
from .student_evaluate import _bytes, _json, _sha, _canonical

METHOD_ID = 'combined_leaf_source_v1'
SOURCE_FILES = (*BLINDFOLD_FILES, 'qwen_runtime.py', 'qwen_train.py', 'qwen_evaluate.py',
    'student_train.py', 'student_evaluate.py', 'combined_queue.py', 'combined_launch.py',
    'combined_export.py', 'combined_gpu_config.json', 'combined_requirements.txt', 'COMBINED_README.md')


def validate_source_archive(path, source):
    if type(source) is not dict or set(source) != set(SOURCE_FILES):
        raise ValueError('exact combined producer source identities required')
    _bytes(path)  # Refuse indirect/special archive paths before the tar reader.
    _verify_archive(path, {'experiments/leaf_reference/'+name:digest for name,digest in source.items()})


def _publish_checked(destination, members):
    destination=Path(destination).absolute()
    for path in (destination, Path(str(destination)+'.json')):
        if path.resolve()!=path or path.is_symlink() or (path.exists() and not path.is_file()):
            raise ValueError('unsafe archive/receipt destination')
    if Path(str(destination)+'.json').exists() and not destination.exists():
        raise ValueError('orphan archive receipt requires explicit recovery')
    if len({name for _,name in members}) != len(members):
        raise ValueError('duplicate archive member')
    return _publish(destination,members)


def package_source(destination, *, prepared_dir=None):
    root=Path(__file__).parent
    members=[(root/name,'experiments/leaf_reference/'+name) for name in SOURCE_FILES]
    if prepared_dir is not None:
        members += [(Path(prepared_dir)/name,'prepared/'+name)
                    for name in ('source.json','validation.json','receipt.json')]
    return _publish_checked(destination,members)


def _expected_jobs(config, root):
    from .blindfold_queue import RECIPE, CONDITIONS
    from .combined_queue import jobs
    fixed=dict(RECIPE,method_id=METHOD_ID,phase='source_screen',conditions=list(CONDITIONS),
               conditional_student=True,qwen_epochs=3)
    if (type(config) is not dict or any(_canonical(config.get(k))!=_canonical(v) for k,v in fixed.items())
            or config.get('output')!=str(root)):
        raise ValueError('frozen combined queue configuration differs')
    expected=jobs(config)
    if len(expected)!=23 or len({j['id'] for j in expected})!=23:
        raise ValueError('exact 23-job combined queue required')
    return expected


def export_results(output, destination):
    """Validate producer/state/output hashes and the student's dynamic receipt.

    Run on the producing host while its input metadata is available. The archive
    retains those metadata documents inside run-inputs.json, not any image bytes.
    """
    from .student_evaluate import load_student_gate, validate_student_receipt
    root=Path(output).absolute()
    if root.resolve()!=root or not root.is_dir():
        raise ValueError('real completed run root required')
    state_path=root/'state/queue-state.json'; producer_path=root/'producer/run-inputs.json'
    state=_json(_bytes(state_path)); producer=_json(_bytes(producer_path))
    if type(state) is not dict or type(producer) is not dict:
        raise ValueError('producer/state objects required')
    expected=_expected_jobs(producer.get('config'),root)
    jobs=producer.get('jobs'); ids=[j['id'] for j in expected]
    identity=hashlib.sha256(json.dumps(producer,sort_keys=True).encode()).hexdigest()
    if (producer.get('method_id')!=METHOD_ID or state.get('identity')!=identity or state.get('status')!='complete'
            or state.get('jobs')!=ids or state.get('completed')!=ids
            or type(jobs) is not list or len(jobs)!=23
            or type(state.get('output_hashes')) is not dict or set(state['output_hashes'])!=set(ids)):
        raise ValueError('exact completed 23-job combined producer required')
    for actual, planned in zip(jobs,expected):
        if (type(actual) is not dict or set(actual)!=set(planned) or actual.get('id')!=planned['id']
                or actual.get('outputs')!=planned['outputs'] or type(actual.get('argv')) is not list
                or not actual['argv'] or type(actual['argv'][0]) is not str
                or not Path(actual['argv'][0]).is_absolute() or actual['argv'][1:]!=planned['argv'][1:]):
            raise ValueError('queue command/output identity differs from frozen jobs')
    archive=root/'producer/source.tar.gz'; validate_source_archive(archive,producer.get('source'))
    config=producer['config']; documents=producer.get('input_documents')
    if type(documents) is not dict or set(documents)!={'training_manifest','prediction_manifest'}:
        raise ValueError('exact input metadata documents required')
    for name in documents:
        raw=_bytes(Path(config[name]))
        if hashlib.sha256(raw).hexdigest()!=producer.get(name) or _canonical(_json(raw))!=_canonical(documents[name]):
            raise ValueError('producer input metadata identity changed')
    members=[(state_path,'results/state/queue-state.json')]
    for job in jobs:
        hashes={}
        for filename in job['outputs']:
            path=Path(filename).absolute()
            try:
                relative=path.relative_to(root)
            except ValueError as exc:
                raise ValueError('declared output escaped run root') from exc
            hashes[filename]=_sha(path)
            members.append((path,'results/'+relative.as_posix()))
        if hashes!=state['output_hashes'][job['id']]:
            raise ValueError('completed queue output changed')
    gate_path=root/'student_gate.json'; gate_document=_json(_bytes(gate_path))
    if type(gate_document) is not dict or type(gate_document.get('synthetic')) is not bool:
        raise ValueError('explicit gate synthetic identity required')
    seed=config['seeds'][0]
    teacher=root/'fits'/f'blindfold_combined-seed-{seed}'/'selected.pt'
    gate=load_student_gate(gate_path,manifest_path=Path(config['training_manifest']),
        prediction_manifest_path=Path(config['prediction_manifest']),teacher_checkpoint=teacher,
        synthetic=gate_document['synthetic'])
    # Prevent a valid gate for another pair from authorizing this queue's student.
    expected_refs=dict(teacher_predictions=root/'predictions'/f'blindfold_combined-seed-{seed}.jsonl',
        baseline_predictions=root/'predictions'/f'whole_ce-seed-{seed}.jsonl',
        baseline_checkpoint=root/'fits'/f'whole_ce-seed-{seed}'/'selected.pt')
    if any(gate['references'][key]!=str(path) for key,path in expected_refs.items()):
        raise ValueError('gate references another queue comparator')
    receipt=validate_student_receipt(root/'student/receipt.json',gate=gate,gate_path=gate_path)
    if any(producer['source'].get(name)!=digest for name,digest in receipt['code_sha256s'].items()):
        raise ValueError('student receipt code differs from producer source archive')
    members += [(root/'student'/name,'results/student/'+name) for name in sorted(receipt['artifacts'])]
    members += [(producer_path,'results/producer/run-inputs.json'),(archive,'results/producer/source.tar.gz')]
    return _publish_checked(destination,members)


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('kind',choices=('source','results'))
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--prepared',type=Path)
    parser.add_argument('--run',type=Path)
    args=parser.parse_args(argv)
    if args.kind=='results' and (not args.run or args.prepared):
        parser.error('results requires --run and forbids --prepared')
    receipt=(package_source(args.output,prepared_dir=args.prepared) if args.kind=='source'
             else export_results(args.run,args.output))
    print(json.dumps(receipt,sort_keys=True,indent=2))
    return 0


if __name__=='__main__':
    raise SystemExit(main())
