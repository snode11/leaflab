"""Small model-neutral visual judging packets; no inference or source copies."""
import io
import json
from pathlib import Path
import re

from PIL import Image, ImageOps


def write_packet(pool, image_reader, output, *, maximum_bytes=64*1024**2):
    """Publish fresh bounded previews, explicitly not original-image copies.

    The caller resolves neutral IDs privately through the sealed pool map.
    No condition/source/rank/score is ever published into this packet. On
    failure the partial directory remains but lacks the completion packet.
    """
    output = Path(output)
    if output.exists() or output.is_symlink():
        raise ValueError('Judging packet already exists; inspect it, do not overwrite.')
    if type(pool) is not list or len(pool) > 120 or type(maximum_bytes) is not int or maximum_bytes <= 0:
        raise ValueError('Invalid bounded judging pool.')
    public = []
    seen = set()
    for row in pool:
        jid = row.get('judgment_id') if type(row) is dict else None
        if (type(jid) is not str or re.fullmatch('[A-Za-z0-9_-]{1,64}', jid) is None
                or jid in seen or row.get('query_id') not in [f'Q{i:02}' for i in range(1,13)]
                or type(row.get('text')) is not str or type(row.get('predicates')) is not list
                or not all(type(p) is str for p in row['predicates'])):
            raise ValueError('Invalid or duplicate neutral pool identity.')
        seen.add(jid)
        public.append({k: row[k] for k in ('judgment_id','query_id','text','predicates')})
    output.mkdir(mode=0o700)
    used = 0
    for row in public:
        data = image_reader(row['judgment_id'])
        if type(data) is not bytes or not 0 < len(data) <= 8*1024**2:
            raise ValueError('Invalid preview bytes.')
        with Image.open(io.BytesIO(data)) as source:
            if source.width*source.height > 20_000_000 or getattr(source,'n_frames',1) != 1:
                raise ValueError('Invalid bounded preview.')
            source.load()
            image = ImageOps.exif_transpose(source).convert('RGB')
            image.thumbnail((640,640))
            clean = Image.new('RGB',image.size)
            clean.paste(image)
            encoded = io.BytesIO()
            clean.save(encoded,format='JPEG',quality=95)
        raw = encoded.getvalue()
        if used + len(raw) > maximum_bytes:
            raise ValueError('Judging packet size bound reached.')
        filename = row['judgment_id']+'.jpg'
        with (output/filename).open('xb') as stream:
            stream.write(raw)
        used += len(raw)
        row.update(image=filename,display_size=list(clean.size))
    packet = dict(schema_version=1,scope='AI-assisted neutral source-only judging previews',
                  original_images=False,items=public)
    raw = (json.dumps(packet,ensure_ascii=False,indent=2,allow_nan=False)+'\n').encode()
    if used + len(raw) > maximum_bytes:
        raise ValueError('Judging packet size bound reached.')
    with (output/'packet.json').open('xb') as stream:
        stream.write(raw)
    return dict(image_count=len(public),bytes=used+len(raw),packet=str(output/'packet.json'))
