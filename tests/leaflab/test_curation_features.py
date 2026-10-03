"""Generated images and fake heavy boundaries; no real models or source pixels."""
from copy import deepcopy
import hashlib
import io
import threading
from types import SimpleNamespace

import pytest
from PIL import Image, ImageOps

from leaflab.curation.features import FeatureSession, FeatureCancelled, encode_collection, feature_identity
from leaflab.curation.contracts import CurationError


def png():
    im = Image.new('RGB', (2,1)); im.putdata([(255,0,0),(0,0,255)])
    b = io.BytesIO(); im.save(b,format='PNG'); return b.getvalue()


class Tensor:
    device = SimpleNamespace(type='cpu')
    dtype = 'fp32'
    def __init__(self, rows): self.rows=rows
    def unsqueeze(self,dim): return self
    def to(self,*args,**kwargs): return self
    def detach(self): return self
    def cpu(self): return self
    def float(self): return self
    def tolist(self): return deepcopy(self.rows)


@pytest.fixture
def native(monkeypatch,tmp_path):
    import leaflab.curation.features as m
    state = SimpleNamespace(loads=[],releases=[],pixels=[],forwards=0,head_calls=0,
                            active=0,fail=False,bad=None,changed=False)
    class Guard:
        def __enter__(self): state.active += 1
        def __exit__(self,*a): state.active -= 1
    torch = SimpleNamespace(float32='fp32',__version__='fake-torch',inference_mode=Guard,
                            isfinite=lambda p:SimpleNamespace(all=lambda:True))
    def decode(data):
        with Image.open(io.BytesIO(data)) as image: return ImageOps.exif_transpose(image).convert('RGB')
    def preprocess(image):
        state.pixels.append([image.getpixel((x,y)) for y in range(image.height) for x in range(image.width)])
        return image
    def load(root,role):
        state.loads.append(role)
        dims=512 if role=='vlm' else 384
        def forward(image):
            assert state.active==1
            state.forwards += 1
            if state.fail: raise RuntimeError('private native path/token')
            rows = [list(encoder.weights)+[0.]*(dims-2)]
            if state.bad=='zero': rows=[[0.]*dims]
            if state.bad=='nan': rows[0][0]=float('nan')
            if state.bad=='dimension': rows[0].pop()
            if state.bad=='batch': rows.append(list(rows[0]))
            result=Tensor(rows)
            if state.bad=='device': result.device=SimpleNamespace(type='cuda')
            if state.bad=='dtype': result.dtype='bf16'
            return result
        encoder=SimpleNamespace(embed_dim=dims,visual=SimpleNamespace(output_dim=dims),
                                weights=[3.,4.],
                                parameters=lambda:[SimpleNamespace(device=SimpleNamespace(type='cpu'),dtype='fp32')],
                                training=False,encode_image=forward,
                                forward_features=lambda image:{'x_norm_clstoken':forward(image)})
        state.encoder=encoder; state.torch=torch
        def check():
            if state.changed: raise RuntimeError('changed loaded identity')
        return dict(model=encoder,torch=torch,decoder=decode,preprocess=preprocess,
                    native_identity=dict(checkpoint_sha256=m.PINS[role]),
                    preprocessing=m._preprocessing(role),
                    producer=dict(fake='generated'),check=check,
                    close=lambda:state.releases.append(role),
                    text=(lambda text:[1.]+[0.]*(dims-1)) if role=='vlm' else None)
    monkeypatch.setattr(m,'_load_native',load)
    return m,state,tmp_path


@pytest.mark.parametrize('role', ['vlm','specialist','initialization'])
def test_lazy_constructor_owner_normalization_reflection_order_and_release(native,role):
    m,s,root=native; session=FeatureSession(root,role)
    assert s.loads==[]
    with session:
        assert s.loads==[role]
        original=session.encode_image(png())
        reflected=session.encode_image(png(),reflected=True)
        assert original[:2]==pytest.approx([.6,.8]) and original==reflected
        assert len(original)==(512 if role=='vlm' else 384)
        assert s.pixels==[[(255,0,0),(0,0,255)],[(0,0,255),(255,0,0)]]
        assert s.active==0 and s.head_calls==0
        identity=session.identity(); assert set(identity)=={'encoder_id','checkpoint_sha256','preprocessing_id','dimensions'}
        identity['dimensions']=9; assert session.identity()['dimensions']!=9
        provenance=session.provenance(); assert provenance['role']==role
        assert provenance['runtime']['device']=='cpu' and provenance['runtime']['dtype']=='float32'
    assert s.releases==[role]
    session.close()
    with pytest.raises(CurationError): session.identity()
    with pytest.raises(CurationError): session.__enter__()


