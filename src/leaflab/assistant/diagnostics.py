"""Source-bound, offline engineering observation of the unchanged captioner.

Run only in a dedicated child; Main imposes its 300-second process deadline.
Tracing inspects three original frames, never changes native arguments, and
stores no frames, exceptions, messages, paths, images or tensor contents.
"""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import shutil
import socket
import sys
import time
from unittest.mock import patch

from leaflab.storage.files import read_bytes,safe_path,sync_directory,write_blob
from . import understand

PRODUCER_SHA256='5962075c0f277af4e44d7bcdb867b6a6733d42c7d62f5f54b54362250f5ace20'
C01_SHA256='19b4612394db43d9a0862de724f99cabeda49743688447a75ad1ad870f90425b'
MAX_EVENTS=32
# Source-relative offsets are valid only for the pinned unchanged function body.
STAGES={1:'prepare',2:'snapshot',6:'runtime_import',7:'device_check',
    8:'processor_load',9:'model_load',11:'model_to_mps',14:'template',
    16:'input_bounds',18:'inputs_to_mps',19:'inference_context',20:'generate',
    21:'output_bounds',23:'decode',24:'decoded_text_validation',26:'result',39:'cleanup'}
TYPES={'MemoryError','OutOfMemoryError','NotImplementedError','TypeError',
    'ValueError','RuntimeError','ImportError','ModuleNotFoundError','UnicodeEncodeError',
    'OSError','DescriptionError'}
ERRORS={'runtime_failure','invalid_image','identity_changed','unavailable'}


def _category(stage,name,exception):
    if stage=='snapshot':return 'identity'
    if stage=='prepare':return 'image'
    if name in ('MemoryError','OutOfMemoryError'):return 'memory'
    if name in ('ImportError','ModuleNotFoundError'):return 'dependency'
    if stage in ('input_bounds','output_bounds'):return 'bounds'
    if stage in ('decode','decoded_text_validation'):return 'decode'
    if name in ('NotImplementedError','TypeError'):return 'operator'
    if name=='RuntimeError':
        # A bounded transient signature check, never exception str()/repr().
        # The category is evidence of this signature, not an inferred diagnosis.
        args=exception.args
        message=args[0][:512] if args and type(args[0]) is str else ''
        if message.startswith('MPS backend out of memory'):return 'memory'
        if message.startswith('Placeholder storage has not been allocated on MPS device'):return 'device'
        if 'not implemented for the MPS device' in message or "not implemented for 'MPS'" in message:return 'operator'
    return 'unknown'


def _resources(torch):
    """Observed child CPU peak RSS and instantaneous MPS counters, not total RAM."""
    values={'cpu_peak_rss_bytes':None,'mps_allocated_bytes':None,'mps_driver_bytes':None}
    try:
        rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        if type(rss) in (int,float) and math.isfinite(rss) and rss>=0:
            values['cpu_peak_rss_bytes']=int(rss*(1 if sys.platform=='darwin' else 1024))
    except Exception:pass
    for field,name in (('mps_allocated_bytes','current_allocated_memory'),('mps_driver_bytes','driver_allocated_memory')):
        try:
            value=getattr(torch.mps,name)()
            if type(value) is int and value>=0:values[field]=value
        except Exception:pass
    return values


class _Observer:
    def __init__(self,clock,on_event):
        self.clock=clock;self.started=clock();self.on_event=on_event;self.stage=None
        self.events=[];self.failure=None;self.recorder_failed=False;self.mps_ready=False
        self.prepared_size=None;self.input_tokens=None;self.output_tokens=None
        self.codes={understand.describe_image.__code__,understand._prepare.__code__,understand._verify_snapshot.__code__}

    def enter(self,stage,torch):
        if stage==self.stage:return
        self.stage=stage
        if len(self.events)>=MAX_EVENTS:
            self.recorder_failed=True;raise ValueError('diagnostic event bound')
        event=dict(stage=stage,status='entered',elapsed_seconds=max(0.,self.clock()-self.started),
            resources=_resources(torch if self.mps_ready else None))
        self.events.append(event)
        if self.on_event is not None:
            try:self.on_event(dict(event,resources=dict(event['resources'])))
            except Exception:
                self.recorder_failed=True
                raise ValueError('diagnostic recorder unavailable') from None

    def trace(self,frame,event,arg):
        if frame.f_code not in self.codes:return None
        if event=='line' and frame.f_code is understand.describe_image.__code__:
            # This line is reached only after original model.to('mps')/eval.
            # Earlier allocator queries could themselves initialize MPS.
            offset=frame.f_lineno-frame.f_code.co_firstlineno
            if offset==12:self.mps_ready=True
            stage=STAGES.get(offset)
            if stage is not None:self.enter(stage,frame.f_locals.get('torch'))
            image=frame.f_locals.get('image')
            if image is not None and self.prepared_size is None:
                size=image.size
                if type(size) is tuple and len(size)==2 and all(type(n) is int and n>0 for n in size):
                    self.prepared_size=list(size)
            for local,field in (('count','input_tokens'),('new_count','output_tokens')):
                value=frame.f_locals.get(local)
                if type(value) is int:setattr(self,field,value)
        elif event=='exception' and self.stage!='cleanup' and self.failure is None:
            # Inspect closed type/signature only. Never stringify/retain the exception
            # or any traceback/frame. Final success discards handled candidates.
            name=arg[0].__name__;name=name if name in TYPES else 'other'
            self.failure=dict(stage=self.stage,exception_type=name,category=_category(self.stage,name,arg[1]))
        return self.trace


