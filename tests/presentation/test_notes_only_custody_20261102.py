"""Small synthetic ZIP fixtures only; no project model/data or native app use."""
import hashlib
import importlib.util
from pathlib import Path
import tempfile
import unittest
from zipfile import ZipFile

tool = Path(__file__).resolve().parents[2] / 'tools/preserve_leaflab_visual_parts_20261102.py'
spec = importlib.util.spec_from_file_location('notes_custody', tool)
adapter = importlib.util.module_from_spec(spec)
spec.loader.exec_module(adapter)


class NotesOnlyCustodyTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='leaflab-notes-fixture-')
        self.addCleanup(self.temp.cleanup)
        root = Path(self.temp.name)
        self.source, self.authored, self.output = [root / n for n in ('source.pptx', 'authored.pptx', 'output.pptx')]
        self.source_parts = {'ppt/slides/slide1.xml': b'original visual content', 'ppt/media/photo.png': b'original photo', 'ppt/embeddings/chart.xlsx': b'original workbook', 'ppt/notesMasters/notesMaster1.xml': b'original note geometry'}
        self.authored_parts = {'ppt/slides/slide1.xml': b'export-normalized visuals must not replace the original'}
        for n in range(1, 51):
            name = f'ppt/notesSlides/notesSlide{n}.xml'
            self.source_parts[name] = b'<notes>original words</notes>'
            self.authored_parts[name] = f'<notes>new public-API note {n}</notes>'.encode()
        self.write(self.source, self.source_parts)
        self.write(self.authored, self.authored_parts)
        self.expected = hashlib.sha256(self.source.read_bytes()).hexdigest()

    @staticmethod
    def write(path, parts):
        with ZipFile(path, 'w') as package:
            for name, payload in parts.items():
                package.writestr(name, payload)

    def test_only_the_fifty_authored_note_parts_replace_source_bytes(self):
        report = adapter.preserve(self.source, self.authored, self.output, self.expected)
        self.assertTrue(self.output.exists())
        with ZipFile(self.output) as output:
            self.assertEqual(set(output.namelist()), set(self.source_parts))
            for name in self.source_parts:
                expected = self.authored_parts[name] if name.startswith('ppt/notesSlides/') else self.source_parts[name]
                self.assertEqual(output.read(name), expected, name)
        self.assertEqual(report['notesReplaced'], 50)
        self.assertTrue(report['allOtherPartsByteIdentical'])

    def test_wrong_source_identity_stops_before_writing(self):
        with self.assertRaises(AssertionError):
            adapter.preserve(self.source, self.authored, self.output, '0' * 64)
        self.assertFalse(self.output.exists())

    def test_new_note_relationship_requires_escalation_not_a_silent_dangling_link(self):
        self.authored_parts['ppt/notesSlides/notesSlide1.xml'] = b'<notes r:embed="newImage" />'
        self.write(self.authored, self.authored_parts)
        with self.assertRaises(ValueError):
            adapter.preserve(self.source, self.authored, self.output, self.expected)
        self.assertFalse(self.output.exists())

    def test_preexisting_output_is_preserved(self):
        self.output.write_bytes(b'user output')
        with self.assertRaises(RuntimeError):
            adapter.preserve(self.source, self.authored, self.output, self.expected)
        self.assertEqual(self.output.read_bytes(), b'user output')


if __name__ == '__main__':
    unittest.main()
