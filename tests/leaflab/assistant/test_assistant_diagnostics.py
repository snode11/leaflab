import hashlib
import json
import sys
from unittest.mock import patch

import pytest

from leaflab.assistant import diagnostics,understand
from test_app_storage import image_bytes
from test_assistant_understand import runtime


@pytest.fixture
def snapshot(tmp_path,monkeypatch):
    # Exercise the real admission function with a tiny authenticated synthetic
    # snapshot, not a replacement describe_image or skipped verification call.
    path=understand._snapshot(tmp_path);path.mkdir(parents=True)
    raw=json.dumps({'model_type':'qwen3_vl','architectures':['Qwen3VLForConditionalGeneration']}).encode()
    blob=hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()
    (path/'config.json').write_bytes(raw)
    metadata=path/'.cache/huggingface/download';metadata.mkdir(parents=True)
    (metadata/'config.json.metadata').write_text(understand.REVISION+'\n'+blob+'\n1729000000.25\n')
    monkeypatch.setattr(understand,'SMALL',('config.json',));monkeypatch.setattr(understand,'SHARDS',{})
    monkeypatch.setattr(understand,'CONFIG_BLOB',blob)
    return tmp_path


def test_original_success_control_flow_and_trace_restoration(snapshot):
    modules,calls=runtime();events=[];original=understand.describe_image
    before=sys.gettrace()
    with patch.object(understand,'_runtime_modules',return_value=modules):
        result,report=diagnostics.diagnose_image(image_bytes(),legacy_root=snapshot,on_event=events.append)
    assert understand.describe_image is original and sys.gettrace() is before
    assert result['text']==' A green leaf.\n' and result['identity']['input_tokens']==12
    assert report['status']=='passed' and report['category'] is None
    assert report['input_tokens']==12 and report['output_tokens']==2
    assert report['prepared_size'] and report['producer_sha256']==diagnostics.PRODUCER_SHA256
    stages=[e['stage'] for e in events if e['status']=='entered']
    assert stages.index('snapshot')<stages.index('model_load')<stages.index('generate')<stages.index('decode')
    assert next(c[1] for c in calls if isinstance(c,tuple) and c[0]=='model')['local_files_only'] is True
    generate=next(c[1] for c in calls if isinstance(c,tuple) and c[0]=='generate')
    assert generate['do_sample'] is False and generate['num_beams']==1 and generate['max_new_tokens']==128
    assert 'temperature' not in generate
    assert next(c[1] for c in calls if isinstance(c,tuple) and c[0]=='decode')==[[91,92]]
    assert all(set(e)=={'stage','status','elapsed_seconds','resources'} for e in events)


@pytest.mark.parametrize('stage,exception,category',[
    ('model_load',MemoryError,'memory'),('model_to_mps',RuntimeError,'unknown'),
    ('template',TypeError,'operator'),('generate',NotImplementedError,'operator'),
    ('decode',ValueError,'decode')])
def test_observe_original_propagating_error_without_secret_retention(snapshot,stage,exception,category):
    modules,_=runtime();native=modules[1]
    target,method={
        'model_load':(native.Qwen3VLForConditionalGeneration,'from_pretrained'),
        'model_to_mps':(native.Qwen3VLForConditionalGeneration,'to'),
        'template':(native.AutoProcessor,'apply_chat_template'),
        'generate':(native.Qwen3VLForConditionalGeneration,'generate'),
        'decode':(native.AutoProcessor,'batch_decode')}[stage]
    with patch.object(understand,'_runtime_modules',return_value=modules),patch.object(target,method,
            side_effect=exception('/private/SECRET credential image-bytes')):
        result,report=diagnostics.diagnose_image(image_bytes(),legacy_root=snapshot)
    assert result is None and report['status']=='failed' and report['error']=='runtime_failure'
    assert report['failure_stage']==stage and report['category']==category
    raw=json.dumps(report,allow_nan=False)
    assert not any(s in raw for s in ('SECRET','/private','credential','image-bytes','traceback','__context__'))
    assert sys.gettrace() is None


def test_original_bounds_and_handled_cleanup_are_not_confused(snapshot):
    modules,calls=runtime(tokens=1537)
    with patch.object(understand,'_runtime_modules',return_value=modules):
        result,report=diagnostics.diagnose_image(image_bytes(),legacy_root=snapshot)
    assert result is None and report['category']=='bounds' and report['failure_stage']=='input_bounds'
    assert report['input_tokens']==1537 and report['output_tokens'] is None
    assert not any(isinstance(c,tuple) and c[0]=='generate' for c in calls)
    modules,_=runtime()
    with patch.object(understand,'_runtime_modules',return_value=modules),patch.object(modules[0].mps,
            'empty_cache',side_effect=MemoryError('SECRET cleanup')):
        result,report=diagnostics.diagnose_image(image_bytes(),legacy_root=snapshot)
    assert result and report['status']=='passed' and report['category'] is None


