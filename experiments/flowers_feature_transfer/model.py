"""Training-only signed projection over the authenticated, unchanged Compact."""
import hashlib


def projector_seed(seed):
    if seed not in (17, 29, 43):
        raise ValueError('declared fitted seed required')
    return int.from_bytes(hashlib.sha256(f'flowers-feature-projector-v1|{seed}'.encode()).digest()[:4], 'big')


def attach_projector(base, *, seed):
    import torch
    from torch import nn

    class FeatureCompact(nn.Module):
        def __init__(self):
            super().__init__()
            self.base = base
            with torch.random.fork_rng(devices=[]):
                # torch.manual_seed also touches CUDA; seed CPU only here.
                torch.random.default_generator.manual_seed(projector_seed(seed))
                self.projector = nn.Linear(576, 768, bias=False)

        def forward(self, x, *, feature_active=None):
            if feature_active is None:
                feature_active = self.training
            if not feature_active:
                return self.base(x)  # Exact B path, including lambda-zero checks.
            if x.ndim != 5 or x.shape[1:3] != (10, 3) or x.dtype != torch.float32:
                raise ValueError('normalized float32 ten-view input required')
            features = self.base.encoder(x.flatten(0, 1)).reshape(len(x), 10, 576)
            outputs = self.base.from_features(features)
            return dict(outputs, student_features=features, projected_features=self.projector(features))

        def optimizer_groups(self):
            groups = self.base.optimizer_groups()
            groups[0]['params'] = list(groups[0]['params']) + list(self.projector.parameters())
            return groups

    return FeatureCompact()


def deployment_model(model):
    return model.base if hasattr(model, 'projector') else model


def deployment_state(model):
    return {key: value.detach().cpu().clone() for key, value in deployment_model(model).state_dict().items()}
