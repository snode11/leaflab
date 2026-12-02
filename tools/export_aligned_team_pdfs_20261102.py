"""Render the aligned LeafLab reading pack from auditable Markdown, without ML.

The small vector diagrams reuse the reviewed topology from the prior illustrated
walkthrough. PDFs retain selectable text. This is not a slide renderer.
"""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import math
import re
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path

import pdfplumber
from pypdf import PdfReader
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.utils import ImageReader
from reportlab.platypus import (
    BaseDocTemplate, Flowable, Frame, HRFlowable, Image, KeepTogether, PageBreak,
    PageTemplate, Paragraph, Spacer, Table, TableStyle,
)

REPO = Path(__file__).resolve().parents[1]
PDF_DIR = REPO / 'output/pdf'
PROOF = Path('/Users/virayatta/Library/Application Support/LeafLab-Aligned-Team-Pack-20261102')
RENDER = REPO / 'tmp/pdfs/aligned-team-20261102'
FONTS = Path('/Users/virayatta/Library/Fonts')
POPPLER = Path('/Users/virayatta/.cache/codex-runtimes/codex-primary-runtime/dependencies/bin/override')
OLD_DIAGRAMS = Path('/Users/virayatta/Library/Application Support/LeafLab-Team-Guide-20261031/illustrated/assets')
GREEN, INK = colors.HexColor('#214C3D'), colors.HexColor('#28382F')
MUTED, RULE = colors.HexColor('#59695E'), colors.HexColor('#D6DDD3')
IVORY, LILAC = colors.HexColor('#FAF9F4'), colors.HexColor('#EEE8F4')


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def clean(text):
    return text.translate(str.maketrans({'–': '-', '—': '-', '‑': '-', '\u00a0': ' '}))


def norm(text):
    return re.sub(r'\s+', '', clean(text).replace('**', '').replace('`', ''))


def markup(text):
    value = html.escape(clean(text).replace('`', ''))
    return re.sub(r'\*\*(.+?)\*\*', r'<b>\1</b>', value)


def register_fonts():
    for name, filename in [('Instrument', 'InstrumentSans-Regular.ttf'),
                           ('InstrumentBold', 'InstrumentSans-Bold.ttf'),
                           ('InstrumentItalic', 'InstrumentSans-Italic.ttf'),
                           ('InstrumentSerif', 'InstrumentSerif-Regular.ttf')]:
        pdfmetrics.registerFont(TTFont(name, str(FONTS / filename)))
    pdfmetrics.registerFontFamily('Instrument', normal='Instrument', bold='InstrumentBold',
                                 italic='InstrumentItalic', boldItalic='InstrumentBold')


def styles(kind):
    common = dict(fontName='Instrument', textColor=INK, allowWidows=0, allowOrphans=0,
                  splitLongWords=True)
    return {
        'title': ParagraphStyle('title', fontName='InstrumentSerif', fontSize=32, leading=36,
                                textColor=GREEN, spaceAfter=13),
        'section': ParagraphStyle('section', fontName='InstrumentSerif', fontSize=25, leading=28,
                                  textColor=GREEN, spaceAfter=14, keepWithNext=True),
        'sub': ParagraphStyle('sub', fontName='InstrumentBold', fontSize=12, leading=16,
                              textColor=GREEN, spaceBefore=8, spaceAfter=7, keepWithNext=True),
        'question': ParagraphStyle('question', fontName='InstrumentSerif', fontSize=20, leading=23,
                                   textColor=GREEN, spaceAfter=8, keepWithNext=True),
        'body': ParagraphStyle('body', **common, fontSize=11.2, leading=15.4, spaceAfter=9),
        'say': ParagraphStyle('say', **common, fontSize=14 if kind=='script' else 13,
                              leading=19 if kind=='script' else 18, spaceAfter=10),
        'cue': ParagraphStyle('cue', **common, fontSize=10.5, leading=14, backColor=LILAC,
                              borderPadding=6, spaceAfter=11),
        'detail': ParagraphStyle('detail', **common, fontSize=11, leading=15, spaceAfter=8),
        'source': ParagraphStyle('source', **common, fontSize=9.6, leading=13, spaceAfter=6),
        'cell': ParagraphStyle('cell', **common, fontSize=10.2, leading=13.6),
        'cell_head': ParagraphStyle('cell_head', fontName='InstrumentBold', textColor=GREEN,
                                    fontSize=10.2, leading=13.6),
    }


