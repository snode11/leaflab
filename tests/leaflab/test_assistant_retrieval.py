"""Real ranking/admission logic with generated assets and a fake ML boundary."""
import hashlib
import importlib
import io
import json
import math
import subprocess
import sys
from collections import OrderedDict
from types import SimpleNamespace

import pytest
from PIL import Image


def api():
    try: return importlib.import_module('leaflab.assistant.retrieval')
    except ModuleNotFoundError: pytest.fail('Retrieval adapter absent')


def row(item,vector,group=None,sha='a'*64):
    return dict(item_id=item,image_sha256=sha,group_id=group,vector=vector)


def test_cosine_ties_signed_order_exclusions_no_mutation():
    m=api();entries=[row('z',[1.,0.],'g1'),row('a',[1.,0.],'g2','b'*64),
                     row('n',[-1.,0.],'g3','c'*64),row('x',[0.,1.],'g4','d'*64)]
    original=json.dumps(entries)
    result=m.rank_matches(entries,[1.,0.])
    assert [r['item_id'] for r in result]==['a','z','x','n']
    assert [r['similarity'] for r in result]==[1.,1.,0.,-1.]
    assert [r['rank'] for r in result]==[1,2,3,4]
    assert all(set(r)=={'item_id','image_sha256','group_id','rank','similarity'} for r in result)
    assert json.dumps(entries)==original
    assert [r['item_id'] for r in m.rank_matches(entries,[1.,0.],exclude_ids=['z'],
        exclude_hashes=['b'*64],exclude_groups=['g4'])]==['n']
    assert m.rank_matches(entries,[1.,0.],limit=1)[0]['item_id']=='a'
    assert m.rank_matches([],[1.,0.])==[]


@pytest.mark.parametrize('vector',[[0.,0.],[2.,0.],[float('nan'),0.],[float('inf'),0.],
    [True,0.],[],[1.]*513,'bad'])
def test_invalid_query_vectors(vector):
    with pytest.raises(ValueError): api().rank_matches([],vector)


@pytest.mark.parametrize('entries',[[row('a',[1.,0.]),row('a',[0.,1.])],
    [row('a',[1.])],[row('a',[2.,0.])],[row('a',[1.,0.],sha='bad')],
    [dict(row('a',[1.,0.]),path='/private/file')]])
def test_invalid_entries_not_silently_ranked(entries):
    with pytest.raises(ValueError): api().rank_matches(entries,[1.,0.])


@pytest.mark.parametrize('limit',[True,0,-1,101,'20'])
def test_invalid_limits(limit):
    with pytest.raises(ValueError):api().rank_matches([],[1.,0.],limit=limit)


def test_descriptor_checkpoint_admission_and_changed_pin(tmp_path):
    a=importlib.import_module('leaflab.assistant.retrieval_assets')
    p=tmp_path/'weights.bin';data=b'generated-checkpoint';p.write_bytes(data)
    sha=hashlib.sha256(data).hexdigest()
    with a.verified_checkpoint(p,sha,len(data)) as stream:
        assert stream.read()==data
    with pytest.raises(Exception):
        with a.verified_checkpoint(p,'0'*64,len(data)):pytest.fail('wrong pin admitted')
    link=tmp_path/'link.bin';link.symlink_to(p)
    with pytest.raises(Exception):
        with a.verified_checkpoint(link,sha,len(data)):pytest.fail('symlink admitted')
    with pytest.raises(Exception):
        with a.verified_checkpoint(p,sha,len(data)) as stream:p.write_bytes(b'changed')


class Tensor:
    def __init__(self,values):self.values=values
    def unsqueeze(self,dim):return self
    def to(self,*args,**kwargs):return self
    def float(self):return self
    def detach(self):return self
    def cpu(self):return self
    def tolist(self):return self.values


