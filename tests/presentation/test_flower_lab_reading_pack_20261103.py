"""Readable-pack image sizing and explicit-asset binding regressions."""
import importlib.util
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('pdf_export', ROOT/'tools/export_aligned_team_pdfs_20261102.py')
pdf = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pdf)


class ReadingPackTests(unittest.TestCase):
    def test_screenshot_keeps_aspect_and_fits_readable_page(self):
        self.assertEqual(pdf.screenshot_size(1440,900,500,320),(500,312.5))
        self.assertEqual(pdf.screenshot_size(900,1440,500,320),(200,320))

    def test_invalid_screenshot_dimensions_fail_closed(self):
        for width,height in [(0,900),(1440,0),(-1,900),(float('nan'),900)]:
            with self.assertRaises(ValueError): pdf.screenshot_size(width,height,500,320)

    def test_only_explicit_mapped_screenshots_can_enter_pdf(self):
        with self.assertRaises(ValueError): pdf.screenshot_asset('missing', {})
        with self.assertRaises(ValueError): pdf.screenshot_asset('../secret', {'../secret':'/tmp/secret'})


if __name__ == '__main__': unittest.main()
