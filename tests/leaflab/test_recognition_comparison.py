"""Generated saved-result fixtures only; no native model or real images."""
import copy
import hashlib
import json
import pytest
from test_app_server import running,request,login

CONDITIONS=('whole_lora','grid_lora','random_lora','visual_lora','region_lora')

def fixture():
    manifest={'kind':'real','items':[
        dict(image_id='fit',role='fit',label_id='early_blight',dataset_id='generated'),
        dict(image_id='a',role='audit',label_id='early_blight',dataset_id='generated'),
        dict(image_id='b',role='calibration',label_id='late_blight',dataset_id='generated')]}
    results={c:dict(correct=2,invalid=0,train_steps=3,train_seconds=1,evaluation_seconds=1,
        rows=[dict(image_id=r['image_id'],role=r['role'],truth=r['label_id'],label=r['label_id'])
              for r in manifest['items'][1:]]) for c in CONDITIONS}
    results['region_lora']['correct']=1
    results['region_lora']['rows'][1]['label']='early_blight'
    return manifest,results

def test_pairing_and_subgroups_without_superiority_claim():
    from leaflab.recognition.comparison import summarize
    manifest,results=fixture();out=summarize(manifest,results)
    assert out['evaluation_rows']==2 and out['held_test'] is False
    assert out['paired']['region_vs_visual']=={'improved':0,'regressed':1,'both_correct':1,'both_wrong':0}
    assert out['conditions']['region_lora']['by_role']['calibration']['correct']==0
    assert out['cases'][1]['predictions']['region_lora']=='early_blight'
    assert out['conditions']['whole_lora']['correct']==2
    assert out['conditions']['region_lora']['balanced_accuracy']==.5

@pytest.mark.parametrize('change',['missing','order','truth','count','duplicate','held_test','nan'])
def test_refuses_incomplete_or_inconsistent_rows(change):
    from leaflab.recognition.comparison import summarize
    manifest,results=fixture();r=results['region_lora']
    if change=='missing':results.pop('grid_lora')
    elif change=='order':r['rows'].reverse()
    elif change=='truth':r['rows'][0]['truth']='late_blight'
    elif change=='count':r['correct']=2
    elif change=='duplicate':manifest['items'][2]['image_id']='a'
    elif change=='held_test':manifest['items'][1]['role']='test'
    else:r['train_seconds']=float('nan')
    with pytest.raises(ValueError):summarize(manifest,results)

def install(root):
    from leaflab.recognition.comparison import RELATIVE
    manifest,results=fixture();dest=root/RELATIVE;dest.mkdir(parents=True)
    files={'manifest.json':manifest,**{c+'.json':v for c,v in results.items()},
           'final-bundle-readback.json':dict(kind='real',held_test=False,
               checkpoint_tensor_validation='all_five_finite_and_provenance_pass',
               manifest_sha256='a'*64)}
    pins={}
    for name,value in files.items():
        raw=json.dumps(value).encode();(dest/name).write_bytes(raw)
        pins[name]=dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
    (dest/'source-pins.json').write_text(json.dumps(pins))
    return dest

def test_saved_api_readonly_auth_and_corruption(tmp_path):
    with running(tmp_path) as (server,_):
        assert request(server,'/api/recognition/comparison')[0]==401
        cookie=login(server)
        assert json.loads(request(server,'/api/recognition/comparison',cookie=cookie)[2])['available'] is False
        dest=install(tmp_path)
        status,_,raw=request(server,'/api/recognition/comparison',cookie=cookie)
        assert status==200 and json.loads(raw)['available'] is True
        readiness=json.loads(request(server,'/api/recognition/readiness',cookie=cookie)[2])
        assert readiness['backend']['status']=='offline' and readiness['ready'] is False
        assert readiness['model_artifact']['status']=='missing'  # Saved predictions are not a checkpoint.
        assert request(server,'/api/recognition/comparison','POST',{},cookie=cookie)[0]==405
        assert request(server,'/api/recognition/comparison?path=x',cookie=cookie)[0]==400
        (dest/'region_lora.json').write_text('{}')
        assert request(server,'/api/recognition/comparison',cookie=cookie)[0]!=200
