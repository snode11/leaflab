"""Explicit remote Qwen connector. CPU is used only by generated test doubles."""
from contextlib import contextmanager
import hashlib

from experiments.leaf_reference.qwen_runtime import (MODEL_REVISION, SYSTEM, USER,
    answer_labels, parse_label, QwenRuntime)
from .geometry import letterbox, select_regions, crop_grid, checked_grid
from .model import CONDITIONS, RegionScorer, install_adapters, token_gate

METHOD = 'leaflab_spatial_value_lora_v1'


def per_image_losses(logits, labels):
    """Batch the compute, not the objective: each photo retains equal weight."""
    import torch
    from torch.nn import functional as F
    targets=labels[:,1:];mask=targets!=-100;counts=mask.sum(1)
    if not (counts>0).all():raise ValueError('missing per-image answer supervision')
    losses=F.cross_entropy(logits[:,:-1][mask].float(),targets[mask],reduction='none')
    rows=torch.arange(labels.shape[0],device=labels.device)[:,None].expand_as(targets)[mask]
    return torch.zeros(labels.shape[0],device=labels.device,dtype=losses.dtype).scatter_add(0,rows,losses)/counts


def prompt(count, answer=None):
    if count not in (1,3) or (answer is not None and parse_label(answer) is None):
        raise ValueError('invalid view count or answer')
    rows = [dict(role='system',content=SYSTEM), dict(role='user',content=
        [dict(type='image') for _ in range(count)] + [dict(type='text',text=USER)])]
    if answer is not None:
        rows.append(dict(role='assistant',content=answer))
    return rows


def make_views(image, scores, condition, *, seed=17):
    checked_grid(scores)
    if condition not in CONDITIONS:
        raise ValueError('invalid condition')
    views = [letterbox(image)[0]]
    weights = [v for row in scores for v in row]
    boxes = []
    if condition != 'whole_lora':
        mode = {'grid_lora':'grid','random_lora':'random'}.get(condition,'learned')
        boxes = select_regions(scores, image.size, mode=mode, seed=seed)
        for box in boxes:
            views.append(letterbox(image.crop(box))[0])
            weights.extend(v for row in crop_grid(scores,image.size,box) for v in row)
    return views, weights, boxes


def pixels(image, device='cpu'):
    import torch
    boxed = letterbox(image)[0]
    # A private bytearray avoids a non-writable-buffer alias.
    return torch.frombuffer(bytearray(boxed.tobytes()),dtype=torch.uint8).reshape(384,384,3).permute(2,0,1).float().div(255).to(device)


class ForwardGate:
    """Generation reuses visual KV state; every later token is explicitly text-gated."""
    def __init__(self, adapters, image_token_id, scores, condition):
        self.adapters, self.image_token_id = adapters, image_token_id
        self.scores, self.condition = scores, condition
        self.prefilled = False

    def __call__(self, module, args, kwargs):
        import torch
        ids = kwargs.get('input_ids')
        if ids is None or ids.ndim != 2 or not 1<=ids.shape[0]<=8:
            raise ValueError('explicit bounded microbatch token IDs required')
        if not self.prefilled:
            gate = token_gate(ids,self.image_token_id,self.scores,self.condition)
            self.prefilled = True
        else:
            if ids.shape[1] != 1 or (ids == self.image_token_id).any() or kwargs.get('past_key_values') is None:
                raise ValueError('unexpected generation continuation')
            gate = torch.ones_like(ids,dtype=torch.float32) if self.condition == 'whole_lora' else torch.zeros_like(ids,dtype=torch.float32)
        for adapter in self.adapters:
            adapter.set_gate(gate)


