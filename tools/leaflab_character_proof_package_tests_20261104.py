from pathlib import Path
import os
import unittest
from hashlib import sha256
from leaflab_botanical_package_20261103 import load,xml,ordered_parts,related,NS,body_digest

BUILD=Path('/Users/virayatta/Library/Application Support/LeafLab-Presentation-20261029/.character-proof-20261104.4CrpKa')
SOURCE=Path('/Users/virayatta/Downloads/LeafLab_Botanical_Editorial_32_Slides_2026-11-03.pptx')
REVISION=os.environ.get('LEAFLAB_CHARACTER_REVISION','v1')
CANDIDATE=Path(os.environ.get('LEAFLAB_CHARACTER_CANDIDATE',str(BUILD/f'character-{REVISION}.preserved.pptx')))
MAP=[1,14,23,32]

class CharacterPackageTests(unittest.TestCase):
    def parts(self):
        self.assertTrue(CANDIDATE.exists(),'the four-page private candidate has not been authored yet')
        return load(CANDIDATE)
    def test_source_identity_is_unchanged(self):
        self.assertEqual(sha256(SOURCE.read_bytes()).hexdigest(),'6fc06532688e6a648fddceccdac26414ce34c5cf304c449fe4ec2faea317718b')
    def test_four_visible_pages_and_exact_canvas(self):
        parts=self.parts();slides=ordered_parts(parts);self.assertEqual(len(slides),4)
        for s in slides:self.assertNotIn(xml(parts[s]).get('show','1'),['0','false'])
        size=xml(parts['ppt/presentation.xml']).find('p:sldSz',NS)
        self.assertEqual([int(size.get(k)) for k in ['cx','cy']],[12192000,6858000])
    def test_all_four_complete_source_notes_are_exact(self):
        parts=self.parts();source=load(SOURCE);ss=ordered_parts(source)
        for n,s in zip(MAP,ordered_parts(parts)):
            old=source[related(source,ss[n-1],'notesSlide')];new=parts[related(parts,s,'notesSlide')]
            self.assertEqual(new,old);self.assertEqual(body_digest(new),body_digest(old))
    def test_photos_and_method_stay_native(self):
        parts=self.parts();roots=[xml(parts[s]) for s in ordered_parts(parts)]
        self.assertEqual([len(r.findall('.//p:pic',NS)) for r in roots],[1,12,0,1])
        self.assertEqual([len(r.findall('.//p:cxnSp',NS)) for r in roots],[0,4,0,0])
        self.assertTrue(all(len(r.findall('.//p:sp',NS))>=4 for r in roots))
    def test_both_named_same_view_connections_are_correct(self):
        parts=self.parts();r=xml(parts[ordered_parts(parts)[1]])
        names={n.get('id'):n.get('name') for n in r.findall('.//p:cNvPr',NS)}
        actual=[]
        for c in r.findall('.//p:cxnSp',NS):
            a=c.find('p:nvCxnSpPr/p:cNvCxnSpPr/a:stCxn',NS);b=c.find('p:nvCxnSpPr/p:cNvCxnSpPr/a:endCxn',NS)
            self.assertIsNotNone(a);self.assertIsNotNone(b)
            actual.append((names[a.get('id')],names[b.get('id')]))
            self.assertEqual(c.find('p:spPr/a:ln/a:tailEnd',NS).get('type'),'triangle')
        # PPTX stores these independent connectors in reverse drawing order.
        self.assertCountEqual(actual,[('overview-photo-anchor','overview-student'),('overview-teacher','overview-student'),('detail-photo-anchor','detail-student'),('detail-teacher','detail-student')])
    def test_result_values_remain_exact(self):
        parts=self.parts();r=xml(parts[ordered_parts(parts)[2]]);text='\n'.join(r.xpath('.//a:t/text()',namespaces=NS))
        for value in ['86.82%','91.21%','+4.40','+3.6805 to +5.1030','98.75%','6,149','102 classes','3 fitted seeds']:
            self.assertIn(value,text)
    def test_original_master_layouts_and_theme_are_exact(self):
        parts=self.parts();source=load(SOURCE)
        for n,data in source.items():
            if n.startswith(('ppt/slideMasters/','ppt/slideLayouts/','ppt/theme/')):self.assertEqual(parts[n],data,n)

    @unittest.skipUnless(REVISION=='v2','focused review refinements apply to v2')
    def test_research_focused_cover_copy(self):
        parts=self.parts();root=xml(parts[ordered_parts(parts)[0]])
        text='\n'.join(root.xpath('.//a:t/text()',namespaces=NS))
        for value in ['Teaching a compact','flower recognizer','Controlled teaching study']:
            self.assertIn(value,text)

    @unittest.skipUnless(REVISION=='v2','focused review refinements apply to v2')
    def test_closing_photo_is_a_purposeful_inset_with_pixel_caption(self):
        parts=self.parts();root=xml(parts[ordered_parts(parts)[3]])
        pictures=root.findall('.//p:pic',NS);self.assertEqual(len(pictures),1)
        size=pictures[0].find('p:spPr/a:xfrm/a:ext',NS)
        self.assertTrue(350*9525<=int(size.get('cx'))<=420*9525)
        self.assertEqual(size.get('cx'),size.get('cy'))
        text='\n'.join(root.xpath('.//a:t/text()',namespaces=NS))
        self.assertIn('Historical student input / 224×224',text)
        self.assertIn('Illustrative input, not a test result',text)

    @unittest.skipUnless(REVISION=='v2','editable picture labels added during v2 packaging')
    def test_all_picture_objects_have_readable_names_from_alt_text(self):
        parts=self.parts()
        for part in ordered_parts(parts):
            root=xml(parts[part])
            for pic in root.findall('.//p:pic',NS):
                meta=pic.find('p:nvPicPr/p:cNvPr',NS)
                self.assertTrue(meta.get('descr'))
                self.assertEqual(meta.get('name'),meta.get('descr'))

if __name__=='__main__':unittest.main()
