"""Explicit one-shot engineering smoke; never collected as a scientific test."""
import hashlib
import http.client
import json
from pathlib import Path
import statistics
import subprocess
import tempfile
import threading
import time

from leaflab.storage import Store
from leaflab.app.server import make_server

ROOT=Path('/Users/virayatta/Atlas/projects/vlm_vs_specialized_image_classification')
SOURCE=ROOT/'outputs/rental/tomato_image_pair_20260917/data/prepared_image_pair_v2/images/59eae75ba764ee26ec2deefb54a6162459c2a1a1d56581f7f074732fede47d20.jpg'
SHA='3682b3a946609ae9279c502b30ba7ee3571a0d1f6ccd1e94fe0855158a7a6954'
RECEIPT=ROOT/'outputs/research_notes/2026-09-29_leaflab_v1_source_smoke.json'


if __name__=='__main__':
    if RECEIPT.exists():raise SystemExit('Smoke already recorded; do not repeat model calls.')
    data=SOURCE.read_bytes()
    if hashlib.sha256(data).hexdigest()!=SHA:raise SystemExit('Admitted source identity mismatch.')
    workspace=Path(tempfile.mkdtemp(prefix='leaflab-v1-source-smoke-')).resolve()/'workspace'
    store=Store(workspace)
    case=store.create_case('Engineering source-only CPU smoke; not accuracy evidence')
    image=store.import_image(case['id'],data)
    server=make_server(store,ROOT)
    server.controller.start()
    thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
    job=server.controller.jobs.enqueue('one-shot-source-smoke',case['id'],[image['id']],['compact','dino'])
    started=time.monotonic();latencies=[];peak_rss_kib=0;result={}
    try:
        while time.monotonic()-started<180:
            current=server.controller.jobs.get(job['id'])
            connection=http.client.HTTPConnection('127.0.0.1',server.server_port,timeout=3)
            request_start=time.monotonic()
            connection.request('GET','/api/health',headers={'Cookie':f'leaflab_session_{server.server_port}={server.cookie_token}'})
            response=connection.getresponse();response.read();connection.close()
            assert response.status==200
            latencies.append(time.monotonic()-request_start)
            worker=server.controller._process
            if worker is not None and worker.pid:
                rss=subprocess.run(['ps','-o','rss=','-p',str(worker.pid)],capture_output=True,text=True).stdout.strip()
                if rss.isdigit():peak_rss_kib=max(peak_rss_kib,int(rss))
            if current['status'] not in ('queued','running'):break
            time.sleep(.2)
        else:raise RuntimeError('Bounded source smoke exceeded 180 seconds.')
        records=store.get_case(case['id'])['runs']
        assert current['status']=='completed' and len(records)==2
        assert {r['result']['model'] for r in records}=={'compact','dino'}
        assert all(r['result']['status']=='success' and r['result']['image_sha256']==SHA for r in records)
        result={'verified':True,'purpose':'Engineering CPU application smoke, not accuracy or a new scientific outcome',
            'input_partition':'previously admitted source_train leaf; excluded/target images not used',
            'image_sha256':SHA,'workspace':str(workspace),'job_id':job['id'],'status':current['status'],
            'models':[dict(model=r['result']['model'],status=r['result']['status'],identity=r['result']['identity']) for r in records],
            'elapsed_seconds':time.monotonic()-started,'health_requests':len(latencies),
            'health_median_seconds':statistics.median(latencies),'health_max_seconds':max(latencies),
            'sampled_worker_peak_rss_kib':peak_rss_kib,'memory_is_sampled_not_absolute_peak':True}
    finally:
        server.shutdown();thread.join(timeout=5);server.controller.shutdown();server.server_close()
    result['worker_closed']=server.controller._process is None
    with RECEIPT.open('x') as output:json.dump(result,output,indent=2);output.write('\n')
    print(json.dumps({k:v for k,v in result.items() if k not in ('models','workspace')}),flush=True)
