import copy
import hashlib
import json

from experiments.leaf_dino_followup import campaign, protocol
from experiments.leaf_refinement.assets import digest, json_bytes


def put(path, value):
    path.parent.mkdir(parents=True,exist_ok=True)
    raw=value if type(value) is bytes else json_bytes(value)
    path.write_bytes(raw)
    return hashlib.sha256(raw).hexdigest()


def prepared(tmp_path):
    from experiments.leaf_refinement.evaluate import prepare_incumbent
    from experiments.leaf_refinement.assets import SOURCE_REVISION, ENCODER_SHA256, ENCODER_BYTES
    from .campaign import source as make_source
    a=make_source()
    records=sorted(a['records'],key=lambda r:r['image_id'])
    raw={'inputs/source.json':json_bytes(dict(schema_version=1,synthetic=True,
        labels=a['labels'],items=[{k:v for k,v in r.items() if k!='fold'} for r in records]))}
    for fold in range(3):
        prefix=f'results/cross_source/fold-{fold}/'
        rows=[dict(r,arm='cross_source',synthetic=True,labels=a['labels'],status='valid',
            predicted_label=r['label_id'],probabilities=[float(x==r['label_id']) for x in a['labels']])
            for r in records if r['fold']==fold]
        raw[prefix+'held_predictions.jsonl']=b''.join(json_bytes(r)+b'\n' for r in rows)
        raw[prefix+'receipt.json']=json_bytes(dict(complete=True,arm='cross_source',fold=fold,
            source_manifest_sha256=hashlib.sha256(raw['inputs/source.json']).hexdigest(),
            config={'seed':20260926},model_seed=20260926+fold,held_image_ids=[r['image_id'] for r in rows],
            fit_image_ids=[r['image_id'] for r in records if r['fold']!=fold],code_sha256s={'fixture.py':'a'*64},
            outputs={'held_predictions.jsonl':hashlib.sha256(raw[prefix+'held_predictions.jsonl']).hexdigest()}))
    inventory={n:put(tmp_path/'source'/n,b) for n,b in raw.items()}
    a=prepare_incumbent(raw,expected_member_hashes=inventory)['authority']
    from .protocol import historical_fixture, streams_fixture
    members,pins=historical_fixture(a,streams_fixture(a))
    for n,b in members.items():put(tmp_path/'history'/n,b)
    comparison=[]
    for source,split in (('plantseg','test'),('plantcity','external'),('imtiaz','external')):
        for label in protocol.LABELS:
            key=f'comparison-{source}-{label}'
            comparison.append(dict(image_id=key,dataset_id=source,label_id=label,group_id=key,
                image_sha256=digest(key),image_path=key+'.png',eligibility='leaf',split=split))
    target=dict(schema_version=1,synthetic=True,labels=list(protocol.LABELS),items=comparison,
        image_root='not-read',input_kind='whole_image',workflow='automatic_leaf_whole_image_v1',
        source_cohort_sha256='a'*64,admission={})
    admission=dict(schema_version=1,architecture='dinov2_vits14',source_revision=SOURCE_REVISION,
        source_files={},weights_sha256=ENCODER_SHA256,weights_bytes=ENCODER_BYTES,license='Apache-2.0',
        source_root=str(tmp_path/'absent-author'),weights_path=str(tmp_path/'absent-weights'))
    from .runner import resource as make_resource
    resource=make_resource()
    resource.update(fit_seconds=1000,deadline=100000,max_campaign_seconds=99000)
    (tmp_path/'images').mkdir()
    config=dict(schema_version=1,execution_authorized=True,device='cuda',resource=resource,
        prepared_root=str(tmp_path/'source'),history_root=str(tmp_path/'history'),
        image_root=str(tmp_path/'images'),output_root=str(tmp_path/'run'),
        admission_path=str(tmp_path/'admission.json'),comparison_path=str(tmp_path/'comparison.json'),
        inventory_sha256=put(tmp_path/'source/incumbent_inventory.json',inventory),
        history_inventory_sha256=put(tmp_path/'history/history_inventory.json',pins),
        admission_sha256=put(tmp_path/'admission.json',admission),
        comparison_sha256=put(tmp_path/'comparison.json',target),producer_sha256=digest(campaign.code_hashes()))
    sha=put(tmp_path/'config.json',config)
    p=campaign.preflight(tmp_path/'config.json',sha,now=1000)
    from experiments.leaf_dino_followup import profile
    from tests.leaf_adaptation_rental._support import arm_result
    arm=arm_result()
    arms={'B':arm,'R':copy.deepcopy(arm)}
    receipt=dict(profile._identity(p),arms=arms,gpu={'name':'generated','torch':'fake','cuda':'fake'},
        python='generated',started_at=1000,completed_at=1001,elapsed_seconds=1.,batch_decode_seconds=.1,
        finite_gradients=True,estimate=profile._estimate(arms,p,.1))
    pin=put(tmp_path/'profile.json',receipt)
    return p,tmp_path/'profile.json',pin


