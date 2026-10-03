"""Fresh-only terminal fold fits from pixels, with strict adapted restoration."""
import copy
import hashlib
import io
import json
import math
from pathlib import Path
import time

from ..leaf_refinement import assets
from ..leaf_refinement.assets import digest, json_bytes, local_path, read_bytes, read_json, write_new
from ..leaf_refinement.runtime import PREPROCESS_IDENTITY, decode_image, preprocess
from ..leaf_refinement.train import balanced_batches
from . import protocol
from .model import build_model, state_sha256


def code_hashes():
    """Closed direct execution dependencies, relative to repository root."""
    root = Path(__file__).resolve().parents[1]
    names = ('leaf_adaptation/__init__.py', 'leaf_adaptation/model.py',
             'leaf_adaptation/train.py', 'leaf_adaptation/protocol.py',
             'leaf_refinement/__init__.py', 'leaf_refinement/assets.py',
             'leaf_refinement/model.py', 'leaf_refinement/runtime.py',
             'leaf_refinement/train.py', 'leaf_refinement/evaluate.py')
    return {f'experiments/{name}':hashlib.sha256(read_bytes(root/name)).hexdigest() for name in names}


def _time_check(deadline):
    if time.monotonic() >= deadline:
        raise TimeoutError('adaptation fold deadline reached')


def read_image(row, image_root):
    """Read/authenticate one source image, then decode the same bytes."""
    root = local_path(image_root)
    name = row.get('image_path')
    if (not isinstance(name,str) or not name or '\\' in name or Path(name).is_absolute()
            or any(part in ('','.', '..') for part in name.split('/'))):
        raise ValueError('canonical relative image path required')
    path = local_path(root/name)
    if not path.is_relative_to(root):
        raise ValueError('image root escape')
    raw = read_bytes(path,maximum=8*2**20)
    if hashlib.sha256(raw).hexdigest() != row['image_sha256']:
        raise ValueError('image digest mismatch')
    return preprocess(decode_image(raw))[0]


def _partitions(authority, arm, fold):
    if (type(arm) is not str or arm not in protocol.ARMS
            or type(fold) is not int or fold not in (0,1,2)):
        raise ValueError('fixed B/R arm and source fold required')
    mapping = protocol.validate_authority(authority)
    rows = [mapping[key] for key in sorted(mapping)]
    fitting = [r for r in rows if r['fold'] != fold]
    held = [r for r in rows if r['fold'] == fold]
    seed = protocol.BASE_SEED + fold
    schedules = [balanced_batches(fitting,seed=seed+epoch,steps=math.ceil(len(fitting)/12))
                 for epoch in range(protocol.RECIPE['epochs'])]
    return fitting,held,schedules


def _metadata(authority, admission_sha, identity, model, arm, fold, device):
    fitting,held,schedules = _partitions(authority,arm,fold)
    canonical = lambda rows: [{k:r[k] for k in protocol.FIELDS} for r in rows]
    return dict(schema_version=1,method='leaf_dino_adaptation_v1',arm=arm,fold=fold,
        base_seed=protocol.BASE_SEED,actual_seed=protocol.BASE_SEED+fold,
        epochs=protocol.RECIPE['epochs'],optimizer_steps=sum(map(len,schedules)),
        labels=list(protocol.LABELS),engineering=authority['synthetic'],recipe=copy.deepcopy(protocol.RECIPE),
        authority_sha256=digest(authority),fit_image_ids=[r['image_id'] for r in fitting],
        held_image_ids=[r['image_id'] for r in held],fit_items_sha256=digest(canonical(fitting)),
        held_items_sha256=digest(canonical(held)),trainable_encoder_names=list(model.trainable_encoder_names),
        initialization_sha256=state_sha256(model.state_dict()),batch_schedule_sha256=digest(schedules),
        anchor_sha256=model.anchor_sha256,frozen_prefix_sha256=model.frozen_prefix_sha256,
        encoder_identity=identity,admission_sha256=admission_sha,preprocess_identity=PREPROCESS_IDENTITY,
        producer_sha256=code_hashes(),device=device)


def _finite(state):
    import torch
    if (not isinstance(state,dict) or not state
            or any(not isinstance(p,torch.Tensor) for p in state.values())
            or not torch.stack([torch.isfinite(p).all() for p in state.values()]).all()):
        raise ValueError('finite complete adapted tensor state required')