def test_initialization_distinct_identity_and_same_preprocess(native):
    m,s,root=native
    with FeatureSession(root,'specialist') as a: adapted=a.identity()
    with FeatureSession(root,'initialization') as b: initial=b.identity()
    assert adapted['checkpoint_sha256']!=initial['checkpoint_sha256']
    for key in ('encoder_id','dimensions','preprocessing_id'): assert adapted[key]==initial[key]


def test_text_vlm_only(native):
    m,s,root=native
    with FeatureSession(root,'vlm') as a: assert a.encode_text('green leaf')[0]==1.
    with FeatureSession(root,'specialist') as b:
        with pytest.raises(CurationError): b.encode_text('green leaf')


def test_single_serial_session_and_owner_thread_process(native,monkeypatch):
    m,s,root=native
    with FeatureSession(root,'vlm') as a:
        with pytest.raises(CurationError): FeatureSession(root,'specialist').__enter__()
        errors=[]
        def other():
            try: a.encode_image(png())
            except CurationError: errors.append('owner refused')
        t=threading.Thread(target=other); t.start(); t.join(); assert errors==['owner refused']
        actual=m.os.getpid(); monkeypatch.setattr(m.os,'getpid',lambda:actual+1)
        with pytest.raises(CurationError): a.encode_image(png())
        monkeypatch.setattr(m.os,'getpid',lambda:actual)
        assert s.forwards==0
    with FeatureSession(root,'specialist'): pass


@pytest.mark.parametrize('bad',['zero','nan','dimension','batch','device','dtype'])
def test_invalid_native_output_closes_and_never_substitutes_head(native,bad):
    m,s,root=native; s.bad=bad
    with FeatureSession(root,'specialist') as a:
        with pytest.raises(CurationError): a.encode_image(png())
        assert s.releases==['specialist'] and s.head_calls==0
    s.bad=None
    with FeatureSession(root,'initialization'): pass


def test_native_error_sanitized_and_loaded_identity_changed(native):
    m,s,root=native; s.fail=True
    with FeatureSession(root,'vlm') as a:
        with pytest.raises(CurationError) as exc: a.encode_image(png())
        assert 'private' not in str(exc.value)
    s.fail=False; s.changed=False
    with FeatureSession(root,'specialist') as a:
        s.changed=True
        with pytest.raises(CurationError): a.encode_image(png())
    assert s.forwards==1


def test_pre_cancel_no_load_and_during_cancel_release(native):
    m,s,root=native
    with pytest.raises(FeatureCancelled):
        with FeatureSession(root,'vlm',cancellation=lambda:True): pass
    assert s.loads==[]
    cancel=[False]
    with FeatureSession(root,'specialist',cancellation=lambda:cancel[0]) as a:
        cancel[0]=True
        with pytest.raises(FeatureCancelled): a.encode_image(png())
    assert s.forwards==0 and s.releases==['specialist']


@pytest.mark.parametrize('bad',['vlm2',None,True])
def test_bad_role_no_load(native,bad):
    m,s,root=native
    with pytest.raises(CurationError): FeatureSession(root,bad)
    assert s.loads==[]


def test_bad_reflection_flag_no_forward(native):
    m,s,root=native
    with FeatureSession(root,'vlm') as a:
        with pytest.raises(CurationError): a.encode_image(png(),reflected='true')
        assert s.forwards==0


def test_extraction_sha_member_binding_complete_once_nonmutation(native):
    m,s,root=native; data=png(); sha=hashlib.sha256(data).hexdigest()
    rows=[dict(item_id='a',image_sha256=sha,group_id='g')]; before=deepcopy(rows); published=[]
    with FeatureSession(root,'vlm') as a:
        out=encode_collection(lambda item:data,rows,encoder_id='vlm',session=a,output=published.append)
        assert out['features']['identity']==a.identity()
    assert out['image_forwards']==2 and out['views']==['original','reflected']
    assert out['features']['original']['a']==out['features']['reflected']['a']
    assert len(published)==1 and published[0]==out and rows==before
    published[0]['features']['original']['a'][0]=0.
    assert out['features']['original']['a'][0]==.6


