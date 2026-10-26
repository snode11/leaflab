"""Explicitly authorized native control; generated fixtures have no native route.

The parent owns deadlines and process handles. Its I/O child owns outer files;
the one model child owns the 92 MiB journal. No resume, factory option or retry.
"""
import argparse
import base64
from datetime import datetime, timezone
import gc
import io
import json
import math
import multiprocessing
import os
from pathlib import Path
import select
import shutil
import signal
import struct
import time

from . import control_authority as a, records as r, store

EXIT_FIELDS = ('schema_version status reason run_sha256 approval_sha256 journal_manifest_sha256 '
    'loads attempts worker_exit_code worker_reaped cleanup_ok elapsed_seconds started_utc ended_utc '
    'telemetry log_truncated io_exit_evidence journal_status truncated').split()
EXIT_FIELDS_V2 = EXIT_FIELDS + ['first_refusal']
FAILURE_STAGES = ('authority','dependencies','native_preflight','runtime_load',
                  'journal_create','attempt_capture','cleanup')
STOP_REASONS = ('authority_refused','deadline','cancelled','resource_refused','load_failed',
                'capture_failed','worker_failed','cleanup_unconfirmed','validation_failed')


class ControlFailure(ValueError):
    def __init__(self, message, *, first_refusal=None):
        super().__init__(message)
        self.first_refusal = first_refusal


def _validate_failure_packet(value, raw):
    r.closed(value,('kind','schema_version','stage','category'))
    r.require(len(raw) <= 256 and r.canonical(value) == raw, 'invalid failure frame')
    r.require(type(value['kind']) is str and value['kind'] == 'error')
    r.require(type(value['schema_version']) is int and value['schema_version'] == 1)
    r.require(type(value['stage']) is str and value['stage'] in FAILURE_STAGES)
    categories = a.DEPENDENCY_CATEGORIES if value['stage'] == 'dependencies' else ('operation_failed',)
    r.require(type(value['category']) is str and value['category'] in categories)
    return value


def _failure_packet(error, stage):
    # A failed transport is not an observed operation refusal.
    if isinstance(error, ControlFailure):
        return {'kind':'error'}
    if type(error) is a.DependencyRefusal:
        stage, category = 'dependencies', error.category
    else:
        category = 'operation_failed'
    value = dict(kind='error',schema_version=1,stage=stage,category=category)
    return _validate_failure_packet(value,r.canonical(value))


def _validate_first_refusal(value):
    r.closed(value,('source','stage','category'))
    r.require(type(value['source']) is str and value['source'] in ('io_worker','model_worker'))
    packet = dict(kind='error',schema_version=1,stage=value['stage'],category=value['category'])
    _validate_failure_packet(packet,r.canonical(packet))


def _stamp():
    return datetime.now(timezone.utc).isoformat(timespec='microseconds')


def _validate_exit_record(value,approval):
    r.integer(value.get('schema_version'),1,2)
    r.closed(value,EXIT_FIELDS if value['schema_version'] == 1 else EXIT_FIELDS_V2)
    if value['schema_version'] == 2:
        detail = value['first_refusal']
        if detail is not None: _validate_first_refusal(detail)
        r.require(value['status'] != 'complete' or detail is None, 'complete run cannot have a refusal')
    r.require(type(value['status']) is str and value['status'] in ('complete','partial','refused'),
              'unknown exit status')
    r.require(value['reason'] is None or type(value['reason']) is str and value['reason'] in STOP_REASONS,
              'unknown stop reason')
    r.require(type(value['journal_status']) is str
              and value['journal_status'] in ('complete','incomplete','invalid'), 'unknown journal status')
    for key in ('run_sha256','approval_sha256','journal_manifest_sha256'): r.digest_text(value[key])
    r.integer(value['loads'],0,1); r.integer(value['attempts'],0,24)
    for key in ('worker_reaped','cleanup_ok'): r.require(type(value[key]) is bool)
    if value['worker_exit_code'] is not None: r.integer(value['worker_exit_code'],-255,255)
    for key in ('log_truncated','truncated'):
        r.closed(value[key],('stdout','stderr'))
        r.require(all(type(flag) is bool for flag in value[key].values()))
    r.text(value['io_exit_evidence'])
    elapsed=value['elapsed_seconds']
    r.require(type(elapsed) in (int,float) and math.isfinite(elapsed) and 0<=elapsed<=2400)
    start,end=a._date(value['started_utc']),a._date(value['ended_utc'])
    r.require(a._date(approval['not_before_utc'])<=start<=end<=a._date(approval['expires_at_utc']),
              'recorded clocks outside approved interval')
    # Monotonic time enforces the live deadline. Allow 1 s sampling/clock precision
    # difference, not an unbounded wall-clock jump masquerading as valid provenance.
    r.require(abs((end-start).total_seconds()-elapsed)<=1, 'recorded clocks disagree')


