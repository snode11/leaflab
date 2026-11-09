"""Build the source-backed, separate LeafLab Q&A rehearsal guide; no ML imports."""

import hashlib
import html
import json
import re
import subprocess
from pathlib import Path

import pdfplumber
from pypdf import PdfReader
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    BaseDocTemplate, Frame, HRFlowable, KeepTogether, PageBreak, PageTemplate,
    Paragraph, Spacer, Table, TableStyle,
)

REPO = Path(__file__).resolve().parents[1]
SOURCE = REPO / 'docs/presentation/LEAFLAB_COMPLETE_QA_PREPARATION_20261102.md'
OUTPUT = REPO / 'output/pdf/LeafLab_Complete_QA_Preparation_2026-11-02.pdf'
TEMP = REPO / 'tmp/pdfs/complete-qa-20261102'
FONT = Path('/Users/virayatta/Library/Fonts')
POPPLER = Path('/Users/virayatta/.cache/codex-runtimes/codex-primary-runtime/dependencies/bin/override')
GREEN = colors.HexColor('#214C3D')
INK = colors.HexColor('#28382F')
MUTED = colors.HexColor('#5A685E')
LILAC = colors.HexColor('#EFE9F5')
RULE = colors.HexColor('#D4DCD3')
IVORY = colors.HexColor('#FAF9F4')


def clean(value):
    return value.translate(str.maketrans({'–': '-', '—': '-', '‑': '-', '\u00a0': ' '}))


def normalized(value):
    # Extraction may line-wrap long source identifiers; compare content, not wrapping.
    return re.sub(r'\s+', '', clean(value).replace('**', '').replace('`', ''))


def markup(value):
    return re.sub(r'\*\*(.+?)\*\*', r'<b>\1</b>', html.escape(clean(value).replace('`', '')))


def make_styles():
    common = dict(fontName='Instrument', textColor=INK, splitLongWords=True,
                  allowWidows=0, allowOrphans=0)
    return {
        'title': ParagraphStyle('title', fontName='InstrumentSerif', fontSize=33, leading=37,
                                textColor=GREEN, spaceAfter=13),
        'section': ParagraphStyle('section', fontName='InstrumentSerif', fontSize=27, leading=31,
                                  textColor=GREEN, spaceAfter=18, keepWithNext=True),
        'question': ParagraphStyle('question', fontName='InstrumentSerif', fontSize=21, leading=24,
                                   textColor=GREEN, spaceAfter=9, keepWithNext=True),
        'sub': ParagraphStyle('sub', fontName='InstrumentBold', fontSize=13, leading=17,
                              textColor=GREEN, spaceBefore=10, spaceAfter=8, keepWithNext=True),
        'body': ParagraphStyle('body', **common, fontSize=12, leading=17, spaceAfter=10),
        'say': ParagraphStyle('say', **common, fontSize=13.5, leading=19, spaceAfter=10),
        'cue': ParagraphStyle('cue', **common, fontSize=10.5, leading=14, backColor=LILAC,
                              borderPadding=6, spaceAfter=12),
        'detail': ParagraphStyle('detail', **common, fontSize=11.5, leading=16, spaceAfter=8),
        'limit': ParagraphStyle('limit', **common, fontSize=11, leading=15, spaceAfter=7),
        'evidence': ParagraphStyle('evidence', **common, fontSize=9.5, leading=13,
                                   spaceAfter=5),
        'cell': ParagraphStyle('cell', **common, fontSize=10.5, leading=14),
        'cell_head': ParagraphStyle('cell_head', fontName='InstrumentBold', fontSize=10.5,
                                    leading=14, textColor=GREEN),
        'source': ParagraphStyle('source', **common, fontSize=10, leading=14, spaceAfter=9),
    }


class GuideDocument(BaseDocTemplate):
    def afterFlowable(self, flowable):
        if hasattr(flowable, 'bookmark'):
            key, title, level = flowable.bookmark
            self.canv.bookmarkPage(key)
            self.canv.addOutlineEntry(title, key, level=level, closed=False)
            self.heading_pages.append({'title': title, 'page': self.page, 'level': level})


