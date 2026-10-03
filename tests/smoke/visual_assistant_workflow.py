"""Explicit authenticated local workflow acceptance; no credentials in output."""
import argparse
import hashlib
import http.client
import json
from pathlib import Path
import time

from leaflab.app.launcher import read_instance


def request(record,path,body=None):
    port=record['port']
    connection=http.client.HTTPConnection('127.0.0.1',port,timeout=30)
    headers={'Cookie':f"leaflab_session_{port}={record['cookie']}"}
    if body is not None:headers.update(Origin=f'http://127.0.0.1:{port}',**{'Content-Type':'application/json'})
    try:
        connection.request('POST' if body is not None else 'GET',path,
            json.dumps(body).encode() if body is not None else None,headers)
        response=connection.getresponse();data=response.read()
        if response.status not in (200,201,202):raise RuntimeError(f'Local request failed: {response.status} {path}')
        if response.getheader('Content-Type','').startswith('application/json'):return json.loads(data)
        return data
    finally:connection.close()


def wait_job(record,job,deadline):
    last=None
    while job['status'] in ('queued','running'):
        if time.monotonic()>deadline:
            request(record,'/api/assistant/jobs/'+job['id']+'/cancel',{})
            raise RuntimeError('Bounded workflow acceptance deadline reached.')
        current=(job['phase'],job['done']//50)
        if current!=last:
            print(json.dumps({'phase':job['phase'],'done':job['done'],'total':job['total']}),flush=True);last=current
        time.sleep(1)
        job=request(record,'/api/assistant/jobs/'+job['id'])
    if job['status']!='completed':raise RuntimeError('Local job '+job['status']+': '+str(job['error']))
    return job


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--workspace',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--command-prefix',default='acceptance_20261001')
    args=parser.parse_args()
    if args.output.exists():raise SystemExit('Acceptance receipt already exists; inspect it before another run.')
    started=time.monotonic();record=read_instance(args.workspace)
    if record is None:raise RuntimeError('The local application is not started.')
    result={'schema_version':1,'status':'failed','workspace':str(args.workspace),'port':record['port'],'command_prefix':args.command_prefix}
    try:
        collections=request(record,'/api/assistant/collections')['collections']
        assert next(c for c in collections if c['id']=='source')['count']==580
        body={'command_id':args.command_prefix+'_find_1','collection_id':'source','query_text':'a green leaf with brown spots'}
        job=request(record,'/api/assistant/find',body)
        result['find_job_id']=job['id']
        duplicate=request(record,'/api/assistant/find',body)
        assert duplicate['id']==job['id']
        job=wait_job(record,job,time.monotonic()+600)
        matches=job['result']['matches'];assert len(matches)==20
        selected=matches[0]
        saved=request(record,'/api/assistant/saved',{'command_id':args.command_prefix+'_save_1',
            'job_id':job['id'],'item_id':selected['item_id'],'title':'Green leaf — local visual search'})
        reopened=request(record,'/api/assistant/saved/'+saved['id'])
        assert saved==reopened
        image_body={'command_id':args.command_prefix+'_similar_1','collection_id':'source','image_id':selected['item_id']}
        similar=wait_job(record,request(record,'/api/assistant/find',image_body),time.monotonic()+90)
        assert similar['result']['index_id']==job['result']['index_id']
        assert all(m['item_id']!=selected['item_id'] and m['image_sha256']!=selected['image_sha256']
            and m['group_id']!=selected['group_id'] for m in similar['result']['matches'])
        exports={}
        for fmt,include in (('json',False),('html',False),('html',True)):
            value=request(record,'/api/assistant/saved/'+saved['id']+'/export?format='+fmt+'&include_thumbnails='+str(int(include)))
            data=json.dumps(value,indent=2).encode() if fmt=='json' else value
            if not include:assert b'data:image' not in data
            assert b'/Users/' not in data and b'<script' not in data
            name='saved_reference'+('_with_thumbnails' if include else '')+'.'+fmt
            path=args.output.parent/name;path.write_bytes(data)
            exports[name]={'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()}
        result.update(status='passed',source_count=580,find_job_id=job['id'],similar_job_id=similar['id'],
            index_id=job['result']['index_id'],saved_id=saved['id'],selected_item_id=selected['item_id'],
            matches=matches,group_exclusions_passed=True,same_command_idempotency_passed=True,
            exports=exports,saved_snapshot_reopened_exactly=True)
    except Exception as exc:result.update(error_type=type(exc).__name__,error=str(exc))
    finally:
        result['elapsed_seconds']=time.monotonic()-started
        args.output.parent.mkdir(parents=True,exist_ok=True)
        args.output.write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    print(json.dumps({k:result[k] for k in ('status','elapsed_seconds')}),flush=True)
    return 0 if result['status']=='passed' else 1


if __name__=='__main__':raise SystemExit(main())
