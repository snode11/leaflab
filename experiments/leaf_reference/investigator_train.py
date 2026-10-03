"""Offline two-stage source supervision; no automatic resume or acquisition."""
import hashlib
import io
import json
import math
from pathlib import Path
import random
import re
import shutil
import time

from PIL import Image

from .automatic_train import load_automatic_inputs
from .data import LABELS
from .relative_train import ENCODER_SHA256, _items_sha, _lock, training_weights
from .train import _atomic, _chunks, _device, _json_bytes, _sha, validate_fit_config

METHOD_ID = 'leaf_investigator_v1'
ARCHITECTURE = 'mobilenet_v3_small_investigator_v1'
ACQUISITION_COST = .02
MAX_STEPS = 3


def build_investigator_model(*, encoder_weights=None):
    from .investigator import build_investigator_model as build
    return build(encoder_weights=encoder_weights)


def code_hashes():
    root = Path(__file__).parent
    names = ('investigator.py', 'investigator_train.py', 'relative_train.py',
             'automatic_train.py', 'automatic_data.py', 'data.py', 'train.py', 'evaluate.py')
    return {name: _sha(root/name) for name in names}


def pair_trajectory(image_id, *, seed, epoch):
    """Training-only random acquisitions, invariant to minibatch membership."""
    key = json.dumps([seed, image_id, epoch], separators=(',', ':')).encode()
    return random.Random(int.from_bytes(hashlib.sha256(key).digest(), 'big')).sample(range(36), MAX_STEPS)


def utility_targets(before, after, labels):
    """Image-label CE improvement, not a disease label assigned to a crop."""
    import torch
    if (before.ndim != 2 or before.shape[1] != 3 or after.ndim != 3
            or after.shape[0] != before.shape[0] or after.shape[2] != 3
            or not torch.isfinite(before).all() or not torch.isfinite(after).all()):
        raise ValueError('finite ordered classifier logits required for utility')
    with torch.no_grad():
        base = torch.nn.functional.cross_entropy(before.detach(), labels, reduction='none')
        truth = labels[:,None].expand(-1,after.shape[1]).reshape(-1)
        updated = torch.nn.functional.cross_entropy(after.detach().flatten(0,1), truth,
                                                   reduction='none').reshape(after.shape[:2])
        return (base[:,None] - updated - ACQUISITION_COST).detach()


def freeze_for_selector(model):
    model.eval()  # Freezes normalization buffers as well as gradient parameters.
    for parameter in model.parameters():
        parameter.requires_grad_(False)
        parameter.grad = None
    for parameter in model.action_head.parameters(): parameter.requires_grad_(True)


def selector_losses(model, cache, labels, trajectories):
    """Three detached prefix states; supervise only still-available actions."""
    import torch
    from .investigator import PAIRS
    state, logits, tokens = (cache[k].detach() for k in ('state', 'logits', 'tokens'))
    regions = cache['regions'].detach()
    batch = len(labels)
    pair_indices = torch.tensor(PAIRS, device=state.device)
    features = regions[:,pair_indices].reshape(batch * 36, 2, 64)
    used = torch.zeros(batch,36,dtype=torch.bool,device=state.device)
    losses = []
    for prefix in range(MAX_STEPS):
        with torch.no_grad():
            candidates = model.update(state[:,None,:].expand(-1,36,-1).reshape(-1,64), features)
            targets = utility_targets(logits, candidates['logits'].reshape(batch,36,3), labels)
        estimates = model.score_actions(state.detach(),tokens.detach(),logits.detach())
        if estimates.shape != (batch,36) or not torch.isfinite(estimates).all():
            raise ValueError('nonfinite or malformed selector output')
        active = ~used
        losses.append(((estimates-targets).square() * active).sum(1) / active.sum(1))
        with torch.no_grad():
            chosen = torch.tensor([row[prefix] for row in trajectories],device=state.device)
            used[torch.arange(batch,device=state.device),chosen] = True
            selected = regions[torch.arange(batch,device=state.device)[:,None],pair_indices[chosen]]
            updated = model.update(state,selected)
            state, logits = updated['state'].detach(), updated['logits'].detach()
    return torch.stack(losses).mean(0)


def _image(record):
    raw = record['path'].read_bytes()
    if hashlib.sha256(raw).hexdigest() != record['item']['image_sha256']:
        raise ValueError('image changed after authenticated admission')
    with Image.open(io.BytesIO(raw)) as image:
        image.load()
        return image.copy()  # Includes EXIF; geometry is applied by B's helpers.


