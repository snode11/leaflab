"""Small original-photo/retained-response package; no model or server imports."""
import base64
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import sys

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
BUILD = Path('/Users/virayatta/Library/Application Support/LeafLab-Presentation-20261029/.botanical-polish-20261104.WeDFT8')
WORKSHOP = Path('/Users/virayatta/Library/Application Support/LeafLab-Counterexample-20261030')
ARCHIVE = Path('/Users/virayatta/Downloads/LeafLab_Open_Demo_Expert_Commission_2026-10-30.zip')
DECOR = Path('/Users/virayatta/.codex/generated_images/019fcd51-bb70-75a1-8c49-a212ee7e09a8/exec-fad34f15-431d-4392-838b-34a9b6b8d9ea.png')
PINS = {
    'A': ('flowers_fixed:ordinary:17', '4567916acdc75fb71ab650c79a5c12a4d83fd786c342664f59e88c40b548d41e'),
    'B': ('flowers_fixed:view_matched:17', 'b61d25a51d2f803040626f876c0a39963330d623939f2016fb82bc7a7fde5cfd'),
}
SELECT = [
    ('pink-primrose', 6736, 'c5a356765b1a4fcbaa9b150f12a86d35',
     'Primary attractive success photograph; use original for cover or closing. Selected previously seen training-reference success, not unseen accuracy evidence.'),
    ('pocket-orchid', 5091, '787df4986bca4f9e97474fb533f1d6be',
     'Alternative crisp vertical success photograph; use original in a portrait frame. This uploaded photo exactly matches a catalogue training reference; do not call it unseen.'),
    ('artichoke', 4103, '6d72e0bb067f4d6fa0e5a70da095ec6c',
     'Strong saved recognition, but less suitable as a floral hero. Optional selected demo success; training-reference exposure stays visible.'),
]


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def strict(raw):
    def unique(items):
        out = {}
        for key, value in items:
            if key in out:
                raise ValueError('Duplicate JSON key')
            out[key] = value
        return out
    def reject(value):
        raise ValueError('Non-finite JSON: ' + value)
    return json.loads(raw, object_pairs_hook=unique, parse_constant=reject)


def emit(path, raw):
    if path.exists():
        if path.read_bytes() != raw:
            raise ValueError('Conflicting partial asset: ' + str(path))
        return
    with path.open('xb') as handle:
        handle.write(raw)


