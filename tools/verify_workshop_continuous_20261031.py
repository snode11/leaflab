"""Once-only release custody for continuous demo; no model deserialization."""
import hashlib
import base64
import io
import json
import math
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path('/Users/virayatta/Library/Application Support/LeafLab-Counterexample-20261030')


def strict(raw):
    def pairs(items):
        result={}
        for key,value in items:
            if key in result: raise ValueError('Duplicate JSON key')
            result[key]=value
        return result
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=lambda value:(_ for _ in ()).throw(ValueError(value)))


def sha(raw): return hashlib.sha256(raw).hexdigest()
def records(): return sorted(p for p in ROOT.iterdir() if re.fullmatch('[a-f0-9]{32}\\.json',p.name))
def save(name,value):
    with (ROOT/name).open('x') as stream:
        json.dump(value,stream,indent=2,allow_nan=False);stream.write('\n')


def baseline():
    rows=[]
    for path in records():
        raw=path.read_bytes();row=strict(raw);assert row['status']=='completed'
        input_raw=(ROOT/(row['id']+'.input')).read_bytes();assert sha(input_raw)==row['input_sha256']
        rows.append(dict(name=path.name,bytes=len(raw),sha256=sha(raw),input_sha256=sha(input_raw)))
    assert len(rows)==58
    save('continuous-baseline.json',dict(created=datetime.now(timezone.utc).isoformat(),used=58,remaining=6,limit=64,receipts=rows))
    print('58 prior complete receipts/inputs bound once; no native/model action.')


