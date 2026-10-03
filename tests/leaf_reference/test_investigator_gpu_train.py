"""CPU engineering verification; actual CUDA round trip skips without hardware."""
import hashlib
import importlib
import importlib.util
import json
from pathlib import Path
import runpy

import pytest


def mod():
    name='experiments.leaf_reference.investigator_gpu_train'
    assert importlib.util.find_spec(name), 'GPU-capable investigator trainer missing'
    return importlib.import_module(name)


def fixture(root):
    return runpy.run_path(str(Path(__file__).with_name('test_investigator_train.py')))['fixture'](root)


def config():
    return dict(encoder_weights=None,epochs=1,policy_epochs=1,batch_size=6,image_size=64,
                threads=1,seed=20260924,device='cpu',synthetic=True)


@pytest.fixture(scope='module')
def checkpoint(tmp_path_factory):
    retained=[]
    def create():
        if not retained:
            t=mod(); root=tmp_path_factory.mktemp('gpu-investigator-generated')
            source=fixture(root); result=t.fit_investigator(source,root/'fit',**config())
            assert result['complete'] and not result['resume_supported']
            retained.append(root)
        return retained[0]
    return create


def test_cpu_actual_two_stage_and_portable_state(checkpoint):
    import torch
    t=mod(); root=checkpoint()
    model,metadata=t.load_investigator_checkpoint(root/'fit/selected.pt',device='cpu')
    assert metadata['producer_id']=='leaf_investigator_gpu_v1'
    assert metadata['method_id']=='leaf_investigator_v1' and metadata['stage']=='selector'
    assert metadata['complete'] and metadata['synthetic']
    assert metadata['checkpoint_sha256']==hashlib.sha256((root/'fit/selected.pt').read_bytes()).hexdigest()
    assert metadata['source_manifest_sha256']==hashlib.sha256((root/'source.json').read_bytes()).hexdigest()
    assert metadata['training_environment']['device']=='cpu'
    assert metadata['training_environment']['precision']=='float32'
    assert metadata['training_environment']['amp_enabled'] is False
    assert set(metadata['code_sha256s'])==set(t.base.code_hashes())|{'investigator_gpu_train.py'}
    with torch.inference_mode():
        output=model.preview(torch.zeros(2,3,64,64))
    assert output['logits'].shape==(2,3) and torch.isfinite(output['logits']).all()
    assert {p.name for p in (root/'fit').iterdir()}=={'last.pt','selected.pt','history.json'}
    rolling=torch.load(root/'fit/last.pt',map_location='cpu',weights_only=True)
    def check_cpu(value):
        if isinstance(value,torch.Tensor): assert value.device.type=='cpu'
        elif isinstance(value,dict):
            for child in value.values(): check_cpu(child)
        elif isinstance(value,(tuple,list)):
            for child in value: check_cpu(child)
    check_cpu(rolling)
    history=json.loads((root/'fit/history.json').read_text())
    assert history['elapsed_seconds']>=0
    assert [h['selection_policy'] for h in history['history']]==['random','learned']
    assert all(h['elapsed_seconds']>=0 for h in history['history'])


def test_cpu_load_of_simulated_cuda_provenance(checkpoint,tmp_path,monkeypatch):
    """Metadata portability test only; does not pretend CPU tensors came from CUDA."""
    import torch
    t=mod(); checkpoint=checkpoint(); saved=torch.load(checkpoint/'fit/selected.pt',weights_only=True)
    saved['metadata']['config']['device']='cuda:0'
    env=saved['metadata']['training_environment']
    env.update(device='cuda:0',cuda_version='12.6',cudnn_version=90100,gpu_name='synthetic CUDA metadata',
               gpu_capability=[8,6],gpu_total_memory_bytes=10*2**30)
    path=tmp_path/'simulated-cuda.pt'; torch.save(saved,path)
    monkeypatch.setattr(torch.cuda,'is_available',lambda:pytest.fail('CPU loader queried CUDA availability'))
    model,metadata=t.load_investigator_checkpoint(path,device='cpu')
    assert next(model.parameters()).device.type=='cpu'
    assert metadata['config']['device']=='cuda:0'
    assert metadata['training_environment']['device']=='cuda:0'


@pytest.mark.parametrize('fault',['producer','code','old_code','labels','environment','device','precision','complete','extra'])
def test_strict_metadata_refusal(checkpoint,tmp_path,monkeypatch,fault):
    import torch
    t=mod(); checkpoint=checkpoint(); saved=torch.load(checkpoint/'fit/selected.pt',weights_only=True);meta=saved['metadata']
    if fault=='producer': meta['producer_id']='old'
    if fault=='code': meta['code_sha256s']['investigator_gpu_train.py']='0'*64
    if fault=='old_code': meta['code_sha256s']['investigator_train.py']='0'*64
    if fault=='labels': meta['labels'].reverse()
    if fault=='environment': meta['training_environment'].pop('torch_version')
    if fault=='device': meta['config']['device']='mps'
    if fault=='precision': meta['training_environment']['precision']='float16'
    if fault=='complete': meta['complete']=False
    if fault=='extra': meta['new_authority']=True
    path=tmp_path/'bad.pt';torch.save(saved,path)
    monkeypatch.setattr(t,'build_investigator_model',lambda **k:pytest.fail('bad metadata constructed model'))
    with pytest.raises(ValueError): t.load_investigator_checkpoint(path)