def _restore(admission_path, payload):
    """Reconstruct theta0 from admitted base BEFORE copying learned parameters."""
    import torch
    if type(payload) is not dict or set(payload) != {'schema_version','metadata','authority','state_dict'} or payload['schema_version'] != 1:
        raise ValueError('closed adapted payload required')
    metadata,authority = payload['metadata'],payload['authority']
    if type(metadata) is not dict:
        raise ValueError('adapted metadata required')
    _partitions(authority, metadata.get('arm'),metadata.get('fold'))
    admission_sha = hashlib.sha256(read_bytes(admission_path)).hexdigest()
    if metadata.get('admission_sha256') != admission_sha:
        raise ValueError('base admission changed')
    encoder,identity = assets.load_encoder(admission_path)
    model = build_model(encoder,seed=protocol.BASE_SEED+metadata['fold'],engineering=authority['synthetic'])
    if metadata.get('device') not in ('cpu','cuda'):
        raise ValueError('recorded training device required')
    expected = _metadata(authority,admission_sha,identity,model,metadata['arm'],metadata['fold'],metadata['device'])
    if set(metadata) != set(expected)|{'training_losses'} or any(metadata[k]!=v for k,v in expected.items()):
        raise ValueError('adapted recipe/base/anchor/authority/producer mismatch')
    losses = metadata['training_losses']
    if (type(losses) is not list or len(losses)!=protocol.RECIPE['epochs']
            or any(type(x) not in (int,float) or not math.isfinite(x) or x < 0 for x in losses)):
        raise ValueError('fixed finite terminal training history required')
    state = payload['state_dict']; _finite(state)
    expected_state = model.state_dict()
    if (set(state)!=set(expected_state) or
            any(state[k].shape!=v.shape or state[k].dtype!=v.dtype for k,v in expected_state.items())):
        raise ValueError('strict adapted state names/shapes/dtypes required')
    try: model.load_state_dict(state,strict=True)
    except (RuntimeError,TypeError) as exc: raise ValueError('invalid adapted state') from exc
    model.check_invariants()
    if hashlib.sha256(read_bytes(admission_path)).hexdigest()!=admission_sha:
        raise ValueError('base admission changed during restoration')
    return model.cpu().eval()


