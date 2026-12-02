from pathlib import Path
import json
import os
import unittest
from hashlib import sha256
from lxml import etree as E
from leaflab_botanical_package_20261103 import load,xml,ordered_parts,related,NS,relpath,resolve_target

BUILD=Path('/Users/virayatta/Library/Application Support/LeafLab-Presentation-20261029/.botanical-polish-20261104.WeDFT8')
SOURCE=Path('/Users/virayatta/Downloads/LeafLab_Botanical_Editorial_32_Slides_2026-11-03.pptx')
REVISION=os.environ.get('LEAFLAB_POLISH_REVISION','v1')
CANDIDATE=Path(os.environ.get('LEAFLAB_POLISH_CANDIDATE',str(BUILD/f'polish-{REVISION}.preserved.pptx')))
CHANGED={1,4,5,6,13,14,15,24,30,32}

def body(parts,slide):
    return xml(parts[related(parts,slide,'notesSlide')]).xpath('.//p:sp[p:nvSpPr/p:nvPr/p:ph[@type="body"]]/p:txBody',namespaces=NS)[0]
def canonical(node):return E.tostring(node,method='c14n')
def ss_page(parts,part):return ordered_parts(parts).index(part)+1

class BotanicalPolishPackageTests(unittest.TestCase):
    def parts(self):
        self.assertTrue(CANDIDATE.exists(),'private refinement candidate not authored yet')
        return load(CANDIDATE)
    def test_released_original_remains_exact(self):
        self.assertEqual(sha256(SOURCE.read_bytes()).hexdigest(),'6fc06532688e6a648fddceccdac26414ce34c5cf304c449fe4ec2faea317718b')
    def test_32_visible_pages_exact_order_and_canvas(self):
        p=self.parts();s=load(SOURCE);self.assertEqual(ordered_parts(p),ordered_parts(s));self.assertEqual(len(ordered_parts(p)),32)
        self.assertEqual(p['ppt/presentation.xml'],s['ppt/presentation.xml'])
        for n in ordered_parts(p):self.assertNotIn(xml(p[n]).get('show','1'),['0','false'])
    def test_unchanged_slides_are_whole_part_byte_identical(self):
        p=self.parts();s=load(SOURCE)
        for i,n in enumerate(ordered_parts(s),1):
            if i not in CHANGED:self.assertEqual(p[n],s[n],f'page {i}')
    def test_all_original_spoken_and_operator_note_paragraphs_are_exact_prefix(self):
        p=self.parts();s=load(SOURCE)
        for i,n in enumerate(ordered_parts(s),1):
            before=list(body(s,n));after=list(body(p,n))
            split=next((j for j,x in enumerate(before) if 'Sources (not spoken):' in ''.join(x.itertext())),len(before))
            self.assertEqual([canonical(x) for x in after[:split]],[canonical(x) for x in before[:split]],f'page {i}')
            if i not in CHANGED:self.assertEqual(p[related(p,n,'notesSlide')],s[related(s,n,'notesSlide')])
    def test_all_master_layout_chart_workbook_parts_are_exact(self):
        p=self.parts();s=load(SOURCE)
        for n,b in s.items():
            if n.startswith(('ppt/slideMasters/','ppt/slideLayouts/','ppt/theme/','ppt/charts/','ppt/slides/charts/','ppt/embeddings/')):self.assertEqual(p[n],b,n)
    def test_all_native_tables_and_original_connections_are_exact(self):
        p=self.parts();s=load(SOURCE)
        for n in ordered_parts(s):
            before=xml(s[n]);after=xml(p[n])
            if ss_page(s,n)==24:
                self.assertEqual(after.xpath('.//a:tbl//a:t/text()',namespaces=NS),before.xpath('.//a:tbl//a:t/text()',namespaces=NS))
            for xpath in ([] if ss_page(s,n)==24 else ['.//a:tbl'])+([] if ss_page(s,n) in [4,5,14,30] else ['.//p:cxnSp']):
                self.assertEqual([canonical(x) for x in after.findall(xpath,NS)],[canonical(x) for x in before.findall(xpath,NS)],n+xpath)
    def test_original_theme_cover_and_headline_are_retained(self):
        p=self.parts();s=load(SOURCE);ss=ordered_parts(s)
        for page in [1,23,30,32]:
            before=xml(s[ss[page-1]]);after=xml(p[ss[page-1]])
            self.assertEqual(canonical(after.find('p:cSld/p:bg',NS)),canonical(before.find('p:cSld/p:bg',NS)))
        self.assertEqual(p[ss[22]],s[ss[22]])
        cover='\n'.join(xml(p[ss[0]]).xpath('.//a:t/text()',namespaces=NS));self.assertIn('LeafLab',cover);self.assertNotIn('Leaf\nLab',cover)
    def test_changed_photos_have_manifest_provenance(self):
        p=self.parts();receipt=json.loads((BUILD/f'polish-{REVISION}-custody.json').read_text())
        self.assertGreaterEqual(len(receipt['imageChanges']),3)
        for row in receipt['imageChanges']:
            self.assertEqual(sha256(p[row['packageMedia']]).hexdigest(),row['assetSha256'])
            self.assertTrue(row['assetRole']);self.assertTrue(row['assetId']);self.assertTrue(row['nativePictureName'])
    def test_recorded_demo_pair_uses_exact_saved_pixels_and_scores(self):
        p=self.parts();n=ordered_parts(p)[29];root=xml(p[n]);text=' '.join(root.xpath('.//a:t/text()',namespaces=NS))
        for token in ['0.5009','0.9296','1.0000','Pink primrose','training-reference','uncalibrated','truth unknown','Load','Run']:self.assertIn(token,text)
        hashes=[]
        rels={x.get('Id'):resolve_target(n,x.get('Target')) for x in xml(p[relpath(n)]) if x.get('Type').endswith('/image')}
        for pic in root.findall('.//p:pic',NS):hashes.append(sha256(p[rels[pic.find('p:blipFill/a:blip',NS).get('{'+NS['r']+'}embed')]]).hexdigest())
        self.assertEqual(set(hashes),{'94d1df6046103a979c3527f102ffb9011830601163295ff65ffb623c32f568b3','efce9b6916c24344e9eeab40d7f50709e763e5504d479203f19cabbcd142069f'})
    def test_ten_bound_inputs_and_native_paired_chart(self):
        p=self.parts();receipt=json.loads((BUILD/f'polish-{REVISION}-custody.json').read_text());self.assertEqual(receipt['changedPages'],sorted(CHANGED))
        for page in [4,6,13,14]:
            rows=[r for r in receipt['imageChanges'] if r['page']==page]
            self.assertTrue({'overview',*[f'detail-{i:02}' for i in range(1,10)]}.issubset({r['assetId'] for r in rows}))
        charts=[i for i,n in enumerate(ordered_parts(p),1) if xml(p[n]).xpath('.//c:chart',namespaces=NS)]
        self.assertEqual(charts,[24,25,28])
    def test_new_photographs_keep_full_original_aspect(self):
        p=self.parts();receipt=json.loads((BUILD/f'polish-{REVISION}-custody.json').read_text())
        for row in receipt['imageChanges']:
            self.assertLess(abs(row['packageFrame'][2]/row['packageFrame'][3]-row['assetWidth']/row['assetHeight']),.002,row['nativePictureName'])
            self.assertTrue(row['aspectRatioExact'])
    def test_paired_chart_has_no_unsolicited_series_or_legend_labels(self):
        p=self.parts();r=xml(p['ppt/charts/botanicalPolishPaired24.xml'])
        series=r.findall('.//c:scatterChart/c:ser',NS);self.assertEqual(len(series),3)
        for s in series:
            for tag in ['showLegendKey','showVal','showCatName','showSerName']:
                e=s.find('c:dLbls/c:'+tag,NS);self.assertIsNotNone(e,tag);self.assertEqual(e.get('val'),'0')
            for label in s.findall('c:dLbls/c:dLbl',NS):
                e=label.find('c:showLegendKey',NS);self.assertIsNotNone(e);self.assertEqual(e.get('val'),'0')
                self.assertLess(list(label).index(e),list(label).index(label.find('c:showVal',NS)))
    def test_reviewed_geometry_and_model_labels_are_explicit(self):
        p=self.parts();slides=ordered_parts(p)
        text5=' '.join(xml(p[slides[4]]).xpath('.//a:t/text()',namespaces=NS))
        for token in ['3 × 3','half-width','half-height']:self.assertIn(token,text5)
        text30=' '.join(xml(p[slides[29]]).xpath('.//a:t/text()',namespaces=NS))
        for token in ['A17: Ordinary','B17: View-matched','Fixed learned weights']:self.assertIn(token,text30)
    def test_no_generated_decoration_enters_the_package(self):
        p=self.parts();forbidden='b2b68fd90403749728d42af277fc88c146dd19be5aa65f95daa8b1c211bf1c0b'
        self.assertFalse(any(sha256(b).hexdigest()==forbidden for b in p.values()))
    def test_no_relationship_points_to_a_missing_part(self):
        p=self.parts()
        for n,b in p.items():
            if not n.endswith('.rels'):continue
            owner='' if n=='_rels/.rels' else str(Path(n).parent.parent/Path(n).name[:-5])
            for r in xml(b):
                if r.get('TargetMode')!='External':self.assertIn(resolve_target(owner,r.get('Target')),p,(n,r.get('Target')))

if __name__=='__main__':unittest.main()
