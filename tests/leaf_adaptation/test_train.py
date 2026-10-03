import copy
import hashlib
import importlib
import importlib.util
import io
import json
from pathlib import Path
import pytest
import torch

_spec=importlib.util.spec_from_file_location('adaptation_fixtures',Path(__file__).with_name('adaptation_fixtures.py'))
_fixtures=importlib.util.module_from_spec(_spec); _spec.loader.exec_module(_fixtures)
encoder,generated_authority=_fixtures.encoder,_fixtures.generated_authority


def api():
    try: return importlib.import_module('experiments.leaf_adaptation.train')
    except ModuleNotFoundError: pytest.fail('adaptation trainer not implemented')


def setup(tmp_path,monkeypatch):
    authority,admission,images=generated_authority(tmp_path)
    from experiments.leaf_refinement import assets
    monkeypatch.setattr(assets,'load_encoder',lambda _:(encoder(),{'synthetic_fixture':True}))
    return authority,admission,images


def test_fixed_terminal_paired_schedule_fit_only_reads_and_restored_theta0(tmp_path,monkeypatch):
    a,admission,images=setup(tmp_path,monkeypatch); mod=api(); reads=[]
    original=mod.read_image
    def inspect(row,root):
        reads.append((row['fold'], torch.is_grad_enabled()))
        return original(row,root)
    monkeypatch.setattr(mod,'read_image',inspect)
    before=torch.get_num_threads()
    b=mod.fit_fold(a,admission,images,tmp_path/'B',arm='B',fold=0,max_seconds=60)
    r=mod.fit_fold(a,admission,images,tmp_path/'R',arm='R',fold=0,max_seconds=60)
    assert torch.get_num_threads()==before
    for key in ('initialization_sha256','batch_schedule_sha256','anchor_sha256','frozen_prefix_sha256'):
        assert b[key]==r[key]
    assert b['epochs']==50 and b['optimizer_steps']==50 and b['engineering'] is True
    assert b['complete'] is True and len(b['training_losses'])==50
    assert len(b['fit_image_ids'])==12 and len(b['held_image_ids'])==6
    assert all(f!=0 for f,grad in reads if grad)
    assert all(f==0 for f,grad in reads if not grad)
    assert len(reads)==2*18  # Fit pixels authenticated/preprocessed once per fit.
    assert set(p.name for p in (tmp_path/'R').iterdir())=={'receipt.json','adapted.pt','held_predictions.jsonl'}
    model,receipt=mod.load_adapted(admission,tmp_path/'R')
    assert receipt==r and not model.training and not model.encoder.training
    assert model.anchor_sha256==r['anchor_sha256']
    assert model.anchor_penalty(.001).item()>0  # Never re-anchor on learned state.
    model.check_invariants()
    raw=torch.load(tmp_path/'R'/'adapted.pt',weights_only=True)
    assert torch.equal(model.head.classifier.weight,raw['state_dict']['head.classifier.weight'])
    assert torch.equal(model.encoder.norm.weight,raw['state_dict']['encoder.norm.weight'])


@pytest.mark.parametrize('bad',['existing','fold','arm','deadline','bad_image','path_escape'])
def test_invalid_fit_never_completes(tmp_path,monkeypatch,bad):
    a,admission,images=setup(tmp_path,monkeypatch); out=tmp_path/'out'; kwargs=dict(arm='B',fold=0,max_seconds=60)
    if bad=='existing': out.mkdir()
    if bad=='fold': kwargs['fold']=False
    if bad=='arm': kwargs['arm']='M'
    if bad=='deadline': kwargs['max_seconds']=0
    if bad=='bad_image': (images/a['records'][6]['image_path']).write_bytes(b'broken')
    if bad=='path_escape': a['records'][6]['image_path']='../elsewhere.png'
    with pytest.raises((ValueError,TimeoutError)): api().fit_fold(a,admission,images,out,**kwargs)
    assert not (out/'receipt.json').exists()


