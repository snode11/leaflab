"""Focused, synthetic package tests for removal of slides 45–50 only."""
import hashlib
import importlib.util
from pathlib import Path
import tempfile
import unittest
from zipfile import ZipFile

MODULE = Path(__file__).resolve().parents[2] / 'tools/retain_leaflab_main_parts_20261102.py'
SPEC = importlib.util.spec_from_file_location('main44', MODULE)
main44 = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(main44)
P = 'http://schemas.openxmlformats.org/presentationml/2006/main'
R = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'
PKG = 'http://schemas.openxmlformats.org/package/2006/relationships'


def fixture(path, count, custom_show=False, dangling=False, absolute=False):
    slide_ids = ''.join(f'<p:sldId id="{255+n}" r:id="slide{n}" />' for n in range(1, count+1))
    extra = '<p:custShowLst><p:custShow name="qa" id="1"><p:sldLst><p:sld r:id="slide45" /></p:sldLst></p:custShow></p:custShowLst>' if custom_show else ''
    parts = {
        'ppt/presentation.xml': f'<p:presentation xmlns:p="{P}" xmlns:r="{R}"><p:sldIdLst>{slide_ids}</p:sldIdLst>{extra}</p:presentation>',
        'ppt/_rels/presentation.xml.rels': f'<Relationships xmlns="{PKG}">' + ''.join(f'<Relationship Id="slide{n}" Type="{R}/slide" Target="{"/ppt/" if absolute else ""}slides/slide{n}.xml" />' for n in range(1, count+1)) + '</Relationships>',
        'docProps/app.xml': '<Properties><Slides>0</Slides><Notes>0</Notes><HiddenSlides>0</HiddenSlides></Properties>',
        'ppt/media/untouched.png': 'unchanged media bytes',
        'ppt/slideMasters/slideMaster1.xml': '<master />',
        'ppt/slideLayouts/slideLayout1.xml': '<layout />',
        'ppt/notesMasters/notesMaster1.xml': '<notesMaster />',
    }
    for n in range(1, count+1):
        hidden = ' show="0"' if n > 44 else ''
        parts[f'ppt/slides/slide{n}.xml'] = f'<p:sld xmlns:p="{P}"{hidden}><text>Slide {n}</text></p:sld>'
        link = f'<Relationship Id="bad" Type="{R}/slide" Target="slide45.xml" />' if dangling and n == 1 else ''
        parts[f'ppt/slides/_rels/slide{n}.xml.rels'] = f'<Relationships xmlns="{PKG}"><Relationship Id="notes" Type="{R}/notesSlide" Target="../notesSlides/notesSlide{n}.xml" />{link}</Relationships>'
        parts[f'ppt/notesSlides/notesSlide{n}.xml'] = f'<notes>Approved note {n}. Sources (not spoken): exact citation {n}.</notes>'
        parts[f'ppt/notesSlides/_rels/notesSlide{n}.xml.rels'] = f'<Relationships xmlns="{PKG}"><Relationship Id="slide" Type="{R}/slide" Target="../slides/slide{n}.xml" /></Relationships>'
    parts['[Content_Types].xml'] = '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">' + ''.join(f'<Override PartName="/{name}" ContentType="test" />' for name in parts if name.endswith('.xml')) + '</Types>'
    with ZipFile(path, 'x') as archive:
        for name, content in parts.items():
            archive.writestr(name, content)
    return hashlib.sha256(path.read_bytes()).hexdigest()


class MainSlideCustody(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.source = self.root / 'source.zip'
        self.authored = self.root / 'authored.zip'
        self.output = self.root / 'output.zip'

    def test_retains_44_ordered_slides_and_exact_protected_bytes(self):
        expected = fixture(self.source, 50)
        fixture(self.authored, 44)
        proof = main44.retain(self.source, self.authored, self.output, expected)
        self.assertIsInstance(proof, dict)
        self.assertEqual(proof['retainedSlides'], 44)
        self.assertEqual(len(proof['removedParts']), 24)
        self.assertTrue(proof['allRetainedSlidesAndNotesByteIdentical'])
        self.assertTrue(proof['noDanglingRelationships'])
        self.assertEqual(set(proof['changedParts']), {'ppt/presentation.xml', 'ppt/_rels/presentation.xml.rels', '[Content_Types].xml', 'docProps/app.xml'})
        with ZipFile(self.source) as before, ZipFile(self.output) as after:
            for name in after.namelist():
                if name not in proof['changedParts']:
                    self.assertEqual(before.read(name), after.read(name), name)
            self.assertIn(b'<Slides>44</Slides><Notes>44</Notes><HiddenSlides>0</HiddenSlides>', after.read('docProps/app.xml'))
            self.assertNotIn('ppt/notesSlides/notesSlide45.xml', after.namelist())

    def test_refuses_custom_shows_before_any_write(self):
        expected = fixture(self.source, 50, custom_show=True)
        fixture(self.authored, 44)
        with self.assertRaisesRegex(ValueError, 'custom.show|section'):
            main44.retain(self.source, self.authored, self.output, expected)
        self.assertFalse(self.output.exists())

    def test_resolves_absolute_package_targets_without_changing_order(self):
        fixture(self.source, 50, absolute=True)
        with ZipFile(self.source) as source:
            parts = {name: source.read(name) for name in source.namelist()}
        self.assertEqual([name for _, name in main44.ordered_slides(parts)],
                         [f'ppt/slides/slide{n}.xml' for n in range(1, 51)])

    def test_refuses_retained_links_to_removed_slides(self):
        expected = fixture(self.source, 50, dangling=True)
        fixture(self.authored, 44)
        with self.assertRaisesRegex(ValueError, 'Dangling'):
            main44.retain(self.source, self.authored, self.output, expected)
        self.assertFalse(self.output.exists())

    def test_refuses_wrong_public_export_count(self):
        expected = fixture(self.source, 50)
        fixture(self.authored, 50)
        with self.assertRaisesRegex(ValueError, '44'):
            main44.retain(self.source, self.authored, self.output, expected)
        self.assertFalse(self.output.exists())

    def test_refuses_wrong_source_identity(self):
        fixture(self.source, 50)
        fixture(self.authored, 44)
        with self.assertRaisesRegex(ValueError, 'SHA'):
            main44.retain(self.source, self.authored, self.output, '0' * 64)
        self.assertFalse(self.output.exists())

    def test_does_not_overwrite_existing_destination(self):
        expected = fixture(self.source, 50)
        fixture(self.authored, 44)
        self.output.write_bytes(b'keep')
        with self.assertRaisesRegex(ValueError, 'new.*destination'):
            main44.retain(self.source, self.authored, self.output, expected)
        self.assertEqual(self.output.read_bytes(), b'keep')


if __name__ == '__main__':
    unittest.main()
