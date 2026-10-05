"""Finite kit authority and writer tests, entirely generated."""
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import platform
import uuid
import socket
import struct
import time
import shutil
import multiprocessing
import subprocess
import sys
from functools import partial

import pytest

from experiments.leaf_second_opinion import cuda_kit as kit
from experiments.leaf_second_opinion.contracts import CollectionError, canonical_bytes, sha, historical_profile


def authority(tmp_path):
    root = tmp_path.resolve()
    assets = root/"assets"
    assets.mkdir()
    now = datetime.now(timezone.utc)
    stamp = lambda d: d.strftime("%Y-%m-%dT%H:%M:%SZ")
    manifest = dict(schema_version=1, run_id=str(uuid.uuid4()), purpose=kit.PURPOSE,
        kit_sha256s={name: "a"*64 for name in kit.ALLOWLIST},
        profile_sha256=sha(canonical_bytes(historical_profile())), snapshot_revision=kit.REVISION,
        asset_root=str(assets), output_root=str(root/"run"), host_id=platform.node(),
        gpu_uuid="GPU-11111111-2222-3333-4444-555555555555", pci_bus_id="00000000:01:00.0",
        cuda_device="cuda:0", limits=dict(kit.LIMITS), generated_recipe=dict(kit.GENERATED_RECIPE),
        approval_reference="generated-test-only-not-human-authorization")
    approval = dict(schema_version=1, manifest_sha256=sha(canonical_bytes(manifest)),
        run_id=manifest["run_id"], approval_reference=manifest["approval_reference"], operator="test",
        host_id=manifest["host_id"], gpu_uuid=manifest["gpu_uuid"],
        not_before_utc=stamp(now-timedelta(minutes=1)), expires_at_utc=stamp(now+timedelta(hours=1)),
        allowance=dict(asset_admissions=1, loads=1, generations=1, retries=0, warmups=0, paid_actions=0))
    mp, ap = root/"manifest.json", root/"approval.json"
    mp.write_bytes(canonical_bytes(manifest));ap.write_bytes(canonical_bytes(approval))
    return mp, ap, manifest, approval


def test_authority_binding(tmp_path):
    mp, ap, manifest, _ = authority(tmp_path)
    result = kit.read_run_manifest(mp, ap)
    assert result["manifest"] == manifest
    assert result["manifest_sha256"] == sha(mp.read_bytes())
    assert result["approval_sha256"] == sha(ap.read_bytes())
    assert not Path(manifest["output_root"]).exists()


@pytest.mark.parametrize("damage", ["digest", "expired", "future", "extra", "host", "device", "allowance"])
def test_approval_refusal(tmp_path, damage):
    mp, ap, manifest, approval = authority(tmp_path)
    if damage == "digest": approval["manifest_sha256"] = "0"*64
    elif damage == "expired": approval["expires_at_utc"] = "2000-01-01T00:00:00Z"
    elif damage == "future": approval["not_before_utc"] = "2999-01-01T00:00:00Z"
    elif damage == "extra": approval["allow_run"] = True
    elif damage == "host": approval["host_id"] = "wrong"
    elif damage == "device": approval["gpu_uuid"] = "MIG-forbidden"
    else: approval["allowance"]["loads"] = 2
    ap.write_bytes(canonical_bytes(approval))
    with pytest.raises(CollectionError): kit.read_run_manifest(mp, ap)
    assert not Path(manifest["output_root"]).exists()


@pytest.mark.parametrize("damage", ["limits", "profile", "extra", "duplicate", "output"])
def test_manifest_refusal_even_if_digest_updated(tmp_path, damage):
    mp, ap, manifest, approval = authority(tmp_path)
    if damage == "limits": manifest["limits"]["loads"] = 2
    elif damage == "profile": manifest["profile_sha256"] = "0"*64
    elif damage == "extra": manifest["image_path"] = "/not-allowed"
    elif damage == "output": manifest["output_root"] = "relative"
    raw = canonical_bytes(manifest)
    if damage == "duplicate": raw = raw.replace(b'"schema_version":1', b'"schema_version":1,"schema_version":1')
    mp.write_bytes(raw);approval["manifest_sha256"] = sha(raw);ap.write_bytes(canonical_bytes(approval))
    with pytest.raises(CollectionError): kit.read_run_manifest(mp, ap)


