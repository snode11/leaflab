"""Readable, source-checked PDF copies of the already-approved member scripts."""

import hashlib
import html
import json
import re
import subprocess
from pathlib import Path
from zipfile import ZipFile

from pypdf import PdfReader
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    BaseDocTemplate, Frame, HRFlowable, KeepTogether, PageBreak,
    PageTemplate, Paragraph, Spacer,
)


REPO = Path(__file__).resolve().parents[1]
DOWNLOADS = Path('/Users/virayatta/Downloads')
OUTPUT = REPO / 'output/pdf'
TEMP = REPO / 'tmp/pdfs/member-scripts-20261102'
FONT = Path('/Users/virayatta/Library/Fonts')
POPPLER = Path('/Users/virayatta/.cache/codex-runtimes/codex-primary-runtime/dependencies/bin/override')
FOREST = colors.HexColor('#214C3D')
INK = colors.HexColor('#26362F')
MUTED = colors.HexColor('#51645A')
LILAC = colors.HexColor('#EEE8F4')
RULE = colors.HexColor('#D8DED6')


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def clean(text):
    # Match the approved words; use portable ASCII hyphens in the PDF.
    return text.translate(str.maketrans({'–': '-', '—': '-', '‑': '-', '\u00a0': ' '}))


def markup(text):
    escaped = html.escape(clean(text))
    return re.sub(r'\*\*(.+?)\*\*', r'<b>\1</b>', escaped)


def normalize(text):
    return re.sub(r'\s+', ' ', clean(text).replace('**', '')).strip()


def styles():
    common = dict(fontName='Instrument', textColor=INK, alignment=TA_LEFT, allowWidows=0, allowOrphans=0)
    return {
        'title': ParagraphStyle('title', fontName='InstrumentSerif', fontSize=30, leading=34, textColor=FOREST, spaceAfter=12),
        'h2': ParagraphStyle('h2', fontName='InstrumentBold', fontSize=16, leading=21, textColor=FOREST, spaceBefore=15, spaceAfter=10, keepWithNext=True),
        'h3': ParagraphStyle('h3', fontName='InstrumentSerif', fontSize=22, leading=26, textColor=FOREST, spaceAfter=9, keepWithNext=True),
        'body': ParagraphStyle('body', **common, fontSize=11.5, leading=16, spaceAfter=9),
        'cue': ParagraphStyle('cue', **common, fontSize=11.5, leading=16, backColor=LILAC, borderPadding=8, spaceBefore=1, spaceAfter=14),
        'say': ParagraphStyle('say', **common, fontSize=14, leading=20, spaceAfter=11),
        'direction': ParagraphStyle('direction', **common, fontSize=11.5, leading=16, spaceAfter=8),
        'optional': ParagraphStyle('optional', fontName='Instrument', fontSize=11, leading=15.5, textColor=MUTED, spaceAfter=8),
    }


def paragraphs(block):
    return [' '.join(p.strip() for p in para.splitlines()) for para in re.split(r'\n\s*\n', block.strip()) if para.strip()]


def paragraph(text, sty):
    if text.startswith('**Remember:**'):
        kind = 'cue'
    elif text.startswith('**Say:**'):
        kind = 'say'
    elif text.startswith(('**Point:**', '**Do:**', '**Handover:**')):
        kind = 'direction'
    elif text.startswith('**If ') or text.startswith('**Operator safety:**'):
        kind = 'optional'
    else:
        kind = 'body'
    return Paragraph(markup(text), sty[kind])


