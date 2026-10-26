"""Completed-arm reuse only; all tensors and rows here are generated."""
import importlib.util
import json
import hashlib

import pytest
import torch


def module():
    assert importlib.util.find_spec('leaflab.recognition.continuation'), 'Completed-arm handoff missing'
    from leaflab.recognition import continuation
    return continuation


def fixture(tmp_path):
    from leaflab.recognition.training import run_generated, json_bytes, CONFIG
    root=tmp_path/'previous'
    run_generated(root)
    manifest=dict(kind='generated',items=[dict(image_id=str(i),label_id=label,
        role='calibration') for i,label in enumerate(('early_blight','late_blight','leaf_mold'))])
    # Generated orchestrator deliberately uses a stand-in manifest digest.
    manifest['items'] += [dict(row,role='fit') for row in manifest['items']]
    digest=hashlib.sha256(json_bytes(manifest)).hexdigest()
    (root/'manifest.json').write_bytes(json_bytes(manifest))
    started=json.loads((root/'started.json').read_text());started['manifest_sha256']=digest
    (root/'started.json').write_bytes(json_bytes(started))
    state=torch.load(root/'whole_lora.pt',weights_only=True)
    state['manifest_sha256']=digest;torch.save(state,root/'whole_lora.pt')
    return root,manifest,digest,dict(CONFIG,adapter_epochs=1)


def test_completed_arm_is_sealed_and_reused_with_original_execution(tmp_path):
    c=module();root,manifest,digest,config=fixture(tmp_path)
    receipt=tmp_path/'handoff.json'
    c.seal_completed(root,['whole_lora'],receipt,kind='generated',config=config)
    retained=c.read_completed(root,receipt,digest,kind='generated',config=config)
    assert list(retained['conditions'])==['whole_lora']
    assert retained['execution']=='generated_serial'
    assert retained['conditions']['whole_lora']['train_steps']==3
    assert len(retained['receipt']['files'])==4
    assert (root/'completed.json').exists()


@pytest.mark.parametrize('change',['short_training','missing_evaluation','wrong_truth','wrong_count','duplicate_rows'])
def test_seal_rejects_incomplete_or_inconsistent_condition(tmp_path,change):
    c=module();root,manifest,digest,config=fixture(tmp_path)
    path=root/'whole_lora.json';result=json.loads(path.read_text())
    if change=='short_training':result['train_steps']-=1
    elif change=='missing_evaluation':result['rows'].pop()
    elif change=='wrong_truth':result['rows'][0]['truth']='late_blight'
    elif change=='wrong_count':result['correct']+=1
    else:result['rows'][1]=result['rows'][0]
    path.write_text(json.dumps(result))
    with pytest.raises(ValueError):c.seal_completed(root,['whole_lora'],tmp_path/'handoff.json',kind='generated',config=config)


def test_readback_rejects_changed_bytes_config_or_manifest(tmp_path):
    c=module();root,manifest,digest,config=fixture(tmp_path);receipt=tmp_path/'handoff.json'
    c.seal_completed(root,['whole_lora'],receipt,kind='generated',config=config)
    with pytest.raises(ValueError):c.read_completed(root,receipt,'f'*64,kind='generated',config=config)
    with pytest.raises(ValueError):c.read_completed(root,receipt,digest,kind='real',config=config)
    with pytest.raises(ValueError):c.read_completed(root,receipt,digest,kind='generated',config=dict(config,adapter_epochs=2))
    with (root/'whole_lora.pt').open('ab') as stream:stream.write(b'changed')
    with pytest.raises(ValueError):c.read_completed(root,receipt,digest,kind='generated',config=config)


def test_seal_rejects_checkpoint_for_another_condition_before_model_load(tmp_path):
    c=module();root,manifest,digest,config=fixture(tmp_path)
    path=root/'whole_lora.pt';value=torch.load(path,weights_only=True)
    value['condition']='region_lora';torch.save(value,path)
    with pytest.raises(ValueError):c.seal_completed(root,['whole_lora'],tmp_path/'handoff.json',kind='generated',config=config)


def test_carried_scorer_does_not_carry_trained_adapter_into_new_arm(tmp_path):
    c=module();from leaflab.recognition.model import GatedLoRA,RegionScorer
    from leaflab.recognition.native import checkpoint
    from types import SimpleNamespace
    old=GatedLoRA(torch.nn.Linear(3,3));scorer=RegionScorer()
    with torch.no_grad():old.a.fill_(9);old.b.fill_(7)
    state=checkpoint([old],scorer,'whole_lora','a'*64)
    path=tmp_path/'whole_lora.pt';torch.save(state,path)
    fresh=GatedLoRA(torch.nn.Linear(3,3));expected=fresh.a.detach().clone()
    recognizer=SimpleNamespace(adapters=[fresh],scorer=RegionScorer())
    c.reuse_scorer(recognizer,path,'whole_lora','a'*64)
    assert torch.equal(fresh.a,expected) and not fresh.b.any()
    assert all(torch.equal(v,recognizer.scorer.state_dict()[k]) for k,v in scorer.state_dict().items())
    assert not any(p.requires_grad for p in recognizer.scorer.parameters())


def test_remaining_queue_never_retrains_or_reevaluates_completed_arm(tmp_path):
    c=module();root,manifest,digest,config=fixture(tmp_path);receipt=tmp_path/'handoff.json'
    c.seal_completed(root,['whole_lora'],receipt,kind='generated',config=config)
    retained=c.read_completed(root,receipt,digest,kind='generated',config=config)
    from leaflab.recognition.training import fit_conditions
    from leaflab.recognition.model import GatedLoRA,RegionScorer
    class Tiny:
        def __init__(self):
            self.adapters=[GatedLoRA(torch.nn.Linear(3,3))];self.scorer=RegionScorer();self.seen=[]
        def backward(self,image,label,divisor):
            self.seen.append(self.condition)
            assert self.condition!='whole_lora','Completed arm must not run again'
            loss=(self.adapters[0].a.square().mean()+self.adapters[0].b.square().mean())
            (loss/divisor).backward();return float(loss.detach())
        def predict(self,image):
            assert self.condition!='whole_lora','Completed evaluation must not run again'
            return dict(label='early_blight',raw='early_blight')
    recognizer=Tiny();out=tmp_path/'remaining'
    result=fit_conditions(recognizer,[r for r in manifest['items'] if r['role']=='fit'],
        [r for r in manifest['items'] if r['role']!='fit'],lambda row:None,out,digest,
        kind='generated',config=config,manifest=manifest,carried=retained)
    assert set(result['conditions'])==set(config['conditions'])
    assert result['conditions']['whole_lora']==retained['conditions']['whole_lora']
    assert (out/'whole_lora.pt').read_bytes()==(root/'whole_lora.pt').read_bytes()
    assert 'whole_lora' not in recognizer.seen
    assert result['condition_executions']['whole_lora']['reused'] is True
    assert result['condition_executions']['region_lora']['reused'] is False
    assert (out/'completed-carry.json').exists()
