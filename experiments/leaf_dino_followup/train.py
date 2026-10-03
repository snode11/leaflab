"""Separate fixed seed-aware fits; preserves the original scientific producer."""
import copy
import hashlib
import io
import json
import math
from pathlib import Path
import time

from experiments.leaf_refinement import assets
from experiments.leaf_refinement.assets import digest, json_bytes, local_path, read_bytes, read_json, write_new
from experiments.leaf_refinement.runtime import PREPROCESS_IDENTITY
from experiments.leaf_refinement.train import balanced_batches
from experiments.leaf_adaptation.model import build_model, state_sha256
from experiments.leaf_adaptation.train import read_image, _finite, _time_check, code_hashes as original_hashes
from experiments.leaf_adaptation.protocol import validate_authority, FIELDS
from . import protocol


def code_hashes():
    root=Path(__file__).resolve().parents[2]
    result=original_hashes()
    for name in ('__init__','protocol','train'):
        path=f'experiments/leaf_dino_followup/{name}.py'
        result[path]=hashlib.sha256(read_bytes(root/path)).hexdigest()
    return result


def pixel_cache_bytes(count):
    if type(count) is not int or count < 1:
        raise ValueError('positive fitting image count required')
    size=count*3*280*280*4
    if size > 768*2**20:
        raise ValueError('fitting pixel cache exceeds explicit 768 MiB bound')
    return size


def partitions(authority,job):
    protocol.validate_job(job)
    if job['stage'] not in ('fold','final'):
        raise ValueError('training stage required')
    mapping=validate_authority(authority)
    rows=[mapping[k] for k in sorted(mapping)]
    fitting=[r for r in rows if job['stage']=='final' or r['fold']!=job['fold']]
    held=[] if job['stage']=='final' else [r for r in rows if r['fold']==job['fold']]
    pixel_cache_bytes(len(fitting))
    schedules=[balanced_batches(fitting,seed=job['actual_seed']+epoch,steps=math.ceil(len(fitting)/12))
        for epoch in range(protocol.RECIPE['epochs'])]
    return fitting,held,schedules


def _metadata(authority,admission_sha,identity,model,job,device):
    fitting,held,schedules=partitions(authority,job)
    canonical=lambda rows:[{k:r[k] for k in FIELDS} for r in rows]
    return dict(schema_version=1,method='leaf_dino_followup_v1',stage=job['stage'],job_id=job['id'],
        arm=job['arm'],fold=job['fold'],base_seed=job['base_seed'],actual_seed=job['actual_seed'],
        epochs=protocol.RECIPE['epochs'],optimizer_steps=sum(map(len,schedules)),
        labels=list(protocol.LABELS),engineering=authority['synthetic'],recipe=copy.deepcopy(protocol.RECIPE),
        authority_sha256=digest(authority),fit_image_ids=[r['image_id'] for r in fitting],
        held_image_ids=[r['image_id'] for r in held],fit_items_sha256=digest(canonical(fitting)),
        held_items_sha256=digest(canonical(held)),trainable_encoder_names=list(model.trainable_encoder_names),
        initialization_sha256=state_sha256(model.state_dict()),batch_schedule_sha256=digest(schedules),
        anchor_sha256=model.anchor_sha256,frozen_prefix_sha256=model.frozen_prefix_sha256,
        encoder_identity=identity,admission_sha256=admission_sha,preprocess_identity=PREPROCESS_IDENTITY,
        producer_sha256=code_hashes(),device=device)


def receipt_job(metadata):
    return dict(id=metadata['job_id'],stage=metadata['stage'],arm=metadata['arm'],
        base_seed=metadata['base_seed'],actual_seed=metadata['actual_seed'],fold=metadata['fold'])


