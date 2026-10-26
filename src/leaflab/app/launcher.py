"""Private local launcher. No token appears in process arguments or logs."""
import argparse
from contextlib import contextmanager
import fcntl
import http.client
import json
import os
from pathlib import Path
import re
import signal
import stat
import subprocess
import sys
import time
import uuid


class LaunchError(RuntimeError):
    pass


def private_file(path):
    value=path.lstat()
    if (not stat.S_ISREG(value.st_mode) or value.st_nlink!=1 or value.st_uid!=os.getuid()
            or value.st_mode & 0o077):
        raise LaunchError('Private launcher metadata is unsafe.')
    return value


@contextmanager
def locked(path,*,blocking=True):
    fd=os.open(path,os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW|os.O_CLOEXEC,0o600)
    try:
        named=private_file(path);opened=os.fstat(fd)
        if (named.st_dev,named.st_ino)!=(opened.st_dev,opened.st_ino):raise LaunchError('Launcher lock changed.')
        fcntl.flock(fd,fcntl.LOCK_EX|(0 if blocking else fcntl.LOCK_NB))
        yield
    finally:os.close(fd)


def read_instance(root):
    path=root/'.app-instance.json'
    if not path.exists() and not path.is_symlink():return None
    expected=private_file(path)
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC)
    with os.fdopen(fd,'rb') as stream:
        opened=os.fstat(stream.fileno())
        if (opened.st_dev,opened.st_ino)!=(expected.st_dev,expected.st_ino):raise LaunchError('Instance changed.')
        data=stream.read(4097)
    if len(data)>4096:raise LaunchError('Invalid instance metadata.')
    value=json.loads(data)
    if (type(value) is not dict or set(value)!={'port','pid','token','cookie'}
            or type(value['port']) is not int or not 1<=value['port']<=65535
            or type(value['pid']) is not int or value['pid']<=0
            or any(type(value[k]) is not str or re.fullmatch('[A-Za-z0-9_-]{32,128}',value[k]) is None for k in ('token','cookie'))):
        raise LaunchError('Invalid instance metadata.')
    return value


def write_instance(root,value):
    path=root/'.app-instance.json'
    if path.exists() or path.is_symlink():private_file(path)
    temporary=root/('.app-instance-'+uuid.uuid4().hex)
    fd=os.open(temporary,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600)
    try:
        with os.fdopen(fd,'wb') as stream:
            stream.write(json.dumps(value,sort_keys=True).encode());stream.flush();os.fsync(stream.fileno())
        os.replace(temporary,path)
        directory=os.open(root,os.O_RDONLY|os.O_DIRECTORY)
        try:os.fsync(directory)
        finally:os.close(directory)
    finally:temporary.unlink(missing_ok=True)


def is_ready(record):
    if record is None:return False
    connection=http.client.HTTPConnection('127.0.0.1',record['port'],timeout=1)
    try:
        connection.request('GET','/api/health',headers={'Cookie':f"leaflab_session_{record['port']}={record['cookie']}"})
        response=connection.getresponse();data=response.read(1024**2)
        value=json.loads(data)
        return response.status==200 and type(value) is dict and set(value['models'])=={'compact','dino'}
    except (OSError,ValueError,KeyError,http.client.HTTPException):return False
    finally:connection.close()


def open_browser(url):
    if sys.platform!='darwin':raise LaunchError('The one-click browser launcher currently supports macOS.')
    # AppleScript reads the URL on stdin, never in process argv or terminal output.
    subprocess.run(['osascript','-'],input='open location '+json.dumps(url)+'\n',
                   text=True,check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)


def launch(workspace,legacy_root,*,port=0):
    from leaflab.storage.files import directory
    root=directory(Path(workspace),create=True)
    with locked(root/'.app-launch.lock'):
        record=read_instance(root)
        if not is_ready(record):
            process=subprocess.Popen([sys.executable,'-B','-m','leaflab.app','--serve',
                '--workspace',str(root),'--legacy-root',str(legacy_root),'--port',str(port)],
                stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
                start_new_session=True,close_fds=True,
                env=dict(os.environ,PYTHONPATH=str(Path(__file__).resolve().parents[2]),PYTHONDONTWRITEBYTECODE='1'))
            deadline=time.monotonic()+15
            while time.monotonic()<deadline:
                record=read_instance(root)
                if is_ready(record):break
                if process.poll() is not None:raise LaunchError('LeafLab could not start. Check runtime, workspace and available disk space.')
                time.sleep(.1)
            else:
                # Only the process started here may be terminated, never an unknown port owner.
                process.terminate()
                try:process.wait(timeout=3)
                except subprocess.TimeoutExpired:process.kill();process.wait(timeout=3)
                raise LaunchError('LeafLab startup timed out.')
        open_browser(f"http://127.0.0.1:{record['port']}/#token={record['token']}")
    return 0


def serve(workspace,legacy_root,port):
    from leaflab.storage import Store
    from .server import make_server
    store=Store(workspace)
    with locked(store.root/'.app-server.lock',blocking=False):
        server=make_server(store,legacy_root,port=port)
        write_instance(store.root,dict(port=server.server_port,pid=os.getpid(),
            token=server.session_token,cookie=server.cookie_token))
        server.controller.start()
        def stop(signum,frame):
            import threading
            threading.Thread(target=server.shutdown,daemon=True).start()
        signal.signal(signal.SIGTERM,stop);signal.signal(signal.SIGINT,stop)
        try:server.serve_forever()
        finally:
            demo_closed=True
            try:
                if server.demo_service is not None:
                    demo_closed=server.demo_service.shutdown()
            finally:
                try:server.controller.shutdown('cancel')
                finally:server.server_close()
            if not demo_closed:raise LaunchError('Owned demo worker did not close cleanly.')


def main(argv=None):
    parser=argparse.ArgumentParser(description='Open the local LeafLab saved-case application.')
    parser.add_argument('--workspace',type=Path,required=True)
    parser.add_argument('--legacy-root',type=Path,required=True)
    parser.add_argument('--port',type=int,default=0)
    parser.add_argument('--restore',type=Path,help='Verify an archive into the fresh --workspace before opening.')
    parser.add_argument('--serve',action='store_true',help=argparse.SUPPRESS)
    args=parser.parse_args(argv)
    try:
        if not args.workspace.is_absolute() or not args.legacy_root.is_absolute() or not 0<=args.port<=65535:
            raise LaunchError('Absolute workspace and source paths are required.')
        if args.restore:
            if args.serve or not args.restore.is_absolute() or args.workspace.exists():raise LaunchError('Restore requires an absolute archive and fresh workspace.')
            from tempfile import TemporaryDirectory
            from leaflab.storage import Store
            # Verification uses a bounded scratch Store; restored workspace is never overwritten.
            with TemporaryDirectory(prefix='leaflab-restore-') as temporary:
                store=Store(Path(temporary).resolve())
                store.restore_backup(args.restore,args.workspace)
        if args.serve:serve(args.workspace,args.legacy_root,args.port);return 0
        return launch(args.workspace,args.legacy_root,port=args.port)
    except Exception:
        print('LeafLab could not open. Check the private workspace, local runtime and disk space; no unknown service was stopped.',file=sys.stderr)
        return 1
