"""Only the operator recipe is tested; no native source pixels/models."""
import importlib.util
from pathlib import Path
import pytest

path = Path(__file__).parents[3] / 'scripts/collection_feature_acceptance.py'
spec = importlib.util.spec_from_file_location('collection_acceptance_recipe', path)
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

def test_exact_smoke_order_and_count():
    calls = []
    class Session:
        def __enter__(self): return self
        def __exit__(self, *args): pass
        def __init__(self, role):
            self.role = role
            self._native = dict(accepted_encode_image=lambda b: [1., 0.], classifier=lambda b: {'prediction': b.hex()})
        def encode_image(self, data, *, reflected=False): return [1., 0.]
    def attempt(role, item, action, function):
        calls.append((role, item, action)); return function()
    results = m.parity_recipe(Session, [('a', b'a'), ('b', b'b')], attempt)
    assert len(calls) == 18
    assert [sum(r == role for r, _, _ in calls) for role in ('vlm', 'initialization', 'specialist')] == [6, 4, 8]
    assert all(row['passed'] for row in results)

def test_parity_mismatch_aborts_without_retries():
    calls = []
    class Session:
        def __enter__(self): return self
        def __exit__(self, *args): pass
        def __init__(self, role): self._native = dict(accepted_encode_image=lambda b: [0., 1.])
        def encode_image(self, data, *, reflected=False): return [1., 0.]
    def attempt(role, item, action, function): calls.append(action); return function()
    with pytest.raises(ValueError, match='parity'):
        m.parity_recipe(Session, [('a', b'a'), ('b', b'b')], attempt)
    assert len(calls) == 3