@pytest.fixture
def runtime(tmp_path,monkeypatch):
    m=api();a=importlib.import_module('leaflab.assistant.retrieval_assets')
    data=b'generated-checkpoint';p=tmp_path/'weights.bin';p.write_bytes(data)
    state=SimpleNamespace(threads=7,loads=0,strict=None,encodes=[],bad_vector=False,
                          fatal=False,creates=[],active_context=0)
    asset=dict(checkpoint=p,checkpoint_sha256=hashlib.sha256(data).hexdigest(),
        checkpoint_bytes=len(data),config_sha256='b'*64,bpe_sha256='c'*64)
    monkeypatch.setattr(a,'admit_assets',lambda root:asset)
    class Guard:
        def __enter__(self):state.active_context+=1
        def __exit__(self,*args):state.active_context-=1
    def load(stream,**kwargs):
        assert kwargs==dict(map_location='cpu',weights_only=True)
        assert stream.read()==data;state.loads+=1
        return {'weight':'generated'}
    torch=SimpleNamespace(__version__='generated',float32='fp32',
        get_num_threads=lambda:state.threads,set_num_threads=lambda n:setattr(state,'threads',n),
        load=load,inference_mode=Guard)
    class Model:
        visual=SimpleNamespace(preprocess_cfg={'size':224,'mode':'RGB',
            'mean':(.48145466,.4578275,.40821073),'std':(.26862954,.26130258,.27577711),
            'interpolation':'bicubic','resize_mode':'shortest','fill_color':0})
        def load_state_dict(self,weights,strict):
            state.strict=strict
            assert weights=={'weight':'generated'}
        def eval(self):return self
        def _encode(self,kind,tensor):
            assert state.active_context==1 and state.threads==2
            state.encodes.append(kind)
            if state.fatal:raise RuntimeError('fake private error')
            return Tensor([[0.]*512 if state.bad_vector else [2.]+[0.]*511])
        def encode_text(self,tokens):return self._encode('text',tokens)
        def encode_image(self,pixels):return self._encode('image',pixels)
    model=Model()
    def create(name,**kwargs):
        state.creates.append((name,kwargs))
        return model,None,lambda image:Tensor(image.size)
    class Tokenizer:
        context_length=77
        def encode(self,text):return list(range(len(text.split())))
        def __call__(self,texts):return Tensor(texts)
    clip=SimpleNamespace(__version__='generated',create_model_and_transforms=create,
                         get_tokenizer=lambda name:Tokenizer())
    monkeypatch.setattr(m,'_runtime_modules',lambda:(torch,clip))
    return m,state,tmp_path,p,model


def test_one_verified_load_shared_space_detached_identity_and_threads(runtime):
    m,state,root,p,model=runtime
    with m.RetrievalSession(root) as session:
        assert state.loads==1 and state.strict is True and state.threads==2
        assert state.creates==[('ViT-B-32',dict(pretrained=None,pretrained_image=False,
            device='cpu',precision='fp32'))]
        text=session.encode_text('green leaf')
        b=io.BytesIO();Image.new('RGB',(40,40),'green').save(b,format='PNG')
        image=session.encode_image(b.getvalue())
        assert text==image==[1.]+[0.]*511
        assert state.encodes==['text','image']
        identity=session.identity();identity['runtime']['threads']=99
        assert session.identity()['runtime']['threads']==2
        assert '/private' not in json.dumps(session.identity())
    assert state.threads==7 and state.loads==1
    with pytest.raises(Exception):session.encode_text('closed')


@pytest.mark.parametrize('text',['','   ',True,'x'*513,'word '*76])
def test_text_character_and_real_token_overflow_before_encode(runtime,text):
    m,state,root,*_=runtime
    with m.RetrievalSession(root) as session:
        with pytest.raises(ValueError):session.encode_text(text)
        assert state.encodes==[]


def test_maximum_75_payload_tokens_accepted(runtime):
    m,state,root,*_=runtime
    with m.RetrievalSession(root) as session:
        assert len(session.encode_text('x '*75))==512


@pytest.mark.parametrize('data',[b'',b'bad',b'x'*(8*2**20+1)],ids=['empty','invalid','oversized'])
def test_image_refused_before_encoder(runtime,data):
    m,state,root,*_=runtime
    with m.RetrievalSession(root) as session:
        with pytest.raises(ValueError):session.encode_image(data)
        assert state.encodes==[]


def test_bad_runtime_output_closes_and_restores_threads(runtime):
    m,state,root,*_=runtime;state.bad_vector=True
    with pytest.raises(Exception):
        with m.RetrievalSession(root) as session:session.encode_text('leaf')
    assert state.threads==7


def test_nested_session_and_reentry_refused(runtime):
    m,state,root,*_=runtime;s=m.RetrievalSession(root)
    with s:
        with pytest.raises(Exception):
            with m.RetrievalSession(root):pass
    with pytest.raises(Exception):
        with s:pass
    assert state.threads==7


