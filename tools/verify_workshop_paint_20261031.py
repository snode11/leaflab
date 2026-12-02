"""One-time mask release receipts. Reads pixels/JSON only; never loads models."""
import base64
import io
import json
import re
import sys
from datetime import datetime, timezone

from PIL import Image, ImageOps

from verify_workshop_scan_zoom_20261031 import ROOT, CHECKPOINTS, strict, sha, vector


def receipt_paths():
    return sorted(p for p in ROOT.iterdir() if re.fullmatch(r'[a-f0-9]{32}\.json', p.name))


def save(name, value):
    with (ROOT/name).open('x') as output:
        json.dump(value, output, indent=2, allow_nan=False)
        output.write('\n')


def baseline():
    rows = []
    for path in receipt_paths():
        raw = path.read_bytes(); row = strict(raw)
        assert row['status'] == 'completed'
        rows.append(dict(name=path.name, bytes=len(raw), sha256=sha(raw)))
    assert len(rows) == 53
    save('paint-baseline.json', dict(created=datetime.now(timezone.utc).isoformat(),
         used=53, limit=64, remaining=11, receipts=rows))
    print('53 terminal receipt hashes preserved; no model or input replay.')


def rgb(raw):
    with Image.open(io.BytesIO(raw)) as image:
        return ImageOps.exif_transpose(image).convert('RGB')


