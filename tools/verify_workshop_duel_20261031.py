"""Verify the actual Keep/Remove export; no model loading or inference."""
import base64
import io
import json
from datetime import datetime, timezone

from PIL import Image, ImageOps

from verify_workshop_scan_zoom_20261031 import ROOT, CHECKPOINTS, strict, sha, vector


def image(raw):
    with Image.open(io.BytesIO(raw)) as opened:
        return ImageOps.exif_transpose(opened).convert('RGB')


def main():
    proof_path = ROOT / 'duel-export-proof.json'
    assert not proof_path.exists(), 'Preserve existing completed verification.'
    raw = (ROOT / 'duel-test-export.json').read_bytes()
    payload = strict(raw)
    baseline = strict((ROOT / 'duel-baseline.json').read_bytes())
    assert baseline['count'] == 50 and baseline['limit'] == 64
    for before in baseline['receipts']:
        data = (ROOT / before['name']).read_bytes()
        assert len(data) == before['bytes'] and sha(data) == before['sha256']
    rows = payload['results']
    by_id = {r['id']: r for r in rows}
    assert len(by_id) == len(rows) == 53
    assert payload['state']['used'] == 53 and payload['state']['remaining'] == 11
    assert payload['state']['limit'] == 64
    old_ids = {r['name'][:-5] for r in baseline['receipts']}
    new = [r for r in rows if r['id'] not in old_ids]
    assert len(new) == 3
    assert sorted(r['request']['kind'] for r in new) == ['cover', 'keep', 'keep']
    assert all(r['request']['case_id'] == 'flowers-74' for r in new)
    for row in rows:
        assert row == strict((ROOT / (row['id'] + '.json')).read_bytes())
        assert row['status'] == 'completed'
        assert sha((ROOT / (row['id'] + '.input')).read_bytes()) == row['input_sha256']
    original = next(r for r in rows if r['request'] == dict(case_id='flowers-74', kind='original', bounds=None))
    control = next(r for r in rows if r['request'] == dict(case_id='flowers-74', kind='control', bounds=None))
    source = image((ROOT / (original['id'] + '.input')).read_bytes())
    assert source.tobytes() == image((ROOT / (control['id'] + '.input')).read_bytes()).tobytes()
    experiments = [e for e in payload['declared_experiments'] if e['protocol']['kind'] == 'duel']
    assert len(experiments) == 2
    captures = 0
    checked_inputs = set()
    rounds = []
    for experiment in experiments:
        protocol, view = experiment['protocol'], experiment['measurements']
        bounds = protocol['options']['bounds']
        assert protocol['case_id'] == 'flowers-74' and protocol['source_sha256'] == original['source_sha256']
        assert protocol['width'] == source.width and protocol['height'] == source.height
        assert view['completed'] == view['total'] == 2 and view['failed'] == 0
        assert [s['id'] for s in view['steps']] == ['duel-keep', 'duel-cover']
        findings = []
        for step in view['steps']:
            row = by_id[step['row_id']]
            assert row['request'] == step['request'] and row['request']['bounds'] == bounds
            assert row['fill_rgb'] == [128, 128, 128]
            data = (ROOT / (row['id'] + '.input')).read_bytes()
            actual = image(data)
            expected = source.copy()
            if row['request']['kind'] == 'keep':
                expected.paste((128, 128, 128), (0, 0, source.width, source.height))
                expected.paste(source.crop(tuple(bounds)), tuple(bounds))
            else:
                assert row['request']['kind'] == 'cover'
                expected.paste((128, 128, 128), tuple(bounds))
            assert actual.size == source.size and actual.tobytes() == expected.tobytes()
            assert sha(data) == row['input_sha256'] and sha(actual.tobytes()) == row['rgb_sha256']
            assert row['source_sha256'] == original['source_sha256']
            result = row['result']
            assert result['execution'] == dict(student_forward_calls=2, teacher_forward_calls=0, controller_calls=0)
            assert result['input']['sha256'] == row['input_sha256']
            for arm, checkpoint in CHECKPOINTS.items():
                model = result['models'][arm]
                assert model['model']['checkpoint_sha256'] == checkpoint and model['runtime']['device'] == 'cpu'
                assert model['input'] == result['input']
                pred = model['prediction']
                vector(pred['probabilities'])
                assert pred['probabilities'][pred['class_id']] == max(pred['probabilities'])
                base = control['result']['models'][arm]['prediction']
                measured = step[arm]
                assert measured['class_id'] == pred['class_id'] and measured['score'] == pred['probabilities'][pred['class_id']]
                assert measured['tracked_class_id'] == base['class_id']
                delta = 100 * (pred['probabilities'][base['class_id']] - base['probabilities'][base['class_id']])
                assert abs(measured['delta_pp'] - delta) < 1e-12
                assert measured['label_changed'] == (pred['class_id'] != base['class_id'])
                assert len(model['views']) == 10
                for capture in model['views']:
                    captured = image(base64.b64decode(capture['data_base64'], validate=True))
                    assert captured.size == (capture['width'], capture['height'])
                    assert sha(captured.tobytes()) == capture['rgb_sha256']
                    captures += 1
            checked_inputs.add(row['id'])
            findings.append({key: step[key] for key in ('id', 'row_id', 'A', 'B')})
        rounds.append(dict(bounds=bounds, steps=findings))
    assert len(checked_inputs) == 4 and captures == 80
    assert payload['experiment_context']['draft']['kind'] == 'duel'
    assert payload['experiment_context']['draft_measurements']['completed'] == 2
    proof = dict(schema='leaflab.duel-export-proof.v1', verified=True,
                 created=datetime.now(timezone.utc).isoformat(), strict_json=True,
                 export_bytes=len(raw), export_sha256=sha(raw),
                 prior_receipts_byte_unchanged=50, total_receipts=53,
                 canonical_input_hashes_verified=53,
                 new_pairs=3, student_forwards=6, teacher_forwards=0,
                 exact_complement_inputs=4, captured_images_decoded_hashed=captures,
                 native_checkpoint_deserialization=False, limit=64, remaining=11,
                 rounds=rounds,
                 session_metadata={key: payload[key] for key in (
                     'declared_experiments', 'experiment_context', 'source_metadata',
                     'last_declared_plan', 'kept_trial_ids', 'draft_source', 'tray_scope')})
    with proof_path.open('x') as output:
        json.dump(proof, output, indent=2, allow_nan=False)
        output.write('\n')
    print(json.dumps({k: v for k, v in proof.items() if k not in ('rounds', 'session_metadata')}, indent=2))


if __name__ == '__main__':
    main()
