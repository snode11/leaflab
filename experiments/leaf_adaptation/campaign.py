"""Fresh-only six-fit queue. Every uncertain output requires human review."""
import fcntl
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import sys
import time

from experiments.leaf_refinement.assets import (digest, json_bytes, local_path,
    read_bytes, read_json, write_new, valid_sha, SOURCE_REVISION, ENCODER_SHA256,
    ENCODER_BYTES)
from experiments.leaf_refinement.runtime import PREPROCESS_IDENTITY
from .admission import load_prepared, MEMBERS
from .protocol import BASE_SEED, LABELS, FIELDS, RECIPE, validate_authority, validate_prediction_rows
from .runner import load_config, resource_stop, supervise

REPOSITORY = Path(__file__).resolve().parents[2]
JOBS = tuple((fold, arm) for fold in range(3) for arm in ('B','R'))


def trainer_code_hashes():
    from .train import code_hashes as training_hashes
    return training_hashes()


def file_sha(path):
    return hashlib.sha256(read_bytes(path)).hexdigest()


def code_hashes():
    """Trainer's transitive closure plus all orchestration/evaluation producers."""
    paths = set(trainer_code_hashes())
    paths.update(f'experiments/leaf_adaptation/{name}.py' for name in
                 ('__init__','protocol','admission','campaign','runner','export','evaluate'))
    return {name:file_sha(REPOSITORY/name) for name in sorted(paths)}


def preflight(config_path, config_sha256, *, now=None):
    """Authenticate small metadata/source only; never read images or weights."""
    now = time.time() if now is None else now
    config = load_config(config_path, config_sha256, now=now)
    producers = code_hashes()
    if digest(producers) != config['producer_sha256']:
        raise ValueError('producer closure changed')
    prepared = load_prepared(config['prepared_root'], config['inventory_sha256'])
    validate_authority(prepared['authority'])
    if file_sha(config['admission_path']) != config['admission_sha256']:
        raise ValueError('admission digest conflict')
    admission = read_json(config['admission_path'])
    if (admission.get('architecture') != 'dinov2_vits14'
            or admission.get('source_revision') != SOURCE_REVISION
            or admission.get('weights_sha256') != ENCODER_SHA256
            or admission.get('weights_bytes') != ENCODER_BYTES
            or admission.get('license') != 'Apache-2.0'):
        raise ValueError('pinned original encoder admission required')
    encoder = {k:admission[k] for k in ('schema_version','architecture','source_revision',
                                      'source_files','weights_sha256','weights_bytes','license')}
    encoder['implementation'] = 'author_vit_small_cpu_sdpa_v1'
    if not local_path(config['image_root']).is_dir():
        raise ValueError('existing local image root required; pixels not read by check')
    return dict(prepared, config=config, config_path=str(local_path(config_path)),
        config_sha256=config_sha256, producers=producers, trainer_hashes=trainer_code_hashes(),
        encoder_identity=encoder, preprocess_identity=PREPROCESS_IDENTITY)


def _check_unchanged(prepared, now):
    current = preflight(prepared['config_path'], prepared['config_sha256'], now=now)
    if current != prepared:
        raise ValueError('campaign inputs changed since preflight')


def _publish(path, value):
    write_new(path, json_bytes(value)+b'\n')