def test_missing_approval_no_actions(tmp_path, monkeypatch):
    mp, ap, manifest, _ = authority(tmp_path)
    def forbidden(*a, **k): pytest.fail("native action before authority")
    monkeypatch.setattr(kit, "CudaMonitor", forbidden)
    with pytest.raises(CollectionError): kit.run_validation(tmp_path, Path(manifest["asset_root"]), mp, ap.with_name("missing"))
    assert not Path(manifest["output_root"]).exists()


def test_partial_frame_timeout_and_eof():
    left, right = socket.socketpair()
    try:
        channel = kit.Channel(left)
        right.sendall(struct.pack('!I', 50)+b'{')
        with pytest.raises(CollectionError): channel.receive(time.monotonic()+.05, lambda: None)
        right.close()
        with pytest.raises(CollectionError): channel.receive(time.monotonic()+.05, lambda: None)
    finally:
        left.close();right.close()


def test_blocked_send_bounded():
    left, right = socket.socketpair()
    try:
        left.setsockopt(socket.SOL_SOCKET, socket.SO_SNDBUF, 1024)
        channel = kit.Channel(left)
        started = time.monotonic()
        with pytest.raises(CollectionError):
            channel.send({'data': 'x'*60000}, started+.05, lambda: None)
        assert time.monotonic()-started < .5
    finally:
        left.close();right.close()


class FakeMonitor:
    def __init__(self, gpu_uuid, pci_bus_id, *, deadline):
        self.deadline = deadline
    def sample(self, processes):
        assert time.monotonic() < self.deadline
        return self.report()
    def report(self):
        return dict(gpu={'name': 'generated fake', 'driver': 'fake'}, samples=3,
                    peak_observed_host_rss_bytes=1024, peak_observed_device_used_bytes=0)
    def drain(self, processes, *, deadline):
        for process in processes:
            if process.is_alive(): process.kill()
            process.join(timeout=max(0,deadline-time.monotonic()))
        ok=all(not process.is_alive() for process in processes)
        return dict(ok=ok, unknown=not ok, remaining=0 if ok else None)


def fake_model(sock, manifest, image, deadline):
    channel=kit.Channel(sock)
    try:
        assert channel.receive(deadline,lambda:None)=={'op':'load'}
        channel.send({'kind':'admitted','identity':kit.asset_identity()},deadline,lambda:None)
        channel.send({'kind':'loaded','profile_sha256':manifest['profile_sha256'],
            'mapping':{'gpu_uuid':manifest['gpu_uuid'],'cuda_device':'cuda:0'},
            'software':{'torch':'fake','transformers':'fake','python':platform.python_version()},
            'snapshot_receipt_sha256':'b'*64},deadline,lambda:None)
        assert channel.receive(deadline,lambda:None)=={'op':'predict'}
        channel.send({'kind':'result','raw_text':' early_blight\n',
            'torch_peak_allocated_bytes':123,'torch_peak_reserved_bytes':456},deadline,lambda:None)
        assert channel.receive(deadline,lambda:None)=={'op':'close'}
        channel.send({'kind':'closed'},deadline,lambda:None)
    finally:sock.close()


def sleeping_writer(sock, output, deadline):
    time.sleep(10)


def unconfirmed_writer(sock, output, deadline):
    original=kit.Channel.send
    def lose_ack(self,value,end,check):
        if value=={'kind':'finalized'}:time.sleep(10)
        else:original(self,value,end,check)
    kit.Channel.send=lose_ack
    kit._writer_worker(sock,output,deadline)


def altered_model(mode,sock,manifest,image,deadline):
    original=kit.Channel.send
    def alter(self,value,end,check):
        if value.get('kind')=='admitted' and mode=='load':
            original(self,dict(kind='failed',category='load'),end,check)
            raise RuntimeError('generated load failure')
        if value.get('kind')=='result' and mode in ('prediction','integrity'):
            value=dict(kind='failed',category=mode)
        if (value.get('kind')=='admitted' and mode=='load_stall'
                or value.get('kind')=='result' and mode=='prediction_stall'):
            time.sleep(10)
        original(self,value,end,check)
    kit.Channel.send=alter
    try:fake_model(sock,manifest,image,deadline)
    except RuntimeError:pass


def staged_failure_model(category,sock,manifest,image,deadline):
    channel=kit.Channel(sock)
    try:
        assert channel.receive(deadline,lambda:None)=={'op':'load'}
        channel.send(dict(kind='failed',category=category),deadline,lambda:None)
    finally:sock.close()


class UnknownCleanupMonitor(FakeMonitor):
    def drain(self,processes,*,deadline):
        super().drain(processes,deadline=deadline)
        return dict(ok=False,unknown=True,remaining=None)


