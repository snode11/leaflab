"""Differentiable author-DINO suffix, ordinary P head and immutable L2-SP anchor.

Importing this module does not import torch or construct/load a model.
"""
import hashlib
import math


def state_sha256(state):
    """Bind names, dtype, shape and tensor bytes without pickle representation."""
    digest = hashlib.sha256()
    for name, tensor in sorted(state.items()):
        digest.update(repr((name, str(tensor.dtype), tuple(tensor.shape))).encode())
        digest.update(tensor.detach().cpu().contiguous().numpy().tobytes())
    return digest.hexdigest()


def _parameter_shapes(dimension):
    d = dimension
    shapes = {'cls_token': (1,1,d), 'pos_embed': (1,1370,d), 'mask_token': (1,d),
              'patch_embed.proj.weight': (d,3,14,14), 'patch_embed.proj.bias': (d,),
              'norm.weight': (d,), 'norm.bias': (d,)}
    block = {'norm1.weight':(d,), 'norm1.bias':(d,), 'attn.qkv.weight':(3*d,d),
             'attn.qkv.bias':(3*d,), 'attn.proj.weight':(d,d), 'attn.proj.bias':(d,),
             'ls1.gamma':(d,), 'norm2.weight':(d,), 'norm2.bias':(d,),
             'mlp.fc1.weight':(4*d,d), 'mlp.fc1.bias':(4*d,),
             'mlp.fc2.weight':(d,4*d), 'mlp.fc2.bias':(d,), 'ls2.gamma':(d,)}
    for index in range(12):
        shapes.update({f'blocks.{index}.{name}':shape for name,shape in block.items()})
    return shapes


def validate_encoder(encoder, *, engineering):
    import torch
    from torch import nn
    if type(engineering) is not bool:
        raise ValueError('explicit engineering marker required')
    d = getattr(encoder, 'embed_dim', None)
    if (type(d) is not int or d < 1 or (not engineering and d != 384)
            or getattr(encoder, 'chunked_blocks', None) is not False
            or getattr(encoder, 'num_register_tokens', None) != 0
            or getattr(encoder, 'n_blocks', None) != 12):
        raise ValueError('original nonchunked twelve-block no-register DINO required')
    shapes = _parameter_shapes(d)
    params = dict(encoder.named_parameters())
    if set(params) != set(shapes) or set(encoder.state_dict()) != set(shapes):
        raise ValueError('exact author encoder parameter names required')
    for name, param in params.items():
        if tuple(param.shape) != shapes[name] or param.dtype != torch.float32 or not torch.isfinite(param).all():
            raise ValueError('finite FP32 author parameter shapes required')
    norms = ['norm'] + [f'blocks.{i}.norm{n}' for i in range(12) for n in (1,2)]
    for name in norms:
        norm = encoder.get_submodule(name)
        if not isinstance(norm, nn.LayerNorm) or norm.normalized_shape != (d,) or norm.eps != 1e-6:
            raise ValueError('author norm LayerNorm dimension/epsilon required')
    return tuple(sorted(n for n in params if n.startswith(('blocks.8.','blocks.9.',
                                                           'blocks.10.','blocks.11.','norm.'))))


def build_model(encoder, *, seed, engineering=False):
    import torch
    from torch import nn
    from ..leaf_refinement.model import build_head
    names = validate_encoder(encoder, engineering=engineering)

    class AdaptationModel(nn.Module):
        def __init__(self):
            super().__init__()
            self.encoder = encoder
            self.head = build_head('P', seed)
            self.engineering = engineering
            self.trainable_encoder_names = names
            for name, param in self.encoder.named_parameters():
                param.requires_grad_(name in names)
            # Deliberately NOT registered buffers: checkpoint restoration must
            # never replace theta0 with the learned encoder or payload values.
            self._anchor = {n:p.detach().cpu().clone() for n,p in self.encoder.named_parameters() if n in names}
            self.anchor_sha256 = state_sha256(self._anchor)
            self.frozen_prefix_sha256 = self.prefix_sha256()
            self.train()

        def train(self, mode=True):
            super().train(mode)
            self.encoder.eval()  # eval disables stochastic layers, not autograd.
            return self

        def _apply(self, fn, recurse=True):
            super()._apply(fn, recurse=recurse)
            # Move detached originals once alongside the model, never capture
            # learned weights and never serialize anchors in a checkpoint.
            self._anchor = {name:fn(value).detach() for name,value in self._anchor.items()}
            return self

        def forward(self, image):
            if (not isinstance(image,torch.Tensor) or image.dtype != torch.float32
                    or image.ndim != 4 or tuple(image.shape[1:]) != (3,280,280)
                    or not torch.isfinite(image).all()):
                raise ValueError('finite FP32 Bx3x280x280 pixels required')
            self.encoder.eval()
            tokens = self.encoder.forward_features(image)
            return self.head(tokens['x_norm_clstoken'], tokens['x_norm_patchtokens'])

        def prefix_sha256(self):
            return state_sha256({n:p for n,p in self.encoder.state_dict().items() if n not in names})

        def check_invariants(self):
            if state_sha256(self._anchor) != self.anchor_sha256:
                raise ValueError('immutable original anchor changed')
            if self.prefix_sha256() != self.frozen_prefix_sha256:
                raise ValueError('frozen prefix changed')
            if tuple(sorted(n for n,p in self.encoder.named_parameters() if p.requires_grad)) != names:
                raise ValueError('encoder trainability changed')

        def anchor_penalty(self, coefficient):
            if type(coefficient) not in (int,float) or not math.isfinite(coefficient) or coefficient < 0:
                raise ValueError('finite nonnegative anchor coefficient required')
            params = dict(self.encoder.named_parameters())
            return (coefficient/2) * sum((params[n]-self._anchor[n]).square().sum() for n in names)

        def optimizer_groups(self):
            params = dict(self.encoder.named_parameters())
            return [dict(params=[params[n] for n in names],lr=1e-5,weight_decay=0),
                    dict(params=list(self.head.parameters()),lr=.001,weight_decay=.0001)]

    return AdaptationModel()
