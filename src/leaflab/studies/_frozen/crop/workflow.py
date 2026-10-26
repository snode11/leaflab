"""Finite pair scores → audited opportunity report; no training or retry."""
import json
from pathlib import Path
import time
import traceback
from leaflab.studies._frozen.score.protocol import require, digest, encoded
from leaflab.studies._frozen.score.workflow import write, inventory
from .protocol import NAMES, validate_protocol
from .analysis import analyze,partial_coverage


def run(protocol,scorer,loader,output,*,guard,runtime_info=None):
    validate_protocol(protocol)
    out=Path(output);out.mkdir(parents=True,exist_ok=False);(out/'scores').mkdir()
    write(out/'protocol.json',protocol)
    write(out/'started.json',dict(kind=protocol['kind'],protocol_sha256=digest(protocol),
        runtime=runtime_info,training_updates=0,epoch=time.time()))
    count=0;start=time.monotonic();exports={}
    def progress(stage,name=None):
        value=dict(stage=stage,checkpoint=name,pairs_scored=count,candidate_sequences=count*3,
                   seconds=time.monotonic()-start,epoch=time.time())
        temp=out/'progress.tmp';temp.write_bytes(encoded(value));temp.replace(out/'progress.json')
        print(json.dumps(value,sort_keys=True),flush=True)
    try:
        for name in NAMES:
            guard();scorer.restore(name);exports[name]=[];progress('scoring',name)
            with (out/'scores'/f'{name}.jsonl').open('x') as stream:
                for photo in protocol['photos']:
                    guard();image=loader(photo)
                    try:
                        for pair in photo['pool']['pairs']:
                            guard();result=scorer.score_pair(image,photo,pair)
                            row=dict(image_id=photo['image_id'],pair=pair,**result)
                            exports[name].append(row)
                            stream.write(json.dumps(row,sort_keys=True,allow_nan=False)+'\n');stream.flush();count+=1
                        progress('scoring',name)
                    finally:
                        close=getattr(image,'close',None)
                        if close is not None:close()
        guard();require(count*3==protocol['candidate_sequences'],'pair work count differs')
        comparison=analyze(protocol,exports)
        # Preserve all exploratory contrasts without consuming custody on indentation.
        # The semantic digest and independent JSON recomputation are unchanged.
        with (out/'comparison.json').open('x') as stream:
            json.dump(comparison,stream,sort_keys=True,allow_nan=False,separators=(',',':'));stream.write('\n')
        progress('completed')
        completed=dict(schema='leaflab_crop_opportunity_completed_v1',kind=protocol['kind'],held_test=False,
            training_updates=0,protocol_sha256=digest(protocol),comparison_sha256=digest(comparison),
            checkpoint_names=list(NAMES),candidate_sequences=count*3,pairs_scored=count,seconds=time.monotonic()-start)
        write(out/'completed.json',completed);write(out/'inventory.json',dict(files=inventory(out)))
        verify_output(out)
        return completed
    except BaseException as exc:
        progress('failed');write(out/'failed.json',dict(error_type=type(exc).__name__,error=str(exc),
            traceback=traceback.format_exc(),automatic_retry=False,pairs_scored=count))
        try:write(out/'partial-coverage.json',partial_coverage(protocol,exports))
        except Exception as report_exc:
            write(out/'partial-coverage-unavailable.json',dict(error_type=type(report_exc).__name__,
                error=str(report_exc),no_opportunity_conclusion_allowed=False))
        raise


def verify_output(root):
    root=Path(root)
    require(root.is_dir() and not (root/'failed.json').exists() and (root/'inventory.json').is_file(),'incomplete or failed crop output')
    read=lambda n:json.loads((root/n).read_bytes())
    actual=[r for r in inventory(root) if r['path']!='inventory.json']
    require(actual==read('inventory.json')['files'],'crop output inventory differs')
    expected={'protocol.json','started.json','progress.json','comparison.json','completed.json',
              *(f'scores/{n}.jsonl' for n in NAMES)}
    require({r['path'] for r in actual}==expected,'crop output files differ')
    protocol=read('protocol.json')
    exports={n:[json.loads(line) for line in (root/f'scores/{n}.jsonl').read_text().splitlines()] for n in NAMES}
    comparison=analyze(protocol,exports);require(comparison==read('comparison.json'),'crop metric recomputation differs')
    completed=read('completed.json')
    require(completed['schema']=='leaflab_crop_opportunity_completed_v1' and completed['kind']==protocol['kind']
        and completed['held_test'] is False and completed['training_updates']==0
        and completed['checkpoint_names']==list(NAMES) and completed['protocol_sha256']==digest(protocol)
        and completed['comparison_sha256']==digest(comparison)
        and completed['candidate_sequences']==protocol['candidate_sequences']
        and completed['pairs_scored']*3==protocol['candidate_sequences'],'crop completion binding differs')
    return dict(kind=protocol['kind'],files=len(actual),raw_bytes=sum(r['bytes'] for r in actual),
                every_file_readback='pass',metrics_recomputed='pass',held_test=False,training_updates=0)