def staged(tmp_path):
    mp,ap,manifest,approval=authority(tmp_path)
    root=tmp_path.resolve()/'kit'
    for name in kit.ALLOWLIST:
        target=root/name;target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(Path(name),target)
        manifest['kit_sha256s'][name]=sha(target.read_bytes())
    mp.write_bytes(canonical_bytes(manifest))
    approval['manifest_sha256']=sha(mp.read_bytes());ap.write_bytes(canonical_bytes(approval))
    return root,mp,ap,manifest


def test_complete_fake_run_durable_and_no_resume(tmp_path, monkeypatch):
    root,mp,ap,manifest=staged(tmp_path)
    monkeypatch.setattr(kit,'CudaMonitor',FakeMonitor)
    monkeypatch.setattr(kit,'_model_worker',fake_model)
    before={p.pid for p in multiprocessing.active_children()}
    result=kit.run_validation(root,Path(manifest['asset_root']),mp,ap)
    assert result['status']=='completed'
    assert result['outcome']['raw_text']==' early_blight\n'
    assert result['outcome']['parser_status']=='invalid'
    assert result['counts']==dict(asset_admissions=1,loads_reserved=1,loads_dispatched=1,
        generations_reserved=1,generations_dispatched=1)
    assert result['cleanup']['ok']
    output=Path(manifest['output_root'])
    saved={p.name:p.read_bytes() for p in output.iterdir()}
    inspected=kit.inspect_run(output)
    assert inspected['status']=='unknown'
    assert inspected['computation_status']=='completed'
    assert not inspected['writer_completion_confirmed']
    assert result['writer_completion_confirmed']
    with pytest.raises(CollectionError):kit.run_validation(root,Path(manifest['asset_root']),mp,ap)
    assert saved=={p.name:p.read_bytes() for p in output.iterdir()}
    assert {p.pid for p in multiprocessing.active_children()}==before
    (output/'events.jsonl').write_bytes(saved['events.jsonl']+b'{}\n')
    with pytest.raises(CollectionError):kit.inspect_run(output)


def test_blocked_writer_never_dispatches_model(tmp_path, monkeypatch):
    root,mp,ap,manifest=staged(tmp_path)
    monkeypatch.setattr(kit,'CudaMonitor',FakeMonitor)
    monkeypatch.setattr(kit,'_writer_worker',sleeping_writer)
    monkeypatch.setattr(kit,'_operation_deadline',lambda end: min(end,time.monotonic()+.1))
    def forbidden(*args):pytest.fail('model started before durable reservation')
    monkeypatch.setattr(kit,'_model_worker',forbidden)
    started=time.monotonic()
    with pytest.raises(CollectionError):kit.run_validation(root,Path(manifest['asset_root']),mp,ap)
    assert time.monotonic()-started<2
    assert not multiprocessing.active_children()


def test_published_candidate_with_lost_ack_never_inspects_as_completed(tmp_path, monkeypatch):
    root,mp,ap,manifest=staged(tmp_path)
    monkeypatch.setattr(kit,'CudaMonitor',FakeMonitor)
    monkeypatch.setattr(kit,'_model_worker',fake_model)
    monkeypatch.setattr(kit,'_writer_worker',unconfirmed_writer)
    monkeypatch.setattr(kit,'_operation_deadline',lambda end:min(end,time.monotonic()+.4))
    with pytest.raises(CollectionError):kit.run_validation(root,Path(manifest['asset_root']),mp,ap)
    inspected=kit.inspect_run(Path(manifest['output_root']))
    assert inspected['status']=='unknown'
    assert inspected['computation_status']=='completed'
    assert inspected['outcome']['raw_text']==' early_blight\n'
    assert not inspected['writer_completion_confirmed']
    assert not multiprocessing.active_children()


@pytest.mark.parametrize('mode,status', [('load','failed'),('prediction','failed'),('integrity','refused')])
def test_observed_failure_is_not_unknown(tmp_path,monkeypatch,mode,status):
    root,mp,ap,manifest=staged(tmp_path)
    monkeypatch.setattr(kit,'CudaMonitor',FakeMonitor)
    monkeypatch.setattr(kit,'_model_worker',partial(altered_model,mode))
    result=kit.run_validation(root,Path(manifest['asset_root']),mp,ap)
    assert result['status']==status
    assert result['error']==mode
    assert result['outcome'] is None
    assert result['counts']['generations_dispatched']==int(mode!='load')