def test_extraction_bad_hash_cancellation_no_publication(native):
    m,s,root=native; published=[]; rows=[dict(item_id='a',image_sha256='a'*64,group_id=None)]
    with FeatureSession(root,'vlm') as a:
        with pytest.raises(CurationError):
            encode_collection(lambda item:png(),rows,encoder_id='vlm',session=a,output=published.append)
    assert published==[] and s.forwards==0
    with FeatureSession(root,'vlm') as a:
        with pytest.raises(FeatureCancelled):
            encode_collection(lambda item:pytest.fail('read after cancel'),rows,encoder_id='vlm',session=a,
                              output=published.append,cancellation=lambda:True)
    assert published==[]


def test_extraction_partial_failure_never_publishes(native):
    m,s,root=native; data=png(); sha=hashlib.sha256(data).hexdigest(); published=[]
    rows=[dict(item_id=k,image_sha256=sha,group_id=None) for k in ('a','b')]
    def read(item):
        if item=='b': raise OSError('private missing image')
        return data
    with FeatureSession(root,'vlm') as a:
        with pytest.raises(CurationError): encode_collection(read,rows,encoder_id='vlm',session=a,output=published.append)
    assert published==[] and s.forwards==2


def test_generated_classifier_head_parity_before_after_features(native):
    m,s,root=native; head_weights=[2.,-1.]
    with FeatureSession(root,'specialist') as a:
        def original_classifier():
            s.head_calls += 1
            with s.torch.inference_mode():
                row=s.encoder.forward_features(None)['x_norm_clstoken'].tolist()[0]
            return [row[0]*head_weights[0],row[1]*head_weights[1],row[0]+row[1]]
        before=original_classifier(); encoder_weights=deepcopy(s.encoder.weights)
        assert a.encode_image(png())[:2]==[.6,.8]
        assert s.head_calls==1 and s.encoder.weights==encoder_weights
        assert original_classifier()==before and head_weights==[2.,-1.]
        assert s.head_calls==2


def test_model_free_expected_identity_does_not_load_assets(native):
    m,s,root=native
    expected=feature_identity(root,'specialist')
    assert s.loads==[] and s.forwards==0
    with FeatureSession(root,'specialist') as a: assert a.identity()==expected
    assert feature_identity(root,'initialization')['checkpoint_sha256']!=expected['checkpoint_sha256']


def test_loader_failure_releases_serial_slot(native,monkeypatch):
    m,s,root=native; original=m._load_native
    def fail(*args): raise RuntimeError('private native asset path')
    monkeypatch.setattr(m,'_load_native',fail)
    with pytest.raises(CurationError) as exc:
        with FeatureSession(root,'vlm'): pass
    assert 'private' not in str(exc.value)
    monkeypatch.setattr(m,'_load_native',original)
    with FeatureSession(root,'vlm'): pass


def test_wrong_loaded_pin_and_preprocessing_refuse_before_forward(native,monkeypatch):
    m,s,root=native; original=m._load_native
    def wrong(root,role):
        value=original(root,role); value['native_identity']['checkpoint_sha256']='0'*64; return value
    monkeypatch.setattr(m,'_load_native',wrong)
    with pytest.raises(CurationError):
        with FeatureSession(root,'specialist'): pass
    def wrong_preprocess(root,role):
        value=original(root,role); value['preprocessing']['mean']=[0.,0.,0.]; return value
    monkeypatch.setattr(m,'_load_native',wrong_preprocess)
    with pytest.raises(CurationError):
        with FeatureSession(root,'initialization'): pass
    assert s.forwards==0 and s.releases==['specialist','initialization']


def test_orientation_then_reflection_then_preprocessing(native):
    m,s,root=native
    im=Image.new('RGB',(2,1)); im.putdata([(255,0,0),(0,0,255)])
    exif=Image.Exif(); exif[274]=2
    b=io.BytesIO(); im.save(b,format='PNG',exif=exif)
    with FeatureSession(root,'specialist') as a:
        a.encode_image(b.getvalue()); a.encode_image(b.getvalue(),reflected=True)
    assert s.pixels==[[(0,0,255),(255,0,0)],[(255,0,0),(0,0,255)]]


def test_cancel_between_views_has_no_complete_output(native):
    m,s,root=native; data=png(); rows=[dict(item_id='a',image_sha256=hashlib.sha256(data).hexdigest(),group_id=None)]
    published=[]
    with FeatureSession(root,'vlm') as a:
        with pytest.raises(FeatureCancelled):
            encode_collection(lambda _:data,rows,encoder_id='vlm',session=a,
                              output=published.append,cancellation=lambda:s.forwards==1)
        assert s.releases==['vlm']
    assert s.forwards==1 and published==[]