def main():
    target = BUILD / 'selected-assets.json'
    if target.exists():
        raise FileExistsError('Existing package must be inspected, never overwritten')
    assets = BUILD / 'assets'
    assets.mkdir(exist_ok=True)
    module_path = ROOT / 'docs/expert_demo_handoff/2026-10-30-ambitious/RUN_REVIEW.py'
    spec = importlib.util.spec_from_file_location('leaflab_readonly_packet', module_path)
    reader = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(reader)
    packet = reader.Packet(archive=ARCHIVE)
    try:
        catalogue_path = packet.mapping['api']['/api/demo/field-guide/catalog']['file']
        catalogue = next(task for task in packet.json(catalogue_path)['tasks'] if task['task_id'] == 'flowers')
        photos = []
        for slug, number, request_id, role in SELECT:
            reference = next(row for row in catalogue['references'] if row['id'] == f'flower-reference-{number}')
            assert reference['split'] == 'train'
            member = packet.mapping['api'][reference['image_url']]['file']
            raw = packet.read(member)
            width, height = Image.open(io.BytesIO(raw)).size
            receipt_path = WORKSHOP / (request_id + '.json')
            receipt_raw = receipt_path.read_bytes()
            receipt = strict(receipt_raw)
            assert receipt['status'] == 'completed' and receipt['request']['kind'] == 'original'
            assert receipt['id'] == receipt['result']['request_id'] == request_id
            assert receipt['source_sha256'] == receipt['input_sha256'] == sha(raw)
            assert receipt['dimensions'] == [width, height]
            assert receipt['result']['execution']['teacher_forward_calls'] == 0
            assert receipt['result']['execution']['student_forward_calls'] == 2
            projection = {'request_id': request_id, 'source_id': receipt['request']['case_id'],
                          'source_sha256': sha(raw), 'reference': reference['display_name'],
                          'exposure': 'training_reference', 'models': {}}
            for arm, pin in PINS.items():
                model = receipt['result']['models'][arm]
                assert (model['model']['id'], model['model']['checkpoint_sha256']) == pin
                probabilities = model['prediction']['probabilities']
                winner = model['prediction']['class_id']
                assert len(probabilities) == 102 and abs(sum(probabilities) - 1) < .001
                assert winner == reference['class_id'] == max(range(102), key=probabilities.__getitem__)
                assert model['prediction']['display_name'] == reference['display_name']
                projection['models'][arm] = {'model': model['model'], 'prediction': model['prediction'],
                    'score': probabilities[winner], 'score_scope': 'Uncalibrated class score, not certainty or accuracy'}
            photo_path = assets / (slug + '.jpg')
            emit(photo_path, raw)
            projected_path = assets / (slug + '-response.json')
            emit(projected_path, (json.dumps(projection, indent=2, ensure_ascii=False, allow_nan=False) + '\n').encode())
            photos.append({'id': slug, 'path': str(photo_path), 'sha256': sha(raw), 'width': width,
                'height': height, 'reference': reference['display_name'], 'exposure': 'training_reference',
                'credit': reference['credit'], 'source': {'archive': str(ARCHIVE), 'member': member,
                    'catalogue': catalogue_path, 'reference_id': reference['id']},
                'role': role, 'savedResponse': {'path': str(projected_path), 'requestId': request_id,
                    'originalReceipt': str(receipt_path), 'receiptSha256': sha(receipt_raw),
                    'models': {a: {'id': PINS[a][0], 'checkpointSha256': PINS[a][1],
                        'prediction': projection['models'][a]['prediction']['display_name'],
                        'classId': reference['class_id'], 'score': projection['models'][a]['score']} for a in PINS}}})
        decor_raw = DECOR.read_bytes()
        with Image.open(io.BytesIO(decor_raw)) as illustration:
            assert illustration.mode == 'RGBA'
            low_alpha, high_alpha = illustration.getchannel('A').getextrema()
            assert low_alpha == 0 and high_alpha >= 240
            decor_size = list(illustration.size)
        decor_path = assets / 'decorative-primrose-engraving.png'
        emit(decor_path, decor_raw)
        manifest = {'schema': 'leaflab.botanical-refinement-assets.v1', 'photos': photos,
            'decoration': {'path': str(decor_path), 'sha256': sha(decor_raw), 'dimensions': decor_size,
                'role': 'AI-generated decorative botanical illustration, never an input photograph, model explanation or evidence.',
                'tool': 'Built-in image generation', 'original': str(DECOR),
                'placement': 'Small outer-margin or chapter-divider accent. Keep original theme and all scientific graphics; do not use as a slide background or a substitute flower result.',
                'prompt': 'Transparent primrose sprig; archival forest-green engraving with lilac/pink/terracotta hand-tint, three blooms, buds and leaves; no text, shadows, frame or paper background.'},
            'selection': {'strategy': 'Visually attractive selected examples with genuine correct saved A17/B17 outputs',
                'population': 'Previously seen Oxford Flowers102 training-reference photographs',
                'not_claimed': ['unseen-image performance', 'representative success frequency', 'accuracy from these examples',
                    'improvement for every flower', 'class score as calibrated confidence'],
                'aggregate': 'Official full-test study and existing corrections/regressions remain unchanged'},
            'new_training': False, 'new_inference': False, 'demo_changed': False}
        emit(target, (json.dumps(manifest, indent=2, ensure_ascii=False, allow_nan=False) + '\n').encode())
        print(json.dumps({'manifest': str(target), 'photos': len(photos),
            'selected': [{'id': p['id'], 'dimensions': [p['width'], p['height']],
                'A': p['savedResponse']['models']['A']['score'], 'B': p['savedResponse']['models']['B']['score']} for p in photos],
            'decoration': str(decor_path)}, indent=2))
    finally:
        packet.close()