class ReviewedSVG(Flowable):
    """Render only the rect/text/orthogonal-path vocabulary of reviewed diagrams."""
    def __init__(self, source, width):
        super().__init__()
        self.source = source
        self.tree = ET.fromstring(source.read_bytes())
        self.scale = width / float(self.tree.attrib['width'])
        self.width = width
        self.height = float(self.tree.attrib['height']) * self.scale
        self.labels = [e.text or '' for e in self.tree if e.tag.endswith('text')]

    def draw(self):
        c, s = self.canv, self.scale
        for el in self.tree:
            tag, a = el.tag.rsplit('}', 1)[-1], el.attrib
            if tag == 'defs':
                continue
            if tag == 'rect':
                c.setFillColor(colors.toColor(a.get('fill', 'white')))
                c.setStrokeColor(colors.toColor(a.get('stroke', '#214C3D')))
                c.setLineWidth(float(a.get('stroke-width', '1')) * s)
                x, y = float(a.get('x','0'))*s, float(a.get('y','0'))*s
                w, h = float(a['width'])*s, float(a['height'])*s
                c.roundRect(x, self.height-y-h, w, h, float(a.get('rx','0'))*s,
                            stroke=int(a.get('stroke') is not None), fill=1)
            elif tag == 'text':
                c.setFillColor(colors.toColor(a.get('fill', '#214C3D')))
                c.setFont('Helvetica-Bold' if a.get('font-weight')=='700' else 'Helvetica',
                          float(a['font-size']) * s)
                x, y = float(a['x'])*s, self.height-float(a['y'])*s
                fn = {'middle':c.drawCentredString,'end':c.drawRightString}.get(a.get('text-anchor'), c.drawString)
                fn(x, y, el.text or '')
            elif tag == 'path':
                assert re.fullmatch(r'[ML0-9.,\s-]+', a['d']), a['d']
                numbers = [float(v) for v in re.findall(r'-?\d+(?:\.\d+)?', a['d'])]
                points = [(numbers[i]*s, self.height-numbers[i+1]*s) for i in range(0,len(numbers),2)]
                p = c.beginPath(); p.moveTo(*points[0])
                for point in points[1:]: p.lineTo(*point)
                c.setLineWidth(float(a.get('stroke-width','2'))*s)
                c.setStrokeColor(colors.toColor(a.get('stroke','#214C3D')))
                c.setDash([float(n)*s for n in a['stroke-dasharray'].split()] if 'stroke-dasharray' in a else [])
                c.drawPath(p)
                c.setDash([])
                if 'marker-end' in a:
                    arrow(c, points[-2], points[-1], 9*s)
            else:
                raise ValueError(f'Unexpected diagram element: {tag}')


def arrow(c, start, end, size=4):
    dx, dy = end[0]-start[0], end[1]-start[1]
    length = math.hypot(dx,dy)
    assert length > 0
    ux, uy = dx/length, dy/length
    a = (end[0]-size*ux-size*.55*uy, end[1]-size*uy+size*.55*ux)
    b = (end[0]-size*ux+size*.55*uy, end[1]-size*uy-size*.55*ux)
    c.setFillColor(GREEN)
    p=c.beginPath(); p.moveTo(*end); p.lineTo(*a); p.lineTo(*b); p.close()
    c.drawPath(p,fill=1,stroke=0)


