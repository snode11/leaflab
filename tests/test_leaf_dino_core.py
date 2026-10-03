"""Generated images/tensors only; production loader is injected, never weakened."""
import copy
import importlib
import io
import json
import subprocess
import sys
import pytest
import torch
from PIL import Image


def api():
    try:return importlib.import_module('experiments.leaf_dino_core')
    except ModuleNotFoundError:pytest.fail('plain DINO adapter absent')


def encoded(mode='RGB',fmt='PNG'):
    image=Image.new(mode,(17,23),100 if mode=='L' else (10,90,180))
    stream=io.BytesIO();image.save(stream,format=fmt);return stream.getvalue()


def setup(monkeypatch):
    mod=api()
    from experiments.leaf_refinement.assets import digest
    from experiments.leaf_refinement.runtime import PREPROCESS_IDENTITY
    ids=[f'generated-{i:03d}' for i in range(580)]
    monkeypatch.setattr(mod,'FIT_IDS_SHA256',digest(ids))
    class Model(torch.nn.Module):
        def __init__(self):super().__init__();self.bias=torch.nn.Parameter(torch.tensor([.1,.2,.3]));self.calls=[]
        def forward(self,x):self.calls.append((x.clone(),torch.is_grad_enabled()));return x.mean((2,3))+self.bias
    model=Model().eval()
    receipt=dict(schema_version=1,stage='final',job_id='final-20260926-B',arm='B',base_seed=20260926,actual_seed=20260926,
        fold=None,held_image_ids=[],fit_image_ids=ids,authority_sha256=mod.SOURCE_AUTHORITY_SHA256,
        labels=['early_blight','late_blight','leaf_mold'],preprocess_identity=copy.deepcopy(PREPROCESS_IDENTITY),
        complete=True,engineering=False,outputs={'adapted.pt':mod.CHECKPOINT_SHA256},adapted_bytes=88564637)
    monkeypatch.setattr(mod,'load_adapted',lambda *a:(model,receipt))
    return mod,model,receipt


def test_generated_decode_preprocess_direct_parity_and_identity_copies(monkeypatch):
    mod,model,receipt=setup(monkeypatch)
    from experiments.leaf_refinement.runtime import decode_image,preprocess
    threads=torch.get_num_threads()
    core=mod.PlainDinoCore('/admission','/fit',expected_checkpoint_sha256=mod.CHECKPOINT_SHA256)
    assert torch.get_num_threads()==threads
    for raw in [encoded(),encoded('L'),encoded(fmt='JPEG'),encoded(fmt='WEBP')]:
        result=core.predict_bytes(raw)
        with torch.inference_mode():expected=model(preprocess(decode_image(raw))).softmax(-1)[0].tolist()
        assert result['probabilities']==expected and result['labels']==receipt['labels']
        assert result['predicted_label']==result['labels'][max(range(3),key=expected.__getitem__)]
        assert result['scope']=='uncalibrated_closed_set' and result['device']=='cpu' and result['dtype']=='float32'
        json.dumps(result,allow_nan=False)
    assert not any(grad for _,grad in model.calls)
    result['labels'][0]='mutated';result['preprocess_identity']['mean'][0]=999
    fresh=core.predict_bytes(encoded())
    assert fresh['labels'][0]=='early_blight' and fresh['preprocess_identity']['mean'][0]!=999