@pytest.mark.parametrize('mode', ['load_stall','prediction_stall'])
def test_phase_stall_is_bounded_and_never_retried(tmp_path,monkeypatch,mode):
    root,mp,ap,manifest=staged(tmp_path)
    monkeypatch.setattr(kit,'CudaMonitor',FakeMonitor)
    monkeypatch.setattr(kit,'_model_worker',partial(altered_model,mode))
    monkeypatch.setattr(kit,'_phase_deadline',lambda end,seconds:min(end,time.monotonic()+.3))
    started=time.monotonic()
    result=kit.run_validation(root,Path(manifest['asset_root']),mp,ap)
    assert result['status']=='unknown'
    assert result['counts']['loads_dispatched']==1
    assert result['counts']['generations_dispatched']==int(mode=='prediction_stall')
    assert time.monotonic()-started<2
    assert not multiprocessing.active_children()


def test_known_result_survives_unknown_cleanup(tmp_path,monkeypatch):
    root,mp,ap,manifest=staged(tmp_path)
    monkeypatch.setattr(kit,'CudaMonitor',UnknownCleanupMonitor)
    monkeypatch.setattr(kit,'_model_worker',fake_model)
    result=kit.run_validation(root,Path(manifest['asset_root']),mp,ap)
    assert result['status']=='unknown' and result['cleanup']['remaining'] is None
    assert result['outcome']['raw_text']==' early_blight\n'


@pytest.mark.parametrize('damage', ['raw', 'parser', 'counts', 'load'])
def test_receipt_reconstructs_evidence(tmp_path, monkeypatch, damage):
    root,mp,ap,manifest=staged(tmp_path)
    monkeypatch.setattr(kit,'CudaMonitor',FakeMonitor)
    monkeypatch.setattr(kit,'_model_worker',fake_model)
    kit.run_validation(root,Path(manifest['asset_root']),mp,ap)
    output=Path(manifest['output_root'])
    path=output/'receipt.json'
    receipt=json.loads(path.read_bytes())
    if damage=='raw':receipt['outcome']['raw_text']='healthy'
    elif damage=='parser':receipt['outcome']['parser_status']='valid'
    elif damage=='counts':
        receipt['status']='unknown'
        receipt['counts']['loads_dispatched']=0
    else:receipt['load']['snapshot_receipt_sha256']='f'*64
    path.write_bytes(canonical_bytes(receipt))
    before={p.name:p.read_bytes() for p in output.iterdir()}
    with pytest.raises(CollectionError):kit.inspect_run(output)
    assert before=={p.name:p.read_bytes() for p in output.iterdir()}


def test_portable_closure_has_no_workspace_fallback(tmp_path):
    root,mp,ap,manifest=staged(tmp_path)
    assert kit.check_kit(root,manifest)['bytes']<=2*2**20
    code='''import sys
from pathlib import Path
root=Path(sys.argv[1])
sys.path[:0]=[str(root),str(root/'src')]
class Trap:
 def find_spec(self, fullname, *args):
  if fullname.split('.')[0] in {'torch','transformers','PIL','psutil'}:
   raise AssertionError(fullname)
sys.meta_path.insert(0,Trap())
from experiments.leaf_second_opinion import cuda_kit, qwen_native
cuda_kit.asset_identity()
for name,module in tuple(sys.modules.items()):
 if name.startswith(('experiments.','leaflab.')) and getattr(module,'__file__',None):
  assert Path(module.__file__).is_relative_to(root), name
'''
    result=subprocess.run([sys.executable,'-I','-B','-c',code,str(root)],
        cwd=tmp_path,capture_output=True,text=True,timeout=10)
    assert result.returncode==0,result.stderr
    (root/'package_manifest.json').write_text('{}')
    with pytest.raises(CollectionError):kit.check_kit(root,manifest)


