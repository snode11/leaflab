"""Tiny generated torch tensors only. Never deserialize a real checkpoint/NPZ."""
import copy
import importlib
import math
from pathlib import Path

import pytest
import torch


def module(name):
    path = 'experiments.flowers_feature_transfer.' + name
    assert (Path(__file__).resolve().parents[2] / 'experiments/flowers_feature_transfer' / (name + '.py')).is_file(), 'Missing generated-testable ' + name
    return importlib.import_module(path)


def test_feature_distance_has_positive_sign_once_only_reduction_and_detached_teacher():
    objective = module('objective')
    student = torch.zeros(2, 10, 768, requires_grad=True)
    teacher = torch.zeros_like(student, requires_grad=True)
    with torch.no_grad():
        student[..., 0] = 1
        teacher[..., 1] = 1
    loss = objective.feature_distance(student, teacher)
    assert loss.item() == 1
    loss.backward()
    assert student.grad is not None and teacher.grad is None
    assert torch.isfinite(student.grad).all()
    assert objective.feature_distance(student.detach(), student.detach()).item() == 0
    assert objective.feature_distance(student.detach(), -student.detach()).item() == 2
    assert objective.feature_distance(student.detach().repeat(3, 1, 1), teacher.detach().repeat(3, 1, 1)).item() == 1
    tiny = torch.full((1, 10, 768), 1e-12)
    assert torch.isfinite(objective.feature_distance(tiny, torch.zeros_like(tiny)))
    with pytest.raises(ValueError):
        objective.feature_distance(torch.zeros(1, 9, 768), torch.zeros(1, 9, 768))


class TinyCompact(torch.nn.Module):
    """Generated mechanics stand-in, not the real architecture or scientific evidence."""
    def __init__(self):
        super().__init__()
        self.encoder = torch.nn.Sequential(torch.nn.Flatten(), torch.nn.Linear(12, 576))
        self.head = torch.nn.Linear(576, 102)
    def from_features(self, features):
        logits = self.head(features)
        overview, detail = logits[:, 0], logits[:, 1:].mean(1)
        return dict(overview_logits=overview, region_logits=logits[:, 1:], detail_logits=detail,
                    probabilities=.5 * (overview.softmax(-1) + detail.softmax(-1)))
    def forward(self, x):
        return self.from_features(self.encoder(x.flatten(0, 1)).reshape(len(x), 10, 576))
    def optimizer_groups(self):
        return [dict(params=list(self.head.parameters()), lr=.001),
                dict(params=list(self.encoder.parameters()), lr=.0001)]


def test_projector_is_signed_shared_bias_free_and_rng_isolated_with_exact_base_export():
    model = module('model')
    torch.manual_seed(17)
    base = TinyCompact()
    before = copy.deepcopy(base.state_dict())
    rng = torch.get_rng_state().clone()
    wrapped = model.attach_projector(base, seed=17)
    assert torch.equal(rng, torch.get_rng_state()), 'projector must not change base or loader RNG'
    assert wrapped.projector.weight.shape == (768, 576) and wrapped.projector.bias is None
    assert sum(p.numel() for p in wrapped.projector.parameters()) == 442368
    assert all(torch.equal(base.state_dict()[k], value) for k, value in before.items())
    other = model.attach_projector(copy.deepcopy(base), seed=17)
    assert torch.equal(wrapped.projector.weight, other.projector.weight)
    x = torch.randn(2, 10, 3, 2, 2)
    out = wrapped(x, feature_active=True)
    assert out['student_features'].shape == (2, 10, 576)
    assert out['projected_features'].shape == (2, 10, 768)
    assert torch.equal(wrapped(x, feature_active=False)['probabilities'], base(x)['probabilities'])
    assert torch.equal(out['probabilities'], base(x)['probabilities'])
    exported = model.deployment_state(wrapped)
    assert set(exported) == set(before) and not any('projector' in k for k in exported)
    groups = wrapped.optimizer_groups()
    assert [g['lr'] for g in groups] == [.001, .0001]
    assert {id(p) for p in wrapped.projector.parameters()} <= {id(p) for p in groups[0]['params']}


def test_projector_initialization_never_reseeds_cuda_even_on_a_cpu_constructor(monkeypatch):
    model = module('model')
    base = TinyCompact()
    def forbidden(_seed):
        raise AssertionError('projector must not touch CUDA/global sample RNG')
    monkeypatch.setattr(torch.cuda, 'manual_seed_all', forbidden)
    model.attach_projector(base, seed=17)


def test_evaluation_uses_the_unchanged_base_without_executing_the_train_only_projection(monkeypatch):
    model = module('model')
    base = TinyCompact()
    wrapped = model.attach_projector(base, seed=17).eval()
    def forbidden(*_args, **_kwargs):
        raise AssertionError('projector must not execute during validation/deployment')
    monkeypatch.setattr(wrapped.projector, 'forward', forbidden)
    x = torch.randn(1, 10, 3, 2, 2)
    assert torch.equal(wrapped(x)['probabilities'], base(x)['probabilities'])


def test_lambda_zero_is_exact_B_without_projector_or_teacher_feature_execution():
    objective = module('objective')
    base = torch.tensor(3., requires_grad=True)
    calls = []
    def source(outputs, labels, global_logits, view_logits, condition, ids, epoch):
        calls.append(condition)
        return dict(total=base * 2, supervised=base, kd=base, view=base, relative=base * 0)
    control = objective.objective({}, None, None, None, None, 'B', [1], 1, source_objective=source)
    feature = objective.objective({}, None, None, None, object(), 'F', [1], 1, source_objective=source, feature_weight=0.)
    assert calls == ['view_matched', 'view_matched']
    assert torch.equal(control['total'], feature['total'])
    assert torch.equal(torch.autograd.grad(control['total'], base)[0], torch.autograd.grad(feature['total'], base)[0])


def test_f_omits_R_C_uses_exact_source_relative_and_feature_targets_are_the_only_shuffled_input():
    objective = module('objective')
    outputs = dict(projected_features=torch.randn(2, 10, 768, requires_grad=True))
    features = torch.randn(2, 10, 768, requires_grad=True)
    global_logits, view_logits = object(), object()
    calls = []
    def source(out, labels, global_t, views_t, condition, ids, epoch):
        assert global_t is global_logits and views_t is view_logits
        calls.append(condition)
        value = outputs['projected_features'].sum() * 0 + 1
        return dict(total=value, supervised=value, kd=value, view=value, relative=value if condition == 'relative' else value * 0)
    candidate = objective.objective(outputs, None, global_logits, view_logits, features, 'F', [1, 2], 5, source_objective=source)
    assert candidate['feature_coefficient'] == .25
    assert torch.allclose(candidate['total'], candidate['base_total'] + .25 * candidate['feature'])
    objective.objective(outputs, None, global_logits, view_logits, None, 'C', [1, 2], 5, source_objective=source)
    objective.objective(outputs, None, global_logits, view_logits, features.flip(0), 'F_shuffle', [1, 2], 5, source_objective=source)
    assert calls == ['view_matched', 'relative', 'view_matched']
    candidate['total'].backward()
    assert features.grad is None
