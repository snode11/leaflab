"""Remove only this pack's verified, regenerable preview/layout intermediates."""
import hashlib
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
PRIVATE = Path('/Users/virayatta/Library/Application Support/LeafLab-Aligned-Team-Pack-20261102')
PREVIEWS = ROOT / 'tmp/pdfs/aligned-team-20261102'
DRAFTS = ['guide-before-layout2.pdf', 'guide-before-layout.pdf', 'guide-before-handover-sync.pdf',
          'guide-before-review.pdf', 'qa-before-layout2.pdf', 'qa-before-layout.pdf',
          'member1-layout-draft.pdf', 'member2-layout-draft.pdf', 'member3-layout-draft.pdf']


def main():
    receipt = PRIVATE / 'cleanup-receipt.json'
    if receipt.exists():
        raise FileExistsError('Cleanup already recorded; inspect its receipt instead.')
    proof = json.loads((PRIVATE / 'package-verification.json').read_text())
    archive = Path(proof['archive'])
    assert hashlib.sha256(archive.read_bytes()).hexdigest() == proof['sha256']
    for item, path in zip(proof['verification']['pdfs'], proof['pdfs']):
        assert hashlib.sha256(Path(path).read_bytes()).hexdigest() == item['sha256']
    pattern = re.compile(r'LeafLab_(?:Whole_Project_Team_Guide|Aligned_QA_Preparation|Member_[123]_Aligned_Story_Script)_2026-11-02-(?:review-)?\d+\.png')
    previews = list(PREVIEWS.iterdir())
    assert previews and all(p.is_file() and not p.is_symlink() and pattern.fullmatch(p.name) for p in previews)
    drafts = [PRIVATE / name for name in DRAFTS]
    assert all(p.is_file() and not p.is_symlink() for p in drafts)
    targets = previews + drafts
    inventory = [{'path': str(p), 'bytes': p.stat().st_size, 'sha256': hashlib.sha256(p.read_bytes()).hexdigest()} for p in targets]
    for path in targets:
        path.unlink()
    PREVIEWS.rmdir()
    report = {'removed_files': len(inventory), 'removed_bytes': sum(p['bytes'] for p in inventory),
              'recovery': 'Regenerate page previews from delivered PDFs. Superseded layout drafts are not retained; final outputs and source files remain.',
              'final_outputs_byte_verified_before_cleanup': True, 'files': inventory}
    with receipt.open('x') as handle:
        json.dump(report, handle, indent=2)
        handle.write('\n')
    print(json.dumps({k: v for k, v in report.items() if k != 'files'}))


if __name__ == '__main__':
    main()