def fit_fold(authority, admission_path, image_root, output_dir, *, arm, fold, max_seconds, device='cpu'):
    if type(max_seconds) not in (int,float) or not math.isfinite(max_seconds) or max_seconds<=0:
        raise ValueError('positive finite fold time bound required')
    deadline = time.monotonic()+max_seconds
    authority = copy.deepcopy(authority)
    fitting,held,schedules = _partitions(authority,arm,fold)
    output = local_path(output_dir); root=local_path(image_root); admission_path=local_path(admission_path)
    if output.exists() or not root.is_dir() or device not in ('cpu','cuda'):
        raise ValueError('fresh output, existing image root and explicit CPU/CUDA required')
    admission_sha=hashlib.sha256(read_bytes(admission_path)).hexdigest()
    import torch
    if device=='cuda' and not torch.cuda.is_available():
        raise ValueError('explicit CUDA unavailable; no fallback')
    old_threads=torch.get_num_threads()
    old_matmul=torch.backends.cuda.matmul.allow_tf32; old_cudnn=torch.backends.cudnn.allow_tf32
    try:
        torch.set_num_threads(2)
        torch.backends.cuda.matmul.allow_tf32=False; torch.backends.cudnn.allow_tf32=False
        _time_check(deadline)
        encoder,identity=assets.load_encoder(admission_path)
        model=build_model(encoder,seed=protocol.BASE_SEED+fold,engineering=authority['synthetic'])
        metadata=_metadata(authority,admission_sha,identity,model,arm,fold,device)
        model.to(device).train()
        optimizer=torch.optim.AdamW(model.optimizer_groups())
        mapping={r['image_id']:r for r in fitting}
        output.mkdir(parents=True,exist_ok=False)
        # Only immutable fit pixels are cached, never changing final features.
        # The original real fit supports use < 400 MiB; refuse oversized input.
        if len(fitting)*3*280*280*4 > 512*2**20:
            raise ValueError('fit pixel cache exceeds 512 MiB bound')
        pixels={}
        for row in fitting:
            _time_check(deadline)
            pixels[row['image_id']]=read_image(row,root)
        losses=[]
        for batches in schedules:
            epoch_loss=0.
            for batch in batches:
                _time_check(deadline)
                images=torch.stack([pixels[key] for key in batch]).to(device)
                labels=torch.tensor([protocol.LABELS.index(mapping[key]['label_id']) for key in batch],device=device)
                optimizer.zero_grad(set_to_none=True)
                loss=torch.nn.functional.cross_entropy(model(images),labels)
                if arm=='R': loss=loss+model.anchor_penalty(protocol.RECIPE['anchor_lambda'])
                if not torch.isfinite(loss): raise ValueError('nonfinite adaptation loss')
                loss.backward()
                grads=[p.grad for p in model.parameters() if p.requires_grad]
                if any(g is None for g in grads) or not torch.stack([torch.isfinite(g).all() for g in grads]).all():
                    raise ValueError('missing/nonfinite adaptation gradients')
                optimizer.step()
                _time_check(deadline)
                epoch_loss+=float(loss.detach())
            _finite(model.state_dict())
            model.check_invariants()
            losses.append(epoch_loss/len(batches))
        model.cpu().eval(); model.check_invariants()
        metadata['training_losses']=losses
        payload=dict(schema_version=1,metadata=metadata,authority=authority,state_dict=model.state_dict())
        stream=io.BytesIO();torch.save(payload,stream);raw=stream.getvalue()
        # The scientific loader must validate a full serialized round-trip, not
        # merely predict using a still-live training object.
        del optimizer,model,encoder,payload,pixels
        restored_payload=torch.load(io.BytesIO(raw),map_location='cpu',weights_only=True)
        model=_restore(admission_path,restored_payload).to(device).eval()
        rows=[]
        with torch.inference_mode():
            for row in held:
                _time_check(deadline)
                probabilities=model(read_image(row,root)[None].to(device)).softmax(-1)[0].tolist()
                rows.append(dict({k:row[k] for k in protocol.FIELDS},labels=list(protocol.LABELS),status='valid',
                    predicted_label=protocol.LABELS[max(range(3),key=probabilities.__getitem__)],probabilities=probabilities))
        protocol.validate_prediction_rows(rows,authority,fold=fold)
        if metadata['producer_sha256']!=code_hashes() or hashlib.sha256(read_bytes(admission_path)).hexdigest()!=admission_sha:
            raise ValueError('producer/admission changed during fit')
        _time_check(deadline)
        predictions=b''.join(json_bytes(r)+b'\n' for r in rows)
        receipt=dict(metadata,complete=True,adapted_bytes=len(raw),outputs={
            'adapted.pt':hashlib.sha256(raw).hexdigest(),
            'held_predictions.jsonl':hashlib.sha256(predictions).hexdigest()})
        write_new(output/'adapted.pt',raw)
        write_new(output/'held_predictions.jsonl',predictions)
        _time_check(deadline)
        write_new(output/'receipt.json',json_bytes(receipt))
        return receipt
    finally:
        torch.set_num_threads(old_threads)
        torch.backends.cuda.matmul.allow_tf32=old_matmul; torch.backends.cudnn.allow_tf32=old_cudnn


def load_adapted(admission_path, fit_dir):
    """Strict local full-state load; fresh original theta0 is never a payload field."""
    import torch
    directory=local_path(fit_dir); receipt=read_json(directory/'receipt.json')
    if (type(receipt) is not dict or receipt.get('complete') is not True
            or type(receipt.get('outputs')) is not dict
            or set(receipt['outputs'])!={'adapted.pt','held_predictions.jsonl'}):
        raise ValueError('complete adapted receipt required')
    raw=read_bytes(directory/'adapted.pt')
    predictions=read_bytes(directory/'held_predictions.jsonl',maximum=8*2**20)
    if (len(raw)!=receipt.get('adapted_bytes') or hashlib.sha256(raw).hexdigest()!=receipt['outputs']['adapted.pt']
            or hashlib.sha256(predictions).hexdigest()!=receipt['outputs']['held_predictions.jsonl']):
        raise ValueError('adapted artifact digest mismatch')
    try:
        payload=torch.load(io.BytesIO(raw),map_location='cpu',weights_only=True)
        if payload['metadata']!={k:v for k,v in receipt.items() if k not in ('complete','outputs','adapted_bytes')}:
            raise ValueError('receipt/payload metadata mismatch')
        rows=[json.loads(line) for line in predictions.splitlines()]
        protocol.validate_prediction_rows(rows,payload['authority'],fold=receipt['fold'])
        return _restore(admission_path,payload),receipt
    except (KeyError,TypeError,RuntimeError,UnicodeError,json.JSONDecodeError) as exc:
        raise ValueError('invalid adapted artifact') from exc
