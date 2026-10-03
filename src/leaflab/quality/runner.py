"""Finite authenticated app pilot. No ML imports, retries, or production edits.

Main is the actual executor. Tests inject transport/clock only through Python;
CLI takes no credentials, alternate endpoint, model or profile overrides.
"""
import argparse
import hashlib
import http.client
import json
import math
import os
from pathlib import Path
import re
import shutil
import sqlite3
import sys
import time

QUERIES=('green leaves with visible veins','leaves with yellow areas','leaves with small brown spots',
    'leaves with large dark brown patches','leaves with curled edges','leaves with dried edges',
    'an isolated leaf on a plain background','several overlapping leaves','leaves on a plant outdoors',
    'a leaf being held by a hand','a leaf photographed on a dark background','a close up of a leaf')
CAPS=dict(retrieval_seconds=600,caption_seconds=300,model_seconds=2400,orchestration_seconds=120,
    output_bytes=64*1024**2,min_free_bytes=15*1024**3)
PROFILE=dict(model_id='Qwen/Qwen3-VL-4B-Instruct',model_revision='ebb281ec70b05090aa6165b016eac8ec08e71b17',
    device='mps',precision='float16',attention='eager',max_pixels=200704,max_input_tokens=1536,max_new_tokens=128,
    prompt_sha256='b810e1d6220222820db0ccfece4711ade6d700361a5a51c227d57be0bee300d7',do_sample=False,num_beams=1)
TERMINAL=('completed','failed','cancelled','interrupted')
UNAVAILABLE=dict(prepared_pixel_sha256=None,prepared_size=None,tokenizer_file_sha256=None,
    chat_template_sha256=None,per_stage_seconds=None,unified_memory_peak_bytes=None,
    verification='not_emitted_by_unchanged_app')


class PilotError(ValueError):
    """Closed runner reason, never an external exception body."""


class TransportError(RuntimeError):pass


def _require(condition,code):
    if not condition:raise PilotError(code)


def _json(data):
    def unique(pairs):
        value={}
        for key,item in pairs:
            _require(key not in value,'duplicate_json');value[key]=item
        return value
    return json.loads(data,object_pairs_hook=unique,parse_constant=lambda _:(_ for _ in ()).throw(PilotError('nonfinite_json')))


def _canonical(value):
    return json.dumps(value,sort_keys=True,ensure_ascii=True,allow_nan=False,separators=(',',':'))


def _hex(value,length):return type(value) is str and re.fullmatch('[0-9a-f]{'+str(length)+'}',value) is not None


def validate_manifest(m):
    _require(type(m) is dict and set(m)=={'schema_version','run_id','source_members','queries','caption_cases',
        'index_id','encoder_identity','description_identity','caps','provenance'},'manifest_fields')
    _require(type(m['schema_version']) is int and m['schema_version']==1 and type(m['run_id']) is str
        and re.fullmatch('[A-Za-z0-9_-]{1,64}',m['run_id']) is not None,'run_identity')
    _require(type(m['caps']) is dict and set(m['caps'])==set(CAPS)
        and all(type(m['caps'][k]) is int and m['caps'][k]==v for k,v in CAPS.items()),'caps_changed')
    members=m['source_members']
    _require(type(members) is list and len(members)==580,'source_count')
    ids=[];groups=[]
    for row in members:
        _require(type(row) is dict and set(row)=={'id','image_sha256','group_id','collection_id'}
            and _hex(row['id'],32) and _hex(row['image_sha256'],64) and type(row['group_id']) is str
            and bool(row['group_id']) and row['collection_id']=='source','source_identity')
        ids.append(row['id']);groups.append(row['group_id'])
    _require(ids==sorted(set(ids)) and len(set(groups))==452,'source_membership')
    _require(m['queries']==[dict(query_id=f'Q{i+1:02}',query_text=q) for i,q in enumerate(QUERIES)],'queries_changed')
    cases=m['caption_cases'];by_id={r['id']:r for r in members}
    _require(type(cases) is list and len(cases)==6,'caption_count')
    for i,case in enumerate(cases):
        _require(type(case) is dict and set(case)=={'case_id','item_id','image_sha256','group_id'}
            and case['case_id']==f'C{i+1:02}' and case['item_id'] in by_id,'caption_case')
        row=by_id[case['item_id']]
        _require(case['image_sha256']==row['image_sha256'] and case['group_id']==row['group_id'],'caption_source')
    _require(all(len({c[k] for c in cases})==6 for k in ('item_id','image_sha256','group_id')),'caption_duplicates')
    _require(_hex(m['index_id'],32) and type(m['encoder_identity']) is dict and bool(m['encoder_identity']),'index_identity')
    identity=m['description_identity']
    _require(type(identity) is dict and all(k in identity and type(identity[k]) is type(v)
        and identity[k]==v for k,v in PROFILE.items()) and 'input_tokens' not in identity and 'output_tokens' not in identity,'caption_profile')
    _require(all(k in identity for k in ('torch_version','transformers_version','weights_sha256')),'caption_runtime')
    _require(type(m['provenance']) is dict,'provenance')
    _canonical(m)
    return m


