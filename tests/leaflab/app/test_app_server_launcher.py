"""Launcher identity and generated loopback process checks, no browser opening."""
import json
import os
from pathlib import Path
import subprocess
import sys
import threading

import pytest


def test_reopen_authenticates_existing_server_without_spawn(tmp_path,monkeypatch):
    from leaflab.app import launcher
    from leaflab.app.server import make_server
    from leaflab.storage import Store
    store=Store(tmp_path/'workspace',min_free_bytes=0)
    server=make_server(store,tmp_path)
    thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
    record=dict(port=server.server_port,pid=os.getpid(),token=server.session_token,cookie=server.cookie_token)
    launcher.write_instance(store.root,record)
    opened=[]
    monkeypatch.setattr(launcher,'open_browser',opened.append)
    monkeypatch.setattr(launcher.subprocess,'Popen',lambda *a,**k:pytest.fail('duplicate process'))
    try:
        assert launcher.launch(store.root,tmp_path)==0
        assert opened==[f'http://127.0.0.1:{server.server_port}/#token={server.session_token}']
        assert (store.root/'.app-instance.json').stat().st_mode & 0o777==0o600
        wrong=dict(record,cookie='bad')
        assert not launcher.is_ready(wrong)
    finally:server.shutdown();thread.join();server.server_close()


def test_browser_token_uses_stdin_not_process_argv(monkeypatch):
    from leaflab.app import launcher
    calls=[]
    monkeypatch.setattr(launcher.sys,'platform','darwin')
    monkeypatch.setattr(launcher.subprocess,'run',lambda *a,**k:calls.append((a,k)))
    launcher.open_browser('http://127.0.0.1:8770/#token=SECRET')
    args,kwargs=calls[0]
    assert 'SECRET' not in repr(args)
    assert 'SECRET' in kwargs['input'] and kwargs['check'] is True


def test_private_instance_refuses_symlink_or_public_file(tmp_path):
    from leaflab.app import launcher
    record=dict(port=8770,pid=os.getpid(),token='a'*40,cookie='b'*40)
    launcher.write_instance(tmp_path,record)
    path=tmp_path/'.app-instance.json'
    path.chmod(0o644)
    with pytest.raises(launcher.LaunchError):launcher.read_instance(tmp_path)
    path.unlink();target=tmp_path/'other';target.write_text('{}');path.symlink_to(target)
    with pytest.raises(launcher.LaunchError):launcher.write_instance(tmp_path,record)


def test_launcher_help_is_lightweight():
    code="from leaflab.app.launcher import main; import sys; main(['--help'])"
    result=subprocess.run([sys.executable,'-B','-c',code],capture_output=True,text=True)
    assert result.returncode==0
    assert '--workspace' in result.stdout and '--legacy-root' in result.stdout and '--restore' in result.stdout


def test_command_launcher_quotes_paths_and_parses():
    path=Path(__file__).resolve().parents[3]/'apps/leaflab/Launch LeafLab.command'
    assert path.is_file()
    content=path.read_text()
    assert '"$LEAF_PYTHON"' in content and '--workspace "$LEAF_WORKSPACE"' in content
    subprocess.run(['bash','-n',str(path)],check=True)


def test_spawn_supplies_own_package_origin_independent_of_cwd(tmp_path,monkeypatch):
    from leaflab.app import launcher
    calls=[];record=dict(port=8770,pid=123,token='a'*40,cookie='b'*40)
    monkeypatch.setattr(launcher,'read_instance',lambda root:record)
    monkeypatch.setattr(launcher,'is_ready',lambda value:bool(calls))
    monkeypatch.setattr(launcher,'open_browser',lambda url:None)
    monkeypatch.setattr(launcher.subprocess,'Popen',lambda *a,**k:calls.append((a,k)))
    assert launcher.launch(tmp_path,tmp_path)==0
    _,kwargs=calls[0]
    assert kwargs['env']['PYTHONPATH']==str(Path(launcher.__file__).resolve().parents[2])
    assert kwargs['env']['PYTHONDONTWRITEBYTECODE']=='1'


def test_background_launch_reopen_and_owned_shutdown(tmp_path,monkeypatch):
    import http.client
    import shutil
    from leaflab.app import launcher
    if shutil.disk_usage(tmp_path).free<16*1024**3:pytest.skip('Production 15 GiB headroom required.')
    opened=[];children=[];original=launcher.subprocess.Popen
    monkeypatch.setattr(launcher,'open_browser',opened.append)
    def spawn(*args,**kwargs):
        child=original(*args,**kwargs);children.append(child);return child
    monkeypatch.setattr(launcher.subprocess,'Popen',spawn)
    root=tmp_path/'workspace'
    try:
        assert launcher.launch(root,tmp_path)==0
        assert launcher.launch(root,tmp_path)==0
        assert len(children)==1 and opened[0]==opened[1]
        record=launcher.read_instance(root)
        assert launcher.is_ready(record)
        connection=http.client.HTTPConnection('127.0.0.1',record['port'],timeout=5)
        connection.request('POST','/api/shutdown',body=json.dumps({'mode':'cancel'}),headers={
            'Content-Type':'application/json','Origin':f"http://127.0.0.1:{record['port']}",
            'Cookie':f"leaflab_session_{record['port']}={record['cookie']}"})
        response=connection.getresponse();response.read();connection.close()
        assert response.status==200
        assert children[0].wait(timeout=5)==0
        assert not launcher.is_ready(record)
    finally:
        for child in children:
            if child.poll() is None:child.terminate();child.wait(timeout=5)