@pytest.mark.parametrize('boundary',['active','final_send','final_ack'])
def test_interrupt_preserved_after_independent_process_cleanup(tmp_path,monkeypatch,boundary):
    root,mp,ap,manifest=staged(tmp_path)
    monkeypatch.setattr(kit,'CudaMonitor',FakeMonitor)
    monkeypatch.setattr(kit,'_model_worker',fake_model)
    if boundary=='final_ack':monkeypatch.setattr(kit,'_writer_worker',unconfirmed_writer)
    original_send,original_receive=kit.Channel.send,kit.Channel.receive
    interrupt=KeyboardInterrupt('generated supervisor interrupt')
    finalizing=False;dispatched=[]
    def send(self,value,*args):
        nonlocal finalizing
        dispatched.append(value.get('op'))
        if boundary=='active' and value.get('op')=='load':raise interrupt
        if value.get('op')=='finalize':
            finalizing=True
            if boundary=='final_send':raise interrupt
        return original_send(self,value,*args)
    def receive(self,*args):
        if boundary=='final_ack' and finalizing:raise interrupt
        return original_receive(self,*args)
    monkeypatch.setattr(kit.Channel,'send',send)
    monkeypatch.setattr(kit.Channel,'receive',receive)
    before={p.pid for p in multiprocessing.active_children()}
    try:
        with pytest.raises(KeyboardInterrupt) as caught:
            kit.run_validation(root,Path(manifest['asset_root']),mp,ap)
        assert caught.value is interrupt
        assert {p.pid for p in multiprocessing.active_children()}==before
        if boundary=='active':assert 'predict' not in dispatched
        output=Path(manifest['output_root'])
        if (output/'events.jsonl').exists():assert kit.inspect_run(output)['status']=='unknown'
    finally:
        for child in multiprocessing.active_children():
            if child.pid not in before:child.kill();child.join(timeout=2)


@pytest.mark.parametrize('late',['total','approval','cancel'])
def test_final_inspection_cannot_promote_late_or_cancelled_success(tmp_path,monkeypatch,late):
    root,mp,ap,manifest=staged(tmp_path)
    if late=='approval':
        approval=json.loads(ap.read_bytes())
        approval['expires_at_utc']=(datetime.now(timezone.utc)+timedelta(seconds=60)).strftime('%Y-%m-%dT%H:%M:%SZ')
        ap.write_bytes(canonical_bytes(approval))
    monkeypatch.setattr(kit,'CudaMonitor',FakeMonitor)
    monkeypatch.setattr(kit,'_model_worker',fake_model)
    original_inspect,original_clock=kit.inspect_run,time.monotonic
    offset=0.;cancelled=False;saved={}
    monkeypatch.setattr(kit.time,'monotonic',lambda:original_clock()+offset)
    def delayed(output):
        nonlocal offset,cancelled
        result=original_inspect(output)
        saved.update({p.name:p.read_bytes() for p in output.iterdir()})
        offset=1201 if late=='total' else 61 if late=='approval' else 0
        cancelled=late=='cancel'
        return result
    monkeypatch.setattr(kit,'inspect_run',delayed)
    with pytest.raises(CollectionError):
        kit.run_validation(root,Path(manifest['asset_root']),mp,ap,cancel=lambda:cancelled)
    output=Path(manifest['output_root'])
    assert saved=={p.name:p.read_bytes() for p in output.iterdir()}
    assert original_inspect(output)['status']=='unknown'


@pytest.mark.parametrize('category', ['integrity:metadata','integrity:snapshot','integrity:device',
    'integrity:uuid','integrity:disk','integrity:assets','integrity:model_load','load:model_load',
    'integrity','load'])
def test_stage_and_legacy_failure_roundtrip(tmp_path,monkeypatch,category):
    root,mp,ap,manifest=staged(tmp_path)
    monkeypatch.setattr(kit,'CudaMonitor',FakeMonitor)
    monkeypatch.setattr(kit,'_model_worker',partial(staged_failure_model,category))
    result=kit.run_validation(root,Path(manifest['asset_root']),mp,ap)
    assert result['status']==('failed' if category.startswith('load') else 'refused')
    assert result['error']==category
    assert result['counts']['loads_dispatched']==1 and result['counts']['generations_dispatched']==0
    assert result['cleanup']['ok'] and result['writer_completion_confirmed']
    retained=kit.inspect_run(Path(manifest['output_root']))
    assert retained['status']=='unknown' and retained['computation_error']==category
    assert not retained['writer_completion_confirmed']


def test_unlisted_worker_stage_is_not_serialized(tmp_path,monkeypatch):
    root,mp,ap,manifest=staged(tmp_path)
    monkeypatch.setattr(kit,'CudaMonitor',FakeMonitor)
    secret='integrity:/private/SECRET'
    monkeypatch.setattr(kit,'_model_worker',partial(staged_failure_model,secret))
    result=kit.run_validation(root,Path(manifest['asset_root']),mp,ap)
    assert result['status']=='unknown' and secret not in json.dumps(result)
    assert all(secret.encode() not in p.read_bytes() for p in Path(manifest['output_root']).iterdir())
    receipt=Path(manifest['output_root'])/'receipt.json'
    value=json.loads(receipt.read_bytes())
    value['computation_error']=secret
    receipt.write_bytes(canonical_bytes(value))
    with pytest.raises(CollectionError):kit.inspect_run(receipt.parent)
