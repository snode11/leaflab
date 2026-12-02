import importlib.util
import json
from pathlib import Path
import subprocess

import pytest

PATH = Path(__file__).resolve().parents[2] / 'tools/open_flower_lab.py'


def module():
    spec = importlib.util.spec_from_file_location('opener', PATH)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m


def setup(tmp_path):
    workspace = tmp_path / 'journal'; workspace.mkdir()
    (workspace/'session.json').write_text('{}')
    (workspace/'resume-1.json').write_text('{}')
    (workspace/'closure-1.json').write_text(json.dumps({'native_closed': True, 'commands': 3}))
    return {'workspace': workspace, 'port': 53800, 'target': 'gui/501/com.leaflab.current-demo',
        'domain': 'gui/501', 'plist': tmp_path/'service.plist', 'server': '/checked/server.py',
        'argv':['/checked/python','-B','/checked/server.py','--workspace',str(workspace),'--port','53800']}


def registered(config, running=True):
    return 'arguments = {\n'+''.join('\t'+arg+'\n' for arg in config['argv'])+'}\nstate = '+('running' if running else 'not running')


def test_running_service_is_reused_without_any_launch(tmp_path):
    m = module(); config = setup(tmp_path); calls = []
    def run(args, **kwargs):
        calls.append(args)
        return subprocess.CompletedProcess(args, 0, stdout=registered(config), stderr='')
    result = m.ensure_running(config, run=run, probe=lambda port: {'schema': 'leaflab.workshop.v1', 'used': 3}, owns_port=lambda loaded,port:True)
    assert result['action'] == 'reused'
    assert len(calls) == 1 and calls[0][1] == 'print'


def test_missing_closure_never_launches_or_resets(tmp_path):
    m = module(); config = setup(tmp_path); (config['workspace']/'closure-1.json').unlink(); calls=[]
    def run(args, **kwargs):
        calls.append(args); return subprocess.CompletedProcess(args, 1, stdout='', stderr='not loaded')
    with pytest.raises(RuntimeError, match='closure'):
        m.ensure_running(config, run=run, probe=lambda port: None, listening=lambda port: False)
    assert len(calls) == 1
    assert (config['workspace']/'session.json').read_text() == '{}'


def test_closed_journal_bootstraps_once_then_waits_read_only(tmp_path):
    m=module(); config=setup(tmp_path); calls=[]; probes=iter([None,None,{'schema':'leaflab.workshop.v1','used':3}])
    def run(args, **kwargs):
        calls.append(args)
        output=registered(config) if len(calls)>1 else ''
        return subprocess.CompletedProcess(args,int(len(calls)==1),stdout=output,stderr='')
    result=m.ensure_running(config,run=run,probe=lambda port:next(probes),listening=lambda port:False,owns_port=lambda loaded,port:True,sleep=lambda seconds:None)
    assert result['action']=='started'
    assert [call[1] for call in calls]==['print','bootstrap','print']


def test_foreign_port_or_mismatched_owner_is_not_restarted(tmp_path):
    m=module(); config=setup(tmp_path); calls=[]
    def run(args, **kwargs):
        calls.append(args); return subprocess.CompletedProcess(args,1,stdout='',stderr='not loaded')
    with pytest.raises(RuntimeError,match='port'):
        m.ensure_running(config,run=run,probe=lambda port:None,listening=lambda port:True)
    assert len(calls)==1
    with pytest.raises(RuntimeError,match='different'):
        m.ensure_running(config,run=lambda args,**kw:subprocess.CompletedProcess(args,0,stdout='different owner',stderr=''),probe=lambda port:None)


def test_failed_launch_is_not_retried(tmp_path):
    m=module(); config=setup(tmp_path); calls=[]
    def run(args, **kwargs):
        calls.append(args); return subprocess.CompletedProcess(args,1,stdout='',stderr='failed')
    with pytest.raises(RuntimeError,match='did not start'):
        m.ensure_running(config,run=run,probe=lambda port:None,listening=lambda port:False)
    assert [call[1] for call in calls]==['print','bootstrap']


def test_stopped_registration_never_accepts_another_workshop_endpoint(tmp_path):
    m=module();config=setup(tmp_path)
    loaded=subprocess.CompletedProcess([],0,stdout=registered(config,False),stderr='')
    with pytest.raises(RuntimeError,match='registered running owner'):
        m.ensure_running(config,run=lambda *args,**kw:loaded,probe=lambda port:{'schema':'leaflab.workshop.v1'},owns_port=lambda loaded,port:True)


def test_ready_after_launch_requires_exact_listener_pid(tmp_path):
    m=module();config=setup(tmp_path);calls=[];probes=iter([None,{'schema':'leaflab.workshop.v1'}])
    def run(args,**kw):
        calls.append(args)
        return subprocess.CompletedProcess(args,int(len(calls)==1),stdout=registered(config),stderr='')
    with pytest.raises(RuntimeError,match='different owner'):
        m.ensure_running(config,run=run,probe=lambda port:next(probes),listening=lambda port:False,owns_port=lambda loaded,port:False)
    assert [call[1] for call in calls]==['print','bootstrap','print']


def test_similar_workspace_prefix_is_not_the_same_registered_journal(tmp_path):
    m=module();config=setup(tmp_path)
    wrong=registered(config).replace(str(config['workspace']),str(config['workspace'])+'-other')
    with pytest.raises(RuntimeError,match='different service'):
        m.ensure_running(config,run=lambda args,**kw:subprocess.CompletedProcess(args,0,stdout=wrong,stderr=''),
            probe=lambda port:{'schema':'leaflab.workshop.v1'},owns_port=lambda loaded,port:True)


def test_opener_describes_no_cap_without_printing_none_as_an_allowance(tmp_path, monkeypatch, capsys):
    m = module()
    monkeypatch.setattr(m.sys, 'argv', ['opener', '--plist', str(tmp_path/'service.plist'), '--no-open'])
    monkeypatch.setattr(m, 'load_config', lambda path: {'port': 53800})
    monkeypatch.setattr(m, 'ensure_running', lambda config: {'action': 'reused', 'state': {
        'used': 160, 'run_policy': 'local_unlimited', 'limit': None, 'remaining': None}})
    m.main()
    output = capsys.readouterr().out
    assert '160 saved attempts' in output and 'no cumulative run cap' in output
    assert 'None' not in output