def _restore(admission_path,original_admission,payload):
    if type(payload) is not dict or set(payload)!={'schema_version','metadata','authority','state_dict','original_admission_bytes'} or payload['schema_version']!=1:
        raise ValueError('closed followup payload required')
    if type(payload['original_admission_bytes']) is not bytes or payload['original_admission_bytes']!=original_admission:
        raise ValueError('payload and preserved original admission bytes differ')
    metadata,authority=payload['metadata'],payload['authority']
    if type(metadata) is not dict:
        raise ValueError('followup metadata required')
    job=receipt_job(metadata);partitions(authority,job)
    original_sha=hashlib.sha256(original_admission).hexdigest()
    if metadata.get('admission_sha256')!=original_sha:
        raise ValueError('original admission binding differs')
    local_raw=read_bytes(admission_path)
    original,local=json.loads(original_admission),json.loads(local_raw)
    if local_raw!=original_admission:
        locators={'source_root','weights_path'}
        if (type(original) is not dict or type(local) is not dict or set(original)!=set(local)
                or not locators<=set(original) or any(original[k]!=local[k] for k in original if k not in locators)):
            raise ValueError('only explicit two-path admission relocation permitted')
        for key in locators:
            if type(original[key]) is not str or not original[key].startswith('/'):
                raise ValueError('historical absolute locator required')
            local_path(local[key])
    encoder,identity=assets.load_encoder(admission_path)
    model=build_model(encoder,seed=job['actual_seed'],engineering=authority['synthetic'])
    if metadata.get('device') not in ('cpu','cuda'):
        raise ValueError('recorded CPU/CUDA required')
    expected=_metadata(authority,original_sha,identity,model,job,metadata['device'])
    if set(metadata)!=set(expected)|{'training_losses'} or any(metadata[k]!=v for k,v in expected.items()):
        raise ValueError('followup recipe/base/seed/anchor/authority/producer mismatch')
    losses=metadata['training_losses']
    if (type(losses) is not list or len(losses)!=50 or any(type(v) not in (int,float)
            or not math.isfinite(v) or v<0 for v in losses)):
        raise ValueError('finite fifty-epoch terminal history required')
    state=payload['state_dict'];_finite(state);expected_state=model.state_dict()
    if set(state)!=set(expected_state) or any(state[k].shape!=v.shape or state[k].dtype!=v.dtype for k,v in expected_state.items()):
        raise ValueError('strict complete state names/shapes/dtypes required')
    try:model.load_state_dict(state,strict=True)
    except (RuntimeError,TypeError) as exc:raise ValueError('invalid followup state') from exc
    model.check_invariants()
    if read_bytes(admission_path)!=local_raw:
        raise ValueError('local admission changed during restoration')
    return model.cpu().eval()


def _bound(max_seconds):
    if type(max_seconds) not in (int,float) or not math.isfinite(max_seconds) or max_seconds<=0:
        raise ValueError('positive finite operation time bound required')
    return time.monotonic()+max_seconds


def _device(device):
    if device not in ('cpu','cuda'):
        raise ValueError('explicit CPU/CUDA required')
    import torch
    if device=='cuda' and not torch.cuda.is_available():
        raise ValueError('CUDA unavailable; no fallback')


def _prediction(model,row,root,device,job):
    probabilities=model(read_image(row,root)[None].to(device)).softmax(-1)[0].tolist()
    return dict({k:row[k] for k in FIELDS},arm=job['arm'],base_seed=job['base_seed'],
        actual_seed=job['actual_seed'],labels=list(protocol.LABELS),status='valid',
        predicted_label=protocol.LABELS[max(range(3),key=probabilities.__getitem__)],probabilities=probabilities)


