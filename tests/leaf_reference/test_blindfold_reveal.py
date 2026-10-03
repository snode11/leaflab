"""Headless evidence panels from actual supplied arrays, never generated repairs."""
import importlib
import math

import numpy as np
import pytest


def fixture():
    rgb = np.zeros((3,224,224), dtype=np.float32)
    masked = np.zeros((16,3,56,56), dtype=np.float32)
    masked[:,:,14:42,14:42] = .5
    targets = np.zeros((16,3,16,16), dtype=np.float32)
    predictions = np.zeros((16,3,3,16,16), dtype=np.float32)
    predictions[:,0] = .1; predictions[:,1] = .2; predictions[:,2] = .3
    errors = np.abs(predictions-targets[:,None]).mean(axis=(2,3,4)).tolist()
    means = np.array(errors).mean(axis=0).tolist()
    exp = [math.exp(-x/.05) for x in means]
    row = dict(schema_version=1,method_id='blindfold_leaf_v1',condition='blindfold_combined',
               synthetic=True, image_id='generated-0', status='valid', predicted_label='early_blight',
               probabilities=[x/sum(exp) for x in exp], tile_errors=errors,class_errors=means,
               context_tile_errors=errors,context_class_errors=means)
    return rgb,masked,targets,predictions,row


def test_faithful_static_panel_and_immutable_publication(tmp_path):
    module = importlib.import_module('experiments.leaf_reference.blindfold_reveal')
    values = fixture()
    output = tmp_path/'panel.html'
    module.write_reveal(output, *values, trained=False)
    raw = output.read_bytes()
    text = raw.decode()
    assert 'SYNTHETIC / UNTRAINED' in text
    assert text.count('data:image/png;base64,') == 97  # original + 16×6 columns
    assert 'not realistic alternative diseases' in text
    module.write_reveal(output, *values, trained=False)
    assert output.read_bytes() == raw
    with pytest.raises(ValueError): module.write_reveal(output, *values, trained=True)
    assert output.read_bytes() == raw


@pytest.mark.parametrize('fault', ['masked','target','prediction','scores','synthetic','shape'])
def test_inconsistent_evidence_refuses_before_output(tmp_path,fault):
    module = importlib.import_module('experiments.leaf_reference.blindfold_reveal')
    rgb,masked,targets,predictions,row = fixture()
    if fault == 'masked': masked[0,0,14,14] = 0
    if fault == 'target': targets[0,0,0,0] = 1
    if fault == 'prediction': predictions[0,0] = .9
    if fault == 'scores': row['class_errors'][0] = .9
    if fault == 'synthetic': row['synthetic'] = 'true'
    if fault == 'shape': predictions = predictions[:2]
    output = tmp_path/'panel.html'
    with pytest.raises(ValueError):
        module.write_reveal(output,rgb,masked,targets,predictions,row,trained=False)
    assert not output.exists()


def test_public_b_geometry_nonuniform_generated_image(tmp_path):
    import torch
    from experiments.leaf_reference.blindfold import mask_and_targets, score_patches
    module = importlib.import_module('experiments.leaf_reference.blindfold_reveal')
    torch.set_num_threads(1)
    rgb = torch.linspace(0,1,3*224*224).reshape(1,3,224,224)
    masked, targets = mask_and_targets(rgb)
    predictions = torch.stack((targets,torch.zeros_like(targets),torch.ones_like(targets)),dim=2)
    output = score_patches(predictions,targets)
    _,_,_,_,row = fixture()
    row.update(class_errors=output['class_errors'][0].tolist(), tile_errors=output['tile_errors'][0].tolist(),
               context_class_errors=output['class_errors'][0].tolist(),context_tile_errors=output['tile_errors'][0].tolist(),
               probabilities=output['logits'].softmax(-1)[0].tolist())
    module.write_reveal(tmp_path/'panel.html',rgb[0].numpy(),masked[0].numpy(),
                        targets[0].numpy(),predictions[0].numpy(),row,trained=False)


@pytest.mark.parametrize('case', ['rounded_mean_tie','rounded_softmax_tie'])
def test_reveal_saved_float32_error_winner(tmp_path,case):
    import torch
    from experiments.leaf_reference.blindfold import score_patches
    module = importlib.import_module('experiments.leaf_reference.blindfold_reveal')
    rgb,masked,targets,_,row = fixture()
    if case == 'rounded_mean_tie':
        predictions = torch.full((1,16,3,3,16,16),.5)
        predictions[:,:,2] = .6
        predictions[0,0,0] = torch.nextafter(torch.tensor(.5),torch.tensor(1.))
        out = score_patches(predictions,torch.from_numpy(targets)[None])
        errors = out['class_errors'][0]
        tiles = out['tile_errors'][0].tolist()
    else:
        errors = torch.tensor([0.009999999776482582,0.009999998845160007,1.0])
        predictions = errors[None,None,:,None,None,None].expand(1,16,3,3,16,16).clone()
        tiles = [errors.tolist() for _ in range(16)]
    choice = errors.argmin().item()
    row.update(class_errors=errors.tolist(),tile_errors=tiles,
               context_class_errors=errors.tolist(),context_tile_errors=tiles,
               predicted_label=('early_blight','late_blight','leaf_mold')[choice],
               probabilities=(-errors/.05).softmax(-1).tolist())
    module.write_reveal(tmp_path/'near-tie.html',rgb,masked,targets,predictions[0].numpy(),row,trained=False)
    assert ('decision: '+row['predicted_label']) in (tmp_path/'near-tie.html').read_text()
