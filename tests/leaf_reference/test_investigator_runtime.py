"""Acquisition orchestration tests; small tensor model isolates the policy boundary."""
import importlib

import pytest
import torch
from PIL import Image


class TinyExaminer(torch.nn.Module):
    def __init__(self, utility=1.):
        super().__init__()
        self.register_buffer('anchor', torch.zeros(()))
        self.utility = utility
        self.encoded = 0
        self.scorings = 0

    def preview(self, rgb):
        return {'state': torch.zeros(1, 64), 'logits': torch.tensor([[0., 1., 0.]]),
                'tokens': torch.arange(576.).reshape(1, 9, 64)}

    def encode_regions(self, rgb):
        self.encoded += len(rgb)
        return rgb.mean((1, 2, 3))[:, None].expand(-1, 64)

    def update(self, state, pair_features):
        state = state + 1
        return {'state': state, 'logits': torch.stack((state[:, 0],
                    torch.ones(len(state)), torch.zeros(len(state))), dim=1)}

    def score_actions(self, state, tokens, logits):
        self.scorings += 1
        return torch.full((1, 36), self.utility)


def runtime():
    return importlib.import_module('experiments.leaf_reference.investigator_runtime')


def test_runtime_module_exists():
    assert importlib.util.find_spec('experiments.leaf_reference.investigator_runtime') is not None


def test_fixed_trace_keeps_overview_and_reuses_encoded_regions():
    model = TinyExaminer()
    trace = runtime().investigate(model, Image.new('RGB', (800, 500), 'green'),
                                  policy='fixed', max_steps=3, stop_on_nonpositive=False)
    assert len(trace['steps']) == 4
    assert [s['pair_id'] for s in trace['steps']] == [None, 0, 1, 2]
    assert trace['unique_regions'] == [0, 1, 2, 3]
    assert [s.get('new_encodings', 0) for s in trace['steps']] == [0, 2, 1, 1]
    assert model.encoded == 4 and model.scorings == 0
    assert trace['steps'][0]['predicted_label'] != trace['predicted_label']
    assert trace['stop_reason'] == 'budget_exhausted'
    assert trace['manual'] is False


def test_predicted_negative_utility_stops_before_any_crop_acquisition():
    model = TinyExaminer(-.2)
    trace = runtime().investigate(model, Image.new('RGB', (300, 400)), max_steps=3)
    assert len(trace['steps']) == 1 and model.encoded == 0
    assert trace['stop_reason'] == 'nonpositive_utility'
    assert trace['stop_on_nonpositive'] is True


def test_fixed_budget_learned_policy_ignores_negative_utility():
    model = TinyExaminer(-.2)
    trace = runtime().investigate(model, Image.new('RGB', (300, 400)), max_steps=3,
                                  stop_on_nonpositive=False)
    assert len(trace['steps']) == 4
    assert all(s['predicted_utility'] < 0 for s in trace['steps'][1:])
    assert model.scorings == 3


def test_manual_branch_and_empty_manual_are_not_automatic_results():
    for pairs in ([2, 7], []):
        trace = runtime().investigate(TinyExaminer(), Image.new('RGB', (256, 256)),
                                      manual_pairs=pairs)
        assert trace['manual'] is True
        assert trace['stop_reason'] == 'manual_complete'
        assert [s['pair_id'] for s in trace['steps'][1:]] == pairs


def test_random_actions_deterministic_and_do_not_repeat():
    options = dict(policy='random', seed=13, stop_on_nonpositive=False)
    one = runtime().investigate(TinyExaminer(), Image.new('RGB', (300, 300)), **options)
    two = runtime().investigate(TinyExaminer(), Image.new('RGB', (300, 300)), **options)
    ids = [s['pair_id'] for s in one['steps'][1:]]
    assert ids == [s['pair_id'] for s in two['steps'][1:]]
    assert len(set(ids)) == 3


@pytest.mark.parametrize('options', [dict(policy='unknown'), dict(max_steps=4),
    dict(max_steps=True), dict(seed=-1), dict(manual_pairs=[0, 0]),
    dict(manual_pairs=[36]), dict(manual_pairs=[True]),
    dict(manual_pairs=[0, 1], max_steps=1), dict(stop_on_nonpositive='false')])
def test_bad_options_rejected_before_model_work(options):
    model = TinyExaminer()
    with pytest.raises(ValueError):
        runtime().investigate(model, Image.new('RGB', (300, 300)), **options)
    assert model.encoded == 0 and model.scorings == 0


def test_nonfinite_action_scores_fail_instead_of_choosing_arbitrary_region():
    with pytest.raises(ValueError, match='finite'):
        runtime().investigate(TinyExaminer(float('nan')), Image.new('RGB', (256, 256)))


def test_zero_budget_keeps_ambiguous_prediction_in_trace():
    trace = runtime().investigate(TinyExaminer(), Image.new('RGB', (256, 256)), max_steps=0)
    assert len(trace['steps']) == 1
    assert trace['predicted_label'] in trace['labels']
    assert len(trace['scores']) == 3


def test_logit_argmax_survives_rounded_probability_tie():
    from experiments.leaf_reference.investigator_evaluate import validate_trace
    model = TinyExaminer()
    original = model.preview
    def preview(rgb):
        result = original(rgb)
        result['logits'] = torch.tensor([[0., 1e-20, -1.]])
        return result
    model.preview = preview
    trace = runtime().investigate(model, Image.new('RGB', (80, 80)), max_steps=0)
    assert trace['scores'][0] == trace['scores'][1]
    assert trace['predicted_label'] == 'late_blight'
    validate_trace(trace)


def test_bound_image_size_used_for_both_preview_and_crops():
    model = TinyExaminer()
    preview, encode = model.preview, model.encode_regions
    shapes = []
    def checked_preview(rgb):
        shapes.append(tuple(rgb.shape[-2:]))
        return preview(rgb)
    def checked_encode(rgb):
        shapes.append(tuple(rgb.shape[-2:]))
        return encode(rgb)
    model.preview, model.encode_regions = checked_preview, checked_encode
    trace = runtime().investigate(model, Image.new('RGB', (80, 80)), image_size=64,
                                  policy='fixed', max_steps=1)
    assert shapes == [(64,64), (64,64)]
    assert trace['image_size'] == 64