def verify():
    from PIL import Image, ImageOps
    from verify_workshop_scan_zoom_20261031 import CHECKPOINTS
    prior=strict((ROOT/'continuous-baseline.json').read_bytes())
    for item in prior['receipts']:
        raw=(ROOT/item['name']).read_bytes()
        assert len(raw)==item['bytes'] and sha(raw)==item['sha256']
        assert sha((ROOT/(item['name'][:-5]+'.input')).read_bytes())==item['input_sha256']
    rows=[strict(path.read_bytes()) for path in records()]
    assert len(rows)==60 and all(row['status']=='completed' for row in rows)
    for row in rows:
        assert sha((ROOT/(row['id']+'.input')).read_bytes())==row['input_sha256']
    old={item['name'][:-5] for item in prior['receipts']}
    new=sorted((row for row in rows if row['id'] not in old),key=lambda row:row['created'])
    assert len(new)==2 and all(row['request']['kind']=='tiles' and row['request']['case_id']=='flowers-74' for row in new)
    assert new[0]['request']['order']==list(range(9)) and new[1]['request']['order']==[8,1,2,3,4,5,6,7,0]
    original=next(row for row in rows if row['request']==dict(case_id='flowers-74',kind='original',bounds=None))
    with Image.open(io.BytesIO((ROOT/(original['id']+'.input')).read_bytes())) as opened:
        source=ImageOps.exif_transpose(opened).convert('RGB')
    tw,th=source.width//3,source.height//3
    forwards=captures=0
    for row in new:
        assert row['source_sha256']==original['input_sha256']
        assert row['tile_size']==[tw,th] and row['grid_bounds']==[0,0,tw*3,th*3]
        assert row['omitted_right']==source.width-tw*3 and row['omitted_bottom']==source.height-th*3
        with Image.open(io.BytesIO((ROOT/(row['id']+'.input')).read_bytes())) as opened:
            actual=opened.convert('RGB')
        assert list(actual.size)==row['dimensions']==[tw*3,th*3]
        # Independent per-pixel inverse map, not the production crop/paste helper.
        for y in range(th*3):
            for x in range(tw*3):
                tile=row['request']['order'][y//th*3+x//tw]
                assert actual.getpixel((x,y))==source.getpixel((tile%3*tw+x%tw,tile//3*th+y%th))
        assert sha(actual.tobytes())==row['rgb_sha256']
        assert row['result']['execution']['teacher_forward_calls']==0
        forwards+=row['result']['execution']['student_forward_calls']
        for arm,checkpoint in CHECKPOINTS.items():
            model=row['result']['models'][arm];assert model['model']['checkpoint_sha256']==checkpoint
            p=model['prediction']['probabilities'];winner=model['prediction']['class_id']
            assert len(p)==102 and all(type(n) in (int,float) and math.isfinite(n) and 0<=n<=1 for n in p)
            assert abs(sum(p)-1)<1e-5 and p[winner]==max(p)
            assert len(model['views'])==10
            for index,view in enumerate(model['views']):
                assert view['index']==index and view['width']==view['height']==224
                with Image.open(io.BytesIO(base64.b64decode(view['data_base64'],validate=True))) as opened:
                    assert opened.size==(224,224) and sha(opened.convert('RGB').tobytes())==view['rgb_sha256']
                captures+=1
    assert forwards==4 and captures==40
    browser=strict((ROOT/'continuous-browser.json').read_bytes())
    assert browser['used']==60 and browser['remaining']==4 and browser['limit']==64 and browser['nonGet']==[]
    assert browser['preview_rgb_sha256']==new[1]['rgb_sha256'] and browser['selected']==new[1]['id']
    assert browser['order']==new[1]['request']['order'] and browser['gridVerified'] is True
    tracked=browser['trackedClass']
    for arm,card in zip(['A','B'],browser['cards']):
        p=new[1]['result']['models'][arm]['prediction'];base=new[0]['result']['models'][arm]['prediction']
        assert card['winner']==p['display_name'] and card['top']==f"{p['probabilities'][p['class_id']]*100:.2f}%"
        assert card['delta']==f"{(p['probabilities'][tracked]-base['probabilities'][tracked])*100:+.2f} pp"
    scoped=sorted((row for row in rows if row['request']['case_id']=='flowers-74'),key=lambda row:row['created'])
    assert len(scoped)==37 and browser['reelIds']==[row['id'] for row in scoped]
    assert len(browser['points'])==37
    for index,(row,point) in enumerate(zip(scoped,browser['points'])):
        assert point['index']==index
        for arm in ['A','B']:
            assert abs(point[arm]-(122-row['result']['models'][arm]['prediction']['probabilities'][tracked]*106))<1e-10
    exported=browser['export'];assert exported['count']==60 and set(exported['ids'])=={row['id'] for row in rows}
    assert exported['used']==60 and exported['remaining']==4 and exported['limit']==64 and exported['allMasksAndOrders']
    assert exported['tileDraft']['order']==new[1]['request']['order']
    before=strict((ROOT/'continuous-native-browser.json').read_bytes())
    assert [item['id'] for item in before['requests']]==[row['id'] for row in new]
    save('continuous-release-proof.json',dict(schema='leaflab.continuous-release.v1',verified=True,created=datetime.now(timezone.utc).isoformat(),
        prior_receipts_and_inputs_unchanged=58,complete=60,remaining=4,limit=64,new_cpu_pairs=2,
        student_forwards=forwards,teacher_forwards=0,exact_pixel_arrays_verified=2,decoded_captures_verified=captures,
        full_102_class_vectors_verified=4,reel_frames_verified=37,reel_values_verified=74,
        actual_display_rgb_matches_measurement=True,browser_preview_before=before['preview_rgb_sha256'],browser_preview_after=browser['preview_rgb_sha256'],
        export_bytes=exported['bytes'],export_sha256=exported['sha256'],export_scope='Actual UI JSON Blob checked in memory; no duplicate archive/download',
        native_checkpoint_deserialization_for_QA=False,training=False,gpu=False))
    print('58 prior receipts/inputs unchanged; two exact tile arrays,40 captures,4 vectors,74 graph values and60-record UI export verified once.')


if __name__=='__main__':
    {'baseline':baseline,'verify':verify}[sys.argv[1]]()
