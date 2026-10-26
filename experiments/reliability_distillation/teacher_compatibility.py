"""Finite generated-input CUDA compatibility supervisor; stdlib at import.

No scientific admission, dataset resolver, acquisition, provider or retry path.
Main supplies separately pinned manifest/approval and locally acquired assets.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import fcntl
import json
import math
import multiprocessing
import os
from pathlib import Path
import platform
import re
import shutil
import stat
import sys
import time
import uuid

PURPOSE = 'reliability-paired-teacher-generated-compatibility-v3'
HARD_STOP_UTC = '2026-10-11T17:45:00Z'
HOST_ID = 'f7ffaf0bc5b8'
HOST_BOOT_ID = 'f1f0102f-29fe-4582-a731-4271ef5da573'
GPU_PATTERN = re.compile(r'GPU-[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}')
LIMITS = dict(total_seconds=1200,preflight_seconds=120,load_seconds=600,score_seconds=60,
    close_seconds=20,backup_seconds=20,cleanup_seconds=5,finalization_seconds=10,
    loads=1,score_calls=4,candidate_forwards=8,generations=0,retries=0,warmups=0,
    host_bytes=32*2**30,device_bytes=24*2**30,output_bytes=2**20,
    record_bytes=65536,min_total_disk_bytes=50_000_000_000,headroom_bytes=15*2**30)
SOURCE_FILES = (
    'experiments/reliability_distillation/__init__.py',
    'experiments/reliability_distillation/teacher_compatibility.py',
    'experiments/reliability_distillation/teacher_compatibility_worker.py',
    'experiments/reliability_distillation/qwen_teacher_scoring.py',
    'experiments/reliability_distillation/native_assets.py',
    'experiments/reliability_distillation/teacher_pixels.py',
    'experiments/leaf_second_opinion/__init__.py',
    'experiments/leaf_second_opinion/contracts.py','experiments/leaf_second_opinion/cuda_monitor.py',
    'src/leaflab/__init__.py','src/leaflab/reliability/__init__.py',
    'src/leaflab/reliability/contracts.py','src/leaflab/reliability/native_contracts.py',
    'docs/guides/reliability-teacher-generated-compatibility.md')


def require(ok,message):
    if not ok:raise ValueError(message)


def closed(value, fields):
    require(type(value) is dict and set(value)==set(fields.split()),'closed compatibility fields required')


def json_plain(value):
    return json.loads(json.dumps(value,allow_nan=False))


def canonical(value):
    try:return (json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False)+'\n').encode()
    except (TypeError,ValueError,UnicodeError):raise ValueError('canonical JSON required') from None


def sha(raw):return hashlib.sha256(raw).hexdigest()


def digest(value):
    require(type(value) is str and re.fullmatch('[0-9a-f]{64}',value) is not None,'SHA256 required')


def real_path(value):
    require(type(value) is str,'absolute real path required')
    path=Path(value)
    require(path.is_absolute() and path.resolve()==path and '..' not in path.parts,'absolute nonsymlink path required')
    return path


def regular_identity(path, *, private=True):
    real_path(str(path))
    failed=False
    try:st=path.stat(follow_symlinks=False)
    except OSError:failed=True
    if failed:raise ValueError('required regular file unavailable')
    require(stat.S_ISREG(st.st_mode) and st.st_nlink==1 and st.st_uid==os.getuid()
            and (not private or not st.st_mode&0o077),'owned regular one-link file required')
    return st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns,st.st_ctime_ns,st.st_mode


def read_bytes(path, *, maximum=65536, private=True):
    identity=regular_identity(path,private=private)
    require(identity[2]<=maximum,'record bound exceeded')
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC)
    try:
        before=os.fstat(fd)
        require((before.st_dev,before.st_ino)==identity[:2],'file identity changed')
        with os.fdopen(fd,'rb',closefd=False) as stream:raw=stream.read(maximum+1)
        require(len(raw)<=maximum and regular_identity(path,private=private)==identity,'record changed')
        return raw
    finally:os.close(fd)


def _decode(raw):
    def unique(pairs):
        result={}
        for key,value in pairs:
            require(key not in result,'duplicate JSON key')
            result[key]=value
        return result
    try:
        value=json.loads(raw.decode('utf-8'),object_pairs_hook=unique,
            parse_constant=lambda _:(_ for _ in ()).throw(ValueError('nonfinite JSON')))
    except (UnicodeError,json.JSONDecodeError):raise ValueError('invalid JSON record') from None
    return value


def read_json(path, *, maximum=65536, private=True):
    raw=read_bytes(path,maximum=maximum,private=private)
    value=_decode(raw)
    require(raw==canonical(value),'canonical record required')
    return value


def read_pin(pin):
    closed(pin,'path sha256');digest(pin['sha256'])
    path=real_path(pin['path'])
    raw=read_bytes(path)
    require(sha(raw)==pin['sha256'],'pinned metadata changed')
    return _decode(raw)


def _directory(path):
    real_path(str(path))
    st=path.stat(follow_symlinks=False)
    require(stat.S_ISDIR(st.st_mode) and st.st_uid==os.getuid() and not st.st_mode&0o077,'private owned directory required')
    fd=os.open(path,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW|os.O_CLOEXEC)
    opened=os.fstat(fd)
    require((opened.st_dev,opened.st_ino)==(st.st_dev,st.st_ino),'directory identity changed')
    return fd


def _writer_lock(directory):
    """Retry only reader contention, for at most100ms of the existing clock."""
    deadline=time.monotonic()+.1
    while True:
        require(time.monotonic()<deadline,'evidence publication contention; preserve output')
        try:
            fcntl.flock(directory,fcntl.LOCK_EX|fcntl.LOCK_NB)
            return
        except BlockingIOError:
            remaining=deadline-time.monotonic()
            require(remaining>0,'evidence publication contention; preserve output')
            time.sleep(min(.002,remaining))


def copy_private_publisher(pin,destination):
    """Copy pinned public metadata verbatim into a fresh private file; no model I/O.

    Main prepares an owned0700 parent. Existing destinations are never reused or
    overwritten. Failure preserves any partial file for explicit disposition.
    """
    closed(pin,'path sha256');digest(pin['sha256'])
    source=real_path(pin['path'])
    identity=regular_identity(source,private=False)
    require(not identity[5]&0o022,'publisher must not be publicly writable')
    raw=read_bytes(source,maximum=65536,private=False)
    require(regular_identity(source,private=False)==identity,'publisher identity changed')
    require(sha(raw)==pin['sha256'],'pinned publisher changed')
    _decode(raw)
    destination=real_path(str(destination))
    require(re.fullmatch('[a-z0-9_-]+[.]json',destination.name) is not None,
            'simple publisher name required')
    root=destination.parent
    directory=_directory(root)
    parent=os.fstat(directory)
    def same_parent():
        real_path(str(root))
        current=root.stat(follow_symlinks=False)
        require((current.st_dev,current.st_ino,current.st_uid,current.st_mode)==
                (parent.st_dev,parent.st_ino,parent.st_uid,parent.st_mode),
                'publisher parent changed')
    try:
        _writer_lock(directory);same_parent()
        fd=os.open(destination.name,os.O_RDWR|os.O_CREAT|os.O_EXCL|
            os.O_NOFOLLOW|os.O_CLOEXEC,0o600,dir_fd=directory)
        try:
            opened=os.fstat(fd)
            require(stat.S_ISREG(opened.st_mode) and opened.st_uid==os.getuid()
                and opened.st_nlink==1 and opened.st_mode&0o777==0o600,
                'private publisher identity required')
            with os.fdopen(fd,'wb',closefd=False) as stream:
                stream.write(raw);stream.flush();os.fsync(fd)
            os.lseek(fd,0,os.SEEK_SET)
            require(os.read(fd,65537)==raw,'private publisher bytes changed')
            final=os.fstat(fd)
            named=os.stat(destination.name,dir_fd=directory,follow_symlinks=False)
            require((final.st_dev,final.st_ino)==(opened.st_dev,opened.st_ino)==
                    (named.st_dev,named.st_ino) and final.st_nlink==1
                    and final.st_uid==os.getuid() and final.st_mode&0o777==0o600,
                    'private publisher identity changed')
            same_parent();os.fsync(directory);same_parent()
        finally:os.close(fd)
    except OSError:raise ValueError('private publisher copy failed; preserve state') from None
    finally:os.close(directory)
    return dict(path=str(destination),sha256=pin['sha256'])


def write_once(root,name,value):
    """Private descriptor-relative no-clobber publication; failed state stays visible."""
    require(type(name) is str and re.fullmatch('[a-z0-9_-]+[.]json',name) is not None,'simple evidence name required')
    data=canonical(value);require(len(data)<=LIMITS['record_bytes'],'evidence record bound')
    directory=_directory(root)
    temp='.tmp-'+str(uuid.uuid4())
    try:
        _writer_lock(directory)
        names=os.listdir(directory)
        require(all(re.fullmatch('[a-z0-9_-]+[.]json',item) for item in names),
                'incomplete publication preserved; disposition required')
        require(sum((root/item).stat(follow_symlinks=False).st_size for item in names)+len(data)
            <=LIMITS['output_bytes'],'evidence total bound')
        if (root/name).exists():
            require(read_bytes(root/name)==data,'immutable evidence conflict')
            os.fsync(directory);return
        fd=os.open(temp,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW|os.O_CLOEXEC,0o600,dir_fd=directory)
        try:
            with os.fdopen(fd,'wb',closefd=False) as stream:
                stream.write(data);stream.flush();os.fsync(fd)
        finally:os.close(fd)
        os.link(temp,name,src_dir_fd=directory,dst_dir_fd=directory,follow_symlinks=False)
        os.unlink(temp,dir_fd=directory)
        os.fsync(directory)
        require(read_bytes(root/name)==data,'published evidence mismatch')
    except OSError:raise ValueError('evidence publication failed; preserve output') from None
    finally:
        # Never remove an unknown/substituted path. Normal failures preserve temp
        # for disposition rather than pretending publication/cleanup succeeded.
        os.close(directory)


def inventory(root, *, monitoring=False):
    directory=_directory(root)
    try:
        try:fcntl.flock(directory,fcntl.LOCK_SH|fcntl.LOCK_NB)
        except BlockingIOError:
            if monitoring:return None
            raise ValueError('publication busy; preserve state') from None
        names=os.listdir(directory)
        require(len(names)<=80,'finite evidence inventory required')
        result={};total=0
        for name in names:
            require(re.fullmatch('[a-z0-9_-]+[.]json',name) is not None,'unrecognized evidence entry')
            raw=read_bytes(root/name)
            total+=len(raw);require(total<=LIMITS['output_bytes'],'evidence total bound')
            result[name]=dict(sha256=sha(raw),bytes=len(raw))
        return result
    finally:os.close(directory)


def claim_once(path,binding):
    directory=_directory(path.parent)
    try:
        fd=os.open(path.name,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW|os.O_CLOEXEC,0o600,dir_fd=directory)
        try:
            with os.fdopen(fd,'wb',closefd=False) as stream:
                stream.write(canonical(binding));stream.flush();os.fsync(fd)
        finally:os.close(fd)
        os.fsync(directory)
    except OSError:raise ValueError('claim unavailable or consumed; no resend') from None
    finally:os.close(directory)


def backup_selected(root,destination):
    require(not destination.exists() and not destination.is_symlink(),'fresh backup required')
    expected=inventory(root)
    total=sum(item['bytes'] for item in expected.values())
    require(shutil.disk_usage(destination.parent).free-total>=LIMITS['headroom_bytes'],'backup headroom required')
    destination.mkdir(mode=0o700)
    for name in expected:write_once(destination,name,read_json(root/name))
    require(inventory(root)==expected and inventory(destination)==expected,'selected backup mismatch')
    return dict(complete=True,inventory=expected,copied_bytes=total)


def _date(value):
    require(type(value) is str,'canonical UTC required')
    parsed=datetime.strptime(value,'%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=timezone.utc)
    require(parsed.strftime('%Y-%m-%dT%H:%M:%SZ')==value,'canonical UTC required')
    return parsed


def _linux_boot_id():
    require(sys.platform=='linux','current Linux host required')
    value=Path('/proc/sys/kernel/random/boot_id').read_text(encoding='ascii').strip()
    require(str(uuid.UUID(value))==value,'canonical Linux boot ID required')
    return value


def read_authority(run_path,run_sha,approval_path,approval_sha):
    digest(run_sha);digest(approval_sha)
    run,approval=read_json(run_path),read_json(approval_path)
    require(sha(canonical(run))==run_sha and sha(canonical(approval))==approval_sha,'Main authority pin changed')
    closed(run,'schema_version purpose run_id host_id host_boot_id gpu_uuid pci_bus_id cuda_device snapshot_path '
        'output_root backup_root claim_path stop_path model_receipt publisher dependencies source_sha256s '
        'limits generated_inputs scientific_status recipe model_id revision')
    closed(approval,'schema_version purpose run_sha256 run_id host_id host_boot_id gpu_uuid pci_bus_id operator approval_reference '
        'model_acquisition_record_id model_rights_record_id runtime_environment_record_id not_before_utc expires_utc allowance')
    require(type(run['schema_version']) is int and run['schema_version']==1
        and type(approval['schema_version']) is int and approval['schema_version']==1
        and run['purpose']==approval['purpose']==PURPOSE and run['generated_inputs'] is True
        and run['scientific_status']=='NOT_RUN' and run['cuda_device']=='cuda:0'
        and run['model_id']=='Qwen/Qwen3-VL-4B-Instruct'
        and run['revision']=='ebb281ec70b05090aa6165b016eac8ec08e71b17','fixed generated-only purpose required')
    require(str(uuid.UUID(run['run_id']))==run['run_id'],'canonical run UUID required')
    require(type(run['gpu_uuid']) is str and GPU_PATTERN.fullmatch(run['gpu_uuid']) is not None
        and type(run['pci_bus_id']) is str and re.fullmatch(r'[0-9A-Fa-f]{8}:[0-9A-Fa-f]{2}:[0-9A-Fa-f]{2}\.[0-7]',run['pci_bus_id']),
        'physical GPU/PCI identity required')
    require(canonical(run['limits'])==canonical(LIMITS),'fixed limits required')
    for key in ('run_id','host_id','host_boot_id','gpu_uuid','pci_bus_id'):
        require(type(run[key]) is str and type(approval[key]) is str
            and approval[key]==run[key],'approval/run identity mismatch')
    require(run['host_id']==HOST_ID==platform.node()
        and run['host_boot_id']==HOST_BOOT_ID==_linux_boot_id()
        and approval['run_sha256']==run_sha,'current host/boot/manifest approval mismatch')
    for key in ('operator','approval_reference','model_acquisition_record_id','model_rights_record_id','runtime_environment_record_id'):
        value=approval[key]
        require(type(value) is str and 0<len(value)<=256 and value.isascii() and all(ord(c)>=33 for c in value),'explicit record ID required')
    require(_date(approval['not_before_utc'])<=datetime.now(timezone.utc)<_date(approval['expires_utc'])
        <=_date(HARD_STOP_UTC),'approval outside validity/hard stop')
    allowance=dict(loads=1,score_calls=4,candidate_forwards=8,generations=0,retries=0,warmups=0,paid_actions_by_kit=0)
    require(canonical(approval['allowance'])==canonical(allowance),'finite allowance required')
    # Literal duplicated only to keep the supervisor model/NumPy-free at import.
    expected_recipe=dict(source='arithmetic-only-no-study-image',width=224,height=224,mode='RGB',
        query='channels=(3*x+5*y,11*x+7*y,17*x+13*y)-mod256',
        reference='channels=(2*x+y,3*x+2*y,x+5*y)-mod256',target=[28,28,84,84],
        control=[140,140,196,196],operator='frozen-gaussian-recipe',
        order=['target','control','target','control'],purpose='compatibility-only')
    require(canonical(run['recipe'])==canonical(expected_recipe),'fixed generated arithmetic required')
    require(type(run['source_sha256s']) is dict and set(run['source_sha256s'])==set(SOURCE_FILES),'source closure required')
    for value in run['source_sha256s'].values():digest(value)
    paths=[real_path(run[key]) for key in ('output_root','backup_root','claim_path','stop_path')]
    require(all(path.parent.is_dir() for path in paths),'existing lifecycle parents required')
    require(not any(a==b or a in b.parents or b in a.parents for i,a in enumerate(paths) for b in paths[i+1:]),'disjoint lifecycle locations required')
    real_path(run['snapshot_path'])
    for key in ('model_receipt','publisher','dependencies'):
        closed(run[key],'path sha256');real_path(run[key]['path']);digest(run[key]['sha256'])
    return dict(run=run,approval=approval,run_sha256=run_sha,approval_sha256=approval_sha,
        run_path=str(run_path),approval_path=str(approval_path))


def check_sources(root,expected):
    require(set(expected)==set(SOURCE_FILES),'exact code-only closure required')
    actual=set()
    for path in root.rglob('*'):
        require(not path.is_symlink(),'linked kit entry refused')
        if path.is_file():actual.add(path.relative_to(root).as_posix())
        else:require(path.is_dir(),'special kit entry refused')
    require(actual==set(SOURCE_FILES),'exact selected source closure required')
    total=0
    for name in SOURCE_FILES:
        raw=read_bytes(root/name,maximum=2**20,private=False)
        total+=len(raw)
        require(total<=2*2**20 and sha(raw)==expected[name],'selected code source changed')
    return dict(files=len(SOURCE_FILES),bytes=total,source_sha256s=expected)


def package_manifest(root):
    """Observed code-only inventory, not an approval or asset receipt."""
    root=real_path(str(root));files={}
    for name in SOURCE_FILES:
        raw=read_bytes(root/name,maximum=2**20,private=False)
        files[name]=dict(sha256=sha(raw),bytes=len(raw))
    require(sum(item['bytes'] for item in files.values())<=2*2**20,'selected code package bound')
    return dict(schema_version=1,purpose=PURPOSE,kind='source-only-transfer-inventory-not-approval',
        files=files,total_bytes=sum(item['bytes'] for item in files.values()),native_execution='NOT_RUN',
        excluded=['datasets','source-images','banks','checkpoints','environments','caches','Mac-Qwen-copy'],
        model_id='Qwen/Qwen3-VL-4B-Instruct',revision='ebb281ec70b05090aa6165b016eac8ec08e71b17',
        limits=LIMITS,hard_stop_utc=HARD_STOP_UTC)


def capacity_record(physical_bytes,cgroup_max,disk):
    require(type(physical_bytes) is int and physical_bytes>0 and type(cgroup_max) is str,
            'actual RAM/cgroup capacity required')
    if cgroup_max=='max':limit=None
    else:
        require(re.fullmatch('[0-9]+',cgroup_max) is not None,'cgroup memory.max unavailable')
        limit=int(cgroup_max);require(limit>0,'positive cgroup memory.max required')
    effective=min(physical_bytes,limit) if limit is not None else physical_bytes
    require(effective>=LIMITS['host_bytes'],'32GiB effective RAM/cgroup capacity required')
    require(disk.total>=LIMITS['min_total_disk_bytes'],'50GB total usable filesystem required')
    require(disk.free>=LIMITS['headroom_bytes']+2*LIMITS['output_bytes'],
            '15GiB free reserve plus receipts required after acquisition')
    return dict(physical_ram_bytes=physical_bytes,cgroup_memory_max_bytes=limit,
        effective_memory_limit_bytes=effective,filesystem_total_bytes=disk.total,
        free_workspace_bytes=disk.free,sampled_process_cap_bytes=LIMITS['host_bytes'])


def _host_capacity(run):
    require(sys.platform=='linux' and sys.version_info[:2]==(3,11),'Linux Python3.11 required')
    memory={}
    with open('/proc/meminfo',encoding='ascii') as stream:
        for line in stream:
            key,value,*rest=line.split()
            if key in ('MemTotal:','MemAvailable:'):memory[key]=int(value)*1024
    with open('/sys/fs/cgroup/memory.max',encoding='ascii') as stream:
        cgroup=stream.read(64).strip()
    value=capacity_record(memory.get('MemTotal:',0),cgroup,
        shutil.disk_usage(real_path(run['output_root']).parent))
    require(not any(name in sys.modules for name in ('torch','transformers','numpy','PIL')),
            'supervisor must remain model/pixel-free')
    return value


def _monitor(run,deadline):
    from experiments.leaf_second_opinion.cuda_monitor import CudaMonitor
    check=CudaMonitor(run['gpu_uuid'],run['pci_bus_id'],deadline=deadline)
    try:
        require(check.report()['gpu']['total_bytes']>=24_000_000_000,'24GB physical NVIDIA VRAM required')
    except BaseException:
        check.drain((),deadline=min(deadline,time.monotonic()+5))
        raise
    return check


def _spawn(target,args):
    process=multiprocessing.get_context('spawn').Process(target=target,args=args)
    process.start()
    return process


def _quiet():
    # Third-party progress/warnings are not raw evidence and cannot leak into
    # Main's bounded operator summary. Closed phase/category files remain.
    fd=os.open(os.devnull,os.O_WRONLY)
    try:
        os.dup2(fd,1);os.dup2(fd,2)
    finally:os.close(fd)


class _StderrCapture:
    """Drain finite worker stderr, retaining no body, path, token or locals.

    Markers are observations, not a diagnosis. Hash only the bounded prefix;
    overflow refuses execution rather than blocking on an undrained pipe.
    """
    maximum=32768
    markers={b'Fatal Python error: Segmentation fault':'segmentation_fault',
        b'Fatal Python error: Aborted':'aborted',b'Fatal Python error: Bus error':'bus_error',
        b'CUDA error:':'cuda_error',b'CUDA out of memory':'cuda_out_of_memory',
        b'OutOfMemoryError':'cuda_out_of_memory',b'terminate called':'native_termination',
        b'Thread creation failed':'thread_creation_failed',b'pthread_create failed':'thread_creation_failed'}

    def __init__(self,receiver):
        self.receiver=receiver;os.set_blocking(receiver.fileno(),False)
        self.observed=0;self.hashed=0;self.digest=hashlib.sha256()
        self.tail=b'';self.found=set();self.frames=[];self.types=set();self.eof=False

    def read(self):
        for _ in range(5):
            try:data=os.read(self.receiver.fileno(),8192)
            except BlockingIOError:return
            if not data:self.eof=True;return
            self.observed+=len(data)
            prefix=data[:max(0,self.maximum-self.hashed)]
            self.digest.update(prefix);self.hashed+=len(prefix)
            text=self.tail+prefix
            for needle,label in self.markers.items():
                if needle in text:self.found.add(label)
            for name in ('ValueError','RuntimeError','TypeError','ImportError','ModuleNotFoundError',
                         'MemoryError','OSError','SystemExit','KeyboardInterrupt','ScoringFailure','ReliabilityError'):
                if re.search(rb'\b'+name.encode()+rb':',text):self.types.add(name)
            allowed={Path(name).name for name in SOURCE_FILES if name.endswith('.py')}
            for filename,line in re.findall(rb'File "([^"\n]+)", line ([0-9]{1,7})',text):
                basename=filename.rsplit(b'/',1)[-1].decode('ascii',errors='ignore')
                if basename in allowed:
                    frame=dict(file=basename,line=int(line))
                    if frame not in self.frames and len(self.frames)<16:self.frames.append(frame)
            self.tail=text[-512:]
            require(self.observed<=self.maximum,'diagnostic stderr bound')

    def record(self):
        return dict(observed_bytes=self.observed,hashed_bytes=self.hashed,
            sha256=self.digest.hexdigest(),truncated=self.observed>self.maximum,
            eof=self.eof,markers=sorted(self.found),exception_types=sorted(self.types),project_frames=self.frames)

    def close(self):
        self.tail=b'';self.receiver.close()


def _compute_entry(run,approval,root,stderr=None):
    _quiet()
    if stderr is not None:
        import faulthandler
        os.dup2(stderr.fileno(),2);stderr.close()
        faulthandler.enable(file=2,all_threads=True)
    # Do not import worker in the supervisor: it imports numerical pixel code.
    from .teacher_compatibility_worker import native_worker
    import socket
    original=socket.socket
    class OfflineSocket(original):
        # SSL subclasses socket.socket during import; preserve its class API.
        def __init__(self,family=socket.AF_INET,*args,**kwargs):
            require(family not in (socket.AF_INET,socket.AF_INET6,-1),'network forbidden')
            super().__init__(family,*args,**kwargs)
    socket.socket=OfflineSocket
    os.environ['HF_HUB_DISABLE_TELEMETRY']='1'
    os.environ['TOKENIZERS_PARALLELISM']='false'
    native_worker(run,approval,root)


def _backup_entry(root,destination):
    _quiet()
    from .teacher_compatibility_worker import validate_results
    root=Path(root)
    computation=read_json(root/'computation.json')
    if computation['status']=='completed':
        rebuilt=validate_results([read_json(root/f'score-{index}.json') for index in range(4)])
        require(rebuilt==computation['result'],'retained score reconstruction conflict')
    backup_selected(Path(root),Path(destination))


def _work_deadline(start,authority):
    expires=(_date(authority['approval']['expires_utc'])-datetime.now(timezone.utc)).total_seconds()
    hard=(_date(HARD_STOP_UTC)-datetime.now(timezone.utc)).total_seconds()
    return min(start+LIMITS['total_seconds'],time.monotonic()+expires,time.monotonic()+hard)-LIMITS['finalization_seconds']


def _phase(root):
    names=sorted(path.name for path in root.glob('phase-*.json'))
    if not names:return None
    require(len(names)<=8,'finite phase sequence required')
    value=read_json(root/names[-1]);closed(value,'phase ordinal started_monotonic')
    caps={'preflight':LIMITS['preflight_seconds'],'load':LIMITS['load_seconds'],
          'score':LIMITS['score_seconds'],'close':LIMITS['close_seconds'],'finished':LIMITS['backup_seconds']}
    require(value['phase'] in caps and type(value['started_monotonic']) is float
            and math.isfinite(value['started_monotonic']),'closed monotonic phase required')
    return value,caps[value['phase']]


def _check(authority,root,check,processes,deadline):
    run=authority['run']
    require(not real_path(run['stop_path']).exists(),'cancelled')
    require(time.monotonic()<deadline and datetime.now(timezone.utc)<_date(authority['approval']['expires_utc']),
            'deadline')
    require(sha(read_bytes(Path(authority['run_path'])))==authority['run_sha256']
        and sha(read_bytes(Path(authority['approval_path'])))==authority['approval_sha256'],'authority changed')
    check.sample(processes)
    inventory(root,monitoring=True)
    require(shutil.disk_usage(root).free>=LIMITS['headroom_bytes'],'disk reserve')


def _wait(process,authority,root,check,processes,deadline,*,phase_deadlines,stderr=None):
    while process.is_alive():
        if stderr is not None:stderr.read()
        _check(authority,root,check,processes,deadline)
        if phase_deadlines:
            current=_phase(root)
            if current is not None:
                phase,cap=current
                require(time.monotonic()-phase['started_monotonic']<cap,'phase deadline')
        process.join(timeout=.025)
    process.join(timeout=0)
    if stderr is not None:stderr.read()
    _check(authority,root,check,processes,deadline)
    require(process.exitcode==0,'worker exit')


def _completed(root,authority):
    document=read_json(root/'computation.json')
    closed(document,'schema_version purpose run_id run_sha256 generated_inputs scientific_status status '
        'failure_stage failure_category model_id revision result worker_exit_confirmed cleanup_confirmed')
    require(type(document['schema_version']) is int and document['schema_version']==1
        and document['purpose']==PURPOSE and document['run_id']==authority['run']['run_id']
        and document['run_sha256']==authority['run_sha256'] and document['generated_inputs'] is True
        and document['model_id']==authority['run']['model_id']
        and document['revision']==authority['run']['revision']
        and document['scientific_status']=='NOT_RUN' and document['worker_exit_confirmed'] is False
        and document['cleanup_confirmed'] is False,'bound computation candidate required')
    require(document['status'] in ('completed','failed'),'closed computation status required')
    if document['status']!='completed':return document
    # Pure math is reconstructed again by the supervised backup child. The
    # supervisor itself remains NumPy/model-free and verifies durable events.
    expected={'score_calls','forward_attempts','forward_completions','maximum_repeat_logprob_difference',
        'maximum_repeat_q_difference','repeat_tolerance','scientific_status'}
    result=document['result']
    require(type(result) is dict and set(result)==expected and result['score_calls']==4
        and result['forward_attempts']==result['forward_completions']==8
        and result['repeat_tolerance']==1e-6 and result['scientific_status']=='NOT_RUN',
        'completed finite summary required')
    for field in ('maximum_repeat_logprob_difference','maximum_repeat_q_difference'):
        require(type(result[field]) is float and math.isfinite(result[field]) and 0<=result[field]<=1e-6,
                'bounded repeat difference required')
    require(document['failure_stage'] is None and document['failure_category'] is None
        and read_json(root/'load-start.json')=={'load_attempts':1}
        and read_json(root/'load-complete.json')=={'loads':1},'completed load/capture required')
    for ordinal in range(4):
        score=read_json(root/f'score-{ordinal}.json')
        require(type(score) is dict and score['ordinal']==ordinal,'four retained scores required')
        for index,(operation,candidate) in enumerate((('attempt','normal'),('complete','normal'),
                ('attempt','anomalous'),('complete','anomalous'))):
            require(read_json(root/f'forward-{ordinal}-{index}.json')==dict(ordinal=ordinal,
                operation=operation,candidate=candidate),'eight actual durable candidate forwards required')
    return document


def run_supervised(authority, *, started=None):
    """One claimed whole-run deadline, owned kill/reap and finite selected backup.

    No public model/producer/observer injection. Main owns provider shutdown and
    the separate2h/$5 spending ceiling. Losing returned cleanup proof is unknown,
    never repaired into a PASS by inspect or redispatch.
    """
    now=time.monotonic()
    start=now if started is None else started
    require(type(start) is float and math.isfinite(start) and start<=now,'actual parent start required')
    fresh=read_authority(Path(authority['run_path']),authority['run_sha256'],
        Path(authority['approval_path']),authority['approval_sha256'])
    require(fresh==authority,'caller authority differs from pinned files')
    authority=fresh;deadline=_work_deadline(start,authority)
    run=authority['run'];root=real_path(run['output_root']);backup=real_path(run['backup_root'])
    require(not root.exists() and not backup.exists(),'existing run/backup refuses redispatch')
    require(time.monotonic()<deadline,'deadline')
    claim_once(real_path(run['claim_path']),dict(run_id=run['run_id'],run_sha256=authority['run_sha256'],
        state='claimed-no-resend'))
    root.mkdir(mode=0o700)
    write_once(root,'binding.json',dict(run_sha256=authority['run_sha256'],approval_sha256=authority['approval_sha256'],
        run_id=run['run_id'],purpose=PURPOSE,generated_inputs=True,scientific_status='NOT_RUN'))
    check=None;processes=[];computation=None;copied=None;reason=None;interrupted=None;capacity=None
    stderr=None;stderr_sender=None;before_cleanup=[];diagnostic_unknown=False
    cleanup=dict(ok=False,unknown=True,remaining=None)
    try:
        capacity=_host_capacity(run)
        check=_monitor(run,deadline)
        _check(authority,root,check,processes,deadline)
        receiver,stderr_sender=multiprocessing.Pipe(duplex=False)
        stderr=_StderrCapture(receiver)
        process=_spawn(_compute_entry,(run,authority['approval'],str(root),stderr_sender));processes.append(process)
        stderr_sender.close()
        _wait(process,authority,root,check,processes,deadline,phase_deadlines=True,stderr=stderr)
        computation=_completed(root,authority)
        write_once(root,'stderr.json',stderr.record())
        write_once(root,'supervisor-candidate.json',dict(computation_status=computation['status'],
            worker_exit_code=process.exitcode,worker_reaped=not process.is_alive(),
            monitoring=check.report(),capacity=capacity,output_sha256s=inventory(root),
            overall_status='unknown-until-live-cleanup-and-backup',
            scientific_status='NOT_RUN'))
        _check(authority,root,check,processes,deadline)
        export_deadline=min(deadline,time.monotonic()+LIMITS['backup_seconds'])
        process=_spawn(_backup_entry,(str(root),str(backup)));processes.append(process)
        _wait(process,authority,root,check,processes,export_deadline,phase_deadlines=False)
        expected=inventory(root)
        require(inventory(backup)==expected,'verified minimal backup required')
        copied=dict(complete=True,inventory=expected,copied_bytes=sum(v['bytes'] for v in expected.values()))
    except BaseException as external:
        if not isinstance(external,Exception):interrupted=external
        text=str(external) if type(external) is ValueError else ''
        reason=text if text in ('cancelled','deadline','phase deadline','worker exit','authority changed','disk reserve','diagnostic stderr bound') else 'refused-or-unknown'
    finally:
        before_cleanup=[process.exitcode for process in processes]
        if stderr_sender is not None:stderr_sender.close()
        if check is not None:
            try:cleanup=check.drain(processes,deadline=min(deadline+LIMITS['finalization_seconds'],time.monotonic()+LIMITS['cleanup_seconds']))
            except BaseException:
                cleanup=dict(ok=False,unknown=True,remaining=None)
        else:
            for process in processes:
                if process.is_alive():process.kill()
                process.join(timeout=LIMITS['cleanup_seconds'])
        if stderr is not None:
            try:stderr.read()
            except Exception:diagnostic_unknown=True
    exits=[dict(role='compute' if index==0 else 'backup',pid=process.pid,
        exit_code=process.exitcode,signal=-process.exitcode if type(process.exitcode) is int and process.exitcode<0 else None,
        before_cleanup_exit_code=before_cleanup[index],
        reaped=process.exitcode is not None and not process.is_alive()) for index,process in enumerate(processes)]
    diagnostic=stderr.record() if stderr is not None else None
    if stderr is not None:stderr.close()
    failure_retained=False
    if reason is not None:
        try:
            write_once(root,'supervisor-failure.json',dict(run_id=run['run_id'],
                run_sha256=authority['run_sha256'],reason=reason,process_exits=exits,
                stderr=diagnostic,diagnostic_unknown=diagnostic_unknown,scientific_status='NOT_RUN'))
            failure_retained=True
        except Exception:diagnostic_unknown=True
    late=time.monotonic()>deadline+LIMITS['finalization_seconds']
    status='completed' if (reason is None and computation and computation['status']=='completed'
        and copied and cleanup['ok'] and not late and not diagnostic_unknown) else 'unknown' if cleanup['unknown'] or late or diagnostic_unknown else 'failed'
    result=dict(schema_version=1,purpose=PURPOSE,run_id=run['run_id'],run_sha256=authority['run_sha256'],
        status=status,reason=reason,generated_inputs=True,scientific_status='NOT_RUN',
        model_loads=int((root/'load-start.json').exists()),candidate_forwards=8 if computation and computation['status']=='completed' else None,
        computation=computation,backup=copied,cleanup=cleanup,monitoring=check.report() if check else None,
        process_exits=exits,stderr=diagnostic,diagnostic_unknown=diagnostic_unknown,
        failure_evidence_retained=failure_retained,
        capacity=capacity,hard_stop_utc=HARD_STOP_UTC,
        elapsed_seconds=float(time.monotonic()-start),provider_shutdown_by_kit=False)
    if interrupted is not None:
        interrupted.compatibility_result=result
        raise interrupted
    return result


def main(argv=None):
    started=time.monotonic()
    parser=argparse.ArgumentParser(description='Generated paired teacher compatibility only; no science/provider actions')
    sub=parser.add_subparsers(dest='mode',required=True)
    for name in ('check','run'):
        command=sub.add_parser(name)
        command.add_argument('--manifest',type=Path,required=True)
        command.add_argument('--manifest-sha256',required=True)
        command.add_argument('--approval',type=Path,required=True)
        command.add_argument('--approval-sha256',required=True)
    command=sub.add_parser('inspect');command.add_argument('--output-root',type=Path,required=True)
    command=sub.add_parser('package-manifest');command.add_argument('--kit-root',type=Path,required=True)
    args=parser.parse_args(argv)
    failed=False
    try:
        if args.mode=='package-manifest':print(json.dumps(package_manifest(args.kit_root),sort_keys=True))
        elif args.mode=='inspect':
            print(json.dumps(dict(inventory=inventory(args.output_root),computation=read_json(args.output_root/'computation.json'),
                status='unconfirmed-live-cleanup-not-inferred',scientific_status='NOT_RUN'),sort_keys=True))
        else:
            authority=read_authority(args.manifest,args.manifest_sha256,args.approval,args.approval_sha256)
            if args.mode=='check':print(json.dumps(dict(status='METADATA ONLY',purpose=PURPOSE,
                limits=LIMITS,scientific_status='NOT_RUN'),sort_keys=True))
            else:
                result=run_supervised(authority,started=started)
                print(json.dumps(result,sort_keys=True))
                if result['status']!='completed':return 2
    except Exception:failed=True
    if failed:
        print('compatibility refused; preserve claim/output; Main disposition required',file=sys.stderr)
        return 2
    return 0


if __name__=='__main__':raise SystemExit(main())
