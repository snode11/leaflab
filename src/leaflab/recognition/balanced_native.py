"""Additive v2 recognizer; shared frozen Qwen/geometry, no v1 behavior changes."""
from contextlib import contextmanager
import hashlib
import math
import re
import sys
import torch

from .balanced import BalancedLoRA, CONDITIONS, METHOD, SEEDS, view_gates, weighted_loss
from .data import LABELS
from .model import RegionScorer
from .native import NativeRecognizer, MODEL_REVISION, make_views, pixels, per_image_losses, parse_label


class BalancedForwardGate:
    def __init__(self, adapters, image_token_id, values):
        if values.ndim != 2 or values.shape[1] != 432:
            raise ValueError('v2 requires three aligned image views')
        self.adapters, self.image_token_id, self.values = adapters, image_token_id, values
        self.prefilled = False

    def __call__(self, module, args, kwargs):
        ids = kwargs.get('input_ids')
        if ids is None or ids.ndim != 2 or ids.shape[0] != self.values.shape[0]:
            raise ValueError('v2 batch identity mismatch')
        positions = ids == self.image_token_id
        gate = torch.zeros_like(ids, dtype=torch.float32)
        if not self.prefilled:
            if not (positions.sum(1) == 432).all():
                raise ValueError('v2 per-photo token geometry mismatch')
            gate[positions] = self.values.to(ids.device).reshape(-1)
            self.prefilled = True
        elif ids.shape[1] != 1 or positions.any() or kwargs.get('past_key_values') is None:
            raise ValueError('unexpected v2 cached continuation')
        for adapter in self.adapters:
            adapter.set_gate(gate)


