"""Generated images and random synthetic heads only; no fitting or real assets."""
import hashlib
import importlib
import json
import subprocess
import sys

import pytest
import torch
from PIL import Image


def module():
    return importlib.import_module('experiments.leaf_reference.challenger_runtime')


def checkpoint(tmp_path):
    from experiments.leaf_reference import challenger_train as t, challenger_features as f
    from experiments.leaf_reference.challenger import build_challenger
    from experiments.leaf_reference.data import LABELS
    torch.manual_seed(7); model=build_challenger()
    metadata=dict(schema_version=1,method_id=t.METHOD_ID,complete=True,synthetic=True,
        labels=list(LABELS),config=dict(t.RECIPE),model_config=dict(feature_dim=576,hidden_dim=128),
        code_sha256s=t.code_hashes(),feature_code_sha256s=f.code_hashes(),image_size=224,feature_dim=576,
        parameter_count=sum(p.numel() for p in model.parameters()),folds=3,encoder_sha256=None,
        **{k:'a'*64 for k in ('cache_sha256','source_manifest_sha256','source_items_sha256',
                             'training_items_sha256','fold_assignments_sha256')})
    path=tmp_path/'selected.pt'
    torch.save(dict(schema_version=1,method_id=t.METHOD_ID,metadata=metadata,state_dict=model.state_dict()),path)
    (tmp_path/'receipt.json').write_text(json.dumps(dict(complete=True,method_id=t.METHOD_ID,
        synthetic=True,cache_sha256='a'*64,outputs={'selected.pt':hashlib.sha256(path.read_bytes()).hexdigest()})))
    return path


def image():
    result=Image.new('RGB',(70,90),'green')
    for x in range(35):
        for y in range(45): result.putpixel((x,y),(x*5,y*5,20))
    return result


def test_actual_generated_runtime_matches_cache_encoder_path_and_never_mutates(tmp_path, monkeypatch):
    import socket
    monkeypatch.setattr(socket,'socket',lambda *a,**k:pytest.fail('network'))
    from experiments.leaf_reference.challenger_features import build_feature_encoder,encode_image
    from experiments.leaf_reference.challenger_train import load_challenger
    from experiments.leaf_reference.challenger import decide
    path=checkpoint(tmp_path); m=module(); old=torch.get_num_threads()
    engine=m.load_engine(path,None,synthetic=True)
    assert torch.get_num_threads()==old
    prepared=engine.prepare(image())
    assert torch.get_num_threads()==old
    torch.set_num_threads(2)
    try:
        encoder=build_feature_encoder(None,synthetic=True); model,_=load_challenger(path)
        whole,regions=encode_image(encoder,image(),image_size=224)
        with torch.inference_mode():
            out=model(whole[None],regions[None]); expected=decide(out,model.gate(out['gate_features']))
    finally:torch.set_num_threads(old)
    assert torch.equal(prepared._overview,whole)
    assert torch.equal(prepared._regions,regions)
    first=prepared.predict()
    for condition in ('preview','detail','fusion','correction'):
        assert first['conditions'][condition]['probabilities']==expected[condition]['scores'][0].tolist()
    model_before={k:v.clone() for k,v in engine._model.state_dict().items()}
    encoder_before={k:v.clone() for k,v in engine._encoder.state_dict().items()}
    monkeypatch.setattr(m,'encode_image',lambda *a,**k:pytest.fail('exclusion reencoded'))
    masked=prepared.predict(excluded_regions=(1,4)); none=prepared.predict(excluded_regions=range(9))
    assert first['mode']=='automatic_full_nine' and masked['mode']=='manual_sensitivity'
    assert none['detail_available'] is False and none['action']=='preview'
    assert all(v==none['conditions']['preview'] for v in none['conditions'].values())
    assert prepared.predict()==first and torch.get_num_threads()==old
    assert all(torch.equal(v,engine._model.state_dict()[k]) for k,v in model_before.items())
    assert all(torch.equal(v,engine._encoder.state_dict()[k]) for k,v in encoder_before.items())
    assert not engine._encoder.training and not any(p.requires_grad for p in engine._encoder.parameters())
    json.dumps(masked,allow_nan=False)