def worker(job,directory,context):
    root=directory.parent.parent
    if job['stage']!='predict':
        from .campaign import write_fit
        write_fit(root,context,job)
        path=directory/'receipt.json';r=json.loads(path.read_bytes());r['device']='cuda';put(path,r)
        return
    seal=campaign.authenticate_final_seal(root/'final_seal.json',root/'jobs',context['authority'],context['comparison'])
    directory.mkdir()
    rows=[dict(r,arm=job['arm'],base_seed=job['base_seed'],actual_seed=job['actual_seed'],fold=None,
        labels=list(protocol.LABELS),status='valid',predicted_label=r['label_id'],
        probabilities=[float(x==r['label_id']) for x in protocol.LABELS])
        for r in sorted(context['comparison']['items'],key=lambda r:r['image_id'])]
    pin=put(directory/'predictions.jsonl',b''.join(json_bytes(r)+b'\n' for r in rows))
    final=f"final-{job['base_seed']}-{job['arm']}"
    put(directory/'receipt.json',dict(schema_version=1,method='leaf_dino_followup_v1',stage='predict',
        job_id=job['id'],arm=job['arm'],base_seed=job['base_seed'],actual_seed=job['actual_seed'],fold=None,
        complete=True,engineering=True,labels=list(protocol.LABELS),authority_sha256=digest(context['authority']),
        comparison_sha256=digest(context['comparison']),final_seal_sha256=digest(seal),final_job_id=final,
        fit_receipt_sha256=seal['finals'][final]['receipt_sha256'],checkpoint_sha256=seal['finals'][final]['outputs']['adapted.pt'],
        prediction_image_ids=[r['image_id'] for r in rows],n_predictions=len(rows),
        producer_sha256=context['trainer_hashes'],device='cuda',outputs={'predictions.jsonl':pin}))


def cpu_worker(context,output):
    from experiments.leaf_dino_followup.cpu import select_panel, _summary
    panel=select_panel(context['authority']);root=output.parent;fit=root/'jobs/final-20260926-R'
    put(output,dict(schema_version=1,kind='leaf_dino_followup_cpu',complete=True,engineering=True,
        accuracy_measured=False,automatic_promotion=False,source_authority_sha256=digest(context['authority']),
        panel_image_ids=[r['image_id'] for r in panel],panel_sha256=digest(panel),
        selection='two minimum sorted image IDs per source/class fitting cell',job_id='final-20260926-R',
        checkpoint_sha256=campaign.file_sha(fit/'adapted.pt'),checkpoint_bytes=(fit/'adapted.pt').stat().st_size,
        fit_receipt_sha256=digest(json.loads((fit/'receipt.json').read_bytes())),
        cpu_code_sha256=campaign.file_sha(campaign.REPOSITORY/'experiments/leaf_dino_followup/cpu.py'),
        parameter_count=1,cold_restore_seconds=.1,warmup_calls=12,timed_passes=2,
        end_to_end_ms=_summary([1.]*24),model_only_ms=_summary([.5]*24),peak_process_rss_bytes=1,
        environment={'python':'fake','torch':'fake','platform':'fake','machine':'fake','processor':'fake',
                     'cpu_threads':2,'device':'cpu','dtype':'float32'},limits='generated rental host CPU only'))


def run(tmp_path):
    p,path,pin=prepared(tmp_path);calls=[]
    def tracked(job,directory,c):calls.append(job);worker(job,directory,c)
    result=campaign.execute_campaign(p,execute=True,profile_path=path,profile_sha256=pin,
        worker=tracked,cpu_worker=cpu_worker,now=lambda:1002)
    return p,result,calls
