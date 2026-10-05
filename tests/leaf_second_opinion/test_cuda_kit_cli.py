import builtins
import importlib.util
from pathlib import Path

import pytest
import json
from types import SimpleNamespace
import sys
import time
import hashlib


def test_constructor_cleanup_is_caller_evidence(monkeypatch,capsys):
    from experiments.leaf_second_opinion import cuda_kit
    from experiments.leaf_second_opinion.cuda_monitor import SupervisionUnavailable
    spec=importlib.util.spec_from_file_location('cuda_cleanup_cli',Path('scripts/second_opinion_qwen_cuda_smoke.py'))
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    cleanup=dict(ok=False,unknown=True,remaining=None)
    def fail(*args):raise SupervisionUnavailable(cleanup)
    monkeypatch.setattr(cuda_kit,'run_validation',fail)
    assert module.main(['run','--kit-root','/none','--asset-root','/none',
                        '--manifest','/none','--approval','/none'])==2
    assert json.loads(capsys.readouterr().out)['cleanup']==cleanup


def test_help_no_native_import(monkeypatch):
    original = builtins.__import__
    def guarded(name, *args, **kwargs):
        assert name.split('.')[0] not in {'torch','transformers','PIL','psutil'}
        return original(name, *args, **kwargs)
    monkeypatch.setattr(builtins, '__import__', guarded)
    path = Path('scripts/second_opinion_qwen_cuda_smoke.py')
    spec = importlib.util.spec_from_file_location('cuda_smoke_cli_test', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    with pytest.raises(SystemExit) as caught: module.main(['--help'])
    assert caught.value.code == 0


def test_model_worker_original_boundary_once_only(monkeypatch):
    from experiments.leaf_second_opinion import cuda_kit as kit, native_preflight, qwen_native
    from experiments.leaf_second_opinion.contracts import historical_profile,sha,canonical_bytes
    import importlib.metadata
    counts=dict(verify=0,load=0,predict=0,close=0,reset=0)
    gpu='GPU-11111111-2222-3333-4444-555555555555'
    def reset(device):counts['reset']+=1
    fake_torch=SimpleNamespace(version=SimpleNamespace(cuda='generated-cuda'),cuda=SimpleNamespace(
        get_device_properties=lambda device:SimpleNamespace(uuid=gpu),reset_peak_memory_stats=reset,
        max_memory_allocated=lambda device:123,max_memory_reserved=lambda device:456))
    monkeypatch.setitem(sys.modules,'torch',fake_torch)
    monkeypatch.setattr(importlib.metadata,'version',lambda name:'generated-'+name)
    monkeypatch.setattr(native_preflight,'_probe_device',lambda:dict(device='cuda:0'))
    def verify(root):counts['verify']+=1;return {}
    monkeypatch.setattr(native_preflight,'_verify_assets',verify)
    class Adapter:
        def __init__(self,root,*,profile,verify_assets,probe_device,on_stage=None):
            counts['load']+=1
            assert profile==historical_profile()
            probe_device();verify_assets(root)
            self.preflight=SimpleNamespace(profile_sha256=sha(canonical_bytes(profile)),
                                           snapshot_receipt_sha256='b'*64)
        def predict(self,image):
            counts['predict']+=1;assert image==b'generated-only'
            return dict(raw_text=' invalid untouched\n')
        def close(self):counts['close']+=1
    monkeypatch.setattr(qwen_native,'QwenCudaAdapter',Adapter)
    sent=[];received=iter([{'op':'load'},{'op':'predict'},{'op':'close'}])
    channel=SimpleNamespace(send=lambda value,*args:sent.append(value),
                            receive=lambda *args:next(received))
    monkeypatch.setattr(kit,'Channel',lambda sock:channel)
    for name in ('CUDA_VISIBLE_DEVICES','HF_HUB_OFFLINE','TRANSFORMERS_OFFLINE'):
        monkeypatch.setenv(name,'generated-original')
    kit._model_worker(SimpleNamespace(close=lambda:None),dict(gpu_uuid=gpu,asset_root='/generated'),
                      b'generated-only',time.monotonic()+2)
    assert counts==dict(verify=1,load=1,predict=1,close=1,reset=1)
    assert [item['kind'] for item in sent]==['admitted','loaded','result','closed']
    assert sent[2]['raw_text']==' invalid untouched\n'
    assert sent[1]['software']['cuda']=='generated-cuda'


class NativeUUID:
    def __init__(self, values):self.bytes=values
    def __str__(self):return 'not-used-for-identity'


class StringifiableUUID:
    def __str__(self):return '11111111-2222-3333-4444-555555555555'


@pytest.fixture
def actual_worker(tmp_path,monkeypatch):
    """Actual worker → adapter → preflight; only device/assets/model are fakes."""
    import importlib.metadata
    from experiments.leaf_reference import qwen_runtime
    from experiments.leaf_second_opinion import cuda_kit as kit,native_preflight as native,qwen_native
    root=tmp_path.resolve()
    snapshot=native.snapshot_path(root)
    metadata=snapshot/'.cache/huggingface/download/config.json.metadata'
    metadata.parent.mkdir(parents=True)
    raw=json.dumps(dict(model_type='qwen3_vl',text_config=dict(hidden_size=2560,num_hidden_layers=36))).encode()
    (snapshot/'config.json').write_bytes(raw)
    blob=hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()
    metadata.write_text(native.REVISION+'\n'+blob+'\n1.0\n')
    monkeypatch.setattr(native,'CONFIG_SHA256',hashlib.sha256(raw).hexdigest())
    monkeypatch.setattr(native.shutil,'disk_usage',lambda path:SimpleNamespace(free=100*2**30))
    monkeypatch.setattr(native,'version',lambda name:'generated-version')
    monkeypatch.setattr(importlib.metadata,'version',lambda name:'generated-version')
    calls=dict(device=0,assets=0,load=0,predict=0,reset=0)
    state=SimpleNamespace(raw_uuid='GPU-11111111-2222-3333-4444-555555555555',failure=None)
    secret='private /credential/path bearer=GENERATED_SECRET'
    def device():
        calls['device']+=1
        if state.failure=='device':raise RuntimeError(secret)
        return dict(device='cuda:0',cuda_available=True,bf16_supported=True,name='generated',
            capability=(8,6),total_vram_bytes=10*2**30,free_vram_bytes=9*2**30,
            allocated_vram_bytes=0,reserved_vram_bytes=0,cuda_runtime='fake',torch_version='fake',
            rss_bytes=1024,physical_ram_bytes=64*2**30)
    def verify(path):
        calls['assets']+=1
        if state.failure=='assets':raise RuntimeError(secret)
        if state.failure=='post_snapshot':metadata.write_text('generated invalid metadata')
        return snapshot
    def generate(image):calls['predict']+=1;return ' untouched output\n'
    def runtime(*args,**kwargs):
        calls['load']+=1
        if state.failure=='model_load':raise RuntimeError(secret)
        return SimpleNamespace(device='cuda:0',trainable_names=(),generate=generate,model=None,processor=None)
    def reset(device):calls['reset']+=1
    fake=SimpleNamespace(_C=SimpleNamespace(_CUuuid=NativeUUID),version=SimpleNamespace(cuda='fake'),
        cuda=SimpleNamespace(get_device_properties=lambda device:SimpleNamespace(uuid=state.raw_uuid),
            reset_peak_memory_stats=reset,memory_allocated=lambda device:0,memory_reserved=lambda device:0,
            max_memory_allocated=lambda device:0,max_memory_reserved=lambda device:0,
            synchronize=lambda device:None,empty_cache=lambda:None,OutOfMemoryError=MemoryError))
    monkeypatch.setitem(sys.modules,'torch',fake)
    monkeypatch.setattr(native,'_probe_device',device)
    monkeypatch.setattr(native,'_verify_assets',verify)
    monkeypatch.setattr(qwen_runtime.QwenRuntime,'from_local',runtime)
    sent=[]
    commands=iter([{'op':'load'},{'op':'predict'},{'op':'close'}])
    monkeypatch.setattr(kit,'Channel',lambda sock:SimpleNamespace(
        receive=lambda *args:next(commands),send=lambda value,*args:sent.append(value)))
    for key in ('CUDA_VISIBLE_DEVICES','HF_HUB_OFFLINE','TRANSFORMERS_OFFLINE'):
        monkeypatch.setenv(key,'generated-original')
    def run():
        image,_=kit._generated_image()
        kit._model_worker(SimpleNamespace(close=lambda:None),
            dict(gpu_uuid='GPU-11111111-2222-3333-4444-555555555555',asset_root=str(root)),
            image,time.monotonic()+5)
        assert secret not in json.dumps(sent) and str(root) not in json.dumps(sent)
        return sent
    return SimpleNamespace(run=run,state=state,calls=calls,native=native,metadata=metadata,secret=secret)


@pytest.mark.parametrize('shape',['native','prefixed','bare','bytes','wrong_native','wrong_string','wrong_bytes',
    'short','long','bool','negative','large','float','tuple','stringifiable','subclass','missing'])
def test_actual_worker_uuid_contract(actual_worker,shape):
    import uuid
    values=list(uuid.UUID('11111111-2222-3333-4444-555555555555').bytes)
    correct='GPU-11111111-2222-3333-4444-555555555555'
    raw=NativeUUID(values)
    if shape=='prefixed':raw=correct
    elif shape=='bare':raw=correct[4:]
    elif shape=='bytes':raw=bytes(values)
    elif shape=='wrong_native':raw=NativeUUID([0]*16)
    elif shape=='wrong_string':raw='GPU-'+str(uuid.UUID(int=0))
    elif shape=='wrong_bytes':raw=bytes(16)
    elif shape=='short':raw=NativeUUID(values[:-1])
    elif shape=='long':raw=NativeUUID(values+[0])
    elif shape in ('bool','negative','large','float'):
        raw=NativeUUID([{'bool':True,'negative':-1,'large':256,'float':1.0}[shape]]+values[1:])
    elif shape=='tuple':raw=NativeUUID(tuple(values))
    elif shape=='stringifiable':raw=StringifiableUUID()
    elif shape=='subclass':raw=type('Subclass',(NativeUUID,),{})(values)
    elif shape=='missing':raw=object()
    actual_worker.state.raw_uuid=raw
    sent=actual_worker.run()
    if shape in ('native','prefixed','bare','bytes'):
        assert [v['kind'] for v in sent]==['admitted','loaded','result','closed']
        assert actual_worker.calls==dict(device=1,assets=1,load=1,predict=1,reset=1)
        assert sent[2]['raw_text']==' untouched output\n'
    else:
        assert sent==[dict(kind='failed',category='integrity:uuid')]
        assert actual_worker.calls==dict(device=1,assets=0,load=0,predict=0,reset=0)


@pytest.mark.parametrize('stage',['metadata','snapshot','device','disk','assets','post_snapshot','post_metadata','model_load'])
def test_actual_worker_sanitized_earliest_stage(actual_worker,monkeypatch,stage):
    worker=actual_worker
    worker.state.failure=stage
    if stage=='metadata':monkeypatch.setattr(worker.native,'RUNTIME_SHA256','0'*64)
    elif stage=='snapshot':worker.metadata.write_text('invalid')
    elif stage=='disk':monkeypatch.setattr(worker.native.shutil,'disk_usage',lambda path:SimpleNamespace(free=0))
    elif stage=='post_metadata':
        def fail(name):raise RuntimeError(worker.secret)
        monkeypatch.setattr(worker.native,'version',fail)
    sent=worker.run()
    expected={'post_snapshot':'snapshot','post_metadata':'metadata'}.get(stage,stage)
    assert sent[-1]==dict(kind='failed',category='integrity:'+expected)
    assert worker.calls['predict']==0
    assert worker.calls['load']==int(stage=='model_load')
    assert worker.calls['assets']==int(stage in ('assets','post_snapshot','post_metadata','model_load'))