def build(member, source, target):
    text = source.read_text()
    sty = styles()
    blocks = re.split(r'(?m)^(#{1,3}) (.+)\n', text)
    story, expected, headings = [], [], []
    for idx in range(1, len(blocks), 3):
        level, title, body = len(blocks[idx]), blocks[idx + 1], blocks[idx + 2]
        expected.append(normalize(title))
        body_text = paragraphs(body)
        expected.extend(normalize(p) for p in body_text)
        if level == 1:
            story.append(Paragraph(markup(title), sty['title']))
            story.extend(paragraph(p, sty) for p in body_text)
        elif level == 2:
            if title in ('Your hidden Q&A slides', 'Five-minute demo cues'):
                story.append(PageBreak())
            content = [Paragraph(markup(title), sty['h2'])]
            content.extend(paragraph(p, sty) for p in body_text)
            story.append(KeepTogether(content))
        else:
            if member == 3 and title.startswith('42 '):
                story.append(PageBreak())
            content = [Paragraph(markup(title), sty['h3'])]
            content.extend(paragraph(p, sty) for p in body_text)
            content.extend([Spacer(1, 5), HRFlowable(width='100%', thickness=0.5, color=RULE), Spacer(1, 16)])
            story.append(KeepTogether(content))
            headings.append(clean(title))

    width, height = A4
    doc = BaseDocTemplate(str(target), pagesize=A4, leftMargin=46, rightMargin=46,
                          topMargin=54, bottomMargin=46, title=f'LeafLab - Member {member} speaking script',
                          author='LeafLab team', subject='Approved simple speaking script; rehearsal copy')

    def furniture(canvas, document):
        canvas.saveState()
        canvas.setStrokeColor(RULE)
        canvas.setLineWidth(0.5)
        canvas.line(46, height - 36, width - 46, height - 36)
        canvas.setFillColor(FOREST)
        canvas.setFont('InstrumentBold', 9)
        canvas.drawString(46, height - 25, 'LEAFLAB  /  SPEAKING SCRIPT')
        canvas.setFont('Instrument', 9)
        canvas.drawRightString(width - 46, height - 25, f'MEMBER {member}')
        canvas.line(46, 33, width - 46, 33)
        canvas.setFillColor(MUTED)
        canvas.setFont('Instrument', 9)
        canvas.drawString(46, 20, '2 November 2026  |  Read Say aloud. Cues and actions are reminders.')
        canvas.drawRightString(width - 46, 20, str(document.page))
        canvas.restoreState()

    frame = Frame(46, 46, width - 92, height - 100, leftPadding=0, rightPadding=0,
                  topPadding=0, bottomPadding=0)
    doc.addPageTemplates(PageTemplate(id='script', frames=[frame], onPage=furniture))
    doc.build(story)
    reader = PdfReader(target)
    pages = [p.extract_text() for p in reader.pages]
    extracted = normalize('\n'.join(pages))
    missing = [value for value in expected if value not in extracted]
    assert not missing, {'member': member, 'missing': missing}
    # No slide/step heading should be stranded from the content of its section.
    heading_pages = {h: [i + 1 for i, t in enumerate(pages) if normalize(h) in normalize(t)] for h in headings}
    assert all(len(v) == 1 for v in heading_pages.values()), heading_pages
    for i, page in enumerate(reader.pages):
        assert float(page.mediabox.width) == round(width, 4)
        assert float(page.mediabox.height) == round(height, 4)
        assert pages[i].strip()
    prefix = TEMP / f'member-{member}'
    subprocess.run([str(POPPLER / 'pdftoppm'), '-r', '110', '-png', str(target), str(prefix)], check=True)
    return {'member': member, 'source': str(source), 'source_sha256': sha(source.read_bytes()),
            'pdf': str(target), 'sha256': sha(target.read_bytes()), 'bytes': target.stat().st_size,
            'pages': len(pages), 'all_source_blocks_present': True, 'source_blocks_checked': len(expected),
            'headings': heading_pages}


def main():
    pdfmetrics.registerFont(TTFont('Instrument', str(FONT / 'InstrumentSans-Regular.ttf')))
    pdfmetrics.registerFont(TTFont('InstrumentBold', str(FONT / 'InstrumentSans-Bold.ttf')))
    pdfmetrics.registerFont(TTFont('InstrumentItalic', str(FONT / 'InstrumentSans-Italic.ttf')))
    pdfmetrics.registerFont(TTFont('InstrumentSerif', str(FONT / 'InstrumentSerif-Regular.ttf')))
    pdfmetrics.registerFontFamily('Instrument', normal='Instrument', bold='InstrumentBold', italic='InstrumentItalic', boldItalic='InstrumentBold')
    OUTPUT.mkdir(parents=True, exist_ok=True)
    TEMP.mkdir(parents=True, exist_ok=True)
    with ZipFile(DOWNLOADS / 'LeafLab_Simple_Scripts_and_Presentation_2026-11-02.zip') as archive:
        manifest = json.loads(archive.read('LeafLab_Simple_Scripts_2026-11-02/MANIFEST.json'))
    report = []
    for member in (1, 2, 3):
        stem = f'LeafLab_Member_{member}_Simple_Script_2026-11-02'
        source = DOWNLOADS / (stem + '.md')
        assert sha(source.read_bytes()) == manifest[stem + '.md']['sha256']
        target = OUTPUT / (stem + '.pdf')
        if target.exists() or (DOWNLOADS / target.name).exists():
            raise RuntimeError(f'Inspect existing output, do not overwrite: {target}')
        report.append(build(member, source, target))
    (TEMP / 'verification.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
