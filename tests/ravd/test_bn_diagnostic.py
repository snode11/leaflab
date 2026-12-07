import numpy as np
import pytest
import torch
from torch import nn
from analysis.ravd_replay import bn_diagnostic as diag


def test_prediction_comparison_includes_signed_zero_and_dtype():
    data = dict(image_ids=np.array(["a"]), labels=np.array([0]), s_over=np.array([0.0], dtype="f4"),
                pooled=np.array([0.0], dtype="f4"), fused_probs=np.array([1.0], dtype="f4"))
    fields = diag.compare_arrays(data, {**data, "s_over": -data["s_over"], "pooled": data["pooled"].astype("f8")})
    assert not fields["s_over"]["equal"] and not fields["pooled"]["equal"]
    assert fields["fused_probs"]["equal"]
    with pytest.raises(ValueError):
        diag.compare_arrays({}, data)


def test_calibration_uses_full_batches_and_tracks_the_dropped_tail():
    model = nn.Sequential(nn.BatchNorm2d(3, momentum=0.1), nn.Dropout(0.9))
    bn, dropout = model
    with torch.no_grad():
        bn.running_mean.fill_(76)
        bn.running_var.fill_(42)
        bn.num_batches_tracked.fill_(100)
    before = [p.clone() for p in model.parameters()]
    calls = []
    model.register_forward_pre_hook(lambda m, args: calls.append((m.training, bn.training, dropout.training,
                                                                  torch.is_grad_enabled())))
    ids = list(map(str, range(26)))
    batches = [dict(image_ids=ids[:12], views=torch.zeros(12, 3, 2, 2)),
               dict(image_ids=ids[12:24], views=torch.full((12, 3, 2, 2), 4.0))]
    result = diag.recalibrate(model, batches, ids, torch.device("cpu"))
    assert calls == [(False, True, False, False)] * 2
    assert result["batches"] == 2 and result["last_batch_size"] == 12
    assert result["dropped_image_ids"] == ids[24:] and result["images"] == 24
    torch.testing.assert_close(bn.running_mean, torch.full((3,), 2.0), rtol=0, atol=0)
    assert torch.count_nonzero(bn.running_var) == 0 and bn.num_batches_tracked == 2
    assert all(torch.equal(p, old) and not p.requires_grad for p, old in zip(model.parameters(), before))
    assert all(not m.training for m in model.modules())


def test_e4_replay_preserves_all_crop_buffers_across_batches_and_validation():
    from experiments.ravd import evaluate, single_flip, single_region, students

    torch.manual_seed(17)
    torch.set_num_threads(2)
    options = single_flip.student_options({"recipe": single_flip.MODERN, "trainable_stages": 0})
    model = students.build_student(100, "mobilenet_v3_large", **options).train()
    layers = [m for m in model.modules() if isinstance(m, nn.modules.batchnorm._BatchNorm)]
    calls, before = [], []

    def capture(m, inputs):
        mode = "val" if not m.training else ("overview" if inputs[0].shape[0] == 2 else "crop")
        calls.append(mode)
        assert all(layer.training == (mode == "overview") for layer in layers)
        before[:] = [(b.running_mean.clone(), b.running_var.clone(), int(b.num_batches_tracked)) for b in layers]

    def compare(m, inputs, output):
        updates = calls[-1] == "overview"
        for layer, (mean, var, count) in zip(layers, before):
            assert torch.equal(mean, layer.running_mean) != updates
            assert torch.equal(var, layer.running_var) != updates
            assert int(layer.num_batches_tracked) == count + int(updates)

    model.register_forward_pre_hook(capture)
    model.register_forward_hook(compare)
    with torch.no_grad():
        for _ in range(2):
            views = torch.randn(2, 1, 3, 64, 64)
            batch = {"views": views, "crop_views": torch.randn(2, 9, 3, 64, 64),
                     "region_targets": torch.rand(2, 9, 100).softmax(-1)}
            single_region.replay_loss(model, batch)
            assert all(b.training for b in layers)
        evaluate.evaluate_model(model, [{"views": views, "y": torch.tensor([0, 1]), "image_ids": ["a","b"]}], "cpu")
    assert calls == ["overview", "crop", "overview", "crop", "val"]
    assert layers and all(not b.training for b in layers)