def _encode(model, records, config, device, trajectories=None):
    import torch
    from .investigator import PAIRS, prepare_canvas, prepare_region
    images = [_image(record) for record in records]
    overview = model.preview(torch.stack([prepare_canvas(im,size=config['image_size']) for im in images]).to(device))
    selected = [list(range(9)) if trajectories is None else sorted({r for p in trajectory for r in PAIRS[p]})
                for trajectory in (trajectories if trajectories is not None else [None]*len(images))]
    crops = [prepare_region(image,region,size=config['image_size'])
             for image,ids in zip(images,selected) for region in ids]
    encoded = model.encode_regions(torch.stack(crops).to(device))
    cursor, grids = 0, []
    for ids in selected:
        mapping = {region:encoded[cursor+i] for i,region in enumerate(ids)}
        grids.append(torch.stack([mapping.get(i,encoded.new_zeros(64)) for i in range(9)]))
        cursor += len(ids)
    return dict(overview,regions=torch.stack(grids))


def _classifier_losses(model, cache, labels, trajectories):
    import torch
    from .investigator import PAIRS
    state = cache['state']
    losses = [torch.nn.functional.cross_entropy(cache['logits'],labels,reduction='none')]
    for step in range(MAX_STEPS):
        indices = torch.tensor([PAIRS[row[step]] for row in trajectories],device=state.device)
        features = cache['regions'][torch.arange(len(labels),device=state.device)[:,None],indices]
        updated = model.update(state,features)
        state = updated['state']
        losses.append(torch.nn.functional.cross_entropy(updated['logits'],labels,reduction='none'))
    return torch.stack(losses).mean(0)


def _check_deadline(deadline):
    if deadline is not None and time.time() >= deadline:
        raise TimeoutError('investigator engineering deadline reached')


def _validate(model, records, config, device, deadline, *, stage='selector'):
    """Fixed-budget stage-specific rollout; labels never select acquisitions."""
    import torch
    from .evaluate import _measure
    from .investigator import PAIRS, prepare_canvas, prepare_region
    model.eval()
    rows = {}
    with torch.no_grad():
        for record in records:
            _check_deadline(deadline)
            image = _image(record)
            current = model.preview(prepare_canvas(image,size=config['image_size'])[None].to(device))
            tokens = current['tokens']
            used, cache = set(), {}
            trajectory=pair_trajectory(record['item']['image_id'],seed=config['seed'],epoch=0)
            for step in range(MAX_STEPS):
                _check_deadline(deadline)
                if stage=='classifier':
                    chosen=trajectory[step]
                else:
                    scores = model.score_actions(current['state'],tokens,current['logits'])[0]
                    if scores.shape != (36,) or not torch.isfinite(scores).all():
                        raise ValueError('invalid selector during validation')
                    scores = scores.clone()
                    for pair in used: scores[pair] = -float('inf')
                    chosen = int(scores.argmax())
                used.add(chosen)
                missing = [r for r in PAIRS[chosen] if r not in cache]
                if missing:
                    features = model.encode_regions(torch.stack([prepare_region(image,r,size=config['image_size']) for r in missing]).to(device))
                    cache.update(zip(missing,features))
                current = model.update(current['state'],torch.stack([cache[r] for r in PAIRS[chosen]])[None])
            logits = current['logits']
            if logits.shape != (1,3) or not torch.isfinite(logits).all():
                raise ValueError('invalid validation classifier output')
            rows[record['item']['image_id']] = dict(status='valid',predicted_label=LABELS[int(logits.argmax())])
    _check_deadline(deadline)
    metrics, _ = _measure([r['item'] for r in records],rows)
    return metrics['macro_f1'],metrics['accuracy']


def _config(**values):
    validate_fit_config(mode='raw_crop',epochs=values['epochs'],batch_size=values['batch_size'],
        image_size=values['image_size'],learning_rate=values['learning_rate'],threads=values['threads'],seed=values['seed'])
    if (values['image_size'] < 64 or type(values['policy_epochs']) is not int
            or not 1 <= values['policy_epochs'] <= 50 or values['device'] != 'cpu'):
        raise ValueError('bounded CPU investigator settings required')
    return dict(values,weight_decay=.0001,max_steps=MAX_STEPS,acquisition_cost=ACQUISITION_COST,
                classifier_selection_policy='random',selection_policy='learned',selection_stop_on_nonpositive=False)


def _model_state(model):
    return {k:v.detach().cpu().clone() for k,v in model.state_dict().items()}


