"""Generated checks for the finite Main-only acceptance harness."""
import importlib.util
from pathlib import Path
import pytest


def harness():
    path=Path(__file__).parents[3]/'scripts/testbench_acceptance.py'
    spec=importlib.util.spec_from_file_location('testbench_acceptance',path)
    module=importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    return module


def test_source_selection_freezes_order_label_and_distinct_group():
    rows=[dict(id='c',label_id='late_blight',group_id='g2',split='train'),
          dict(id='a',label_id='early_blight',group_id='g1',split='train'),
          dict(id='b',label_id='late_blight',group_id='g1',split='train')]
    assert [x['id'] for x in harness().select_samples(rows)]==['a','c']


def test_missing_second_group_does_not_substitute_or_relax():
    with pytest.raises(ValueError):
        harness().select_samples([dict(id='a',label_id='early_blight',group_id='g',split='train')])


def test_native_ledger_refuses_existing_attempt(tmp_path):
    module=harness();path=tmp_path/'attempt.json'
    module.fresh_record(path,dict(attempted=True))
    with pytest.raises(FileExistsError):module.fresh_record(path,dict(attempted=False))


def run_fake_acceptance(tmp_path, monkeypatch, cases, now=10):
    """Execute the real harness orchestration; fake only process/store/clock."""
    import json
    from contextlib import nullcontext
    from types import SimpleNamespace
    # Load this real module before replacing the imported records class below;
    # otherwise its cached module-level binding would leak the fake to API tests.
    from leaflab.app import launcher, testbench
    from leaflab import storage
    from leaflab.testbench import records, qwen
    module=harness();clock=[float(now)];launched=[];saved={}
    out=tmp_path/'out';out.mkdir()
    module.fresh_record(out/'native_start.json',{'started_at':0})
    module.fresh_record(out/'admission.json',{'samples':[{'image_sha256':x*64} for x in 'ab']})
    runtime=dict(torch_version='fake',transformers_version='fake',device='mps',precision='float16',
        attention='eager',prepared_width=384,prepared_height=384,image_tokens=144,
        max_context=2048,max_new_tokens=32,do_sample=False,num_beams=1)
    class Records:
        def __init__(self,store):pass
        def snapshot(self,run_id):return {'request':{}}
        def get(self,run_id):
            if run_id=='parent':return dict(kind='specialist',models=['compact','dino'],
                counts={'requested':20,'valid':20},status='completed',images=[
                    {'image_id':x,'original_sha256':x*64} for x in 'ab'])
            index=int(run_id)-1;case=cases[index]
            valid=case.get('valid',True)
            prediction=qwen.classify_output('leaf_mold' if valid else 'leaf_mold\n',
                original_sha256='ab'[index]*64,prepared_sha256='c'*64,input_tokens=146,
                output_tokens=2,runtime=runtime)
            return dict(status=saved.get(run_id,'running'),counts={'valid':int(valid),'failed':int(not valid)},
                        steps=[{'prediction':prediction}])
        def create(self,command,request):return {'id':str(len(launched)+1),'status':'queued'}
        def finish_after_reap(self,run_id,status,error):saved[run_id]=status
    class Process:
        def __init__(self,**kwargs):
            self.case=cases[len(launched)];self.exitcode=self.case.get('exit_code',0)
            self.first=True;self.alive=self.case.get('timeout',False) or self.case.get('unreaped',False)
        def start(self):launched.append(self)
        def join(self,timeout=None):
            if self.first:clock[0]+=self.case.get('duration',1);self.first=False
        def is_alive(self):return self.alive
        def terminate(self):self.alive=self.case.get('unreaped',False)
        def kill(self):self.alive=self.case.get('unreaped',False)
        def close(self):pass
    monkeypatch.setattr(module,'ensure_idle',lambda workspace:None)
    monkeypatch.setattr(module,'time',SimpleNamespace(time=lambda:clock[0],monotonic=lambda:clock[0]))
    monkeypatch.setattr(module.multiprocessing,'get_context',lambda kind:SimpleNamespace(Process=Process))
    monkeypatch.setattr(launcher,'locked',lambda *a,**k:nullcontext())
    monkeypatch.setattr(launcher,'is_ready',lambda record:False)
    monkeypatch.setattr(launcher,'read_instance',lambda workspace:None)
    monkeypatch.setattr(storage,'Store',lambda path:SimpleNamespace(root=path,quota_bytes=2**31,min_free_bytes=15*2**30))
    monkeypatch.setattr(records,'TestBenchRecords',Records)
    error=None
    try:code=module.qwen(SimpleNamespace(parent='parent',workspace=tmp_path,root=tmp_path,out=out))
    except ValueError as exc:code=1;error=str(exc)
    ledger=json.loads((out/'qwen_attempts.json').read_text()) if (out/'qwen_attempts.json').exists() else None
    return code,ledger,(tmp_path/qwen.RECEIPT).exists(),len(launched),error


@pytest.mark.parametrize('cases,attempts',[
    ([{'duration':300.1},{}],1),([{}, {'duration':300.1}],2),
    ([{'valid':False},{}],1),([{'exit_code':1},{}],1),
    ([{'timeout':True,'duration':300},{}],1),([{'unreaped':True,'duration':300},{}],1),
])
def test_native_failed_acceptance_never_emits_receipt(tmp_path,monkeypatch,cases,attempts):
    code,ledger,receipt,launched,error=run_fake_acceptance(tmp_path,monkeypatch,cases)
    assert code!=0 and not receipt and not ledger['complete']
    assert launched==attempts


def test_exact_cold_boundary_is_accepted(tmp_path,monkeypatch):
    code,ledger,receipt,launched,error=run_fake_acceptance(tmp_path,monkeypatch,[{'duration':300},{'duration':300}])
    assert code==0 and ledger['complete'] and receipt and launched==2


def test_total_allowance_requires_cleanup_headroom(tmp_path,monkeypatch):
    code,ledger,receipt,launched,error=run_fake_acceptance(tmp_path,monkeypatch,[{},{}],now=480)
    assert code!=0 and not receipt and launched==0


@pytest.mark.parametrize('elapsed,now',[(0,1),(-1,1),(float('nan'),1),(float('inf'),1),(1,1080.1)])
def test_acceptance_predicate_rejects_nonpositive_nonfinite_or_expired(elapsed,now):
    case=dict(reaped=True,exit_code=0,status='completed',timed_out=False,elapsed_seconds=elapsed)
    assert not harness().accepted_case(case,1080,now)