def verify():
    old = strict((ROOT/'paint-baseline.json').read_bytes())
    for before in old['receipts']:
        raw = (ROOT/before['name']).read_bytes()
        assert len(raw) == before['bytes'] and sha(raw) == before['sha256']
    old_ids = {r['name'][:-5] for r in old['receipts']}
    rows = [strict(p.read_bytes()) for p in receipt_paths()]
    new = [r for r in rows if r['id'] not in old_ids]
    assert 1 <= len(new) <= 4 and len(rows) == 53 + len(new)
    assert all(r['status'] == 'completed' for r in rows)
    findings = []; captures = 0
    for row in new:
        request = row['request']; assert request['kind'] in ('paint_keep','paint_hide')
        assert request['bounds'] is None
        original = next(r for r in rows if r['request'] == dict(case_id=request['case_id'], kind='original', bounds=None))
        control = next(r for r in rows if r['request'] == dict(case_id=request['case_id'], kind='control', bounds=None))
        source = rgb((ROOT/(original['id']+'.input')).read_bytes())
        assert source.tobytes() == rgb((ROOT/(control['id']+'.input')).read_bytes()).tobytes()
        packed = base64.b64decode(request['mask'], validate=True)
        assert len(packed) == 8192 and sha(packed) == row['mask_sha256']
        assert row['mask_shape'] == [256,256] and row['fill_rgb'] == [128,128,128]
        # Independent coordinate/bit reconstruction, not production transform.
        expected = bytearray(source.tobytes()); selected = 0
        for y in range(source.height):
            gy = int((y+.5)*256/source.height)
            for x in range(source.width):
                gx = int((x+.5)*256/source.width); bit = gy*256+gx
                inside = (packed[bit//8] >> (7-bit%8)) & 1; selected += inside
                if bool(inside) == (request['kind'] == 'paint_hide'):
                    offset = (y*source.width+x)*3; expected[offset:offset+3] = b'\x80\x80\x80'
        raw = (ROOT/(row['id']+'.input')).read_bytes(); actual = rgb(raw)
        assert actual.size == source.size == tuple(row['dimensions'])
        assert actual.tobytes() == bytes(expected) and sha(raw) == row['input_sha256']
        assert sha(actual.tobytes()) == row['rgb_sha256']
        assert selected == row['selected_pixels'] and source.width*source.height == row['source_pixels']
        assert row['visible_pixels'] == (selected if request['kind']=='paint_keep' else row['source_pixels']-selected)
        result = row['result']; assert result['input']['sha256'] == row['input_sha256']
        assert result['execution'] == dict(student_forward_calls=2, teacher_forward_calls=0, controller_calls=0)
        arms = {}
        for arm, checkpoint in CHECKPOINTS.items():
            model = result['models'][arm]; assert model['model']['checkpoint_sha256'] == checkpoint
            assert model['runtime']['device'] == 'cpu' and model['input'] == result['input']
            p = model['prediction']; vector(p['probabilities'])
            assert p['probabilities'][p['class_id']] == max(p['probabilities'])
            base = control['result']['models'][arm]['prediction']; tracked = base['class_id']
            arms[arm] = dict(class_id=p['class_id'], score=p['probabilities'][p['class_id']],
                             control_class_id=tracked, control_score=base['probabilities'][tracked],
                             tracked_score=p['probabilities'][tracked],
                             delta_pp=100*(p['probabilities'][tracked]-base['probabilities'][tracked]))
            assert len(model['views']) == 10
            for capture in model['views']:
                image = rgb(base64.b64decode(capture['data_base64'], validate=True))
                assert image.size == (capture['width'],capture['height'])
                assert sha(image.tobytes()) == capture['rgb_sha256']; captures += 1
        findings.append(dict(id=row['id'],kind=request['kind'],source=request['case_id'],
                             selected_pixels=selected, visible_pixels=row['visible_pixels'],
                             source_pixels=row['source_pixels'], A=arms['A'],B=arms['B']))
    proof = dict(schema='leaflab.paint-release-proof.v1', verified=True,
                 created=datetime.now(timezone.utc).isoformat(), strict_json=True,
                 prior_receipts_byte_unchanged=53, used=len(rows), remaining=64-len(rows), limit=64,
                 exact_input_reconstructions=len(new), captures_decoded_hashed=captures,
                 student_forwards=len(new)*2,teacher_forwards=0,native_checkpoint_deserialization=False,
                 findings=findings)
    save('paint-release-proof.json',proof); print(json.dumps(proof,indent=2,allow_nan=False))


def export_verify():
    path = ROOT/'paint-test-export.json'; raw = path.read_bytes(); payload = strict(raw)
    canonical = {p.stem:strict(p.read_bytes()) for p in receipt_paths()}
    assert len(payload['results']) == len(canonical) == 55
    assert {row['id']:row for row in payload['results']} == canonical
    assert payload['state']['used'] == 55 and payload['state']['remaining'] == 9 and payload['state']['limit'] == 64
    for row in payload['state']['rows']:
        assert row == {k:v for k,v in canonical[row['id']].items() if k!='result'}
    assert len(payload['state']['rows']) == 55
    draft = payload['paint_draft']; assert draft['case_id'] == 'flowers-74'
    assert draft['kind'] == 'paint_hide' and len(base64.b64decode(draft['mask'],validate=True)) == 8192
    assert any(row['request'].get('mask') == draft['mask'] and row['request']['kind'] == draft['kind'] for row in canonical.values())
    proof = dict(schema='leaflab.paint-export-proof.v1',verified=True,strict_json=True,
                 created=datetime.now(timezone.utc).isoformat(),export_bytes=len(raw),export_sha256=sha(raw),
                 all55_canonical_receipts_identical=True,all_metadata_rows_identical=True,
                 used=55,remaining=9,limit=64,paint_draft=draft,
                 source_metadata=payload['source_metadata'],
                 last_declared_plan=payload['last_declared_plan'],
                 kept_trial_ids=payload['kept_trial_ids'])
    save('paint-export-proof.json',proof)
    print(json.dumps({k:v for k,v in proof.items() if k not in ('paint_draft','source_metadata','last_declared_plan','kept_trial_ids')},indent=2))


def cleanup():
    proof = strict((ROOT/'paint-export-proof.json').read_bytes()); assert proof['verified']
    assert not (ROOT/'paint-cleanup.json').exists()
    for filename, dimensions in [('paint-release-1294.png',(1294,853)),('paint-release-1600.png',(1600,1000))]:
        with Image.open(ROOT/filename) as image:
            assert image.size == dimensions; image.verify()
    names = ['paint-test-export.json','paint-before.png','paint-first.png','paint-draft.png',
             'paint-keep-actual.png','paint-hide-actual.png']
    targets = []
    for filename in names:
        path = ROOT/filename; assert path.is_file() and not path.is_symlink() and path.parent == ROOT
        raw = path.read_bytes()
        if filename.endswith('.json'):
            assert len(raw) == proof['export_bytes'] and sha(raw) == proof['export_sha256']
        else:
            assert raw.startswith(b'\x89PNG\r\n\x1a\n') and len(raw) < 2*1024**2
        targets.append(dict(name=filename,bytes=len(raw),sha256=sha(raw)))
    for target in targets:
        (ROOT/target['name']).unlink()
    save('paint-cleanup.json',dict(created=datetime.now(timezone.utc).isoformat(),
         removed=targets,bytes_freed=sum(t['bytes'] for t in targets),
         canonical_inputs_results_and_proofs_preserved=True,
         reason='Verified regenerable task QA copies only; no user source or research/model deletion'))
    print(json.dumps(dict(files_removed=len(targets),bytes_freed=sum(t['bytes'] for t in targets))))


if __name__ == '__main__':
    {'baseline':baseline,'verify':verify,'export':export_verify,'cleanup':cleanup}[sys.argv[1]]()
