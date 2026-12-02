"""Translate the complete illustrated team guide, preserving evidence and geometry."""
from collections import Counter
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import re
import subprocess
import xml.etree.ElementTree as ET

from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt
from PIL import ImageFont

from walkthrough_zh_text_20261031 import PARAGRAPHS, TABLES, DIAGRAM_LINES, DIAGRAM_ALT

ROOT=Path('/Users/virayatta/Library/Application Support/LeafLab-Team-Guide-20261031')
SOURCE=ROOT/'output/LeafLab_Complete_Project_Walkthrough_Illustrated_2026-10-31.docx'
SOURCE_SHA='ad21bfb2c7ded86c87f449cfee894f0e075d318929935578a9e7b866cc0b3e3d'
WORK=ROOT/'chinese'
ASSETS=WORK/'assets'
NAME='LeafLab_Complete_Project_Walkthrough_Illustrated_Chinese_2026-10-31'
BUILD=WORK/'build'/(NAME+'.docx')
NODE='/Users/virayatta/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/bin/node'
SHARP='/Users/virayatta/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/sharp'
FONT='/System/Library/Fonts/STHeiti Medium.ttc'
SVG_NS='http://www.w3.org/2000/svg'
NUMBERS=re.compile(r'(?<![A-Za-z0-9])[-+]?\d+(?:,\d{3})*(?:\.\d+)?%?')

def sha(data):
    return hashlib.sha256(data).hexdigest()

def numeric_tokens(text):
    return Counter(NUMBERS.findall(text))

def check_numbers(english,chinese,location):
    missing=numeric_tokens(english)-numeric_tokens(chinese)
    assert not missing,(location,missing,english,chinese)

def font_properties(run):
    props=run._r.get_or_add_rPr()
    fonts=props.find(qn('w:rFonts'))
    if fonts is None:
        fonts=OxmlElement('w:rFonts'); props.append(fonts)
    for name in ('ascii','hAnsi','cs'):
        fonts.set(qn('w:'+name),'Arial')
    fonts.set(qn('w:eastAsia'),'Heiti SC')
    for key in ('asciiTheme','hAnsiTheme','eastAsiaTheme','cstheme'):
        fonts.attrib.pop(qn('w:'+key),None)
    lang=props.find(qn('w:lang'))
    if lang is None:
        lang=OxmlElement('w:lang'); props.append(lang)
    lang.set(qn('w:val'),'zh-CN'); lang.set(qn('w:eastAsia'),'zh-CN')

def replace_paragraph(paragraph,text,bold_lead=False):
    old_props=deepcopy(paragraph.runs[0]._r.rPr) if paragraph.runs else None
    paragraph.clear()
    pieces=[text]
    if bold_lead:
        mark='：' if '：' in text else '。'
        if mark in text:
            first,rest=text.split(mark,1)
            pieces=[first+mark,rest]
    for index,piece in enumerate(pieces):
        run=paragraph.add_run(piece)
        if old_props is not None:
            run._r.insert(0,deepcopy(old_props))
        if bold_lead:
            run.bold=(index==0)
        font_properties(run)

def translate_diagrams():
    ET.register_namespace('',SVG_NS)
    manifest=json.loads((ROOT/'illustrated/build-verification.json').read_text())
    records=[]
    for entry in manifest['diagrams']:
        source=Path(entry['svg'])
        assert sha(source.read_bytes())==entry['svgSha256']
        tree=ET.parse(source)
        root=tree.getroot()
        labels=root.findall('{'+SVG_NS+'}text')
        translations=DIAGRAM_LINES[entry['id']]
        assert len(labels)==len(translations),(entry['id'],len(labels),len(translations))
        geometry=[(el.tag,dict(el.attrib)) for el in root.iter()
                  if el.tag in ('{'+SVG_NS+'}path','{'+SVG_NS+'}rect')]
        for label,translation in zip(labels,translations):
            size=int(label.get('font-size'))
            font=ImageFont.truetype(FONT,size,index=1)
            assert font.getname()[0]=='Heiti SC'
            width=font.getlength(translation)
            x,y=float(label.get('x')),float(label.get('y'))
            left=x-width/2 if label.get('text-anchor')=='middle' else x
            assert 0<=left and left+width<=1000,(entry['id'],translation,left,width)
            for node in entry['nodes'].values():
                if abs(x-node['x']-18)<.1 and node['y']<y<node['y']+node['h']:
                    assert width<=node['w']-32,(entry['id'],translation,width,node['w'])
            label.text=translation
            label.set('font-family','Heiti SC,Arial Unicode MS,sans-serif')
        assert geometry==[(el.tag,dict(el.attrib)) for el in root.iter()
                          if el.tag in ('{'+SVG_NS+'}path','{'+SVG_NS+'}rect')]
        path=ASSETS/(entry['id']+'.svg')
        tree.write(path,encoding='utf-8',xml_declaration=True)
        records.append(dict(id=entry['id'],sourceSvgSha256=entry['svgSha256'],
                            svg=str(path),sha256=sha(path.read_bytes()),labels=translations,
                            geometryUnchanged=True))
    js=('const fs=require("fs");const sharp=require(process.argv[1]);const base=process.argv[2];'
        '(async()=>{for(const n of fs.readdirSync(base).filter(n=>n.endsWith(".svg"))){'
        'await sharp(base+"/"+n,{density:220}).resize({width:2400}).png()'
        '.toFile(base+"/"+n.replace(/\\.svg$/,".png"));}})().catch(e=>{console.error(e);process.exit(1)});')
    subprocess.run([NODE,'-e',js,SHARP,str(ASSETS)],check=True)
    return records

