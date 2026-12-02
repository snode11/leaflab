"""Explicit, offline local acceptance. Never imported by application startup."""
import argparse
import hashlib
import json
from pathlib import Path
import resource
import socket
import tempfile
import time


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('mode',choices=('retrieval','describe'))
    parser.add_argument('--legacy-root',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    if args.output.exists():raise SystemExit('Acceptance output exists; preserve and inspect it before another run.')
    started=time.monotonic()
    record={'schema_version':1,'mode':args.mode,'status':'failed','network_attempts':0}
    original=socket.socket.connect
    def offline(self,address):
        record['network_attempts']+=1
        raise RuntimeError('Network access is disabled for local acceptance.')
    socket.socket.connect=offline
    try:
        from leaflab.storage import Store
        from leaflab.assistant.collections import AssistantCollections
        with tempfile.TemporaryDirectory(prefix='visual-ai-acceptance-') as temporary:
            collections=AssistantCollections(args.legacy_root,Store(Path(temporary).resolve()))
            items=collections.items('source')[:2]
            record['source_inputs']=items
            images=[collections.read_image(x['id']) for x in items]
            if args.mode=='retrieval':
                from leaflab.assistant.retrieval import RetrievalSession,rank_matches
                import math
                with RetrievalSession(args.legacy_root) as session:
                    record['identity']=session.identity()
                    entries=[dict(item_id=x['id'],image_sha256=x['image_sha256'],group_id=x['group_id'],
                        vector=session.encode_image(data)) for x,data in zip(items,images)]
                    query='a green leaf with brown spots'
                    q=session.encode_text(query)
                    repeated=session.encode_text(query)
                    second=session.encode_text('a close up photograph of a leaf')
                    record.update(dimensions=len(q),image_norms=[math.sqrt(sum(v*v for v in x['vector'])) for x in entries],
                        text_norms=[math.sqrt(sum(v*v for v in vector)) for vector in (q,second)],
                        repeat_max_absolute_difference=max(abs(a-b) for a,b in zip(q,repeated)),
                        queries=[query,'a close up photograph of a leaf'],matches=rank_matches(entries,q),
                        vector_digest=hashlib.sha256(json.dumps(q,separators=(',',':')).encode()).hexdigest())
                    assert len(q)==512 and record['repeat_max_absolute_difference']==0
                    assert all(abs(norm-1)<1e-5 for norm in record['image_norms']+record['text_norms'])
            else:
                from leaflab.assistant.understand import describe_image
                record['result']=describe_image(images[0],legacy_root=args.legacy_root)
            assert record['network_attempts']==0
            record['status']='passed'
    except Exception as exc:
        record.update(error_type=type(exc).__name__,error=str(exc),error_code=getattr(exc,'code','runtime_failure'))
    finally:
        socket.socket.connect=original
        record.update(elapsed_seconds=time.monotonic()-started,peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            limitations=['Runtime engineering acceptance, not a retrieval relevance or model accuracy estimate.'])
        args.output.parent.mkdir(parents=True,exist_ok=True)
        args.output.write_text(json.dumps(record,indent=2,allow_nan=False)+'\n')
    print(json.dumps({k:record[k] for k in ('mode','status','elapsed_seconds','peak_rss_bytes','network_attempts')}))
    return 0 if record['status']=='passed' else 1


if __name__=='__main__':
    raise SystemExit(main())