def test_file_and_pil_exif_orientation_match(tmp_path):
    m=module(); path=checkpoint(tmp_path); engine=m.load_engine(path,None,synthetic=True)
    raw=image(); exif=raw.getexif();exif[274]=6; raw.info['exif']=exif.tobytes()
    photo=tmp_path/'generated.png';raw.save(photo,exif=exif)
    before=(raw.size,raw.tobytes(),dict(raw.info),raw.getexif().tobytes())
    assert engine.prepare(photo).predict()==engine.prepare(raw).predict()
    assert before==(raw.size,raw.tobytes(),dict(raw.info),raw.getexif().tobytes())


@pytest.mark.parametrize('excluded',[(True,),(-1,),(9,),(1,1),(1.0,),('1',)])
def test_invalid_region_ids_refuse(tmp_path, excluded):
    prepared=module().load_engine(checkpoint(tmp_path),None,synthetic=True).prepare(image())
    with pytest.raises(ValueError):prepared.predict(excluded_regions=excluded)


@pytest.mark.parametrize('fault',['pixels','file_bytes','corrupt','symlink','animated'])
def test_bounded_decoding_refuses_before_encoding(tmp_path, monkeypatch, fault):
    m=module();engine=m.load_engine(checkpoint(tmp_path),None,synthetic=True)
    monkeypatch.setattr(m,'encode_image',lambda *a,**k:pytest.fail('unsafe image encoded'))
    source=tmp_path/'image.png';image().save(source)
    if fault=='pixels':monkeypatch.setattr(m,'MAX_PIXELS',100)
    if fault=='file_bytes':monkeypatch.setattr(m,'MAX_FILE_BYTES',2)
    if fault=='corrupt':source.write_bytes(b'not an image')
    if fault=='symlink':
        link=tmp_path/'link.png';link.symlink_to(source);source=link
    if fault=='animated':
        source=tmp_path/'animated.gif';image().save(source,save_all=True,append_images=[Image.new('RGB',(70,90),'red')])
    old=torch.get_num_threads()
    with pytest.raises(ValueError):engine.prepare(source)
    assert torch.get_num_threads()==old


def test_load_refuses_synthetic_mismatch_and_encoder_mismatch(tmp_path):
    path=checkpoint(tmp_path);m=module()
    with pytest.raises(ValueError):m.load_engine(path,None)
    with pytest.raises(ValueError):m.load_engine(path,tmp_path/'unused.pth',synthetic=True)


def test_preprocessing_code_metadata_mismatch_refuses(tmp_path):
    path=checkpoint(tmp_path);m=module();value=torch.load(path,weights_only=True)
    value['metadata']['feature_code_sha256s']['challenger_features.py']='0'*64
    torch.save(value,path)
    receipt=json.loads((tmp_path/'receipt.json').read_text());receipt['outputs']['selected.pt']=hashlib.sha256(path.read_bytes()).hexdigest()
    (tmp_path/'receipt.json').write_text(json.dumps(receipt))
    with pytest.raises(ValueError):m.load_engine(path,None,synthetic=True)


def test_thread_restoration_on_encoder_failure(tmp_path,monkeypatch):
    m=module();engine=m.load_engine(checkpoint(tmp_path),None,synthetic=True)
    def broken(*a,**k):
        assert torch.get_num_threads()==2
        raise ValueError('generated encoding failure')
    monkeypatch.setattr(m,'encode_image',broken);old=torch.get_num_threads()
    with pytest.raises(ValueError):engine.prepare(image())
    assert torch.get_num_threads()==old


def test_cli_generated_only_and_lazy_help(tmp_path,capsys):
    path=checkpoint(tmp_path);photo=tmp_path/'image.png';image().save(photo)
    module().main(['--checkpoint',str(path),'--image',str(photo),'--synthetic','--exclude','0','8'])
    result=json.loads(capsys.readouterr().out)
    assert result['excluded_regions']==[0,8] and result['synthetic'] is True
    assert 'healthy' in result['limitations'] and 'manual' in result['limitations'].lower()
    code="import sys; import experiments.leaf_reference.challenger_runtime as m; assert not any(n in sys.modules for n in ('torch','torchvision','PIL')); m.main(['--help'])"
    subprocess.run([sys.executable,'-B','-c',code],check=True,capture_output=True)
