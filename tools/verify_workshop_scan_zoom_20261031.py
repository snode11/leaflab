"""Read-only verification of the declared browser run; never loads a model."""
import base64
import hashlib
import io
import json
import math
import re
from datetime import datetime, timezone
from pathlib import Path

from PIL import Image, ImageOps

ROOT = Path('/Users/virayatta/Library/Application Support/LeafLab-Counterexample-20261030')
EXPORT = ROOT / 'scan-zoom-test-export.json'
PROOF = ROOT / 'scan-zoom-export-proof.json'
CHECKPOINTS = {
    'A': '4567916acdc75fb71ab650c79a5c12a4d83fd786c342664f59e88c40b548d41e',
    'B': 'b61d25a51d2f803040626f876c0a39963330d623939f2016fb82bc7a7fde5cfd',
}


def pairs(items):
    result = {}
    for key, value in items:
        assert key not in result, f'Duplicate JSON key: {key}'
        result[key] = value
    return result


def reject_constant(value):
    raise ValueError(f'Non-finite JSON: {value}')


def strict(raw):
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=reject_constant)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def vector(values, probabilities=True):
    assert len(values) == 102
    assert all(type(v) in (int, float) and math.isfinite(v) for v in values)
    if probabilities:
        assert all(0 <= v <= 1 for v in values)
        assert abs(sum(values) - 1) < 1e-5


def main():
    assert not PROOF.exists(), 'Existing verification is preserved; do not overwrite.'
    raw = EXPORT.read_bytes()
    payload = strict(raw)
    baseline = strict((ROOT / 'scan-zoom-baseline.json').read_bytes())
    assert baseline['count'] == 33
    for prior in baseline['receipts']:
        data = (ROOT / prior['name']).read_bytes()
        assert len(data) == prior['size'] and sha(data) == prior['sha256']
    rows = payload['results']
    assert len(rows) == 46 and len({r['id'] for r in rows}) == 46
    assert payload['state']['used'] == 46
    assert payload['state']['limit'] == 64 and payload['state']['remaining'] == 18
    names = {p.name for p in ROOT.iterdir() if re.fullmatch('[a-f0-9]{32}\\.json', p.name)}
    assert names == {r['id'] + '.json' for r in rows}
    old_ids = {r['name'][:-5] for r in baseline['receipts']}
    new = [r for r in rows if r['id'] not in old_ids]
    assert len(new) == 13
    assert sum(r['request']['kind'] == 'cover' for r in new) == 9
    assert sum(r['request']['kind'] == 'crop' for r in new) == 4
    assert all(r['request']['case_id'] == 'flowers-74' for r in new)
    captured = 0
    for row in rows:
        assert row == strict((ROOT / (row['id'] + '.json')).read_bytes())
        assert row['status'] == 'completed'
        data = (ROOT / (row['id'] + '.input')).read_bytes()
        assert sha(data) == row['input_sha256']
        with Image.open(io.BytesIO(data)) as opened:
            image = ImageOps.exif_transpose(opened).convert('RGB')
            assert list(image.size) == row['dimensions']
            assert sha(image.tobytes()) == row['rgb_sha256']
        result = row['result']
        assert result['input']['sha256'] == row['input_sha256']
        assert result['execution'] == {'student_forward_calls': 2, 'teacher_forward_calls': 0, 'controller_calls': 0}
        for arm, checkpoint in CHECKPOINTS.items():
            model = result['models'][arm]
            assert model['input'] == result['input']
            assert model['model']['checkpoint_sha256'] == checkpoint
            assert model['runtime']['device'] == 'cpu'
            prediction = model['prediction']
            vector(prediction['probabilities'])
            assert prediction['probabilities'][prediction['class_id']] == max(prediction['probabilities'])
            for name, values in model['branches'].items():
                if isinstance(values, list):
                    vector(values, 'probabilities' in name)
            assert len(model['views']) == 10
            for view in model['views']:
                with Image.open(io.BytesIO(base64.b64decode(view['data_base64'], validate=True))) as image:
                    image = image.convert('RGB')
                    assert image.size == (view['width'], view['height'])
                    assert sha(image.tobytes()) == view['rgb_sha256']
                captured += 1
    experiments = payload['declared_experiments']
    assert [e['protocol']['kind'] for e in experiments] == ['scan', 'zoom']
    by_id = {row['id']: row for row in rows}
    control = next(r for r in rows if r['request'] == {'case_id': 'flowers-74', 'kind': 'control', 'bounds': None})
    original = next(r for r in rows if r['request'] == {'case_id': 'flowers-74', 'kind': 'original', 'bounds': None})
    for arm in CHECKPOINTS:
        for key in ('prediction', 'branches'):
            assert control['result']['models'][arm][key] == original['result']['models'][arm][key]
        assert [v['rgb_sha256'] for v in control['result']['models'][arm]['views']] == [v['rgb_sha256'] for v in original['result']['models'][arm]['views']]
    summary = []
    for experiment, total in zip(experiments, (9, 5)):
        protocol, measured = experiment['protocol'], experiment['measurements']
        assert measured['completed'] == measured['total'] == total and measured['failed'] == 0
        assert protocol['source_sha256'] == control['source_sha256']
        steps = []
        for step in measured['steps']:
            row = by_id[step['row_id']]
            assert step['status'] == 'completed' and row['request'] == step['request']
            x1, y1, x2, y2 = step['bounds']
            assert step['area_fraction'] == (x2-x1)*(y2-y1)/(protocol['width']*protocol['height'])
            for arm in CHECKPOINTS:
                values = step[arm]
                base = control['result']['models'][arm]['prediction']
                prediction = row['result']['models'][arm]['prediction']
                tracked = base['class_id']
                assert values['tracked_class_id'] == tracked
                assert values['class_id'] == prediction['class_id']
                assert values['score'] == prediction['probabilities'][prediction['class_id']]
                expected = 100 * (prediction['probabilities'][tracked] - base['probabilities'][tracked])
                assert abs(values['delta_pp'] - expected) < 1e-12
                assert values['label_changed'] == (prediction['class_id'] != tracked)
            steps.append({'id': step['id'], 'row_id': row['id'], 'bounds': step['bounds'],
                          'area_fraction': step['area_fraction'], 'A': step['A'], 'B': step['B']})
        summary.append({'kind': protocol['kind'], 'count': total, 'steps': steps})
    proof = dict(schema='leaflab.scan-zoom-export-proof.v1', verified=True,
                 created=datetime.now(timezone.utc).isoformat(), export_bytes=len(raw), export_sha256=sha(raw),
                 prior_receipts_byte_unchanged=33, total_receipts=46, new_pairs=13,
                 new_student_forwards=26, teacher_forwards=0, source_records=len(payload['source_metadata']),
                 captured_images_decoded_and_hashed=captured, control_parity=True,
                 strict_json=True, native_checkpoint_deserialization=False, limit=64, remaining=18,
                 experiments=summary)
    with PROOF.open('x') as output:
        json.dump(proof, output, indent=2, allow_nan=False)
        output.write('\n')
    print(json.dumps({k: v for k, v in proof.items() if k != 'experiments'}, indent=2))


if __name__ == '__main__':
    main()
