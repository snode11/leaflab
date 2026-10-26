"""Reviewed audit inputs, explicitly bounded remote inference and saved evidence."""
import argparse
from pathlib import Path
from leaflab.audit import protocol as p
from leaflab.audit.workflow import prepare,load_bundle,load_records,write
from leaflab.audit.report import build_report
from leaflab.audit.saved import admit
from leaflab.storage.files import read_bytes


def main():
    parser=argparse.ArgumentParser(description=__doc__);sub=parser.add_subparsers(dest='command',required=True)
    ex=sub.add_parser('example',help='Create explicitly invented images and scripted outputs; no model')
    ex.add_argument('--root',type=Path,required=True)
    prep=sub.add_parser('prepare',help='Prepare reviewed masks/images remotely; refuses real images on Mac')
    prep.add_argument('--manifest',type=Path,required=True);prep.add_argument('--base',type=Path,required=True);prep.add_argument('--out',type=Path,required=True)
    queue=sub.add_parser('review-queue',help='Join existing validation annotations; no pixel decode')
    for name in ('source','inventory','out'):queue.add_argument('--'+name,type=Path,required=True)
    packet=sub.add_parser('review-packet',help='Build an offline human annotation page; existing bytes only')
    for name in ('queue','base','out'):packet.add_argument('--'+name,type=Path,required=True)
    runtime=sub.add_parser('runtime-config',help='Bind retained snapshot receipts and selected adapter; no model loading')
    for name in ('qwen','gemma','adapter','out'):runtime.add_argument('--'+name,type=Path,required=True)
    reviewed=sub.add_parser('reviewed-inputs',help='Materialize actual human polygon decisions remotely')
    for name in ('queue','review','base','out','runtime'):reviewed.add_argument('--'+name,type=Path,required=True)
    for name in ('run','_native-worker'):
        cmd=sub.add_parser(name,help='Bounded retained-model inference; no provider actions')
        for key in ('bundle','out','runtime'):cmd.add_argument('--'+key,type=Path,required=True)
        cmd.add_argument('--deadline-epoch',type=float,required=True)
    for name in ('auto-run','_automatic-worker'):
        cmd=sub.add_parser(name,help='Automatic published-mask preparation, inference and report; remote only')
        for key in ('queue','base','out','runtime'):cmd.add_argument('--'+key,type=Path,required=True)
        cmd.add_argument('--deadline-epoch',type=float,required=True)
    for name in ('report','admit'):
        cmd=sub.add_parser(name);cmd.add_argument('--bundle',type=Path,required=True);cmd.add_argument('--records',type=Path,required=True)
        cmd.add_argument('--out' if name=='report' else '--root',type=Path,required=True)
    args=parser.parse_args()
    def document(path,limit=4*2**20):return p.decode(read_bytes(path.absolute(),limit))
    if args.command=='example':
        from leaflab.audit.example import create_example
        result=create_example(args.root)
    elif args.command=='prepare':
        b=prepare(p.decode(read_bytes(args.manifest.absolute(),2**20)),args.base,args.out)
        result=dict(status='prepared',kind=b['kind'],leaves=len(b['items']),slots=len(b['slots']),bundle_sha256=p.digest(b))
    elif args.command=='review-queue':
        from leaflab.audit.annotations import review_queue
        q=review_queue(document(args.source),document(args.inventory));write(args.out,q)
        result=dict(status=q['status'],items=len(q['items']),queue_sha256=p.digest(q))
    elif args.command=='review-packet':
        from leaflab.audit.annotations import review_packet
        import hashlib
        q=document(args.queue);html=review_packet(q,args.base)
        with args.out.open('x',encoding='utf8') as stream:stream.write(html)
        write(Path(str(args.out)+'.receipt.json'),dict(bytes=len(html.encode()),sha256=hashlib.sha256(html.encode()).hexdigest(),
            items=len(q['items']),queue_sha256=p.digest(q)))
        result=dict(status='awaiting_human_mask_review',page=str(args.out),bytes=len(html.encode()))
    elif args.command=='runtime-config':
        from leaflab.audit.native import runtime_config
        entries=runtime_config(args.qwen,args.gemma,args.adapter);write(args.out,entries)
        result=dict(status='retained_pins_prepared_not_remote_verified',conditions=[e['id'] for e in entries])
    elif args.command=='reviewed-inputs':
        from leaflab.audit.annotations import reviewed_inputs
        from leaflab.audit.native import condition
        m=reviewed_inputs(document(args.queue),document(args.review),args.base,args.out,
                          [condition(e) for e in document(args.runtime)])
        result=dict(status='reviewed_inputs_prepared',items=len(m['items']))
    elif args.command in ('auto-run','_automatic-worker'):
        from leaflab.audit.native import run_automatic,automatic_worker
        operation=run_automatic if args.command=='auto-run' else automatic_worker
        result=operation(document(args.queue),args.base,args.out,document(args.runtime),deadline_epoch=args.deadline_epoch)
        print(p.canonical(result));return 0 if result['status']=='complete' else 1
    elif args.command in ('run','_native-worker'):
        from leaflab.audit.native import run,worker
        operation=run if args.command=='run' else worker
        result=operation(args.bundle,args.out,document(args.runtime),deadline_epoch=args.deadline_epoch)
        print(p.canonical(result));return 0 if result['status']=='complete' else 1
    elif args.command=='report':
        report=build_report(load_bundle(args.bundle),load_records(args.records));write(args.out,report)
        result=dict(status=report['status'],counts=report['counts'])
    else:result=admit(args.root,args.bundle,args.records)
    print(p.canonical(result))


if __name__=='__main__':raise SystemExit(main())
