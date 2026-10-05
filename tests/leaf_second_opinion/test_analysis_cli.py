import builtins
import json
import socket
import pytest


def test_real_analyze_unconditionally_blocked(tmp_path):
    from experiments.leaf_second_opinion.analysis_cli import main
    output = tmp_path/'real'
    assert main(['analyze','--output',str(output)]) == 2
    assert not output.exists()


def test_generated_demo_resume_and_tamper(tmp_path, monkeypatch):
    from experiments.leaf_second_opinion import analysis_cli
    original_import = builtins.__import__
    def guarded(name,*args,**kwargs):
        if name.split('.')[0] in ('torch','transformers','peft','open_clip'):
            raise AssertionError('heavy import')
        return original_import(name,*args,**kwargs)
    monkeypatch.setattr(builtins,'__import__',guarded)
    class ForbiddenSocket(socket.socket):
        def __init__(self,*args,**kwargs):
            raise AssertionError('network')
    monkeypatch.setattr(socket,'socket',ForbiddenSocket)
    output = (tmp_path/'demo').resolve()
    assert analysis_cli.main(['demo','--output',str(output)]) == 0
    before = {p.name:p.read_bytes() for p in output.iterdir()}
    manifest = json.loads(before['manifest.json'])
    assert manifest['synthetic'] and not manifest['native_readiness']
    assert manifest['counts'] == {'images':580,'production':6380,'cold':9,'fits':252}
    assert len(before['decisions.jsonl'].splitlines()) == 580*74
    monkeypatch.setattr(analysis_cli,'fit_selectors',lambda *a,**k: (_ for _ in ()).throw(AssertionError('refit')))
    assert analysis_cli.main(['demo','--output',str(output)]) == 0
    assert before == {p.name:p.read_bytes() for p in output.iterdir()}
    (output/'metrics.json').write_bytes(b'{}\n')
    assert analysis_cli.main(['demo','--output',str(output)]) == 2
    assert (output/'metrics.json').read_bytes() == b'{}\n'


def test_changed_input_refuses_before_fit(tmp_path, monkeypatch):
    from experiments.leaf_second_opinion import analysis_cli
    output = (tmp_path/'demo').resolve()
    analysis_cli.main(['demo','--output',str(output)])
    original = analysis_cli.input_identity
    monkeypatch.setattr(analysis_cli,'input_identity',lambda a,c: dict(original(a,c),protocol='changed'))
    monkeypatch.setattr(analysis_cli,'fit_selectors',lambda *a,**k: (_ for _ in ()).throw(AssertionError('refit')))
    assert analysis_cli.main(['demo','--output',str(output)]) == 2


def test_publication_failure_is_not_complete(tmp_path, monkeypatch):
    from experiments.leaf_second_opinion import analysis_cli
    output = (tmp_path/'partial').resolve()
    def fail_fsync(fd):
        raise OSError('injected durability failure')
    monkeypatch.setattr(analysis_cli.os,'fsync',fail_fsync)
    assert analysis_cli.main(['demo','--output',str(output)]) == 2
    assert not (output/'manifest.json').exists()
    before = {p.name:p.read_bytes() for p in output.iterdir()}
    assert analysis_cli.main(['demo','--output',str(output)]) == 2
    assert before == {p.name:p.read_bytes() for p in output.iterdir()}


def test_low_space_preserves_headroom_before_publication(tmp_path, monkeypatch):
    from experiments.leaf_second_opinion import analysis_cli
    from types import SimpleNamespace
    output = (tmp_path/'no-space').resolve()
    monkeypatch.setattr(analysis_cli,'available_bytes',lambda parent:15*2**30)
    assert analysis_cli.main(['demo','--output',str(output)]) == 2
    assert not output.exists()
