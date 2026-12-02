import os
from pathlib import Path
import socket
import subprocess
import sys
import hashlib
import json
import types

import pytest


def test_help_does_not_import_model_or_bind_socket():
    code = '''import runpy, socket, sys
def forbidden(*a, **kw): raise AssertionError('socket created for help')
socket.socket = forbidden
sys.argv = ['launch', '--help']
try:
    runpy.run_module('experiments.leaf_interactive.launch', run_name='__main__')
except SystemExit as error:
    assert error.code == 0
assert not any(x in sys.modules for x in ('torch', 'torchvision', 'transformers', 'numpy'))
'''
    result = subprocess.run([sys.executable, '-c', code], capture_output=True, text=True,
                            env=dict(os.environ, PYTHONDONTWRITEBYTECODE='1'))
    assert result.returncode == 0, result.stderr
    assert '--manifest-sha256' in result.stdout


def test_occupied_port_refuses_before_deployment_import(tmp_path, monkeypatch):
    from experiments.leaf_interactive.launch import build_server
    import builtins
    original = builtins.__import__
    def guard(name, *args, **kwargs):
        if name.startswith(('torch', 'experiments.leaf_refinement.deployment')):
            raise AssertionError('heavy admission before port refusal')
        return original(name, *args, **kwargs)
    monkeypatch.setattr(builtins, '__import__', guard)
    with socket.socket() as occupied:
        occupied.bind(('127.0.0.1', 0))
        occupied.listen()
        with pytest.raises(ValueError, match='port'):
            build_server(tmp_path / 'manifest.json', 'a' * 64, port=occupied.getsockname()[1])


@pytest.mark.parametrize('digest', ['', 'A'*64, 'f'*63, True])
def test_manifest_hash_form_refuses_before_admission(tmp_path, digest):
    from experiments.leaf_interactive.launch import build_server
    with pytest.raises(ValueError, match='digest'):
        build_server(tmp_path / 'manifest.json', digest, port=0)


def test_verified_composition_order_and_identity(tmp_path, monkeypatch):
    from experiments.leaf_interactive.launch import build_server
    from tests.leaf_interactive._support import FakePredictor
    import experiments.leaf_interactive.references as references
    predictor = FakePredictor()
    description = predictor.describe()
    source = tmp_path / 'source.json'
    source.write_text(json.dumps({'items': []}))
    manifest = dict(schema_version=1, selected_arm='P',
        admission={'path': str(tmp_path/'admission.json'), 'encoder_identity': description['model_identity']['encoder']},
        heads={'P': {'directory': str(tmp_path/'head'), 'model_identity': description['model_identity']}},
        reference_index={'path': str(tmp_path/'index.json'), 'sha256': 'c'*64},
        source_manifest={'path': str(source), 'sha256': hashlib.sha256(source.read_bytes()).hexdigest()},
        image_root=str(tmp_path))
    path = tmp_path / 'deployment.json'
    path.write_text(json.dumps(manifest))
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    events = []
    deployment = types.ModuleType('experiments.leaf_refinement.deployment')
    def validate(actual, *, expected_sha256):
        assert Path(actual) == path
        if hashlib.sha256(path.read_bytes()).hexdigest() != expected_sha256:
            raise ValueError('manifest digest differs')
        events.append('verify')
        return manifest
    deployment.validate_deployment = validate
    runtime = types.ModuleType('experiments.leaf_refinement.runtime')
    runtime.PREPROCESS_IDENTITY = description['preprocess_identity']
    def load(admission, head, *, allow_engineering):
        assert allow_engineering is False
        events.append('load')
        return predictor
    runtime.load_predictor = load
    torch = types.ModuleType('torch')
    torch.set_num_threads = lambda value: events.append(('threads', value))
    for name, module in [('experiments.leaf_refinement.deployment', deployment),
                         ('experiments.leaf_refinement.runtime', runtime), ('torch', torch)]:
        monkeypatch.setitem(sys.modules, name, module)
    def bank(*args, **kwargs):
        assert kwargs['encoder_identity'] == description['model_identity']['encoder']
        assert kwargs['preprocess_identity'] == description['preprocess_identity']
        events.append('bank')
        return None
    monkeypatch.setattr(references, 'load_reference_bank', bank)
    server = build_server(path, digest, port=0)
    server.server_close()
    assert events == ['verify', 'bank', ('threads', 2), 'load']
    events.clear()
    with pytest.raises(ValueError):
        build_server(path, 'd'*64, port=0)
    assert events == []
    predictor.describe = lambda: dict(description, model_identity={})
    with pytest.raises(ValueError, match='identity'):
        build_server(path, digest, port=0)


@pytest.mark.parametrize('matching_digest', [False, True])
def test_actual_deployment_verifier_refuses_before_model_import(tmp_path, matching_digest):
    """Use A's actual verifier; only the manifest bytes are generated."""
    path = tmp_path / 'unadmitted.json'
    path.write_text('{"schema_version":1,"passed":true}')
    digest = hashlib.sha256(path.read_bytes()).hexdigest() if matching_digest else 'f' * 64
    code = '''import builtins, sys
from experiments.leaf_interactive.launch import build_server
original = builtins.__import__
def guard(name, *args, **kwargs):
    if name == 'torch' or name.startswith('torch.') or name == 'experiments.leaf_refinement.runtime':
        raise AssertionError('model boundary reached before refusal')
    return original(name, *args, **kwargs)
builtins.__import__ = guard
try:
    build_server(sys.argv[1], sys.argv[2], port=0)
except ValueError:
    pass
else:
    raise AssertionError('unadmitted manifest accepted')
assert 'experiments.leaf_refinement.deployment' in sys.modules
assert 'torch' not in sys.modules
'''
    result = subprocess.run([sys.executable, '-c', code, str(path), digest],
                            capture_output=True, text=True,
                            env=dict(os.environ, PYTHONDONTWRITEBYTECODE='1'))
    assert result.returncode == 0, result.stderr
