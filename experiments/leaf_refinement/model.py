"""Exact first/second-moment heads. Torch is imported only on explicit use."""

LABELS = ('early_blight', 'late_blight', 'leaf_mold')
ARMS = ('P', 'A', 'M')
EPSILON = 1e-6


def validate_tokens(cls_tokens, patch_tokens):
    import torch
    if (not isinstance(cls_tokens, torch.Tensor) or not isinstance(patch_tokens, torch.Tensor)
            or cls_tokens.ndim != 2 or cls_tokens.shape[1] != 384
            or patch_tokens.shape != (cls_tokens.shape[0], 400, 384)
            or cls_tokens.shape[0] < 1 or cls_tokens.dtype != torch.float32
            or patch_tokens.dtype != torch.float32 or cls_tokens.device != patch_tokens.device
            or not torch.isfinite(cls_tokens).all() or not torch.isfinite(patch_tokens).all()):
        raise ValueError('finite FP32 Bx384 / Bx400x384 tokens on one device required')


def normalize(value):
    return value / value.norm(dim=-1, keepdim=True).clamp_min(EPSILON)


def reference_features(cls_tokens, patch_tokens):
    import torch
    validate_tokens(cls_tokens, patch_tokens)
    return normalize(torch.cat((normalize(cls_tokens), normalize(normalize(patch_tokens).mean(1))), -1))


def build_head(arm: str, seed: int):
    import torch
    from torch import nn
    if arm not in ARMS or type(seed) is not int or not 0 <= seed < 2**63:
        raise ValueError('arm P/A/M and nonnegative integer seed required')

    class MomentHead(nn.Module):
        def __init__(self):
            super().__init__()
            self.arm = arm
            if arm != 'P':
                self.projection = nn.Linear(384, 32, bias=False)
            self.classifier = nn.Linear(768 if arm == 'P' else 448, 3)

        def forward(self, cls_tokens, patch_tokens):
            validate_tokens(cls_tokens, patch_tokens)
            c, z = normalize(cls_tokens), normalize(patch_tokens)
            if self.arm == 'P':
                features = torch.cat((c, normalize(z.mean(1))), -1)
            else:
                q = self.projection(z)
                mu = q.mean(1)
                moment = mu.square() if self.arm == 'A' else (q - mu[:, None]).square().mean(1)
                features = torch.cat((c, normalize(mu), normalize(moment)), -1)
            result = self.classifier(features)
            if not torch.isfinite(result).all():
                raise ValueError('nonfinite head logits')
            return result

    with torch.random.fork_rng(devices=[]):
        torch.manual_seed(seed)
        return MomentHead().float()
