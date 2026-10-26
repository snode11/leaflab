"""Metadata prepare, explicit remote fit, and generated verification commands."""
import argparse
import json
from pathlib import Path


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest='command',required=True)
    prepare=sub.add_parser('prepare')
    for name in ('source','native','output'):
        prepare.add_argument('--'+name,required=True,type=Path)
    run=sub.add_parser('run')
    for name in ('manifest','source-root','native-root','snapshot','output'):
        run.add_argument('--'+name,required=True,type=Path)
    run.add_argument('--execute',action='store_true',required=True)
    run.add_argument('--completed-from',type=Path)
    run.add_argument('--completed-receipt',type=Path)
    seal=sub.add_parser('seal-completed',help='Operator: reap old worker before sealing complete conditions')
    seal.add_argument('--source',type=Path,required=True)
    seal.add_argument('--condition',action='append',required=True)
    seal.add_argument('--output',type=Path,required=True)
    generated=sub.add_parser('generated-check');generated.add_argument('--output',required=True,type=Path)
    serve=sub.add_parser('serve')
    for name in ('bundle','snapshot','workspace','legacy-root'):
        serve.add_argument('--'+name,required=True,type=Path)
    serve.add_argument('--port',type=int,default=8765)
    args=parser.parse_args()
    from leaflab.recognition.training import check_manifest,json_bytes
    if args.command=='prepare':
        from leaflab.recognition.data import build_manifest
        manifest=build_manifest(json.loads(args.source.read_text()),json.loads(args.native.read_text()))
        counts=check_manifest(manifest)
        with args.output.open('xb') as stream:
            stream.write(json_bytes(manifest))
        print(json.dumps(dict(status='metadata_only',**counts)))
    elif args.command=='run':
        from leaflab.recognition.training import run_native
        run_native(json.loads(args.manifest.read_text()),dict(source=args.source_root,native=args.native_root),args.snapshot,args.output,
            completed_from=args.completed_from,completed_receipt=args.completed_receipt)
        print('Completed source-development fit and evaluation. This is not a held-out final study.')
    elif args.command=='seal-completed':
        from leaflab.recognition.continuation import seal_completed
        result=seal_completed(args.source,args.condition,args.output)
        print(json.dumps(dict(status='completed_conditions_sealed',conditions=result['conditions'])))
    elif args.command=='serve':
        from leaflab.recognition.serving import serve
        serve(args.bundle,args.snapshot,args.workspace,args.legacy_root,args.port)
    else:
        from leaflab.recognition.training import run_generated
        print(json.dumps(run_generated(args.output),default=str))


if __name__=='__main__':
    main()