def test_load_failure_restores_threads(runtime):
    m,state,root,p,model=runtime
    def fail(*args,**kwargs):raise ValueError('strict mismatch')
    model.load_state_dict=fail
    with pytest.raises(Exception):
        with m.RetrievalSession(root):pass
    assert state.threads==7


def test_changed_asset_before_session_load_refused(runtime):
    m,state,root,p,*_=runtime;p.write_bytes(b'tampered')
    with pytest.raises(Exception):
        with m.RetrievalSession(root):pass
    assert state.loads==0 and state.threads==7


def test_standard_pytorch_ordered_state_dictionary_supported(runtime):
    m,state,root,*_=runtime
    torch,_=m._runtime_modules();original=torch.load
    def load(*args,**kwargs):return OrderedDict(original(*args,**kwargs))
    torch.load=load
    with m.RetrievalSession(root) as session:
        assert len(session.encode_text('leaf'))==512
        assert session.identity()['producer']['adapter_version']=='openclip-retrieval-v1'
    assert state.strict is True and state.threads==7


@pytest.mark.parametrize('values',[[[1.,0.]],[[float('nan')]+[0.]*511],[[1.]+[0.]*511,[1.]+[0.]*511]])
def test_runtime_vector_dimension_finite_batch_checked(runtime,values):
    m,state,root,_,model=runtime
    model.encode_text=lambda tokens:Tensor(values)
    with pytest.raises(Exception):
        with m.RetrievalSession(root) as session:session.encode_text('leaf')
    assert state.threads==7


def test_changed_native_preprocess_refused(runtime):
    m,state,root,_,model=runtime
    model.visual=SimpleNamespace(preprocess_cfg=dict(model.visual.preprocess_cfg,size=448))
    with pytest.raises(Exception):
        with m.RetrievalSession(root):pass
    assert state.threads==7


def test_import_readiness_lazy_no_weight_read(tmp_path):
    code='''import sys
from pathlib import Path
from leaflab.assistant.retrieval import retrieval_readiness
assert not {'torch','open_clip','PIL'} & set(sys.modules)
r=retrieval_readiness(Path(sys.argv[1]))
assert r['available'] is False and r['runtime_verified'] is False
assert not {'torch','open_clip','PIL'} & set(sys.modules)
'''
    result=subprocess.run([sys.executable,'-B','-c',code,str(tmp_path)],capture_output=True,text=True)
    assert result.returncode==0,result.stderr


def test_present_readiness_does_not_read_asset_bytes(tmp_path,monkeypatch):
    m=api();a=importlib.import_module('leaflab.assistant.retrieval_assets')
    monkeypatch.setattr(a,'_files',lambda root:(tmp_path/'checkpoint',tmp_path/'config',tmp_path/'bpe'))
    from pathlib import Path
    monkeypatch.setattr(Path,'read_bytes',lambda path:pytest.fail('readiness must not read contents'))
    result=m.retrieval_readiness(tmp_path)
    assert result['available'] and result['verification']=='presence_only' and not result['runtime_verified']


def test_actual_config_change_refused(tmp_path,monkeypatch):
    a=importlib.import_module('leaflab.assistant.retrieval_assets')
    config=tmp_path/'config.json';bpe=tmp_path/'vocab.gz';bpe.write_bytes(b'generated-bpe')
    monkeypatch.setattr(a,'_files',lambda root:(tmp_path/'checkpoint',config,bpe))
    config.write_text(json.dumps(a.MODEL_CONFIG))
    admitted=a.admit_assets(tmp_path)
    assert admitted['bpe_sha256']==hashlib.sha256(b'generated-bpe').hexdigest()
    config.write_text(json.dumps(dict(a.MODEL_CONFIG,embed_dim=768)))
    with pytest.raises(Exception):a.admit_assets(tmp_path)


def test_foreign_thread_cannot_encode_or_close(runtime):
    import threading
    m,state,root,*_=runtime;failures=[]
    with m.RetrievalSession(root) as session:
        def use():
            for action in (lambda:session.encode_text('leaf'),session.close):
                try:action()
                except Exception:failures.append(True)
        thread=threading.Thread(target=use);thread.start();thread.join()
        assert failures==[True,True] and state.encodes==[] and state.threads==2
    assert state.threads==7
