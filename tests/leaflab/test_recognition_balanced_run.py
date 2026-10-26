"""Finite queue/failure/resource tests with generated data and tiny tensors."""
import hashlib
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace
import pytest
import torch


def runner():
    assert importlib.util.find_spec('leaflab.recognition.balanced_run'), 'v2 queue missing'
    from leaflab.recognition import balanced_run
    return balanced_run


def cohort():
    from leaflab.recognition.data import LABELS,SCHEMA
    rows=[]
    for i,label in enumerate(LABELS):
        for split,role in [('train','fit'),('validation','calibration')]:
            key=f'{label}-{split}';ref=dict(path=key+'.png',root='source',sha256=hashlib.sha256(key.encode()).hexdigest())
            rows.append(dict(image_id=key,group_id=key,dataset_id='plantvillage',label_id=label,
                             role=role,split=split,mask=None,image=ref,prepared_image=ref))
    return dict(schema=SCHEMA,kind='generated',items=rows)


def tiny(fail=False):
    from leaflab.recognition.balanced import BalancedLoRA,CONDITIONS,weighted_loss
    from leaflab.recognition.balanced_native import BalancedRecognizer
    from leaflab.recognition.data import LABELS
    from leaflab.recognition.model import RegionScorer
    class Tiny(BalancedRecognizer):
        def __init__(self):
            super().__init__(SimpleNamespace(model=None),RegionScorer(),[BalancedLoRA(torch.nn.Linear(3,3))],dict.fromkeys(LABELS,1.))
            self.seen=[]
        def reset(self,seed,condition):
            super().reset(seed,condition);self.seen.append((seed,condition,self.adapters[0].a.detach().clone()))
        def backward_batch(self,images,labels):
            if fail:raise RuntimeError('generated training failure')
            a=self.adapters[0];a.set_gate(torch.ones(len(images),1))
            x=torch.stack(images).reshape(-1,1,3)
            losses=torch.nn.functional.cross_entropy(a(x).reshape(-1,3),torch.tensor([LABELS.index(l) for l in labels]),reduction='none')
            weighted_loss(losses,labels,self.weights).backward();a.clear_gate()
            return losses.detach().tolist()
        def predict(self,image):
            return dict(label='early_blight',raw='early_blight',method='generated_tiny',condition=self.condition,seed=self.seed)
    return Tiny()


def test_complete_queue_retains_five_conditions_and_independent_seeds(tmp_path):
    b=runner();r=tiny();m=cohort()
    result=b.fit_experiment(r,m,lambda row:torch.ones(3),tmp_path/'run',kind='generated',scorer_sha='a'*64,seeds=(17,29),epochs=1)
    assert len(result['runs'])==10 and result['held_test'] is False and result['kind']=='generated'
    assert set(v['condition'] for v in result['runs'])==set(b.CONDITIONS)
    assert all(v['train_examples']==3 and v['rows']==3 for v in result['runs'])
    assert all(v['checkpoint_readback']=='pass' for v in result['runs'])
    assert all(torch.equal(v[2],r.seen[0][2]) for v in r.seen[:5])
    assert not torch.equal(r.seen[5][2],r.seen[0][2])
    assert len(list((tmp_path/'run').glob('*.pt')))==10
    assert set(result['aggregate'])==set(b.CONDITIONS)
    assert result['aggregate']['balanced_guided']['seeds']==[17,29]
    assert set(result['primary_deltas'])=={'17','29'}
    assert all('by_role' in v and 'by_dataset' in v for v in result['runs'])
    assert (tmp_path/'run/completed.json').exists() and (tmp_path/'run/inventory.json').exists()
    with pytest.raises(FileExistsError):b.fit_experiment(r,m,lambda row:torch.ones(3),tmp_path/'run',kind='generated',scorer_sha='a'*64,seeds=(17,),epochs=1)


def test_training_failure_and_deadline_are_preserved_without_retry(tmp_path):
    b=runner();r=tiny(fail=True)
    with pytest.raises(RuntimeError,match='generated training failure'):
        b.fit_experiment(r,cohort(),lambda row:torch.ones(3),tmp_path/'bad',kind='generated',scorer_sha='a'*64,seeds=(17,),epochs=1)
    assert len(r.seen)==1 and not (tmp_path/'bad/completed.json').exists()
    assert json.loads((tmp_path/'bad/failed.json').read_text())['automatic_retry'] is False
    with pytest.raises(TimeoutError):
        b.fit_experiment(tiny(),cohort(),lambda row:torch.ones(3),tmp_path/'expired',kind='generated',scorer_sha='a'*64,seeds=(17,),epochs=1,deadline=1)
    assert (tmp_path/'expired/failed.json').exists()