def validate_receipt(directory, job, context):
    """Authenticate terminal metadata and exact held bytes without loading tensors."""
    receipt = read_json(directory/'receipt.json')
    fold, arm = job
    records = context['authority']['records']
    fit = sorted((r for r in records if r['fold'] != fold), key=lambda r:r['image_id'])
    held = sorted((r for r in records if r['fold'] == fold), key=lambda r:r['image_id'])
    expected = dict(schema_version=1, method='leaf_dino_adaptation_v1', arm=arm, fold=fold,
        base_seed=BASE_SEED, actual_seed=BASE_SEED+fold, epochs=50,
        optimizer_steps=50*math.ceil(len(fit)/12), labels=list(LABELS),
        engineering=context['authority']['synthetic'], recipe=RECIPE,
        authority_sha256=digest(context['authority']),
        fit_image_ids=[r['image_id'] for r in fit], held_image_ids=[r['image_id'] for r in held],
        fit_items_sha256=digest([{k:r[k] for k in FIELDS} for r in fit]),
        held_items_sha256=digest([{k:r[k] for k in FIELDS} for r in held]),
        encoder_identity=context['encoder_identity'],
        admission_sha256=context['config']['admission_sha256'],
        preprocess_identity=context['preprocess_identity'], producer_sha256=context['trainer_hashes'],
        device=context['config']['device'], complete=True)
    if any(json_bytes(receipt.get(key)) != json_bytes(value) for key,value in expected.items()):
        raise ValueError('fit receipt identity conflict')
    for key in ('initialization_sha256','batch_schedule_sha256','anchor_sha256','frozen_prefix_sha256'):
        if not valid_sha(receipt.get(key)):
            raise ValueError('missing training identity')
    names = receipt.get('trainable_encoder_names')
    if (type(names) is not list or not names or len(names) != len(set(names))
            or any(type(n) is not str or not n.startswith(('blocks.8.','blocks.9.',
                    'blocks.10.','blocks.11.','norm.')) for n in names)):
        raise ValueError('invalid trainable encoder allowlist')
    losses = receipt.get('training_losses')
    if (type(losses) is not list or len(losses) != 50 or any(type(x) not in (int,float)
            or not math.isfinite(x) or x < 0 for x in losses)):
        raise ValueError('finite terminal training history required')
    outputs = receipt.get('outputs')
    if type(outputs) is not dict or set(outputs) != {'adapted.pt','held_predictions.jsonl'}:
        raise ValueError('exact terminal outputs required')
    for name, sha in outputs.items():
        if not valid_sha(sha) or file_sha(directory/name) != sha:
            raise ValueError('fit artifact digest conflict')
    if type(receipt.get('adapted_bytes')) is not int or receipt['adapted_bytes'] != (directory/'adapted.pt').stat().st_size:
        raise ValueError('adapted state size conflict')
    rows = [json.loads(line) for line in read_bytes(directory/'held_predictions.jsonl').splitlines()]
    validate_prediction_rows(rows, context['authority'], fold=fold)
    return receipt, rows


def _save_provenance(root, prepared):
    # Package metadata imports email/socket transitively; keep it out of check.
    import importlib.metadata
    pins={}
    def preserve(name, raw, expected=None):
        actual=hashlib.sha256(raw).hexdigest()
        if expected is not None and actual != expected:
            raise ValueError('original provenance changed before preservation')
        target=root/name; target.parent.mkdir(parents=True,exist_ok=True)
        write_new(target,raw)
        pins[name]=actual
    def record(name,value):
        preserve(name,json_bytes(value)+b'\n')
    config=prepared['config']
    record('inputs/prepared.json', {k:prepared[k] for k in ('authority','incumbent','incumbent_identity')})
    preserve('inputs/config.json',read_bytes(prepared['config_path']),prepared['config_sha256'])
    preserve('inputs/admission.json',read_bytes(config['admission_path']),config['admission_sha256'])
    record('inputs/producers.json',prepared['producers'])
    versions={}
    for name in ('torch','torchvision','numpy','Pillow','einops','xformers'):
        try: versions[name]=importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError: versions[name]=None
    record('inputs/environment.json',dict(python=sys.version,
        implementation=platform.python_implementation(),platform=platform.platform(),
        packages=versions,hardware_feasibility_measured=False))
    # Retain exactly the seven source metadata members, never their images/base weights.
    retained = local_path(config['prepared_root'])
    inventory_raw=read_bytes(retained/'incumbent_inventory.json')
    preserve('inputs/retained/incumbent_inventory.json',inventory_raw,config['inventory_sha256'])
    inventory=json.loads(inventory_raw)
    if type(inventory) is not dict or set(inventory) != set(MEMBERS):
        raise ValueError('exact retained provenance inventory required')
    for name in MEMBERS:
        preserve('inputs/retained/'+name,read_bytes(retained/name),inventory[name])
    for name,sha in prepared['producers'].items():
        preserve('producer/'+name,read_bytes(REPOSITORY/name),sha)
    record('campaign.json',dict(config_sha256=prepared['config_sha256'],
        authority_sha256=digest(prepared['authority']),producer_sha256=config['producer_sha256'],
        engineering=prepared['authority']['synthetic'],resource=config['resource'],automatic_promotion=False))
    return pins