def test_real_snapshot_failure_stops_before_heavy_boundary(snapshot):
    (understand._snapshot(snapshot)/'config.json').write_bytes(b'changed')
    with patch.object(understand,'_runtime_modules',side_effect=AssertionError('heavy')):
        result,report=diagnostics.diagnose_image(image_bytes(),legacy_root=snapshot)
    assert result is None and report['error']=='identity_changed'
    assert report['category']=='identity' and report['failure_stage']=='snapshot'


def test_source_mismatch_refuses_before_original_call(snapshot,monkeypatch):
    monkeypatch.setattr(diagnostics,'PRODUCER_SHA256','0'*64)
    with patch.object(understand,'_runtime_modules',side_effect=AssertionError('heavy')):
        with pytest.raises(ValueError,match='producer identity'):
            diagnostics.diagnose_image(image_bytes(),legacy_root=snapshot)


def test_process_control_propagates_and_previous_trace_is_restored(snapshot):
    modules,_=runtime();prior=lambda *args:None
    sys.settrace(prior)
    try:
        with patch.object(understand,'_runtime_modules',side_effect=KeyboardInterrupt):
            with pytest.raises(KeyboardInterrupt):diagnostics.diagnose_image(image_bytes(),legacy_root=snapshot)
        assert sys.gettrace() is prior
    finally:sys.settrace(None)


def test_cli_generated_authenticated_input_private_exclusive_outputs(snapshot,tmp_path,monkeypatch,capsys):
    data=image_bytes();image=tmp_path/'generated.jpg';image.write_bytes(data)
    digest=hashlib.sha256(data).hexdigest();monkeypatch.setattr(diagnostics,'C01_SHA256',digest)
    output=tmp_path/'diagnostic';modules,_=runtime()
    args=['--legacy-root',str(snapshot),'--input',str(image),'--input-sha256',digest,'--output',str(output)]
    with patch.object(understand,'_runtime_modules',return_value=modules):
        assert diagnostics.main(args)==0
    report=json.loads((output/'diagnostic.json').read_text())
    assert report['status']=='passed' and json.loads((output/'result.json').read_text())['text']==' A green leaf.\n'
    assert all(json.loads(line)['stage'] for line in (output/'events.jsonl').read_text().splitlines())
    assert output.stat().st_mode&0o777==0o700
    assert all(p.stat().st_mode&0o777==0o600 for p in output.iterdir())
    before={p.name:p.read_bytes() for p in output.iterdir()}
    assert diagnostics.main(args)==2
    assert before=={p.name:p.read_bytes() for p in output.iterdir()}
    assert str(tmp_path) not in capsys.readouterr().out


def test_cli_hash_mismatch_refuses_before_output_or_runtime(snapshot,tmp_path,capsys):
    image=tmp_path/'generated.jpg';image.write_bytes(image_bytes());output=tmp_path/'diagnostic'
    with patch.object(understand,'_runtime_modules',side_effect=AssertionError('heavy')):
        assert diagnostics.main(['--legacy-root',str(snapshot),'--input',str(image),
            '--input-sha256',diagnostics.C01_SHA256,'--output',str(output)])==2
    assert not output.exists() and 'SECRET' not in capsys.readouterr().err


def test_module_and_help_do_not_import_ml(snapshot,capsys):
    import ast
    tree=ast.parse(open(diagnostics.__file__).read())
    for node in tree.body:
        if isinstance(node,ast.Import):assert not {n.name.split('.')[0] for n in node.names}&{'torch','transformers','PIL'}
        if isinstance(node,ast.ImportFrom):assert (node.module or '').split('.')[0] not in ('torch','transformers','PIL')
    with pytest.raises(SystemExit) as exc:diagnostics.main(['--help'])
    assert exc.value.code==0 and '--input-sha256' in capsys.readouterr().out