def captures():
    """Project exact saved preprocessing captures, never regenerate crop pixels."""
    manifest = strict((BUILD / 'selected-assets.json').read_bytes())
    source = next(photo for photo in manifest['photos'] if photo['id'] == 'pink-primrose')
    raw = Path(source['savedResponse']['originalReceipt']).read_bytes()
    assert sha(raw) == source['savedResponse']['receiptSha256']
    receipt = strict(raw)
    assert receipt['source_sha256'] == source['sha256']
    models = receipt['result']['models']
    rows = []
    for i, (a, b) in enumerate(zip(models['A']['views'], models['B']['views'])):
        assert a['index'] == b['index'] == i
        assert a['bounds'] == b['bounds'] and a['rgb_sha256'] == b['rgb_sha256']
        png = base64.b64decode(a['data_base64'], validate=True)
        png_b = base64.b64decode(b['data_base64'], validate=True)
        assert png == png_b
        with Image.open(io.BytesIO(png)) as image:
            assert image.size == (224, 224)
            assert sha(image.convert('RGB').tobytes()) == a['rgb_sha256']
        name = 'overview' if i == 0 else f'detail-{i:02}'
        target = BUILD / 'assets' / ('pink-primrose-' + name + '.png')
        emit(target, png)
        rows.append({'index': i, 'name': name, 'path': str(target), 'sha256': sha(png),
            'rgbSha256': a['rgb_sha256'], 'width': 224, 'height': 224, 'bounds': a['bounds']})
    assert len(rows) == 10 and rows[0]['bounds'] == [0, 0, source['width'], source['height']]
    value = {'schema': 'leaflab.retained-input-illustration.v1', 'source': source,
        'requestId': receipt['id'], 'views': rows,
        'scope': 'Exact retained A17/B17 student preprocessing captures from a known training-reference photograph. Illustrative pipeline example, not official-test evidence or actual 448x448 teacher captures.',
        'new_training': False, 'new_inference': False, 'reconstructed_pixels': False}
    target = BUILD / 'teaching-inputs.json'
    emit(target, (json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False) + '\n').encode())
    print(json.dumps({'manifest': str(target), 'exact_saved_captures': len(rows),
        'bounds': [row['bounds'] for row in rows], 'teacher_captures_invented': False}, indent=2))


def test_example():
    """Retain an attractive existing correction with its exact saved identity."""
    prefix = Path('/Users/virayatta/Library/Application Support/LeafLab-Presenter-Live-20261029-final/demo')
    data_raw = (prefix / 'data/demo-data.json').read_bytes()
    data = strict(data_raw)
    case = next(item for item in data['flowers']['cases'] if item['id'] == 'flowers-254')
    photo_raw = (prefix / case['image']['url']).read_bytes()
    assert sha(photo_raw) == case['image']['sha256']
    assert case['reference']['display_name'] == 'water lily' and case['outcome'] == 'correction'
    for arm, pin in PINS.items():
        model = case['models'][arm]
        assert (model['model']['id'], model['model']['checkpoint_sha256']) == pin
        assert len(model['prediction']['probabilities']) == 102
    assert not case['models']['A']['referenceMatch'] and case['models']['B']['referenceMatch']
    path = BUILD / 'assets/water-lily-test-254.jpg'
    emit(path, photo_raw)
    value = {'schema': 'leaflab.selected-test-example.v1', 'id': case['id'], 'path': str(path),
        'sha256': sha(photo_raw), 'width': case['image']['width'], 'height': case['image']['height'],
        'reference': case['reference'], 'outcome': case['outcome'],
        'models': {arm: {'model': case['models'][arm]['model'],
            'prediction': {key: case['models'][arm]['prediction'][key] for key in ['class_id', 'display_name']},
            'raw_top_score': case['models'][arm]['topScore'], 'reference_match': case['models'][arm]['referenceMatch']}
            for arm in PINS},
        'credit': case['credit'], 'rights': case['rights'], 'sourceUrl': case.get('sourceUrl'),
        'publisherUrl': case.get('publisherUrl'), 'sourceMetadata': str(prefix / 'data/demo-data.json'),
        'sourceMetadataSha256': sha(data_raw), 'requestId': case.get('requestId'),
        'role': 'Attractive selected previously examined official-test correction. Exact saved A17 Siam tulip versus B17 Water lily; same photo, no invented scores. This selected example does not estimate success frequency, and its top scores are uncalibrated.',
        'displayScope': 'Selected saved example / official-test photo 254',
        'scope': 'Presentation illustration only. No native input captures for this case are asserted, no crop manipulation result is inferred, and it is not automatically added to the running demo.',
        'new_training': False, 'new_inference': False, 'demo_changed': False}
    emit(BUILD / 'selected-test-example.json', (json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False) + '\n').encode())
    print(json.dumps({key: value[key] for key in ['id', 'path', 'sha256', 'outcome', 'models', 'role']}, indent=2))