def _action_deadline(now, deadline, cap):
    if now + cap > deadline - 90:
        raise ControlFailure('deadline')
    return now + cap


def _model_cleanup_deadline(cleanup_started, deadline):
    return min(deadline-60, cleanup_started+20)


def _require_native_panel(panel):
    manifest = panel['journal_manifest']
    r.validate_manifest(manifest)
    r.require(manifest['synthetic'] is False and manifest['profile']['device'] == 'cuda:0'
              and manifest['profile']['attention'] == 'sdpa', 'native panel required')


def _sequence(order, attempt):
    """Private pure ordering helper, not an authority or native factory seam."""
    r.require(len(order) == 24 and [s['ordinal'] for s in order] == list(range(24)))
    return [attempt(slot) for slot in order]  # None/invalid parser result is still completed.


def _receive(process, connection, deadline, check, *, failure_source=None):
    fd = connection.fileno()
    os.set_blocking(fd, False)
    raw = bytearray()
    wanted = 4
    while len(raw) < wanted:
        check()
        if time.monotonic() >= deadline:
            raise ControlFailure('deadline')
        if select.select([fd], [], [], .01)[0]:
            part = os.read(fd, wanted-len(raw))
            if not part:
                raise ControlFailure('worker_failed')
            raw.extend(part)
            if len(raw) == 4 and wanted == 4:
                length = struct.unpack('!i', raw)[0]
                if not 0 < length <= 65536:
                    raise ControlFailure('worker_failed')
                wanted = length+4
        elif process is not None and not process.is_alive():
            raise ControlFailure('worker_failed')
    payload = bytes(raw[4:])
    try:
        value = r.parse_json(payload)
        r.require(type(value) is dict and r.canonical(value) == payload)
    except (ValueError, TypeError, RecursionError):
        raise ControlFailure('worker_failed') from None
    if value.get('kind') == 'error':
        detail = None
        if value != {'kind':'error'}:
            try:
                _validate_failure_packet(value,payload)
                if failure_source is not None:
                    detail = dict(source=failure_source,stage=value['stage'],category=value['category'])
                    _validate_first_refusal(detail)
            except (ValueError, TypeError):
                detail = None
        raise ControlFailure('worker_failed',first_refusal=detail)
    return value


def _send(connection, value, deadline, check=lambda: None):
    raw = r.canonical(value)
    r.require(len(raw) <= 65536, 'bounded worker frame required')
    view = memoryview(struct.pack('!i', len(raw))+raw)
    fd = connection.fileno()
    os.set_blocking(fd, False)
    while view:
        check()
        if time.monotonic() >= deadline:
            raise ControlFailure('deadline')
        if select.select([], [fd], [], .01)[1]:
            n = os.write(fd, view)
            if n <= 0:
                raise ControlFailure('worker_failed')
            view = view[n:]


def _reap(process, deadline):
    """Only signal a currently owned live process/group; never a recorded PID."""
    if process is None:
        return True
    if process.is_alive():
        try:
            if os.getpgid(process.pid) == process.pid:
                os.killpg(process.pid, signal.SIGTERM)
            else:
                process.terminate()
        except ProcessLookupError:
            pass
        process.join(timeout=min(.2, max(0, deadline-time.monotonic())))
    if process.is_alive():
        try:
            if os.getpgid(process.pid) == process.pid:
                os.killpg(process.pid, signal.SIGKILL)
            else:
                process.kill()
        except ProcessLookupError:
            pass
    process.join(timeout=max(0, deadline-time.monotonic()))
    return not process.is_alive()


class _LogCapture:
    def __init__(self):
        self.values = {name: bytearray() for name in ('stdout','stderr')}
        self.truncated = dict(stdout=False, stderr=False)

    def feed(self, name, raw):
        keep = max(0, 2**20-len(self.values[name]))
        self.values[name].extend(raw[:keep])
        self.truncated[name] |= len(raw) > keep