def checkpoint(adapters, scorer, condition, manifest_sha):
    import torch
    if condition not in CONDITIONS:
        raise ValueError('invalid condition')
    if any(not torch.isfinite(p).all() for p in [*(p for a in adapters for p in (a.a,a.b)),*scorer.state_dict().values()]):
        raise ValueError('nonfinite trained state')
    return dict(method=METHOD,revision=MODEL_REVISION,condition=condition,manifest_sha256=manifest_sha,
        adapters=[{k:getattr(a,k).detach().cpu().clone() for k in ('a','b')} for a in adapters],
        scorer={k:v.detach().cpu().clone() for k,v in scorer.state_dict().items()})


def restore(value, adapters, scorer, condition, manifest_sha):
    import torch
    if any(value.get(k) != v for k,v in dict(method=METHOD,revision=MODEL_REVISION,
                condition=condition,manifest_sha256=manifest_sha).items()):
        raise ValueError('checkpoint method/condition/provenance mismatch')
    stored = value.get('adapters',[])
    if len(stored) != len(adapters) or set(value.get('scorer',{})) != set(scorer.state_dict()):
        raise ValueError('checkpoint structure mismatch')
    pairs = []
    for adapter, row in zip(adapters,stored):
        if set(row) != {'a','b'}:
            raise ValueError('adapter tensor identity mismatch')
        pairs.extend((getattr(adapter,k),row[k]) for k in ('a','b'))
    pairs.extend((v,value['scorer'][k]) for k,v in scorer.state_dict().items())
    if any(not isinstance(v,torch.Tensor) or p.shape != v.shape or not torch.isfinite(v).all() for p,v in pairs):
        raise ValueError('checkpoint tensor mismatch')
    with torch.no_grad():
        for parameter, weight in pairs:
            parameter.copy_(weight)