def fit_investigator(manifest_path, output_dir, *, encoder_weights, epochs=10, policy_epochs=5,
                     batch_size=8, image_size=224, learning_rate=.001, threads=2, seed=20260924,
                     device='cpu', synthetic=False, deadline=None):
    """Fresh two-stage fit. Existing output refuses: resume is NOT implemented."""
    config = _config(epochs=epochs,policy_epochs=policy_epochs,batch_size=batch_size,image_size=image_size,
                     learning_rate=learning_rate,threads=threads,seed=seed,device=device)
    if type(synthetic) is not bool or (not synthetic and image_size!=224):
        raise ValueError('real investigator image size must be 224; synthetic flag must be boolean')
    if deadline is not None and (type(deadline) not in (int,float) or not math.isfinite(deadline)):
        raise ValueError('finite absolute wall-clock deadline required')
    _, records = load_automatic_inputs(manifest_path,purpose='train',synthetic=synthetic)
    train = [r for r in records if r['item']['split']=='train']
    validation = [r for r in records if r['item']['split']=='validation']
    weights = training_weights([r['item'] for r in train])
    initializer = _sha(encoder_weights) if encoder_weights is not None else None
    if initializer != ENCODER_SHA256 and not (synthetic and initializer is None):
        raise ValueError('pinned local initializer required; no random real-data fallback')
    metadata = dict(schema_version=1,method_id=METHOD_ID,labels=list(LABELS),architecture=ARCHITECTURE,
        synthetic=synthetic,seed=seed,config=config,source_manifest_sha256=_sha(manifest_path),
        validation_items_sha256=_items_sha([r['item'] for r in validation]),encoder_sha256=initializer,
        code_sha256s=code_hashes(),stage='classifier',complete=False,selected_epoch=0,
        validation_macro_f1=0.,validation_accuracy=0.)
    out=Path(output_dir)
    if out.is_symlink() or (out.exists() and any(out.iterdir())):
        raise ValueError('existing/nonempty output refused; resume unsupported')
    existing=out
    while not existing.exists(): existing=existing.parent
    if shutil.disk_usage(existing).free < 15*2**30:
        raise ValueError('at least 15 GiB free disk required')
    import torch
    out.mkdir(parents=True,exist_ok=True)
    with _lock(out/'.lock'):
        if any(p.name != '.lock' for p in out.iterdir()):
            raise ValueError('existing output refused; resume unsupported')
        previous_threads=torch.get_num_threads()
        torch.set_num_threads(threads)
        try:
            torch.manual_seed(seed)
            target=_device(device)
            model=build_investigator_model(encoder_weights=encoder_weights).to(target)
            shuffle=torch.Generator().manual_seed(seed)
            history=[]
            selected=None
            optimizer=None
            stage='classifier'
            epoch=0

            def save(complete=False):
                summary=dict(method_id=METHOD_ID,synthetic=synthetic,stage=stage,complete=complete,
                             config=config,epochs_done=epoch,resume_supported=False)
                state=dict(metadata=dict(metadata,stage=stage,complete=complete),model_state=_model_state(model),
                    optimizer_state=optimizer.state_dict() if optimizer else None,history=history,
                    torch_rng_state=torch.get_rng_state(),shuffle_state=shuffle.get_state(),
                    stage=stage,epochs_done=epoch,selected=selected,summary=summary)
                _atomic(out/'last.pt',lambda f:torch.save(state,f))
                if selected is not None:
                    _atomic(out/'selected.pt',lambda f:torch.save(selected,f))
                _atomic(out/'history.json',lambda f:f.write(_json_bytes(dict(summary,history=history))))
                return summary

            save()
            try:
                for stage,count in (('classifier',epochs),('selector',policy_epochs)):
                    epoch=0
                    best=(-1.,-1.)
                    if stage=='classifier':
                        for name,p in model.named_parameters(): p.requires_grad_(not name.startswith('action_head.'))
                    else:
                        model.load_state_dict(selected['model_state'],strict=True)
                        freeze_for_selector(model)
                    optimizer=torch.optim.AdamW([p for p in model.parameters() if p.requires_grad],
                                               lr=learning_rate,weight_decay=.0001)
                    cached=None
                    if stage=='selector':
                        # Frozen training features only; small CPU tensors, no file cache.
                        parts=[]
                        with torch.no_grad():
                            for ids in _chunks(list(range(len(train))),batch_size):
                                _check_deadline(deadline)
                                parts.append(_encode(model,[train[i] for i in ids],config,target))
                        cached={k:torch.cat([p[k].detach() for p in parts]) for k in parts[0]}
                    for epoch_index in range(count):
                        model.train(stage=='classifier')
                        total=0.
                        for ids in _chunks(torch.randperm(len(train),generator=shuffle).tolist(),batch_size):
                            _check_deadline(deadline)
                            batch=[train[i] for i in ids]
                            trajectories=[pair_trajectory(r['item']['image_id'],seed=seed,epoch=epoch_index) for r in batch]
                            labels=torch.tensor([LABELS.index(r['item']['label_id']) for r in batch],device=target)
                            optimizer.zero_grad(set_to_none=True)
                            if stage=='classifier':
                                features=_encode(model,batch,config,target,trajectories)
                                losses=_classifier_losses(model,features,labels,trajectories)
                            else:
                                features={k:v[ids] for k,v in cached.items()}
                                losses=selector_losses(model,features,labels,trajectories)
                            weight=torch.tensor([weights[r['item']['image_id']] for r in batch],device=target)
                            loss=(losses*weight).mean()
                            if not torch.isfinite(loss): raise ValueError('nonfinite investigator loss')
                            loss.backward()
                            if any(p.grad is not None and not torch.isfinite(p.grad).all() for p in model.parameters()):
                                raise ValueError('nonfinite investigator gradient')
                            optimizer.step()
                            total+=float(loss.detach())*len(batch)
                        metric=_validate(model,validation,config,target,deadline,stage=stage)
                        epoch=epoch_index+1
                        history.append(dict(stage=stage,epoch=epoch,loss=total/len(train),
                            validation_macro_f1=metric[0],validation_accuracy=metric[1],
                            selection_policy=config['classifier_selection_policy'] if stage=='classifier' else config['selection_policy']))
                        if metric>best:
                            best=metric
                            selected=dict(metadata=dict(metadata,stage=stage,selected_epoch=epoch,
                                validation_macro_f1=metric[0],validation_accuracy=metric[1]),model_state=_model_state(model))
                        save()
                selected['metadata']['complete']=True
                return save(complete=True)
            except TimeoutError:
                return save(complete=False)
        finally:
            torch.set_num_threads(previous_threads)


