"""Regression for the actual vertical-one-character native Notes Page failure."""
import os
import hashlib
import json
from pathlib import Path
import unittest
from xml.etree import ElementTree as ET
from zipfile import ZipFile

BASE=Path('/Users/virayatta/Library/Application Support/LeafLab-Presentation-20261029')
SOURCE=BASE/'output/LeafLab_Complete_Editable_50_Slides_2026-10-31_Member_Scripts.pptx'
READY=BASE/'output/LeafLab_Complete_Editable_50_Slides_2026-10-31_Three_Member_Scripts.pptx'
TARGET=Path(os.environ.get('LEAFLAB_NOTES_PPT',str(READY if READY.exists() else SOURCE)))
NS={'p':'http://schemas.openxmlformats.org/presentationml/2006/main','a':'http://schemas.openxmlformats.org/drawingml/2006/main'}
EMU=914400

class NativeNotesGeometry(unittest.TestCase):
    def test_every_notes_body_has_readable_full_page_dimensions(self):
        with ZipFile(TARGET) as z:
            for n in range(1,51):
                root=ET.fromstring(z.read(f'ppt/notesSlides/notesSlide{n}.xml'))
                for typ in ('body',):
                    shape=next(s for s in root.findall('.//p:sp',NS) if s.find('p:nvSpPr/p:nvPr/p:ph',NS).get('type')==typ)
                    ext=shape.find('p:spPr/a:xfrm/a:ext',NS)
                    self.assertIsNotNone(ext,f'missing native {typ} size on notes {n}')
                    self.assertGreater(int(ext.get('cx')),6*EMU)
                    self.assertGreater(int(ext.get('cy')),8*EMU)
                    off=shape.find('p:spPr/a:xfrm/a:off',NS)
                    self.assertLess(int(off.get('y')),EMU)

    def test_text_only_rehearsal_notes_have_no_broken_empty_print_placeholders(self):
        with ZipFile(TARGET) as z:
            for name in [f'ppt/notesSlides/notesSlide{n}.xml' for n in range(1,51)]+['ppt/notesMasters/notesMaster1.xml']:
                root=ET.fromstring(z.read(name))
                self.assertEqual([p.get('type') for p in root.findall('.//p:ph',NS)],['body'],name)

    def test_long_demo_operator_route_has_explicit_print_fit(self):
        # PowerPoint does not calculate a missing normAutofit fontScale at open.
        # The actual long-page render overflowed despite that flag being set.
        with ZipFile(TARGET) as z:
            root=ET.fromstring(z.read('ppt/notesSlides/notesSlide41.xml'))
            runs=root.findall('.//a:r',NS)
            self.assertGreater(sum(len(r.find('a:t',NS).text or '') for r in runs),4000)
            for run in runs:
                style=run.find('a:rPr',NS)
                self.assertIsNotNone(style,'long-route notes need an explicit font size')
                self.assertEqual(style.get('sz'),'800')
            for paragraph in root.findall('.//a:p',NS):
                spacing=paragraph.find('a:pPr/a:lnSpc/a:spcPts',NS)
                self.assertIsNotNone(spacing)
                self.assertEqual(spacing.get('val'),'900')

    def test_notes_master_and_slide_placeholder_indices_agree(self):
        with ZipFile(TARGET) as z:
            master=ET.fromstring(z.read('ppt/notesMasters/notesMaster1.xml'))
            mapping={p.get('type'):p.get('idx','0') for p in master.findall('.//p:ph',NS)}
            for n in range(1,51):
                root=ET.fromstring(z.read(f'ppt/notesSlides/notesSlide{n}.xml'))
                for ph in root.findall('.//p:ph',NS):
                    self.assertEqual(ph.get('idx','0'),mapping[ph.get('type')])

    def test_packaging_repair_keeps_every_note_word_and_all_visual_parts(self):
        baseline=json.loads((BASE/'.codex-finalizer/notes-layout-source-fingerprints-20261031.json').read_text())
        notes=json.loads((BASE/'fifty-member-scripts-20261031.json').read_text())
        with ZipFile(TARGET) as b:
            self.assertEqual(set(baseline['parts']),set(b.namelist()))
            for name in b.namelist():
                if name.startswith('ppt/notesSlides/') and name.endswith('.xml'):
                    n=int(name.rsplit('notesSlide',1)[1].split('.')[0])
                    actual=''.join(t.text or '' for t in ET.fromstring(b.read(name)).findall('.//a:t',NS))
                    self.assertEqual(notes[n-1]['notes']['text'].replace('\n',''),actual,name)
                elif not name.startswith('ppt/notesMasters/'):
                    self.assertEqual(baseline['parts'][name],hashlib.sha256(b.read(name)).hexdigest(),name)

if __name__=='__main__':unittest.main()