class NativeRecognizer:
    def __init__(self, runtime, scorer, adapters, condition='region_lora'):
        self.runtime,self.scorer,self.adapters,self.condition = runtime,scorer,adapters,condition

    @classmethod
    def from_local(cls, snapshot):
        import sys
        if sys.platform != 'linux':
            raise ValueError('native recognition requires the authorized Linux GPU host')
        from .assets import load_runtime
        runtime = load_runtime(snapshot)
        adapters = install_adapters(runtime.model)
        # The approved 80GB device has room for batch8 without layer recomputation.
        return cls(runtime,RegionScorer().to(runtime.device),adapters)

    def scored_views(self, image):
        import torch
        self.scorer.eval()
        with torch.no_grad():
            scores = self.scorer(pixels(image,self.runtime.device).unsqueeze(0)).sigmoid()[0].cpu().tolist()
        seed = int(hashlib.sha256(image.tobytes()).hexdigest()[:8],16)
        return scores, make_views(image,scores,self.condition,seed=seed)

    def encode(self, views, answer=None):
        processor = self.runtime.processor
        text = processor.apply_chat_template(prompt(len(views),answer),tokenize=False,add_generation_prompt=answer is None)
        inputs = processor(text=[text],images=views,return_tensors='pt',padding=False,truncation=False,
            do_resize=False,return_offsets_mapping=answer is not None)
        ids,grid = inputs['input_ids'],inputs['image_grid_thw']
        if ids.shape[0] != 1 or ids.shape[1]+32 > 2048 or grid.tolist() != [[1,24,24]]*len(views):
            raise ValueError('fixed native context/grid mismatch')
        if (ids == processor.image_token_id).sum().item() != 144*len(views):
            raise ValueError('native image token mismatch')
        if answer is not None:
            prefix = processor.apply_chat_template(prompt(len(views)),tokenize=False,add_generation_prompt=True)
            if not text.startswith(prefix+answer) or prefix.count(processor.image_token) != len(views):
                raise ValueError('ambiguous answer span')
            expanded = prefix.replace(processor.image_token,processor.image_token*144)
            offsets = inputs.pop('offset_mapping')[0].tolist()
            inputs['labels'] = answer_labels(ids,offsets,len(expanded),len(expanded)+len(answer),processor.tokenizer.eos_token_id)
        return {k:v.to(self.runtime.device) for k,v in inputs.items()}

    def encode_batch(self, batches, answers):
        import torch
        if not 1<=len(batches)<=8 or len(batches)!=len(answers):raise ValueError('bounded training microbatch required')
        processor=self.runtime.processor
        texts=[processor.apply_chat_template(prompt(len(views),answer),tokenize=False,add_generation_prompt=False)
               for views,answer in zip(batches,answers)]
        inputs=processor(text=texts,images=[image for views in batches for image in views],return_tensors='pt',
            padding=True,truncation=False,do_resize=False,return_offsets_mapping=True)
        ids=inputs['input_ids'];offsets=inputs.pop('offset_mapping');grids=inputs['image_grid_thw']
        if ids.shape[0]!=len(batches) or ids.shape[1]+32>2048 or grids.tolist()!=[[1,24,24]]*sum(map(len,batches)):
            raise ValueError('batched native context/grid mismatch')
        labels=[]
        for i,(views,answer,text) in enumerate(zip(batches,answers,texts)):
            if (ids[i]==processor.image_token_id).sum().item()!=144*len(views):raise ValueError('per-image token mismatch')
            prefix=processor.apply_chat_template(prompt(len(views)),tokenize=False,add_generation_prompt=True)
            if not text.startswith(prefix+answer) or prefix.count(processor.image_token)!=len(views):raise ValueError('ambiguous batched answer span')
            expanded=prefix.replace(processor.image_token,processor.image_token*144)
            labels.append(answer_labels(ids[i:i+1],offsets[i].tolist(),len(expanded),len(expanded)+len(answer),processor.tokenizer.eos_token_id))
        inputs['labels']=torch.cat(labels)
        return {k:v.to(self.runtime.device) for k,v in inputs.items()}

    @contextmanager
    def gates(self, weights):
        hook = ForwardGate(self.adapters,self.runtime.processor.image_token_id,weights,self.condition)
        handle = self.runtime.model.register_forward_pre_hook(hook,with_kwargs=True)
        try:
            yield
        finally:
            handle.remove()
            for adapter in self.adapters:
                adapter.clear_gate()

    def backward(self, image, label, divisor):
        self.runtime.model.train()
        self.runtime.model.model.visual.eval()
        _,(views,weights,_) = self.scored_views(image)
        with self.gates(weights):
            loss = self.runtime.model(**self.encode(views,label),use_cache=False).loss
            if not loss.isfinite():
                raise ValueError('nonfinite training loss')
            (loss/divisor).backward()
        return float(loss.detach())

    def backward_batch(self, images, labels, divisor):
        self.runtime.model.train();self.runtime.model.model.visual.eval()
        batches=[];weights=[]
        for image in images:
            _,(views,scores,_)=self.scored_views(image);batches.append(views);weights.extend(scores)
        inputs=self.encode_batch(batches,labels);targets=inputs.pop('labels')
        with self.gates(weights):
            output=self.runtime.model(**inputs,use_cache=False)
            losses=per_image_losses(output.logits,targets)
            if not losses.isfinite().all():raise ValueError('nonfinite batched loss')
            (losses.sum()/divisor).backward()
        return losses.detach().cpu().tolist()

    def predict(self, image):
        import torch
        scores,(views,weights,boxes) = self.scored_views(image)
        self.runtime.model.eval()
        with torch.inference_mode(), self.gates(weights):
            inputs = self.encode(views)
            result = self.runtime.model.generate(**inputs,max_new_tokens=32,do_sample=False,num_beams=1,use_cache=True)
            raw = self.runtime.processor.batch_decode(result[:,inputs['input_ids'].shape[1]:],
                skip_special_tokens=True,clean_up_tokenization_spaces=False)[0]
        return dict(raw=raw,label=parse_label(raw),regions=[list(b) for b in boxes],
            width=image.width,height=image.height,grid=scores,method=METHOD,condition=self.condition,
            uncertainty=None,uncertainty_status='not_calibrated')
