"""Synthetic tests for copying only API-authored text and reviewed notes."""
import hashlib
import importlib.util
from pathlib import Path
import tempfile
import unittest
from zipfile import ZipFile

SCRIPT = Path(__file__).resolve().parents[2] / 'tools/preserve_leaflab_story_parts_20261102.py'
SPEC = importlib.util.spec_from_file_location('story_custody', SCRIPT)
custody = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(custody)
A = 'http://schemas.openxmlformats.org/drawingml/2006/main'


def note(text):
    return f'<notes xmlns:a="{A}"><a:p><a:r><a:t>{text}</a:t></a:r></a:p><a:p><a:r><a:t>Sources (not spoken): exact citation.</a:t></a:r></a:p></notes>'


def fixture(path, authored=False, ambiguous=False, bad_citation=False, link=False):
    parts = {'ppt/media/image.png': b'changed by exporter' if authored else b'protected media',
             'ppt/charts/chart1.xml': b'changed by exporter' if authored else b'protected chart',
             'ppt/embeddings/workbook.xlsx': b'protected workbook'}
    for n in range(1,45):
        text = 'Connected story' if authored and n == 1 else 'Original bridge' if n == 1 else f'Slide {n}'
        extra = '<a:t>Original bridge</a:t>' if ambiguous and n == 1 else ''
        geometry = 'changed by exporter' if authored else 'protected drawing'
        parts[f'ppt/slides/slide{n}.xml'] = f'<slide xmlns:a="{A}"><geometry>{geometry}</geometry><a:t>{text}</a:t>{extra}</slide>'.encode()
        text = 'New short narration' if authored and n == 1 else f'Original note {n}'
        payload = note(text)
        if authored and n == 1 and bad_citation:
            payload = payload.replace('exact citation.', 'wrong citation.')
        if authored and n == 1 and link:
            payload = payload.replace('<notes ', '<notes xmlns:r="relationships" r:id="new-link" ')
        parts[f'ppt/notesSlides/notesSlide{n}.xml'] = payload.encode()
    with ZipFile(path,'x') as archive:
        for name, content in parts.items():
            archive.writestr(name,content)
    return hashlib.sha256(path.read_bytes()).hexdigest()


class StoryCustody(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.source, self.authored, self.output = [self.root / name for name in ['source.zip','authored.zip','output.zip']]
        self.manifest = {'edits':[{'slide':1,'old':'Original bridge','new':'Connected story'}],
                         'notes':{'1':'New short narration\nSources (not spoken): exact citation.'}}

    def test_only_declared_text_and_notes_change(self):
        expected = fixture(self.source)
        fixture(self.authored,authored=True)
        proof = custody.preserve(self.source,self.authored,self.output,self.manifest,expected)
        self.assertIsInstance(proof,dict)
        self.assertEqual(proof['visibleChangedSlides'],[1])
        self.assertEqual(proof['noteChangedSlides'],[1])
        self.assertTrue(proof['allOtherSlideBytesIdentical'])
        with ZipFile(self.source) as source, ZipFile(self.output) as output:
            self.assertEqual(source.namelist(),output.namelist())
            for name in source.namelist():
                if name not in {'ppt/slides/slide1.xml','ppt/notesSlides/notesSlide1.xml'}:
                    self.assertEqual(source.read(name),output.read(name))
            self.assertEqual(output.read('ppt/slides/slide1.xml'),source.read('ppt/slides/slide1.xml').replace(b'Original bridge',b'Connected story'))

    def test_ambiguous_source_node_refused(self):
        expected = fixture(self.source,ambiguous=True)
        fixture(self.authored,authored=True)
        with self.assertRaisesRegex(ValueError,'one source text node'):
            custody.preserve(self.source,self.authored,self.output,self.manifest,expected)
        self.assertFalse(self.output.exists())

    def test_missing_authored_text_refused(self):
        expected = fixture(self.source)
        fixture(self.authored)
        with self.assertRaisesRegex(ValueError,'one authored text node'):
            custody.preserve(self.source,self.authored,self.output,self.manifest,expected)
        self.assertFalse(self.output.exists())

    def test_changed_citation_refused(self):
        expected = fixture(self.source)
        fixture(self.authored,authored=True,bad_citation=True)
        with self.assertRaisesRegex(ValueError,'citation'):
            custody.preserve(self.source,self.authored,self.output,self.manifest,expected)
        self.assertFalse(self.output.exists())

    def test_new_note_relationship_refused(self):
        expected = fixture(self.source)
        fixture(self.authored,authored=True,link=True)
        with self.assertRaisesRegex(ValueError,'relationship'):
            custody.preserve(self.source,self.authored,self.output,self.manifest,expected)
        self.assertFalse(self.output.exists())

    def test_demo_change_refused(self):
        expected = fixture(self.source)
        fixture(self.authored,authored=True)
        self.manifest['notes']['41'] = 'changed demo'
        with self.assertRaisesRegex(ValueError,'Demo'):
            custody.preserve(self.source,self.authored,self.output,self.manifest,expected)
        self.assertFalse(self.output.exists())

    def test_wrong_source_identity_refused(self):
        fixture(self.source)
        fixture(self.authored,authored=True)
        with self.assertRaisesRegex(ValueError,'SHA'):
            custody.preserve(self.source,self.authored,self.output,self.manifest,'0'*64)
        self.assertFalse(self.output.exists())

    def test_existing_destination_preserved(self):
        expected = fixture(self.source)
        fixture(self.authored,authored=True)
        self.output.write_bytes(b'keep')
        with self.assertRaisesRegex(ValueError,'new.*destination'):
            custody.preserve(self.source,self.authored,self.output,self.manifest,expected)
        self.assertEqual(self.output.read_bytes(),b'keep')


if __name__ == '__main__':
    unittest.main()
