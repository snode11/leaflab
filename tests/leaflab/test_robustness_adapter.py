"""Generated pixels and fake sessions; no real model or source-image operations."""
import base64
import hashlib
import importlib
import io
import subprocess
import sys
from types import SimpleNamespace

import pytest
from PIL import Image, ImageEnhance, ImageFilter, ImageOps


def api():
    return importlib.import_module('leaflab.evidence.robustness')


def encoded(size=(80,64), orientation=None):
    image=Image.new('RGB',size,'green')
    image.paste('red',(0,0,size[0]//2,size[1]//2))
    stream=io.BytesIO()
    if orientation:
        exif=Image.Exif();exif[274]=orientation
        image.save(stream,format='JPEG',exif=exif)
    else:
        image.save(stream,format='PNG')
    return stream.getvalue()


@pytest.mark.parametrize('transform',[
    {'kind':'crop','box':[0,0,1,1]}, {'kind':'blur','radius':0},
    {'kind':'blur','radius':4}, {'kind':'brightness','factor':.5},
    {'kind':'brightness','factor':1.5}])
def test_normalized_detached_transform(transform):
    result=api().validate_transform(transform)
    assert result==transform and result is not transform
    if 'box' in result: assert result['box'] is not transform['box']


@pytest.mark.parametrize('transform',[
    None, [], {'kind':'other'}, {'kind':'blur','radius':True},
    {'kind':'blur','radius':float('nan')}, {'kind':'blur','radius':float('inf')},
    {'kind':'blur','radius':-1}, {'kind':'blur','radius':4.1},
    {'kind':'brightness','factor':.4}, {'kind':'brightness','factor':1.6},
    {'kind':'brightness','factor':False}, {'kind':'blur','radius':1,'extra':1},
    {'kind':'crop','box':[0,0,0,1]}, {'kind':'crop','box':[-.1,0,1,1]},
    {'kind':'crop','box':[0,0,1,2]}, {'kind':'crop','box':[False,0,1,1]},
    {'kind':'crop','box':[0,0,float('nan'),1]}, {'kind':'crop','box':[0,1]},
    {'kind':'crop','box':(0,0,1,1)}, {'kind':'blur'}])
def test_closed_transform_refusals(transform):
    with pytest.raises(ValueError): api().validate_transform(transform)


def test_preview_full_identity_separate_from_stripped_thumbnail():
    m=api();data=encoded((1200,800),6);transform={'kind':'crop','box':[0,0,.75,.75]}
    out=m.preview_transform(data,transform=transform)
    assert out==m.preview_transform(data,transform=transform)
    with Image.open(io.BytesIO(data)) as image:
        selected=ImageOps.exif_transpose(image).convert('RGB').crop((0,0,600,900))
    assert out['view']['width']==600 and out['view']['height']==900
    assert out['view']['pixel_sha256']==hashlib.sha256(selected.tobytes()).hexdigest()
    raw=base64.b64decode(out['image_base64'])
    assert len(raw)<=256*1024 and out['mime']=='image/jpeg'
    with Image.open(io.BytesIO(raw)) as thumb:
        assert max(thumb.size)<=512 and not thumb.getexif()
        assert [out['preview']['width'],out['preview']['height']]==list(thumb.size)
    assert out['preview']['encoded_sha256']==hashlib.sha256(raw).hexdigest()
    assert out['view']['encoded_sha256']!=out['preview']['encoded_sha256']


@pytest.mark.parametrize('data',[b'',b'bad',b'x'*(8*2**20+1)],ids=['empty','malformed','oversized'])
def test_preview_rejects_invalid_bytes(data):
    with pytest.raises(ValueError): api().preview_transform(data,transform={'kind':'blur','radius':1})


@pytest.fixture
def runtime(monkeypatch,tmp_path):
    m=api();state=SimpleNamespace(calls=[],entries=0,exits=0,mismatch=False,invalid=False)
    def decode(model,data):
        with Image.open(io.BytesIO(data)) as image:
            if model=='compact' and min(image.size)<32: raise ValueError('minimum32')
            return ImageOps.exif_transpose(image).convert('RGB')
    class Session:
        def __init__(self,model,**kwargs):
            self.model=model;self._scope=SimpleNamespace(backends=lambda:SimpleNamespace(decode_input=decode))
        def __enter__(self):state.entries+=1;return self
        def __exit__(self,*args):state.exits+=1
        def predict(self,data):
            from leaflab.inference.contracts import LABELS, invalid_result, success_result
            state.calls.append(data)
            if state.invalid and len(state.calls)==2: return invalid_result(self.model,data)
            scores=[.8,.1,.1] if len(state.calls)==1 else [.1,.8,.1]
            return success_result(self.model,data,dict(labels=list(LABELS),probabilities=scores,
                predicted_label=LABELS[scores.index(max(scores))]),
                dict(model=self.model,checkpoint='changed' if state.mismatch and len(state.calls)==2 else 'same'))
    monkeypatch.setattr(m,'PredictionSession',Session)
    return m,state,tmp_path


@pytest.mark.parametrize('model',['compact','dino'])
@pytest.mark.parametrize('transform',[{'kind':'crop','box':[0,0,.75,.75]},
    {'kind':'blur','radius':2}, {'kind':'brightness','factor':.7}])
def test_pair_single_session_exact_original_lossless_transform(runtime,model,transform):
    m,state,root=runtime;data=encoded(orientation=6)
    out=m.analyze_pair(data,model=model,legacy_root=root,transform=transform)
    assert state.entries==state.exits==1 and len(state.calls)==2 and state.calls[0]==data
    with Image.open(io.BytesIO(data)) as image: original=ImageOps.exif_transpose(image).convert('RGB')
    if transform['kind']=='crop': expected=original.crop((0,0,48,60))
    elif transform['kind']=='blur': expected=original.filter(ImageFilter.GaussianBlur(2))
    else: expected=ImageEnhance.Brightness(original).enhance(.7)
    with Image.open(io.BytesIO(state.calls[1])) as image:
        assert image.format=='PNG' and image.tobytes()==expected.tobytes() and not image.getexif()
    assert out['changed'] is True and out['schema_version']==1
    assert out['original']['view']['encoded_sha256']==out['input_sha256']==hashlib.sha256(data).hexdigest()
    assert out['transformed']['view']['encoded_sha256']==out['transformed']['prediction']['image_sha256']
    assert out['transformed']['view']['pixel_sha256']==hashlib.sha256(expected.tobytes()).hexdigest()
    assert out['transformed']['prediction']['probabilities']==[.1,.8,.1]
    assert out['transformed']['view']==m.preview_transform(data,transform=transform)['view']


def test_pair_identity_mismatch_refused(runtime):
    from leaflab.inference.contracts import OutputError
    m,state,root=runtime;state.mismatch=True
    with pytest.raises(OutputError,match='identity'):
        m.analyze_pair(encoded(),model='dino',legacy_root=root,transform={'kind':'blur','radius':0})
    assert state.exits==1 and len(state.calls)==2


def test_invalid_prediction_is_not_stability(runtime):
    m,state,root=runtime;state.invalid=True
    out=m.analyze_pair(encoded(),model='dino',legacy_root=root,transform={'kind':'blur','radius':0})
    assert out['changed'] is None and out['transformed']['prediction']['status']=='invalid_image'


def test_unchanged_label_is_false_not_null(runtime,monkeypatch):
    from leaflab.inference.contracts import LABELS, success_result
    m,state,root=runtime
    def predict(session,data):
        state.calls.append(data)
        return success_result(session.model,data,dict(labels=list(LABELS),
            probabilities=[.8,.1,.1],predicted_label=LABELS[0]),dict(model=session.model))
    monkeypatch.setattr(m.PredictionSession,'predict',predict)
    out=m.analyze_pair(encoded(),model='compact',legacy_root=root,transform={'kind':'brightness','factor':1})
    assert out['changed'] is False and len(state.calls)==2
    assert out['original']['view']['pixel_sha256']==out['transformed']['view']['pixel_sha256']


def test_invalid_request_does_not_enter_session(runtime):
    m,state,root=runtime
    with pytest.raises(ValueError):
        m.analyze_pair(encoded(),model='dino',legacy_root=root,transform={'kind':'blur','radius':True})
    with pytest.raises(Exception):
        m.analyze_pair(encoded(),model='unknown',legacy_root=root,transform={'kind':'blur','radius':1})
    assert state.entries==0 and not state.calls


def test_runtime_failure_closes_session_without_retry(runtime,monkeypatch):
    m,state,root=runtime
    def fail(session,data):
        state.calls.append(data)
        raise RuntimeError('fake backend failure')
    monkeypatch.setattr(m.PredictionSession,'predict',fail)
    with pytest.raises(RuntimeError,match='fake backend failure'):
        m.analyze_pair(encoded(),model='dino',legacy_root=root,transform={'kind':'blur','radius':1})
    assert len(state.calls)==1 and state.exits==1


def test_crop_backend_bounds_before_either_prediction(runtime):
    m,state,root=runtime
    with pytest.raises(ValueError):
        m.analyze_pair(encoded(),model='compact',legacy_root=root,transform={'kind':'crop','box':[0,0,.1,.1]})
    assert not state.calls and state.exits==1


def test_small_dino_not_given_compact_boundary(runtime):
    m,state,root=runtime
    out=m.analyze_pair(encoded((16,16)),model='dino',legacy_root=root,transform={'kind':'crop','box':[0,0,.5,.5]})
    assert out['transformed']['view']['width']==8 and len(state.calls)==2


def test_preview_and_import_never_load_ml():
    code="""import sys, io
from leaflab.evidence.robustness import preview_transform
assert not {'torch','PIL','experiments'} & set(sys.modules)
from PIL import Image
b=io.BytesIO();Image.new('RGB',(40,40)).save(b,format='PNG')
preview_transform(b.getvalue(),transform={'kind':'brightness','factor':1})
assert not {'torch','experiments'} & set(sys.modules)
"""
    result=subprocess.run([sys.executable,'-B','-c',code],capture_output=True,text=True)
    assert result.returncode==0,result.stderr
