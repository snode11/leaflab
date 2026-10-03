"""Generated images and fake runtime seams only; never admitted model loads."""
import hashlib
import importlib
import io
import json
import subprocess
import sys
from types import SimpleNamespace

import pytest
from PIL import Image, ImageOps


def api():
    try:
        return importlib.import_module('leaflab.evidence.lens')
    except ModuleNotFoundError as exc:
        pytest.fail(f'Evidence Lens adapter absent: {exc}')


def image_bytes(orientation=None):
    image=Image.new('RGB',(80,64),'green')
    for x in range(40):
        for y in range(32): image.putpixel((x,y),(190,30,40))
    stream=io.BytesIO()
    if orientation:
        exif=Image.Exif();exif[274]=orientation
        image.save(stream,format='JPEG',exif=exif)
    else: image.save(stream,format='PNG')
    return stream.getvalue()


@pytest.fixture
def runtime(monkeypatch,tmp_path):
    m=api(); calls=[]
    def decode(model,data):
        with Image.open(io.BytesIO(data)) as image:
            if model=='compact' and min(image.size)<32:
                raise ValueError('Compact requires at least32pixels.')
            return ImageOps.exif_transpose(image).convert('RGB')
    class Scope:
        root=tmp_path
        def backends(self): return SimpleNamespace(decode_input=decode)
        def check(self): pass
    class Session:
        def __init__(self,model,**kwargs): self.model=model;self._scope=Scope()
        def __enter__(self): return self
        def __exit__(self,*args): pass
        def predict(self,data):
            from leaflab.inference.contracts import success_result
            calls.append((self.model,data))
            return success_result(self.model,data,dict(labels=list(m.LABELS),probabilities=[.2,.7,.1],predicted_label='late_blight'),
                dict(model=self.model,backend={'checkpoint_sha256':'a'*64,'preprocess_identity':{'unchanged':True}}))
    monkeypatch.setattr(m,'PredictionSession',Session)
    monkeypatch.setattr(m,'_reference_result',lambda *a,**k:dict(status='available',identity={'bank':'generated'},cards=[],limitations=[]))
    return m,tmp_path,calls


@pytest.mark.parametrize('model',['compact','dino'])
def test_original_exact_input_and_one_classifier_call_no_fusion(runtime,model):
    m,root,calls=runtime;data=image_bytes()
    out=m.analyze_image(data,model=model,legacy_root=root)
    assert calls==[(model,data)]
    assert out['prediction']['probabilities']==[.2,.7,.1]
    assert out['input_sha256']==hashlib.sha256(data).hexdigest()
    assert out['view']['kind']=='original' and out['view']['pixel_box']==[0,0,80,64]
    assert out['view']['encoded_sha256']==out['prediction']['image_sha256']==out['input_sha256']
    assert out['references']['status']=='available'


@pytest.mark.parametrize('crop',[None,[0,0,.5,.5]])
def test_dino_keeps_its_existing_small_image_boundary(runtime,crop):
    m,root,calls=runtime
    stream=io.BytesIO();Image.new('RGB',(16,16),'green').save(stream,format='PNG')
    data=stream.getvalue()
    result=m.analyze_image(data,model='dino',legacy_root=root,crop=crop,
                           include_references=False)
    assert len(calls)==1 and result['prediction']['status']=='success'
    assert result['view']['width']==(16 if crop is None else 8)


@pytest.mark.parametrize('model',['compact','dino'])
def test_crop_same_backend_exact_oriented_pixels_and_no_original_rerun(runtime,model):
    m,root,calls=runtime;data=image_bytes(6)
    out=m.analyze_image(data,model=model,legacy_root=root,crop=[0,0,.75,.75])
    assert len(calls)==1 and calls[0][0]==model and calls[0][1]!=data
    with Image.open(io.BytesIO(data)) as source:
        expected=ImageOps.exif_transpose(source).convert('RGB').crop((0,0,48,60))
    with Image.open(io.BytesIO(calls[0][1])) as crop:
        assert crop.size==(48,60) and crop.tobytes()==expected.tobytes()
        assert not crop.getexif()
    assert out['view']['pixel_box']==[0,0,48,60]
    assert out['view']['pixel_sha256']==hashlib.sha256(expected.tobytes()).hexdigest()
    assert out['view']['encoded_sha256']==hashlib.sha256(calls[0][1]).hexdigest()
    assert out['prediction']['image_sha256']==out['view']['encoded_sha256']
    assert out['input_sha256']==hashlib.sha256(data).hexdigest()


@pytest.mark.parametrize('crop',[[0,0,0,1],[-.1,0,1,1],[0,0,1,1.1],[True,0,1,1],
    [0,0,float('nan'),1],[0,0,.01,.01],'bad',[0,0,1]])
def test_invalid_crop_refused_before_classifier(runtime,crop):
    m,root,calls=runtime
    with pytest.raises(ValueError): m.analyze_image(image_bytes(),model='compact',legacy_root=root,crop=crop)
    assert calls==[]


