"""Generated-only timing-probe contract; never loads a pretrained model."""
from contextlib import nullcontext
from types import SimpleNamespace
import importlib.util
import torch
import pytest


def test_probe_times_one_batch_without_updating_weights():
    assert importlib.util.find_spec('leaflab.recognition.diagnostics'), 'bounded timing probe missing'
    from leaflab.recognition.diagnostics import measure_batch
    layer = torch.nn.Linear(3, 5)
    initial = {k: v.detach().clone() for k, v in layer.state_dict().items()}
    class Tiny:
        runtime = SimpleNamespace(model=layer)
        def scored_views(self, image):
            return None, ([image], [0.5], [])
        def encode_batch(self, batches, answers):
            return {'value': torch.stack([b[0] for b in batches]),
                    'labels': torch.tensor([[-100, 1, 2]] * len(batches))}
        def gates(self, weights): return nullcontext()
    class Model(torch.nn.Module):
        def forward(self, value, use_cache):
            assert use_cache is False
            return SimpleNamespace(logits=layer(value))
    tiny = Tiny(); tiny.runtime = SimpleNamespace(model=Model())
    events = []
    result = measure_batch(tiny, [torch.ones(3, 3)] * 2, ['x'] * 2,
                           synchronize=lambda: None, report=events.append)
    assert set(result['seconds']) == {'views', 'encode', 'forward', 'loss', 'backward'}
    assert len(result['losses']) == 2 and len(events) == 5
    assert all(v >= 0 for v in result['seconds'].values())
    assert layer.weight.grad is not None
    assert all(torch.equal(initial[k], v) for k, v in layer.state_dict().items())
    with pytest.raises(ValueError): measure_batch(tiny, [], [], synchronize=lambda: None)
    with pytest.raises(ValueError): measure_batch(tiny, [None] * 9, ['x'] * 9, synchronize=lambda: None)
