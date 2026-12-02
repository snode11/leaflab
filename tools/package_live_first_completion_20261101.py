"""Once-only delivery after actual app and native presentation acceptance."""
import hashlib
import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path('/Users/virayatta/Library/Application Support/LeafLab-Presentation-20261029')
REPO = Path(__file__).resolve().parents[1]
DOWNLOADS = Path('/Users/virayatta/Downloads')
PROOF = ROOT / '.live-first-native-20261101/final-acceptance.json'
DECK_NAME = 'LeafLab_Ready_Editable_50_Slides_2026-11-01.pptx'
ARCHIVE = DOWNLOADS / 'LeafLab_Ready_Demo_and_Presentation_2026-11-01.zip'
EXPECTED = '5318644dae461d30099a45437648748c84dfd58eda99b7383fd91191aaff9dbb'
TEMPLATE = DOWNLOADS / 'LeafLab_Editable_Template_Proof_Pack_2026-10-29.zip'
FONT_NAMES = ('Instrument-Sans-OFL.txt', 'Instrument-Serif-OFL.txt',
              'InstrumentSans-Bold.ttf', 'InstrumentSans-Medium.ttf',
              'InstrumentSans-Regular.ttf', 'InstrumentSans-SemiBold.ttf',
              'InstrumentSerif-Italic.ttf', 'InstrumentSerif-Regular.ttf')


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def main():
    proof = json.loads(PROOF.read_text())
    assert proof['demo_ready'] is True
    assert proof['actual_tomato_whole_and_crop'] is True
    assert proof['actual_flowers_pair'] is True
    assert proof['cross_task_retention'] is True
    assert proof['all_prior_74_flower_conditions_unchanged'] is True
    assert proof['final_review_open_p1_p2'] == [0, 0]
    assert proof['native_ppt_sha256'] == EXPECTED
    candidate = Path(proof['native_ppt_candidate'])
    deck = candidate.read_bytes()
    assert sha(deck) == EXPECTED
    if ARCHIVE.exists() or (DOWNLOADS / DECK_NAME).exists():
        raise RuntimeError('Delivery already exists. Inspect its receipt; do not overwrite or duplicate.')
    payloads = {DECK_NAME: deck}
    for member in (1, 2, 3):
        name = f'LeafLab_Member_{member}_Live_First_Script_2026-11-01.md'
        text = (ROOT / 'output' / name).read_text()
        old = 'Companion to the new private editable candidate.'
        assert text.count(old) == 1
        text = text.replace(old, 'Companion to ' + DECK_NAME + '.')
        payloads[name] = text.encode()
    payloads['DEMO_STEP_BY_STEP.md'] = (REPO / 'docs/LIVE_FIRST_OPERATOR_GUIDE_20261101.md').read_bytes()
    payloads['READ_ME_FIRST.md'] = (REPO / 'docs/LIVE_FIRST_RELEASE_README_20261101.md').read_bytes()
    payloads['VERIFICATION.json'] = PROOF.read_bytes()
    # Reuse the expert's supplied fonts/licenses; no download or expanded tree.
    with ZipFile(TEMPLATE) as template:
        fonts = {name: template.read('LeafLab_Proof_2026-10-29/fonts/' + name)
                 for name in FONT_NAMES}
    assert sum(map(len, fonts.values())) < 256 * 1024
    payloads.update({'fonts/' + name: raw for name, raw in fonts.items()})
    for item in proof.get('screenshots', []):
        file = Path(item['path'])
        raw = file.read_bytes()
        assert sha(raw) == item['sha256']
        assert file.suffix == '.png' and not file.is_symlink()
        payloads['screenshots/' + file.name] = raw
    assert sum(map(len, payloads.values())) < 12 * 1024**2
    manifest = {name: {'bytes': len(raw), 'sha256': sha(raw)} for name, raw in payloads.items()}
    with ZipFile(ARCHIVE, 'x', compression=ZIP_DEFLATED, compresslevel=6) as archive:
        for name, raw in payloads.items():
            archive.writestr('LeafLab_Ready/' + name, raw)
        archive.writestr('LeafLab_Ready/MANIFEST.json', json.dumps(manifest, indent=2))
    with ZipFile(ARCHIVE) as archive:
        assert archive.testzip() is None
        assert len(archive.namelist()) == len(payloads) + 1
        for name, raw in payloads.items():
            assert archive.read('LeafLab_Ready/' + name) == raw
        assert json.loads(archive.read('LeafLab_Ready/MANIFEST.json')) == manifest
    with (DOWNLOADS / DECK_NAME).open('xb') as target:
        target.write(deck)
    assert sha((DOWNLOADS / DECK_NAME).read_bytes()) == EXPECTED
    receipt = {'deck': str(DOWNLOADS / DECK_NAME), 'deck_sha256': EXPECTED,
               'deck_bytes': len(deck), 'archive': str(ARCHIVE),
               'archive_bytes': ARCHIVE.stat().st_size, 'archive_sha256': sha(ARCHIVE.read_bytes()),
               'members': len(payloads) + 1, 'all_payloads_byte_verified': True}
    with (ROOT / '.live-first-native-20261101/delivery.json').open('x') as target:
        json.dump(receipt, target, indent=2)
    print(json.dumps(receipt))


if __name__ == '__main__':
    main()