@pytest.mark.parametrize('bad',['raw','anchor','prefix','extra','nonfinite','recipe','admission','producer','base_state'])
def test_adapted_refuses_tamper_even_with_rebound_file_digest(tmp_path,monkeypatch,bad):
    a,admission,images=setup(tmp_path,monkeypatch); mod=api(); out=tmp_path/'fit'
    mod.fit_fold(a,admission,images,out,arm='R',fold=1,max_seconds=60)
    receipt=json.loads((out/'receipt.json').read_text())
    if bad=='admission': admission.write_text('{}')
    elif bad=='raw': (out/'adapted.pt').write_bytes(b'broken')
    elif bad=='base_state':
        from experiments.leaf_refinement import assets
        def changed(_):
            value=encoder()
            with torch.no_grad(): value.norm.bias.add_(1)
            return value,{'synthetic_fixture':True}
        monkeypatch.setattr(assets,'load_encoder',changed)
    else:
        payload=torch.load(out/'adapted.pt',weights_only=True)
        if bad=='anchor': payload['metadata']['anchor_sha256']='0'*64; receipt['anchor_sha256']='0'*64
        if bad=='prefix': payload['state_dict']['encoder.cls_token'].add_(1)
        if bad=='extra': payload['state_dict']['theta0.norm.weight']=torch.ones(4)
        if bad=='nonfinite': payload['state_dict']['encoder.norm.weight'][0]=float('nan')
        if bad=='recipe': payload['metadata']['recipe']['epochs']=1; receipt['recipe']['epochs']=1
        if bad=='producer': payload['metadata']['producer_sha256']={}; receipt['producer_sha256']={}
        stream=io.BytesIO();torch.save(payload,stream);raw=stream.getvalue()
        (out/'adapted.pt').write_bytes(raw)
        receipt['outputs']['adapted.pt']=hashlib.sha256(raw).hexdigest();receipt['adapted_bytes']=len(raw)
        (out/'receipt.json').write_text(json.dumps(receipt))
    with pytest.raises(ValueError): mod.load_adapted(admission,out)


def test_nonfinite_update_leaves_no_completion(tmp_path,monkeypatch):
    a,admission,images=setup(tmp_path,monkeypatch)
    original=torch.optim.AdamW.step
    def bad_step(self,*args,**kwargs):
        original(self,*args,**kwargs)
        with torch.no_grad(): self.param_groups[0]['params'][0].fill_(float('nan'))
    monkeypatch.setattr(torch.optim.AdamW,'step',bad_step)
    with pytest.raises(ValueError): api().fit_fold(a,admission,images,tmp_path/'fit',arm='B',fold=0,max_seconds=60)
    assert not (tmp_path/'fit'/'receipt.json').exists()


def test_selected_device_used_after_cpu_restore_without_real_cuda(tmp_path,monkeypatch):
    a,admission,images=setup(tmp_path,monkeypatch); mod=api(); restored=[]; calls=[]
    original_restore=mod._restore
    def capture(*args):
        value=original_restore(*args); restored.append(value); return value
    monkeypatch.setattr(mod,'_restore',capture)
    module_to=torch.nn.Module.to; tensor_to=torch.Tensor.to; tensor_factory=torch.tensor
    def fake_module_to(self,*args,**kwargs):
        if args and args[0]=='cuda':
            calls.append(self);args=('cpu',)+args[1:]
        return module_to(self,*args,**kwargs)
    def fake_tensor_to(self,*args,**kwargs):
        if args and args[0]=='cuda': args=('cpu',)+args[1:]
        return tensor_to(self,*args,**kwargs)
    def fake_tensor(*args,**kwargs):
        if kwargs.get('device')=='cuda': kwargs['device']='cpu'
        return tensor_factory(*args,**kwargs)
    monkeypatch.setattr(torch.cuda,'is_available',lambda:True)
    monkeypatch.setattr(torch.cuda,'is_current_stream_capturing',lambda:False)
    monkeypatch.setattr(torch.nn.Module,'to',fake_module_to)
    monkeypatch.setattr(torch.Tensor,'to',fake_tensor_to)
    monkeypatch.setattr(torch,'tensor',fake_tensor)
    receipt=mod.fit_fold(a,admission,images,tmp_path/'fit',arm='B',fold=0,max_seconds=60,device='cuda')
    assert receipt['device']=='cuda' and restored[0] in calls