@pytest.mark.parametrize('views',[('reflected',),('reflected','original'),('original','original'),['original']])
def test_extraction_view_order_refuses_before_reader(native,views):
    m,s,root=native
    with FeatureSession(root,'vlm') as a:
        with pytest.raises(CurationError): encode_collection(lambda _:pytest.fail('unexpected read'),[],
                                                            encoder_id='vlm',session=a,views=views)


@pytest.mark.parametrize('role',['specialist','initialization'])
def test_admitted_dino_loader_seam_and_thread_restoration(monkeypatch,tmp_path,role):
    import leaflab.curation.features as m
    import leaflab.models.legacy as legacy
    events=[]; state=SimpleNamespace(threads=7)
    encoder=SimpleNamespace(embed_dim=384)
    classify=lambda data:'unchanged original classifier'
    backend=SimpleNamespace(core=SimpleNamespace(_model=SimpleNamespace(encoder=encoder)),predict_bytes=classify)
    class Scope:
        def __init__(self,root): assert root==tmp_path
        def __enter__(self): events.append('scope-enter'); return self
        def __exit__(self,*args): events.append('scope-close')
        def check(self): events.append('source-check')
        def producer(self): return {'original.py':'a'*64}
        def backends(self):
            def create(name,root):
                assert name=='dino' and root==tmp_path; events.append('accepted-backend'); return backend
            return SimpleNamespace(create_backend=create)
    monkeypatch.setattr(legacy,'LegacyScope',Scope)
    monkeypatch.setattr(legacy,'backend_identity',lambda name,b:'{"checkpoint_sha256":"'+m.PINS['specialist']+'"}')
    torch=SimpleNamespace(get_num_threads=lambda:state.threads,
                          set_num_threads=lambda n:setattr(state,'threads',n))
    runtime=SimpleNamespace(PREPROCESS_IDENTITY=m._preprocessing(role),decode_image=lambda data:data,preprocess=lambda im:im)
    def initial(path):
        assert path==tmp_path/'outputs/leaf_refinement/assets/dinov2_vits14/admission.json'
        events.append('accepted-initialization')
        return encoder,dict(architecture='dinov2_vits14',weights_sha256=m.PINS['initialization'])
    original=m.importlib.import_module
    def modules(name):
        return {'torch':torch,'experiments.leaf_refinement.runtime':runtime,
                'experiments.leaf_refinement.assets':SimpleNamespace(load_encoder=initial)}.get(name) or original(name)
    monkeypatch.setattr(m.importlib,'import_module',modules)
    n=m._load_native(tmp_path,role)
    assert n['model'] is encoder and state.threads==2
    assert ('accepted-backend' if role=='specialist' else 'accepted-initialization') in events
    if role=='specialist': assert n['classifier'] is classify
    else: assert n['classifier'] is None
    n['check'](); n['close']()
    assert state.threads==7 and events[-1]=='scope-close'


def test_admitted_openclip_seam_reuses_session_and_preprocess(monkeypatch,tmp_path):
    import leaflab.curation.features as m
    import leaflab.assistant.retrieval as original
    events=[]; preprocess=m._preprocessing('vlm')
    cfg={k:preprocess[k] for k in ('mode','mean','std','interpolation','resize_mode','fill_color')}; cfg['size']=224
    class Accepted:
        def __init__(self,root): assert root==tmp_path; self._model='accepted-model'; self._torch=SimpleNamespace(float32='fp32')
        def __enter__(self): events.append('accepted-enter'); return self
        def close(self): events.append('accepted-close')
        def _check(self): pass
        def _preprocess(self,image): events.append('native-preprocess'); return Tensor([])
        def encode_text(self,text): return ['accepted-text']
        def encode_image(self,data): return ['accepted-original']
        def identity(self): return dict(checkpoint_sha256=m.PINS['vlm'],preprocessing=dict(native=cfg),producer={})
    monkeypatch.setattr(original,'RetrievalSession',Accepted)
    n=m._load_native(tmp_path,'vlm')
    assert n['model']=='accepted-model' and n['accepted_encode_image'](b'fake')==['accepted-original']
    n['preprocess'](None); n['close']()
    assert events==['accepted-enter','native-preprocess','accepted-close']