class _OuterWriter:
    NAMES = {'control.json','panel.json','approval.json','stdout.log','stderr.log',
             'exit.json','inventory.json'}

    def __init__(self, root):
        self.root = root

    def write(self, name, raw, *, terminal=False):
        r.require(name in self.NAMES, 'outer filename')
        total = 0
        with store.directory(self.root) as fd:
            for existing in os.listdir(fd):
                if existing != 'journal':
                    total += len(store.read_file(self.root/existing, 2**20))
        reserve = 0 if terminal else 256*1024
        # Keep 64 KiB for independently retained parent exit/operator evidence.
        r.require(total+2*len(raw)+reserve <= 4*2**20-65536, 'outer allowance')
        r.require(shutil.disk_usage(self.root).free >= r.FREE_RESERVE+4*2**20-total,
                  'free disk reserve')
        store.atomic(self.root/name, raw)


def _host_device(run):
    """Linux driver inventory only, before CUDA imports/model or source reads."""
    pci = run['pci_bus_id']
    r.require(pci[:4] == '0000', 'PCI domain unsupported')
    path = Path('/proc/driver/nvidia/gpus')/pci[4:].lower()/'information'
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC | os.O_NONBLOCK)
    try:
        raw = os.read(fd, 4097)
    finally:
        os.close(fd)
    r.require(len(raw) <= 4096, 'GPU inventory bound')
    entries = dict(line.split(':', 1) for line in raw.decode('ascii').splitlines() if ':' in line)
    r.require(entries.get('GPU UUID', '').strip() == run['gpu_uuid'], 'GPU inventory differs')


def _io_worker(connection, arguments):
    os.setsid()
    deadline = arguments['started']+2400
    stage = 'authority'
    try:
        context = a.verify_run(**arguments)
        _require_native_panel(context['panel'])
        _host_device(context['run'])
        deadline = context['deadline']
        _send(connection, dict(kind='verified', context=context), deadline)
        if _receive(None, connection, deadline, lambda: None) != {'op':'create'}:
            raise ControlFailure('worker_failed')
        stage = 'journal_create'  # Coarse outer initialization, not a model journal substep.
        root = Path(context['run']['output_root'])
        store.space(root)
        store.make_directory(root)
        writer = _OuterWriter(root)
        for name, key in (('control.json','run'), ('panel.json','panel'), ('approval.json','approval')):
            writer.write(name, r.canonical(context[key]))
        _send(connection, {'kind':'created'}, deadline)
        logs = _LogCapture()
        stage = 'cleanup'  # Outer logging/finalization, not a native model operation.
        while True:
            packet = _receive(None, connection, deadline, lambda: None)
            if packet.get('op') == 'log':
                try:
                    r.closed(packet, ('op','name','data'))
                    r.require(packet['name'] in ('stdout','stderr'))
                    data = base64.b64decode(packet['data'], validate=True)
                except (ValueError,TypeError):
                    raise ControlFailure('worker_failed') from None
                logs.feed(packet['name'], data)
                _send(connection, {'kind':'logged'}, deadline)
                continue
            if set(packet) != {'op','exit'} or packet['op'] != 'finalize':
                raise ControlFailure('worker_failed')
            summary = store.validate_run(root/'journal') if (root/'journal').exists() else {'status':'incomplete'}
            exit_record = packet['exit']
            exit_record['journal_status'] = summary['status']
            exit_record['truncated'] = logs.truncated
            if summary['status'] == 'invalid':
                exit_record.update(status='refused',reason='validation_failed')
            elif summary['status'] != 'complete':
                exit_record['status'] = 'partial'
            for name in ('stdout','stderr'):
                writer.write(name+'.log', bytes(logs.values[name]), terminal=True)
            writer.write('exit.json', r.canonical(exit_record), terminal=True)
            files, _ = store.inventory(root)
            hashes = {name:a.sha(store.read_file(root/name,r.TENSOR_CAP)) for name in files}
            writer.write('inventory.json', r.canonical(dict(schema_version=1, output_sha256s=hashes,
                         excluded=['inventory.json'])), terminal=True)
            _send(connection, dict(kind='finalized', status=exit_record['status']), deadline)
            break
    except Exception as error:
        try: _send(connection, _failure_packet(error,stage), min(deadline,time.monotonic()+1))
        except Exception: pass
    finally:
        connection.close()


