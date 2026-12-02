"""Prepare only validated small source metadata/references; reuse photos in place."""
import hashlib
import json
from pathlib import Path
import zipfile

from leaflab_slide_source_20261029 import recover, outline

ROOT=Path(__file__).resolve().parents[1]
BUILD=Path('/Users/virayatta/Library/Application Support/LeafLab-Presentation-20261029')
SOURCE=Path('/Users/virayatta/Downloads/LeafLab_40_Page_Image_Concepts_2026-10-28.zip')
BUNDLE=Path('/Users/virayatta/Library/Application Support/LeafLab-Presenter-Live-20261029-final')


def main():
    assert not BUILD.exists(),'Inspect existing preparation before recovery'
    members=recover(SOURCE,lambda n:n.startswith('slide-specs/') and n.endswith('.md') or n in ('DATA_BINDINGS.json','CONTACT_SHEET.png','slide-images/23.png','slide-images/28.png','slide-images/34.png'))
    plan=outline(members)
    assert plan['narration_seconds']==1020 and plan['narration_words']==1870
    manifest=json.loads((BUNDLE/'PRESENTER_ASSETS.json').read_bytes())
    photos={}
    for row in manifest['files']:
        if Path(row['path']).suffix in ('.png','.jpg','.jpeg','.webp'):
            p=BUNDLE/row['path'];b=p.read_bytes()
            assert len(b)==row['bytes'] and hashlib.sha256(b).hexdigest()==row['sha256']
            photos[row['path']]=dict(path=str(p),sha256=row['sha256'],bytes=row['bytes'])
    BUILD.mkdir(mode=0o700)
    for name,body in members.items():
        p=BUILD/'source-reference'/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(body)
    (BUILD/'outline.json').write_text(json.dumps(plan,ensure_ascii=False,allow_nan=False,indent=2)+'\n')
    (BUILD/'photos.json').write_text(json.dumps(photos,indent=2)+'\n')
    record=dict(source_archive=str(SOURCE),source_archive_sha256=hashlib.sha256(SOURCE.read_bytes()).hexdigest(),source_archive_complete=False,
        recovered_selected_files=len(members),recovered_selected_bytes=sum(map(len,members.values())),
        files=[dict(path=n,bytes=len(b),sha256=hashlib.sha256(b).hexdigest()) for n,b in sorted(members.items())],
        reused_photos=len(photos),no_photo_or_weight_copy=True)
    (BUILD/'source-recovery.json').write_text(json.dumps(record,indent=2)+'\n')
    print(json.dumps({k:v for k,v in record.items() if k!='files'},indent=2))
    print('PHOTOS',json.dumps(list(photos)[:24]))


if __name__=='__main__':main()