class LocalAPI:
    def __init__(self,workspace):
        from leaflab.app.launcher import read_instance
        instance=read_instance(workspace)
        _require(instance is not None,'app_unavailable')
        self.port=instance['port'];self._cookie=instance['cookie']
        self.secrets=(instance['cookie'],instance['token'])

    def request(self,method,path,body=None,*,timeout=5):
        connection=http.client.HTTPConnection('127.0.0.1',self.port,timeout=max(.05,min(5,timeout)))
        code=None;result=None
        try:
            headers={'Cookie':f'leaflab_session_{self.port}={self._cookie}'}
            raw=None
            if body is not None:
                headers.update({'Content-Type':'application/json','Origin':f'http://127.0.0.1:{self.port}'})
                raw=_canonical(body).encode()
            connection.request(method,path,body=raw,headers=headers)
            response=connection.getresponse();data=response.read(4*1024**2+1)
            _require(len(data)<=4*1024**2,'response_size')
            # Refused API bodies are neither logged nor persisted.
            if response.status not in (200,201):raise PilotError('api_refused')
            result=(response.status,_json(data))
        except PilotError:code='api_refused'
        except Exception:code='transport_uncertain'
        finally:connection.close()
        if code=='api_refused':raise PilotError(code) from None
        if code is not None:raise TransportError('transport_uncertain') from None
        return result


def index_preflight(workspace,m):
    """Read-only small index authority; never verify model shards manually."""
    from leaflab.storage.files import regular
    database=Path(workspace)/'leaflab.sqlite3';regular(database)
    connection=sqlite3.connect(database.as_uri()+'?mode=ro',uri=True)
    try:
        row=connection.execute('SELECT collection_id,membership_json,membership_sha256,encoder_json,entries_json FROM assistant_indexes WHERE id=?',(m['index_id'],)).fetchone()
        _require(row is not None,'missing_index')
        collection,membership_raw,membership_sha,encoder_raw,entries_raw=row
        membership=_json(membership_raw);encoder=_json(encoder_raw);entries=_json(entries_raw)
        _require(collection=='source' and membership==m['source_members'] and encoder==m['encoder_identity'],'stale_index')
        _require(hashlib.sha256(_canonical(membership).encode()).hexdigest()==membership_sha,'index_digest')
        expected=hashlib.sha256(_canonical(dict(collection_id=collection,membership=membership,encoder_identity=encoder,entries=entries)).encode()).hexdigest()[:32]
        _require(expected==m['index_id'] and len(entries)==580,'index_digest')
    finally:connection.close()


class EvidenceWriter:
    def __init__(self,root,secrets,disk_free):
        self.root=root;self.secrets=secrets;self.disk_free=disk_free;self.used=0
        root.mkdir(mode=0o700)
        (root/'raw').mkdir(mode=0o700);(root/'commands').mkdir(mode=0o700)

    def write(self,name,value):
        data=(_canonical(value)+'\n').encode()
        _require(not any(secret.encode() in data for secret in self.secrets if secret),'secret_in_record')
        _require(self.used+len(data)<=CAPS['output_bytes'],'output_cap')
        _require(self.disk_free()-len(data)>=CAPS['min_free_bytes'],'disk_floor')
        path=self.root/name
        fd=os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600)
        with os.fdopen(fd,'wb') as stream:stream.write(data);stream.flush();os.fsync(stream.fileno())
        fd=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
        try:os.fsync(fd)
        finally:os.close(fd)
        self.used+=len(data)


def _get(api,path,timeout=5):
    status,value=api.request('GET',path,timeout=timeout)
    _require(status==200 and type(value) is dict,'api_record')
    return value


def _worker_busy(health):
    _require(type(health.get('model_worker_busy')) is bool,'worker_state_unavailable')
    return health['model_worker_busy']


def _drain_worker(api,clock,sleep,allowance):
    """GET-only process drain after our own accepted job; never authorizes resend."""
    until=clock()+min(5.,allowance)
    while True:
        left=until-clock()
        _require(left>0,'worker_drain_timeout')
        busy=_worker_busy(_get(api,'/api/health',min(5.,left)))
        _require(clock()<=until,'worker_drain_timeout')
        if not busy:return
        left=until-clock()
        _require(left>0,'worker_drain_timeout')
        sleep(min(.1,left))


