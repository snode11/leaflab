"""Tiny source-shaped runtime fixtures only; no model weights or real photos."""
import copy
import importlib
import json
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace

import pytest

ROOT=Path(__file__).resolve().parents[3]
SOURCE = '''
from copy import deepcopy
LABELS=['early_blight','late_blight','leaf_mold']
loads=[]
decodes=[]
instances=[]
recipe={'recipe':'generated_original','views':[1,2]}
def decode_input(model,data):
    decodes.append((model,data))
    if data==b'bad':raise ValueError('generated bad image')
    if data==b'decode-fatal':raise RuntimeError('decoder infrastructure failed')
def create_backend(model,root):
    import torch
    assert torch.get_num_threads()==2
    loads.append((model,root))
    identity=dict(checkpoint_sha256=('cf9f5767562bd2bebb16b0c7315a21b63b4d18c95cd72d7b6f3c88273f7043ad'
        if model=='compact' else '316147c9fcc06f9eaaec3e3bb840b10f0faae86311652267b32938ef84782da6'),
        preprocess_identity=deepcopy(recipe),device='cpu',dtype='float32')
    if model=='compact':
        identity.update(checkpoint_receipt_sha256='a'*64,selection_sha256='b'*64,
            source_manifest_sha256='c'*64,arm='cross_source',primary_seed=20260926)
    else:
        identity.update(fit_receipt_sha256='d'*64,source_authority_sha256='e'*64,
            job_id='final-20260926-B',scope='uncalibrated_closed_set')
    class Backend:
        def __init__(self):self.identity=identity;self.calls=[]
        def predict_bytes(self,data):
            self.calls.append(data)
            if data==b'fatal':raise ValueError('model failure is not bad image')
            if data==b'interrupt':raise KeyboardInterrupt()
            return dict(labels=LABELS[:],probabilities=[.2,.7,.1],predicted_label='late_blight')
    value=Backend();instances.append(value);return value
'''


@pytest.fixture
def runtime(tmp_path,monkeypatch):
    for name in list(sys.modules):
        if name=='experiments' or name.startswith('experiments.'):monkeypatch.delitem(sys.modules,name)
    root=tmp_path/'legacy';base=root/'experiments'/'leaf_inference';base.mkdir(parents=True)
    (base/'backends.py').write_text(SOURCE)
    for path,symbol in [('leaf_interactive/incumbent.py','RECIPE'),('leaf_refinement/runtime.py','PREPROCESS_IDENTITY')]:
        target=root/'experiments'/path;target.parent.mkdir(exist_ok=True)
        target.write_text(symbol+"={'recipe':'generated_original','views':[1,2]}\n")
    state={'threads':7}
    torch=SimpleNamespace(__version__='generated',get_num_threads=lambda:state['threads'],
        set_num_threads=lambda x:state.update(threads=x))
    monkeypatch.setitem(sys.modules,'torch',torch)
    yield root,state
    for name in list(sys.modules):
        if name=='experiments' or name.startswith('experiments.'):sys.modules.pop(name,None)


def api():
    m=importlib.import_module('leaflab.inference')
    assert hasattr(m,'PredictionSession'),'prediction session missing'
    return m


@pytest.mark.parametrize('model',['compact','dino'])
def test_one_lazy_load_exact_bytes_identity_and_restore(runtime,model):
    root,state=runtime;m=api()
    with m.PredictionSession(model,legacy_root=root) as session:
        assert state['threads']==7 and 'experiments.leaf_inference.backends' not in sys.modules
        bad=session.predict(b'bad')
        backend_module=sys.modules['experiments.leaf_inference.backends']
        assert bad.status=='invalid_image' and not backend_module.loads
        first=session.predict(b'image');second=session.predict(b'image')
        assert len(backend_module.loads)==1 and state['threads']==2
        assert backend_module.instances[0].calls==[b'image',b'image']
        assert first.to_dict()==second.to_dict()
        ident=first.to_dict()['identity']
        assert ident['legacy_origin']==str(root)
        assert ident['backend']==backend_module.instances[0].identity
        assert ident['runtime']['threads']==2 and ident['runtime']['device']=='cpu'
        assert 'experiments/leaf_inference/backends.py' in ident['producer']
        assert ident['decoder'].startswith('experiments.')
    assert state['threads']==7
    with pytest.raises(m.ConfigurationError):session.predict(b'image')


@pytest.mark.parametrize('data,exception',[(b'fatal','BackendError'),(b'interrupt','KeyboardInterrupt'),(b'decode-fatal','BackendError')])
def test_fatal_restores_and_never_becomes_image_error(runtime,data,exception):
    root,state=runtime;m=api()
    expected=KeyboardInterrupt if exception=='KeyboardInterrupt' else getattr(m,exception)
    with pytest.raises(expected):
        with m.PredictionSession('dino',legacy_root=root) as session:session.predict(data)
    assert state['threads']==7


def test_bounds_unknown_model_and_nested_session(runtime):
    root,state=runtime;m=api()
    with pytest.raises(m.ConfigurationError):m.PredictionSession('best',legacy_root=root)
    with m.PredictionSession('compact',legacy_root=root) as session:
        assert session.predict(b'').status=='invalid_image'
        assert session.predict(bytearray(b'x')).status=='invalid_image'
        assert session.predict(b'x'*(8*2**20+1)).image_sha256 is None
        assert 'experiments.leaf_inference.backends' not in sys.modules
        with pytest.raises(m.ConfigurationError):
            with m.PredictionSession('dino',legacy_root=root):pass
    assert state['threads']==7


