"""Owned-process RSS and selected-device sampled telemetry; no model imports."""
import csv
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time

from .contracts import CollectionError, require

POLL = .05
STALE = .25
STARTUP = 2.
HOST_CAP = 32*2**30
DEVICE_CAP = 24*2**30


class SupervisionUnavailable(CollectionError):
    def __init__(self, cleanup):
        super().__init__('CUDA supervision unavailable; preserve unknown cleanup')
        self.cleanup = cleanup


def parse_sample(raw, gpu_uuid, pci_bus_id):
    require(type(raw) is bytes and 0 < len(raw) <= 4096 and raw.endswith(b'\n')
            and raw.count(b'\n') == 1, 'bounded GPU telemetry line required')
    try:
        row = next(csv.reader([raw.decode('ascii').strip()], skipinitialspace=True))
        require(len(row) == 6 and row[0] == gpu_uuid and row[1].upper() == pci_bus_id.upper(),
                'selected GPU identity changed')
        require(all(v and v != 'N/A' and all(32 <= ord(c) < 127 for c in v) for v in row),
                'GPU telemetry unavailable')
        require(all(re.fullmatch(r'[0-9]+', v) for v in row[4:]), 'GPU memory unavailable')
        total, used = (int(v)*2**20 for v in row[4:])
        require(0 < total and 0 <= used <= total and used <= DEVICE_CAP, 'GPU memory ceiling')
        return dict(gpu_uuid=row[0], pci_bus_id=row[1], name=row[2], driver=row[3],
                    total_bytes=total, used_bytes=used, resolution_bytes=2**20)
    except (UnicodeError, csv.Error, ValueError):
        raise CollectionError('GPU telemetry refused') from None


def _launch_telemetry(gpu_uuid):
    executable = shutil.which('nvidia-smi')
    require(executable is not None and Path(executable).is_absolute(), 'nvidia-smi unavailable')
    return subprocess.Popen([executable, '--id='+gpu_uuid,
        '--query-gpu=uuid,pci.bus_id,name,driver_version,memory.total,memory.used',
        '--format=csv,noheader,nounits', '--loop-ms=50'], stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, close_fds=True)


def alive(process):
    return process.is_alive() if hasattr(process, 'is_alive') else process.poll() is None


def join(process, seconds):
    if hasattr(process, 'join'):
        process.join(timeout=max(0., seconds))
    else:
        try:
            process.wait(timeout=max(0., seconds))
        except subprocess.TimeoutExpired:
            pass


def _tracker_pid():
    """Observe the Python 3.11 spawn helper without starting or stopping it."""
    require(sys.version_info[:2]==(3,11), 'resource tracker observation requires Python 3.11')
    from multiprocessing import resource_tracker
    pid=resource_tracker._resource_tracker._pid
    require(pid is None or type(pid) is int and pid>0, 'resource tracker identity unavailable')
    return pid


