"""Main-only, one-shot engineering acceptance; never training or an accuracy test.

prepare freezes source identities without inference. begin opens the 1080-second
allowance immediately before the single browser specialist run. qwen accepts that
exact completed parent and runs at most two cold children with the app stopped.
No native retry/resume option exists. API consumers never get an acceptance bypass.
"""
import argparse
import hashlib
import http.client
import json
import math
import multiprocessing
import os
from pathlib import Path
import shutil
import sqlite3
import time

COLD_LIMIT_SECONDS=300
# Two bounded 3-second termination joins plus durable publication allowance.
CLEANUP_SECONDS=10


def accepted_case(case,deadline,now):
    """One predicate for ledger, receipt and process exit; raw output is retained."""
    from leaflab.testbench.qwen import classify_output
    elapsed=case.get('elapsed_seconds')
    if (case.get('reaped') is not True or case.get('exit_code')!=0
            or case.get('status')!='completed' or case.get('timed_out') is not False
            or type(elapsed) not in (int,float) or not math.isfinite(elapsed)
            or not 0<elapsed<=COLD_LIMIT_SECONDS or not math.isfinite(now) or now>deadline):
        return False
    try:
        result=case['result']
        checked=classify_output(result['raw_text'],original_sha256=result['original_sha256'],
            prepared_sha256=result['prepared_sha256'],input_tokens=result['input_tokens'],
            output_tokens=result['output_tokens'],runtime=result['runtime'])
        return checked==result and result['runtime'] is not None and result['parse_status']=='valid'
    except (TypeError,KeyError,ValueError):return False


def fresh_record(path,value):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('x') as stream:
        json.dump(value,stream,sort_keys=True,allow_nan=False,indent=2)
        stream.flush();os.fsync(stream.fileno())


def select_samples(rows):
    selected=[]
    for label in ('early_blight','late_blight'):
        candidates=[r for r in sorted(rows,key=lambda r:r['id'])
                    if r['split']=='train' and r['label_id']==label
                    and r['group_id'] not in [s['group_id'] for s in selected]]
        if not candidates:raise ValueError('Required fixed source sample unavailable.')
        selected.append(candidates[0])
    return selected