def build():
    for name, file in [('Instrument', 'InstrumentSans-Regular.ttf'),
                       ('InstrumentBold', 'InstrumentSans-Bold.ttf'),
                       ('InstrumentItalic', 'InstrumentSans-Italic.ttf'),
                       ('InstrumentSerif', 'InstrumentSerif-Regular.ttf')]:
        pdfmetrics.registerFont(TTFont(name, str(FONT / file)))
    pdfmetrics.registerFontFamily('Instrument', normal='Instrument', bold='InstrumentBold',
                                 italic='InstrumentItalic', boldItalic='InstrumentBold')
    if OUTPUT.exists():
        raise RuntimeError(f'Existing output requires explicit inspection: {OUTPUT}')
    text = SOURCE.read_text()
    question_ids = re.findall(r'^### Q(\d+)\.', text, re.M)
    assert question_ids == [f'{x:02}' for x in range(1, 41)], question_ids
    assert all(f'{x}:' in text for x in range(45, 51))
    sty = make_styles()
    story, expected, question_blocks = [], [], []
    width, height = A4
    usable = width - 92

    def para(value, style='body'):
        expected.append(normalized(value))
        return Paragraph(markup(value), sty[style])

    def body_blocks(lines, destination, source_section=False):
        idx = 0
        while idx < len(lines):
            line = lines[idx].strip()
            if not line:
                idx += 1
                continue
            if line.startswith('|'):
                rows = []
                while idx < len(lines) and lines[idx].strip().startswith('|'):
                    cells = [v.strip() for v in lines[idx].strip().strip('|').split('|')]
                    if not all(re.fullmatch(r':?-+:?', x) for x in cells):
                        rows.append(cells)
                    idx += 1
                ncols = len(rows[0])
                assert all(len(row) == ncols for row in rows)
                weights = {2: [0.31, 0.69], 3: [0.21, 0.47, 0.32],
                           4: [0.25, 0.25, 0.25, 0.25], 5: [0.13, 0.12, 0.25, 0.25, 0.25]}[ncols]
                table = Table([[para(cell, 'cell_head' if r == 0 else 'cell')
                                for cell in row] for r, row in enumerate(rows)],
                              colWidths=[usable * weight for weight in weights], repeatRows=1,
                              hAlign='LEFT')
                table.setStyle(TableStyle([
                    ('BACKGROUND', (0, 0), (-1, 0), LILAC),
                    ('VALIGN', (0, 0), (-1, -1), 'TOP'),
                    ('LINEBELOW', (0, 0), (-1, 0), 0.7, GREEN),
                    ('LINEBELOW', (0, 1), (-1, -1), 0.35, RULE),
                    ('LEFTPADDING', (0, 0), (-1, -1), 7),
                    ('RIGHTPADDING', (0, 0), (-1, -1), 7),
                    ('TOPPADDING', (0, 0), (-1, -1), 6),
                    ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
                ]))
                destination.extend([table, Spacer(1, 11)])
            elif line.startswith('### '):
                destination.append(para(line[4:], 'sub'))
                idx += 1
            else:
                parts = [line]
                idx += 1
                while idx < len(lines) and lines[idx].strip() and not lines[idx].startswith(('|', '### ')):
                    parts.append(lines[idx].strip())
                    idx += 1
                value = ' '.join(parts)
                kind = 'source' if source_section else 'body'
                for label, style in [('Remember', 'cue'), ('Say first', 'say'),
                                     ('If they ask more', 'detail'), ('Keep clear', 'limit'),
                                     ('Evidence', 'evidence')]:
                    if value.startswith(f'**{label}:**'):
                        kind = style
                        break
                destination.append(para(value, kind))

    sections = re.split(r'^## (.+)\n', text, flags=re.M)
    story.append(para('LeafLab Q&A preparation', 'title'))
    body_blocks(sections[0].splitlines()[2:], story)
    for section_idx in range(1, len(sections), 2):
        title, body = sections[section_idx], sections[section_idx + 1]
        if section_idx != 1:
            story.append(PageBreak())
        heading = para(title, 'section')
        heading.bookmark = (f'section-{section_idx}', title, 0)
        story.append(heading)
        question_parts = re.split(r'^### (Q\d+\..+)\n', body, flags=re.M)
        if len(question_parts) == 1:
            body_blocks(body.splitlines(), story, title == 'Sources behind these answers')
        else:
            for i in range(1, len(question_parts), 2):
                q_title, q_body = question_parts[i], question_parts[i + 1]
                content = []
                q_heading = para(q_title, 'question')
                q_heading.bookmark = (q_title.split('.')[0], q_title, 1)
                content.append(q_heading)
                body_blocks(q_body.splitlines(), content)
                question_blocks.append(normalized(q_title))
                if i < len(question_parts) - 2:
                    content.extend([Spacer(1, 10), HRFlowable(width='100%', thickness=.6, color=RULE), Spacer(1, 17)])
                story.append(KeepTogether(content))

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    TEMP.mkdir(parents=True, exist_ok=True)
    doc = GuideDocument(str(OUTPUT), pagesize=A4, title='LeafLab - Complete Q&A preparation',
                        author='LeafLab team', subject='Short answers, evidence and limits for three presenters',
                        leftMargin=46, rightMargin=46, topMargin=55, bottomMargin=46)
    doc.heading_pages = []

    def furniture(canvas, document):
        canvas.saveState()
        canvas.setFillColor(IVORY)
        canvas.rect(0, 0, width, height, stroke=0, fill=1)
        canvas.setStrokeColor(RULE)
        canvas.line(46, height-36, width-46, height-36)
        canvas.line(46, 33, width-46, 33)
        canvas.setFillColor(GREEN)
        canvas.setFont('InstrumentBold', 9)
        canvas.drawString(46, height-25, 'LEAFLAB  /  Q&A PREPARATION')
        canvas.setFont('Instrument', 9)
        canvas.drawRightString(width-46, height-25, 'TEAM REHEARSAL COPY')
        canvas.setFillColor(MUTED)
        canvas.drawString(46, 20, '2 November 2026  |  Say the short answer first. Add detail if asked.')
        canvas.drawRightString(width-46, 20, str(document.page))
        canvas.restoreState()

    frame = Frame(46, 46, usable, height-101, leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)
    doc.addPageTemplates(PageTemplate(id='guide', frames=[frame], onPage=furniture))
    doc.build(story)
    reader = PdfReader(OUTPUT)
    pages = [p.extract_text() for p in reader.pages]
    extracted = normalized('\n'.join(pages))
    missing = [value for value in expected if value not in extracted]
    assert not missing, {'missing_source_blocks': missing}
    assert len(doc.heading_pages) == 67, len(doc.heading_pages)
    assert all(sum(needle in normalized(p) for p in pages) == 1 for needle in question_blocks)
    assert all(p.strip() for p in pages)
    bounds_errors, used_fonts = [], set()
    with pdfplumber.open(OUTPUT) as pdf:
        for number, page in enumerate(pdf.pages, 1):
            for char in page.chars:
                used_fonts.add(char['fontname'])
                if char['x0'] < 40 or char['x1'] > width-40 or char['top'] < 10 or char['bottom'] > height-10:
                    bounds_errors.append({'page': number, 'text': char['text'], 'x0': char['x0'], 'x1': char['x1']})
    assert not bounds_errors, bounds_errors[:10]
    assert all('Instrument' in name for name in used_fonts), used_fonts
    embedded = set()
    for page in reader.pages:
        for font_ref in page['/Resources']['/Font'].values():
            font = font_ref.get_object()
            if '/FontDescriptor' in font:
                descriptor = font['/FontDescriptor'].get_object()
                assert '/FontFile2' in descriptor or '/FontFile3' in descriptor
                embedded.add(str(font['/BaseFont']))
    assert len(embedded) >= 3
    subprocess.run([str(POPPLER/'pdftoppm'), '-r', '105', '-png', str(OUTPUT), str(TEMP/'page')], check=True)
    proof = {'source': str(SOURCE), 'source_sha256': hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
             'pdf': str(OUTPUT), 'pdf_sha256': hashlib.sha256(OUTPUT.read_bytes()).hexdigest(),
             'bytes': OUTPUT.stat().st_size, 'pages': len(pages), 'questions': 40,
             'verified_source_blocks': len(expected), 'all_source_text_present': True,
             'glyph_bounds_errors': 0, 'used_fonts': sorted(used_fonts),
             'embedded_fonts': sorted(embedded), 'headings': doc.heading_pages,
             'visual_review': 'Pending Main inspection of rendered pages'}
    (TEMP/'verification.json').write_text(json.dumps(proof, indent=2)+'\n')
    print(json.dumps(proof, indent=2))


if __name__ == '__main__':
    build()