def _idle(api):
    health=_get(api,'/api/health');storage=health['storage']
    _require(not _worker_busy(health),'app_busy')
    _require(not health['controller_error'] and not health['running_jobs'],'app_busy')
    _require(storage['writable'] and storage['reserved_bytes']==0 and storage['quota_bytes']==2*1024**3
        and storage['used_bytes']<storage['quota_bytes'] and storage['free_bytes']>=CAPS['min_free_bytes'],'storage_unavailable')
    for path in ('/api/jobs','/api/assistant/jobs'):
        jobs=_get(api,path)['jobs']
        _require(not any(j['status'] in ('queued','running') for j in jobs),'app_busy')
    return health


def _bound_job(job,command,kind,request):
    _require(type(job) is dict and _hex(job.get('id'),32) and job.get('command_id')==command
        and job.get('kind')==kind and job.get('request')==request
        and job.get('status') in (*TERMINAL,'queued','running'),'job_identity')


def _validate_result(job,m,case):
    result=job['result']
    _require(type(result) is dict and type(result.get('schema_version')) is int and result['schema_version']==1
        and result.get('kind')==job['kind'],'result_identity')
    if job['kind']=='find':
        _require(result['query']==job['request'] and result['index_id']==m['index_id']
            and result['encoder_identity']==m['encoder_identity'],'retrieval_identity')
        _require(type(result['matches']) is list and len(result['matches'])<=20,'match_count')
        members={row['id']:row for row in m['source_members']};seen=set()
        for rank,match in enumerate(result['matches'],1):
            row=members.get(match['item_id'])
            _require(row is not None and match['item_id'] not in seen and match['rank']==rank
                and match['image_sha256']==row['image_sha256'] and match['group_id']==row['group_id']
                and type(match['similarity']) in (float,int) and math.isfinite(match['similarity'])
                and -1<=match['similarity']<=1,'match_identity')
            seen.add(match['item_id'])
    else:
        _require(result['input_sha256']==case['image_sha256'] and type(result['text']) is str
            and bool(result['text'].strip()),'caption_input')
        identity=result['identity'];expected=m['description_identity']
        _require({k:v for k,v in identity.items() if k not in ('input_tokens','output_tokens')}==expected,'caption_identity')
        _require(type(identity['input_tokens']) is int and 0<identity['input_tokens']<=1536
            and type(identity['output_tokens']) is int and 0<identity['output_tokens']<=128
            and result['completion_reason'] in ('eos','length','stop','max_new_tokens'),'caption_limits')


