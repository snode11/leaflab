"""Bounded native-Notes packaging repair after public-API text authoring.

The imported template/exporter leaves note-placeholder frames empty and emits
slide-image/body indices that do not match its own notes master. The public
speakerNotes API exposes text, but no notes-master geometry. This adapter changes
only those native notes frames/indices; no slide, note wording or data is edited.
"""
import hashlib
import json
from pathlib import Path
import re
import sys
from xml.etree import ElementTree as ET
from zipfile import ZipFile

ROOT=Path('/Users/virayatta/Library/Application Support/LeafLab-Presentation-20261029')
SOURCE=ROOT/'output/LeafLab_Complete_Editable_50_Slides_2026-10-31_Member_Scripts.pptx'
TEXT_ONLY='--text-only' in sys.argv[1:]
PRINT_FIT='--print-fit' in sys.argv[1:]
if PRINT_FIT: TEXT_ONLY=True
OUT=ROOT/'.codex-finalizer'/('LeafLab_Member_Scripts_Print_Fit_Candidate_20261031.pptx' if PRINT_FIT else 'LeafLab_Member_Scripts_Text_Notes_Candidate_20261031.pptx' if TEXT_ONLY else 'LeafLab_Member_Scripts_Notes_Layout_Candidate_20261031.pptx')
INVENTORY=ROOT/'.codex-finalizer/notes-layout-source-fingerprints-20261031.json'
EXPECTED='819b57b9963be782ced2bd87c2874884002c76ef52f7c424fadef29abb5987ae'
P='http://schemas.openxmlformats.org/presentationml/2006/main'
A='http://schemas.openxmlformats.org/drawingml/2006/main'
NS={'p':P,'a':A}
ET.register_namespace('p',P);ET.register_namespace('a',A)
EMU=914400
BOXES={
 'hdr':(.5,.2,3,.3),'dt':(4.4,.2,2.6,.3),
 'sldImg':(1.6,.65,4.3,2.41875),
 'body':(.5,3.35,6.5,5.85),
 'ftr':(.5,9.4,5.8,.3),'sldNum':(6.4,9.4,.6,.3),
}
INDEX={'hdr':'0','dt':'1','sldImg':'2','body':'3','ftr':'4','sldNum':'5'}

def repair(xml):
    root=ET.fromstring(xml)
    if TEXT_ONLY:
        # Reading/printing notes need no unreliable empty slide-number/image
        # placeholders. Keep one full-width editable script body instead.
        for tree in root.findall('.//p:spTree',NS):
            for shape in list(tree):
                ph=shape.find('p:nvSpPr/p:nvPr/p:ph',NS)
                if ph is not None and ph.get('type')!='body':tree.remove(shape)
    for shape in root.findall('.//p:sp',NS):
        ph=shape.find('p:nvSpPr/p:nvPr/p:ph',NS)
        if ph is None or ph.get('type') not in BOXES:continue
        typ=ph.get('type');ph.set('idx',INDEX[typ])
        sp=shape.find('p:spPr',NS)
        for old in sp.findall('a:xfrm',NS):sp.remove(old)
        box=(.5,.65,6.5,8.65) if TEXT_ONLY and typ=='body' else BOXES[typ]
        x,y,w,h=(round(v*EMU) for v in box)
        transform=ET.Element(f'{{{A}}}xfrm')
        ET.SubElement(transform,f'{{{A}}}off',x=str(x),y=str(y))
        ET.SubElement(transform,f'{{{A}}}ext',cx=str(w),cy=str(h))
        sp.insert(0,transform)
        if typ=='body':
            bp=shape.find('p:txBody/a:bodyPr',NS)
            if bp is not None:
                bp.set('wrap','square');bp.set('anchor','t')
                for tag in ('noAutofit','spAutoFit','normAutofit'):
                    for old in bp.findall('a:'+tag,NS):bp.remove(old)
                ET.SubElement(bp,f'{{{A}}}normAutofit')
            text=''.join(t.text or '' for t in shape.findall('.//a:t',NS))
            if PRINT_FIT and len(text)>2000:
                # Native PowerPoint preserves overflow with a bare normAutofit.
                # Only the long operator route needs this explicit print size;
                # ordinary slide scripts retain the template's 12pt notes.
                for paragraph in shape.findall('p:txBody/a:p',NS):
                    pp=paragraph.find('a:pPr',NS)
                    if pp is None:
                        pp=ET.Element(f'{{{A}}}pPr');paragraph.insert(0,pp)
                    for old in list(pp):
                        if old.tag in {f'{{{A}}}lnSpc',f'{{{A}}}spcBef',f'{{{A}}}spcAft'}:pp.remove(old)
                    ln=ET.SubElement(pp,f'{{{A}}}lnSpc')
                    ET.SubElement(ln,f'{{{A}}}spcPts',val='900')
                    for tag in ('spcBef','spcAft'):
                        spacing=ET.SubElement(pp,f'{{{A}}}{tag}')
                        ET.SubElement(spacing,f'{{{A}}}spcPts',val='0')
                    for run in paragraph.findall('a:r',NS):
                        style=run.find('a:rPr',NS)
                        if style is None:
                            style=ET.Element(f'{{{A}}}rPr');run.insert(0,style)
                        style.set('sz','800')
                    end=paragraph.find('a:endParaRPr',NS)
                    if end is None:end=ET.SubElement(paragraph,f'{{{A}}}endParaRPr')
                    end.set('sz','800')
    return ET.tostring(root,encoding='utf-8',xml_declaration=True)

def main():
    if hashlib.sha256(SOURCE.read_bytes()).hexdigest()!=EXPECTED:raise RuntimeError('Source changed; inspect before repair')
    if OUT.exists():raise RuntimeError('Repair output exists; inspect before repeating')
    hashes={};changed=[]
    with ZipFile(SOURCE) as source,ZipFile(OUT,'x') as target:
        for info in source.infolist():
            payload=source.read(info.filename)
            hashes[info.filename]=hashlib.sha256(payload).hexdigest()
            if re.fullmatch(r'ppt/(notesMasters/notesMaster|notesSlides/notesSlide)\d+\.xml',info.filename):
                payload=repair(payload);changed.append(info.filename)
            target.writestr(info,payload)
    inventory={'sourceSha256':EXPECTED,'parts':hashes,'changed':changed}
    if INVENTORY.exists():
        if json.loads(INVENTORY.read_text())!=inventory:raise RuntimeError('Source fingerprint inventory changed')
    else:INVENTORY.write_text(json.dumps(inventory,indent=2))
    print(json.dumps({'candidate':str(OUT),'changedNotesParts':len(changed),'sourceUnchanged':True}))

if __name__=='__main__':main()
