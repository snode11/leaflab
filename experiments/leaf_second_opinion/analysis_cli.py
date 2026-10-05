"""Generated demonstration only. No operator switch enables real source analysis."""
import argparse
from dataclasses import asdict
from importlib.metadata import version
import os
from pathlib import Path
import sys
import time

from .contracts import CollectionError, canonical_bytes, decode_json, sha, require
from .admission import read_small
from .analysis_admission import admit_collection
from .features import build_feature_rows
from .selector import fit_selectors
from .evaluation import evaluate_policies
from .replay import replay_costs
from .synthetic import generated_collection

PAYLOADS = ('admission.json','features.jsonl','fits.jsonl','decisions.jsonl','metrics.json','cost_replay.json','report.md')


def available_bytes(parent):
    space = os.statvfs(parent)
    return space.f_bavail * space.f_frsize


def input_identity(admission, collection):
    names = ('contracts','admission','analysis_admission','features','selector','evaluation','replay','analysis_cli','synthetic')
    return dict(protocol='source-second-opinion-generated-v1',admission=admission.admission_sha256,
        collection=sha(canonical_bytes(collection)),
        code={n:sha(read_small(Path(__file__).with_name(n+'.py'))) for n in names},
        versions={n:version(n) for n in ('numpy','scipy','scikit-learn')},python=sys.version.split()[0])


def _reopen(output, identity):
    require(output.is_dir() and output.resolve() == output, 'unsafe analysis output')
    manifest_raw = read_small(output/'manifest.json')
    manifest = decode_json(manifest_raw)
    require(canonical_bytes(manifest) == manifest_raw and manifest.get('inputs') == identity
            and manifest.get('synthetic') is True and manifest.get('complete') is True,
            'analysis input/manifest conflict')
    require(set(p.name for p in output.iterdir()) == set(PAYLOADS)|{'manifest.json'}, 'analysis file set conflict')
    require(set(manifest['output_hashes']) == set(PAYLOADS), 'analysis manifest outputs')
    for name in PAYLOADS:
        require(sha(read_small(output/name,512*2**20)) == manifest['output_hashes'][name], 'analysis output conflict')
    return manifest


def run_demo(output):
    started = time.monotonic()
    output = Path(output).absolute()
    require(output.parent.is_dir() and output.parent.resolve() == output.parent and not output.is_symlink(),
            'exact existing output parent required')
    admission,collection = generated_collection()
    data = admit_collection(admission,collection)
    require(admission.synthetic is True, 'real analysis disabled')
    identity = input_identity(admission,collection)
    if output.exists():
        return _reopen(output,identity)
    rows = build_feature_rows(data)
    selectors = fit_selectors(rows,deadline=started+14400-collection.elapsed_seconds)
    evaluation = evaluate_policies(data,rows,selectors)
    replay = replay_costs(data,evaluation['decisions'])
    report = ('# Generated second-opinion engineering demonstration\n\n'
              'SYNTHETIC ONLY: no real source fitting, images or model calls. Native readiness false.\n'
              '580 generated identities; 6380 production attempts; 9 cold attempts; 252 selector fit slots.\n'
              'Cached ancestry leakage remains; these generated numbers are not research performance.\n'
              'Call-budget diagnostics only. Cost replay is estimated and incomplete; no latency success gate.\n'
              'Bootstrap deferred. Unknown/interrupted attempts cannot form complete data.\n')
    payloads = {'admission.json':canonical_bytes(admission),
        'features.jsonl':b''.join(canonical_bytes(asdict(r)) for r in rows),
        'fits.jsonl':b''.join(canonical_bytes(r) for r in selectors.fits),
        'decisions.jsonl':b''.join(canonical_bytes(r) for r in evaluation['decisions']),
        'metrics.json':canonical_bytes({k:v for k,v in evaluation.items() if k != 'decisions'}),
        'cost_replay.json':canonical_bytes(replay),'report.md':report.encode()}
    manifest = dict(schema_version=1,complete=True,synthetic=True,native_readiness=False,performance_claim=False,
        inputs=identity,counts=dict(images=580,production=6380,cold=9,fits=252),
        output_hashes={k:sha(v) for k,v in payloads.items()})
    payloads['manifest.json'] = canonical_bytes(manifest)
    incoming = sum(map(len,payloads.values()))
    require(incoming <= 512*2**20, 'analysis output ceiling')
    require(available_bytes(output.parent)-incoming >= 15*2**30, 'retained disk headroom')
    require(collection.elapsed_seconds+time.monotonic()-started < 14400, 'shared cumulative deadline')
    # Exclusive directory creation; manifest last is the atomic completion marker.
    # A failed partial publication is preserved and refuses reopen, never overwritten.
    output.mkdir(mode=0o700)
    for name,raw in payloads.items():
        with (output/name).open('xb') as stream:
            stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    fd = os.open(output,os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    return manifest


def main(argv=None):
    parser = argparse.ArgumentParser(description='Generated-only second-opinion analysis; no native readiness.')
    parser.add_argument('command',choices=('demo','analyze'))
    parser.add_argument('--output',required=True)
    args = parser.parse_args(argv)
    if args.command == 'analyze':
        print('Real source analysis is disabled in this increment.',file=sys.stderr)
        return 2
    try:
        run_demo(args.output)
    except (CollectionError,ValueError,OSError) as error:
        print('Analysis refused: '+type(error).__name__,file=sys.stderr)
        return 2
    print('Synthetic demonstration complete; native readiness false; no performance claim.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
