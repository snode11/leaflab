"""Synthetic package tests; no research assets, model execution or downloads."""
import hashlib
import importlib.util
from pathlib import Path
import tempfile
import unittest
from zipfile import ZipFile

MODULE = Path(__file__).resolve().parents[2] / 'tools/restore_leaflab_chart_workbook_20261101.py'
spec = importlib.util.spec_from_file_location('chart_adapter', MODULE)
adapter = importlib.util.module_from_spec(spec)
spec.loader.exec_module(adapter)


class ChartCustodyTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='leaflab-chart-fixture-')
        self.addCleanup(self.temp.cleanup)
        root = Path(self.temp.name)
        self.source, self.candidate, self.output = [root / n for n in ('source.pptx', 'candidate.pptx', 'output.pptx')]
        self.chart = 'ppt/charts/chart1.xml'
        self.rels = 'ppt/charts/_rels/chart1.xml.rels'
        self.book = 'ppt/embeddings/test.xlsx'
        chart = f'<c:chartSpace xmlns:c="{adapter.C}"><c:chart><c:val>7</c:val></c:chart></c:chartSpace>'
        source_chart = chart.replace('</c:chartSpace>', '<c:externalData/></c:chartSpace>')
        source_types = f'<Types xmlns="{adapter.CT}"><Default Extension="xlsx" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"/></Types>'
        self.original = {
            self.chart: source_chart.encode(),
            self.rels: f'<Relationships xmlns="{adapter.R}"><Relationship Type="example/package" Target="../embeddings/test.xlsx" Id="rId1"/></Relationships>'.encode(),
            self.book: b'synthetic workbook bytes; not a real research workbook',
            '[Content_Types].xml': source_types.encode(),
        }
        self.candidate_parts = {
            self.chart: chart.encode(),
            '[Content_Types].xml': f'<Types xmlns="{adapter.CT}"/>'.encode(),
            'ppt/slides/slide1.xml': b'<slide>public API authored content</slide>',
        }
        self.write_zip(self.source, self.original)
        self.write_zip(self.candidate, self.candidate_parts)
        self.expected = hashlib.sha256(self.source.read_bytes()).hexdigest()

    @staticmethod
    def write_zip(path, parts):
        with ZipFile(path, 'w') as archive:
            for name, value in parts.items():
                archive.writestr(name, value)

    def test_explicit_current_source_preserves_chart_workbook_and_other_parts(self):
        report = adapter.restore(self.source, self.candidate, self.output, expected_sha=self.expected)
        self.assertTrue(report['otherPartsUnchanged'])
        with ZipFile(self.output) as output:
            for name in (self.chart, self.rels, self.book):
                self.assertEqual(output.read(name), self.original[name])
            self.assertEqual(output.read('ppt/slides/slide1.xml'), self.candidate_parts['ppt/slides/slide1.xml'])

    def test_wrong_source_hash_stops_before_writing(self):
        with self.assertRaises(AssertionError):
            adapter.restore(self.source, self.candidate, self.output, expected_sha='0' * 64)
        self.assertFalse(self.output.exists())

    def test_default_historical_hash_guard_remains(self):
        with self.assertRaises(AssertionError):
            adapter.restore(self.source, self.candidate, self.output)
        self.assertFalse(self.output.exists())

    def test_changed_chart_meaning_is_not_overwritten(self):
        self.candidate_parts[self.chart] = self.candidate_parts[self.chart].replace(b'>7<', b'>8<')
        self.write_zip(self.candidate, self.candidate_parts)
        with self.assertRaisesRegex(AssertionError, 'Chart meaning changed'):
            adapter.restore(self.source, self.candidate, self.output, expected_sha=self.expected)
        self.assertFalse(self.output.exists())

    def test_existing_output_is_never_overwritten(self):
        self.output.write_bytes(b'existing user file')
        with self.assertRaises(RuntimeError):
            adapter.restore(self.source, self.candidate, self.output, expected_sha=self.expected)
        self.assertEqual(self.output.read_bytes(), b'existing user file')


if __name__ == '__main__':
    unittest.main()