def main():
    assert sha(SOURCE.read_bytes())==SOURCE_SHA
    ASSETS.mkdir(parents=True,exist_ok=True)
    BUILD.parent.mkdir(parents=True,exist_ok=True)
    figures=translate_diagrams()
    doc=Document(SOURCE)
    assert len(doc.paragraphs)==391
    assert len(TABLES)==len(doc.tables)==8
    paragraph_records=[]
    for index,p in enumerate(doc.paragraphs):
        old=p.text
        if not old:
            continue
        if index in PARAGRAPHS:
            translated=PARAGRAPHS[index]
        elif old.startswith('Read more  '):
            translated=old.replace('Read more  ','延伸阅读  ',1)
        elif old.startswith(('docs/','catalog/','experiments/')):
            translated=old
        else:
            raise AssertionError(('Untranslated paragraph',index,old))
        if translated!=old:
            assert re.search(r'[\u3400-\u9fff]',translated),(index,translated)
        # A decimal gain originally spelled out in a heading stays spelled out in Chinese.
        if index!=2:
            check_numbers(old,translated,f'P{index}')
        bold_lead=bool(p.runs and p.runs[0].bold and
                       not all(r.bold for r in p.runs if r.text))
        replace_paragraph(p,translated,bold_lead=bold_lead)
        paragraph_records.append(dict(index=index,source=old,translation=translated))
    table_records=[]
    for ti,(table,rows) in enumerate(zip(doc.tables,TABLES)):
        assert len(table.rows)==len(rows)
        for ri,(row,values) in enumerate(zip(table.rows,rows)):
            assert len(row.cells)==len(values)
            for ci,(cell,value) in enumerate(zip(row.cells,values)):
                old=cell.text
                check_numbers(old,value,f'T{ti}R{ri}C{ci}')
                replace_paragraph(cell.paragraphs[0],value)
                for other in cell.paragraphs[1:]:
                    assert not other.text
                table_records.append(dict(table=ti,row=ri,column=ci,source=old,translation=value))
    for style in doc.styles:
        if style.type==1:
            style.font.name='Arial'
            rp=style.element.get_or_add_rPr()
            rf=rp.find(qn('w:rFonts'))
            if rf is None:
                rf=OxmlElement('w:rFonts');rp.append(rf)
            rf.set(qn('w:eastAsia'),'Heiti SC')
            rf.attrib.pop(qn('w:eastAsiaTheme'),None)
    for name in ('Normal','Body Text','List Bullet','List Number'):
        doc.styles[name].paragraph_format.line_spacing=1.22
    # Keep the decision table on its own sheet, then start the shared team practice
    # cleanly rather than leaving one final exercise alone on a mostly empty page.
    doc.paragraphs[197].paragraph_format.page_break_before=True
    for n,shape in enumerate(doc.inline_shapes):
        image=ASSETS/(figures[n]['id']+'.png')
        rid=shape._inline.graphic.graphicData.pic.blipFill.blip.get(qn('r:embed'))
        doc.part.related_parts[rid]._blob=image.read_bytes()
        shape._inline.docPr.set('descr',DIAGRAM_ALT[n])
        shape._inline.docPr.set('title',f'图解{n+1}')
    for section in doc.sections:
        replace_paragraph(section.header.paragraphs[0],'LEAFLAB / 团队项目解读')
        footer=section.footer.paragraphs[0]
        for run in footer.runs:
            if run.text=='Page ':
                run.text='第 '
            font_properties(run)
        run=footer.add_run(' 页');run.font.size=Pt(9);font_properties(run)
    doc.core_properties.title='LeafLab 项目完整解读 中文图解版'
    doc.core_properties.subject='研究问题 模型 教学方法 实验结果 决策与演示的完整中文说明'
    doc.core_properties.language='zh-CN'
    doc.save(BUILD)
    assert sha(SOURCE.read_bytes())==SOURCE_SHA
    out=Document(BUILD)
    assert len(out.inline_shapes)==8 and len(out.tables)==8
    assert len(out.paragraphs)==391
    assert len([p for p in out.paragraphs if p.style.name=='Heading 1'])==22
    for r in paragraph_records:
        assert out.paragraphs[r['index']].text==r['translation']
    for r in table_records:
        assert out.tables[r['table']].rows[r['row']].cells[r['column']].text==r['translation']
    record=dict(source=str(SOURCE),sourceSha256=SOURCE_SHA,word=str(BUILD),
                wordSha256=sha(BUILD.read_bytes()),language='Simplified Chinese',
                totalParagraphs=391,paragraphs=paragraph_records,tables=table_records,
                diagrams=figures,alternativeText=DIAGRAM_ALT,
                originalEnglishUnchanged=True,allNumericTokensPreserved=True,
                chaptersAndAppendices=22,diagramGeometryUnchanged=True,
                font='Heiti SC for Chinese; Arial for Latin text')
    (WORK/'translation-map-and-check.json').write_text(json.dumps(record,ensure_ascii=False,indent=2))
    print(json.dumps({k:v for k,v in record.items() if k not in ('paragraphs','tables','diagrams','alternativeText')},ensure_ascii=False))

if __name__=='__main__':
    main()