def test_missing_cuda_fails_before_output_or_model(tmp_path,monkeypatch):
    import torch
    t=mod(); source=fixture(tmp_path)
    monkeypatch.setattr(torch.cuda,'is_available',lambda:False)
    monkeypatch.setattr(t,'build_investigator_model',lambda **k:pytest.fail('unavailable CUDA constructed model'))
    with pytest.raises(ValueError,match='CUDA'):
        t.fit_investigator(source,tmp_path/'fit',**dict(config(),device='cuda'))
    assert not (tmp_path/'fit').exists()


def test_no_automatic_recipe_changes():
    t=mod()
    kwargs=dict(epochs=10,policy_epochs=5,batch_size=8,image_size=224,learning_rate=.001,
                threads=2,seed=20260924,device='cuda')
    settings=t._config(**kwargs)
    assert all(settings[k]==v for k,v in kwargs.items())
    assert settings['weight_decay']==.0001 and settings['acquisition_cost']==.02 and settings['max_steps']==3


def test_changed_real_recipe_refuses_before_source_read(tmp_path,monkeypatch):
    t=mod()
    monkeypatch.setattr(t.base,'load_automatic_inputs',lambda *a,**k:pytest.fail('read before recipe validation'))
    with pytest.raises(ValueError,match='recipe'):
        t.fit_investigator(tmp_path/'unread',tmp_path/'fit',encoder_weights=None,epochs=11,synthetic=False)


def test_existing_output_and_partial_deadline_fail_closed(checkpoint,tmp_path):
    t=mod(); checkpoint=checkpoint(); before={p.name:p.read_bytes() for p in (checkpoint/'fit').iterdir()}
    with pytest.raises(ValueError,match='resume|existing'):
        t.fit_investigator(checkpoint/'source.json',checkpoint/'fit',**config())
    assert before=={p.name:p.read_bytes() for p in (checkpoint/'fit').iterdir()}
    source=fixture(tmp_path)
    result=t.fit_investigator(source,tmp_path/'partial',deadline=0,**config())
    assert not result['complete'] and not result['resume_supported']
    assert (tmp_path/'partial/last.pt').exists() and not (tmp_path/'partial/selected.pt').exists()


def test_cuda_synchronization_dispatch(monkeypatch):
    import torch
    t=mod(); calls=[]
    monkeypatch.setattr(torch.cuda,'synchronize',lambda device:calls.append(str(device)))
    t._synchronize(torch.device('cpu')); assert calls==[]
    t._synchronize(torch.device('cuda:0')); assert calls==['cuda:0']


def test_original_checkpoint_identity_preserved(tmp_path):
    from experiments.leaf_reference import investigator_train as original
    t=mod(); source=fixture(tmp_path)
    before=original.code_hashes()
    original.fit_investigator(source,tmp_path/'original',**config())
    _,metadata=original.load_investigator_checkpoint(tmp_path/'original/selected.pt')
    assert 'producer_id' not in metadata and original.code_hashes()==before
    with pytest.raises(ValueError): t.load_investigator_checkpoint(tmp_path/'original/selected.pt')


def test_cuda_actual_optimizer_then_cpu_load(tmp_path):
    import torch
    t=mod()
    if not torch.cuda.is_available(): pytest.skip('CUDA hardware unavailable; CPU test is not GPU verification')
    source=fixture(tmp_path)
    result=t.fit_investigator(source,tmp_path/'cuda',**dict(config(),device='cuda'))
    assert result['complete']
    model,meta=t.load_investigator_checkpoint(tmp_path/'cuda/selected.pt',device='cpu')
    assert next(model.parameters()).device.type=='cpu' and meta['training_environment']['device'].startswith('cuda:')


def test_gpu_producer_cpu_stage_freeze_cache_and_backend_restore(tmp_path,monkeypatch):
    import torch
    t=mod(); source=fixture(tmp_path); before={}; cached_ids=[]
    old_threads=torch.get_num_threads()
    old_flags=(torch.backends.cuda.matmul.allow_tf32,torch.backends.cudnn.allow_tf32,torch.backends.cudnn.benchmark)
    original_freeze=t.base.freeze_for_selector
    def freeze(model):
        before.update({k:v.clone() for k,v in model.state_dict().items()})
        original_freeze(model)
    original_encode=t.base._encode
    def encode(model,records,*args,**kwargs):
        assert all(r['item']['split']=='train' for r in records)
        assert not torch.backends.cuda.matmul.allow_tf32
        assert not torch.backends.cudnn.allow_tf32 and not torch.backends.cudnn.benchmark
        if not torch.is_grad_enabled(): cached_ids.extend(r['item']['image_id'] for r in records)
        return original_encode(model,records,*args,**kwargs)
    monkeypatch.setattr(t.base,'freeze_for_selector',freeze)
    monkeypatch.setattr(t.base,'_encode',encode)
    t.fit_investigator(source,tmp_path/'fit',**config())
    after=torch.load(tmp_path/'fit/selected.pt',weights_only=True)['model_state']
    changed=[k for k in after if not torch.equal(before[k],after[k])]
    assert changed and all(k.startswith('action_head.') for k in changed)
    expected=[r['image_id'] for r in json.loads(source.read_text())['items'] if r['split']=='train']
    assert sorted(cached_ids)==sorted(expected)
    assert torch.get_num_threads()==old_threads
    assert (torch.backends.cuda.matmul.allow_tf32,torch.backends.cudnn.allow_tf32,torch.backends.cudnn.benchmark)==old_flags
