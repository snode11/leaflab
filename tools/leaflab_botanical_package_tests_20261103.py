import importlib.util
from pathlib import Path
import unittest

TARGET=Path(__file__).with_name('leaflab_botanical_package_20261103.py')
if TARGET.exists():
    spec=importlib.util.spec_from_file_location('botanical_package', TARGET)
    package=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(package)
else:
    package=None

class CustodyTests(unittest.TestCase):
    def test_preservation_adapter_exists(self):
        self.assertIsNotNone(package)

    def test_relative_relationship_paths_resolve(self):
        self.assertEqual(getattr(package,'resolve_target',lambda *a:None)('ppt/slides/slide9.xml','../media/image2.png'),'ppt/media/image2.png')

    def test_absolute_relationship_paths_resolve(self):
        self.assertEqual(getattr(package,'resolve_target',lambda *a:None)('ppt/slides/slide9.xml','/ppt/media/image2.png'),'ppt/media/image2.png')

    def test_native_master_and_layout_are_protected(self):
        check=getattr(package,'is_protected',lambda x:False)
        self.assertTrue(check('ppt/slideMasters/leaflabMaster1.xml'))
        self.assertTrue(check('ppt/slideLayouts/leaflabLayout13.xml'))
        self.assertTrue(check('ppt/embeddings/Microsoft_Excel_Sheet2.xlsx'))
        self.assertFalse(check('ppt/slides/slide4.xml'))

    def test_nested_chart_parts_are_not_discarded_as_slides(self):
        check=getattr(package,'is_slide_content',lambda x:True)
        self.assertFalse(check('ppt/slides/charts/chart1.xml'))
        self.assertFalse(check('ppt/slides/charts/_rels/chart1.xml.rels'))
        self.assertTrue(check('ppt/slides/slide6.xml'))
        self.assertTrue(check('ppt/slides/_rels/slide6.xml.rels'))

    def test_zero_reference_is_selected_by_name_not_series_position(self):
        select=getattr(package,'named_chart_series',lambda *args:None)
        root=package.xml(b'<c:chartSpace xmlns:c="http://schemas.openxmlformats.org/drawingml/2006/chart"><c:chart><c:plotArea><c:scatterChart><c:ser><c:tx><c:v>C minus D</c:v></c:tx></c:ser><c:ser><c:tx><c:v>Zero difference</c:v></c:tx></c:ser></c:scatterChart></c:plotArea></c:chart></c:chartSpace>')
        series=select(root,'Zero difference')
        self.assertIsNotNone(series)
        self.assertEqual(series.find('c:tx/c:v',package.NS).text,'Zero difference')

    def test_body_hash_is_sensitive_to_spacing(self):
        digest=getattr(package,'body_digest',lambda x:None)
        a=b'<p:notes xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"><p:cSld><p:spTree><p:sp><p:nvSpPr><p:nvPr><p:ph type="body"/></p:nvPr></p:nvSpPr><p:txBody><a:p><a:r><a:t>A  B</a:t></a:r></a:p></p:txBody></p:sp></p:spTree></p:cSld></p:notes>'
        self.assertIsNotNone(digest(a))
        self.assertNotEqual(digest(a),digest(a.replace(b'A  B',b'A B')))

if __name__=='__main__':
    unittest.main()
