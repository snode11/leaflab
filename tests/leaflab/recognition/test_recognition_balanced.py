"""Generated tensors only; never load a real checkpoint or image."""
import importlib.util
import pytest
import torch


def core():
    assert importlib.util.find_spec('leaflab.recognition.balanced'), 'v2 guidance core missing'
    from leaflab.recognition import balanced
    return balanced


def manifest():
    rows=[]
    for label, count in zip(('early_blight','late_blight','leaf_mold'),(2,7,3)):
        rows.extend(dict(image_id=f'{label}-{i}',label_id=label,role='fit',split='train',mask=None)
                    for i in range(count))
    rows.append(dict(image_id='dev',label_id='late_blight',role='calibration',split='validation',mask=None))
    return dict(schema='leaflab_automatic_evidence_v1',kind='generated',items=rows)


def test_weights_balance_aggregate_classes_using_fit_only():
    b=core();m=manifest();weights=b.class_weights(m)
    assert weights==dict(early_blight=2.,late_blight=4/7,leaf_mold=4/3)
    m['items'].extend([dict(m['items'][-1],image_id=f'dev{i}') for i in range(50)])
    assert b.class_weights(m)==weights
    assert sum(weights[r['label_id']] for r in m['items'] if r['role']=='fit')==pytest.approx(12)


def test_weights_refuse_missing_class_or_non_training_fit():
    b=core();m=manifest();m['items'][0]['split']='validation'
    with pytest.raises(ValueError):b.class_weights(m)
    m=manifest();m['items']=[r for r in m['items'] if r['label_id']!='early_blight']
    with pytest.raises(ValueError):b.class_weights(m)


def test_mean_one_details_and_untouched_global_context():
    b=core();scores=torch.linspace(0,1,864).reshape(2,432).requires_grad_()
    gate=b.view_gates(scores,'guided',[1,2]).reshape(2,3,144)
    assert torch.equal(gate[:,0],torch.ones(2,144))
    assert torch.allclose(gate.mean(-1),torch.ones(2,3))
    assert gate.min()>=.5 and gate.max()<=1.5 and not gate.requires_grad
    assert torch.equal(gate[0],b.view_gates(scores[:1],'guided',[1]).reshape(3,144))


def test_flat_score_fallback_and_uniform_control_are_exactly_one():
    b=core()
    for value in (0.,.5,1.):
        assert torch.equal(b.view_gates(torch.full((1,432),value),'guided',[2]),torch.ones(1,432))
    assert torch.equal(b.view_gates(torch.rand(2,432),'uniform',[1,2]),torch.ones(2,432))


def test_shuffle_preserves_distribution_and_is_label_free_deterministic():
    b=core();scores=torch.linspace(0,1,432).reshape(1,432)
    actual=b.view_gates(scores,'shuffled',[89]);again=b.view_gates(scores,'shuffled',[89])
    guided=b.view_gates(scores,'guided',[89])
    assert torch.equal(actual,again) and not torch.equal(actual,guided)
    for start in (0,144,288):
        assert torch.equal(actual[:,start:start+144].sort().values,guided[:,start:start+144].sort().values)


@pytest.mark.parametrize('scores', [torch.zeros(1,431),torch.zeros(432),torch.full((1,432),float('nan')),torch.full((1,432),1.1)])
def test_gate_refuses_invalid_geometry_or_scores(scores):
    with pytest.raises(ValueError):core().view_gates(scores,'guided',[1])


def test_weighted_objective_has_correct_gradient_and_no_batch_renormalization():
    b=core();losses=torch.tensor([2.,3.],requires_grad=True)
    weights=b.class_weights(manifest())
    objective=b.weighted_loss(losses,['early_blight','late_blight'],weights)
    assert objective.item()==pytest.approx((4+12/7)/2)
    objective.backward()
    assert torch.allclose(losses.grad,torch.tensor([1.,2/7]))
    assert b.weighted_loss(torch.tensor([2.]),['early_blight'],weights).item()==4
    with pytest.raises(ValueError):b.weighted_loss(losses,['early_blight'],weights)


def test_new_adapter_accepts_above_one_without_weakening_v1_validation():
    b=core();from leaflab.recognition.model import GatedLoRA
    base=torch.nn.Linear(2,2);adapter=b.BalancedLoRA(base,rank=1)
    adapter.set_gate(torch.tensor([[.5,1.5,0.]]))
    with torch.no_grad():adapter.a.fill_(1);adapter.b.fill_(1)
    x=torch.ones(1,3,2)
    expected=base(x)+torch.tensor([[[16.,16.],[48.,48.],[0.,0.]]])
    assert torch.allclose(adapter(x),expected)
    with pytest.raises(ValueError):adapter.set_gate(torch.tensor([[1.6]]))
    with pytest.raises(ValueError):GatedLoRA(torch.nn.Linear(2,2)).set_gate(torch.tensor([[1.1]]))


def test_five_prespecified_conditions_separate_loss_from_spatial_effect():
    b=core()
    assert b.CONDITIONS=={
        'equal_uniform':('uniform',False),'balanced_uniform':('uniform',True),
        'equal_guided':('guided',False),'balanced_guided':('guided',True),
        'balanced_shuffled':('shuffled',True)}
    assert b.SEEDS==(17,29,43)
