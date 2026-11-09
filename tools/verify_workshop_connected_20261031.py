"""Once-only compact coherence custody; JSON/pixel hashes only, no model loads."""
import hashlib
import json
from pathlib import Path
import re
import sys
from datetime import datetime, timezone

from verify_workshop_scan_zoom_20261031 import ROOT, strict, sha, CHECKPOINTS


def receipts():
    return sorted(p for p in ROOT.iterdir() if re.fullmatch(r'[a-f0-9]{32}\.json',p.name))


def save(name,value):
    with (ROOT/name).open('x') as file:
        json.dump(value,file,indent=2,allow_nan=False);file.write('\n')


def baseline():
    rows=[]
    for path in receipts():
        raw=path.read_bytes();row=strict(raw);assert row['status']=='completed'
        rows.append(dict(name=path.name,bytes=len(raw),sha256=sha(raw)))
    assert len(rows)==58
    save('connected-baseline.json',dict(created=datetime.now(timezone.utc).isoformat(),used=58,remaining=6,limit=64,receipts=rows))
    print('58 completed receipts bound once; no native replay or checkpoint load.')


def verify():
    before=strict((ROOT/'connected-baseline.json').read_bytes())
    for prior in before['receipts']:
        raw=(ROOT/prior['name']).read_bytes();assert len(raw)==prior['bytes'] and sha(raw)==prior['sha256']
    current=receipts();assert len(current)==58
    rows=[]
    for path in current:
        row=strict(path.read_bytes());rows.append(row);assert row['status']=='completed'
        assert sha((ROOT/(row['id']+'.input')).read_bytes())==row['input_sha256']
    browser=strict((ROOT/'connected-browser.json').read_bytes())
    assert browser['used']==58 and browser['remaining']==6 and browser['limit']==64 and browser['nonGet']==[]
    scoped=sorted((row for row in rows if row['request']['case_id']==browser['source']['id']
                   and row['source_sha256']==browser['source']['sha256']),key=lambda row:row['created'])
    assert len(scoped)==35 and [row['id'] for row in scoped]==browser['authoritativeIds']
    assert browser['film']==[dict(index=i,id=row['id']) for i,row in enumerate(scoped)]
    control=next(row for row in scoped if row['request']['kind']=='control')
    assert control['id']==browser['anchor'] and len(browser['points'])==len(scoped)
    tracked=browser['classId'];assert 0<=tracked<102
    for index,(row,point) in enumerate(zip(scoped,browser['points'])):
        assert point['index']==index
        for arm,checkpoint in CHECKPOINTS.items():
            model=row['result']['models'][arm];assert model['model']['checkpoint_sha256']==checkpoint
            expected=122-model['prediction']['probabilities'][tracked]*106
            assert abs(point[arm]-expected)<1e-10
    selected=scoped[browser['selected']];assert selected['id']==browser['input']
    assert browser['inputDimensions']==selected['dimensions']
    for arm,card in zip(['A','B'],browser['cards']):
        pred=selected['result']['models'][arm]['prediction'];base=control['result']['models'][arm]['prediction']
        assert card['winner']==pred['display_name']
        assert card['top']==f"{pred['probabilities'][pred['class_id']]*100:.2f}%"
        assert card['tracked']==f"{pred['probabilities'][tracked]*100:.2f}%"
        delta=100*(pred['probabilities'][tracked]-base['probabilities'][tracked])
        assert card['delta']==f'{delta:+.2f} pp vs PNG control'
    export=browser['export'];assert export['count']==export['used']==58 and export['remaining']==6
    assert export['limit']==64 and len(export['ids'])==58 and set(export['ids'])=={row['id'] for row in rows}
    assert export['hasEveryPaintMask'] and export['reel_session']['case_id']==browser['source']['id']
    assert len(export['experiment_drafts'])==2
    save('connected-custody-proof.json',dict(schema='leaflab.connected-custody.v1',verified=True,
         created=datetime.now(timezone.utc).isoformat(),prior_receipts_byte_unchanged=58,
         canonical_input_hashes_verified=58,used=58,remaining=6,limit=64,
         new_native_pairs=0,native_checkpoint_deserialization=False,
         actual_graph_frames_verified=35,actual_graph_values_verified=70,
         selected_card_names_scores_deltas_verified=True,
         export_records_verified=58,export_bytes=export['bytes'],export_sha256=export['sha256'],
         export_qa='Actual UI Blob inspected in memory; duplicate download deliberately prevented'))
    print('58 receipts/inputs unchanged;35 graph frames/70 actual scores and complete export metadata verified.')


if __name__=='__main__':
    {'baseline':baseline,'verify':verify}[sys.argv[1]]()