@pytest.mark.parametrize('kind',['cached','foreign','symlink'])
def test_untrusted_origin_refused_before_code(runtime,tmp_path,monkeypatch,kind):
    root,state=runtime;m=api()
    if kind in ('cached','foreign'):
        module=SimpleNamespace(__file__=str((root if kind=='cached' else tmp_path)/'experiments/leaf_inference/backends.py'))
        monkeypatch.setitem(sys.modules,'experiments.leaf_inference.backends',module)
    else:
        link=tmp_path/'linked-root';link.symlink_to(root,target_is_directory=True);root=link
    with pytest.raises(m.ConfigurationError):
        with m.PredictionSession('compact',legacy_root=root) as session:session.predict(b'image')
    assert state['threads']==7


@pytest.mark.parametrize('field,value',[('device','cuda'),('dtype','float64'),('checkpoint_sha256','0'*64),
    ('preprocess_identity',{}),('arm','other')])
def test_changed_backend_identity_is_fatal_and_detached(runtime,field,value):
    root,state=runtime;m=api()
    with pytest.raises(m.OutputError):
        with m.PredictionSession('compact',legacy_root=root) as session:
            first=session.predict(b'image');before=first.to_dict()
            backend=sys.modules['experiments.leaf_inference.backends'].instances[0]
            backend.identity[field]=value
            session.predict(b'image')
    assert first.to_dict()==before and state['threads']==7


def test_bad_prediction_and_constructor_failure_restore(runtime,monkeypatch):
    root,state=runtime;m=api()
    with pytest.raises(m.OutputError):
        with m.PredictionSession('dino',legacy_root=root) as session:
            session.predict(b'image')
            sys.modules['experiments.leaf_inference.backends'].instances[0].predict_bytes=lambda _:dict(
                labels=['early_blight','late_blight','leaf_mold'],probabilities=[1,1,1],predicted_label='early_blight')
            session.predict(b'image')
    assert state['threads']==7
    with pytest.raises(m.BackendError):
        with m.PredictionSession('dino',legacy_root=root) as session:
            module=importlib.import_module('experiments.leaf_inference.backends')
            def broken(*a):raise RuntimeError('construction failed')
            monkeypatch.setattr(module,'create_backend',broken)
            session.predict(b'image')
    assert state['threads']==7


def test_changed_admitted_source_and_cross_thread_refused(runtime):
    import threading
    root,state=runtime;m=api();errors=[]
    with m.PredictionSession('dino',legacy_root=root) as session:
        thread=threading.Thread(target=lambda:errors.append(_capture(session,m)))
        thread.start();thread.join()
        assert errors==[True]
        session.predict(b'image')
    path=root/'experiments/leaf_inference/backends.py'
    path.write_text(SOURCE+'\nchanged=True\n')
    with pytest.raises(m.ConfigurationError):
        with m.PredictionSession('dino',legacy_root=root):pass
    assert state['threads']==7


def test_real_package_init_shape_and_missing_identity(runtime):
    root,state=runtime;m=api()
    (root/'experiments/leaf_inference/__init__.py').write_text('"""generated package"""\n')
    with m.PredictionSession('compact',legacy_root=root) as session:
        session.predict(b'image')
        backend=sys.modules['experiments.leaf_inference.backends'].instances[0]
        del backend.identity
        with pytest.raises(m.OutputError):session.predict(b'image')
    assert state['threads']==7


def test_models_can_be_imported_first_without_circular_interface():
    code='from leaflab.models.legacy import LegacyScope; from leaflab.inference import PredictionSession'
    result=subprocess.run([sys.executable,'-B','-c',code],capture_output=True,text=True)
    assert result.returncode==0,result.stderr


@pytest.mark.parametrize('field',['fit_receipt_sha256','preprocess_identity','checkpoint_sha256'])
def test_dino_returned_lineage_cannot_contradict_loaded_identity(runtime,field):
    root,state=runtime;m=api()
    with pytest.raises(m.OutputError):
        with m.PredictionSession('dino',legacy_root=root) as session:
            session.predict(b'image')
            backend=sys.modules['experiments.leaf_inference.backends'].instances[0]
            predict=backend.predict_bytes
            def changed(data):
                result=predict(data);result[field]={} if field=='preprocess_identity' else '0'*64
                return result
            backend.predict_bytes=changed
            session.predict(b'image')
    assert state['threads']==7


def _capture(session,m):
    try:session.predict(b'image')
    except m.ConfigurationError:return True
    return False


def test_fresh_metadata_import_has_no_legacy_ml_or_network():
    script="""
import builtins,socket,sys
real=builtins.__import__
def guard(name,*a,**kw):
    if name.split('.')[0] in {'torch','PIL','numpy','torchvision','transformers','experiments'}:raise AssertionError(name)
    return real(name,*a,**kw)
builtins.__import__=guard
socket.socket=lambda *a,**k:(_ for _ in ()).throw(AssertionError('network'))
from leaflab.inference import PredictionSession,PredictionResult
from leaflab.models import legacy
assert not any(n.startswith('experiments') for n in sys.modules)
"""
    result=subprocess.run([sys.executable,'-B','-c',script],cwd=ROOT,capture_output=True,text=True)
    assert result.returncode==0,result.stderr
