"""Fresh finite queue and six-final provenance seal; never loads model tensors."""
import hashlib
import json
import math
import os
from pathlib import Path
import stat
import fcntl
import platform
import sys
import time

from experiments.leaf_refinement.assets import digest,json_bytes,local_path,read_bytes,read_json,valid_sha,write_new
from experiments.leaf_refinement.runtime import PREPROCESS_IDENTITY
from . import protocol

REPOSITORY=Path(__file__).resolve().parents[2]
PAIR_FIELDS=('initialization_sha256','batch_schedule_sha256','anchor_sha256','frozen_prefix_sha256','trainable_encoder_names')


def load_inputs(config):
    from .admission import load_inputs as load
    return load(config)


def trainer_code_hashes():
    from .train import code_hashes as code
    return code()


def code_names():
    from experiments.leaf_adaptation_rental.backup import PRODUCER_NAMES
    paths=set(PRODUCER_NAMES)
    paths.update(f'experiments/leaf_dino_followup/{name}.py' for name in
        ('__init__','protocol','evaluate','admission','bundle','train','cpu','profile','campaign','runner','operator','export','backup'))
    paths.update(f'experiments/leaf_adaptation_rental/{name}.py' for name in
                 ('__init__','operator','profile','bundle','backup'))
    paths.add('experiments/leaf_reference/evaluate.py')
    return frozenset(paths)


def code_hashes():
    return {name:hashlib.sha256(read_bytes(REPOSITORY/name)).hexdigest() for name in sorted(code_names())}


def validate_admission(admission):
    from experiments.leaf_refinement.assets import SOURCE_REVISION,ENCODER_SHA256,ENCODER_BYTES
    expected=dict(schema_version=1,architecture='dinov2_vits14',source_revision=SOURCE_REVISION,
                  weights_sha256=ENCODER_SHA256,weights_bytes=ENCODER_BYTES,license='Apache-2.0')
    if type(admission) is not dict or any(json_bytes(admission.get(k))!=json_bytes(v) for k,v in expected.items()) or type(admission.get('source_files')) is not dict:
        raise ValueError('pinned original encoder admission required')
    return encoder_identity(admission)


def preflight(config_path,config_sha256,*,now=None):
    from .runner import load_config
    config=load_config(config_path,config_sha256,now=time.time() if now is None else now)
    producers=code_hashes()
    if digest(producers)!=config['producer_sha256']:raise ValueError('producer closure changed')
    admitted=load_inputs(config)
    encoder=validate_admission(read_json(config['admission_path']))
    if not local_path(config['image_root']).is_dir():raise ValueError('existing image root required')
    return dict(admitted,config=config,config_path=str(local_path(config_path)),config_sha256=config_sha256,
        producers=producers,trainer_hashes=trainer_code_hashes(),encoder_identity=encoder,
        preprocess_identity=PREPROCESS_IDENTITY)


def check_unchanged(context,now):
    if preflight(context['config_path'],context['config_sha256'],now=now)!=context:
        raise ValueError('campaign inputs changed')