def validate_preserved(root, pins, config_sha256):
    """Check captured bytes AND original admission relationships, not output self-hashes.

    Export can run after the original clock expires without reopening images,
    weights or repository sources; the retained inventory rederives authority.
    Environment bytes are a captured observation, not a current-machine probe.
    """
    try:
        if type(pins) is not dict or file_sha(root/'inputs/config.json') != config_sha256:
            raise ValueError('configuration pin')
        config=read_json(root/'inputs/config.json')
        producers=read_json(root/'inputs/producers.json')
        if type(producers) is not dict or digest(producers) != config['producer_sha256']:
            raise ValueError('producer map pin')
        expected={'inputs/config.json':config_sha256,
                  'inputs/admission.json':config['admission_sha256'],
                  'inputs/producers.json':hashlib.sha256(json_bytes(producers)+b'\n').hexdigest(),
                  'inputs/retained/incumbent_inventory.json':config['inventory_sha256']}
        retained=root/'inputs/retained'
        if file_sha(retained/'incumbent_inventory.json') != config['inventory_sha256']:
            raise ValueError('inventory pin')
        inventory=read_json(retained/'incumbent_inventory.json')
        if type(inventory) is not dict or set(inventory) != set(MEMBERS):
            raise ValueError('inventory members')
        expected.update({'inputs/retained/'+name:sha for name,sha in inventory.items()})
        for name,sha in producers.items():
            if (type(name) is not str or not name.startswith('experiments/') or not name.endswith('.py')
                    or '\\' in name or any(p in ('','.','..') for p in name.split('/'))):
                raise ValueError('producer path')
            expected['producer/'+name]=sha
        # Check independent input pins before parsing/reconstructing retained authority.
        for name,sha in expected.items():
            if not valid_sha(sha) or pins.get(name) != sha or file_sha(root/name) != sha:
                raise ValueError('admitted input pin')
        admitted=load_prepared(retained,config['inventory_sha256'])
        expected['inputs/prepared.json']=hashlib.sha256(json_bytes(admitted)+b'\n').hexdigest()
        campaign=dict(config_sha256=config_sha256,authority_sha256=digest(admitted['authority']),
            producer_sha256=config['producer_sha256'],engineering=admitted['authority']['synthetic'],
            resource=config['resource'],automatic_promotion=False)
        expected['campaign.json']=hashlib.sha256(json_bytes(campaign)+b'\n').hexdigest()
        expected['inputs/environment.json']=pins.get('inputs/environment.json')
        if set(pins) != set(expected):
            raise ValueError('closed preserved members')
        for name,sha in expected.items():
            if not valid_sha(sha) or pins.get(name) != sha or file_sha(root/name) != sha:
                raise ValueError('captured identity conflict')
    except (ValueError,KeyError,TypeError) as exc:
        raise ValueError('preserved provenance conflicts with original pins') from exc


def _fit_worker(job, directory, context):
    fold, arm = job
    command = [sys.executable,'-B','-m','experiments.leaf_adaptation.runner','worker-fit',
        '--config',context['config_path'],'--config-sha256',context['config_sha256'],
        '--fold',str(fold),'--arm',arm,'--execute']
    supervise(command, directory.parent/f'{directory.name}.log', context['max_seconds'])


