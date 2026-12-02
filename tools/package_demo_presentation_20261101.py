"""Deliver only the verified editable deck, short scripts and compact proof."""
import hashlib
import json
from pathlib import Path
import shutil
from zipfile import ZipFile, ZIP_DEFLATED

ROOT = Path('/Users/virayatta/Library/Application Support/LeafLab-Presentation-20261029')
DECK = ROOT / 'output/LeafLab_Final_Editable_50_Slides_2026-11-01.pptx'
DEST = Path('/Users/virayatta/Downloads')
ARCHIVE = DEST / 'LeafLab_Final_Presentation_and_Scripts_2026-11-01.zip'
EXPECTED = '25d3ad83477c75541591f209f6bb435fbe489f6d7f57f4fd62ae9fc4db41b8fd'

def sha(data):
    return hashlib.sha256(data).hexdigest()

def main():
    proof_path = ROOT / 'final-demo-presentation-proof-20261101.json'
    proof = json.loads(proof_path.read_text())
    assert sha(DECK.read_bytes()) == EXPECTED == proof['sha256']
    assert proof['all50FinalNativeRendersMatchReviewed']
    assert proof['all50NotesMatch'] and proof['allSourcesRetained']
    paths = [DECK, *(ROOT / f'output/LeafLab_Member_{m}_Demo_Aligned_Script_2026-11-01.md' for m in (1, 2, 3)),
             ROOT / 'output/LeafLab_Demo_Operator_Route_2026-11-01.md',
             ROOT / 'output/LeafLab_Final_Read_Me_2026-11-01.md', proof_path]
    if ARCHIVE.exists() or (DEST / DECK.name).exists():
        raise RuntimeError('Delivery exists; inspect instead of overwriting or repeating')
    payloads = {p.name: p.read_bytes() for p in paths}
    assert sum(map(len, payloads.values())) < 6 * 1024**2
    manifest = {name: {'bytes': len(data), 'sha256': sha(data)} for name, data in payloads.items()}
    with ZipFile(ARCHIVE, 'x', compression=ZIP_DEFLATED, compresslevel=6) as out:
        for name, data in payloads.items():
            out.writestr('LeafLab_Final/' + name, data)
        out.writestr('LeafLab_Final/MANIFEST.json', json.dumps(manifest, indent=2))
    with ZipFile(ARCHIVE) as readback:
        assert readback.testzip() is None
        for name, data in payloads.items():
            assert readback.read('LeafLab_Final/' + name) == data
        assert json.loads(readback.read('LeafLab_Final/MANIFEST.json')) == manifest
    # One intentional standalone delivery copy; the ZIP is the sharing pack.
    with DECK.open('rb') as source, (DEST / DECK.name).open('xb') as target:
        shutil.copyfileobj(source, target)
    assert sha((DEST / DECK.name).read_bytes()) == EXPECTED
    receipt = {'deck': str(DEST / DECK.name), 'deck_bytes': DECK.stat().st_size,
               'deck_sha256': EXPECTED, 'archive': str(ARCHIVE),
               'archive_bytes': ARCHIVE.stat().st_size, 'archive_sha256': sha(ARCHIVE.read_bytes()),
               'payload_files': len(payloads), 'archive_members': len(payloads) + 1,
               'payload_hash_readback': True, 'zip_integrity': True}
    with (ROOT / 'delivery-20261101.json').open('x') as target:
        json.dump(receipt, target, indent=2)
    print(json.dumps(receipt))

if __name__ == '__main__':
    main()
