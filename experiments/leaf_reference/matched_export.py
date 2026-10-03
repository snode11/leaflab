"""Selected-only supplementary archive; prior compact/Qwen backup is referenced."""
import argparse
import hashlib
import json
from pathlib import Path

from .automatic_export import _verify_archive
from .blindfold_export import SOURCE_FILES as BLINDFOLD_FILES, _publish
from .matched_evaluate import (METHOD_ID, CONDITIONS, SPECIALISTS, _bytes, _sha, _json,
                               _canonical, validate_streams, evaluate_matched)

SOURCE_FILES=(*BLINDFOLD_FILES,'qwen_runtime.py','qwen_train.py','qwen_evaluate.py',
    'combined_requirements.txt','matched_specialists.py','matched_vlms.py','matched_evaluate.py',
    'matched_export.py','matched_queue.py','matched_launch.py','matched_gpu_config.json','MATCHED_README.md',
    'matched_requirements.txt')
PRIOR_SOURCE_EXPORT=dict(filename='combined_leaf_results.tar.gz',bytes=46604044,
    sha256='d91f7d74745dc59d2f593fd84c57c34db41c2088eccc42d5926a19ce89f269d6')


def _publish_checked(destination,members):
    destination=Path(destination).absolute()
    for path in (destination,Path(str(destination)+'.json')):
        if path.resolve()!=path or path.is_symlink() or (path.exists() and not path.is_file()):
            raise ValueError('unsafe archive or receipt destination')
    if Path(str(destination)+'.json').exists() and not destination.exists():
        raise ValueError('orphan receipt requires explicit recovery')
    if len({name for _,name in members})!=len(members): raise ValueError('duplicate archive member')
    return _publish(destination,members)


def package_source(destination,*,prepared_dir=None):
    root=Path(__file__).parent
    members=[(root/name,'experiments/leaf_reference/'+name) for name in SOURCE_FILES]
    if prepared_dir is not None:
        members += [(Path(prepared_dir)/name,'prepared/'+name)
                    for name in ('source.json','validation.json','heldout.json','receipt.json')]
    return _publish_checked(destination,members)


def validate_source_archive(path,source):
    if type(source) is not dict or set(source)!=set(SOURCE_FILES):
        raise ValueError('exact supplementary source identity required')
    _bytes(path)
    _verify_archive(path,{'experiments/leaf_reference/'+name:digest for name,digest in source.items()})


def _producer(root):
    from .matched_queue import jobs as expected_jobs
    producer=_json(_bytes(root/'producer/run-inputs.json'))
    state=_json(_bytes(root/'state/queue-state.json'))
    if type(producer) is not dict or type(state) is not dict: raise ValueError('producer/state objects required')
    config=producer.get('config')
    if (type(config) is not dict or producer.get('method_id')!=METHOD_ID or config.get('method_id')!=METHOD_ID
            or config.get('seeds')!=[20260921] or type(config['seeds'][0]) is not int
            or config.get('output')!=str(root) or type(producer.get('environment')) is not dict
            or not producer['environment']):
        raise ValueError('matched producer/config/environment identity differs')
    for value in (producer.get('prior_source_export'),config.get('prior_source_export')):
        if _canonical(value)!=_canonical(PRIOR_SOURCE_EXPORT):
            raise ValueError('prior retained source archive reference differs')
    # This reference is intentionally never opened or copied again.
    expected=expected_jobs(config); jobs=producer.get('jobs'); ids=[j['id'] for j in expected]
    identity=hashlib.sha256(json.dumps(producer,sort_keys=True).encode()).hexdigest()
    if (len(expected)!=16 or len(set(ids))!=16 or type(jobs) is not list or len(jobs)!=16
            or state.get('status')!='complete' or state.get('identity')!=identity
            or state.get('jobs')!=ids or state.get('completed')!=ids
            or type(state.get('output_hashes')) is not dict or set(state['output_hashes'])!=set(ids)):
        raise ValueError('exact completed sixteen-job matched queue required')
    for actual,planned in zip(jobs,expected):
        if (type(actual) is not dict or set(actual)!=set(planned) or actual.get('id')!=planned['id']
                or actual.get('outputs')!=planned['outputs'] or type(actual.get('argv')) is not list
                or not actual['argv'] or type(actual['argv'][0]) is not str
                or not Path(actual['argv'][0]).is_absolute() or actual['argv'][1:]!=planned['argv'][1:]):
            raise ValueError('job command/output identity differs')
    validate_source_archive(root/'producer/source.tar.gz',producer.get('source'))
    return producer,state


