"""Post-study checks: generated tensors/metadata only, no real model or image."""
import copy
import importlib.util

import pytest
import torch


def api():
    assert importlib.util.find_spec('leaflab.recognition.guidance_audit'), 'saved-map diagnostic missing'
    from leaflab.recognition import guidance_audit
    return guidance_audit


def row():
    return dict(image_id='generated', width=120, height=80,
                regions=[[0, 0, 60, 30], [60, 40, 120, 80]],
                grid=[[((x+3*y) % 17)/16 for x in range(12)] for y in range(12)],
                label='early_blight', raw='early_blight', uncertainty=None)


def test_metadata_reconstruction_matches_generated_production_gate():
    a = api()
    from leaflab.recognition.balanced import view_gates
    from leaflab.recognition.geometry import crop_grid
    r = row()
    weights = sum(r['grid'], []) + [v for box in r['regions'] for line in
        crop_grid(r['grid'], (r['width'], r['height']), box) for v in line]
    actual = view_gates([weights], 'guided', [17])[0].to(torch.bfloat16).float().tolist()
    recovered = a.reconstruct_gates(r)
    assert recovered['bf16_gates'] == actual
    assert actual[:144] == [1.]*144
    assert len(set(actual[144:])) > 1
    assert recovered['padding_tokens'] > 0


def test_constant_maps_without_padding_become_uniform():
    a = api(); r = row()
    r.update(width=120, height=120, regions=[[0,0,60,60],[60,60,120,120]], grid=[[.5]*12 for _ in range(12)])
    assert a.reconstruct_gates(r)['bf16_gates'] == [1.]*432


@pytest.mark.parametrize('bad', ['nan', 'size', 'box', 'grid'])
def test_reconstruction_rejects_invalid_saved_geometry(bad):
    a = api(); r = row()
    if bad == 'nan': r['grid'][0][0] = float('nan')
    elif bad == 'size': r['width'] = 0
    elif bad == 'box': r['regions'][0][2] = 121
    else: r['grid'].pop()
    with pytest.raises(ValueError): a.reconstruct_gates(r)


def fixture(a):
    return {f'{s}-{c}': dict(predictions=[dict(row(), seed=s, condition=c)])
            for s in a.SEEDS for c in a.CONDITIONS}


def test_saved_grid_is_not_a_disease_score_and_seeds_are_not_photos():
    a = api(); data = fixture(a); out = a.inspect_saved(data)
    assert out['prediction_outcomes'] == 15 and out['distinct_photos'] == 1
    assert out['class_score_field_rows'] == 0
    assert out['score_adjustment_status'] == 'BLOCKED_MISSING_CLASS_SCORES'
    assert out['native_activation_status'] == 'NOT_RECORDED'
    assert out['exact_historical_shuffle_status'] == 'NOT_RECONSTRUCTED'
    assert out['geometry_equal_all_runs']


def test_missing_arm_or_changed_geometry_cannot_pass():
    a = api(); data = fixture(a)
    bad = copy.deepcopy(data); bad.pop('43-balanced_shuffled')
    with pytest.raises(ValueError): a.inspect_saved(bad)
    bad = copy.deepcopy(data); bad['29-balanced_guided']['predictions'][0]['grid'][0][0] = .2
    with pytest.raises(ValueError): a.inspect_saved(bad)


def test_bf16_round_to_nearest_even_matches_generated_torch():
    a = api()
    values = torch.linspace(.5, 1.5, 1001).tolist() + [1.00390625, 1.01171875]
    assert [a.to_bf16(v) for v in values] == torch.tensor(values).bfloat16().float().tolist()


def test_real_gate_hook_changes_generated_adapter_output_and_gradient():
    # Actual production hook and adapter; hand-set generated parameters only.
    from leaflab.recognition.balanced import BalancedLoRA, view_gates
    from leaflab.recognition.balanced_native import BalancedForwardGate
    from leaflab.recognition.geometry import crop_grid
    r = row()
    scores = sum(r['grid'], []) + [v for box in r['regions'] for line in
        crop_grid(r['grid'], (r['width'], r['height']), box) for v in line]
    ids = torch.tensor([[7]+[99]*432+[8]])
    adapter = BalancedLoRA(torch.nn.Linear(2,2, bias=False).to(torch.bfloat16), rank=1)
    with torch.no_grad():
        adapter.base.weight.zero_(); adapter.a.fill_(.5); adapter.b.fill_(.25)
    x = torch.linspace(.1,1,868).reshape(1,434,2).to(torch.bfloat16)
    outputs, gradients, gates = {}, {}, {}
    for mode in ('uniform','guided','shuffled'):
        adapter.zero_grad(set_to_none=True)
        values = view_gates([scores], mode, [17])
        BalancedForwardGate([adapter],99,values)(None,(),dict(input_ids=ids))
        result = adapter(x)
        result.float().square().sum().backward()
        outputs[mode] = result.detach().clone()
        gradients[mode] = adapter.b.grad.detach().clone()
        gates[mode] = values[0].bfloat16()
    for mode in ('uniform','shuffled'):
        assert not torch.equal(outputs['guided'],outputs[mode])
    assert not torch.equal(gradients['guided'],gradients['uniform'])
    for start in (0,144,288):
        assert torch.equal(gates['guided'][start:start+144].sort().values,
                           gates['shuffled'][start:start+144].sort().values)
    assert torch.equal(outputs['guided'][:,:145],outputs['uniform'][:,:145])
    assert torch.equal(outputs['guided'][:,-1],outputs['uniform'][:,-1])