class CudaMonitor:
    def __init__(self, gpu_uuid, pci_bus_id, *, deadline):
        import psutil
        self.psutil = psutil
        self.parent = psutil.Process(os.getpid())
        self.gpu_uuid, self.pci_bus_id, self.deadline = gpu_uuid, pci_bus_id, deadline
        self.owned = {}
        self.telemetry = None
        self.buffer = b''
        self.last = None
        self.samples = 0
        self.max_gap = self.peak_host = self.peak_device = 0
        self.gpu = None
        self.closed = False
        self.failed = False
        self.tracker = None
        self.tracker_identity = None
        self.tracker_rss = 0
        try:
            require(self.parent.memory_info().rss <= HOST_CAP, 'host memory ceiling')
            self.telemetry = _launch_telemetry(gpu_uuid)
            os.set_blocking(self.telemetry.stdout.fileno(), False)
            startup = min(deadline, time.monotonic()+STARTUP)
            while self.last is None:
                require(time.monotonic() < startup, 'GPU telemetry startup deadline')
                self._read_gpu()
                if self.last is None:
                    time.sleep(min(POLL, max(0, startup-time.monotonic())))
            self.sample(())
        except BaseException as error:
            self.failed = True
            try:
                cleanup = self.drain((), deadline=min(deadline, time.monotonic()+5))
            except BaseException as cleanup_error:
                cleanup = dict(ok=False,unknown=True,remaining=None)
                if isinstance(error,Exception) and not isinstance(cleanup_error,Exception):
                    error=cleanup_error
            if not isinstance(error,Exception):
                error.cleanup=cleanup
                raise error
            raise SupervisionUnavailable(cleanup) from None

    def _read_gpu(self):
        require(self.telemetry is not None and self.telemetry.poll() is None, 'GPU telemetry helper exited')
        now = time.monotonic()
        if self.last is not None:
            gap = now-self.last
            self.max_gap = max(self.max_gap, gap)
            require(gap <= STALE, 'GPU telemetry stale')
        # One bounded read per sample; excessive backlog is not fresh evidence.
        try:
            raw = os.read(self.telemetry.stdout.fileno(), 8193)
        except BlockingIOError:
            raw = b''
        self.buffer += raw
        require(len(self.buffer) <= 8192, 'GPU telemetry backlog')
        while b'\n' in self.buffer:
            line, self.buffer = self.buffer.split(b'\n', 1)
            self.gpu = parse_sample(line+b'\n', self.gpu_uuid, self.pci_bus_id)
            self.peak_device = max(self.peak_device, self.gpu['used_bytes'])
            self.last = now
            self.samples += 1

    def sample(self, processes):
        try:
            return self._sample(processes)
        except BaseException as error:
            self.failed = True
            if not isinstance(error,Exception):raise
            raise CollectionError('monitoring failed; cleanup visibility unknown') from None

    def _sample(self, processes):
        require(time.monotonic() < self.deadline, 'supervision deadline')
        if not self.closed:
            self._read_gpu()
        pid=_tracker_pid()
        if pid is not None:
            if self.tracker is None:
                self.tracker=self.psutil.Process(pid)
                self.tracker_identity=(pid,self.tracker.create_time())
            require((pid,self.tracker.create_time())==self.tracker_identity
                    and self.tracker.is_running(), 'shared resource tracker identity changed')
            self.tracker_rss=self.tracker.memory_info().rss
        else:
            require(self.tracker is None,'shared resource tracker visibility lost')
            self.tracker_rss=0
        # The tracker is shared interpreter infrastructure: account, never own/signal.
        total = self.parent.memory_info().rss+self.tracker_rss
        roots = tuple(processes) + ((self.telemetry,) if not self.closed and self.telemetry else ())
        try:
            for process in roots:
                if process.pid is None or not alive(process):
                    continue
                root = self.psutil.Process(process.pid)
                for child in [root, *root.children(recursive=True)]:
                    self.owned[(child.pid, child.create_time())] = (child, process.pid)
            for child, _ in self.owned.values():
                try:
                    if child.is_running():
                        total += child.memory_info().rss
                except self.psutil.NoSuchProcess:
                    pass
        except Exception:
            raise CollectionError('owned host monitoring failed') from None
        self.peak_host = max(self.peak_host, total)
        require(total <= HOST_CAP, 'host memory ceiling')
        return self.report()

    def report(self):
        return dict(gpu=self.gpu, samples=self.samples, max_observed_gap_seconds=self.max_gap,
                    peak_observed_host_rss_bytes=self.peak_host, peak_observed_device_used_bytes=self.peak_device,
                    shared_interpreter_tracker_rss_bytes=self.tracker_rss,
                    cleanup_scope='Run-owned model/writer/telemetry trees only; shared interpreter tracker not signalled.',
                    target_interval_seconds=POLL, stale_seconds=STALE,
                    limitation='Sampled device-total/RSS; between-sample peaks and reporting delay remain possible.')

    def drain(self, processes, *, deadline):
        deadline = min(deadline, time.monotonic()+5)
        direct = tuple(processes) + ((self.telemetry,) if self.telemetry is not None else ())
        direct = tuple(dict.fromkeys(direct))
        ids = {p.pid for p in direct if p.pid is not None}
        failed = self.failed
        interrupted = None
        def remember(error):
            nonlocal failed,interrupted
            failed=True
            if not isinstance(error,Exception) and interrupted is None:interrupted=error
        remaining = []
        try:
            # Never infer a missing process tree was empty. Refresh live roots
            # before signalling; an already-exited, unseen root is uncertain.
            for process in direct:
                try:
                    if alive(process):
                        root=self.psutil.Process(process.pid)
                        for child in [root,*root.children(recursive=True)]:
                            self.owned[(child.pid,child.create_time())]=(child,process.pid)
                    elif not any(child.pid==process.pid and owner==process.pid
                                 for child,owner in self.owned.values()):
                        failed=True
                except BaseException as error:
                    remember(error)
            descendants = []
            for child, owner in self.owned.values():
                if owner not in ids or child.pid in ids:
                    continue
                try:
                    if child.is_running():
                        descendants.append(child)
                        child.terminate()
                except self.psutil.NoSuchProcess:
                    pass
                except BaseException as error:
                    remember(error)
                    if child not in descendants:
                        descendants.append(child)
            try:
                remaining = self.psutil.wait_procs(descendants,
                    timeout=min(.5, max(0, deadline-time.monotonic()-1)))[1]
            except BaseException as error:
                remember(error)
                remaining = descendants
            for child in remaining:
                try:
                    child.kill()
                except self.psutil.NoSuchProcess:
                    pass
                except BaseException as error:
                    remember(error)
            try:
                remaining = self.psutil.wait_procs(remaining,
                    timeout=max(0, deadline-time.monotonic()-1))[1]
            except BaseException as error:
                remember(error)
        except BaseException as error:
            remember(error)
        finally:
            # Inspection/descendant errors must never skip direct kill/join.
            for process in direct:
                try:
                    if alive(process):
                        process.kill()
                except BaseException as error:
                    remember(error)
                try:
                    join(process, max(0, deadline-time.monotonic()))
                except BaseException as error:
                    remember(error)
                try:
                    if alive(process):
                        remaining.append(process)
                except BaseException as error:
                    remember(error)
            self.closed = True
            self.failed = failed or bool(remaining) or time.monotonic() > deadline
        if self.telemetry is not None and self.telemetry.stdout is not None:
            try:
                self.telemetry.stdout.close()
            except BaseException as error:
                remember(error)
                self.failed = True
        result=dict(ok=not self.failed,unknown=self.failed,remaining=None if self.failed else 0)
        if interrupted is not None:
            interrupted.cleanup=result
            raise interrupted
        return result