def diagnose_image(data,*,legacy_root,on_event=None,clock=time.monotonic):
    """Return (unchanged original result or None, sanitized engineering report).

    No publication/storage workflow is exercised. An isolated parent must kill
    this child at its own deadline; durable events survive an interrupted call.
    """
    source=read_bytes(Path(understand.__file__).absolute(),1024**2)
    if hashlib.sha256(source).hexdigest()!=PRODUCER_SHA256:
        raise ValueError('diagnostic producer identity changed')
    observer=_Observer(clock,on_event);previous=sys.gettrace();network=[0];result=None;error=None
    def deny(*args,**kwargs):
        network[0]+=1
        raise RuntimeError('diagnostic network denied')
    try:
        with patch.object(socket.socket,'connect',deny),patch.object(socket.socket,'connect_ex',deny),patch.object(socket,'getaddrinfo',deny):
            sys.settrace(observer.trace)
            try:result=understand.describe_image(data,legacy_root=legacy_root)
            except Exception as exc:
                code=getattr(exc,'code',None)
                error=code if type(code) is str and code in ERRORS else 'runtime_failure'
            finally:sys.settrace(previous)
    finally:sys.settrace(previous)
    failure=observer.failure if result is None else None
    category=failure['category'] if failure else None
    if network[0]:result=None;error='network_denied';category='network'
    if observer.recorder_failed:result=None;error='diagnostic_failure';category='diagnostic'
    report=dict(schema_version=1,status='passed' if result is not None else 'failed',
        producer_sha256=PRODUCER_SHA256,input_sha256=hashlib.sha256(data).hexdigest(),
        error=error,category=category,failure_stage=failure['stage'] if failure else observer.stage if error else None,
        exception_type=failure['exception_type'] if failure else None,
        prepared_size=observer.prepared_size,input_tokens=observer.input_tokens,output_tokens=observer.output_tokens,
        network_attempts=network[0],elapsed_seconds=max(0.,clock()-observer.started),events=observer.events,
        limitations=['Source-bound engineering trace, not quality or acceptance.',
            'Categories identify closed types, source guards or bounded known MPS signatures; other RuntimeError is unknown.',
            'CPU peak RSS/MPS snapshots are not total unified-memory peaks.',
            'No app result-publication boundary is exercised.'])
    return result,report


def _json(value):
    return (json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=True,allow_nan=False)+'\n').encode()


def main(argv=None):
    parser=argparse.ArgumentParser(description='Original offline C01 diagnostic; Main must enforce a 300s child deadline.')
    for name in ('legacy-root','input','output'):parser.add_argument('--'+name,type=Path,required=True)
    parser.add_argument('--input-sha256',required=True)
    args=parser.parse_args(argv)
    try:
        root=safe_path(args.legacy_root);image=safe_path(args.input);output=safe_path(args.output)
        if args.input_sha256!=C01_SHA256:raise ValueError('unapproved diagnostic input')
        data=read_bytes(image,8*1024**2,C01_SHA256)
        if not root.is_dir() or not output.parent.is_dir():raise ValueError('diagnostic directory')
        if shutil.disk_usage(output.parent).free<15*1024**3+8*1024**2:raise ValueError('diagnostic disk floor')
        if hashlib.sha256(read_bytes(Path(understand.__file__).absolute(),1024**2)).hexdigest()!=PRODUCER_SHA256:
            raise ValueError('diagnostic producer identity changed')
        output.mkdir(mode=0o700);sync_directory(output.parent)
        event_path=output/'events.jsonl'
        fd=os.open(event_path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
        with os.fdopen(fd,'wb') as stream:
            sync_directory(output)
            def emit(event):
                encoded=_json(event)
                if stream.tell()+len(encoded)>64*1024:raise ValueError('diagnostic output bound')
                stream.write(encoded);stream.flush();os.fsync(stream.fileno())
            result,report=diagnose_image(data,legacy_root=root,on_event=emit)
            used=stream.tell()
        report_bytes=_json(report);result_bytes=None if result is None else _json(result)
        if used+len(report_bytes)+(len(result_bytes) if result_bytes else 0)>8*1024**2:
            raise ValueError('diagnostic output bound')
        write_blob(output/'diagnostic.json',report_bytes)
        if result_bytes is not None:write_blob(output/'result.json',result_bytes)
        print('Diagnostic '+report['status']+'. No quality or acceptance claim.')
        return 0 if result is not None else 2
    except Exception:
        print('Diagnostic refused or interrupted; preserve any existing evidence.',file=sys.stderr)
        return 2


if __name__=='__main__':raise SystemExit(main())