def _source_image(run, item):
    from PIL import Image
    relative = Path(item['relative_path'])
    r.require(not relative.is_absolute() and '..' not in relative.parts)
    data = store.read_file(Path(run['source_root'])/relative, 8*2**20)
    r.require(a.sha(data) == item['image_sha256'], 'source identity differs')
    with Image.open(io.BytesIO(data)) as source:
        r.require(source.format == 'JPEG' and source.mode == 'RGB' and source.size == (448,448)
                  and getattr(source,'n_frames',1) == 1 and source.getexif().get(274,1) == 1,
                  'canonical JPEG required')
        source.load()
        return source.copy()


def _native_worker(connection, arguments, stdout, stderr):
    os.setsid()
    for target, handle in ((1, stdout), (2, stderr)):
        fd = handle.detach(); os.dup2(fd, target); os.close(fd)
    runtime = None
    torch = None
    deadline = arguments['started']+2400
    failed = False
    stage = 'authority'
    try:
        context = a._verify_run(**arguments, fresh=False)
        panel, run = context['panel'], context['run']
        _require_native_panel(panel)
        deadline = context['deadline']
        os.environ['HF_HUB_OFFLINE'] = '1'
        os.environ['TRANSFORMERS_OFFLINE'] = '1'
        os.environ['CUDA_VISIBLE_DEVICES'] = run['gpu_uuid']
        stage = 'native_preflight'
        from experiments.leaf_second_opinion.native_preflight import check_native_preflight, snapshot_path
        from experiments.leaf_second_opinion.contracts import Limits
        preflight = check_native_preflight(Path(run['qwen_root']), profile=a.historical_profile(),
            limits=Limits(output_bytes=96*2**20), incoming_bytes=0)
        r.require(preflight.snapshot_receipt_sha256 == run['snapshot_receipt_sha256']
                  and dict(preflight.software) == {name:run['software'][name] for name in a.SOFTWARE},
                  'native preflight differs')
        stage = 'runtime_load'
        import torch as torch_module
        torch = torch_module
        from experiments.leaf_reference.qwen_runtime import QwenRuntime
        runtime = QwenRuntime.from_local(snapshot_path(Path(run['qwen_root'])), trainable=False, seed=20260921)
        stage = 'journal_create'
        journal = store.Journal.create(Path(run['output_root'])/'journal', panel['journal_manifest'],
                                       output_cap=92*2**20)
        _send(connection, {'kind':'loaded'}, deadline)
        stage = 'attempt_capture'
        from .controls import supplied_image
        from .observer import observe
        for slot in panel['schedule']:
            packet = _receive(None, connection, deadline, lambda: None)
            if packet != dict(op='attempt', ordinal=slot['ordinal']):
                raise ControlFailure('worker_failed')
            original = image = None
            try:
                original = _source_image(run, panel['source_lookup'][slot['case_id']])
                image = supplied_image(original, slot['trial'])
                identity = dict(slot, source_image_sha256=panel['source_lookup'][slot['case_id']]['image_sha256'],
                                supplied_rgb_sha256=a.sha(image.tobytes()))
                attempt = journal.begin('attempt-'+str(slot['ordinal']), identity)
                observe(runtime, image, attempt=attempt, trial=slot['trial'])
                _send(connection, dict(kind='attempt_complete', ordinal=slot['ordinal']), deadline)
            finally:
                if image is not None and image is not original: image.close()
                if original is not None: original.close()
        if _receive(None, connection, deadline, lambda: None) != {'op':'close'}:
            raise ControlFailure('worker_failed')
    except Exception as error:
        failed = True
        try: _send(connection, _failure_packet(error,stage), min(deadline,time.monotonic()+1))
        except Exception: pass
    finally:
        try:
            if runtime is not None:
                runtime.model = runtime.processor = None
            runtime = None
            gc.collect()
            if torch is not None:
                torch.cuda.synchronize(0); torch.cuda.empty_cache()
            if not failed: _send(connection, {'kind':'closed'}, deadline)
        except Exception as error:
            if not failed:
                try: _send(connection, _failure_packet(error,'cleanup'), min(deadline,time.monotonic()+1))
                except Exception: pass
            failed = True
        finally:
            connection.close()
    if failed:
        raise SystemExit(2)