def execute_campaign(prepared, *, execute=False, worker=None, evaluator=None, now=time.time):
    """Fresh-only local POSIX queue. Injected stubs are restricted to synthetic inputs."""
    if execute is not True or prepared['config']['execution_authorized'] is not True:
        raise ValueError('explicit execution opt-in and configured authority required')
    if (worker is not None or evaluator is not None) and not prepared['authority']['synthetic']:
        raise ValueError('injected workers are engineering fixtures only')
    _check_unchanged(prepared, now())
    config = prepared['config']; resource = config['resource']
    resource_stop(resource, now(), remaining=6*resource['fit_seconds']+resource['evaluation_seconds'])
    root = local_path(config['output_root'])
    try: root.mkdir(mode=0o700)
    except FileExistsError: raise ValueError('fresh output required; no resume or automatic repair') from None
    lock = os.open(root/'.lock',os.O_RDWR|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW|os.O_CLOEXEC,0o600)
    try:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        preserved=_save_provenance(root,prepared)
        validate_preserved(root,preserved,prepared['config_sha256'])
        jobs_root=root/'jobs'; jobs_root.mkdir()
        receipts={}; streams={'B':[],'R':[]}
        run_worker = worker or _fit_worker
        for index, job in enumerate(JOBS):
            _check_unchanged(prepared,now())
            resource_stop(resource,now(),remaining=(6-index)*resource['fit_seconds']+resource['evaluation_seconds'])
            fold,arm=job; directory=jobs_root/f'fold-{fold}-{arm}'
            context=dict(prepared,max_seconds=resource['fit_seconds'])
            started=time.monotonic()
            run_worker(job,directory,context)
            if time.monotonic()-started > resource['fit_seconds']:
                raise ValueError('worker deadline exceeded')
            resource_stop(resource,now())
            _check_unchanged(prepared,now())
            receipt,rows=validate_receipt(directory,job,prepared)
            receipts[job]=receipt; streams[arm].extend(rows)
            if arm == 'R':
                for key in ('initialization_sha256','batch_schedule_sha256','anchor_sha256',
                            'frozen_prefix_sha256','trainable_encoder_names'):
                    if receipt[key] != receipts[(fold,'B')][key]:
                        raise ValueError('paired initialization/sampling conflict')
        _check_unchanged(prepared,now())
        resource_stop(resource,now(),remaining=resource['evaluation_seconds'])
        if evaluator is not None:
            result=evaluator(prepared['authority'],streams,incumbent=prepared['incumbent']['rows'])
            _publish(root/'evaluation.json',result)
        else:
            supervise([sys.executable,'-B','-m','experiments.leaf_adaptation.runner','worker-evaluate',
                '--config',prepared['config_path'],'--config-sha256',prepared['config_sha256'],'--execute'],
                root/'evaluation.log',resource['evaluation_seconds'])
            result=read_json(root/'evaluation.json')
        resource_stop(resource,now())
        if result.get('complete') is not True or result.get('automatic_promotion') is not False:
            raise ValueError('nonpromoting complete source evaluation required')
        _check_unchanged(prepared,now())
        for job in JOBS:
            receipt,_=validate_receipt(jobs_root/f'fold-{job[0]}-{job[1]}',job,prepared)
            if receipt != receipts[job]:
                raise ValueError('fit receipt changed during evaluation')
        selected = [jobs_root/f'fold-{fold}-{arm}'/name for fold,arm in JOBS
                    for name in ('adapted.pt','receipt.json','held_predictions.jsonl')]
        selected += [root/'evaluation.json']
        outputs=dict(preserved)
        outputs.update({str(p.relative_to(root)):file_sha(p) for p in sorted(selected)})
        validate_preserved(root,preserved,prepared['config_sha256'])
        complete=dict(schema_version=1,complete=True,engineering=prepared['authority']['synthetic'],
            automatic_promotion=False,config_sha256=prepared['config_sha256'],provenance_sha256s=preserved,
            outputs=outputs)
        _publish(root/'complete.json',complete)
        return complete
    finally:
        os.close(lock)