def fit_job(authority,admission_path,image_root,output_dir,*,job,max_seconds,device='cpu'):
    deadline=_bound(max_seconds);authority=copy.deepcopy(authority);job=copy.deepcopy(job)
    fitting,held,schedules=partitions(authority,job)
    output=local_path(output_dir);root=local_path(image_root);admission_path=local_path(admission_path)
    if output.exists() or not root.is_dir():
        raise ValueError('fresh output and existing image root required')
    _device(device)
    original_admission=read_bytes(admission_path);admission_sha=hashlib.sha256(original_admission).hexdigest()
    import torch
    old_threads=torch.get_num_threads();old_matmul=torch.backends.cuda.matmul.allow_tf32;old_cudnn=torch.backends.cudnn.allow_tf32
    try:
        torch.set_num_threads(2);torch.backends.cuda.matmul.allow_tf32=False;torch.backends.cudnn.allow_tf32=False
        _time_check(deadline)
        encoder,identity=assets.load_encoder(admission_path)
        model=build_model(encoder,seed=job['actual_seed'],engineering=authority['synthetic'])
        metadata=_metadata(authority,admission_sha,identity,model,job,device)
        model.to(device).train();optimizer=torch.optim.AdamW(model.optimizer_groups())
        mapping={r['image_id']:r for r in fitting};output.mkdir(parents=True,exist_ok=False)
        pixels={}
        for row in fitting:
            _time_check(deadline);pixels[row['image_id']]=read_image(row,root)
        losses=[]
        for batches in schedules:
            epoch_loss=0.
            for batch in batches:
                _time_check(deadline)
                images=torch.stack([pixels[key] for key in batch]).to(device)
                labels=torch.tensor([protocol.LABELS.index(mapping[key]['label_id']) for key in batch],device=device)
                optimizer.zero_grad(set_to_none=True)
                loss=torch.nn.functional.cross_entropy(model(images),labels)
                if job['arm']=='R':loss=loss+model.anchor_penalty(protocol.RECIPE['anchor_lambda'])
                if not torch.isfinite(loss):raise ValueError('nonfinite followup loss')
                loss.backward();grads=[p.grad for p in model.parameters() if p.requires_grad]
                if any(g is None for g in grads) or not torch.stack([torch.isfinite(g).all() for g in grads]).all():
                    raise ValueError('missing/nonfinite followup gradients')
                optimizer.step();_time_check(deadline);epoch_loss+=float(loss.detach())
            _finite(model.state_dict());model.check_invariants();losses.append(epoch_loss/len(batches))
        model.cpu().eval();model.check_invariants();metadata['training_losses']=losses
        payload=dict(schema_version=1,metadata=metadata,authority=authority,state_dict=model.state_dict(),original_admission_bytes=original_admission)
        stream=io.BytesIO();torch.save(payload,stream);raw=stream.getvalue()
        del optimizer,model,encoder,payload,pixels
        payload=torch.load(io.BytesIO(raw),map_location='cpu',weights_only=True)
        model=_restore(admission_path,original_admission,payload).to(device).eval()
        rows=[]
        with torch.inference_mode():
            for row in held:
                _time_check(deadline);rows.append(_prediction(model,row,root,device,job))
        if held:
            protocol.validate_source_rows(rows,authority,arm=job['arm'],base_seed=job['base_seed'],fold=job['fold'])
        if metadata['producer_sha256']!=code_hashes() or read_bytes(admission_path)!=original_admission:
            raise ValueError('producer/admission changed during fit')
        files={'adapted.pt':raw,'admission.json':original_admission}
        if job['stage']=='fold':files['held_predictions.jsonl']=b''.join(json_bytes(r)+b'\n' for r in rows)
        receipt=dict(metadata,complete=True,adapted_bytes=len(raw),outputs={k:hashlib.sha256(v).hexdigest() for k,v in files.items()})
        for name,data in files.items():_time_check(deadline);write_new(output/name,data)
        _time_check(deadline);write_new(output/'receipt.json',json_bytes(receipt))
        return receipt
    finally:
        torch.set_num_threads(old_threads);torch.backends.cuda.matmul.allow_tf32=old_matmul;torch.backends.cudnn.allow_tf32=old_cudnn


def load_adapted(admission_path,fit_dir):
    directory=local_path(fit_dir);receipt=read_json(directory/'receipt.json')
    if type(receipt) is not dict or receipt.get('complete') is not True:
        raise ValueError('complete followup fit required')
    job=receipt_job(receipt);protocol.validate_job(job)
    names={'adapted.pt','admission.json'}|({'held_predictions.jsonl'} if job['stage']=='fold' else set())
    if job['stage'] not in ('fold','final') or type(receipt.get('outputs')) is not dict or set(receipt['outputs'])!=names:
        raise ValueError('exact stage-specific fit artifacts required')
    files={name:read_bytes(directory/name) for name in names}
    if any(hashlib.sha256(raw).hexdigest()!=receipt['outputs'][name] for name,raw in files.items()) or len(files['adapted.pt'])!=receipt['adapted_bytes']:
        raise ValueError('fit artifact digest mismatch')
    import torch
    try:
        payload=torch.load(io.BytesIO(files['adapted.pt']),map_location='cpu',weights_only=True)
        if payload['metadata']!={k:v for k,v in receipt.items() if k not in ('complete','outputs','adapted_bytes')}:
            raise ValueError('receipt/payload metadata mismatch')
        if job['stage']=='fold':
            rows=[json.loads(line) for line in files['held_predictions.jsonl'].splitlines()]
            protocol.validate_source_rows(rows,payload['authority'],arm=job['arm'],base_seed=job['base_seed'],fold=job['fold'])
        return _restore(admission_path,files['admission.json'],payload),receipt
    except (KeyError,TypeError,RuntimeError,UnicodeError,json.JSONDecodeError) as exc:
        raise ValueError('invalid followup artifact') from exc