def _spawn(target, args):
    ctx = multiprocessing.get_context('spawn')
    parent, child = ctx.Pipe()
    process = ctx.Process(target=target, args=(child,*args))
    process.start(); child.close()
    return process, parent


def run_native(run_path: Path, approval_path: Path, expected_approval_sha256: str,
               *, package_root: Path) -> dict:
    """No caller factories. All production workers verify independently bound native authority."""
    started = time.monotonic()
    started_utc = _stamp()
    arguments = dict(run_path=run_path, approval_path=approval_path,
                     expected_approval_sha256=expected_approval_sha256,
                     package_root=package_root, started=started)
    writer = worker = monitor = wc = ic = None
    deadline = started+2400
    status, reason, loads, attempts = 'refused', 'authority_refused', 0, 0
    fds = {}; logs = _LogCapture(); context = None; created = False
    cleanup_ok = True; exit_code = None; old_signals = {}
    cleanup_started = None
    monitor_startup_cleanup = None
    cancelled = False
    first_refusal = None
    def cancel(signum, frame):
        nonlocal cancelled
        cancelled = True
    def check():
        if cancelled: raise ControlFailure('cancelled')
        if time.monotonic() >= deadline-90: raise ControlFailure('deadline')
        for name, fd in fds.items():
            try: data = os.read(fd,65536)
            except BlockingIOError: data = b''
            if data: logs.feed(name,data)
        if monitor is not None:
            monitor.sample(tuple(p for p in (writer,worker) if p is not None))
    try:
        for sig in (signal.SIGINT,signal.SIGTERM):
            old_signals[sig]=signal.signal(sig,cancel)
        writer,ic = _spawn(_io_worker,(arguments,))
        message = _receive(writer,ic,deadline-2130,check,failure_source='io_worker')
        r.require(message.get('kind') == 'verified')
        context=message['context']; deadline=context['deadline']
        from experiments.leaf_second_opinion.cuda_monitor import CudaMonitor, SupervisionUnavailable
        try:
            monitor=CudaMonitor(context['run']['gpu_uuid'],context['run']['pci_bus_id'],deadline=deadline-90)
        except SupervisionUnavailable as exc:
            saved=exc.cleanup
            if (type(saved) is dict and set(saved)=={'ok','unknown','remaining'}
                    and type(saved['ok']) is bool and type(saved['unknown']) is bool
                    and (saved['remaining'] is None or type(saved['remaining']) is int
                         and saved['remaining']>=0)):
                monitor_startup_cleanup=dict(saved)
            else:
                monitor_startup_cleanup=dict(ok=False,unknown=True,remaining=None)
            cleanup_ok=(monitor_startup_cleanup['ok'] is True
                        and monitor_startup_cleanup['unknown'] is False
                        and monitor_startup_cleanup['remaining']==0)
            status='refused' if cleanup_ok else 'partial'
            reason='resource_refused' if cleanup_ok else 'cleanup_unconfirmed'
            raise ControlFailure(reason) from None
        _send(ic,{'op':'create'},deadline-90,check)
        r.require(_receive(writer,ic,deadline-90,check,failure_source='io_worker')=={'kind':'created'})
        created=True; status='partial'; reason='load_failed'
        from multiprocessing.reduction import DupFd
        handles=[]; writes=[]
        for name in ('stdout','stderr'):
            read,write=os.pipe(); os.set_blocking(read,False); fds[name]=read
            handles.append(DupFd(write)); writes.append(write)
        action_end=_action_deadline(time.monotonic(),deadline,600)
        worker,wc=_spawn(_native_worker,(arguments,*handles)); loads=1
        for fd in writes: os.close(fd)
        r.require(_receive(worker,wc,action_end,check,failure_source='model_worker')=={'kind':'loaded'})
        reason='capture_failed'
        def dispatch(slot):
            nonlocal attempts
            end=_action_deadline(time.monotonic(),deadline,60)
            _send(wc,dict(op='attempt',ordinal=slot['ordinal']),end,check)
            attempts+=1
            result=_receive(worker,wc,end,check,failure_source='model_worker')
            r.require(result==dict(kind='attempt_complete',ordinal=slot['ordinal']))
            return result
        _sequence(context['panel']['schedule'],dispatch)
        cleanup_started=time.monotonic()
        end=_model_cleanup_deadline(cleanup_started,deadline)
        _send(wc,{'op':'close'},end,check)
        r.require(_receive(worker,wc,end,check,failure_source='model_worker')=={'kind':'closed'})
        while worker.is_alive() and time.monotonic()<end:
            check(); worker.join(timeout=.01)
        exit_code=worker.exitcode
        r.require(exit_code==0 and not worker.is_alive(), 'cleanup_unconfirmed')
        status='complete'; reason=None
    except ControlFailure as exc:
        first_refusal = exc.first_refusal
        if str(exc) in ('deadline','cancelled'): reason=str(exc)
    except (Exception, KeyboardInterrupt):
        pass  # Only closed categories enter retained records; no raw traceback.
    finally:
        if cleanup_started is None: cleanup_started=time.monotonic()
        model_cleanup_end=_model_cleanup_deadline(cleanup_started,deadline)
        if monitor is not None:
            try:
                cleanup_ok=monitor.drain((worker,) if worker else (),deadline=model_cleanup_end)['ok']
            except Exception: cleanup_ok=False
        if worker is not None:
            cleanup_ok=_reap(worker,model_cleanup_end) and cleanup_ok
            exit_code=worker.exitcode
        if not cleanup_ok:
            status='partial'
        if created and ic is not None:
            end=min(deadline-10,time.monotonic()+60)
            try:
                for name,fd in fds.items():
                    while True:
                        try: raw=os.read(fd,65536)
                        except BlockingIOError: break
                        if not raw: break
                        logs.feed(name,raw)
                for name,data in logs.values.items():
                    for offset in range(0,len(data),24000):
                        _send(ic,dict(op='log',name=name,
                            data=base64.b64encode(data[offset:offset+24000]).decode('ascii')),end)
                        r.require(_receive(writer,ic,end,lambda:None,failure_source='io_worker')=={'kind':'logged'})
                record=dict(schema_version=2,first_refusal=first_refusal,
                    status=status,reason=reason,run_sha256=context['run_sha256'],
                    approval_sha256=context['approval_sha256'],
                    journal_manifest_sha256=context['run']['journal_manifest_sha256'],
                    loads=loads,attempts=attempts,worker_exit_code=exit_code,
                    worker_reaped=worker is not None and not worker.is_alive(),cleanup_ok=cleanup_ok,
                    elapsed_seconds=time.monotonic()-started,
                    started_utc=started_utc,ended_utc=_stamp(),
                    telemetry=monitor.report() if monitor else None, log_truncated=logs.truncated,
                    io_exit_evidence='Parent terminal summary required after I/O helper exit.')
                _send(ic,dict(op='finalize',exit=record),end)
                final=_receive(writer,ic,end,lambda:None,failure_source='io_worker')
                r.require(final.get('kind')=='finalized'); status=final['status']
                writer.join(timeout=max(0,min(1,deadline-time.monotonic())))
                if writer.is_alive() or writer.exitcode != 0: status='partial'
            except ControlFailure as exc:
                if first_refusal is None: first_refusal = exc.first_refusal
                status='partial'
            except Exception: status='partial'
        io_ok=_reap(writer,min(deadline,time.monotonic()+10))
        cleanup_ok &= io_ok
        for channel in (wc,ic):
            if channel is not None: channel.close()
        for fd in fds.values(): os.close(fd)
        for sig, previous in old_signals.items(): signal.signal(sig,previous)
    return dict(status=status if cleanup_ok else 'partial',reason=reason,loads=loads,attempts=attempts,
                first_refusal=first_refusal,
                cleanup_confirmed=cleanup_ok,io_exit_code=writer.exitcode if writer else None,
                monitor_startup_cleanup=monitor_startup_cleanup,started_utc=started_utc,ended_utc=_stamp(),
                evidence='live parent process summary; preserve independently of output inventory')


