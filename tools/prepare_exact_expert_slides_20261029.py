"""Recover the supplied forty-page artwork without redrawing or altering pixels."""

import hashlib
import json
from pathlib import Path
import re

from PIL import Image, ImageChops


SOURCE = Path('/Users/virayatta/Downloads/LeafLab_Image_Review-2.pdf')
BUILD = Path('/Users/virayatta/Library/Application Support/LeafLab-Presentation-20261029/exact-expert-artwork')


def sha(body):
    return hashlib.sha256(body).hexdigest()


def image_frame(content):
    drawings = re.findall(r'q\s+([-+\d.]+)\s+0\s+0\s+([-+\d.]+)\s+([-+\d.]+)\s+([-+\d.]+)\s+cm\s*/\S+\s+Do', content)
    assert len(drawings) == 1, 'Expected one explicit image drawing, not the initial identity transform'
    width, height, left, bottom = map(float, drawings[0])
    assert 0 < width <= 960 and 0 < height <= 540 and left >= 0 and bottom >= 0
    assert left + width <= 960.001 and bottom + height <= 540.001
    return dict(left=left*4/3, top=(540-bottom-height)*4/3, width=width*4/3, height=height*4/3)


def main():
    from pypdf import PdfReader

    source_sha = sha(SOURCE.read_bytes())
    reader = PdfReader(SOURCE)
    assert len(reader.pages) == 40
    assert '40 image-generated' in reader.metadata.title
    BUILD.mkdir(mode=0o700, exist_ok=True)
    assert not BUILD.is_symlink()
    allowed = {'source.json', 'manifest.json'} | {f'page-{i:02}.webp' for i in range(1, 41)}
    assert not {p.name for p in BUILD.iterdir()} - allowed, 'Unexpected files in exact artwork directory'
    source_record = dict(path=str(SOURCE), sha256=source_sha, pages=40)
    source_marker = BUILD / 'source.json'
    if source_marker.exists():
        assert json.loads(source_marker.read_bytes()) == source_record
    else:
        assert not list(BUILD.iterdir()), 'Refuse an unbound partial extraction'
        with source_marker.open('x') as stream:
            json.dump(source_record, stream, indent=2)
    final_marker = BUILD / 'manifest.json'
    if final_marker.exists():
        old = json.loads(final_marker.read_bytes())
        assert old['source_sha256'] == source_sha and len(old['slides']) == 40
        for row in old['slides']:
            assert sha(Path(row['path']).read_bytes()) == row['sha256']
        print('Exact forty-page extraction already complete and unchanged; no regeneration.')
        return
    rows = []
    for i, page in enumerate(reader.pages, 1):
        assert tuple(float(x) for x in page.mediabox) == (0, 0, 960, 540)
        assert len(page.images) == 1
        image = page.images[0]
        original = image.image.convert('RGB')
        assert 1000 <= original.width <= 3000 and 500 <= original.height <= 2000
        assert abs(original.width/original.height-16/9) < .02
        frame = image_frame(page.get_contents().get_data().decode())
        path = BUILD / f'page-{i:02}.webp'
        if not path.exists():
            original.save(path, format='WEBP', lossless=True, method=6, exact=True)
        with Image.open(path) as recovered:
            recovered.load()
            assert recovered.size == original.size
            assert ImageChops.difference(original, recovered.convert('RGB')).getbbox() is None
        body = path.read_bytes()
        rows.append(dict(number=i, path=str(path), bytes=len(body), sha256=sha(body),
                         pixels_sha256=sha(original.tobytes()), width=original.width, height=original.height,
                         pdf_width=960, pdf_height=540,
                         frame=frame,
                         original_embedded_sha256=sha(image.data), pixel_identical=True))
        print(f'page {i:02}: {len(body)} bytes, exact pixels', flush=True)
    record = dict(source=str(SOURCE), source_sha256=source_sha,
                  source_title=reader.metadata.title, source_pages=40,
                  background='#F4F1E8', slides=rows,
                  extracted_bytes=sum(row['bytes'] for row in rows),
                  all_pixels_identical=True,
                  limitations='Original generated concept artwork, not authentic research photographs; image-based slide contents.')
    with final_marker.open('x') as stream:
        stream.write(json.dumps(record, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps({k: v for k, v in record.items() if k != 'slides'}, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