class BalancedRecognizer(NativeRecognizer):
    def __init__(self, runtime, scorer, adapters, weights):
        super().__init__(runtime, scorer, adapters, 'balanced_guided')
        if set(weights) != set(LABELS) or any(not math.isfinite(w) or w <= 0 for w in weights.values()):
            raise ValueError('invalid frozen Fit weights')
        self.weights = dict(weights)
        self.seed = 17
        self.scorer.eval(); self.scorer.requires_grad_(False)

    @classmethod
    def from_local(cls, snapshot, weights):
        if sys.platform != 'linux':
            raise ValueError('native v2 requires the authorized Linux GPU host')
        from .assets import load_runtime
        runtime = load_runtime(snapshot)
        model = runtime.model
        names = [f'model.language_model.layers.{i}.self_attn.v_proj' for i in range(36)]
        actual = [n for n, _ in model.named_modules()
                  if n.startswith('model.language_model.layers.') and n.endswith('.self_attn.v_proj')]
        if set(names) != set(actual):
            raise ValueError('Qwen value projection identity mismatch')
        model.requires_grad_(False); torch.manual_seed(17)
        adapters = []
        for name in names:
            parent, key = name.rsplit('.', 1)
            owner = model.get_submodule(parent)
            adapter = BalancedLoRA(getattr(owner, key))
            setattr(owner, key, adapter); adapters.append(adapter)
        return cls(runtime, RegionScorer().to(runtime.device), adapters, weights)

    def reset(self, seed, condition):
        if seed not in SEEDS or condition not in CONDITIONS:
            raise ValueError('unfrozen v2 condition or seed')
        torch.manual_seed(seed)
        with torch.no_grad():
            for adapter in self.adapters:
                torch.nn.init.kaiming_uniform_(adapter.a, a=math.sqrt(5))
                adapter.b.zero_(); adapter.clear_gate()
        self.seed, self.condition = seed, condition

    def prepare(self, image):
        with torch.no_grad():
            scores = self.scorer(pixels(image, self.runtime.device).unsqueeze(0)).sigmoid()[0].cpu().tolist()
        views, weights, boxes = make_views(image, scores, 'visual_lora')
        # No label, split or mutable Python hash participates in the shuffle.
        raw = f'{self.seed}:{image.width}:{image.height}:'.encode()+image.tobytes()
        seed = int(hashlib.sha256(raw).hexdigest()[:16], 16)
        return scores, views, weights, boxes, seed

    @contextmanager
    def gates(self, scores, shuffle_seeds):
        values = view_gates(scores, CONDITIONS[self.condition][0], shuffle_seeds)
        hook = BalancedForwardGate(self.adapters, self.runtime.processor.image_token_id, values)
        handle = self.runtime.model.register_forward_pre_hook(hook, with_kwargs=True)
        try:
            yield
        finally:
            handle.remove()
            for adapter in self.adapters:
                adapter.clear_gate()

    def backward_batch(self, images, labels):
        self.runtime.model.train(); self.runtime.model.model.visual.eval()
        prepared = [self.prepare(image) for image in images]
        inputs = self.encode_batch([r[1] for r in prepared], labels)
        targets = inputs.pop('labels')
        weights = self.weights if CONDITIONS[self.condition][1] else dict.fromkeys(LABELS, 1.)
        with self.gates([r[2] for r in prepared], [r[4] for r in prepared]):
            output = self.runtime.model(**inputs, use_cache=False)
            losses = per_image_losses(output.logits, targets)
            objective = weighted_loss(losses, labels, weights)
            objective.backward()
        # Report unweighted per-photo CE separately from the optimized objective.
        return losses.detach().cpu().tolist()

    def predict(self, image):
        scores, views, weights, boxes, seed = self.prepare(image)
        self.runtime.model.eval()
        with torch.inference_mode(), self.gates([weights], [seed]):
            inputs = self.encode(views)
            output = self.runtime.model.generate(**inputs, max_new_tokens=32, do_sample=False,
                                                num_beams=1, use_cache=True)
            raw = self.runtime.processor.batch_decode(output[:, inputs['input_ids'].shape[1]:],
                skip_special_tokens=True, clean_up_tokenization_spaces=False)[0]
        return dict(raw=raw, label=parse_label(raw), regions=[list(b) for b in boxes],
            grid=scores, width=image.width, height=image.height, method=METHOD,
            condition=self.condition, seed=self.seed, uncertainty=None,
            uncertainty_status='not_calibrated')

    def identity(self, manifest_sha, scorer_sha, kind):
        if kind not in ('real', 'generated') or any(not re.fullmatch('[0-9a-f]{64}', v) for v in (manifest_sha, scorer_sha)):
            raise ValueError('invalid v2 checkpoint provenance')
        return dict(method=METHOD, revision=MODEL_REVISION, kind=kind, condition=self.condition,
                    seed=self.seed, class_weights=self.weights, manifest_sha256=manifest_sha,
                    scorer_source_sha256=scorer_sha, gate_strength=.5, views=3)

    def snapshot(self, manifest_sha, scorer_sha, *, kind):
        value = self.identity(manifest_sha, scorer_sha, kind)
        value['adapters'] = [{k: getattr(a, k).detach().cpu().clone() for k in ('a', 'b')} for a in self.adapters]
        value['scorer'] = {k: v.detach().cpu().clone() for k, v in self.scorer.state_dict().items()}
        if any(not torch.isfinite(v).all() for v in [*(v for a in value['adapters'] for v in a.values()), *value['scorer'].values()]):
            raise ValueError('nonfinite v2 checkpoint')
        return value

    def restore(self, value, manifest_sha, scorer_sha, *, kind):
        expected = self.identity(manifest_sha, scorer_sha, kind)
        if any(value.get(k) != v for k, v in expected.items()):
            raise ValueError('v2 checkpoint method/provenance mismatch')
        stored = value.get('adapters', [])
        if (len(stored) != len(self.adapters) or any(set(a) != {'a', 'b'} for a in stored)
                or set(value.get('scorer', {})) != set(self.scorer.state_dict())):
            raise ValueError('v2 checkpoint structure mismatch')
        pairs = [(getattr(a, k), row[k]) for a, row in zip(self.adapters, stored) for k in ('a', 'b')]
        pairs += [(v, value['scorer'][k]) for k, v in self.scorer.state_dict().items()]
        if any(not isinstance(v, torch.Tensor) or p.shape != v.shape or p.dtype != v.dtype
               or not torch.isfinite(v).all() for p, v in pairs):
            raise ValueError('v2 checkpoint tensor mismatch')
        with torch.no_grad():
            for parameter, weight in pairs:
                parameter.copy_(weight)