def inspect_run(root: Path) -> dict:
    root=Path(root)
    raw=store.read_file(root/'inventory.json',r.JSON_CAP)
    inventory=r.parse_json(raw)
    r.require(r.canonical(inventory)==raw)
    r.closed(inventory,('schema_version','output_sha256s','excluded'))
    r.require(inventory['excluded']==['inventory.json'])
    files,_=store.inventory(root)
    r.require(set(files)==set(inventory['output_sha256s'])|{'inventory.json'})
    for name,digest in inventory['output_sha256s'].items():
        r.require(name in files and a.sha(store.read_file(root/name,r.TENSOR_CAP))==digest)
    exit_record,_=a._record(root/'exit.json')
    r.integer(exit_record.get('schema_version'),1,2)
    r.closed(exit_record,EXIT_FIELDS if exit_record['schema_version'] == 1 else EXIT_FIELDS_V2)
    run,run_sha=a._record(root/'control.json')
    panel,_=a._record(root/'panel.json')
    approval,approval_sha=a._record(root/'approval.json')
    a.validate_control_records(run,panel,approval)
    _validate_exit_record(exit_record,approval)
    r.require(run['schema_version'] == exit_record['schema_version'], 'run/exit versions differ')
    r.require(exit_record['run_sha256']==run_sha==approval['manifest_sha256']
              and exit_record['approval_sha256']==approval_sha
              and run['panel_sha256']==a.sha(r.canonical(panel))
              and run['journal_manifest_sha256']==exit_record['journal_manifest_sha256']
              ==a.sha(r.canonical(panel['journal_manifest'])))
    has_journal=(root/'journal').exists()
    if has_journal:
        saved=r.parse_json(store.read_file(root/'journal/manifest.json'))
        r.require(r.canonical(saved)==r.canonical(panel['journal_manifest']), 'native journal differs')
        _require_native_panel({'journal_manifest':saved})
    if has_journal:
        journal=store.validate_run(root/'journal')
    else:
        r.require(exit_record['attempts']==0, 'dispatched attempt without a journal')
        journal={'status':'incomplete'}
    r.require(journal['status'] in ('complete','incomplete'), 'invalid journal evidence')
    r.require(exit_record['journal_status']==journal['status'], 'recorded/observed journal status differs')
    r.require(exit_record['status']!='refused', 'retained run refused')
    if exit_record['status']=='complete':
        r.require(exit_record['loads']==1 and exit_record['attempts']==24
                  and type(exit_record['worker_exit_code']) is int
                  and exit_record['worker_exit_code']==0 and exit_record['worker_reaped'] is True
                  and exit_record['cleanup_ok'] is True and journal['status']=='complete'
                  and exit_record['reason'] is None and exit_record['journal_status']=='complete')
        telemetry=exit_record['telemetry']
        r.require(type(telemetry) is dict and type(telemetry.get('gpu')) is dict
                  and telemetry['gpu'].get('gpu_uuid')==run['gpu_uuid'], 'native telemetry required')
        r.integer(telemetry.get('samples'),1)
        r.integer(telemetry.get('peak_observed_host_rss_bytes'),0,32*2**30)
        r.integer(telemetry.get('peak_observed_device_used_bytes'),0,24*2**30)
    return dict(status='complete' if exit_record['status']=='complete' and journal['status']=='complete'
                else 'incomplete', journal=journal, live_exit_independently_verified=False)