class SimpleFlow(Flowable):
    def __init__(self, kind, width):
        super().__init__(); self.kind=kind; self.width=width; self.height=78 if kind=='story' else 135
        self.labels = ['Tomato','Practical question','Flowers','Controlled teaching','Workbench','Inspect behavior'] if kind=='story' else ['Draft pixels','Explicit Run','Pending request','Completed response','Load exact result','Already completed','Inspect / compare']

    def draw(self):
        c=self.canv
        def row(items,y):
            gap=15; w=(self.width-gap*(len(items)-1))/len(items); h=52
            for i,(title,body) in enumerate(items):
                x=i*(w+gap)
                c.setStrokeColor(RULE); c.setFillColor(LILAC if i==len(items)-1 else colors.HexColor('#E8EEE2'))
                c.roundRect(x,y,w,h,5,stroke=1,fill=1)
                c.setFillColor(GREEN); c.setFont('InstrumentBold',10.5); c.drawCentredString(x+w/2,y+32,title)
                c.setFont('Instrument',9); c.drawCentredString(x+w/2,y+15,body)
                if i:
                    c.setStrokeColor(GREEN); c.line(x-gap+2,y+h/2,x-2,y+h/2)
                    arrow(c,(x-gap+2,y+h/2),(x-2,y+h/2))
        if self.kind=='story':
            row([('Tomato','Practical question'),('Flowers','Controlled teaching'),('Workbench','Inspect behavior')],14)
        else:
            row([('Draft pixels','Not an answer'),('Explicit Run','Submit once'),('Pending request','Not completed'),('Completed response','Actual answer')],78)
            row([('Load exact result','No new inference'),('Already completed','Original pixels retained'),('Inspect / compare','No new inference')],8)


class TeamDocument(BaseDocTemplate):
    def afterFlowable(self, item):
        if hasattr(item,'bookmark'):
            key,title,level=item.bookmark
            self.canv.bookmarkPage(key); self.canv.addOutlineEntry(title,key,level,closed=False)
            self.heading_pages.append({'title':title,'page':self.page,'level':level})


def script_reading_order(text):
    """Put practice advice before the script, avoiding a near-empty final page.

    This changes only PDF reading order, not a word of the authoritative script.
    """
    marker='\n## Rehearse together\n'
    assert text.count(marker)==1 and '\n## Your slides\n' in text
    content, advice=text.split(marker)
    assert '\n## ' not in advice
    return content.replace('\n## Your slides\n',marker+advice.rstrip()+'\n\n## Your slides\n',1)


def screenshot_size(width, height, max_width, max_height):
    values=(width,height,max_width,max_height)
    if not all(isinstance(n,(int,float)) and math.isfinite(n) and n>0 for n in values):
        raise ValueError('Screenshot dimensions must be finite and positive')
    scale=min(max_width/width,max_height/height)
    return width*scale,height*scale


def screenshot_asset(identity, mapping):
    if not re.fullmatch(r'[a-z0-9-]+',identity) or identity not in mapping:
        raise ValueError('Screenshot must be an explicitly bound review asset')
    path=Path(mapping[identity])
    if not path.is_absolute() or not path.is_file() or path.suffix.lower() not in ('.png','.jpg','.jpeg'):
        raise ValueError('Screenshot asset is unavailable')
    return path