def table_fingerprints(workspace):
    connection=sqlite3.connect(f'file:{workspace / "leaflab.sqlite3"}?mode=ro',uri=True)
    try:
        connection.execute('BEGIN')
        tables=[r[0] for r in connection.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name")]
        result={}
        for table in tables:
            if not table.replace('_','').isalnum():raise ValueError('Unexpected table name.')
            rows=connection.execute(f'SELECT * FROM "{table}"').fetchall()
            encoded=sorted(json.dumps(row,ensure_ascii=False,separators=(',',':')) for row in rows)
            result[table]=dict(count=len(rows),sha256=hashlib.sha256('\n'.join(encoded).encode()).hexdigest())
        return result
    finally:connection.close()


def local_api(workspace,path,body=None):
    from leaflab.app.launcher import read_instance
    record=read_instance(workspace)
    if not record:raise ValueError('Owned launcher metadata unavailable.')
    client=http.client.HTTPConnection('127.0.0.1',record['port'],timeout=30)
    headers={'Cookie':f"leaflab_session_{record['port']}={record['cookie']}",
             'Content-Type':'application/json','Origin':f"http://127.0.0.1:{record['port']}"}
    try:
        client.request('GET' if body is None else 'POST',path,
                       None if body is None else json.dumps(body),headers)
        response=client.getresponse();raw=response.read(2**20)
        if response.status!=200:raise ValueError(f'Local API rejected request: {response.status}')
        return json.loads(raw)
    finally:client.close()


def ensure_idle(workspace):
    connection=sqlite3.connect(f'file:{workspace / "leaflab.sqlite3"}?mode=ro',uri=True)
    try:
        tables={r[0] for r in connection.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        for name in ('jobs','evidence_runs','robust_runs','assistant_jobs','curation_jobs','bench_runs'):
            if name in tables and connection.execute(f"SELECT 1 FROM {name} WHERE status IN ('queued','running') LIMIT 1").fetchone():
                raise ValueError('An active job prevents exclusive acceptance.')
    finally:connection.close()
    if shutil.disk_usage(workspace).free<15*2**30+32*2**20:
        raise ValueError('Acceptance headroom unavailable.')


def prepare(args):
    from leaflab.evidence.collection import EvidenceCollection
    ensure_idle(args.workspace)
    health=local_api(args.workspace,'/api/health')
    if health.get('model_worker_busy') or health.get('controller_error'):
        raise ValueError('Owned app not idle/healthy.')
    collection=EvidenceCollection(args.root)
    rows=[]
    for offset in range(0,580,100):rows.extend(collection.list_items(split='train',offset=offset,limit=100)['items'])
    chosen=select_samples(rows)
    images=[{k:r[k] for k in ('id','group_id','label_id','image_sha256','split')} for r in chosen]
    for item in images:
        if hashlib.sha256(collection.read_image(item['id'])).hexdigest()!=item['image_sha256']:
            raise ValueError('Source bytes differ.')
    fresh_record(args.out/'admission.json',dict(schema_version=1,prepared_at=time.time(),samples=images,
        old_tables=table_fingerprints(args.workspace),free_bytes=shutil.disk_usage(args.workspace).free,
        allowance=dict(specialist_calls=20,qwen_generations=2,per_worker_seconds=300,total_seconds=1080)))
    print(json.dumps(dict(prepared=True,samples=images)))


def begin(args):
    ensure_idle(args.workspace)
    admission=json.loads((args.out/'admission.json').read_text())
    fresh_record(args.out/'native_start.json',dict(started_at=time.time(),samples=admission['samples']))
    print('Native allowance opened; submit the single fixed specialist check only.')


def qwen(args):
    from leaflab.app.launcher import locked,is_ready,read_instance
    from leaflab.storage import Store
    from leaflab.testbench.records import TestBenchRecords
    from leaflab.testbench.qwen import PROFILE_ID,MODEL_ID,MODEL_REVISION,PROMPT_SHA256,RECEIPT
    from leaflab.app.testbench import _run_testbench
    from leaflab.testbench import qwen as producer
    if not args.parent:raise ValueError('Exact completed parent required.')
    with locked(args.workspace/'.app-server.lock',blocking=False):
        if is_ready(read_instance(args.workspace)):raise ValueError('Stop the owned app before cold acceptance.')
        ensure_idle(args.workspace)
        started=json.loads((args.out/'native_start.json').read_text())['started_at']
        deadline=started+1080
        admission=json.loads((args.out/'admission.json').read_text())
        store=Store(args.workspace);records=TestBenchRecords(store)
        parent=records.get(args.parent);request=records.snapshot(args.parent)['request']
        if (parent['kind']!='specialist' or parent['models']!=['compact','dino']
                or parent['counts']['requested']!=20 or parent['status']!='completed'
                or parent['counts']['valid']!=20
                or [i['original_sha256'] for i in parent['images']]!=[i['image_sha256'] for i in admission['samples']]):
            raise ValueError('Parent is not the fixed successful 20-call acceptance.')
        if time.time()+2*(COLD_LIMIT_SECONDS+CLEANUP_SECONDS)>deadline:
            raise ValueError('Insufficient remaining original allowance including cleanup.')
        ledger=args.out/'qwen_attempts.json'
        result=dict(schema_version=1,started_at=time.time(),parent_run_id=args.parent,cases=[],complete=False)
        fresh_record(ledger,result)
        def save():
            result['elapsed_seconds']=time.time()-result['started_at']
            ledger.write_text(json.dumps(result,sort_keys=True,indent=2,allow_nan=False))
        for index,image in enumerate(parent['images']):
            if time.time()+COLD_LIMIT_SECONDS+CLEANUP_SECONDS>deadline:
                raise ValueError('Original allowance expired; no retry.')
            child_request=dict(request,kind='qwen',parent_run_id=args.parent,image_ids=[image['image_id']],
                models=[dict(model_id='qwen',identity=dict(model_id=MODEL_ID,revision=MODEL_REVISION,
                    profile_id=PROFILE_ID,prompt_sha256=PROMPT_SHA256))])
            run=records.create(f'testbench-acceptance-20261003-qwen-{index+1}',child_request)
            if run['status']!='queued':raise ValueError('Prior attempt exists; refusing another generation.')
            case=dict(run_id=run['id'],attempted=True,reaped=False,elapsed_seconds=None,result=None,
                      accepted=False,timed_out=False)
            result['cases'].append(case);save()
            child=multiprocessing.get_context('spawn').Process(target=_run_testbench,
                args=(str(store.root),store.quota_bytes,store.min_free_bytes,str(args.root),run['id']))
            began=time.monotonic();child.start()
            child.join(timeout=min(COLD_LIMIT_SECONDS,deadline-time.time()-CLEANUP_SECONDS))
            timed_out=child.is_alive()
            if timed_out:
                child.terminate();child.join(timeout=3)
                if child.is_alive():child.kill();child.join(timeout=3)
            if child.is_alive():raise ValueError('Child unreaped; reservation retained.')
            child.join();code=child.exitcode;child.close()
            case.update(reaped=True,elapsed_seconds=time.monotonic()-began,exit_code=code,timed_out=timed_out)
            observed=records.get(run['id'])
            status=('failed' if timed_out else 'completed' if code==0 and observed['counts']['valid']==1
                    else 'completed_with_errors' if code==0 and observed['counts']['failed']==1 else 'interrupted')
            records.finish_after_reap(run['id'],status,'timeout' if timed_out else None)
            final=records.get(run['id'])
            case.update(result=final['steps'][0]['prediction'] if final['steps'] else None,status=final['status'])
            case['accepted']=accepted_case(case,deadline,time.time());save()
            if not case['accepted']:break
        result['complete']=len(result['cases'])==2 and all(
            accepted_case(c,deadline,time.time()) for c in result['cases']);save()
        if result['complete']:
            receipt=dict(schema_version=1,profile_id=PROFILE_ID,
                producer_sha256=hashlib.sha256(Path(producer.__file__).read_bytes()).hexdigest(),
                cases=[{k:c[k] for k in ('result','reaped','elapsed_seconds')} for c in result['cases']])
            fresh_record(args.root/RECEIPT,receipt)
        print(json.dumps(dict(complete=result['complete'],qwen_attempts=len(result['cases']),statuses=[c['status'] for c in result['cases']])))
        return 0 if result['complete'] else 1


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('phase',choices=['prepare','begin','qwen'])
    for key in ('root','workspace','out'):parser.add_argument('--'+key,type=Path,required=True)
    parser.add_argument('--parent')
    args=parser.parse_args()
    if any(not p.is_absolute() or p.resolve()!=p for p in (args.root,args.workspace,args.out)):
        raise ValueError('Real absolute paths required.')
    return {'prepare':prepare,'begin':begin,'qwen':qwen}[args.phase](args) or 0


if __name__=='__main__':raise SystemExit(main())
