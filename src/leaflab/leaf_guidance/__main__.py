"""Explicit pinned-cache training; no acquisition, image decode or app promotion."""
import argparse
import hashlib
import html
import json
from pathlib import Path

from .contracts import canonical,validate_pack,require


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest='command',required=True)
    train_parser=sub.add_parser('train')
    train_parser.add_argument('--pack',type=Path,required=True)
    train_parser.add_argument('--sha256',required=True)
    train_parser.add_argument('--output',type=Path,required=True)
    train_parser.add_argument('--dimensions',type=int,default=32)
    train_parser.add_argument('--epochs',type=int,default=60)
    train_parser.add_argument('--seed',type=int,default=17)
    train_parser.add_argument('--teacher',choices=('qwen','gemma','pixtral','all'),default='all')
    train_parser.add_argument('--coverage',type=float,default=.9)
    args=parser.parse_args()
    from leaflab.storage.files import read_bytes
    raw=read_bytes(args.pack.absolute(),256*2**20,args.sha256)
    def unique(pairs):
        out={}
        for key,value in pairs:
            require(key not in out,'duplicate JSON key');out[key]=value
        return out
    pack=validate_pack(json.loads(raw,object_pairs_hook=unique))
    require(not args.output.exists(),'output exists; choose a new run directory')
    from .training import Config,train
    from .evaluation import calibrate,summarize
    teachers=('qwen','gemma','pixtral') if args.teacher=='all' else (args.teacher,)
    configs=[('labels_only','labels_only',False)]+[(t,t,False) for t in teachers]+[(t+'_shuffled',t,True) for t in teachers]
    # Validate settings before allocating a new output; no overwrite/retry path.
    Config(dimensions=args.dimensions,epochs=args.epochs,seed=args.seed,coverage=args.coverage).validate()
    args.output.mkdir(parents=True,exist_ok=False)
    def write(name,value):
        with (args.output/name).open('x') as stream:stream.write(canonical(value)+'\n')
    write('run.json',dict(status='started',kind=pack['kind'],pack_sha256=args.sha256,
        planned_conditions=[c[0] for c in configs],test_evaluation='not_run'))
    try:
        conditions={};bundles={}
        cal=[r for r in pack['rows'] if r['role']=='calibration']
        scores=[1-max(r['probabilities']) for r in cal]
        policy=calibrate(cal,scores,args.coverage)
        conditions['confidence']=dict(calibration=summarize(cal,scores,policy['threshold']),policy=policy)
        for name,teacher,shuffled in configs:
            bundle,report=train(pack,Config(dimensions=args.dimensions,epochs=args.epochs,seed=args.seed,
                teacher=teacher,shuffled=shuffled,coverage=args.coverage))
            write(name+'.json',bundle);conditions[name]=report;bundles[name]=bundle
        from .demo import export
        write('demo.json',export(pack,bundles,primary=teachers[0]))
        report=dict(schema_version=1,kind=pack['kind'],pack_sha256=args.sha256,conditions=conditions,
            test_evaluation='not_run',limitations=['Calibration is not held-test evidence.',
            'Whole-image guidance/no-reference ablations are separate unfinished steps.',
            'This run does not admit an application policy.'])
        write('report.json',report)
        title='Generated engineering example' if pack['kind']=='generated' else 'Development training report'
        page='<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>'+title+'</title><body><h1>'+title+'</h1><p>No independent test result or validated app policy.</p><table><thead><tr><th>Condition</th><th>Calibration answers</th><th>Calibration errors</th></tr></thead><tbody>'
        for name,result in conditions.items():
            r=result['calibration'];page+='<tr><td>'+html.escape(name)+'</td><td>'+str(r['accepted'])+'/'+str(r['total'])+'</td><td>'+str(r['errors'])+'</td></tr>'
        page+='</tbody></table><details><summary>Full recorded report</summary><pre>'+html.escape(json.dumps(report,indent=2))+'</pre></details></body></html>'
        with (args.output/'report.html').open('x') as stream:stream.write(page)
        inventory={p.name:dict(bytes=p.stat().st_size,sha256=hashlib.sha256(p.read_bytes()).hexdigest()) for p in args.output.iterdir() if p.is_file()}
        write('completion.json',dict(status='complete',kind=pack['kind'],files=inventory))
        print(json.dumps(dict(status='complete',kind=pack['kind'],output=str(args.output),test_evaluation='not_run')))
    except Exception as exc:
        write('failure.json',dict(status='failed',error_type=type(exc).__name__,completed_files=sorted(p.name for p in args.output.iterdir())))
        raise


if __name__=='__main__':main()
