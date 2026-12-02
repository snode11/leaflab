"""Deliver only the reviewed speaking files and notes-only editable deck."""

import hashlib
import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile


REPO = Path(__file__).resolve().parents[1]
ROOT = Path('/Users/virayatta/Library/Application Support/LeafLab-Presentation-20261029')
OUTPUT = ROOT / 'output'
DOWNLOADS = Path('/Users/virayatta/Downloads')
PROOF = ROOT / '.simple-scripts-20261102'
DECK = 'LeafLab_Simple_Scripts_50_Slides_2026-11-02.pptx'
SOURCE = DOWNLOADS / 'LeafLab_Updated_Editable_50_Slides_2026-11-02.pptx'
SOURCE_SHA = '5e1fa7026216d251b13e5fb532c070cd5f7e502838dbbf5ee196daebe6d1e043'
ARCHIVE = DOWNLOADS / 'LeafLab_Simple_Scripts_and_Presentation_2026-11-02.zip'
RECEIPT = PROOF / 'delivery.json'
NAMES = [DECK] + [f'LeafLab_Member_{m}_Simple_Script_2026-11-02.md' for m in (1, 2, 3)] + [
    'LeafLab_MEMORY_CUES_2026-11-02.md',
    'LeafLab_Demo_Cues_2026-11-02.md',
]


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

    def invalid(value):
        raise ValueError('Non-finite JSON value: ' + value)

    return json.loads(raw, object_pairs_hook=unique, parse_constant=invalid)


def main():
    for path in [ARCHIVE, RECEIPT] + [DOWNLOADS / name for name in NAMES]:
        if path.exists() or path.is_symlink():
            raise RuntimeError('Inspect existing delivery rather than overwrite: ' + str(path))
    source_bytes = SOURCE.read_bytes()
    assert sha(source_bytes) == SOURCE_SHA
    payloads = {name: (OUTPUT / name).read_bytes() for name in NAMES}
    payloads['00_START_HERE.md'] = (REPO / 'docs/SIMPLE_SCRIPTS_README_20261102.md').read_bytes()
    # The only changed package parts may be the fifty native speaker-note pages.
    # Slide visuals, diagrams, hidden state, chart/workbook, sources and fonts
    # remain the exact accepted objects, not a new approximation of the template.
    with ZipFile(SOURCE) as before, ZipFile(OUTPUT / DECK) as after:
        assert before.testzip() is None and after.testzip() is None
        assert set(before.namelist()) == set(after.namelist())
        changed = sorted(name for name in before.namelist() if before.read(name) != after.read(name))
        expected = sorted(f'ppt/notesSlides/notesSlide{i}.xml' for i in range(1, 51))
        assert changed == expected, changed
    assert sum(map(len, payloads.values())) < 6 * 1024**2
    manifest = {name: {'bytes': len(raw), 'sha256': sha(raw)} for name, raw in payloads.items()}
    prefix = 'LeafLab_Simple_Scripts_2026-11-02/'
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
    for name in NAMES:
        with (DOWNLOADS / name).open('xb') as target:
            target.write(payloads[name])
        assert (DOWNLOADS / name).read_bytes() == payloads[name]
    result = {
        'deck': str(DOWNLOADS / DECK), 'deck_bytes': len(payloads[DECK]),
        'deck_sha256': sha(payloads[DECK]), 'source_sha256': SOURCE_SHA,
        'changed_package_parts': changed,
        'all_non_note_parts_byte_identical': True,
        'archive': str(ARCHIVE), 'archive_bytes': ARCHIVE.stat().st_size,
        'archive_sha256': sha(ARCHIVE.read_bytes()), 'members': len(payloads) + 1,
        'payload_bytes': sum(map(len, payloads.values())),
        'all_members_byte_verified': True, 'manifest_strict_json_verified': True,
        'includes_app_runtime_models_or_datasets': False,
        'individual_files': [str(DOWNLOADS / name) for name in NAMES],
    }
    with RECEIPT.open('x') as target:
        json.dump(result, target, indent=2, allow_nan=False)
    assert strict_json(RECEIPT.read_bytes()) == result
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == '__main__':
    main()