def _inputs(root,producer):
    config=producer['config']; documents=producer.get('input_documents')
    if type(documents) is not dict or set(documents)!={'source','validation','heldout'}:
        raise ValueError('three prepared metadata documents required')
    hashes={}
    for name,key in [('source','training_manifest'),('validation','validation_manifest'),('heldout','prediction_manifest')]:
        raw=_bytes(Path(config[key])); hashes[name]=hashlib.sha256(raw).hexdigest()
        if _canonical(_json(raw))!=_canonical(documents[name]): raise ValueError('prepared input document changed')
    expected=sorted((r for r in documents['source']['items'] if r['split']=='validation'),key=lambda r:r['image_id'])
    if sorted(documents['validation']['items'],key=lambda r:r['image_id'])!=expected:
        raise ValueError('prepared validation is not exact source subset')
    stream_raw=_bytes(root/'producer/streams.json'); descriptors=validate_streams(_json(stream_raw))
    if (hashlib.sha256(stream_raw).hexdigest()!=producer.get('streams_sha256')
            or _canonical(descriptors)!=_canonical(producer.get('streams_document'))):
        raise ValueError('stream descriptor differs from pre-execution producer binding')
    return documents,hashes,descriptors


def _report(root,producer,documents,hashes,descriptors):
    report=_json(_bytes(root/'evaluation/matched.json'))
    if type(report) is not dict or type(report.get('synthetic')) is not bool:
        raise ValueError('explicit report identity required')
    evidence=report.get('input_sha256'); bindings=report.get('prediction_bindings')
    if (type(evidence) is not dict or evidence.get('manifest')!=hashes['heldout']
            or evidence.get('source_manifest')!=hashes['source'] or evidence.get('streams')!=producer['streams_sha256']
            or _canonical(report.get('stream_descriptors'))!=_canonical(descriptors)
            or type(bindings) is not dict or set(bindings)!=set(CONDITIONS)):
        raise ValueError('matched report input authority differs')
    rows={}
    for condition,entry in descriptors.items():
        expected=root/'predictions'/f'{condition}-seed-20260921.jsonl'
        if entry['predictions']!=str(expected): raise ValueError('prediction outside exact matched run slot')
        raw=_bytes(expected); side_raw=_bytes(Path(str(expected)+'.binding.json')); binding=_json(side_raw)
        if raw and not raw.endswith(b'\n'): raise ValueError('incomplete retained prediction stream')
        if (type(evidence.get(condition)) is not dict
                or evidence[condition].get('predictions')!=hashlib.sha256(raw).hexdigest()
                or evidence[condition].get('binding')!=hashlib.sha256(side_raw).hexdigest()
                or _canonical(bindings[condition])!=_canonical(binding)
                or binding.get('output_sha256')!=hashlib.sha256(raw).hexdigest()
                or binding.get('manifest_sha256')!=hashes['heldout']
                or binding.get('checkpoint_sha256')!=evidence[condition].get('checkpoint')):
            raise ValueError('prediction/report/completed binding changed')
        for name in ('code_sha256s','adapter_code_sha256s'):
            codes=binding.get(name,{})
            if type(codes) is not dict or any(producer['source'].get(k)!=v for k,v in codes.items()):
                raise ValueError('prediction code differs from retained supplementary source')
        if condition in SPECIALISTS:
            selected=root/'fits'/f'{condition}-seed-20260921'/'selected.pt'
            if entry['checkpoint']!=str(selected) or _sha(selected)!=binding['checkpoint_sha256']:
                raise ValueError('new selected checkpoint differs from matched evidence')
            history=_json(_bytes(selected.parent/'history.json'))
            if history.get('status')!='complete' or history.get('selected_sha256')!=binding['checkpoint_sha256']:
                raise ValueError('new selected history is incomplete or differs')
        rows[condition]=[_json(line) for line in raw.splitlines()]
    # Reconstruct tables from retained truth-free rows, not supplied metric values.
    recomputed=evaluate_matched(documents['heldout']['items'],rows,synthetic=report['synthetic'])
    if any(_canonical(report.get(k))!=_canonical(v) for k,v in recomputed.items()):
        raise ValueError('matched report metrics differ from retained rows')


def export_results(output,destination):
    root=Path(output).absolute()
    if root.resolve()!=root or not root.is_dir(): raise ValueError('real matched run root required')
    producer,state=_producer(root)
    documents,hashes,descriptors=_inputs(root,producer)
    members=[(root/'state/queue-state.json','results/state/queue-state.json')]
    for job in producer['jobs']:
        actual={}
        for filename in job['outputs']:
            path=Path(filename).absolute()
            try: relative=path.relative_to(root)
            except ValueError as exc: raise ValueError('declared output escapes matched root') from exc
            if path.name=='last.pt': raise ValueError('rolling state cannot be retained')
            actual[filename]=_sha(path); members.append((path,'results/'+relative.as_posix()))
        if actual!=state['output_hashes'][job['id']]: raise ValueError('completed output changed')
    _report(root,producer,documents,hashes,descriptors)
    members += [(root/'producer'/name,'results/producer/'+name)
                for name in ('run-inputs.json','source.tar.gz','streams.json')]
    return _publish_checked(destination,members)


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('kind',choices=('source','results'))
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--prepared',type=Path)
    parser.add_argument('--run',type=Path)
    args=parser.parse_args(argv)
    if args.kind=='results' and (not args.run or args.prepared): parser.error('results requires --run and forbids --prepared')
    receipt=(package_source(args.output,prepared_dir=args.prepared) if args.kind=='source'
             else export_results(args.run,args.output))
    print(json.dumps(receipt,sort_keys=True,indent=2))
    return 0


if __name__=='__main__':
    raise SystemExit(main())