def build(source, target, kind, label, *, edition='ALIGNED TEAM EDITION',
          footer='2 November 2026  |  Existing evidence. Separate tasks, clear claims.',
          subject='Aligned team rehearsal edition, 2 November 2026',
          proof_dir=None, render_dir=None, screenshots=None):
    if target.exists(): raise RuntimeError(f'Inspect before overwriting: {target}')
    proof_dir=Path(proof_dir) if proof_dir is not None else PROOF
    render_dir=Path(render_dir) if render_dir is not None else RENDER
    text=source.read_text()
    if kind=='script': text=script_reading_order(text)
    lines=text.splitlines(); sty=styles(kind)
    expected=[]; story=[]; diagram_records=[]; screenshot_records=[]
    width,height=A4; usable=width-92
    def para(value, style='body'):
        expected.append(norm(value)); return Paragraph(markup(value),sty[style])
    def body_kind(value):
        if value.startswith(('**Remember:**','**Our question:**')): return 'cue'
        if value.startswith(('**Say:**','**Say first:**')): return 'say'
        if value.startswith(('**Evidence:**','S1.','S2.','S3.','S4.','S5.','S6.','S7.','S8.','S9.','S10.','S11.','S12.','S13.','S14.')): return 'source'
        if value.startswith(('**If ','**Keep clear:**','**Point:**','**Do:**','**Budget:**','**Operator safety:**')): return 'detail'
        return 'body'
    i=0; section_count=0; bookmark_count=0
    current_group=None
    def dest(): return current_group if current_group is not None else story
    def flush():
        nonlocal current_group
        if current_group is not None:
            current_group.append(Spacer(1,8))
            story.append(KeepTogether(current_group)); current_group=None
    while i<len(lines):
        line=lines[i].strip(); i+=1
        if not line: continue
        heading=re.match(r'^(#{1,3}) (.+)',line)
        if heading:
            depth,title=len(heading[1]),heading[2]
            if depth<=2 or (depth==3 and (kind=='script' or re.match(r'Q\d+\.',title))): flush()
            if depth==1:
                item=para(title,'title'); story.append(item)
            elif depth==2:
                if kind in ('guide','qa') and section_count:
                    story.append(PageBreak())
                section_count+=1
                item=para(title,'section'); item.bookmark=(f's{bookmark_count}',title,0)
                bookmark_count+=1; story.append(item)
            else:
                is_block=kind=='script' or bool(re.match(r'Q\d+\.',title))
                if is_block: current_group=[]
                item=para(title,'question' if is_block else 'sub')
                if is_block:
                    item.bookmark=(f'q{bookmark_count}',title,1 if section_count else 0); bookmark_count+=1
                dest().append(item)
            continue
        if line.startswith('[SCREENSHOT:'):
            match=re.fullmatch(r'\[SCREENSHOT:([a-z0-9-]+)\s*\|\s*(.+)\]',line)
            if not match: raise ValueError('Invalid screenshot marker')
            identity,caption=match.groups()
            asset=screenshot_asset(identity,screenshots or {})
            width_px,height_px=ImageReader(str(asset)).getSize()
            w,h=screenshot_size(width_px,height_px,usable,280)
            drawing=Image(str(asset),width=w,height=h); drawing.hAlign='CENTER'
            dest().append(KeepTogether([drawing,Spacer(1,6),para(caption,'source'),Spacer(1,8)]))
            screenshot_records.append({'id':identity,'path':str(asset),'sha256':sha(asset.read_bytes()),'caption':caption})
            continue
        if line.startswith('[DIAGRAM:'):
            identity=line[9:-1].strip()
            if identity in ('story','states'):
                drawing=SimpleFlow(identity,usable)
                diagram_records.append({'id':identity,'source':'native flow','labels':drawing.labels})
            else:
                filename={'model':'03_compact_model.svg','recipes':'04_teaching_recipes.svg','data':'05_fair_comparison.svg'}[identity]
                drawing=ReviewedSVG(OLD_DIAGRAMS/filename, 440 if identity=='model' else usable)
                drawing.hAlign='CENTER'
                diagram_records.append({'id':identity,'source':str(drawing.source),'sha256':sha(drawing.source.read_bytes()),'labels':drawing.labels})
            expected.extend(norm(v) for v in drawing.labels)
            dest().extend([drawing,Spacer(1,10)]); continue
        if line.startswith('|'):
            rows=[]; table_lines=[line]
            while i<len(lines) and lines[i].strip().startswith('|'):
                table_lines.append(lines[i].strip()); i+=1
            for item in table_lines:
                cells=[c.strip() for c in item.strip('|').split('|')]
                if not all(re.fullmatch(r':?-+:?',v) for v in cells): rows.append(cells)
            n=len(rows[0]); assert all(len(r)==n for r in rows)
            weights={2:[.32,.68],3:[.24,.43,.33],4:[.28,.24,.24,.24],5:[.13,.12,.25,.25,.25]}[n]
            # Numerical results need a wider recipe label and evenly readable values.
            if rows[0][0] in ('Recipe','Comparison') and any('recall' in v or 'interval' in v for v in rows[0]):
                weights=[.32,.30,.38] if n==3 else weights
            table=Table([[para(cell,'cell_head' if r==0 else 'cell') for cell in row] for r,row in enumerate(rows)],
                         colWidths=[usable*w for w in weights],repeatRows=1,hAlign='LEFT')
            table.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),LILAC),('VALIGN',(0,0),(-1,-1),'TOP'),
                ('LINEBELOW',(0,0),(-1,0),.7,GREEN),('LINEBELOW',(0,1),(-1,-1),.35,RULE),
                ('LEFTPADDING',(0,0),(-1,-1),6),('RIGHTPADDING',(0,0),(-1,-1),6),
                ('TOPPADDING',(0,0),(-1,-1),6),('BOTTOMPADDING',(0,0),(-1,-1),6)]))
            dest().extend([table,Spacer(1,10)]); continue
        parts=[line]
        while i<len(lines) and lines[i].strip() and not lines[i].startswith(('#','|','[DIAGRAM:','[SCREENSHOT:')):
            parts.append(lines[i].strip()); i+=1
        value=' '.join(parts); dest().append(para(value,body_kind(value)))
    flush()
    target.parent.mkdir(parents=True,exist_ok=True); render_dir.mkdir(parents=True,exist_ok=True); proof_dir.mkdir(parents=True,exist_ok=True)
    doc=TeamDocument(str(target),pagesize=A4,title=label,author='LeafLab team',subject=subject,
                     leftMargin=46,rightMargin=46,topMargin=55,bottomMargin=46)
    doc.heading_pages=[]
    def furniture(c,d):
        c.saveState(); c.setFillColor(IVORY); c.rect(0,0,width,height,fill=1,stroke=0)
        c.setStrokeColor(RULE); c.line(46,height-36,width-46,height-36); c.line(46,33,width-46,33)
        c.setFillColor(GREEN); c.setFont('InstrumentBold',9); c.drawString(46,height-25,'LEAFLAB  /  '+edition)
        c.setFont('Instrument',8.5); c.drawRightString(width-46,height-25,label)
        c.setFillColor(MUTED); c.drawString(46,20,footer)
        c.drawRightString(width-46,20,str(d.page)); c.restoreState()
    doc.addPageTemplates(PageTemplate(id='team',frames=[Frame(46,46,usable,height-101,leftPadding=0,rightPadding=0,topPadding=0,bottomPadding=0)],onPage=furniture))
    doc.build(story)
    reader=PdfReader(target); pages=[p.extract_text() or '' for p in reader.pages]
    flattened=norm('\n'.join(pages)); missing=[v for v in expected if v and v not in flattened]
    assert not missing, {'missing_source_blocks':missing}
    assert all(len(p.strip())>100 for p in pages),'Empty or nearly empty page'
    bounds=[]
    with pdfplumber.open(target) as pdf:
        for number,page in enumerate(pdf.pages,1):
            for char in page.chars:
                if not char.get('text','').strip(): continue
                if char['x0'] < 20 or char['x1'] > page.width-20 or char['top'] < 8 or char['bottom'] > page.height-8:
                    bounds.append({'page':number,'text':char['text'],'box':[char['x0'],char['top'],char['x1'],char['bottom']]})
    assert not bounds,bounds[:20]
    stem=target.stem
    subprocess.run([str(POPPLER/'pdftoppm'),'-r','85','-png',str(target),str(render_dir/stem)],check=True)
    report={'source':str(source),'source_sha256':sha(source.read_bytes()),'pdf':str(target),'sha256':sha(target.read_bytes()),
            'bytes':target.stat().st_size,'pages':len(pages),'checked_source_blocks':len(expected),'missing_blocks':[],
            'out_of_page_characters':0,'headings':doc.heading_pages,'diagrams':diagram_records,'screenshots':screenshot_records,
            'visual_review':'pending'}
    (proof_dir/(stem+'.json')).write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
    print(json.dumps({k:report[k] for k in ('pdf','bytes','pages','checked_source_blocks','out_of_page_characters')}))
    return report


def main():
    parser=argparse.ArgumentParser(); parser.add_argument('source',type=Path); parser.add_argument('target',type=Path)
    parser.add_argument('--kind',choices=['guide','qa','script'],required=True); parser.add_argument('--label',required=True)
    args=parser.parse_args(); register_fonts(); build(args.source,args.target,args.kind,args.label)


if __name__=='__main__': main()