def test_real_queue_does_not_accept_shortened_generated_settings(tmp_path):
    b=runner()
    with pytest.raises(ValueError):
        b.fit_experiment(tiny(),cohort(),lambda row:torch.ones(3),tmp_path/'bad',kind='real',scorer_sha='a'*64,seeds=(17,),epochs=1)
    assert not (tmp_path/'bad').exists()


def test_metrics_keep_early_blight_and_invalids_in_denominator():
    b=runner();rows=[dict(truth='early_blight',label=None),dict(truth='late_blight',label='late_blight'),dict(truth='leaf_mold',label='late_blight')]
    v=b.metrics(rows)
    assert v['correct']==1 and v['invalid']==1 and v['macro_recall']==pytest.approx(1/3)
    assert v['by_class']['early_blight']['recall']==0
    assert v['macro_f1']==pytest.approx((2/3)/3)


def request(now=100):
    return dict(schema='leaflab_balanced_run_request_v2',execute=True,issued_epoch=now,
        research_end_epoch=now+3600,compute_end_epoch=now+4800,
        host=dict(hostname='generated-host',boot_id='generated-boot',gpu_uuid='GPU-generated'),
        manifest='/manifest.json',source_root='/source',native_root='/native',snapshot='/model',
        scorer_checkpoint='/whole_lora.pt',output='/new-run',instance_id=55581615)


def test_request_requires_fresh_fixed_clock_identity_and_reserve():
    b=runner();q=request();assert b.check_request(q,q['host'],100)==3600
    for bad in [dict(q,execute=False),dict(q,compute_end_epoch=3701),dict(q,issued_epoch=-10000),
                dict(q,research_end_epoch=99),dict(q,research_end_epoch=40000),dict(q,output='relative')]:
        with pytest.raises(ValueError):b.check_request(bad,q['host'],100)
    with pytest.raises(ValueError):b.check_request(q,dict(q['host'],gpu_uuid='other'),100)


def test_mac_native_refusal_precedes_any_file_or_model_read(monkeypatch):
    b=runner();monkeypatch.setattr(b.sys,'platform','darwin')
    with pytest.raises(ValueError,match='Linux'):b.execute_request('/missing.json')


def test_launch_is_one_shot_and_failure_preserves_exit_without_retry(tmp_path,monkeypatch):
    b=runner();q=request();q['output']=str(tmp_path/'new-run')
    path=tmp_path/'request.json';path.write_text(json.dumps(q))
    monkeypatch.setattr(b.sys,'platform','linux');monkeypatch.setattr(b,'host_identity',lambda:q['host'])
    monkeypatch.setattr(b.time,'time',lambda:100);monkeypatch.setattr(b.shutil,'which',lambda name:'/usr/bin/timeout')
    calls=[]
    def fail_spawn(command,**kwargs):
        calls.append(command);raise OSError('generated spawn refusal')
    monkeypatch.setattr(b.subprocess,'Popen',fail_spawn)
    with pytest.raises(OSError):b.execute_request(path)
    with pytest.raises(FileExistsError):b.execute_request(path)
    assert len(calls)==1
    assert json.loads(Path(str(tmp_path/'new-run')+'.exit.json').read_text())['status']=='failed'


def test_worker_request_pin_rejects_changes(tmp_path):
    b=runner();path=tmp_path/'request.json';path.write_text(json.dumps(request()))
    _,pin=b.read_request(path)
    path.write_text(json.dumps(dict(request(),output='/elsewhere')))
    with pytest.raises(ValueError,match='changed'):b.read_request(path,pin)


def test_checkpoint_readback_checks_nested_tensor_values_and_metadata(tmp_path):
    b=runner();assert hasattr(b,'readback_checkpoint'), 'saved checkpoints need full readback'
    expected=dict(method='generated',adapters=[dict(a=torch.ones(2,2))],seed=17)
    path=tmp_path/'generated.pt';torch.save(expected,path)
    b.readback_checkpoint(path,expected)
    torch.save(dict(expected,seed=29),path)
    with pytest.raises(ValueError):b.readback_checkpoint(path,expected)
    torch.save(dict(expected,adapters=[dict(a=torch.zeros(2,2))]),path)
    with pytest.raises(ValueError):b.readback_checkpoint(path,expected)
