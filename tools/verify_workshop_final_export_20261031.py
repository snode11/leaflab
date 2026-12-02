"""Check the corrected export snapshot and exact transformed pixels, without models."""
import io
import json
from datetime import datetime, timezone

from PIL import Image, ImageOps

from verify_workshop_scan_zoom_20261031 import ROOT, strict, sha


def main():
    target = ROOT / 'scan-zoom-final-export.json'
    proof_path = ROOT / 'scan-zoom-final-export-proof.json'
    assert not proof_path.exists(), 'Do not overwrite completed verification.'
    raw = target.read_bytes()
    payload = strict(raw)
    prior = strict((ROOT / 'scan-zoom-export-proof.json').read_bytes())
    assert prior['verified'] is True
    rows = payload['results']
    assert len(rows) == 46 and payload['state']['used'] == 46
    assert payload['state']['limit'] == 64 and payload['state']['remaining'] == 18
    receipts = []
    for row in rows:
        data = (ROOT / (row['id'] + '.json')).read_bytes()
        assert row == strict(data) and row['status'] == 'completed'
        receipts.append({'id': row['id'], 'bytes': len(data), 'sha256': sha(data)})
    for before, after in zip(prior['experiments'], payload['declared_experiments']):
        assert before['kind'] == after['protocol']['kind']
        assert before['count'] == after['measurements']['completed'] == after['measurements']['total']
        for expected, step in zip(before['steps'], after['measurements']['steps']):
            assert all(step[k] == v for k, v in expected.items())
    context = payload['experiment_context']
    assert context['schema'] == 'leaflab.experiment-context.v1'
    assert context['draft'] == payload['declared_experiments'][1]['protocol']
    assert context['selected_step'] == 'zoom-20' and context['active_experiment_index'] == 1
    assert context['draft_measurements'] == payload['declared_experiments'][1]['measurements']
    assert context['draft_measurements']['completed'] == 5
    original = next(r for r in rows if r['request'] == {'case_id': 'flowers-74', 'kind': 'original', 'bounds': None})
    with Image.open(io.BytesIO((ROOT / (original['id'] + '.input')).read_bytes())) as opened:
        source = ImageOps.exif_transpose(opened).convert('RGB')
    by_id = {r['id']: r for r in rows}
    checked = 0
    for experiment in prior['experiments']:
        for step in experiment['steps']:
            row = by_id[step['row_id']]
            if row['request']['kind'] == 'control':
                continue
            bounds = row['request']['bounds']
            if row['request']['kind'] == 'crop':
                expected = source.crop(tuple(bounds))
            else:
                assert row['request']['kind'] == 'cover'
                expected = source.copy()
                expected.paste((128, 128, 128), tuple(bounds))
            with Image.open(ROOT / (row['id'] + '.input')) as actual:
                assert actual.size == expected.size
                assert actual.convert('RGB').tobytes() == expected.tobytes()
            checked += 1
    assert checked == 13
    proof = dict(schema='leaflab.scan-zoom-final-export-proof.v1', verified=True,
                 created=datetime.now(timezone.utc).isoformat(), export_bytes=len(raw), export_sha256=sha(raw),
                 strict_json=True, receipt_count=46, transformed_inputs_pixel_exact=13,
                 current_snapshot_measurements=True, selection_context_exact=True,
                 browser_fixture='One completed zoom receipt omitted from the screen cache only; full export retained 5/5.',
                 prior_full_verification='scan-zoom-export-proof.json',
                 no_new_native_calls=True, receipts=receipts)
    with proof_path.open('x') as output:
        json.dump(proof, output, indent=2, allow_nan=False)
        output.write('\n')
    print(json.dumps({k: v for k, v in proof.items() if k != 'receipts'}, indent=2))


if __name__ == '__main__':
    main()
