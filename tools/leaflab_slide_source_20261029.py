"""Read only CRC-valid local members of the incomplete supplied slide ZIP."""
import hashlib
import mmap
from pathlib import Path, PurePosixPath
import re
import struct
import zlib

PREFIX = 'LeafLab_40_Page_Image_Concepts_2026-10-28/'
LIMIT = 16 * 1024**2


def recover(path, wanted):
    """Return selected complete bytes, without extraction or rewriting the ZIP."""
    result = {}
    with Path(path).open('rb') as stream, mmap.mmap(stream.fileno(), 0, access=mmap.ACCESS_READ) as raw:
        offset = 0
        while (offset := raw.find(b'PK\x03\x04', offset)) >= 0:
            at = offset
            offset += 4
            try:
                h = struct.unpack_from('<4s5H3I2H', raw, at)
                if h[9] > 512 or h[2] & 9 or h[3] not in (0, 8):
                    continue
                name = raw[at+30:at+30+h[9]].decode('utf-8')
                if not name.startswith(PREFIX):
                    continue
                name = name[len(PREFIX):]
                p = PurePosixPath(name)
                if p.is_absolute() or '..' in p.parts or '\\' in name or not wanted(name):
                    continue
                start = at+30+h[9]+h[10]
                end = start+h[7]
                if end > len(raw) or h[8] > LIMIT or h[7] > LIMIT:
                    continue
                if h[3] == 8:
                    inflater = zlib.decompressobj(-15)
                    body = inflater.decompress(raw[start:end], LIMIT+1)
                    if not inflater.eof or inflater.unused_data or inflater.unconsumed_tail:
                        continue
                else:
                    body = raw[start:end]
                if len(body) != h[8] or zlib.crc32(body) & 0xffffffff != h[6]:
                    continue
                if name in result:
                    raise ValueError('Duplicate recovered member')
                result[name] = bytes(body)
            except (UnicodeDecodeError, struct.error, zlib.error):
                continue
    return result


def section(text, heading):
    match = re.search(r'^## '+re.escape(heading)+r'\s*\n(.*?)(?=^## |\Z)', text, re.M | re.S)
    return match.group(1).strip() if match else ''


def outline(members):
    slides = []
    for number in range(1, 41):
        key = f'slide-specs/{number:02}.md'
        text = members[key].decode('utf-8')
        title = text.splitlines()[0].split(' — ', 1)[1]
        narration = section(text, 'Narration and timing').split('### Short route')[0].strip()
        match = re.search(r'Normal route: \*\*(\d+) words / ([\d.]+) seconds\*\* at 110 words per minute\.\s*(.*)', narration, re.S)
        slides.append(dict(number=number, title=title,
            route='main' if number <= 34 else 'backup',
            speaker=re.search(r'\*\*Speaker:\*\* ([^\n]+)', text).group(1),
            purpose=section(text, 'Purpose'),
            cues=[s[2:] for s in section(text, 'Memory cues').splitlines() if s.startswith('- ')],
            text=[s[2:] for s in section(text, 'Exact on-slide text').splitlines() if s.startswith('- ')],
            composition=section(text, 'Composition'),
            words=int(match.group(1)) if match else None,
            seconds=float(match.group(2)) if match else None,
            script=match.group(3).strip() if match else narration,
            source_member=key, source_sha256=hashlib.sha256(members[key]).hexdigest()))
    assert len(slides)==40 and all(s['title'] and s['text'] for s in slides)
    assert all(s['words'] is not None and s['seconds'] is not None for s in slides[:34])
    return dict(source_archive_complete=False,
        recovered_member_scope='Only complete length/CRC-verified local members',
        total_slides=40, main_slides=34, backup_slides=6,
        target_seconds=1380, demo_seconds=300, handover_seconds=60,
        narration_seconds=sum(s['seconds'] for s in slides[:34]),
        narration_words=sum(s['words'] for s in slides[:34]), slides=slides)