def file_info(path,*,maximum=512*2**20):
    """Bounded streaming hash of the exact regular descriptor, never deserialize."""
    path=local_path(path)
    try:
        fd=os.open(path,os.O_RDONLY|os.O_CLOEXEC|os.O_NOFOLLOW)
        with os.fdopen(fd,'rb') as stream:
            before=os.fstat(stream.fileno())
            if not stat.S_ISREG(before.st_mode) or not 0<=before.st_size<=maximum:
                raise ValueError('bounded regular artifact required')
            hasher=hashlib.sha256();count=0
            while chunk:=stream.read(2**20):
                count+=len(chunk)
                if count>maximum:raise ValueError('artifact exceeds bound')
                hasher.update(chunk)
            after=os.fstat(stream.fileno())
        identity=lambda s:(s.st_dev,s.st_ino,s.st_mode,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
        if count!=before.st_size or identity(before)!=identity(after) or identity(before)!=identity(path.stat(follow_symlinks=False)):
            raise ValueError('artifact changed while hashing')
        return hasher.hexdigest(),count
    except OSError as exc:raise ValueError('artifact missing or unsafe') from exc


def file_sha(path):
    return file_info(path)[0]


def publish(path,value):
    write_new(path,json_bytes(value)+b'\n')


def encoder_identity(admission):
    value={k:admission[k] for k in ('schema_version','architecture','source_revision','source_files',
                                  'weights_sha256','weights_bytes','license')}
    value['implementation']='author_vit_small_cpu_sdpa_v1'
    return value


def validate_fit(receipt,job,context,hashes,sizes):
    """Pure receipt equations reused by live sealing and streamed backup."""
    protocol.validate_job(job);protocol.validate_authority(context['authority'])
    if job['stage'] not in ('fold','final'):raise ValueError('fit stage required')
    rows=sorted(context['authority']['records'],key=lambda r:r['image_id'])
    fitting=[r for r in rows if job['stage']=='final' or r['fold']!=job['fold']]
    held=[] if job['stage']=='final' else [r for r in rows if r['fold']==job['fold']]
    expected=dict(schema_version=1,method='leaf_dino_followup_v1',job_id=job['id'],stage=job['stage'],
        arm=job['arm'],base_seed=job['base_seed'],actual_seed=job['actual_seed'],fold=job['fold'],
        epochs=50,optimizer_steps=50*math.ceil(len(fitting)/12),labels=list(protocol.LABELS),
        engineering=context['authority']['synthetic'],recipe=protocol.RECIPE,authority_sha256=digest(context['authority']),
        fit_image_ids=[r['image_id'] for r in fitting],held_image_ids=[r['image_id'] for r in held],
        fit_items_sha256=digest([{k:r[k] for k in protocol.FIELDS} for r in fitting]),
        held_items_sha256=digest([{k:r[k] for k in protocol.FIELDS} for r in held]),
        encoder_identity=context['encoder_identity'],admission_sha256=context['config']['admission_sha256'],
        preprocess_identity=PREPROCESS_IDENTITY,producer_sha256=context['trainer_hashes'],
        device=context['config']['device'],complete=True)
    extra=set(PAIR_FIELDS)|{'training_losses','outputs','adapted_bytes'}
    if type(receipt) is not dict or set(receipt)!=set(expected)|extra or any(
            json_bytes(receipt[k])!=json_bytes(v) for k,v in expected.items()):
        raise ValueError('fit receipt authority/stage/seed/producer conflict')
    names=receipt['trainable_encoder_names']
    if type(names) is not list or not names or any(type(n) is not str or not n.startswith(
        ('blocks.8.','blocks.9.','blocks.10.','blocks.11.','norm.')) for n in names) or len(set(names))!=len(names):
        raise ValueError('trainable encoder scope conflict')
    for key in PAIR_FIELDS[:-1]:
        if not valid_sha(receipt[key]):raise ValueError('training identity required')
    losses=receipt['training_losses']
    if type(losses) is not list or len(losses)!=50 or any(type(x) not in (int,float) or not math.isfinite(x) or x<0 for x in losses):
        raise ValueError('finite terminal training losses required')
    required={'adapted.pt','admission.json'}|({'held_predictions.jsonl'} if job['stage']=='fold' else set())
    if type(receipt['outputs']) is not dict or set(receipt['outputs'])!=required or set(hashes)!=required:
        raise ValueError('exact stage-specific outputs required')
    if any(not valid_sha(sha) or hashes[name]!=sha for name,sha in receipt['outputs'].items()):
        raise ValueError('fit artifact digest conflict')
    if hashes['admission.json']!=context['config']['admission_sha256'] or type(receipt['adapted_bytes']) is not int or receipt['adapted_bytes']!=sizes['adapted.pt']:
        raise ValueError('original admission/state size conflict')
    return receipt


def validate_fit_directory(directory,job,context):
    names={'adapted.pt','admission.json'}|({'held_predictions.jsonl'} if job['stage']=='fold' else set())
    infos={name:file_info(directory/name) for name in names}
    receipt=validate_fit(read_json(directory/'receipt.json'),job,context,
                         {n:v[0] for n,v in infos.items()},{n:v[1] for n,v in infos.items()})
    rows=[]
    if job['stage']=='fold':
        rows=[json.loads(line) for line in read_bytes(directory/'held_predictions.jsonl').splitlines()]
        protocol.validate_source_rows(rows,context['authority'],arm=job['arm'],base_seed=job['base_seed'],fold=job['fold'])
    return receipt,rows


def _checked_finals(final_root,context):
    result={};receipts={}
    for job in (j for j in protocol.jobs() if j['stage']=='final'):
        directory=final_root/job['id'];receipt,_=validate_fit_directory(directory,job,context)
        if job['arm']=='R':
            other=receipts[f"final-{job['base_seed']}-B"]
            if any(receipt[k]!=other[k] for k in PAIR_FIELDS):raise ValueError('paired final initialization/schedule conflict')
        receipts[job['id']]=receipt
        result[job['id']]=dict(receipt_sha256=file_sha(directory/'receipt.json'),outputs=receipt['outputs'])
    return result


def _seal(context,finals):
    return dict(schema_version=1,kind='leaf_dino_followup_final_seal',config_sha256=context['config_sha256'],
        authority_sha256=digest(context['authority']),comparison_sha256=digest(context['comparison']),
        producer_sha256=context['config']['producer_sha256'],finals=finals)


def publish_final_seal(root,context):
    value=_seal(context,_checked_finals(root/'jobs',context))
    publish(root/'final_seal.json',value)
    return value


def authenticate_final_seal(seal_path,final_root,authority,comparison,*,config_sha256=None):
    final_root=local_path(final_root);seal_path=local_path(seal_path);root=final_root.parent
    if seal_path!=root/'final_seal.json':raise ValueError('seal must belong to exact final root')
    seal=read_json(seal_path);actual_config_sha=file_sha(root/'inputs/config.json')
    if type(seal) is not dict or actual_config_sha!=seal.get('config_sha256') or (config_sha256 is not None and config_sha256!=actual_config_sha):
        raise ValueError('sealed config identity conflict')
    config=read_json(root/'inputs/config.json')
    if file_sha(root/'inputs/admission.json')!=config['admission_sha256'] or digest(code_hashes())!=config['producer_sha256']:
        raise ValueError('sealed admission/producer identity conflict')
    admitted=load_inputs(config)
    if admitted['authority']!=authority or admitted['comparison']!=comparison:
        raise ValueError('sealed source/comparison authority conflict')
    context=dict(config=config,config_sha256=actual_config_sha,authority=authority,comparison=comparison,
        encoder_identity=encoder_identity(read_json(root/'inputs/admission.json')),trainer_hashes=trainer_code_hashes())
    if seal!=_seal(context,_checked_finals(final_root,context)):
        raise ValueError('six-final seal identity or artifact conflict')
    return seal


def provenance_names(producers):
    from .admission import input_names
    return ({'inputs/config.json','inputs/admission.json','inputs/prepared.json','inputs/producers.json',
             'inputs/environment.json','inputs/profile.json','campaign.json'}
            | {'inputs/retained/'+n for n in input_names()} | {'producer/'+n for n in producers})


def selected_names(producers):
    names=provenance_names(producers)|{'final_seal.json','cpu.json','evaluation.json'}
    for job in protocol.jobs():
        leaves=('receipt.json','predictions.jsonl') if job['stage']=='predict' else (
            ('receipt.json','adapted.pt','admission.json','held_predictions.jsonl') if job['stage']=='fold'
            else ('receipt.json','adapted.pt','admission.json'))
        names.update('jobs/'+job['id']+'/'+n for n in leaves)
    return names


def campaign_identity(context,profile_sha):
    return dict(schema_version=1,config_sha256=context['config_sha256'],
        authority_sha256=digest(context['authority']),comparison_sha256=digest(context['comparison']),
        producer_sha256=context['config']['producer_sha256'],profile_sha256=profile_sha,
        engineering=context['authority']['synthetic'],resource=context['config']['resource'],automatic_promotion=False)


def save_provenance(root,context,profile_path,profile_sha):
    pins={}
    def save(name,raw,expected=None):
        sha=hashlib.sha256(raw).hexdigest()
        if expected is not None and sha!=expected:raise ValueError('original provenance changed before preservation')
        path=root/name;path.parent.mkdir(parents=True,exist_ok=True);write_new(path,raw);pins[name]=sha
    def record(name,value):save(name,json_bytes(value)+b'\n')
    save('inputs/config.json',read_bytes(context['config_path']),context['config_sha256'])
    save('inputs/admission.json',read_bytes(context['config']['admission_path']),context['config']['admission_sha256'])
    save('inputs/profile.json',read_bytes(profile_path),profile_sha)
    record('inputs/prepared.json',{k:v for k,v in load_inputs(context['config']).items() if k!='input_paths'})
    record('inputs/producers.json',context['producers'])
    import importlib.metadata
    versions={}
    for name in ('torch','torchvision','numpy','Pillow','einops','xformers'):
        try:versions[name]=importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:versions[name]=None
    record('inputs/environment.json',dict(python=sys.version,implementation=platform.python_implementation(),
        platform=platform.platform(),packages=versions,hardware_feasibility_measured=False))
    for name,pin in context['input_pins'].items():
        save('inputs/retained/'+name,read_bytes(context['input_paths'][name]),pin)
    for name,pin in context['producers'].items():save('producer/'+name,read_bytes(REPOSITORY/name),pin)
    record('campaign.json',campaign_identity(context,profile_sha))
    return pins


def decode(raw):
    from experiments.leaf_adaptation_rental.backup import _json
    return _json(raw)


def validate_provenance(data,hashes,pins,config_sha):
    """Reconstruct original authority from portable bytes, never old host paths."""
    from .admission import input_names,validate_input_members
    from .runner import validate_config
    from .profile import validate_profile
    if type(pins) is not dict or any(not valid_sha(s) or hashes.get(n)!=s for n,s in pins.items()) or hashes.get('inputs/config.json')!=config_sha:
        raise ValueError('preserved provenance identity conflict')
    config=decode(data['inputs/config.json']);producers=decode(data['inputs/producers.json'])
    validate_config(config,now=config['resource']['started_at'])
    if (hashes['inputs/config.json']!=config_sha or config['execution_authorized'] is not True
            or type(producers) is not dict or set(producers)!=code_names() or digest(producers)!=config['producer_sha256']):
        raise ValueError('preserved configuration/producer provenance conflict')
    admitted=validate_input_members(config,{n:data['inputs/retained/'+n] for n in input_names()})
    from experiments.leaf_adaptation_rental.backup import TRAINER_NAMES
    trainer_names=TRAINER_NAMES|{f'experiments/leaf_dino_followup/{n}.py' for n in ('__init__','protocol','train')}
    context=dict(admitted,config=config,config_sha256=config_sha,producers=producers,
        trainer_hashes={n:producers[n] for n in trainer_names},
        encoder_identity=validate_admission(decode(data['inputs/admission.json'])),preprocess_identity=PREPROCESS_IDENTITY)
    expected={'inputs/config.json':config_sha,'inputs/admission.json':config['admission_sha256'],
        'inputs/prepared.json':hashlib.sha256(json_bytes(admitted)+b'\n').hexdigest(),
        'inputs/producers.json':hashlib.sha256(json_bytes(producers)+b'\n').hexdigest(),
        'inputs/environment.json':pins.get('inputs/environment.json'),
        'inputs/profile.json':pins.get('inputs/profile.json')}
    expected.update({'inputs/retained/'+n:p for n,p in admitted['input_pins'].items()})
    expected.update({'producer/'+n:p for n,p in producers.items()})
    expected['campaign.json']=hashlib.sha256(json_bytes(campaign_identity(context,expected['inputs/profile.json']))+b'\n').hexdigest()
    if set(pins)!=provenance_names(producers) or pins!=expected or any(not valid_sha(s) or hashes[n]!=s for n,s in expected.items()):
        raise ValueError('captured provenance conflicts with original pins')
    env=decode(data['inputs/environment.json'])
    if (type(env) is not dict or any(type(env.get(k)) is not str or not env[k] for k in ('python','implementation','platform'))
            or type(env.get('packages')) is not dict or env.get('hardware_feasibility_measured') is not False):
        raise ValueError('captured environment schema conflict')
    profile=decode(data['inputs/profile.json'])
    validate_profile(profile,context,now=profile['completed_at'],admission_bytes=data['inputs/admission.json'])
    return context


def validate_prediction(receipt,rows,job,context,seal,sha):
    mapping=protocol.validate_comparison_rows(rows,context['comparison'],arm=job['arm'],base_seed=job['base_seed'])
    final=f"final-{job['base_seed']}-{job['arm']}";identity=seal['finals'][final]
    expected=dict(schema_version=1,method='leaf_dino_followup_v1',stage='predict',job_id=job['id'],
        arm=job['arm'],base_seed=job['base_seed'],actual_seed=job['actual_seed'],fold=None,complete=True,
        engineering=context['authority']['synthetic'],labels=list(protocol.LABELS),authority_sha256=digest(context['authority']),
        comparison_sha256=digest(context['comparison']),final_seal_sha256=digest(seal),final_job_id=final,
        fit_receipt_sha256=identity['receipt_sha256'],checkpoint_sha256=identity['outputs']['adapted.pt'],
        prediction_image_ids=sorted(mapping),n_predictions=len(mapping),producer_sha256=context['trainer_hashes'],
        device=context['config']['device'],outputs={'predictions.jsonl':sha})
    if json_bytes(receipt)!=json_bytes(expected):raise ValueError('prediction receipt/seal identity conflict')
    return rows


def validate_cpu(receipt,context,fit,fit_hashes,fit_sizes):
    from .cpu import select_panel,_summary
    panel=select_panel(context['authority'])
    expected=dict(schema_version=1,kind='leaf_dino_followup_cpu',complete=True,engineering=True,
        accuracy_measured=False,automatic_promotion=False,source_authority_sha256=digest(context['authority']),
        panel_image_ids=[r['image_id'] for r in panel],panel_sha256=digest(panel),
        selection='two minimum sorted image IDs per source/class fitting cell',job_id='final-20260926-R',
        checkpoint_sha256=fit_hashes['adapted.pt'],checkpoint_bytes=fit_sizes['adapted.pt'],
        fit_receipt_sha256=digest(fit),cpu_code_sha256=context['producers']['experiments/leaf_dino_followup/cpu.py'],
        warmup_calls=12,timed_passes=2)
    extra={'parameter_count','cold_restore_seconds','end_to_end_ms','model_only_ms','peak_process_rss_bytes','environment','limits'}
    if type(receipt) is not dict or set(receipt)!=set(expected)|extra or any(json_bytes(receipt[k])!=json_bytes(v) for k,v in expected.items()):
        raise ValueError('CPU panel/checkpoint identity conflict')
    for k in ('parameter_count','peak_process_rss_bytes'):
        if type(receipt[k]) is not int or receipt[k]<=0:raise ValueError('positive CPU engineering observation required')
    x=receipt['cold_restore_seconds']
    if type(x) not in (int,float) or not math.isfinite(x) or x<0:raise ValueError('finite restore time required')
    for key in ('end_to_end_ms','model_only_ms'):
        values=receipt[key].get('raw')
        if type(values) is not list or len(values)!=24 or any(type(x) not in (int,float) or not math.isfinite(x) or x<0 for x in values):raise ValueError('24 finite CPU timings required')
        if json_bytes(receipt[key])!=json_bytes(_summary(values)):raise ValueError('CPU timing summary conflict')
    env=receipt['environment']
    if type(env) is not dict or env.get('cpu_threads')!=2 or env.get('device')!='cpu' or env.get('dtype')!='float32' or any(type(env.get(k)) is not str or not env[k] for k in ('python','torch','platform','machine','processor')):
        raise ValueError('CPU environment required')
    if type(receipt['limits']) is not str or not receipt['limits']:raise ValueError('CPU limitations required')


def reconstruct_results(data,hashes,sizes,context,*,include_cpu=True):
    """Same equations for live completion and streamed archive verification."""
    source={k:list(v) for k,v in context['history']['streams'].items()};comparison={};receipts={};finals={}
    for job in protocol.jobs():
        if job['stage']=='predict':continue
        prefix='jobs/'+job['id']+'/'
        names=['adapted.pt','admission.json']+(['held_predictions.jsonl'] if job['stage']=='fold' else [])
        r=validate_fit(decode(data[prefix+'receipt.json']),job,context,{n:hashes[prefix+n] for n in names},{n:sizes[prefix+n] for n in names})
        receipts[job['id']]=r
        if job['arm']=='R' and any(r[k]!=receipts[job['id'][:-1]+'B'][k] for k in PAIR_FIELDS):raise ValueError('paired training conflict')
        if job['stage']=='final':finals[job['id']]={'receipt_sha256':hashes[prefix+'receipt.json'],'outputs':r['outputs']}
        else:
            rows=[decode(line) for line in data[prefix+'held_predictions.jsonl'].splitlines()]
            protocol.validate_source_rows(rows,context['authority'],arm=job['arm'],base_seed=job['base_seed'],fold=job['fold'])
            source.setdefault(f"{job['arm']}-{job['base_seed']}",[]).extend(rows)
    seal=_seal(context,finals)
    if json_bytes(decode(data['final_seal.json']))!=json_bytes(seal):raise ValueError('six-final seal conflict')
    for job in protocol.jobs():
        if job['stage']!='predict':continue
        prefix='jobs/'+job['id']+'/'
        rows=[decode(line) for line in data[prefix+'predictions.jsonl'].splitlines()]
        validate_prediction(decode(data[prefix+'receipt.json']),rows,job,context,seal,hashes[prefix+'predictions.jsonl'])
        comparison[f"{job['arm']}-{job['base_seed']}"]=rows
    if include_cpu:
        prefix='jobs/final-20260926-R/'
        validate_cpu(decode(data['cpu.json']),context,receipts['final-20260926-R'],
            {'adapted.pt':hashes[prefix+'adapted.pt']},{'adapted.pt':sizes[prefix+'adapted.pt']})
    from .evaluate import evaluate_source,evaluate_comparison
    return dict(source=evaluate_source(context['authority'],source,historical_lineage=context['history']['historical_lineage']),
                comparison=evaluate_comparison(context['comparison'],comparison))


def read_artifacts(root,names):
    infos={n:file_info(root/n) for n in names}
    data={n:read_bytes(root/n,maximum=16*2**20) for n in names if not n.endswith('/adapted.pt')}
    if any(hashlib.sha256(b).hexdigest()!=infos[n][0] for n,b in data.items()):raise ValueError('artifact changed during read')
    return data,{n:v[0] for n,v in infos.items()},{n:v[1] for n,v in infos.items()}


def validate_completed(data,hashes,sizes,complete):
    fields={'schema_version','complete','engineering','automatic_promotion','config_sha256','provenance_sha256s','outputs'}
    if (type(complete) is not dict or set(complete)!=fields or type(complete['schema_version']) is not int or complete['schema_version']!=1
            or complete['complete'] is not True or complete['automatic_promotion'] is not False or type(complete['engineering']) is not bool
            or type(complete['outputs']) is not dict or set(complete['outputs'])!=selected_names(code_names())):
        raise ValueError('closed complete selected campaign required')
    if any(not valid_sha(s) or hashes.get(n)!=s for n,s in complete['outputs'].items()):raise ValueError('completed artifact identity conflict')
    context=validate_provenance(data,hashes,complete['provenance_sha256s'],complete['config_sha256'])
    if complete['engineering'] is not context['authority']['synthetic']:raise ValueError('engineering authority conflict')
    expected=reconstruct_results(data,hashes,sizes,context)
    if json_bytes(decode(data['evaluation.json']))!=json_bytes(expected):raise ValueError('evaluation relationship conflict')
    return context


def _worker(job,directory,context):
    from .runner import supervise
    command=[sys.executable,'-B','-m','experiments.leaf_dino_followup.runner','worker-job',
        '--config',context['config_path'],'--config-sha256',context['config_sha256'],'--job',job['id'],'--execute']
    supervise(command,directory.parent/(job['id']+'.log'),context['max_seconds'])


def execute_campaign(context,*,execute=False,profile_path,profile_sha256,worker=None,cpu_worker=None,now=time.time):
    from .runner import resource_stop,supervise
    from .profile import validate_profile,remaining_seconds
    config=context['config'];resource=config['resource'];root=local_path(config['output_root'])
    if execute is not True or config['execution_authorized'] is not True:raise ValueError('explicit execution authority required')
    if (worker is not None or cpu_worker is not None) and not context['authority']['synthetic']:raise ValueError('injected workers require synthetic authority')
    check_unchanged(context,now());resource_stop(resource,now(),remaining=remaining_seconds(resource))
    if file_sha(profile_path)!=profile_sha256:raise ValueError('profile identity conflict')
    validate_profile(read_json(profile_path),context,now=now())
    try:root.mkdir(mode=0o700)
    except FileExistsError:raise ValueError('fresh output required; no retry or repair') from None
    lock=os.open(root/'.lock',os.O_RDWR|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW|os.O_CLOEXEC,0o600)
    completed=0
    from experiments.leaf_adaptation_rental.operator import _status
    def progress(state,job=None):
        _status(root,dict(state=state,current_job=job,completed_jobs=completed,total_jobs=24,
            complete=state=='complete',config_sha256=context['config_sha256'],updated_at=now()))
    try:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        progress('preserving')
        pins=save_provenance(root,context,profile_path,profile_sha256);(root/'jobs').mkdir()
        receipts={};jobs=protocol.jobs()
        for index,job in enumerate(jobs):
            check_unchanged(context,now())
            remaining=sum(resource['prediction_seconds' if j['stage']=='predict' else 'fit_seconds'] for j in jobs[index:])+resource['cpu_seconds']+resource['evaluation_seconds']
            resource_stop(resource,now(),remaining=remaining)
            data,hashes,_=read_artifacts(root,pins);validate_provenance(data,hashes,pins,context['config_sha256'])
            if index==18:publish_final_seal(root,context)
            bound=resource['prediction_seconds' if job['stage']=='predict' else 'fit_seconds'];directory=root/'jobs'/job['id']
            progress(job['stage'],job['id'])
            started=time.monotonic();(worker or _worker)(job,directory,dict(context,max_seconds=bound))
            if time.monotonic()-started>bound:raise ValueError('worker deadline exhausted')
            if job['stage']!='predict':
                r,_=validate_fit_directory(directory,job,context);receipts[job['id']]=r
                if job['arm']=='R' and any(r[k]!=receipts[job['id'][:-1]+'B'][k] for k in PAIR_FIELDS):raise ValueError('paired training conflict')
            else:
                seal=authenticate_final_seal(root/'final_seal.json',root/'jobs',context['authority'],context['comparison'])
                rows=[decode(x) for x in read_bytes(directory/'predictions.jsonl').splitlines()]
                validate_prediction(read_json(directory/'receipt.json'),rows,job,context,seal,file_sha(directory/'predictions.jsonl'))
            completed+=1;progress('between_jobs')
        check_unchanged(context,now());resource_stop(resource,now(),remaining=resource['cpu_seconds']+resource['evaluation_seconds'])
        progress('cpu')
        started=time.monotonic()
        if cpu_worker is not None:cpu_worker(context,root/'cpu.json')
        else:supervise([sys.executable,'-B','-m','experiments.leaf_dino_followup.runner','worker-cpu',
            '--config',context['config_path'],'--config-sha256',context['config_sha256'],'--execute'],root/'cpu.log',resource['cpu_seconds'])
        if time.monotonic()-started>resource['cpu_seconds']:raise ValueError('CPU deadline exhausted')
        resource_stop(resource,now(),remaining=resource['evaluation_seconds'])
        progress('evaluation')
        if worker is not None:
            names=selected_names(context['producers'])-{'evaluation.json'};data,hashes,sizes=read_artifacts(root,names)
            started=time.monotonic();publish(root/'evaluation.json',reconstruct_results(data,hashes,sizes,context))
            if time.monotonic()-started>resource['evaluation_seconds']:raise ValueError('evaluation deadline exhausted')
        else:supervise([sys.executable,'-B','-m','experiments.leaf_dino_followup.runner','worker-evaluate',
            '--config',context['config_path'],'--config-sha256',context['config_sha256'],'--execute'],root/'evaluation.log',resource['evaluation_seconds'])
        check_unchanged(context,now());resource_stop(resource,now())
        data,hashes,sizes=read_artifacts(root,selected_names(context['producers']))
        complete=dict(schema_version=1,complete=True,engineering=context['authority']['synthetic'],automatic_promotion=False,
            config_sha256=context['config_sha256'],provenance_sha256s=pins,outputs=hashes)
        validate_completed(data,hashes,sizes,complete);resource_stop(resource,now())
        publish(root/'complete.json',complete);progress('complete');return complete
    except Exception:
        progress('failed')
        publish(root/'failed.json',dict(complete=False,automatic_retry=False,reason='validation_or_execution_failed'))
        raise
    finally:os.close(lock)