@pytest.mark.parametrize('method',['connect','connect_ex'])
def test_network_attempt_is_denied_and_address_not_retained(snapshot,method):
    import socket
    modules,_=runtime();original=getattr(socket.socket,method)
    def blocked_load(*args,**kwargs):
        with socket.socket() as connection:getattr(connection,method)(('SECRET.invalid',443))
        pytest.fail('network was allowed')
    with patch.object(understand,'_runtime_modules',return_value=modules),patch.object(
            modules[1].Qwen3VLForConditionalGeneration,'from_pretrained',blocked_load):
        result,report=diagnostics.diagnose_image(image_bytes(),legacy_root=snapshot)
    assert result is None and report['network_attempts']==1 and report['category']=='network'
    assert 'SECRET' not in json.dumps(report) and getattr(socket.socket,method) is original


def test_event_writer_failure_is_diagnostic_not_model_failure(snapshot):
    def broken(event):raise OSError('SECRET path')
    with patch.object(understand,'_runtime_modules',side_effect=AssertionError('heavy')):
        result,report=diagnostics.diagnose_image(image_bytes(),legacy_root=snapshot,on_event=broken)
    assert result is None and report['error']=='diagnostic_failure'
    assert report['category']=='diagnostic' and 'SECRET' not in json.dumps(report)
    assert sys.gettrace() is None


@pytest.mark.parametrize('message,category',[
    ('MPS backend out of memory SECRET allocation /private/path','memory'),
    ('Placeholder storage has not been allocated on MPS device SECRET','device'),
    ("The operator SECRET is not implemented for the MPS device /private/path",'operator')])
def test_closed_native_signatures_classify_without_retaining_messages(snapshot,message,category):
    modules,_=runtime()
    with patch.object(understand,'_runtime_modules',return_value=modules),patch.object(
            modules[1].Qwen3VLForConditionalGeneration,'generate',side_effect=RuntimeError(message)):
        result,report=diagnostics.diagnose_image(image_bytes(),legacy_root=snapshot)
    assert result is None and report['category']==category and report['failure_stage']=='generate'
    assert 'SECRET' not in json.dumps(report) and '/private' not in json.dumps(report)


def test_dns_resolution_is_also_denied_before_any_network(snapshot):
    import socket
    modules,_=runtime();original=socket.getaddrinfo
    def load(*args,**kwargs):return socket.getaddrinfo('SECRET.invalid',443)
    with patch.object(socket,'getaddrinfo',side_effect=AssertionError('real DNS forbidden')) as resolver,patch.object(understand,'_runtime_modules',return_value=modules),patch.object(
            modules[1].Qwen3VLForConditionalGeneration,'from_pretrained',load):
        result,report=diagnostics.diagnose_image(image_bytes(),legacy_root=snapshot)
        assert not resolver.called
    assert result is None and report['category']=='network' and report['network_attempts']==1
    assert 'SECRET' not in json.dumps(report) and socket.getaddrinfo is original


def test_mps_counters_only_after_original_model_transfer(snapshot,monkeypatch):
    modules,_=runtime();transferred=[False];samples=[]
    original=modules[1].Qwen3VLForConditionalGeneration.to
    def transfer(self,device):
        result=original(self,device);transferred[0]=True;return result
    def allocated():samples.append(transferred[0]);return 4096
    monkeypatch.setattr(modules[0].mps,'current_allocated_memory',allocated,raising=False)
    monkeypatch.setattr(modules[0].mps,'driver_allocated_memory',lambda:8192,raising=False)
    with patch.object(understand,'_runtime_modules',return_value=modules),patch.object(
            modules[1].Qwen3VLForConditionalGeneration,'to',transfer):
        result,report=diagnostics.diagnose_image(image_bytes(),legacy_root=snapshot)
    assert result and samples and all(samples)
    early=next(e for e in report['events'] if e['stage']=='model_to_mps')
    later=next(e for e in report['events'] if e['stage']=='template')
    assert early['resources']['mps_allocated_bytes'] is None
    assert later['resources']['mps_allocated_bytes']==4096


def test_cli_disk_floor_refuses_before_output_and_runtime(snapshot,tmp_path,monkeypatch):
    from types import SimpleNamespace
    data=image_bytes();image=tmp_path/'generated.jpg';image.write_bytes(data)
    digest=hashlib.sha256(data).hexdigest();monkeypatch.setattr(diagnostics,'C01_SHA256',digest)
    monkeypatch.setattr(diagnostics.shutil,'disk_usage',lambda _:SimpleNamespace(free=0))
    output=tmp_path/'diagnostic'
    with patch.object(understand,'_runtime_modules',side_effect=AssertionError('heavy')):
        assert diagnostics.main(['--legacy-root',str(snapshot),'--input',str(image),
            '--input-sha256',digest,'--output',str(output)])==2
    assert not output.exists()
