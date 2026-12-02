import importlib.util
from pathlib import Path
import unittest

TOOL = Path(__file__).parents[2] / 'tools/preserve_leaflab_flowers_parts_20261102.py'


class FlowersCustodyTests(unittest.TestCase):
    def setUp(self):
        self.assertTrue(TOOL.exists(), 'Flowers source-preserving package adapter must exist')
        spec = importlib.util.spec_from_file_location('flowers_custody', TOOL)
        self.module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.module)

    def test_only_publicly_authored_words_enter_source_style(self):
        before = b'<p:sp xmlns:p="p" xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"><a:p><a:r><a:rPr sz="3200"/><a:t>old</a:t></a:r></a:p></p:sp>'
        authored = before.replace(b'sz="3200"', b'sz="1000"').replace(b'>old<', b'>new<')
        result = self.module.copy_text_nodes(before, authored)
        self.assertIn(b'sz="3200"', result)
        self.assertNotIn(b'sz="1000"', result)
        self.assertIn(b'>new<', result)

    def test_unexpected_text_restructure_is_rejected(self):
        with self.assertRaises(ValueError):
            self.module.copy_text_nodes(b'<a:t>one</a:t>', b'<a:t>two</a:t><a:t>runs</a:t>')

    def test_full_package_xml_can_be_read_without_mutation(self):
        xml = b'<?xml version="1.0" encoding="utf-8"?><p:sld><a:p><a:r><a:t>Flowers</a:t></a:r></a:p></p:sld>'
        self.assertEqual(self.module.text_value(xml), 'Flowers')

    def test_picture_binding_resolves_absolute_package_paths(self):
        parts = {
            'ppt/slides/slide1.xml': b'<p:pic><a:blip r:embed="rId2"/></p:pic>',
            'ppt/slides/_rels/slide1.xml.rels': b'<Relationships><Relationship Id="rId2" Target="/ppt/media/flower.jpg"/></Relationships>',
        }
        self.assertEqual(self.module.picture_binding(parts, 1, 0)[3], 'ppt/media/flower.jpg')

    def test_manifest_rejects_wrong_or_repeated_mapping(self):
        for mapping in [list(range(1,33)), [1]*32, list(range(1,45))]:
            with self.assertRaises(ValueError):
                self.module.validate_mapping(mapping)


if __name__ == '__main__':
    unittest.main()