def _authenticate_seal(*args,**kwargs):
    from .campaign import authenticate_final_seal
    return authenticate_final_seal(*args,**kwargs)


def predict_job(authority,comparison_authority,admission_path,image_root,fit_dir,output_dir,*,
                job,max_seconds,device,final_seal_path,final_root):
    deadline=_bound(max_seconds);job=protocol.validate_job(job)
    if job['stage']!='predict':raise ValueError('comparison prediction stage required')
    validate_authority(authority)
    mapping=protocol.validate_comparison(comparison_authority,authority)
    output=local_path(output_dir);root=local_path(image_root);fit_dir=local_path(fit_dir);final_root=local_path(final_root)
    final_id=f"final-{job['base_seed']}-{job['arm']}"
    if output.exists() or not root.is_dir() or fit_dir!=final_root/final_id:
        raise ValueError('fresh output and exact sealed final fit path required')
    # Authenticate all six final states BEFORE model loading or target pixels.
    seal=_authenticate_seal(final_seal_path,final_root,authority,comparison_authority)
    sealed=seal['finals'][final_id]
    _time_check(deadline);_device(device)
    import torch
    old_threads=torch.get_num_threads();old_matmul=torch.backends.cuda.matmul.allow_tf32;old_cudnn=torch.backends.cudnn.allow_tf32
    try:
        torch.set_num_threads(2);torch.backends.cuda.matmul.allow_tf32=False;torch.backends.cudnn.allow_tf32=False
        model,receipt=load_adapted(admission_path,fit_dir)
        expected=dict(stage='final',job_id=final_id,arm=job['arm'],base_seed=job['base_seed'],actual_seed=job['actual_seed'],
            fold=None,authority_sha256=digest(authority),held_image_ids=[])
        if (any(receipt.get(k)!=v for k,v in expected.items()) or receipt['outputs']!=sealed['outputs']
                or hashlib.sha256(read_bytes(fit_dir/'receipt.json')).hexdigest()!=sealed['receipt_sha256']):
            raise ValueError('loaded final model conflicts with sealed authority')
        producer=code_hashes();model.to(device).eval();rows=[]
        with torch.inference_mode():
            for key in sorted(mapping):
                _time_check(deadline)
                row=dict(mapping[key],fold=None)
                prediction=_prediction(model,row,root,device,job)
                if any(not math.isfinite(v) for v in prediction['probabilities']):
                    prediction.update(status='invalid',predicted_label=None,probabilities=None,invalid_reason='nonfinite_model_output')
                rows.append(prediction)
        protocol.validate_comparison_rows(rows,comparison_authority,arm=job['arm'],base_seed=job['base_seed'])
        if code_hashes()!=producer:raise ValueError('prediction producer changed')
        raw=b''.join(json_bytes(row)+b'\n' for row in rows)
        result=dict(schema_version=1,method='leaf_dino_followup_v1',stage='predict',job_id=job['id'],
            arm=job['arm'],base_seed=job['base_seed'],actual_seed=job['actual_seed'],fold=None,complete=True,
            engineering=authority['synthetic'],labels=list(protocol.LABELS),authority_sha256=digest(authority),
            comparison_sha256=digest(comparison_authority),final_seal_sha256=digest(seal),
            final_job_id=final_id,fit_receipt_sha256=sealed['receipt_sha256'],checkpoint_sha256=receipt['outputs']['adapted.pt'],
            prediction_image_ids=sorted(mapping),n_predictions=len(rows),producer_sha256=producer,device=device,
            outputs={'predictions.jsonl':hashlib.sha256(raw).hexdigest()})
        _time_check(deadline);output.mkdir(parents=True,exist_ok=False)
        write_new(output/'predictions.jsonl',raw);_time_check(deadline);write_new(output/'receipt.json',json_bytes(result))
        return result
    finally:
        torch.set_num_threads(old_threads);torch.backends.cuda.matmul.allow_tf32=old_matmul;torch.backends.cudnn.allow_tf32=old_cudnn