def run_pilot(m,output,api,*,index_preflight,clock=time.monotonic,sleep=time.sleep,disk_free=None):
    """Trusted Python injection for generated tests; public CLI has no fake flags."""
    validate_manifest(m);output=Path(output)
    _require(output.is_absolute() and not output.exists() and not output.is_symlink(),'existing_output')
    _require(output.parent.is_dir() and not output.parent.is_symlink(),'output_parent')
    disk_free=disk_free or (lambda:shutil.disk_usage(output.parent).free)
    start=clock();index_preflight();_idle(api)
    ready=_get(api,'/api/assistant/readiness')
    _require(ready['find']['available'] and ready['describe']['available']
        and ready['describe']['runtime_verified'],'runtime_unaccepted')
    _require(disk_free()>=CAPS['min_free_bytes']+CAPS['output_bytes'],'disk_floor')
    prior=_get(api,'/api/assistant/jobs')['jobs']
    _require(not any(j.get('command_id','').startswith(m['run_id']+'_') for j in prior),'existing_run')
    _require(clock()-start<=CAPS['orchestration_seconds'],'orchestration_cap')
    writer=EvidenceWriter(output,getattr(api,'secrets',()),disk_free)
    writer.write('manifest.json',m)
    durations={'find':0.,'describe':0.};attempted={'find':0,'describe':0};records=[];reason=None
    tasks=[('find',q['query_id'],dict(collection_id='source',query_text=q['query_text']),None) for q in m['queries']]
    tasks += [('describe',c['case_id'],{'item_id':c['item_id']},c) for c in m['caption_cases']]
    for kind,key,request,case in tasks:
        job=None;owned_id=None;command=m['run_id']+'_'+kind+'_'+key;began=None;saved=False
        try:
            if records and records[-1]['status']=='completed':
                elapsed=clock()-start
                allowance=min(CAPS['orchestration_seconds']-elapsed+sum(durations.values()),2520-elapsed)
                _drain_worker(api,clock,sleep,allowance)
            _idle(api)
            if kind=='find':index_preflight()
            _require(disk_free()>=CAPS['min_free_bytes']+1024**2,'disk_floor')
            _require(clock()-start-sum(durations.values())<=CAPS['orchestration_seconds'],'orchestration_cap')
            began=clock()
            def remaining():
                elapsed=clock()-began
                phase=CAPS['retrieval_seconds']-durations['find'] if kind=='find' else CAPS['caption_seconds']
                model=CAPS['model_seconds']-sum(durations.values())
                return min(phase-elapsed,model-elapsed,2520-(clock()-start))
            _require(remaining()>0,'deadline_exceeded')
            writer.write('commands/'+kind+'_'+key+'.json',dict(command_id=command,kind=kind,request=request))
            body=dict(command_id=command,**request)
            attempted[kind]+=1
            try:
                status,job=api.request('POST','/api/assistant/'+kind,body,timeout=remaining())
                _require(status==201,'submit_refused')
            except TransportError:
                # The app may have committed. GET reconciliation only, never resend.
                until=clock()+min(10,remaining())
                while True:
                    found=[j for j in _get(api,'/api/assistant/jobs',max(.05,remaining()))['jobs'] if j.get('command_id')==command]
                    _require(len(found)<=1,'command_conflict')
                    if found:job=found[0];break
                    _require(clock()<until,'submission_unresolved');sleep(min(.5,until-clock()))
            while True:
                _bound_job(job,command,kind,request)
                _require(owned_id is None or job['id']==owned_id,'job_identity')
                owned_id=job['id']
                _require(remaining()>0,'deadline_exceeded')
                _require(job['phase']!='indexing','hidden_indexing')
                if job['status'] in TERMINAL:break
                sleep(min(.5,remaining()))
                job=_get(api,'/api/assistant/jobs/'+job['id'],max(.05,remaining()))
            if job['status']=='completed':_validate_result(job,m,case)
            raw=dict(command_id=command,job=job,accepted=job['status']=='completed',end_to_end_seconds=clock()-began,
                unavailable_instrumentation=dict(UNAVAILABLE))
            writer.write('raw/'+kind+'_'+key+'.json',raw);saved=True
            records.append(dict(kind=kind,case_or_query_id=key,command_id=command,status=job['status']))
            if job['status']!='completed':raise PilotError('execution_failure')
        except Exception as exc:
            reason=str(exc) if isinstance(exc,PilotError) else 'runner_failure'
            if owned_id is not None and job is not None and job.get('status') in ('running','queued'):
                try:
                    _,cancelled=api.request('POST','/api/assistant/jobs/'+owned_id+'/cancel',{},timeout=5)
                    job=cancelled
                except Exception:reason=reason+'_cancel_unconfirmed'
            if not saved:
                try:writer.write('raw/'+kind+'_'+key+'.json',dict(command_id=command,job=job,accepted=False,error=reason,
                    end_to_end_seconds=0 if began is None else clock()-began,unavailable_instrumentation=dict(UNAVAILABLE)))
                except Exception:pass
        if began is not None:durations[kind]+=clock()-began
        if reason:break
    summary=dict(schema_version=1,run_id=m['run_id'],status='stopped' if reason else 'completed',reason=reason,
        records=records,completed_requests=sum(r['status']=='completed' for r in records),
        attempted_find=attempted['find'],attempted_describe=attempted['describe'],
        find_seconds=durations['find'],caption_seconds=durations['describe'],elapsed_seconds=clock()-start,
        orchestration_seconds=max(0,clock()-start-sum(durations.values())),limitations=[
            'Observed end-to-end app jobs include admission and cold model load.',
            'Missing instrumentation is unverified; no quality judgment is produced by this runner.'])
    writer.write('summary.json',summary)
    return summary


def main(argv=None):
    parser=argparse.ArgumentParser(description='Run the approved finite local app quality pilot; fresh output only.')
    for name in ('workspace','manifest','output'):parser.add_argument('--'+name,type=Path,required=True)
    args=parser.parse_args(argv)
    try:
        from leaflab.storage.files import read_bytes,safe_path
        workspace=safe_path(args.workspace);output=safe_path(args.output)
        m=validate_manifest(_json(read_bytes(safe_path(args.manifest),4*1024**2)))
        api=LocalAPI(workspace)
        result=run_pilot(m,output,api,index_preflight=lambda:index_preflight(workspace,m))
        print('Pilot '+result['status']+'. Raw evidence retained; no quality score inferred.')
        return 0 if result['status']=='completed' else 2
    except Exception:
        print('Pilot refused or interrupted. Preserve existing evidence; no automatic retry.',file=sys.stderr)
        return 2


if __name__=='__main__':raise SystemExit(main())