def _validate_metadata(metadata):
    keys={'schema_version','method_id','labels','architecture','stage','complete','synthetic','seed','config',
          'source_manifest_sha256','validation_items_sha256','encoder_sha256','code_sha256s','selected_epoch',
          'validation_macro_f1','validation_accuracy'}
    if (type(metadata) is not dict or set(metadata)!=keys or type(metadata['schema_version']) is not int
            or metadata['schema_version']!=1 or metadata['method_id']!=METHOD_ID
            or metadata['architecture']!=ARCHITECTURE or metadata['labels']!=list(LABELS)
            or metadata['stage']!='selector' or metadata['complete'] is not True
            or type(metadata['synthetic']) is not bool or metadata['code_sha256s']!=code_hashes()):
        raise ValueError('unknown/incomplete investigator checkpoint metadata')
    config=metadata['config']
    expected_keys={'epochs','policy_epochs','batch_size','image_size','learning_rate','threads','seed','device',
                   'weight_decay','max_steps','acquisition_cost','classifier_selection_policy','selection_policy','selection_stop_on_nonpositive'}
    if type(config) is not dict or set(config)!=expected_keys:
        raise ValueError('unknown checkpoint config')
    base={k:config[k] for k in ('epochs','policy_epochs','batch_size','image_size','learning_rate','threads','seed','device')}
    if (config!=_config(**base) or type(config['selection_stop_on_nonpositive']) is not bool
            or type(metadata['seed']) is not int or metadata['seed']!=config['seed']
            or type(metadata['selected_epoch']) is not int or not 1<=metadata['selected_epoch']<=config['policy_epochs']
            or any(type(metadata[k]) not in (int,float) or not math.isfinite(metadata[k])
                   or not 0<=metadata[k]<=1 for k in ('validation_macro_f1','validation_accuracy'))
            or any(type(metadata[k]) is not str or re.fullmatch('[0-9a-f]{64}',metadata[k]) is None
                   for k in ('source_manifest_sha256','validation_items_sha256'))):
        raise ValueError('checkpoint configuration/provenance mismatch')
    if metadata['encoder_sha256']!=ENCODER_SHA256 and not (metadata['synthetic'] and metadata['encoder_sha256'] is None):
        raise ValueError('checkpoint initializer mismatch')
    if not metadata['synthetic'] and config['image_size']!=224:
        raise ValueError('real checkpoint image size must be 224')


def load_investigator_checkpoint(checkpoint_path, *, device='cpu'):
    """Load trusted local completed selector state; no data/model acquisition."""
    path=Path(checkpoint_path)
    if path.is_symlink() or not path.is_file(): raise ValueError('real local checkpoint file required')
    raw=path.read_bytes()
    import torch
    saved=torch.load(io.BytesIO(raw),map_location='cpu',weights_only=True)
    if type(saved) is not dict or set(saved)!={'metadata','model_state'}:
        raise ValueError('not an investigator selected checkpoint')
    _validate_metadata(saved['metadata'])
    model=build_investigator_model()
    model.load_state_dict(saved['model_state'],strict=True)
    if any(v.is_floating_point() and not torch.isfinite(v).all() for v in model.state_dict().values()):
        raise ValueError('nonfinite checkpoint state')
    model.to(_device(device)).eval()
    return model,dict(saved['metadata'],checkpoint_sha256=hashlib.sha256(raw).hexdigest())
