"""Once-only, bounded delivery of the verified deck and operating scripts."""

import hashlib
import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile


REPO = Path(__file__).resolve().parents[1]
ROOT = Path('/Users/virayatta/Library/Application Support/LeafLab-Presentation-20261029')
DOWNLOADS = Path('/Users/virayatta/Downloads')
OUTPUT = ROOT / 'output'
PROOF_DIR = ROOT / '.whole-demo-20261102.EkWwFL'
DECK = 'LeafLab_Updated_Editable_50_Slides_2026-11-02.pptx'
EXPECTED = '5e1fa7026216d251b13e5fb532c070cd5f7e502838dbbf5ee196daebe6d1e043'
ARCHIVE = DOWNLOADS / 'LeafLab_Demo_Presentation_Update_2026-11-02.zip'
RECEIPT = PROOF_DIR / 'delivery.json'
FONT_NAMES = (
    'Instrument-Sans-OFL.txt', 'Instrument-Serif-OFL.txt',
    'InstrumentSans-Bold.ttf', 'InstrumentSans-Medium.ttf',
    'InstrumentSans-Regular.ttf', 'InstrumentSans-SemiBold.ttf',
    'InstrumentSerif-Italic.ttf', 'InstrumentSerif-Regular.ttf',
)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def strict_json(raw):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError('Duplicate JSON key: ' + key)
            result[key] = value
        return result

    def invalid_constant(value):
        raise ValueError('Non-finite JSON constant: ' + value)

    return json.loads(raw, object_pairs_hook=unique, parse_constant=invalid_constant)


def main():
    # Refuse an ambiguous/repeated delivery before any output is opened.
    for path in (ARCHIVE, DOWNLOADS / DECK, RECEIPT):
        if path.exists() or path.is_symlink():
            raise RuntimeError('Already exists; inspect, do not repeat: ' + str(path))
    accepted = strict_json((ROOT / '.whole-presentation-20261102/verification.json').read_bytes())
    assert accepted['sha256'] == EXPECTED
    assert accepted['counts']['slides'] == 50 and accepted['main'] == 44
    assert accepted['hidden'] == [45, 46, 47, 48, 49, 50]
    assert accepted['originalChartWorkbookAndMediaByteIdentical'] is True
    assert accepted['nativeSlideStylingAndGeometryPreserved'] is True
    # Native PowerPoint exports have already been inspected. Confirm exact
    # all-slide custody without re-exporting or changing the presentation.
    baseline = ROOT / '.live-first-native-20261101/LeafLab_Live_First_Checked'
    changed = []
    for number in range(1, 51):
        current = (PROOF_DIR / 'LeafLab_Native_50' / f'Slide{number}.png').read_bytes()
        prior = (baseline / f'Slide{number}.png').read_bytes()
        assert current.startswith(b'\x89PNG\r\n\x1a\n')
        if current != prior:
            changed.append(number)
    assert changed == [41], changed
    deck = (OUTPUT / DECK).read_bytes()
    assert len(deck) == 4309681 and sha(deck) == EXPECTED
    payloads = {DECK: deck}
    for member in (1, 2, 3):
        name = f'LeafLab_Member_{member}_Speaking_Script_2026-11-02.md'
        payloads[name] = (OUTPUT / name).read_bytes()
    route = 'LeafLab_Demo_Operator_Route_2026-11-02.md'
    payloads[route] = (OUTPUT / route).read_bytes()
    payloads['READ_ME_FIRST.md'] = (REPO / 'docs/WHOLE_DEMO_PRESENTATION_RELEASE_20261102.md').read_bytes()
    with ZipFile(DOWNLOADS / 'LeafLab_Editable_Template_Proof_Pack_2026-10-29.zip') as expert:
        for name in FONT_NAMES:
            payloads['fonts/' + name] = expert.read('LeafLab_Proof_2026-10-29/fonts/' + name)
    assert sum(map(len, payloads.values())) < 6 * 1024**2
    manifest = {name: {'bytes': len(raw), 'sha256': sha(raw)}
                for name, raw in payloads.items()}
    prefix = 'LeafLab_Update_2026-11-02/'
    with ZipFile(ARCHIVE, 'x', compression=ZIP_DEFLATED, compresslevel=6) as archive:
        for name, raw in payloads.items():
            archive.writestr(prefix + name, raw)
        archive.writestr(prefix + 'MANIFEST.json', json.dumps(manifest, indent=2, allow_nan=False))
    with ZipFile(ARCHIVE) as archive:
        assert archive.testzip() is None
        assert len(archive.namelist()) == len(set(archive.namelist())) == len(payloads) + 1
        assert strict_json(archive.read(prefix + 'MANIFEST.json')) == manifest
        for name, raw in payloads.items():
            assert archive.read(prefix + name) == raw
    with (DOWNLOADS / DECK).open('xb') as target:
        target.write(deck)
    assert sha((DOWNLOADS / DECK).read_bytes()) == EXPECTED
    result = {
        'deck': str(DOWNLOADS / DECK), 'deck_bytes': len(deck), 'deck_sha256': EXPECTED,
        'archive': str(ARCHIVE), 'archive_bytes': ARCHIVE.stat().st_size,
        'archive_sha256': sha(ARCHIVE.read_bytes()), 'members': len(payloads) + 1,
        'payload_bytes': sum(map(len, payloads.values())),
        'all_members_byte_verified': True, 'manifest_strict_json_verified': True,
        'native_powerpoint_render_count': 50, 'native_changed_slides': changed,
        'includes_app_runtime_or_models': False,
    }
    with RECEIPT.open('x') as target:
        json.dump(result, target, indent=2, allow_nan=False)
    assert strict_json(RECEIPT.read_bytes()) == result
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == '__main__':
    main()
