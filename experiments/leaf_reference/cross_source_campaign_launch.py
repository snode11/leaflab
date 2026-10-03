"""Detached local POSIX watchdog; no cloud API, rental start or schedule.

The supervisor survives SSH loss. Its worker gets a separate process group;
timeouts and termination kill that group, not an arbitrary user PID.
"""
import argparse
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time
import uuid

from .cross_source_campaign import (_epoch, _path, _utc, _write, campaign_lock,
                                    load_config, prepare_launch)


def _kill_group(process, sig):
    try: os.killpg(process.pid, sig)
    except ProcessLookupError: pass


def supervise(command, *, deadline, status_path):
    """Wait continuously, bounded by the persisted deadline, and clean descendants."""
    if deadline <= time.time():
        result = dict(status='timed_out', returncode=-1, worker_pid=None)
        _write(status_path, result); return result
    process = subprocess.Popen(command, stdin=subprocess.DEVNULL, start_new_session=True, close_fds=True)
    previous = {}; result = None
    def interrupted(signum, frame):
        raise InterruptedError('supervisor termination')
    try:
        for sig in (signal.SIGINT, signal.SIGTERM): previous[sig] = signal.signal(sig, interrupted)
        _write(status_path, dict(status='running', worker_pid=process.pid, deadline_utc=_utc(deadline)))
        try:
            code = process.wait(timeout=max(.001, deadline-time.time()))
            result = dict(status='complete' if code == 0 else 'failed', returncode=code, worker_pid=process.pid)
        except (subprocess.TimeoutExpired, InterruptedError) as error:
            _kill_group(process, signal.SIGTERM)
            try: process.wait(timeout=1)
            except subprocess.TimeoutExpired:
                _kill_group(process, signal.SIGKILL); process.wait(timeout=5)
            result = dict(status='timed_out' if isinstance(error, subprocess.TimeoutExpired) else 'interrupted',
                          returncode=process.returncode, worker_pid=process.pid)
    finally:
        # Even a cooperative parent may leave a child behind. All descendants
        # that keep the inherited group are stopped before releasing the lock.
        _kill_group(process, signal.SIGKILL)
        if process.poll() is None: process.wait(timeout=5)
        for sig, handler in previous.items(): signal.signal(sig, handler)
        if result is not None: _write(status_path, result)
    return result


def launch_campaign(config_path, *, resume=False, retry_failed=False):
    if type(resume) is not bool or type(retry_failed) is not bool or (retry_failed and not resume):
        raise ValueError('explicit resume required for retry')
    config_path = _path(config_path); config = load_config(config_path)
    out = _path(config['output_dir'])
    # Inherited descriptor keeps this exact flock held after launcher exits.
    with campaign_lock(out, suffix='launch') as lock_fd:
        context = prepare_launch(config, resume=resume)
        controls = out.with_name(out.name+'.launch')
        _path(controls); controls.mkdir(parents=True, exist_ok=True)
        identity = uuid.uuid4().hex
        snapshot = controls/(identity+'.config.json')
        log = controls/(identity+'.log'); status = controls/(identity+'.status.json')
        _write(snapshot, config)
        argv = [sys.executable, '-u', '-B', '-m', 'experiments.leaf_reference.cross_source_campaign_launch',
                '--supervise', '--config', str(snapshot), '--deadline-utc', context['deadline_utc'],
                '--status', str(status), '--lock-fd', str(lock_fd)]
        if retry_failed: argv.append('--retry-failed')
        with log.open('xb') as stream:
            process = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=stream,
                stderr=subprocess.STDOUT, start_new_session=True, close_fds=True,
                pass_fds=(lock_fd,), cwd=Path(__file__).resolve().parents[2])
        result = dict(pid=process.pid, session_id=process.pid, log=str(log), status=str(status),
            output_dir=str(out), deadline_utc=context['deadline_utc'],
            provider_stop_performed=False,
            note='Detached locally; completion and verified backup do not stop provider billing.')
        _write(controls/(identity+'.launch.json'), result)
        return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', required=True)
    parser.add_argument('--resume', action='store_true')
    parser.add_argument('--retry-failed', action='store_true')
    parser.add_argument('--supervise', action='store_true', help=argparse.SUPPRESS)
    parser.add_argument('--deadline-utc', help=argparse.SUPPRESS)
    parser.add_argument('--status', help=argparse.SUPPRESS)
    parser.add_argument('--lock-fd', type=int, help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    if args.supervise:
        if args.lock_fd is None or not args.deadline_utc or not args.status:
            parser.error('supervisor requires inherited lock and persistent deadline')
        os.fstat(args.lock_fd)
        command = [sys.executable, '-u', '-B', '-m', 'experiments.leaf_reference.cross_source_campaign',
                   'resume', '--config', args.config]
        if args.retry_failed: command.append('--retry-failed')
        try:
            result = supervise(command, deadline=_epoch(args.deadline_utc), status_path=args.status)
        finally: os.close(args.lock_fd)
        print(json.dumps(result, sort_keys=True))
        return 0 if result['status'] == 'complete' else 1
    result = launch_campaign(args.config, resume=args.resume, retry_failed=args.retry_failed)
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