def main(argv=None):
    parser=argparse.ArgumentParser(description='Explicit Qwen input-control preparation and supervision')
    commands=parser.add_subparsers(dest='command',required=True)
    for name in ('check','prepare-panel'):
        cmd=commands.add_parser(name); cmd.add_argument('--request',required=True,type=Path)
        if name=='prepare-panel': cmd.add_argument('--out',required=True,type=Path)
    cmd=commands.add_parser('run')
    cmd.add_argument('--manifest',required=True,type=Path)
    cmd.add_argument('--approval',required=True,type=Path)
    cmd.add_argument('--expected-approval-sha256',required=True)
    cmd=commands.add_parser('inspect'); cmd.add_argument('--root',required=True,type=Path)
    args=parser.parse_args(argv); package=Path(__file__).resolve().parents[2]
    try:
        if args.command=='check': result=a.check_metadata(args.request,package_root=package)
        elif args.command=='prepare-panel':
            result=a.prepare_panel(args.request,package_root=package,output=args.out)
            result=dict(panel_sha256=a.sha(r.canonical(result)),native_ready=False)
        elif args.command=='inspect': result=inspect_run(args.root)
        else: result=run_native(args.manifest,args.approval,args.expected_approval_sha256,package_root=package)
        print(json.dumps(result,sort_keys=True))
        return 3 if result.get('status')=='refused' else 2 if result.get('status') in ('partial','incomplete') else 0
    except Exception:
        print('{"status":"refused","reason":"control_contract"}')
        return 3


if __name__ == '__main__':
    raise SystemExit(main())