def test_disabled_references_and_unknown_model(runtime,monkeypatch):
    m,root,calls=runtime
    monkeypatch.setattr(m,'_reference_result',lambda *a,**k:pytest.fail('references not requested'))
    out=m.analyze_image(image_bytes(),model='dino',legacy_root=root,include_references=False)
    assert out['references']['status']=='disabled'
    with pytest.raises(Exception): m.analyze_image(image_bytes(),model='other',legacy_root=root)
    assert len(calls)==1


def test_reference_failure_preserves_classification_no_secret_details(runtime,monkeypatch):
    m,root,calls=runtime
    def fail(*a,**k): raise ValueError('/private/secret-model-path')
    monkeypatch.setattr(m,'_reference_result',fail)
    result=m.analyze_image(image_bytes(),model='compact',legacy_root=root)
    assert result['references']['status']=='unavailable'
    assert result['prediction']['probabilities']==[.2,.7,.1]
    assert 'secret-model' not in json.dumps(result)


def test_all_identity_content_and_group_exclusions():
    m=api();sha='a'*64
    rows={key:dict(image_id=key,group_id=group,image_sha256=content) for key,group,content in [
        ('query','g1','b'*64),('samegroup','g1','c'*64),('samecontent','g2',sha),
        ('contentgroup','g2','d'*64),('cropcontent','g3','e'*64),('cropgroup','g3','f'*64),
        ('explicitgroup','g4','1'*64),('safe','g5','2'*64)]}
    cards=[dict(image_id=key,group_id=row['group_id'],content_sha256=row['image_sha256'],source='plantseg',
        label='early_blight',split='train',similarity=.5,bank_sha256='9'*64) for key,row in rows.items()]
    class Bank:
        def query(self,*a,**k):return cards
    out=m._cards(Bank(),rows,[1.]*768,'late_blight',input_sha256=sha,selected_sha256='e'*64,
                 query_image_id='query',query_group='g4')
    assert [row['image_id'] for row in out]==['safe']
    assert not any('path' in key for row in out for key in row)


def test_reference_resolver_admitted_id_and_sha_only(tmp_path,monkeypatch):
    m=api();data=image_bytes();path=tmp_path/'original.png';path.write_bytes(data)
    class Scope:
        def __init__(self,root):pass
        def __enter__(self):return self
        def __exit__(self,*a):pass
        def check(self):pass
    monkeypatch.setattr(m,'LegacyScope',Scope)
    monkeypatch.setattr(m,'_reference_assets',lambda root:dict(records={'safe':dict(image_id='safe',image_path='original.png',image_sha256=hashlib.sha256(data).hexdigest())},image_root=tmp_path))
    monkeypatch.setattr(m,'_read_reference',lambda row,root:(root/row['image_path']).read_bytes())
    assert m.resolve_reference('safe',legacy_root=tmp_path)==data
    for key in ('../original.png','/etc/passwd','foreign'):
        with pytest.raises(ValueError):m.resolve_reference(key,legacy_root=tmp_path)
    path.write_bytes(b'tampered')
    with pytest.raises(ValueError):m.resolve_reference('safe',legacy_root=tmp_path)


def test_import_is_ml_lazy():
    out=subprocess.run([sys.executable,'-B','-c',"import sys; import leaflab.evidence.lens; assert not {'torch','PIL','experiments'} & set(sys.modules)"],capture_output=True,text=True)
    assert out.returncode==0,out.stderr


def test_crop_keeps_original_references_no_new_retrieval(runtime,monkeypatch):
    m,root,calls=runtime
    monkeypatch.setattr(m,'_reference_result',lambda *a,**k:pytest.fail('crop retrieval is not authorized'))
    result=m.analyze_image(image_bytes(),model='compact',legacy_root=root,crop=[0,0,.5,1])
    assert result['references']['status']=='reuse_original'
    assert result['references']['cards']==[] and result['references']['identity'] is None
    assert len(calls)==1


def test_reference_only_reuses_prediction_without_classifier(runtime):
    m,root,calls=runtime;data=image_bytes()
    original=m.analyze_image(data,model='dino',legacy_root=root,include_references=False)
    calls.clear()
    result=m.references_for_image(data,original['prediction'],legacy_root=root)
    assert result['status']=='available' and calls==[]
    with pytest.raises(ValueError): m.references_for_image(image_bytes(6),original['prediction'],legacy_root=root)


def test_original_source_query_uses_existing_features_without_encoder_load(monkeypatch,tmp_path):
    m=api();data=image_bytes();sha=hashlib.sha256(data).hexdigest()
    class Bank:
        identity={'recipe':'generated'};digest='b'*64
        def query(self,features,*args,**kwargs):
            assert features==[1.]*768
            return []
    monkeypatch.setattr(m,'_reference_assets',lambda root:dict(bank=Bank(),records={'self':dict(image_sha256=sha,group_id='g')},embeddings={'self':[1.]*768}))
    monkeypatch.setattr(m.importlib,'import_module',lambda *args:pytest.fail('cached query must not import/load encoder'))
    result=m._reference_result(None,legacy_root=tmp_path,predicted_label='late_blight',
        input_sha256=sha,selected_sha256=sha,is_original=True,query_image_id='self',query_group='g')
    assert result['identity']['query_feature_source']=='admitted_original_source_cache'
