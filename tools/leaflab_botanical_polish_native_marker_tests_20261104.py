"""Focused regression for the native-PowerPoint page24 marker repair.

Run against the native-normalized v6 base first (expected RED), then v7.
This test does not mutate a presentation or reuse the Main-owned audit.
"""
import argparse
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import posixpath
import unittest
from zipfile import ZipFile

from lxml import etree as E

BUILD = Path('/Users/virayatta/Library/Application Support/LeafLab-Presentation-20261029/.botanical-polish-20261104.WeDFT8')
BASE = BUILD / 'native-powerpoint.l84oZ7/LeafLab_Repaired_Diagnostic_v6.pptx'
BASE_SHA = 'f29739e195f585e3b05d1c98444ad8f0ae66cb5916daa3d8a1f2d60bb17fb803'
SOURCE = Path('/Users/virayatta/Downloads/LeafLab_Botanical_Editorial_32_Slides_2026-11-03.pptx')
SOURCE_SHA = '6fc06532688e6a648fddceccdac26414ce34c5cf304c449fe4ec2faea317718b'
NS = {'p': 'http://schemas.openxmlformats.org/presentationml/2006/main',
      'a': 'http://schemas.openxmlformats.org/drawingml/2006/main',
      'c': 'http://schemas.openxmlformats.org/drawingml/2006/chart',
      'r': 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'}
CANDIDATE = BASE


def resolved_chart(z):
    def relationships(owner):
        relpath = posixpath.join(posixpath.dirname(owner), '_rels', posixpath.basename(owner) + '.rels')
        return {r.get('Id'): posixpath.normpath(posixpath.join(posixpath.dirname(owner), r.get('Target')))
                for r in E.fromstring(z.read(relpath)) if r.get('TargetMode') != 'External'}
    pr = relationships('ppt/presentation.xml')
    ids = E.fromstring(z.read('ppt/presentation.xml')).findall('p:sldIdLst/p:sldId', NS)
    assert len(ids) == 32
    slide = pr[ids[23].get('{' + NS['r'] + '}id')]
    ref = E.fromstring(z.read(slide)).find('.//c:chart', NS)
    part = relationships(slide)[ref.get('{' + NS['r'] + '}id')]
    return part, E.fromstring(z.read(part))


def canonical_without_repair_styles(root):
    root = deepcopy(root)
    for point in root.findall('.//c:scatterChart/c:ser/c:dPt', NS):
        for marker in point.findall('c:marker', NS):
            point.remove(marker)
        # This is the only pre-existing property permitted to change.
        color = point.find('c:spPr/a:ln/a:solidFill/a:srgbClr', NS)
        if color is not None:
            color.set('val', 'REPAIR_STYLE')
    return E.tostring(root, method='c14n')


class NativeMarkerRepairTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = ZipFile(BASE)
        cls.after = ZipFile(CANDIDATE)
        cls.base_part, cls.before_root = resolved_chart(cls.base)
        cls.after_part, cls.after_root = resolved_chart(cls.after)
        cls.series = cls.after_root.findall('.//c:scatterChart/c:ser', NS)

    @classmethod
    def tearDownClass(cls):
        cls.base.close()
        cls.after.close()

    def test_01_original_and_normalized_base_are_unchanged(self):
        self.assertEqual(sha256(BASE.read_bytes()).hexdigest(), BASE_SHA)
        self.assertEqual(sha256(SOURCE.read_bytes()).hexdigest(), SOURCE_SHA)

    def test_02_all_six_native_markers_have_correct_circle_fill_and_outline(self):
        self.assertEqual(len(self.series), 3)
        for series in self.series:
            points = series.findall('c:dPt', NS)
            self.assertEqual([p.find('c:idx', NS).get('val') for p in points], ['0', '1'])
            for point in points:
                expected = '9475AA' if point.find('c:idx', NS).get('val') == '0' else '173C31'
                marker = point.find('c:marker', NS)
                self.assertIsNotNone(marker, 'Explicit per-point marker is missing in native v6')
                self.assertEqual(marker.find('c:symbol', NS).get('val'), 'circle')
                self.assertEqual(marker.find('c:size', NS).get('val'), '11')
                for path in ['c:spPr/a:solidFill/a:srgbClr', 'c:spPr/a:ln/a:solidFill/a:srgbClr']:
                    color = marker.find(path, NS)
                    self.assertIsNotNone(color)
                    self.assertEqual(color.get('val'), expected)

    def test_03_series_and_point_connector_line_colors_are_neutral(self):
        for series in self.series:
            for owner in [series] + series.findall('c:dPt', NS):
                self.assertEqual(owner.find('c:spPr/a:ln/a:solidFill/a:srgbClr', NS).get('val'), 'B5BDB4')

    def test_04_marker_and_point_schema_order_is_valid(self):
        point_order = ['idx', 'invertIfNegative', 'marker', 'bubble3D', 'explosion', 'spPr', 'pictureOptions', 'extLst']
        for point in self.after_root.findall('.//c:scatterChart/c:ser/c:dPt', NS):
            children = [E.QName(x).localname for x in point]
            self.assertIn('marker', children)
            self.assertEqual(children, sorted(children, key=point_order.index))
            marker = point.find('c:marker', NS)
            self.assertEqual([E.QName(x).localname for x in marker], ['symbol', 'size', 'spPr'])

    def test_05_exactly_one_existing_chart_part_changes(self):
        self.assertEqual(self.base.namelist(), self.after.namelist())
        changed = [name for name in self.base.namelist() if self.base.read(name) != self.after.read(name)]
        self.assertEqual(self.base_part, self.after_part)
        self.assertEqual(changed, [self.base_part])

    def test_06_entire_chart_outside_allowlisted_styles_is_identical(self):
        self.assertEqual(canonical_without_repair_styles(self.before_root), canonical_without_repair_styles(self.after_root))

    def test_07_package_has_no_duplicate_or_corrupt_members(self):
        self.assertEqual(len(self.after.namelist()), len(set(self.after.namelist())))
        self.assertIsNone(self.after.testzip())


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('candidate', type=Path)
    parser.add_argument('--report', type=Path)
    args = parser.parse_args()
    CANDIDATE = args.candidate
    result = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(NativeMarkerRepairTests))
    report = {'schemaVersion': 'leaflab.botanical-native-marker-regression.v1',
              'candidate': str(CANDIDATE), 'sha256': sha256(CANDIDATE.read_bytes()).hexdigest(),
              'testsRun': result.testsRun, 'successful': result.wasSuccessful(),
              'failures': [{'test': str(test), 'message': message} for test, message in result.failures],
              'errors': [{'test': str(test), 'message': message} for test, message in result.errors]}
    if args.report:
        with args.report.open('x') as f:
            json.dump(report, f, indent=2)
            f.write('\n')
    raise SystemExit(0 if result.wasSuccessful() else 1)
