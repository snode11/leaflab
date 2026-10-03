"""Bounded CPU benchmark wrapper; no trained weights or data in tests."""
import importlib
import importlib.util

import pytest


def module():
    name='experiments.leaf_reference.deployment_cpu'
    assert importlib.util.find_spec(name), 'deployment CPU wrapper required'
    return importlib.import_module(name)


def test_fixed_warmup_repeats_batch_parity_and_state_restore(tmp_path,monkeypatch):
    import torch
    m=module();checkpoint=tmp_path/'selected.pt';checkpoint.write_bytes(b'checkpoint')
    image=tmp_path/'source.png';image.write_bytes(b'image');calls=[]
    class Model:
        def __call__(self,views):
            calls.append(len(views))
            return {'fusion_probs':torch.tensor([[.2,.3,.5]]).repeat(len(views),1)}
    def load(path,*,device):
        assert device=='cpu'
        return Model(),dict(checkpoint_sha256=m._sha(path),arm='finetune',config={'seed':20260926},
                           total_parameters=123,parameter_count=45,labels=['early_blight','late_blight','leaf_mold'])
    monkeypatch.setattr(m,'load_cross_source',load)
    monkeypatch.setattr(m,'_views',lambda records,*args:torch.zeros(len(records),10,3,224,224))
    old=torch.get_num_threads();rng=torch.get_rng_state().clone()
    result=m.benchmark(checkpoint,image)
    assert calls==[1]*23+[2]
    assert result['warmup_repeats']==3 and result['repeats']==20
    assert len(result['latency_seconds'])==20 and result['batch_parity_max_abs_diff']==0
    assert result['probabilities']==pytest.approx([.2,.3,.5])
    assert torch.equal(rng,torch.get_rng_state()) and torch.get_num_threads()==old


def test_changed_image_rejected(tmp_path,monkeypatch):
    import torch
    m=module();checkpoint=tmp_path/'selected.pt';checkpoint.write_bytes(b'checkpoint')
    image=tmp_path/'source.png';image.write_bytes(b'image')
    class Model:
        def __call__(self,views):
            image.write_bytes(b'changed')
            return {'fusion_probs':torch.tensor([[.2,.3,.5]]).repeat(len(views),1)}
    monkeypatch.setattr(m,'load_cross_source',lambda path,**kwargs:(Model(),dict(checkpoint_sha256=m._sha(path))))
    monkeypatch.setattr(m,'_views',lambda records,*args:torch.zeros(len(records),10,3,224,224))
    with pytest.raises(ValueError,match='changed'):m.benchmark(checkpoint,image)
