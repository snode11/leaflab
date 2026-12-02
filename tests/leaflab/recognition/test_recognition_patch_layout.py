"""Generated tensors: keep patch Conv3d weights and mathematics, change layout."""
import torch
import pytest
from types import SimpleNamespace


def test_patch_layout_keeps_parameter_objects_values_and_convolution():
    from leaflab.recognition import assets
    assert hasattr(assets, 'optimize_patch_layout'), 'Qwen Conv3d layout workaround missing'
    torch.manual_seed(19)
    conv = torch.nn.Conv3d(3, 8, (2, 4, 4), stride=(2, 4, 4)).double()
    conv.requires_grad_(False)
    patch = SimpleNamespace(proj=conv)
    model = SimpleNamespace(model=SimpleNamespace(visual=SimpleNamespace(patch_embed=patch)))
    inputs = torch.randn(6, 3, 2, 4, 4, dtype=torch.float64)
    expected = conv(inputs)
    original = {k: v.clone() for k, v in conv.state_dict().items()}
    parameter = conv.weight
    assets.optimize_patch_layout(model)
    hooks = len(conv._forward_pre_hooks)
    assets.optimize_patch_layout(model)
    assert len(conv._forward_pre_hooks) == hooks == 1
    assert patch.proj is conv and conv.weight is parameter
    assert conv.weight.is_contiguous(memory_format=torch.channels_last_3d)
    assert all(torch.equal(original[k], v) for k, v in conv.state_dict().items())
    torch.testing.assert_close(conv(inputs), expected, rtol=1e-12, atol=1e-12)
    assert all(not p.requires_grad for p in conv.parameters())
    with pytest.raises(ValueError): assets.optimize_patch_layout(SimpleNamespace())


def test_execution_records_layout_separately_from_earlier_conditions():
    from leaflab.recognition import training
    assert hasattr(training,'execution_tag'), 'Layout execution provenance missing'
    recognizer=SimpleNamespace(backward_batch=lambda:None,runtime=SimpleNamespace(model=SimpleNamespace()))
    assert training.execution_tag(recognizer)=='microbatch8_equal_image_loss_no_recompute_v3'
    recognizer.runtime.model._leaflab_patch_layout='channels_last_3d'
    assert training.execution_tag(recognizer)=='microbatch8_equal_image_loss_channels_last_3d_v4'


def test_frozen_patch_projection_uses_same_weights_and_fp32_accumulation():
    from leaflab.recognition import assets
    assert hasattr(assets,'optimize_patch_projection'), 'Exact patch matrix projection missing'
    torch.manual_seed(19)
    conv=torch.nn.Conv3d(3,8,(2,4,4),stride=(2,4,4)).double().requires_grad_(False)
    patch=SimpleNamespace(proj=conv)
    model=SimpleNamespace(model=SimpleNamespace(visual=SimpleNamespace(patch_embed=patch)))
    x=torch.randn(6,3,2,4,4,dtype=torch.float64)
    expected=conv(x);parameter=conv.weight;original=parameter.clone()
    assets.optimize_patch_projection(model);assets.optimize_patch_projection(model)
    assert patch.proj is conv and parameter is conv.weight and torch.equal(original,parameter)
    torch.testing.assert_close(conv(x),expected,rtol=1e-12,atol=1e-12)
    assert model._leaflab_patch_layout=='linear_fp32_accumulation'
    from leaflab.recognition.training import execution_tag
    assert execution_tag(SimpleNamespace(backward_batch=lambda:None,runtime=SimpleNamespace(model=model)))=='microbatch8_equal_image_loss_linear_patch_fp32_v4'
    conv=conv.bfloat16();x=x.bfloat16()
    expected=torch.nn.functional.linear(x.flatten(1).float(),conv.weight.flatten(1).float(),conv.bias.float()).bfloat16()
    assert torch.equal(conv(x).flatten(1),expected)
    with pytest.raises(ValueError):conv(torch.zeros(1,3,4,8,8,dtype=torch.bfloat16))