@pytest.mark.parametrize('bad',['pin','receipt_pin','arm','seed','actual','stage','fold','held','labels','ids','authority','preprocess','nonfinite','dtype'])
def test_closed_primary_identity_refusal(monkeypatch,bad):
    mod,model,r=setup(monkeypatch)
    if bad=='arm':r['arm']='R'
    if bad=='receipt_pin':r['outputs']['adapted.pt']='0'*64
    if bad=='seed':r['base_seed']=20261026
    if bad=='actual':r['actual_seed']=20260926.0
    if bad=='stage':r['stage']='fold'
    if bad=='fold':r['fold']=0
    if bad=='held':r['held_image_ids']=['held']
    if bad=='labels':r['labels'].reverse()
    if bad=='ids':r['fit_image_ids'][0]='foreign'
    if bad=='authority':r['authority_sha256']='0'*64
    if bad=='preprocess':r['preprocess_identity']['size']=1
    if bad=='nonfinite':model.bias.data[0]=float('nan')
    if bad=='dtype':model.double()
    with pytest.raises(ValueError):mod.PlainDinoCore('/a','/f',expected_checkpoint_sha256='0'*64 if bad=='pin' else mod.CHECKPOINT_SHA256)


@pytest.mark.parametrize('raw',[b'',b'bad',b'x'*(8*2**20+1)],ids=['empty','malformed','over_8mib'])
def test_invalid_image_refused(monkeypatch,raw):
    mod,model,_=setup(monkeypatch);core=mod.PlainDinoCore('/a','/f',expected_checkpoint_sha256=mod.CHECKPOINT_SHA256)
    with pytest.raises(ValueError):core.predict_bytes(raw)
    assert not model.calls


def test_unsupported_and_pixel_oversize_image_refused(monkeypatch):
    import struct,zlib
    mod,model,_=setup(monkeypatch);core=mod.PlainDinoCore('/a','/f',expected_checkpoint_sha256=mod.CHECKPOINT_SHA256)
    raw=encoded();ihdr=struct.pack('>II',5000,4001)+raw[24:29]
    huge=raw[:16]+ihdr+struct.pack('>I',zlib.crc32(b'IHDR'+ihdr))+raw[33:]
    for data in [encoded(fmt='GIF'),huge]:
        with pytest.raises(ValueError):core.predict_bytes(data)
    assert not model.calls


def test_strict_loader_failure_propagates(monkeypatch):
    mod=api()
    def fail(*a):raise ValueError('original state/anchor validation failed')
    monkeypatch.setattr(mod,'load_adapted',fail)
    with pytest.raises(ValueError,match='original state/anchor'):
        mod.PlainDinoCore('/a','/f',expected_checkpoint_sha256=mod.CHECKPOINT_SHA256)


def test_import_has_no_torch_or_network_work():
    api()
    code="""import sys,builtins
original=builtins.__import__
def guarded(name,*args,**kwargs):
    if name.split('.')[0] in ('torch','socket','requests','httpx'):raise RuntimeError('forbidden eager dependency: '+name)
    return original(name,*args,**kwargs)
builtins.__import__=guarded
import experiments.leaf_dino_core
assert 'torch' not in sys.modules
"""
    result=subprocess.run([sys.executable,'-B','-c',code],capture_output=True,text=True)
    assert result.returncode==0,result.stderr


def test_nonfinite_output_refuses(monkeypatch):
    mod,model,_=setup(monkeypatch);core=mod.PlainDinoCore('/a','/f',expected_checkpoint_sha256=mod.CHECKPOINT_SHA256)
    monkeypatch.setattr(model,'forward',lambda x:torch.full((1,3),float('nan')))
    with pytest.raises(ValueError):core.predict_bytes(encoded())


def test_exif_orientation_matches_accepted_preprocessing(monkeypatch):
    mod,model,_=setup(monkeypatch)
    image=Image.new('RGB',(13,21));image.paste((200,30,10),(0,0,6,21))
    exif=Image.Exif();exif[274]=6;stream=io.BytesIO();image.save(stream,format='JPEG',exif=exif)
    core=mod.PlainDinoCore('/a','/f',expected_checkpoint_sha256=mod.CHECKPOINT_SHA256)
    core.predict_bytes(stream.getvalue())
    from experiments.leaf_refinement.runtime import decode_image,preprocess
    oriented=decode_image(stream.getvalue());assert oriented.size==(21,13)
    assert torch.equal(model.calls[-1][0],preprocess(oriented))
