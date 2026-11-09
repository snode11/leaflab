"""Regression for restoring three native-serialized cache tokens, not numbers."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import posixpath
import unittest
from zipfile import ZipFile

from lxml import etree as E

BUILD = Path('/Users/virayatta/Library/Application Support/LeafLab-Presentation-20261029/.botanical-polish-20261104.WeDFT8')
BASE = BUILD / 'output/LeafLab_Botanical_Refined_32_Slides_2026-11-04_v7.pptx'
BASE_SHA = '2dfa26249817e810a1299e38fc35ed7442d8238b484156396c4aed447f83bfd2'
REFERENCE = BUILD / 'output/LeafLab_Botanical_Refined_32_Slides_2026-11-04_v6.pptx'
REFERENCE_SHA = '45bcf87954d7b6a8c189cef762acaf33c88650451da380a4863aec6896c1c3a7'
OLD = b'<c:v>-6.9199999999999998E-2</c:v>'
NEW = b'<c:v>-0.0692</c:v>'
NS = {'p': 'http://schemas.openxmlformats.org/presentationml/2006/main',
      'c': 'http://schemas.openxmlformats.org/drawingml/2006/chart',
      'r': 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'}
CANDIDATE = BASE


def chart28(z):
    def rels(owner):
        part = posixpath.join(posixpath.dirname(owner), '_rels', posixpath.basename(owner) + '.rels')
        return {r.get('Id'): posixpath.normpath(posixpath.join(posixpath.dirname(owner), r.get('Target')))
                for r in E.fromstring(z.read(part)) if r.get('TargetMode') != 'External'}
    ids = E.fromstring(z.read('ppt/presentation.xml')).findall('p:sldIdLst/p:sldId', NS)
    assert len(ids) == 32
    slide = rels('ppt/presentation.xml')[ids[27].get('{' + NS['r'] + '}id')]
    ref = E.fromstring(z.read(slide)).find('.//c:chart', NS)
    part = rels(slide)[ref.get('{' + NS['r'] + '}id')]
    return part, z.read(part)


def tokens(blob):
    return E.fromstring(blob).xpath('.//c:numCache/c:pt/c:v/text()', namespaces=NS)


class NativeCacheTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base, cls.reference, cls.after = ZipFile(BASE), ZipFile(REFERENCE), ZipFile(CANDIDATE)
        cls.part, cls.before = chart28(cls.base)
        _, cls.original = chart28(cls.reference)
        cls.after_part, cls.result = chart28(cls.after)

    @classmethod
    def tearDownClass(cls):
        cls.base.close(); cls.reference.close(); cls.after.close()

    def test_01_frozen_v6_and_v7_are_unchanged(self):
        self.assertEqual(sha256(BASE.read_bytes()).hexdigest(), BASE_SHA)
        self.assertEqual(sha256(REFERENCE.read_bytes()).hexdigest(), REFERENCE_SHA)

    def test_02_cache_text_matches_the_reviewed_v6_original_exactly(self):
        self.assertEqual(tokens(self.result), tokens(self.original))

    def test_03_only_three_exact_tokens_change_within_the_chart_bytes(self):
        self.assertEqual(self.before.count(OLD), 3)
        self.assertEqual(self.result, self.before.replace(OLD, NEW))
        self.assertEqual([i for i, (a, b) in enumerate(zip(tokens(self.before), tokens(self.result))) if a != b], [4, 8, 9])

    def test_04_all_numeric_values_are_exactly_binary64_identical(self):
        self.assertEqual(len(tokens(self.before)), len(tokens(self.result)))
        self.assertEqual([float(x).hex() for x in tokens(self.before)], [float(x).hex() for x in tokens(self.result)])

    def test_05_only_chart28_part_changes_and_all_other_parts_are_exact(self):
        self.assertEqual(self.base.namelist(), self.after.namelist())
        self.assertEqual(self.part, self.after_part)
        self.assertEqual([p for p in self.base.namelist() if self.base.read(p) != self.after.read(p)], [self.part])
        self.assertEqual(self.base.read('ppt/charts/chart1.xml'), self.after.read('ppt/charts/chart1.xml'))
        self.assertIsNone(self.after.testzip())


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('candidate', type=Path)
    parser.add_argument('--report', type=Path)
    args = parser.parse_args()
    CANDIDATE = args.candidate
    result = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(NativeCacheTests))
    report = {'schemaVersion': 'leaflab.botanical-native-cache-regression.v1',
              'candidate': str(CANDIDATE), 'sha256': sha256(CANDIDATE.read_bytes()).hexdigest(),
              'testsRun': result.testsRun, 'successful': result.wasSuccessful(),
              'failures': [{'test': str(test), 'message': message} for test, message in result.failures],
              'errors': [{'test': str(test), 'message': message} for test, message in result.errors]}
    if args.report:
        with args.report.open('x') as f:
            json.dump(report, f, indent=2); f.write('\n')
    raise SystemExit(0 if result.wasSuccessful() else 1)