def demo_pair():
    """Original/covered-pixel pair from existing completed executions only."""
    manifest = strict((BUILD / 'selected-assets.json').read_bytes())
    source = next(photo for photo in manifest['photos'] if photo['id'] == 'pink-primrose')
    ids = ['c5a356765b1a4fcbaa9b150f12a86d35', '47d32172083b4263a7c1802a8347ce85']
    rows = []
    for index, identifier in enumerate(ids):
        raw = (WORKSHOP / (identifier + '.json')).read_bytes()
        row = strict(raw)
        assert row['id'] == row['result']['request_id'] == identifier and row['status'] == 'completed'
        assert row['source_sha256'] == source['sha256'] and row['request']['case_id'] == 'reference-6736'
        assert row['request']['kind'] == ('original' if index == 0 else 'cover')
        assert row['request']['bounds'] == (None if index == 0 else [188, 125, 563, 375])
        pixels = (WORKSHOP / (identifier + '.input')).read_bytes()
        assert sha(pixels) == row['input_sha256']
        with Image.open(io.BytesIO(pixels)) as image:
            assert list(image.size) == row['dimensions'] == [750, 500]
            assert sha(image.convert('RGB').tobytes()) == row['rgb_sha256']
        filename = 'primrose-demo-original.jpg' if index == 0 else 'primrose-demo-centre-covered.png'
        target = BUILD / 'assets' / filename
        emit(target, pixels)
        models = {}
        for arm, pin in PINS.items():
            model = row['result']['models'][arm]
            assert (model['model']['id'], model['model']['checkpoint_sha256']) == pin
            assert model['prediction']['class_id'] == 0 and model['prediction']['display_name'] == 'pink primrose'
            models[arm] = {'model': model['model'], 'classId': 0, 'className': 'pink primrose',
                'classScore': model['prediction']['probabilities'][0]}
        rows.append({'requestId': identifier, 'receiptPath': str(WORKSHOP / (identifier + '.json')),
            'receiptSha256': sha(raw), 'kind': row['request']['kind'], 'bounds': row['request']['bounds'],
            'path': str(target), 'inputSha256': sha(pixels), 'models': models})
    value = {'schema': 'leaflab.selected-input-experiment.v1', 'source': source, 'records': rows,
        'scope': 'Selected previously examined training-reference input experiment, not an unseen test, robustness benchmark, calibrated confidence comparison or evidence that all edited inputs remain correct.',
        'observation': 'Both saved labels remain Pink primrose. After a centre cover A class score is 0.5008832812309265 and B is 0.9296271204948425; the original score is 0.9999997019767761 for both. No new model execution.',
        'boundsMeaning': 'Saved centre cover [188,125,563,375] of the750x500 source; outside pixels remain unchanged, the selected rectangle uses gray128.',
        'new_training': False, 'new_inference': False, 'demo_changed': False}
    emit(BUILD / 'demo-input-pair.json', (json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False) + '\n').encode())
    print(json.dumps({'manifest': str(BUILD / 'demo-input-pair.json'),
        'ids': ids, 'observation': value['observation'], 'new_inference': False}, indent=2))


if __name__ == '__main__':
    if '--captures' in sys.argv:
        captures()
    elif '--test-example' in sys.argv:
        test_example()
    elif '--demo-pair' in sys.argv:
        demo_pair()
    else:
        main()
