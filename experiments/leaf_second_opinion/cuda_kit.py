"""Single generated-image validation kit. Administrative records are not consent."""
from datetime import datetime, timezone
import hashlib
import io
import multiprocessing
import os
from pathlib import Path
import platform
import re
import select
import shutil
import socket
import struct
import time
import uuid

from .admission import read_small
from .contracts import (CollectionError, PARSER, REVISION, canonical_bytes, decode_json,
                        historical_profile, require, sha)
from .cuda_monitor import CudaMonitor, POLL, alive, join

PURPOSE = 'single_generated_qwen_cuda_validation'
MAX_EVENT = 65536
MAX_REPORT = 2**20
LOAD_STAGES = ('metadata','snapshot','device','uuid','disk','assets','model_load')
LOAD_ERRORS = frozenset(('integrity','load')) | frozenset(
    category+':'+stage for category in ('integrity','load') for stage in LOAD_STAGES)
LIMITS = dict(asset_admissions=1, loads=1, generations=1, retries=0, warmups=0,
              load_seconds=600, prediction_seconds=300, total_seconds=1200,
              cleanup_seconds=5, finalization_seconds=10, host_bytes=32*2**30,
              device_bytes=24*2**30, report_bytes=MAX_REPORT, headroom_bytes=15*2**30)
GENERATED_RECIPE = dict(width=448, height=448, mode='RGB', colour=[13,81,142],
                        format='JPEG', quality=95, exif=False)
ALLOWLIST = (
    'scripts/second_opinion_qwen_cuda_smoke.py',
    *(f'experiments/leaf_second_opinion/{name}.py' for name in
      ('__init__','contracts','admission','native_preflight','qwen_native','cuda_kit','cuda_monitor')),
    'experiments/leaf_reference/qwen_runtime.py','experiments/leaf_reference/data.py',
    'src/leaflab/__init__.py','src/leaflab/assistant/__init__.py','src/leaflab/assistant/understand.py',
    *(f'src/leaflab/storage/{name}.py' for name in ('__init__','errors','files','store','images','schema')),
    'docs/guides/2026-10-04_second_opinion_cuda_kit.md')


def _utc():
    return datetime.now(timezone.utc)


def _stamp():
    return _utc().strftime('%Y-%m-%dT%H:%M:%SZ')


