"""Startup safety tests use no real models or scientific data."""
import importlib.util
from pathlib import Path
import signal
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]


def load(name):
    path = ROOT / 'tools' / (name + '.py')
    if not path.exists():
        path = ROOT / 'tools/workshop' / (name + '.py')
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_resume_owner_lock_refuses_second_owner_without_touching_session(tmp_path):
    m = load('workshop_startup')
    session = tmp_path / 'session.json'
    session.write_bytes(b'private existing session')
    session.chmod(0o600)
    with m.resume_owner_lock(tmp_path, True):
        with pytest.raises(RuntimeError, match='already'):
            with m.resume_owner_lock(tmp_path, True):
                pytest.fail('second owner admitted')
    assert session.read_bytes() == b'private existing session'
    with m.resume_owner_lock(tmp_path, True):
        pass


def test_owner_lock_rejects_symlink(tmp_path):
    m = load('workshop_startup')
    original = tmp_path / 'original'
    original.write_text('x')
    (tmp_path / 'session.json').symlink_to(original)
    with pytest.raises((OSError, ValueError)):
        with m.resume_owner_lock(tmp_path, True):
            pytest.fail('unsafe owner lock admitted')


def test_owner_lock_accepts_existing_0644_session_inside_private_directory(tmp_path):
    m = load('workshop_startup')
    tmp_path.chmod(0o700)
    session=tmp_path/'session.json';session.write_text('unchanged');session.chmod(0o644)
    with m.resume_owner_lock(tmp_path,True):
        assert session.read_text()=='unchanged'
    assert session.stat().st_mode & 0o777 == 0o644


def test_sigterm_becomes_graceful_interrupt_and_handler_is_restored():
    m = load('workshop_startup')
    original = signal.getsignal(signal.SIGTERM)
    with pytest.raises(KeyboardInterrupt):
        with m.graceful_termination():
            signal.raise_signal(signal.SIGTERM)
    assert signal.getsignal(signal.SIGTERM) == original


def test_port_collision_refuses_before_constructing_workshop(tmp_path, monkeypatch):
    m = load('serve_counterexample_workshop')
    events = []
    class Packet:
        def __init__(self, **kwargs): events.append('packet')
        def close(self): events.append('packet-close')
    def occupied(*args, **kwargs):
        events.append('bind')
        raise OSError('Port occupied')
    def forbidden(*args, **kwargs):
        events.append('workshop')
        pytest.fail('journal touched before reserving port')
    monkeypatch.setattr(m.retained.review, 'Packet', Packet)
    monkeypatch.setattr(m, 'WorkshopHTTPServer', occupied)
    monkeypatch.setattr(m, 'Workshop', forbidden)
    monkeypatch.setattr(sys, 'argv', ['server', '--archive', 'generated.zip', '--assets-root', str(tmp_path),
        '--workspace', str(tmp_path/'session'), '--port', '53800'])
    with pytest.raises(OSError, match='Port occupied'):
        m.main()
    assert events == ['packet', 'bind', 'packet-close']


def test_main_gracefully_closes_on_sigterm(tmp_path, monkeypatch):
    m = load('serve_counterexample_workshop')
    events = []
    class Packet:
        def __init__(self, **kwargs): pass
        def close(self): events.append('packet-close')
    class Workshop:
        generation, limit, command_count = 18, 160, 132
        def __init__(self, *args, **kwargs):
            assert kwargs['unlimited_local'] is True
            events.append('workshop')
        def capacity(self): return {'limit': None, 'run_policy': 'local_unlimited'}
        def start_watcher(self): events.append('watch')
        def close(self): events.append('native-close'); return True
    class Server:
        server_port = 53800
        def __init__(self, *args, **kwargs): events.append('bind')
        def serve_forever(self): signal.raise_signal(signal.SIGTERM)
        def server_close(self): events.append('server-close')
    monkeypatch.setattr(m.retained.review, 'Packet', Packet)
    monkeypatch.setattr(m, 'Workshop', Workshop)
    monkeypatch.setattr(m, 'WorkshopHTTPServer', Server)
    receipts = []
    monkeypatch.setattr(m, 'write_once', lambda path, record: receipts.append((path.name, record)))
    monkeypatch.setattr(sys, 'argv', ['server', '--archive', 'generated.zip', '--assets-root', str(tmp_path),
        '--workspace', str(tmp_path/'session'), '--port', '53800'])
    m.main()
    assert events == ['bind', 'workshop', 'watch', 'native-close', 'server-close', 'packet-close']
    assert receipts == [('closure-18.json', {'native_closed': True, 'commands': 132})]


def test_stop_during_construction_is_deferred_until_close_capable(tmp_path, monkeypatch):
    m = load('serve_counterexample_workshop')
    events=[]
    class Packet:
        def __init__(self, **kw): pass
        def close(self): events.append('packet-close')
    class Workshop:
        generation, limit, command_count = 18,160,132
        def __init__(self,*args,**kw):
            events.append('resume-written'); signal.raise_signal(signal.SIGTERM); events.append('constructed')
        def start_watcher(self): pytest.fail('stopped startup must not serve')
        def close(self):
            signal.raise_signal(signal.SIGTERM)
            events.append('closed'); return True
    class Server:
        server_port=53800
        def __init__(self,*args,**kw): pass
        def server_close(self): events.append('server-close')
    monkeypatch.setattr(m.retained.review,'Packet',Packet)
    monkeypatch.setattr(m,'Workshop',Workshop);monkeypatch.setattr(m,'WorkshopHTTPServer',Server)
    monkeypatch.setattr(m,'write_once',lambda path,record:events.append(('closure',record)))
    monkeypatch.setattr(sys,'argv',['server','--archive','generated.zip','--assets-root',str(tmp_path),'--workspace',str(tmp_path/'session')])
    m.main()
    assert events==['resume-written','constructed','closed',('closure',{'native_closed':True,'commands':132}),'server-close','packet-close']