def _date(value):
    require(type(value) is str, 'UTC time required')
    try:
        return datetime.strptime(value, '%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=timezone.utc)
    except ValueError:
        raise CollectionError('canonical UTC time required') from None


def _path(value):
    require(type(value) is str, 'absolute path required')
    path = Path(value)
    require(path.is_absolute() and path.resolve() == path and '..' not in path.parts,
            'canonical real path required')
    return path


def _closed(value, fields):
    require(type(value) is dict and set(value) == set(fields.split()), 'closed fields required')


def _same(left, right):
    return canonical_bytes(left) == canonical_bytes(right)


def _manifest(value):
    _closed(value, 'schema_version run_id purpose kit_sha256s profile_sha256 snapshot_revision asset_root '
        'output_root host_id gpu_uuid pci_bus_id cuda_device limits generated_recipe approval_reference')
    require(type(value['schema_version']) is int and value['schema_version'] == 1
            and value['purpose'] == PURPOSE and value['snapshot_revision'] == REVISION
            and value['cuda_device'] == 'cuda:0', 'fixed run identity required')
    try:
        require(type(value['run_id']) is str and str(uuid.UUID(value['run_id'])) == value['run_id'], 'run UUID')
    except (ValueError, TypeError):
        raise CollectionError('run UUID required') from None
    for name in ('host_id','approval_reference'):
        require(type(value[name]) is str and 0 < len(value[name]) <= 256, 'run identity text')
    require(type(value['gpu_uuid']) is str and re.fullmatch(
        r'GPU-[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}', value['gpu_uuid']), 'physical GPU UUID required')
    require(type(value['pci_bus_id']) is str and re.fullmatch(
        r'[0-9A-Fa-f]{8}:[0-9A-Fa-f]{2}:[0-9A-Fa-f]{2}\.[0-7]', value['pci_bus_id']), 'PCI identity required')
    require(_same(value['limits'], LIMITS) and _same(value['generated_recipe'], GENERATED_RECIPE)
            and value['profile_sha256'] == sha(canonical_bytes(historical_profile())), 'fixed recipe/limits required')
    mapping = value['kit_sha256s']
    require(type(mapping) is dict and set(mapping) == set(ALLOWLIST)
            and all(type(v) is str and re.fullmatch('[0-9a-f]{64}', v) for v in mapping.values()), 'kit identity map')
    require(_path(value['asset_root']).is_dir() and _path(value['output_root']).parent.is_dir(), 'local roots required')


def read_run_manifest(path, approval_path):
    raw, approval_raw = read_small(path, MAX_EVENT), read_small(approval_path, MAX_EVENT)
    value, approval = decode_json(raw), decode_json(approval_raw)
    _manifest(value)
    _closed(approval, 'schema_version manifest_sha256 run_id approval_reference operator host_id gpu_uuid '
                      'not_before_utc expires_at_utc allowance')
    require(raw == canonical_bytes(value) and approval_raw == canonical_bytes(approval), 'canonical records required')
    require(type(approval['schema_version']) is int and approval['schema_version'] == 1
            and approval['manifest_sha256'] == sha(raw), 'approved manifest digest mismatch')
    require(all(approval[k] == value[k] for k in ('run_id','approval_reference','host_id','gpu_uuid'))
            and value['host_id'] == platform.node(), 'approved host/run/device mismatch')
    require(type(approval['operator']) is str and 0 < len(approval['operator']) <= 256, 'named operator required')
    require(_same(approval['allowance'], dict(asset_admissions=1,loads=1,generations=1,retries=0,warmups=0,paid_actions=0)),
            'finite allowance required')
    require(_date(approval['not_before_utc']) <= _utc() < _date(approval['expires_at_utc']), 'approval outside validity')
    return dict(manifest=value, manifest_sha256=sha(raw), approval_sha256=sha(approval_raw),
                expires_at_utc=approval['expires_at_utc'])


def check_kit(kit_root, manifest):
    root = _path(str(kit_root))
    _manifest(manifest)
    require(root.is_dir(), 'kit root required')
    actual = set()
    for path in root.rglob('*'):
        require(not path.is_symlink(), 'linked kit entry refused')
        if path.is_file():
            actual.add(path.relative_to(root).as_posix())
        else:
            require(path.is_dir(), 'special kit entry refused')
    require(actual == set(ALLOWLIST), 'exact source-only kit closure required')
    total = 0
    for name in ALLOWLIST:
        raw = read_small(root/name, 2**20)
        total += len(raw)
        require(total <= 2*2**20 and sha(raw) == manifest['kit_sha256s'][name], 'kit bytes changed')
    return dict(files=len(actual), bytes=total, kit_sha256=sha(canonical_bytes(manifest['kit_sha256s'])))


class Channel:
    """Bounded nonblocking frame reader/writer; readiness is not a complete frame."""
    def __init__(self, sock):
        self.sock = sock
        sock.setblocking(False)
        self.buffer = b''

    def _wait(self, deadline, check, *, writing=False):
        check()
        remaining = deadline-time.monotonic()
        require(remaining > 0, 'protocol deadline')
        select.select([] if writing else [self.sock], [self.sock] if writing else [], [], min(POLL,remaining))

    def send(self, value, deadline, check):
        raw = canonical_bytes(value)
        require(len(raw) <= MAX_EVENT, 'message bound')
        pending = memoryview(struct.pack('!I',len(raw))+raw)
        while pending:
            self._wait(deadline, check, writing=True)
            try:
                count = self.sock.send(pending)
            except BlockingIOError:
                continue
            except OSError:
                raise CollectionError('protocol send failed') from None
            require(count > 0, 'protocol send closed')
            pending = pending[count:]

    def receive(self, deadline, check):
        while True:
            check()
            require(time.monotonic() < deadline, 'protocol deadline')
            if len(self.buffer) >= 4:
                size = struct.unpack('!I',self.buffer[:4])[0]
                require(0 < size <= MAX_EVENT, 'frame bound')
                if len(self.buffer) >= size+4:
                    raw,self.buffer = self.buffer[4:size+4],self.buffer[size+4:]
                    return decode_json(raw)
            self._wait(deadline,check)
            try:
                raw = self.sock.recv(MAX_EVENT+4-len(self.buffer))
            except BlockingIOError:
                continue
            except OSError:
                raise CollectionError('protocol receive failed') from None
            require(raw, 'protocol incomplete/closed')
            self.buffer += raw


def _spawn(target, args):
    parent, child = socket.socketpair()
    process = multiprocessing.get_context('spawn').Process(target=target,args=(child,*args),daemon=True)
    try:
        process.start()
    except BaseException:
        parent.close();child.close()
        raise
    child.close()
    return process, Channel(parent)


class _ObservedLoadFailure(CollectionError):
    def __init__(self,category):
        self.category=category


def _load_failure(message):
    if type(message) is dict and message.get('kind')=='failed':
        _closed(message,'kind category')
        require(type(message['category']) is str and message['category'] in LOAD_ERRORS, 'load failure category')
        raise _ObservedLoadFailure(message['category'])


def run_validation(kit_root, asset_root, run_manifest, approval_path, *, cancel=lambda: False):
    started = time.monotonic()
    started_utc = _stamp()
    binding = read_run_manifest(run_manifest, approval_path)
    manifest = binding['manifest']
    deadline = min(started+LIMITS['total_seconds'],
                   time.monotonic()+(_date(binding['expires_at_utc'])-_utc()).total_seconds())
    work_deadline = deadline-LIMITS['finalization_seconds']
    require(time.monotonic() < work_deadline and not cancel(), 'no remaining authorized work time')
    check_kit(kit_root, manifest)
    require(_path(str(asset_root)) == _path(manifest['asset_root']), 'asset root differs from approved root')
    output = _path(manifest['output_root'])
    require(not output.exists() and not output.is_symlink(), 'existing run refuses redispatch')
    require(shutil.disk_usage(output.parent).free >= LIMITS['headroom_bytes']+MAX_REPORT,
            'receipt headroom unavailable')
    image, pillow = _generated_image()
    require(time.monotonic() < work_deadline and not cancel(), 'admission consumed work deadline')
    monitor = CudaMonitor(manifest['gpu_uuid'],manifest['pci_bus_id'],deadline=deadline)
    processes, channels = [], []
    writer = model = None
    counts = dict(asset_admissions=0,loads_reserved=0,loads_dispatched=0,
                  generations_reserved=0,generations_dispatched=0)
    identity = dict(manifest=manifest,manifest_sha256=binding['manifest_sha256'],
                    approval_sha256=binding['approval_sha256'],generated_sha256=sha(image),
                    pillow_version=pillow,started_utc=started_utc)
    summary = dict(schema_version=1,identity=identity,status='unknown',error='interrupted',
                   outcome=None,counts=counts,load=None,prediction=None,monitor=None,
                   cleanup=dict(ok=False,unknown=True,remaining=None),elapsed_seconds=0.,
                   limitations='Generated interface only; no accuracy/campaign/consent claim. Sampled memory is not a peak guarantee.')
    def check():
        require(not cancel() and time.monotonic() < deadline, 'cancelled or total deadline')
        monitor.sample(tuple(processes))
    def write(kind, value, end):
        limit = _operation_deadline(end)
        writer_channel.send(dict(op='append',kind=kind,value=value),limit,check)
        answer = writer_channel.receive(limit,check)
        _closed(answer,'kind sequence')
        require(answer['kind']=='written', 'writer acknowledgement refused')
    finalized = False
    interrupted = None
    try:
        writer,writer_channel = _spawn(_writer_worker,(str(output),deadline))
        processes.append(writer);channels.append(writer_channel)
        write('reservation',identity,work_deadline)
        counts['loads_reserved']=1
        write('reserve_load',dict(count=1),work_deadline)
        model,model_channel = _spawn(_model_worker,(manifest,image,work_deadline))
        processes.append(model);channels.append(model_channel)
        load_started=time.monotonic()
        load_end=_phase_deadline(work_deadline,LIMITS['load_seconds'])
        # Once send is entered its outcome may be uncertain; charge it first.
        counts['loads_dispatched']=1
        write('dispatch_load',dict(count=1),load_end)
        model_channel.send({'op':'load'},load_end,check)
        admitted=model_channel.receive(load_end,check)
        _load_failure(admitted)
        require(_same(admitted,dict(kind='admitted',identity=asset_identity())), 'asset admission message refused')
        counts['asset_admissions']=1
        write('admitted',admitted['identity'],load_end)
        loaded=model_channel.receive(load_end,check)
        _load_failure(loaded)
        _closed(loaded,'kind profile_sha256 mapping software snapshot_receipt_sha256')
        require(loaded['kind']=='loaded' and loaded['profile_sha256']==manifest['profile_sha256']
                and _same(loaded['mapping'],dict(gpu_uuid=manifest['gpu_uuid'],cuda_device='cuda:0'))
                and type(loaded['snapshot_receipt_sha256']) is str
                and re.fullmatch('[0-9a-f]{64}',loaded['snapshot_receipt_sha256']), 'loaded identity refused')
        summary['load']=dict(seconds=time.monotonic()-load_started,**loaded)
        write('loaded',summary['load'],load_end)
        counts['generations_reserved']=1
        write('reserve_generation',dict(count=1),work_deadline)
        prediction_started=time.monotonic()
        prediction_end=_phase_deadline(work_deadline,LIMITS['prediction_seconds'])
        counts['generations_dispatched']=1
        write('dispatch_generation',dict(count=1),prediction_end)
        model_channel.send({'op':'predict'},prediction_end,check)
        result=model_channel.receive(prediction_end,check)
        if type(result) is dict and result.get('kind')=='failed':
            _closed(result,'kind category')
            require(result['category'] in ('prediction','integrity'), 'failure category refused')
            summary['status']='failed' if result['category']=='prediction' else 'refused'
            summary['error']=result['category']
        else:
            _closed(result,'kind raw_text torch_peak_allocated_bytes torch_peak_reserved_bytes')
            require(result['kind']=='result' and type(result['raw_text']) is str
                    and len(result['raw_text'].encode('utf-8'))<=32768, 'raw response contract')
            for name in ('torch_peak_allocated_bytes','torch_peak_reserved_bytes'):
                require(type(result[name]) is int and 0<=result[name]<=LIMITS['device_bytes'], 'Torch peak ceiling')
            from experiments.leaf_reference.qwen_runtime import parse_label
            label=parse_label(result['raw_text'])
            summary['outcome']=dict(raw_text=result['raw_text'],parser_version=PARSER,
                parser_status='valid' if label is not None else 'invalid',predicted_label=label,
                torch_peak_allocated_bytes=result['torch_peak_allocated_bytes'],
                torch_peak_reserved_bytes=result['torch_peak_reserved_bytes'])
            summary['status']='completed';summary['error']=None
        summary['prediction']=dict(seconds=time.monotonic()-prediction_started)
        write('prediction',dict(outcome=summary['outcome'],status=summary['status'],
                                error=summary['error'],**summary['prediction']),prediction_end)
        model_channel.send({'op':'close'},work_deadline,check)
        require(model_channel.receive(work_deadline,check)=={'kind':'closed'}, 'close not confirmed')
        # Small bounded normal join before unconditional drain; never block a live model.
        join(model,min(.1,max(0,work_deadline-time.monotonic())))
    except _ObservedLoadFailure as failure:
        summary['status']='failed' if failure.category.split(':',1)[0]=='load' else 'refused'
        summary['error']=failure.category
    except Exception:
        summary['status']='unknown';summary['error']='operation_or_visibility_unknown'
    except BaseException as error:
        interrupted=error
        summary['status']='unknown';summary['error']='interrupted'
    finally:
        cleanup_started=time.monotonic()
        cleanup_end=min(deadline-5,time.monotonic()+LIMITS['cleanup_seconds'])
        cleanup_spent=0
        try:
            try:
                summary['cleanup']=monitor.drain((model,) if model is not None else (),deadline=cleanup_end)
            except BaseException as error:
                summary['cleanup']=dict(ok=False,unknown=True,remaining=None)
                if not isinstance(error,Exception) and interrupted is None:interrupted=error
            cleanup_spent=time.monotonic()-cleanup_started
            if not summary['cleanup']['ok']:
                summary['status']='unknown';summary['error']='cleanup_unknown'
            summary['monitor']=monitor.report()
            summary['elapsed_seconds']=time.monotonic()-started
            # No publication after an interrupt; existing charged evidence stays partial.
            if interrupted is None and writer is not None and alive(writer) and time.monotonic()<deadline:
                def final_check():
                    require(time.monotonic()<deadline and not cancel(),'final publication deadline/cancel')
                    monitor.sample((writer,))
                end=_operation_deadline(deadline)
                writer_channel.send(dict(op='finalize',summary=summary),end,final_check)
                answer=writer_channel.receive(end,final_check)
                require(answer=={'kind':'finalized'},'final writer acknowledgement')
                join(writer,max(0,min(.2,deadline-time.monotonic())))
                require(not alive(writer),'writer exit unconfirmed')
                finalized=True
        except BaseException as error:
            finalized=False
            if not isinstance(error,Exception) and interrupted is None:interrupted=error
        finally:
            # This finally also covers interrupts in publication or monitor cleanup.
            # Retain the first interrupt, but attempt every direct handle and socket.
            telemetry=getattr(monitor,'telemetry',None)
            direct=tuple(processes)+((telemetry,) if telemetry is not None else ())
            end=min(deadline,time.monotonic()+max(0,LIMITS['cleanup_seconds']-cleanup_spent))
            try:
                remaining=_direct_drain(direct,end)
                if not remaining['ok']:finalized=False
            except BaseException as error:
                finalized=False
                if not isinstance(error,Exception) and interrupted is None:interrupted=error
            finally:
                for channel in channels:
                    try:channel.sock.close()
                    except BaseException as error:
                        finalized=False
                        if not isinstance(error,Exception) and interrupted is None:interrupted=error
    if interrupted is not None:
        interrupted.cleanup=dict(ok=False,unknown=True,remaining=None)
        raise interrupted
    require(finalized,'validation evidence incomplete; preserve reservation, no retry')
    require(time.monotonic()<deadline,'publication completed after deadline; no successful return')
    result=inspect_run(output)
    require(time.monotonic()<deadline and not cancel(),'final inspection exceeded deadline or was cancelled')
    # This caller observed the writer acknowledgement AND exit. A file written
    # by that writer cannot attest to its own future exit; inspection stays unknown.
    result.update(status=summary['status'],error=summary['error'],writer_completion_confirmed=True,
                  elapsed_seconds=time.monotonic()-started)
    require(time.monotonic()<deadline and not cancel(),'live return exceeded deadline or was cancelled')
    return result


def _operation_deadline(end):
    return min(end,time.monotonic()+5)


def _phase_deadline(end,seconds):
    return min(end,time.monotonic()+seconds)


def _direct_drain(processes, deadline):
    failed=False
    interrupted=None
    def remember(error):
        nonlocal failed,interrupted
        failed=True
        if not isinstance(error,Exception) and interrupted is None:interrupted=error
    for process in processes:
        try:
            if alive(process):process.kill()
        except BaseException as error:remember(error)
        try:join(process,max(0,deadline-time.monotonic()))
        except BaseException as error:remember(error)
        try:failed=alive(process) or failed
        except BaseException as error:remember(error)
    result=dict(ok=not failed,unknown=failed,remaining=None if failed else 0)
    if interrupted is not None:
        interrupted.cleanup=result
        raise interrupted
    return result


def _generated_image():
    from PIL import Image, __version__
    stream=io.BytesIO()
    Image.new('RGB',(448,448),(13,81,142)).save(stream,format='JPEG',quality=95)
    return stream.getvalue(),__version__


def asset_identity():
    from leaflab.assistant.understand import SHARDS
    return dict(revision=REVISION,shards={k:dict(bytes=v[0],sha256=v[1]) for k,v in SHARDS.items()})


def _model_worker(sock, manifest, image, deadline):
    channel=Channel(sock)
    try:
        require(channel.receive(deadline,lambda:None)=={'op':'load'},'load dispatch required')
        os.environ['CUDA_VISIBLE_DEVICES']=manifest['gpu_uuid']
        os.environ['HF_HUB_OFFLINE']='1'
        os.environ['TRANSFORMERS_OFFLINE']='1'
        from .native_preflight import _probe_device, _verify_assets
        from .qwen_native import QwenCudaAdapter
        admissions=0
        stage='metadata'
        def on_stage(value):
            nonlocal stage
            require(type(value) is str and value in LOAD_STAGES,'closed load stage required')
            stage=value
        def probe():
            on_stage('device')
            import torch
            value=_probe_device()
            on_stage('uuid')
            raw=getattr(torch.cuda.get_device_properties(0),'uuid',None)
            native_type=getattr(getattr(torch,'_C',None),'_CUuuid',None)
            if isinstance(native_type,type) and type(raw) is native_type:
                values=raw.bytes
                require(type(values) is list and len(values)==16
                        and all(type(v) is int and 0<=v<=255 for v in values), 'CUDA UUID byte contract')
                raw=bytes(values)
            if type(raw) is bytes and len(raw)==16:raw=str(uuid.UUID(bytes=raw))
            require(type(raw) is str,'CUDA physical UUID unavailable')
            actual=raw if raw.startswith('GPU-') else 'GPU-'+raw
            require(actual==manifest['gpu_uuid'],'logical CUDA0 mapping mismatch')
            on_stage('device')
            torch.cuda.reset_peak_memory_stats(0)
            return value
        def verify(root):
            nonlocal admissions
            require(admissions==0,'no second asset admission')
            admissions+=1
            on_stage('assets')
            verified=_verify_assets(root)
            channel.send(dict(kind='admitted',identity=asset_identity()),deadline,lambda:None)
            return verified
        try:
            adapter=QwenCudaAdapter(Path(manifest['asset_root']),profile=historical_profile(),
                                    verify_assets=verify,probe_device=probe,on_stage=on_stage)
        except CollectionError:
            channel.send(dict(kind='failed',category='integrity:'+stage),deadline,lambda:None)
            return
        except Exception:
            channel.send(dict(kind='failed',category='load:'+stage),deadline,lambda:None)
            return
        from importlib.metadata import version
        import torch
        channel.send(dict(kind='loaded',profile_sha256=adapter.preflight.profile_sha256,
            snapshot_receipt_sha256=adapter.preflight.snapshot_receipt_sha256,
            mapping=dict(gpu_uuid=manifest['gpu_uuid'],cuda_device='cuda:0'),
            software=dict(python=platform.python_version(),cuda=torch.version.cuda,**{n:version(n) for n in
                          ('torch','transformers','tokenizers','Pillow','accelerate','psutil')})),deadline,lambda:None)
        require(channel.receive(deadline,lambda:None)=={'op':'predict'},'single generation dispatch required')
        try:
            output=adapter.predict(image)
        except CollectionError:
            channel.send(dict(kind='failed',category='integrity'),deadline,lambda:None)
        except Exception:
            channel.send(dict(kind='failed',category='prediction'),deadline,lambda:None)
        else:
            import torch
            channel.send(dict(kind='result',raw_text=output['raw_text'],
                torch_peak_allocated_bytes=torch.cuda.max_memory_allocated(0),
                torch_peak_reserved_bytes=torch.cuda.max_memory_reserved(0)),deadline,lambda:None)
        require(channel.receive(deadline,lambda:None)=={'op':'close'},'close dispatch required')
        adapter.close()
        channel.send({'kind':'closed'},deadline,lambda:None)
    except Exception:
        # Parent EOF is unknown; do not transmit exception bodies or invent success.
        pass
    finally:sock.close()


def _sync_dir(root):
    fd=os.open(root,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:os.fsync(fd)
    finally:os.close(fd)


def _write_all(fd,raw):
    pending=memoryview(raw)
    while pending:
        written=os.write(fd,pending)
        require(written>0,'writer made no progress')
        pending=pending[written:]
    os.fsync(fd)


def _writer_worker(sock, output, deadline):
    channel=Channel(sock)
    root=Path(output)
    fd=None
    try:
        root.mkdir(mode=0o700)
        fd=os.open(root/'events.jsonl',os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
        _sync_dir(root);_sync_dir(root.parent)
        count,total,previous=0,0,None
        digest=hashlib.sha256()
        while True:
            message=channel.receive(deadline,lambda:None)
            require(shutil.disk_usage(root).free>=LIMITS['headroom_bytes']+MAX_REPORT-total,'receipt headroom')
            if message.get('op')=='append':
                _closed(message,'op kind value')
                require(message['kind'] in ('reservation','reserve_load','dispatch_load','admitted',
                    'loaded','reserve_generation','dispatch_generation','prediction'), 'event kind')
                event=dict(sequence=count+1,kind=message['kind'],value=message['value'],previous_sha256=previous)
                raw=canonical_bytes(event)
                require(len(raw)<=MAX_EVENT and total+len(raw)<=MAX_REPORT-MAX_EVENT,'event/report bound')
                _write_all(fd,raw)
                digest.update(raw);count+=1;total+=len(raw);previous=sha(raw)
                channel.send(dict(kind='written',sequence=count),deadline,lambda:None)
            elif message.get('op')=='finalize':
                _closed(message,'op summary')
                summary=dict(message['summary'],events_sha256=digest.hexdigest(),event_count=count)
                summary.update(computation_status=summary['status'],computation_error=summary['error'],
                               writer_completion_confirmed=False,status='unknown',
                               error='writer_completion_unconfirmed')
                _validate_receipt(summary)
                raw=canonical_bytes(summary)
                require(len(raw)<=MAX_EVENT and total+len(raw)<=MAX_REPORT,'final receipt bound')
                out=os.open(root/'receipt.json',os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
                try:_write_all(out,raw)
                finally:os.close(out)
                _sync_dir(root)
                require(time.monotonic()<deadline,'late durable final receipt')
                channel.send({'kind':'finalized'},deadline,lambda:None)
                return
            else:raise CollectionError('writer protocol refused')
    except Exception:
        pass
    finally:
        if fd is not None:os.close(fd)
        sock.close()


def _validate_receipt(value):
    _closed(value,'schema_version identity status error outcome counts load prediction monitor cleanup '
                  'elapsed_seconds limitations events_sha256 event_count computation_status '
                  'computation_error writer_completion_confirmed')
    require(type(value['schema_version']) is int and value['schema_version']==1
            and value['computation_status'] in ('completed','failed','unknown','refused')
            and value['status']=='unknown' and value['error']=='writer_completion_unconfirmed'
            and value['writer_completion_confirmed'] is False, 'receipt status')
    error=value['computation_error']
    require(error is None or type(error) is str and error in LOAD_ERRORS | {
        'prediction','interrupted','operation_or_visibility_unknown','cleanup_unknown'},
        'closed retained failure category required')
    _closed(value['cleanup'],'ok unknown remaining')
    require(type(value['cleanup']['ok']) is bool and type(value['cleanup']['unknown']) is bool, 'cleanup certainty')
    _closed(value['counts'],'asset_admissions loads_reserved loads_dispatched generations_reserved generations_dispatched')
    require(all(type(v) is int and v in (0,1) for v in value['counts'].values()),'single-run counts')
    if value['computation_status']=='completed':
        require(all(v==1 for v in value['counts'].values()) and value['computation_error'] is None
                and value['cleanup']==dict(ok=True,unknown=False,remaining=0)
                and value['outcome'] is not None, 'incomplete success refused')
    require(type(value['elapsed_seconds']) in (int,float) and 0<=value['elapsed_seconds']<1200,'receipt total time')
    if value['outcome'] is not None:
        outcome=value['outcome']
        _closed(outcome,'raw_text parser_version parser_status predicted_label '
                        'torch_peak_allocated_bytes torch_peak_reserved_bytes')
        require(type(outcome['raw_text']) is str and len(outcome['raw_text'].encode('utf-8'))<=32768,
                'bounded retained raw text')
        from experiments.leaf_reference.qwen_runtime import parse_label
        label=parse_label(outcome['raw_text'])
        require(outcome['parser_version']==PARSER and outcome['predicted_label']==label
                and outcome['parser_status']==('valid' if label is not None else 'invalid'),
                'retained parser reconstruction')
        require(all(type(outcome[n]) is int and 0<=outcome[n]<=LIMITS['device_bytes'] for n in
                    ('torch_peak_allocated_bytes','torch_peak_reserved_bytes')), 'retained Torch peaks')


def _bind_events(events, receipt):
    order=('reservation','reserve_load','dispatch_load','admitted','loaded',
           'reserve_generation','dispatch_generation','prediction')
    require(tuple(e['kind'] for e in events)==order[:len(events)] and len(events)<=len(order),
            'single ordered dispatch chain required')
    indexed={event['kind']:event['value'] for event in events}
    count_events=dict(asset_admissions='admitted',loads_reserved='reserve_load',
                      loads_dispatched='dispatch_load',generations_reserved='reserve_generation',
                      generations_dispatched='dispatch_generation')
    for count,event in count_events.items():
        expected=int(event in indexed)
        # A failed writer acknowledgement can leave the final dispatch uncertain;
        # never downgrade a durably recorded reservation in the terminal summary.
        require(receipt['counts'][count]>=expected, 'durable reservation count mismatch')
        if receipt['computation_status']=='completed':
            require(receipt['counts'][count]==expected, 'completed count mismatch')
    for name in ('reserve_load','dispatch_load','reserve_generation','dispatch_generation'):
        if name in indexed:require(_same(indexed[name],dict(count=1)), 'single event count required')
    if 'admitted' in indexed:
        require(_same(indexed['admitted'],asset_identity()), 'retained asset identity mismatch')
    if 'loaded' in indexed:
        require(_same(indexed['loaded'],receipt['load']), 'retained load mismatch')
    if 'prediction' in indexed:
        prediction=indexed['prediction']
        _closed(prediction,'outcome status error seconds')
        require(_same(prediction['outcome'],receipt['outcome'])
                and _same(dict(seconds=prediction['seconds']),receipt['prediction']), 'retained prediction mismatch')
        if receipt['computation_status']!='unknown':
            require(prediction['status']==receipt['computation_status']
                    and prediction['error']==receipt['computation_error'],
                    'retained outcome mismatch')
    elif receipt['computation_status']=='completed':
        raise CollectionError('completed prediction evidence missing')


def inspect_run(output_root):
    root=_path(str(output_root))
    require(root.is_dir(),'run root missing')
    events_raw=read_small(root/'events.jsonl',MAX_REPORT)
    events=[];previous=None
    for line in events_raw.splitlines(keepends=True):
        value=decode_json(line)
        _closed(value,'sequence kind value previous_sha256')
        require(line==canonical_bytes(value) and value['sequence']==len(events)+1
                and value['previous_sha256']==previous,'event chain corrupt')
        events.append(value);previous=sha(line)
    if not (root/'receipt.json').exists():
        return dict(status='unknown',complete=False,event_count=len(events),
                    reason='No terminal receipt; preserve charged reservation, never redispatch.')
    raw=read_small(root/'receipt.json',MAX_EVENT)
    receipt=decode_json(raw);_validate_receipt(receipt)
    require(raw==canonical_bytes(receipt) and len(raw)+len(events_raw)<=MAX_REPORT
            and receipt['events_sha256']==sha(events_raw) and receipt['event_count']==len(events), 'receipt/event binding')
    require(events and events[0]['kind']=='reservation' and events[0]['value']==receipt['identity'], 'run identity binding')
    _bind_events(events,receipt)
    manifest=receipt['identity']['manifest'];_manifest(manifest)
    require(receipt['identity']['manifest_sha256']==sha(canonical_bytes(manifest))
            and _path(manifest['output_root'])==root,'receipt manifest binding')
    return receipt
